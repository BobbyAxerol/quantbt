use super::imported_funding::FundingFixingClock;
use super::{CarrySessionV1, IMPORTED_FUNDING_SETUP_ID, math::scaled_count, types::*};
use crate::account::native_currency::*;
use crate::orders::execution_v1::{OrderActionV1, OrderInstrumentKindV1};
use crate::session::causal_clock::ActorV1;
use quantbt_domain::ids::{AccountId, InstrumentId};
use quantbt_domain::quantity_contract::ExactDecimalV1;
use std::collections::BTreeMap;

pub(super) const FUNDING_CAUSAL_HISTORY: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("late funding fixing requires proved same-clock causal history");

const LATE_PRIOR_FILL: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("late prior fill conflicts with funding fixing prefix");

pub(super) fn validate_funding_correction_clock(
    economic_at: i64,
    bill_at: i64,
) -> FinancialResult<()> {
    if economic_at < bill_at {
        return Err(FinancialErrorV1::InvalidInput(
            "funding correction economic clock precedes its payment",
        ));
    }
    Ok(())
}

type FixingScope = (AccountId, InstrumentId, i64);

fn funding_payment_count(
    instrument: &FinancialInstrumentV1,
    spec: &NativeCurrencySpecV1,
    source: &FundingEntitlementV1,
    rate: ExactDecimalV1,
) -> FinancialResult<i64> {
    let lots = negate(source.lots)?;
    let quantity = instrument.quantity_quantum.step();
    let multiplier = instrument.multiplier;
    match instrument.product {
        FinancialProductV1::Linear => Ok(spec.quantum.product_ratio_count(
            &[quantity, multiplier, source.reference, rate],
            lots,
            1,
            spec.rounding,
        )?),
        FinancialProductV1::Inverse => Ok(spec.quantum.product_divided_count(
            &[quantity, multiplier, rate],
            lots,
            source.reference,
            spec.rounding,
        )?),
        FinancialProductV1::Premium => Err(FinancialErrorV1::InvalidInput(
            "option positions cannot claim futures funding",
        )),
    }
}

fn net_fixing_anchors(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
) -> BTreeMap<u64, FixingScope> {
    let recorded = bundle.events.iter().filter_map(|row| match &row.action {
        CarryActionV1::Order(OrderActionV1::ObservedReport {
            operation: Some(op),
            ..
        }) if row.economic_at == op.economic_at && row.available_at == row.economic_at => {
            Some((row.event_id, op))
        }
        _ => None,
    });
    request
        .operations
        .iter()
        .map(|op| (op.operation_id, op))
        .chain(recorded)
        .filter_map(|(id, op)| {
            let (account, instrument, side, lots, _) = op.kind.position_fill()?;
            (side == PositionSideV1::Net && lots != 0 && op.available_at == op.economic_at)
                .then_some((id, (account, instrument, op.economic_at)))
        })
        .collect()
}

pub(super) fn validate_side_funding_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
) -> FinancialResult<()> {
    use CarryActionV1 as A;
    let hedge = request.opening.has_hedge_positions()
        || request.operations.iter().any(|row| {
            matches!(
                row.kind,
                FinancialOperationKindV1::PositionFillBySide { .. }
            )
        })
        || bundle.events.iter().any(|row| {
            matches!(
                row.action,
                A::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(_))
            )
        });

    let mut fixings = BTreeMap::new();
    let mut sided_entitlements = BTreeMap::new();
    let mut net_entitlements = BTreeMap::new();
    let mut net_fixings = BTreeMap::<FixingScope, Vec<&CarryEventV1>>::new();
    let mut payments = BTreeMap::new();
    let symbols = bundle.events.iter().find_map(|row| match &row.action {
        A::Order(OrderActionV1::Configure { instruments, .. }) => Some(instruments),
        _ => None,
    });
    let coin_hedge = bundle.events.iter().any(|row| {
        matches!(&row.action, A::Order(OrderActionV1::Configure { risk: Some(risk), .. })
            if crate::account::risk::declared_binance_inverse_hedge(risk, &request.plan))
    });
    let hedge_scopes: std::collections::BTreeSet<_> = bundle
        .events
        .iter()
        .filter_map(|row| {
            let A::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding)) = &row.action else {
                return None;
            };
            let instrument = if let Some(symbols) = symbols {
                let definition = symbols.iter().find(|row| row.symbol == binding.symbol)?;
                let OrderInstrumentKindV1::Position { instrument } = definition.kind else {
                    return None;
                };
                instrument
            } else {
                quantbt_domain::ids::InstrumentId(binding.symbol)
            };
            Some((binding.account, instrument))
        })
        .collect();
    for row in &bundle.events {
        match &row.action {
            A::FundingEntitlement { .. } if hedge => {
                return Err(FinancialErrorV1::InvalidInput(
                    "hedge funding requires a physical-side entitlement",
                ));
            }
            A::FundingEntitlement {
                account,
                instrument,
                ..
            } => {
                net_fixings
                    .entry((*account, *instrument, row.economic_at))
                    .or_default()
                    .push(row);
                net_entitlements.insert(row.event_id, row.economic_at);
            }
            A::FundingPayment { .. } => {
                payments.insert(row.event_id, row.economic_at);
            }
            A::FundingEntitlementBySide {
                account,
                instrument,
                position_side,
                reference,
                ..
            } => {
                if !hedge
                    || (if hedge_scopes.is_empty() {
                        request.plan.accounts.as_slice() != [*account]
                            || instrument.0 != 0
                            || request.plan.instruments.len() != 1
                            || request.plan.currencies.len() != 1
                    } else {
                        !hedge_scopes.contains(&(*account, *instrument))
                    })
                    || !request.plan.accounts.contains(account)
                    || *position_side == PositionSideV1::Net
                    || request
                        .plan
                        .instruments
                        .get(instrument.0 as usize)
                        .is_none_or(|item| {
                            item.product != FinancialProductV1::Linear
                                && !(coin_hedge && item.product == FinancialProductV1::Inverse)
                        })
                    || decimal_float(*reference)? <= 0.0
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "physical-side funding requires a declared futures hedge trader",
                    ));
                }
                let key = position_key_v1(*account, *instrument, *position_side)?;
                if fixings
                    .insert((key, row.economic_at), row)
                    .is_some_and(|prior| prior != row)
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "duplicate physical-side funding fixing",
                    ));
                }
                let settlement = request.plan.instruments[instrument.0 as usize].settlement;
                sided_entitlements.insert(row.event_id, (row, *account, settlement));
            }
            A::ImportFundingV1(_)
            | A::ImportFundingWithHistoryV2(_)
            | A::ImportFundingWithProofV3(_)
                if hedge =>
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "legacy funding handoff does not accept a physical hedge profile",
                ));
            }
            _ => {}
        }
    }
    let mut anchors = None;
    for (scope, rows) in net_fixings.into_iter().filter(|(_, rows)| rows.len() > 1) {
        if rows[1..].iter().all(|row| *row == rows[0]) {
            continue;
        }
        let anchors = anchors.get_or_insert_with(|| net_fixing_anchors(request, bundle));
        let mut identities = BTreeMap::new();
        for row in rows {
            let mut named = row
                .causes
                .iter()
                .filter(|id| anchors.get(*id) == Some(&scope));
            let anchor = named.next();
            // A distinct snapshot at the same tick needs a specific position
            // change to distinguish it from the ordinary boundary-first fixing.
            if named.next().is_some()
                || identities
                    .insert(anchor, row)
                    .is_some_and(|prior| prior != row)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "duplicate net funding fixing",
                ));
            }
        }
    }
    let mut bill_sources = BTreeMap::new();
    for row in &bundle.events {
        if let A::FundingCorrection { payment, .. } = row.action
            && let Some(&bill_at) = payments.get(&payment)
        {
            validate_funding_correction_clock(row.economic_at, bill_at)?;
        }
        if let A::FundingPayment { entitlement, .. } = row.action {
            if !hedge {
                if let Some(at) = net_entitlements.get(&entitlement) {
                    FundingFixingClock::Exact(*at).validate_payment(row.economic_at)?;
                }
                continue;
            }
            let (source, account, settlement) =
                sided_entitlements
                    .get(&entitlement)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "hedge funding payments require a side-aware entitlement",
                    ))?;
            if !row.causes.contains(&entitlement) || row.economic_at < source.economic_at {
                return Err(FinancialErrorV1::InvalidInput(
                    "physical-side funding payment must cite its exact fixing",
                ));
            }
            // A wallet's same-clock bills share a source stream. The causal
            // clock enforces unique source sequence and dispatch predecessors.
            if bill_sources
                .insert((row.available_at, account, settlement), row.source_id)
                .is_some_and(|prior| prior != row.source_id)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "same-clock hedge funding bills require a single source sequence",
                ));
            }
        }
    }
    Ok(())
}

impl CarrySessionV1 {
    pub(super) fn funding_causal_prefix(
        &self,
        event: &CarryEventV1,
    ) -> FinancialResult<Option<(usize, u64)>> {
        let mut through = None;
        for &id in &event.causes {
            // The detached import edge orders custody transfer only.
            if id == IMPORTED_FUNDING_SETUP_ID {
                continue;
            }
            let (source, ordinal) = self
                .clock
                .registered_dispatch_v1(id)
                .ok_or(FUNDING_CAUSAL_HISTORY)?;
            if source.times.economic.0 != event.economic_at {
                continue;
            }
            let ordinal = ordinal
                .filter(|_| source.at.ts.0 == event.economic_at)
                .ok_or(FUNDING_CAUSAL_HISTORY)?;
            through = through.max(Some((ordinal, id)));
        }
        Ok(through)
    }

    // A new trade from before a sealed fixing would require an explicit
    // entitlement restatement. Do not rewind a payment or reject a genuine
    // later trade, a duplicate report, or an authorized correction here.
    pub(super) fn validate_recorded_fill_cutoff(
        &self,
        op: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        if op.economic_at >= op.available_at || self.state.entitlements.is_empty() {
            return Ok(());
        }
        let Some((account, instrument, side, _, _)) = op.kind.position_fill() else {
            return Ok(());
        };
        let key = position_key_v1(account, instrument, side)?;
        for (&id, entitlement) in &self.state.entitlements {
            if (entitlement.account, entitlement.instrument) != key {
                continue;
            }
            match self
                .funding_fixing_clock(id)
                .ok_or(FUNDING_CAUSAL_HISTORY)?
            {
                FundingFixingClock::Exact(at) if op.economic_at < at => {
                    return Err(LATE_PRIOR_FILL);
                }
                FundingFixingClock::AtOrBefore(at) if op.economic_at < at => {
                    return Err(FUNDING_CAUSAL_HISTORY);
                }
                _ => {}
            }
        }
        Ok(())
    }

    pub(super) fn funding_position_lots(
        &self,
        event: &CarryEventV1,
        position: (AccountId, InstrumentId, PositionSideV1),
        through: Option<usize>,
    ) -> FinancialResult<i64> {
        let history = self.imported_funding_history();
        let (account, instrument, side) = position;
        let Some(through) = through else {
            return if side == PositionSideV1::Net {
                self.account.position_lots_before_with_history(
                    account,
                    instrument,
                    event.economic_at,
                    event.available_at,
                    history,
                )
            } else {
                self.account.position_lots_before_by_side_with_history(
                    account,
                    instrument,
                    side,
                    event.economic_at,
                    event.available_at,
                    history,
                )
            };
        };

        let recorded = self.recorded_root_events(|row| row.available_at == event.economic_at);
        self.account.position_lots_at_funding_fixing(
            position,
            (event.economic_at, event.available_at),
            history,
            Some(&|operation| {
                // A delayed prior fill is outside the certified exchange
                // prefix. Neither dropping it nor backfilling it is justified.
                let prior_fill = operation.economic_at < event.economic_at
                    && operation.kind.position_fill().is_some();
                if prior_fill && operation.available_at > event.economic_at {
                    return Err(LATE_PRIOR_FILL);
                }
                if operation.available_at != event.economic_at {
                    return Ok(operation.available_at < event.economic_at);
                }
                let (id, _) = self
                    .financial_root_source(operation, &recorded)
                    .ok_or(FUNDING_CAUSAL_HISTORY)?;
                let (source, Some(ordinal)) = self
                    .clock
                    .registered_dispatch_v1(id)
                    .ok_or(FUNDING_CAUSAL_HISTORY)?
                else {
                    return Err(FUNDING_CAUSAL_HISTORY);
                };
                if source.actor != ActorV1::Exchange
                    || source.times.available.0 != operation.available_at
                {
                    return Err(FUNDING_CAUSAL_HISTORY);
                }
                // A report at the fixing tick may still follow its anchor.
                if prior_fill && ordinal > through {
                    return Err(LATE_PRIOR_FILL);
                }
                Ok(ordinal <= through)
            }),
        )
    }

    pub(crate) fn refresh_share_values(&mut self) -> FinancialResult<()> {
        Self::update_shares(&self.state, &mut self.frame, &self.fx_validity)
    }
    pub(super) fn update_shares(
        state: &CarryStateV1,
        frame: &mut FinancialValuationFrameV1,
        validity: &std::collections::BTreeMap<quantbt_domain::ids::CurrencyId, FxValidityV1>,
    ) -> FinancialResult<()> {
        for (&asset, &(underlying, ratio, available_at, revision)) in &state.share_ratios {
            if asset == underlying || state.share_ratios.contains_key(&underlying) {
                return Err(FinancialErrorV1::InvalidInput(
                    "nested/cyclic share ratio unsupported",
                ));
            }
            if validity
                .get(&asset)
                .is_some_and(|row| row.invalid_reason.is_some())
            {
                frame.fx_to_reporting[asset.0 as usize] = None;
                continue;
            }
            let ratio = decimal_float(ratio)?;
            frame.fx_to_reporting[asset.0 as usize] = frame
                .fx_to_reporting
                .get(underlying.0 as usize)
                .copied()
                .flatten()
                .map(|price| FinancialPriceV1 {
                    value: price.value * ratio,
                    available_at: price.available_at.max(available_at),
                    revision: price.revision ^ u64::from(revision),
                    ..price
                });
        }
        Ok(())
    }
    pub(crate) fn income(
        &self,
        event: &CarryEventV1,
        state: &mut CarryStateV1,
        frame: &mut FinancialValuationFrameV1,
        operations: &mut Vec<FinancialOperationV1>,
        trace: &mut CarryTraceV1,
    ) -> FinancialResult<bool> {
        use CarryActionV1 as A;
        use FinancialOperationKindV1 as K;
        match &event.action {
            A::ImportProductLifecycleV1(handoff) => {
                handoff.install(self, state, event)?;
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::ImportDormantProductClaimsV1(_) => {
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::ImportFundingV1(handoff) => {
                handoff.install(self, state, event)?;
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::ImportFundingWithHistoryV2(handoff) => {
                handoff.install(self, state, event)?;
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::ImportFundingWithProofV3(handoff) => {
                handoff.install(self, state, event)?;
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::FundingEstimate {
                account,
                instrument,
                rate,
            } => {
                let spec = self
                    .account
                    .plan
                    .instruments
                    .get(instrument.0 as usize)
                    .ok_or(FinancialErrorV1::UnknownInstrument)?;
                self.balance(*account, spec.settlement)?;
                state
                    .estimates
                    .insert((*account, *instrument), (event.available_at, *rate));
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::FundingEntitlement {
                account,
                instrument,
                requested_lots,
                reference,
            }
            | A::FundingEntitlementBySide {
                account,
                instrument,
                requested_lots,
                reference,
                ..
            } => {
                let position_side = match &event.action {
                    A::FundingEntitlementBySide { position_side, .. }
                        if *position_side != PositionSideV1::Net =>
                    {
                        *position_side
                    }
                    A::FundingEntitlement { .. }
                        if !self.account.has_hedge_position(*account, *instrument)? =>
                    {
                        PositionSideV1::Net
                    }
                    _ => {
                        return Err(FinancialErrorV1::InvalidInput(
                            "funding entitlement must explicitly target the physical position side",
                        ));
                    }
                };
                let spec = self
                    .account
                    .plan
                    .instruments
                    .get(instrument.0 as usize)
                    .ok_or(FinancialErrorV1::UnknownInstrument)?;
                self.balance(*account, spec.settlement)?;
                let inverse_binance = spec.product == FinancialProductV1::Inverse
                    && self
                        .order_execution
                        .as_ref()
                        .and_then(|owner| owner.risk.as_ref())
                        .is_some_and(|risk| {
                            risk.profiles.iter().any(|profile| {
                                profile.account == *account && profile.method.is_binance_account()
                            })
                        });
                if (spec.product != FinancialProductV1::Linear && !inverse_binance)
                    || decimal_float(*reference)? <= 0.0
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "funding needs a qualified futures entitlement and positive reference",
                    ));
                }
                let key = position_key_v1(*account, *instrument, position_side)?;
                let lots = if event.available_at == event.economic_at {
                    self.account
                        .position(*account, *instrument, position_side)?
                        .lots
                } else if let Some(lots) = self.imported_funding_lots(event.event_id)? {
                    lots
                } else {
                    let through = self
                        .funding_causal_prefix(event)?
                        .map(|(ordinal, _)| ordinal);
                    self.funding_position_lots(
                        event,
                        (*account, *instrument, position_side),
                        through,
                    )?
                };
                state.entitlements.insert(
                    event.event_id,
                    FundingEntitlementV1 {
                        account: *account,
                        instrument: key.1,
                        lots,
                        requested_lots: *requested_lots,
                        reference: *reference,
                        paid: false,
                    },
                );
                trace.account = Some(*account);
                trace.currency = Some(spec.settlement);
                trace.eligible_count = lots;
                trace.requested_count = *requested_lots;
            }
            A::FundingPayment { entitlement, rate } => {
                let source = state.entitlements.get_mut(entitlement).ok_or(
                    FinancialErrorV1::InvalidInput("missing funding entitlement"),
                )?;
                if source.paid {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                // Modeled BAR posting uses the seal; funding orders against the original fixing.
                let economic_at = self
                    .economic
                    .get(&event.event_id)
                    .map_or(event.economic_at, |row| row.economic_at);
                self.funding_fixing_clock(*entitlement)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "funding payment requires the proved fixing clock",
                    ))?
                    .validate_payment(economic_at)?;
                self.validate_imported_payment_owner(economic_at)?;
                let (_, instrument, _) =
                    split_position_key_v1((source.account, source.instrument))?;
                let instrument = &self.account.plan.instruments[instrument.0 as usize];
                let spec = self.spec(instrument.settlement)?;
                let count = funding_payment_count(instrument, spec, source, *rate)?;
                if count != 0 {
                    operations.push(Self::operation(
                        event,
                        0,
                        K::SettledCashflow {
                            account: source.account,
                            amount: ResourceAmountV1 {
                                currency: instrument.settlement,
                                count,
                            },
                            channel: SettledCashflowChannelV1::Funding,
                        },
                    )?);
                }
                source.paid = true;
                state.funding_payments.insert(
                    event.event_id,
                    FundingPaymentStateV1 {
                        entitlement: *entitlement,
                        amount: count,
                        revision: event.revision,
                    },
                );
                trace.account = Some(source.account);
                trace.currency = Some(instrument.settlement);
                trace.eligible_count = source.lots;
                trace.requested_count = source.requested_lots;
                trace.amount_count = count;
            }
            A::FundingCorrection { payment, rate } => {
                let economic_at = self
                    .economic
                    .get(&event.event_id)
                    .map_or(event.economic_at, |row| row.economic_at);
                self.validate_funding_correction_authority(*payment, economic_at)?;
                let old = state
                    .funding_payments
                    .get_mut(payment)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown funding payment"))?;
                if event.revision
                    != old
                        .revision
                        .checked_add(1)
                        .ok_or(FinancialErrorV1::Overflow)?
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "funding correction revision",
                    ));
                }
                let source = &state.entitlements[&old.entitlement];
                let (_, instrument, _) =
                    split_position_key_v1((source.account, source.instrument))?;
                let instrument = &self.account.plan.instruments[instrument.0 as usize];
                let spec = self.spec(instrument.settlement)?;
                let corrected = funding_payment_count(instrument, spec, source, *rate)?;
                let delta = corrected
                    .checked_sub(old.amount)
                    .ok_or(FinancialErrorV1::Overflow)?;
                if delta != 0 {
                    operations.push(Self::operation(
                        event,
                        0,
                        K::SettledCashflow {
                            account: source.account,
                            amount: ResourceAmountV1 {
                                currency: instrument.settlement,
                                count: delta,
                            },
                            channel: SettledCashflowChannelV1::Funding,
                        },
                    )?);
                }
                old.amount = corrected;
                old.revision = event.revision;
                trace.account = Some(source.account);
                trace.currency = Some(instrument.settlement);
                trace.eligible_count = source.lots;
                trace.requested_count = source.requested_lots;
                trace.amount_count = delta;
            }
            A::YieldAccrual {
                holder,
                asset,
                recipient,
                reward,
                per_unit,
                include_locked,
                include_reserved,
            } => {
                if event.economic_at != event.available_at {
                    return Err(FinancialErrorV1::InvalidInput(
                        "late yield requires a qualified historical entitlement",
                    ));
                }
                let b = self.balance(*holder, *asset)?;
                self.balance(*recipient, *reward)?;
                let count = add(
                    b.available.max(0),
                    add(
                        if *include_locked { b.locked } else { 0 },
                        if *include_reserved { b.reserved } else { 0 },
                    )?,
                )?;
                let received =
                    scaled_count(self.spec(*asset)?, count, *per_unit, self.spec(*reward)?)?;
                if received < 0 {
                    return Err(FinancialErrorV1::InvalidInput(
                        "negative distribution requires explicit loss contract",
                    ));
                }
                if received > 0 {
                    operations.push(Self::operation(
                        event,
                        0,
                        K::AccrueReceivable {
                            account: *recipient,
                            amount: ResourceAmountV1 {
                                currency: *reward,
                                count: received,
                            },
                        },
                    )?);
                    state.claims.insert(
                        event.event_id,
                        IncomeClaimV1 {
                            account: *recipient,
                            currency: *reward,
                            remaining: received,
                        },
                    );
                }
                trace.account = Some(*recipient);
                trace.currency = Some(*reward);
                trace.eligible_count = count;
                trace.amount_count = received;
            }
            A::ClaimPayment { claim, count } => {
                let source = state
                    .claims
                    .get_mut(claim)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown income claim"))?;
                if *count <= 0 || *count > source.remaining {
                    return Err(FinancialErrorV1::InvalidInput("claim payment amount"));
                }
                operations.push(Self::operation(
                    event,
                    0,
                    K::SettleReceivable {
                        account: source.account,
                        amount: ResourceAmountV1 {
                            currency: source.currency,
                            count: *count,
                        },
                    },
                )?);
                source.remaining -= *count;
                trace.account = Some(source.account);
                trace.currency = Some(source.currency);
                trace.amount_count = *count;
            }
            A::Rebase {
                account,
                asset,
                ratio,
                include_locked,
            } => {
                if event.economic_at != event.available_at {
                    return Err(FinancialErrorV1::InvalidInput(
                        "late rebase requires a qualified historical entitlement",
                    ));
                }
                let b = self.balance(*account, *asset)?;
                if b.reserved != 0
                    || b.principal != 0
                    || b.interest != 0
                    || b.available < 0
                    || decimal_float(*ratio)? < 0.0
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "rebase reserved units/native debt needs qualified profile",
                    ));
                }
                let spec = self.spec(*asset)?;
                let available_delta = scaled_count(spec, b.available, *ratio, spec)?
                    .checked_sub(b.available)
                    .ok_or(FinancialErrorV1::Overflow)?;
                let locked_delta = if *include_locked {
                    let mut old_claimed = 0;
                    let mut new_claimed = 0;
                    for redemption in state
                        .redemptions
                        .values_mut()
                        .filter(|r| r.account == *account && r.asset == *asset)
                    {
                        old_claimed = add(old_claimed, redemption.locked)?;
                        redemption.locked = scaled_count(spec, redemption.locked, *ratio, spec)?;
                        new_claimed = add(new_claimed, redemption.locked)?;
                    }
                    if old_claimed > b.locked {
                        return Err(FinancialErrorV1::InvalidInput(
                            "redemption custody exceeds locked balance",
                        ));
                    }
                    // Round per identified custody component, including the
                    // unallocated remainder, never an unreported residual.
                    add(
                        new_claimed,
                        scaled_count(spec, b.locked - old_claimed, *ratio, spec)?,
                    )?
                    .checked_sub(b.locked)
                    .ok_or(FinancialErrorV1::Overflow)?
                } else {
                    0
                };
                operations.push(Self::operation(
                    event,
                    0,
                    K::InventoryTransform {
                        account: *account,
                        currency: *asset,
                        available_delta,
                        locked_delta,
                    },
                )?);
                trace.account = Some(*account);
                trace.currency = Some(*asset);
                trace.eligible_count = b.available;
                trace.amount_count = add(available_delta, locked_delta)?;
            }
            A::ShareRatio {
                asset,
                underlying,
                ratio,
            } => {
                self.spec(*asset)?;
                self.spec(*underlying)?;
                if decimal_float(*ratio)? <= 0.0 {
                    return Err(FinancialErrorV1::InvalidInput("nonpositive share ratio"));
                }
                state.share_ratios.insert(
                    *asset,
                    (*underlying, *ratio, event.available_at, event.revision),
                );
                Self::update_shares(state, frame, &self.fx_validity)?;
                trace.currency = Some(*asset);
                trace.disposition = CarryDispositionV1::Observation;
            }
            _ => return self.price_observation(event, state, frame, trace),
        }
        Ok(true)
    }

    pub(in crate::account::carry) fn price_observation(
        &self,
        event: &CarryEventV1,
        state: &CarryStateV1,
        frame: &mut FinancialValuationFrameV1,
        trace: &mut CarryTraceV1,
    ) -> FinancialResult<bool> {
        self.price_observation_with_validity(event, state, frame, trace, &self.fx_validity)
    }
    pub(super) fn price_observation_with_validity(
        &self,
        event: &CarryEventV1,
        state: &CarryStateV1,
        frame: &mut FinancialValuationFrameV1,
        trace: &mut CarryTraceV1,
        validity: &std::collections::BTreeMap<quantbt_domain::ids::CurrencyId, FxValidityV1>,
    ) -> FinancialResult<bool> {
        match &event.action {
            CarryActionV1::FxObservation {
                asset,
                value,
                maximum_age_ns,
            } => {
                self.spec(*asset)?;
                if !value.is_finite() || *value <= 0.0 || *maximum_age_ns < 0 {
                    return Err(FinancialErrorV1::InvalidInput("FX observation"));
                }
                frame.fx_to_reporting[asset.0 as usize] = Some(FinancialPriceV1 {
                    value: *value,
                    economic_at: event.economic_at,
                    available_at: event.available_at,
                    revision: u64::from(event.revision),
                    maximum_age_ns: *maximum_age_ns,
                });
                Self::update_shares(state, frame, validity)?;
                trace.currency = Some(*asset);
                trace.disposition = CarryDispositionV1::Observation;
            }
            CarryActionV1::MarkObservation {
                instrument,
                value,
                maximum_age_ns,
            } => {
                let spec = self
                    .account
                    .plan
                    .instruments
                    .get(instrument.0 as usize)
                    .ok_or(FinancialErrorV1::UnknownInstrument)?;
                if !spec.accepts_price(*value) || *maximum_age_ns < 0 {
                    return Err(FinancialErrorV1::InvalidInput("mark observation"));
                }
                frame.instrument_marks[instrument.0 as usize] = Some(FinancialPriceV1 {
                    value: *value,
                    economic_at: event.economic_at,
                    available_at: event.available_at,
                    revision: u64::from(event.revision),
                    maximum_age_ns: *maximum_age_ns,
                });
                trace.disposition = CarryDispositionV1::Observation;
            }
            _ => return Ok(false),
        }
        Ok(true)
    }
}
