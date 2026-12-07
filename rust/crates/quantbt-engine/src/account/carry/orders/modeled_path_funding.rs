//! Authored funding on the same native ledger as the modeled BAR path.

use super::modeled_path_suffix::Source;
use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        execution_v1::{OrderActionV1, OrderCommandKindV1},
        liquidity_v1::{LiquidityEventKindV1, ModeledCrossMarketRosterV1},
    },
};
use quantbt_domain::ids::{AccountId, InstrumentId};
use std::collections::{BTreeMap, BTreeSet};

const FUNDING: FinancialErrorV1 = FinancialErrorV1::InvalidInput("MODELED_BAR_FUNDING_SOURCE");
const MAX_FUNDING_CORRECTIONS: u32 = 4;

pub(super) fn validate_modeled_funding_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
    open: i64,
    end: i64,
    shared_pool: bool,
    hedge: bool,
    owned: Option<ModeledCrossMarketRosterV1>,
) -> FinancialResult<()> {
    const MINUTE: i128 = 60_000_000_000;
    let minute = |at: i64| {
        let offset = i128::from(at) - i128::from(open);
        ((open..end).contains(&at) && offset % MINUTE != 0).then_some(offset / MINUTE)
    };
    let mut minutes = BTreeMap::new();
    let mut payments = BTreeMap::new();
    let mut corrections = BTreeMap::new();
    let fixing_owners: BTreeMap<_, _> = bundle
        .events
        .iter()
        .filter_map(|row| match row.action {
            CarryActionV1::FundingEntitlement {
                account,
                instrument,
                ..
            } if !hedge => Some((row.event_id, (account, instrument, PositionSideV1::Net))),
            CarryActionV1::FundingEntitlementBySide {
                account,
                instrument,
                position_side,
                ..
            } if hedge => Some((row.event_id, (account, instrument, position_side))),
            _ => None,
        })
        .collect();
    for event in &bundle.events {
        if !matches!(
            event.action,
            CarryActionV1::FundingEntitlement { .. }
                | CarryActionV1::FundingEntitlementBySide { .. }
                | CarryActionV1::FundingPayment { .. }
                | CarryActionV1::FundingCorrection { .. }
        ) {
            continue;
        }
        let offset = minute(event.available_at).ok_or(FUNDING)?;
        if event.economic_at > event.available_at
            || event.received_at < event.available_at
            || event.microstep != 0
            || !event.fees.is_empty()
        {
            return Err(FUNDING);
        }
        if let CarryActionV1::FundingCorrection { payment, .. } = event.action {
            if !(1..=MAX_FUNDING_CORRECTIONS).contains(&event.revision)
                || corrections
                    .insert((payment, event.revision), event)
                    .is_some()
            {
                return Err(FUNDING);
            }
            continue;
        }
        if event.revision != 0 {
            return Err(FUNDING);
        }
        let fixing = match event.action {
            CarryActionV1::FundingPayment { entitlement, .. } => entitlement,
            _ => event.event_id,
        };
        let &(owner, market, side) = fixing_owners.get(&fixing).ok_or(FUNDING)?;
        let (entitlement, payment) = minutes
            .entry((offset, owner, market, side as u8))
            .or_insert((None, None));
        match &event.action {
            CarryActionV1::FundingEntitlement {
                account,
                instrument,
                reference,
                ..
            }
            | CarryActionV1::FundingEntitlementBySide {
                account,
                instrument,
                reference,
                ..
            } => {
                if entitlement.replace(event).is_some()
                    || owned.map_or(
                        *account != request.plan.accounts[0] || instrument.0 != 0,
                        |markets| {
                            !is_funding_owner(
                                bundle,
                                markets,
                                request.plan.accounts[0],
                                *account,
                                *instrument,
                            )
                        },
                    )
                    || decimal_float(*reference)? <= 0.0
                    || !event.causes.is_empty()
                    || event.economic_at != event.available_at
                {
                    return Err(FUNDING);
                }
            }
            CarryActionV1::FundingPayment { entitlement, .. } => {
                if payment.replace((event, *entitlement)).is_some()
                    || event.causes.as_slice() != [*entitlement]
                    || payments.insert(event.event_id, event).is_some()
                {
                    return Err(FUNDING);
                }
            }
            _ => unreachable!(),
        }
    }
    for (&(payment, revision), &correction) in &corrections {
        let original = payments.get(&payment).copied().ok_or(FUNDING)?;
        let previous = if revision == 1 {
            if correction.causes.as_slice() != [payment] {
                return Err(FUNDING);
            }
            original
        } else {
            let previous = corrections
                .get(&(payment, revision - 1))
                .copied()
                .ok_or(FUNDING)?;
            if correction.causes.as_slice() != [payment, previous.event_id] {
                return Err(FUNDING);
            }
            previous
        };
        if previous.economic_at > correction.economic_at
            || minute(previous.available_at) >= minute(correction.available_at)
        {
            return Err(FUNDING);
        }
    }
    if shared_pool && !hedge && owned.is_none() && !minutes.is_empty() {
        let links = || {
            bundle.events.iter().filter_map(|event| match event.action {
                CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 {
                    arrival_at,
                    ..
                }) => Some((event.available_at, arrival_at)),
                _ => None,
            })
        };
        let arrival = links().map(|(_, arrival)| arrival).min().ok_or(FUNDING)?;
        let detection = links()
            .map(|(detection, _)| detection)
            .min()
            .ok_or(FUNDING)?;
        let (_, (entitlement, payment)) = minutes.first_key_value().ok_or(FUNDING)?;
        if request.plan.instruments.len() != 2
            || minutes.len() > 4
            || entitlement
                .is_none_or(|row| !(detection < row.available_at && row.available_at < arrival))
            || payment.is_some_and(|(row, _)| row.available_at >= arrival)
            || (request.valuation.as_of >= arrival && payment.is_none())
        {
            return Err(FUNDING);
        }
    }
    let mut funded_wallets = BTreeSet::new();
    if owned.is_some() && minutes.len() > 4 {
        return Err(FUNDING);
    }
    for ((offset, account, instrument, side), (entitlement, payment)) in minutes {
        if owned.is_some() {
            let asset = request
                .plan
                .instruments
                .get(instrument.0 as usize)
                .ok_or(FUNDING)?
                .settlement;
            let leg = hedge.then_some((instrument, side));
            if !funded_wallets.insert((offset, account, asset, leg)) {
                return Err(FUNDING);
            }
        }
        if let Some((paid, id)) = payment {
            if entitlement.is_none_or(|source| {
                source.event_id != id || source.available_at >= paid.economic_at
            }) {
                return Err(FUNDING);
            }
        } else if i128::from(request.valuation.as_of) >= i128::from(open) + (offset + 1) * MINUTE {
            // A cumulative prefix may include the entitlement on its own until
            // its minute seals. Earlier sealed pairs remain complete.
            return Err(FUNDING);
        }
    }
    Ok(())
}

fn is_funding_owner(
    bundle: &CarryBundleV1,
    markets: ModeledCrossMarketRosterV1,
    primary: AccountId,
    account: AccountId,
    instrument: InstrumentId,
) -> bool {
    let Some(symbol) = markets.symbols().nth(instrument.0 as usize) else {
        return false;
    };
    markets.trades(account, primary) && bundle.events.iter().any(|row| match &row.action {
        CarryActionV1::Order(OrderActionV1::Submit(command)) =>
            matches!(&command.kind, OrderCommandKindV1::Place(place) if place.account == account && place.symbol == symbol),
        CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(specs)) =>
            specs.iter().any(|spec| spec.template.account == account && spec.template.symbol == symbol),
        _ => false,
    })
}

pub(super) fn modeled_liquidity_open(source: &CarryEventV1) -> Option<i64> {
    let CarryActionV1::Order(OrderActionV1::Liquidity(row)) = &source.action else {
        return None;
    };
    match row.kind {
        LiquidityEventKindV1::ModeledBarPathV1 { open_at, .. } => Some(open_at),
        _ => None,
    }
}

impl CarrySessionV1 {
    pub(super) fn funding_publication_at(&self, bar: &CarryEventV1) -> Option<i64> {
        let open = modeled_liquidity_open(bar)?;
        if !self.modeled_maintenance_enabled() {
            return None;
        }
        let mut current = None;
        let mut prior = None;
        for row in self.economic.values().filter(|row| {
            matches!(
                row.action,
                CarryActionV1::FundingPayment { .. } | CarryActionV1::FundingCorrection { .. }
            ) && row.available_at < bar.available_at
        }) {
            if row.available_at < open {
                prior = prior.max(Some(row.received_at));
            } else {
                current = current.max(Some(row.received_at));
            }
        }
        // Even an unfunded bar can act on the residual lots and cash
        // of a prior close whose funding-dependent results remain private.
        current.max(prior)
    }

    pub(super) fn execute_modeled_funding(
        &mut self,
        source: &Source,
        source_event: u64,
    ) -> FinancialResult<()> {
        let mut row = self.modeled_risk_input(source, source_event)?.clone();
        match row.action {
            CarryActionV1::FundingEntitlement { .. }
            | CarryActionV1::FundingEntitlementBySide { .. } => {
                if self.state.entitlements.contains_key(&source_event) {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
            }
            CarryActionV1::FundingPayment { .. } | CarryActionV1::FundingCorrection { .. } => {}
            _ => return Err(FUNDING),
        }
        let bar = self.economic.get(&source.event_id).ok_or(FUNDING)?;
        // The original source node retains its economic and receive clocks.
        // At this visit the ledger contains only earlier touches and postings.
        // Booking uses the sealed modeled close, as do the fills in this minute.
        row.economic_at = source.close_at;
        row.available_at = source.close_at;
        row.received_at = row.received_at.max(self.nominal_model_receipt(bar)?);
        self.process_staged(&row, Some(self.state.clone()))
    }
}
