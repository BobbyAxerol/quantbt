//! Native matching for a completed modeled minute using the existing spot ledger.

use std::collections::{BTreeMap, BTreeSet};

use super::{
    bar_path::{BarPath, BarPathBoundary, BarPathCondition, BarPathCrossing},
    depth_definition::DepthPriceRules,
    depth_fills::{DepthDebit, DepthFillPolicy},
};
use crate::session::ModeledPathV1;
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
};
use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};

const SCOPE: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("UNSUPPORTED_MODELED_BAR_PATH_SCOPE");
const COMMAND: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("UNSUPPORTED_MODELED_BAR_PATH_COMMAND");
const COLLATERAL_ONLY: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_COLLATERAL_ONLY_MEMBER_CANNOT_TRADE");
const COLLATERAL_FX: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_COLLATERAL_FX_AUTHORITY");

/// Audit evidence joined to an existing report and committed native operation.
/// Segment and distance describe the assumed path and carry no wall-clock unit.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ModeledBarPathFillV1 {
    pub report_id: u64,
    pub operation_id: u64,
    pub source_event_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
    pub bar_open_at: i64,
    pub bar_close_at: i64,
    pub path: ModeledPathV1,
    pub segment: u8,
    pub distance_ticks: u64,
    pub price_ticks: i64,
    pub modeled_arrival_at: Option<i64>,
    pub protection: Option<ModeledProtectionFillV1>,
    pub maintenance: Option<ModeledMaintenanceFillV1>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ModeledMaintenanceFillV1 {
    pub mandate_event_id: u64,
    pub quote_event_id: u64,
    pub quote_source_id: u64,
    pub quote_source_sequence: u64,
    pub quote_available_at: i64,
    pub quote_received_at: i64,
    pub priority: u32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ModeledProtectionFillV1 {
    pub authorization_report_id: u64,
    pub command_event_id: u64,
    pub revision_id: u64,
    pub trigger: Option<(u64, ModeledBarCursorV1, i64)>,
}

fn limit_touch(path: &BarPath, place: &OrderPlaceV1) -> FinancialResult<Option<BarPathCrossing>> {
    limit_touch_from(
        path,
        place,
        BarPathBoundary {
            start: BarPath::open(),
            include_start: true,
        },
    )
}

pub(super) fn limit_touch_from(
    path: &BarPath,
    place: &OrderPlaceV1,
    boundary: BarPathBoundary,
) -> FinancialResult<Option<BarPathCrossing>> {
    let OrderStyleV1::Limit { price_ticks } = place.style else {
        return Err(COMMAND);
    };
    let condition = if place.side == 1 {
        BarPathCondition::AtOrBelow(price_ticks)
    } else {
        BarPathCondition::AtOrAbove(price_ticks)
    };
    Ok(path.first_crossing(boundary, condition))
}

fn stable_limit(command: &OrderCommandV1, hedge: bool) -> bool {
    matches!(
        &command.kind,
        OrderCommandKindV1::Place(OrderPlaceV1 {
            style: OrderStyleV1::Limit { .. },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(_),
            post_only: false,
            reduce_only,
            ..
        }) if hedge || !reduce_only
    )
}

fn modeled_command(command: &OrderCommandV1, lifecycle: bool, hedge: bool) -> bool {
    stable_limit(command, hedge)
        || lifecycle
            && matches!(
                command.kind,
                OrderCommandKindV1::Cancel { .. }
                    | OrderCommandKindV1::Amend {
                        total: OrderDemandV1::Lots(_),
                        ..
                    }
            )
}

pub(super) fn modeled_extra_collateral_wallet(
    request: &FinancialReplayRequestV1,
) -> FinancialResult<Option<(AccountId, CurrencyId)>> {
    let mut extra = None;
    for (&(donor, currency), balance) in &request.opening.balances {
        if request
            .plan
            .instruments
            .iter()
            .any(|row| row.settlement == currency)
        {
            continue;
        }
        if !request
            .plan
            .accounts
            .get(1..)
            .is_some_and(|members| members.contains(&donor))
            || currency == request.valuation.reporting_currency
            || balance.available <= 0
            || extra.replace((donor, currency)).is_some()
        {
            return Err(COLLATERAL_FX);
        }
    }
    Ok(extra)
}

fn validate_collateral_fx_tape(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
    currency: CurrencyId,
    open: i64,
) -> FinancialResult<Option<u64>> {
    let seed = request
        .valuation
        .fx_to_reporting
        .get(currency.0 as usize)
        .copied()
        .flatten()
        .ok_or(COLLATERAL_FX)?;
    let before_first_entry = bundle.events.iter().all(|event| {
        !matches!(event.action, CarryActionV1::Order(OrderActionV1::Submit(_)))
            || seed.available_at < event.available_at
    });
    if seed.economic_at > seed.available_at
        || seed.available_at >= open
        || seed.revision != 0
        || !before_first_entry
        || i128::from(open) + 60_000_000_000 - i128::from(seed.economic_at)
            > i128::from(seed.maximum_age_ns)
    {
        return Err(COLLATERAL_FX);
    }
    let mut source = None;
    let mut bootstrap = None;
    for event in &bundle.events {
        if let CarryActionV1::FxObservation {
            asset,
            value,
            maximum_age_ns,
        } = event.action
            && asset == currency
        {
            if source
                .replace(event.source_id)
                .is_some_and(|prior| prior != event.source_id)
                || event.revision == 0
            {
                return Err(COLLATERAL_FX);
            }
            if event.economic_at < open
                && (event.economic_at != seed.economic_at
                    || event.available_at != seed.available_at
                    || value != seed.value
                    || maximum_age_ns != seed.maximum_age_ns
                    || bootstrap.replace(event.event_id).is_some())
            {
                return Err(COLLATERAL_FX);
            }
        }
    }

    if request.valuation.as_of >= seed.available_at && bootstrap.is_none() {
        return Err(COLLATERAL_FX);
    }
    if let Some(source) = source
        && bundle.events.iter().any(|event| event.source_id == source
            && !matches!(event.action, CarryActionV1::FxObservation { asset, .. } if asset == currency))
    {
        return Err(COLLATERAL_FX);
    }
    Ok(bootstrap)
}

pub(in crate::account::carry) fn validate_modeled_path_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
) -> FinancialResult<()> {
    let Some(fidelity) = bundle.events.iter().find_map(|event| match &event.action {
        CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(spec))
            if spec.fidelity.is_modeled_path() =>
        {
            Some(spec.fidelity)
        }
        _ => None,
    }) else {
        return Ok(());
    };
    let suffix = fidelity.modeled_suffix_bounds();
    let lifecycle = fidelity.has_modeled_order_lifecycle();
    let active_maintenance = fidelity.has_modeled_maintenance();
    let joint = fidelity.modeled_cross_markets();
    let traders = joint.and_then(|markets| markets.trading_accounts);
    if let Some(traders) = traders
        && (traders[0] == traders[1]
            || request.plan.accounts.get(..2) != Some(traders.as_slice())
            || bundle
                .events
                .iter()
                .filter(|event| {
                    matches!(
                        event.action,
                        CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(_))
                    )
                })
                .take(2)
                .count()
                != 1)
    {
        return Err(SCOPE);
    }
    let market_count = joint.map_or(1, |markets| markets.symbols().count());
    let shared_pool = active_maintenance
        && (request.plan.accounts.len() == 2
            || joint.is_some() && (3..=4).contains(&request.plan.accounts.len()));
    let hedge_bindings: Vec<_> = bundle
        .events
        .iter()
        .filter_map(|event| match &event.action {
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding)) => {
                Some(binding)
            }
            _ => None,
        })
        .collect();
    let hedge = hedge_bindings.iter().copied().find(|binding| {
        request.plan.accounts.first() == Some(&binding.account)
            && joint.is_none_or(|markets| binding.symbol == markets.primary_symbol)
    });
    let hedge_accounts: BTreeSet<_> = hedge_bindings
        .iter()
        .map(|binding| binding.account)
        .collect();
    let hedge_scopes: BTreeSet<_> = hedge_bindings
        .iter()
        .map(|binding| (binding.account, binding.symbol))
        .collect();
    if !hedge_bindings.is_empty()
        && (!active_maintenance
            || hedge.is_none()
            || hedge_scopes.len() != hedge_bindings.len()
            || !hedge_accounts
                .iter()
                .all(|account| request.plan.accounts.contains(account))
            || joint.is_some_and(|markets| {
                hedge_scopes.iter().any(|&(account, symbol)| {
                    !markets.trades(account, request.plan.accounts[0])
                        || !markets.symbols().any(|market| market == symbol)
                })
            }))
    {
        return Err(SCOPE);
    }
    let opening_traders = traders
        .as_ref()
        .map(|accounts| accounts.as_slice())
        .or_else(|| (joint.is_some() && hedge.is_some()).then(|| &request.plan.accounts[..1]));
    let in_execution = |at| suffix.is_some_and(|(open, end)| open <= at && at < end);
    const MINUTE: i128 = 60_000_000_000;
    let mut suffix_closes = BTreeMap::new();
    if let Some((open, end)) = suffix {
        let span = i128::from(end) - i128::from(open);
        if span <= 0 || span % MINUTE != 0 {
            return Err(SCOPE);
        }
    }
    let instruments_allowed = if active_maintenance {
        let products = &request.plan.instruments;
        products.len() == market_count
            && products.iter().all(|instrument| {
                instrument.product == FinancialProductV1::Linear
                    && instrument.accepts_price(1.0)
                    && !instrument.accepts_price(0.0)
                    && (joint.is_none()
                        || (instrument.multiplier.coefficient() == 1
                            && instrument.multiplier.scale() == 0))
            })
    } else {
        request.plan.instruments.is_empty()
    };
    let settlements: BTreeSet<_> = request
        .plan
        .instruments
        .iter()
        .map(|row| row.settlement)
        .collect();
    let collateral = if joint.is_some() {
        modeled_extra_collateral_wallet(request)?
    } else {
        None
    };
    if traders.is_some() && (collateral.is_some() || market_count == 3 && settlements.len() != 3) {
        return Err(COLLATERAL_FX);
    }
    let collateral_bootstrap = if let Some((_, currency)) = collateral {
        let (open, _) = suffix.ok_or(COLLATERAL_FX)?;
        if settlements.len() != 2 {
            return Err(COLLATERAL_FX);
        }
        validate_collateral_fx_tape(request, bundle, currency, open)?
    } else {
        None
    };
    let currencies = if joint.is_some() {
        settlements.len() + 1 + usize::from(collateral.is_some())
    } else {
        2
    };
    if request.admission != FinancialAdmissionV1::ModelProposal
        || request.retention != FinancialRetentionV1::Audit
        || (!shared_pool && request.plan.accounts.len() != 1)
        || (joint.is_some() && !shared_pool)
        || request.plan.currencies.len() != currencies
        || joint.is_some() && settlements.contains(&request.valuation.reporting_currency)
        || request
            .plan
            .currencies
            .iter()
            .any(|currency| currency.principal_limit != 0)
        || !instruments_allowed
        || !request.opening.positions.is_empty()
        || !request.operations.is_empty()
        || !request.opening.reservations.is_empty()
        || !request.opening.transfer_claims.is_empty()
        || shared_pool
            && request.opening.balances.keys().any(|&(account, currency)| {
                !settlements.contains(&currency) && collateral != Some((account, currency))
            })
        || request.opening.balances.values().any(|balance| {
            balance.available < 0
                || *balance
                    != (NativeBalanceV1 {
                        available: balance.available,
                        ..NativeBalanceV1::default()
                    })
        })
    {
        return Err(SCOPE);
    }
    if let Some((open, end)) = suffix
        && active_maintenance
    {
        super::modeled_path_funding::validate_modeled_funding_ingress(
            request,
            bundle,
            open,
            end,
            shared_pool,
            hedge.is_some(),
            joint.filter(|markets| markets.trading_accounts.is_some() || hedge.is_some()),
        )?;
    }
    let bindings = bundle
        .events
        .iter()
        .find_map(|event| match &event.action {
            CarryActionV1::Order(OrderActionV1::Configure { instruments, .. }) => {
                Some(instruments.as_slice())
            }
            _ => None,
        })
        .ok_or(SCOPE)?;
    let primary = if let Some(markets) = joint {
        if markets.symbols().collect::<BTreeSet<_>>().len() != market_count
            || bindings.len() != market_count
            || !bindings.iter().zip(markets.symbols()).enumerate().all(
                |(index, (binding, symbol))| {
                    binding.symbol == symbol
                        && binding.kind
                            == (OrderInstrumentKindV1::Position {
                                instrument: InstrumentId(index as u32),
                            })
                },
            )
        {
            return Err(SCOPE);
        }
        markets.primary_symbol
    } else if let [binding] = bindings {
        binding.symbol
    } else {
        return Err(SCOPE);
    };
    let mut hedge_entry = None;
    let mut hedge_open = None;
    let mut pooled_entries = BTreeMap::new();
    let mut opening_bars = BTreeMap::new();
    for event in &bundle.events {
        if !event.fees.is_empty() {
            return Err(SCOPE);
        }
        match &event.action {
            CarryActionV1::Order(OrderActionV1::Configure {
                profile,
                instruments,
                risk: None,
            }) if !active_maintenance
                && profile.feedback_latency_ns > 0
                && matches!(
                    instruments.as_slice(),
                    [OrderInstrumentBindingV1 {
                        kind: OrderInstrumentKindV1::Spot { .. },
                        ..
                    }]
                ) => {}
            CarryActionV1::Order(OrderActionV1::Configure {
                profile,
                instruments,
                risk: Some(risk),
            }) if active_maintenance
                && profile.feedback_latency_ns > 0
                && profile.submit_latency_ns == 0
                && (joint.is_some()
                    || matches!(
                        instruments.as_slice(),
                        [OrderInstrumentBindingV1 {
                            kind: OrderInstrumentKindV1::Position {
                                instrument: InstrumentId(0)
                            },
                            ..
                        }]
                    ))
                && modeled_maintenance_margin(request, risk)
                && collateral.is_none_or(|(donor, asset)| {
                    risk.profiles.iter().any(|profile| {
                        profile.account == donor
                            && profile
                                .collateral
                                .iter()
                                .any(|schedule| schedule.currency == asset)
                    }) && risk.frame.fx_to_reporting.get(asset.0 as usize)
                        == request.valuation.fx_to_reporting.get(asset.0 as usize)
                }) => {}
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding))
                if joint.map_or(binding.symbol == primary, |markets| {
                    markets.symbols().any(|symbol| symbol == binding.symbol)
                }) => {}
            CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide { .. })
                if hedge.is_some() && in_execution(event.available_at) => {}
            CarryActionV1::Order(OrderActionV1::ConfigureRiskObservationsV2(_))
                if active_maintenance => {}
            CarryActionV1::MarkObservation { instrument, .. }
                if (instrument.0 as usize) < market_count
                    && active_maintenance
                    && in_execution(event.available_at) => {}
            CarryActionV1::FxObservation { .. }
                if active_maintenance
                    && (in_execution(event.available_at)
                        || collateral_bootstrap == Some(event.event_id)) => {}
            CarryActionV1::FundingEntitlementBySide { .. }
                if hedge.is_some() && in_execution(event.available_at) => {}
            CarryActionV1::FundingEntitlement { .. }
            | CarryActionV1::FundingPayment { .. }
            | CarryActionV1::FundingCorrection { .. }
                if active_maintenance && in_execution(event.available_at) => {}
            CarryActionV1::Order(OrderActionV1::Opportunity(quote))
                if active_maintenance
                    && in_execution(event.available_at)
                    && joint.map_or(quote.symbol == primary, |markets| {
                        markets.symbols().any(|symbol| symbol == quote.symbol)
                    }) => {}
            CarryActionV1::Order(
                OrderActionV1::MaintenanceCheck(_)
                | OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. },
            ) if active_maintenance && in_execution(event.available_at) => {}
            CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(spec))
                if spec.fidelity == fidelity => {}
            CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(specs))
                if suffix.is_some_and(|(_, end)| {
                    let directions: BTreeSet<_> =
                        specs.iter().map(|spec| spec.template.side).collect();
                    !specs.is_empty()
                        && specs.len() == directions.len()
                        && directions.contains(&1)
                        && (specs.len() == 1 || hedge.is_some() && specs.len() == 2)
                        && specs.iter().all(|spec| {
                            super::modeled_path_protection::valid_modeled_protection(
                                spec,
                                primary,
                                request.plan.accounts[0],
                                end,
                                hedge.is_some(),
                            ) && hedge.is_none_or(|binding| {
                                let side = if spec.template.side == 1 {
                                    PositionSideV1::Long
                                } else {
                                    PositionSideV1::Short
                                };
                                (0..spec.maximum_actions).all(|offset| {
                                    spec.template
                                        .order_id
                                        .checked_add(offset as u64)
                                        .and_then(|id| binding.position_sides.get(&id))
                                        == Some(&side)
                                })
                            })
                        })
                }) => {}
            CarryActionV1::Order(OrderActionV1::Decision { .. }) => {}
            CarryActionV1::Order(OrderActionV1::Submit(command)) if opening_traders.is_some() => {
                let traders = opening_traders.expect("pooled-market trader roster");
                let (open, _) = suffix.expect("pooled-market bounds");
                let OrderCommandKindV1::Place(place) = &command.kind else {
                    return Err(COMMAND);
                };
                let (OrderStyleV1::Limit { price_ticks }, OrderDemandV1::Lots(lots)) =
                    (place.style, place.demand)
                else {
                    return Err(COMMAND);
                };
                let side = if hedge.is_some() {
                    let bound = hedge_bindings.iter().find_map(|scope| {
                        if (scope.account, scope.symbol) == (place.account, place.symbol) {
                            scope.position_sides.get(&place.order_id).copied()
                        } else {
                            None
                        }
                    });
                    match (bound, place.side) {
                        (Some(PositionSideV1::Long), 1) => 1,
                        (Some(PositionSideV1::Short), -1) => -1,
                        _ => return Err(COMMAND),
                    }
                } else {
                    0
                };
                if !stable_limit(command, false)
                    || !traders.contains(&place.account)
                    || !bindings
                        .iter()
                        .any(|binding| binding.symbol == place.symbol)
                    || !matches!(place.side, -1 | 1)
                    || lots <= 0
                    || event.economic_at != event.available_at
                    || event.economic_at != event.received_at
                    || event.available_at >= open
                    || pooled_entries
                        .insert(
                            (place.symbol, place.account, side),
                            (place.side, price_ticks, lots),
                        )
                        .is_some()
                {
                    return Err(COMMAND);
                }
            }
            CarryActionV1::Order(OrderActionV1::Submit(command)) if joint.is_some() => {
                let hedge = joint.expect("cross-market profile").hedge_symbol;
                let (open, _) = suffix.expect("cross-market bounds");
                let OrderCommandKindV1::Place(place) = &command.kind else {
                    return Err(COMMAND);
                };
                let (OrderStyleV1::Limit { price_ticks }, OrderDemandV1::Lots(lots)) =
                    (place.style, place.demand)
                else {
                    return Err(COMMAND);
                };
                if !stable_limit(command, false)
                    || place.account != request.plan.accounts[0]
                    || place.symbol != hedge
                    || place.side != -1
                    || event.economic_at != event.available_at
                    || event.economic_at != event.received_at
                    || event.available_at > open
                    || hedge_entry.replace((price_ticks, lots)).is_some()
                {
                    return Err(COMMAND);
                }
            }
            CarryActionV1::Order(OrderActionV1::Submit(command)) if shared_pool => {
                validate_modeled_pool_command(command, |place| {
                    place.account == request.plan.accounts[0]
                        || (place.symbol == primary && hedge_accounts.contains(&place.account))
                })?;
                if !modeled_command(command, lifecycle, hedge.is_some()) {
                    return Err(COMMAND);
                }
            }
            CarryActionV1::Order(OrderActionV1::Submit(command))
                if modeled_command(command, lifecycle, hedge.is_some()) => {}
            CarryActionV1::Order(OrderActionV1::Submit(_)) => return Err(COMMAND),
            CarryActionV1::Order(OrderActionV1::Liquidity(row))
                if event.received_at > event.available_at =>
            {
                let LiquidityEventKindV1::ModeledBarPathV1 {
                    path,
                    open_ticks,
                    high_ticks,
                    low_ticks,
                    close_ticks,
                    open_at,
                    volume_lots,
                } = row.kind
                else {
                    return Err(SCOPE);
                };
                if open_at >= event.economic_at
                    || volume_lots < 0
                    || !row.levels.is_empty()
                    || BarPath::new(path, open_ticks, high_ticks, low_ticks, close_ticks).is_none()
                {
                    return Err(SCOPE);
                }
                let binding = bindings
                    .iter()
                    .find(|binding| binding.symbol == row.symbol)
                    .ok_or(SCOPE)?;
                DepthPriceRules::new(binding, 1).validate_source(row)?;
                if let Some((first, end)) = suffix {
                    let close = i128::from(event.economic_at);
                    let start = i128::from(open_at);
                    if open_at < first
                        || event.economic_at > end
                        || close - start != MINUTE
                        || (start - i128::from(first)) % MINUTE != 0
                    {
                        return Err(SCOPE);
                    }
                    if open_at == first {
                        if opening_traders.is_some() {
                            opening_bars.insert(row.symbol, (open_ticks, volume_lots));
                        } else if joint.is_some_and(|markets| row.symbol == markets.hedge_symbol) {
                            hedge_open = Some((open_ticks, volume_lots));
                        }
                    }
                    if suffix_closes
                        .insert((event.economic_at, row.symbol), event.received_at)
                        .is_some()
                        && joint.is_some()
                    {
                        return Err(SCOPE);
                    }
                }
            }
            _ => return Err(SCOPE),
        }
    }
    if let Some((open, end)) = suffix {
        let through = request.valuation.as_of.min(end);
        let n = (i128::from(through) - i128::from(open)).max(0) / MINUTE;
        let volume = suffix_closes.range(..=(through, u32::MAX)).count() as i128;
        if volume != n * market_count as i128 {
            return Err(FinancialErrorV1::InvalidInput(
                "MODELED_BAR_PATH_SUFFIX_MISSING_MINUTE",
            ));
        }
        if let Some(markets) = joint {
            let participation = bundle
                .events
                .iter()
                .find_map(|row| match &row.action {
                    CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(spec)) => {
                        spec.participation_ppm
                    }
                    _ => None,
                })
                .ok_or(SCOPE)?;
            if suffix_closes.iter().any(|(&(close, symbol), receipt)| {
                symbol == primary
                    && markets
                        .symbols()
                        .skip(1)
                        .any(|auxiliary| suffix_closes.get(&(close, auxiliary)) != Some(receipt))
            }) {
                return Err(SCOPE);
            }
            if n > 0 {
                if let Some(traders) = opening_traders {
                    validate_pooled_opening_entries(
                        markets,
                        traders,
                        &pooled_entries,
                        &opening_bars,
                        participation,
                    )?;
                } else if !matches!((hedge_entry, hedge_open), (Some((limit, lots)), Some((price, volume)))
                    if limit <= price && lots > 0 && i128::from(lots) * 1_000_000 <= i128::from(volume) * i128::from(participation))
                {
                    return Err(SCOPE);
                }
            }
        }
    }
    Ok(())
}

fn validate_pooled_opening_entries(
    markets: ModeledCrossMarketRosterV1,
    traders: &[AccountId],
    entries: &BTreeMap<(u32, AccountId, i8), (i8, i64, i64)>,
    bars: &BTreeMap<u32, (i64, i64)>,
    participation: u32,
) -> FinancialResult<()> {
    if !traders[1..]
        .iter()
        .all(|trader| entries.keys().any(|(_, account, _)| account == trader))
    {
        return Err(COMMAND);
    }
    for symbol in markets.symbols() {
        let &(price, volume) = bars.get(&symbol).ok_or(SCOPE)?;
        let mut opened = 0_i128;
        for (&(target, _, _), &(side, limit, lots)) in entries {
            if target != symbol {
                continue;
            }
            if side == 1 && limit < price || side == -1 && limit > price {
                return Err(COMMAND);
            }
            opened += i128::from(lots);
        }
        if symbol != markets.primary_symbol
            && (opened == 0 || opened * 1_000_000 > i128::from(volume) * i128::from(participation))
        {
            return Err(SCOPE);
        }
    }
    Ok(())
}

fn modeled_maintenance_margin(
    request: &FinancialReplayRequestV1,
    risk: &crate::account::risk::RiskRequestV1,
) -> bool {
    use crate::account::risk::RiskMethodV1::Gross;

    match (request.plan.accounts.as_slice(), risk.profiles.as_slice()) {
        ([trader], [profile]) => profile.account == *trader && profile.method == Gross,
        (accounts, [active, ..]) if (2..=4).contains(&accounts.len()) => {
            crate::account::risk::declared_hedge_pool(risk, accounts).is_some()
                && (!active.method.is_pooled_scenario() || accounts.len() == 2)
                && risk
                    .profiles
                    .iter()
                    .zip(accounts)
                    .all(|(profile, account)| profile.account == *account)
                && risk.obligations.is_empty()
                && risk.horizons.is_empty()
                && risk.commitments.is_empty()
                && risk.planner.is_none()
                && risk.factor_bands.is_empty()
        }
        _ => false,
    }
}

fn validate_modeled_pool_command(
    command: &OrderCommandV1,
    can_trade: impl FnOnce(&OrderPlaceV1) -> bool,
) -> FinancialResult<()> {
    if matches!(&command.kind, OrderCommandKindV1::Place(place) if !can_trade(place)) {
        return Err(COLLATERAL_ONLY);
    }
    Ok(())
}

impl CarrySessionV1 {
    pub(super) fn modeled_cross_markets(&self) -> Option<ModeledCrossMarketRosterV1> {
        self.order_execution
            .as_ref()?
            .liquidity
            .as_ref()?
            .spec()
            .fidelity
            .modeled_cross_markets()
    }

    pub(super) fn modeled_bar_path_enabled(&self) -> bool {
        self.order_execution
            .as_ref()
            .and_then(|state| state.liquidity.as_ref())
            .is_some_and(|book| book.spec().fidelity.is_modeled_path())
    }

    pub(super) fn guard_modeled_path_commands(
        &self,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        let lifecycle = self.modeled_path_lifecycle_enabled();
        let hedge = self.hedge_order_sides().is_some();
        if self.modeled_bar_path_enabled()
            && !commands
                .iter()
                .all(|row| modeled_command(row, lifecycle, hedge))
        {
            return Err(COMMAND);
        }
        if let Some(roster) = self.modeled_cross_markets() {
            for command in commands {
                validate_modeled_pool_command(command, |place| {
                    roster.trades(place.account, self.account.plan.accounts[0])
                })?;
            }
        } else if self.modeled_maintenance_enabled()
            && let [trader, _] = self.account.plan.accounts.as_slice()
        {
            for command in commands {
                validate_modeled_pool_command(command, |place| {
                    place.account == *trader
                        || self.hedge_scopes().any(|(_, binding)| {
                            binding.account == place.account && binding.symbol == place.symbol
                        })
                })?;
            }
        }
        Ok(())
    }

    pub(super) fn match_modeled_bar_path(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
    ) -> FinancialResult<()> {
        let [source_id] = event.causes.as_slice() else {
            return Err(SCOPE);
        };
        let Some(CarryEventV1 {
            action: CarryActionV1::Order(OrderActionV1::Liquidity(row)),
            ..
        }) = self.economic.get(source_id)
        else {
            return Err(SCOPE);
        };
        let LiquidityEventKindV1::ModeledBarPathV1 {
            path,
            open_ticks,
            high_ticks,
            low_ticks,
            close_ticks,
            open_at,
            ..
        } = row.kind
        else {
            return Err(SCOPE);
        };
        if row.symbol != symbol {
            return Err(SCOPE);
        }
        let (epoch, sequence) = (row.epoch, row.sequence);
        let geometry =
            BarPath::new(path, open_ticks, high_ticks, low_ticks, close_ticks).ok_or(SCOPE)?;
        let state = self.order_execution.as_ref().expect("order owner");
        let mut candidates = Vec::new();
        for (rank, handle) in state.indexes.active_priority_iter().enumerate() {
            let Some(order) = state.orders.get(handle) else {
                continue;
            };
            if order.place.symbol != symbol
                || !order
                    .lifecycle
                    .current_revision()
                    .is_some_and(|revision| revision.effective_at.0 < open_at)
            {
                continue;
            }
            if let Some(touch) = limit_touch(&geometry, &order.place)? {
                candidates.push((touch, rank, handle));
            }
        }
        candidates.sort_unstable_by_key(|(touch, rank, _)| (touch.cursor, *rank));

        for (touch, _, handle) in candidates {
            let state = self.order_execution.as_ref().expect("order owner");
            let book = state.liquidity.as_ref().expect("liquidity");
            let remaining =
                book.modeled_bar_path_available(symbol, epoch, sequence, event.available_at)?;
            if remaining == 0 {
                break;
            }
            let Some(order) = state.orders.get(handle).cloned() else {
                continue;
            };
            if self.would_self_trade_at(&order, Some((touch.price_ticks, remaining)))? {
                self.terminate_order(event, order.place.order_id, "STP_CANCEL_TAKER")?;
                continue;
            }
            let level = BookLevelV1 {
                side: -order.place.side,
                price_ticks: touch.price_ticks,
                lots: remaining,
            };
            self.fill_depth_order_with_remainder(
                event,
                handle,
                order,
                &[level],
                OrderLiquidityRoleV1::Taker,
                DepthFillPolicy {
                    debit: DepthDebit::ModeledBarPath {
                        symbol,
                        epoch,
                        sequence,
                    },
                    cancel_remainder: None,
                },
            )?;
        }
        Ok(())
    }

    /// Read-only post-run projection. This joins retained facts and checks
    /// geometry against the committed tick; it never dispatches a fill.
    pub fn modeled_bar_path_fills_v1(&self) -> FinancialResult<Option<Vec<ModeledBarPathFillV1>>> {
        if !self.modeled_bar_path_enabled() {
            return Ok(None);
        }
        let state = self.order_execution.as_ref().expect("order owner");
        let invalid = || FinancialErrorV1::CommittedOutputIncomplete;
        let mut rows = Vec::new();
        for pending in state.reports.values().filter(|entry| {
            entry.report.kind == OrderReportKindV1::Filled && entry.report.fill_delta_lots > 0
        }) {
            let report = &pending.report;
            let cause = self.economic.get(&pending.cause).ok_or_else(invalid)?;
            let source_owner = match &cause.action {
                CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                    agenda,
                    action: ModeledBarProtectionActionV1::MaintenanceMatch { .. },
                    ..
                }) => self.economic.get(agenda).ok_or_else(invalid)?,
                _ => cause,
            };
            let [source_id] = source_owner.causes.as_slice() else {
                return Err(invalid());
            };
            let agenda_source = self.economic.get(source_id).ok_or_else(invalid)?;
            let source = if let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                symbol,
                action: ModeledBarProtectionActionV1::MaintenanceMatch { .. },
                ..
            }) = &cause.action
                && let Some(target) = report.symbol
                && target != *symbol
            {
                // The primary agenda sequences all risk actions in a joint
                // minute. The execution witness binds the actual market's bar.
                let mut bars = self.economic.values().filter(|row| {
                    row.available_at == agenda_source.available_at
                        && matches!(&row.action, CarryActionV1::Order(OrderActionV1::Liquidity(bar))
                            if bar.symbol == target && matches!(bar.kind, LiquidityEventKindV1::ModeledBarPathV1 { .. }))
                });
                let bar = bars.next().ok_or_else(invalid)?;
                if bars.next().is_some() || bar.received_at != agenda_source.received_at {
                    return Err(invalid());
                }
                bar
            } else {
                agenda_source
            };
            let CarryActionV1::Order(OrderActionV1::Liquidity(bar)) = &source.action else {
                return Err(invalid());
            };
            let LiquidityEventKindV1::ModeledBarPathV1 {
                path,
                open_ticks,
                high_ticks,
                low_ticks,
                close_ticks,
                open_at,
                ..
            } = bar.kind
            else {
                return Err(invalid());
            };
            let (_, order) = self.order_snapshot(report.order_id)?;
            let revision = order
                .lifecycle
                .revision_history()
                .iter()
                .find(|row| row.id.0 == report.revision_id)
                .ok_or_else(invalid)?;
            let mut protection = None;
            let mut maintenance = None;
            let (segment, distance_ticks, price_ticks, modeled_arrival_at) = match &cause.action {
                CarryActionV1::Order(
                    OrderActionV1::ModeledBarPathSuffixStepV1 { symbol, step, .. }
                    | OrderActionV1::ModeledBarProtectionVisitV1 {
                        symbol,
                        action: ModeledBarProtectionActionV1::Plain(step),
                        ..
                    },
                ) => match step {
                    ModeledBarPathSuffixStepV1::RevisionTouch {
                        revision_id,
                        segment,
                        distance_ticks,
                        price_ticks,
                        ..
                    } => {
                        if *revision_id != report.revision_id {
                            return Err(invalid());
                        }
                        let at = self.verify_lifecycle_touch(cause, *symbol, &order, step)?;
                        (*segment, *distance_ticks, *price_ticks, at)
                    }
                    ModeledBarPathSuffixStepV1::Touch {
                        segment,
                        distance_ticks,
                        price_ticks,
                        ..
                    } => {
                        let at = self.verify_modeled_suffix_touch(cause, *symbol, &order, step)?;
                        (*segment, *distance_ticks, *price_ticks, at)
                    }
                    _ => return Err(invalid()),
                },
                CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                    symbol,
                    cursor,
                    action:
                        action @ ModeledBarProtectionActionV1::MaintenanceMatch {
                            source_event,
                            order_id,
                        },
                    ..
                }) => {
                    let bar_source = self.modeled_suffix_source(source_owner, *symbol)?;
                    self.validate_modeled_maintenance_action(&bar_source, action)?;
                    let (quote_event, quote) = self
                        .modeled_maintenance_quote(&bar_source, *source_event)?
                        .ok_or_else(invalid)?;
                    let mandate = self.economic.get(source_event).ok_or_else(invalid)?;
                    let cursor = if *symbol == bar.symbol {
                        *cursor
                    } else {
                        BarPath::new(path, open_ticks, high_ticks, low_ticks, close_ticks)
                            .and_then(|shape| {
                                shape.arrival_boundary(
                                    open_at,
                                    source.available_at,
                                    mandate.available_at,
                                )
                            })
                            .ok_or_else(invalid)?
                            .start
                    };
                    let available = self.modeled_maintenance_quote_remaining(
                        mandate,
                        quote_event.event_id,
                        quote,
                    )?;
                    if *order_id != report.order_id
                        || quote.side != order.place.side
                        || report.fill_delta_lots > available
                        || report.revision_id != 0
                    {
                        return Err(invalid());
                    }
                    maintenance = Some(ModeledMaintenanceFillV1 {
                        mandate_event_id: *source_event,
                        quote_event_id: quote_event.event_id,
                        quote_source_id: quote_event.source_id,
                        quote_source_sequence: quote_event.source_sequence,
                        quote_available_at: quote_event.available_at,
                        quote_received_at: quote_event.received_at,
                        priority: mandate.microstep,
                    });
                    (
                        cursor.segment,
                        cursor.distance_ticks,
                        quote.price_ticks,
                        None,
                    )
                }
                CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                    action: ModeledBarProtectionActionV1::ChildTouch { .. },
                    ..
                }) => {
                    let (hit, _) = self.verify_modeled_protection_touch(cause, &order)?;
                    protection = Some(self.modeled_protection_fill_lineage(cause, &order)?);
                    (
                        hit.cursor.segment,
                        hit.cursor.distance_ticks,
                        hit.price_ticks,
                        None,
                    )
                }
                CarryActionV1::Order(
                    OrderActionV1::LiquidityMatch { symbol }
                    | OrderActionV1::ModeledBarPathFailedV1 { symbol },
                ) if *symbol == bar.symbol && revision.effective_at.0 < open_at => {
                    let shape = BarPath::new(path, open_ticks, high_ticks, low_ticks, close_ticks)
                        .ok_or_else(invalid)?;
                    let touch = limit_touch(&shape, &order.place)?.ok_or_else(invalid)?;
                    (
                        touch.cursor.segment,
                        touch.cursor.distance_ticks,
                        touch.price_ticks,
                        None,
                    )
                }
                _ => return Err(invalid()),
            };
            let &(operation_id, last) = state
                .execution_operations
                .get(&(report.order_id, report.report_id))
                .and_then(Option::as_ref)
                .ok_or_else(invalid)?;
            let operation = self
                .account
                .applied
                .get(&operation_id)
                .ok_or_else(invalid)?;
            if operation_id != last
                || operation.causation_id != Some(cause.event_id)
                || operation.correlation_id != report.order_id
                || operation.economic_at != source.available_at
                || !(matches!(operation.kind, FinancialOperationKindV1::SpotFill { .. })
                    || self.modeled_maintenance_enabled()
                        && matches!(
                            operation.kind,
                            FinancialOperationKindV1::PositionFill { .. }
                        )
                    || self.hedge_order_sides().is_some()
                        && matches!(
                            operation.kind,
                            FinancialOperationKindV1::PositionFillBySide { .. }
                        ))
                || report.symbol != Some(bar.symbol)
                || report.economic_at != source.available_at
                || report.revision_id != revision.id.0
                || report.fill_price_ticks != Some(price_ticks)
            {
                return Err(invalid());
            }
            rows.push(ModeledBarPathFillV1 {
                report_id: report.report_id,
                operation_id,
                source_event_id: source.event_id,
                source_id: source.source_id,
                source_sequence: source.source_sequence,
                bar_open_at: open_at,
                bar_close_at: source.available_at,
                path,
                segment,
                distance_ticks,
                price_ticks,
                modeled_arrival_at,
                protection,
                maintenance,
            });
        }
        Ok(Some(rows))
    }
}
