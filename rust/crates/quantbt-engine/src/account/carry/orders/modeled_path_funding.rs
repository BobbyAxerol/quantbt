//! Authored funding on the same native ledger as the modeled BAR path.

use super::modeled_path_suffix::Source;
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::OrderActionV1, liquidity_v1::LiquidityEventKindV1},
};

const FUNDING: FinancialErrorV1 = FinancialErrorV1::InvalidInput("MODELED_BAR_FUNDING_SOURCE");

pub(super) fn validate_modeled_funding_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
    open: i64,
    end: i64,
) -> FinancialResult<()> {
    const MINUTE: i128 = 60_000_000_000;
    let minute = |at: i64| {
        let offset = i128::from(at) - i128::from(open);
        ((open..end).contains(&at) && offset % MINUTE != 0).then_some(offset / MINUTE)
    };
    let mut entitlement = None;
    let mut payment = None;
    for event in &bundle.events {
        match &event.action {
            CarryActionV1::FundingEntitlement {
                account,
                instrument,
                reference,
                ..
            } => {
                if entitlement.replace(event).is_some()
                    || *account != request.plan.accounts[0]
                    || instrument.0 != 0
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
                {
                    return Err(FUNDING);
                }
            }
            _ => continue,
        }
        if minute(event.available_at).is_none()
            || event.economic_at > event.available_at
            || event.received_at < event.available_at
            || event.microstep != 0
            || event.revision != 0
            || !event.fees.is_empty()
        {
            return Err(FUNDING);
        }
    }
    if let Some((paid, id)) = payment
        && entitlement.is_none_or(|source| {
            source.event_id != id
                || source.available_at >= paid.economic_at
                || minute(source.available_at) != minute(paid.available_at)
        })
    {
        return Err(FUNDING);
    }
    if payment.is_none()
        && let Some(offset) = entitlement.and_then(|source| minute(source.available_at))
        && i128::from(request.valuation.as_of) >= i128::from(open) + (offset + 1) * MINUTE
    {
        // A cumulative prefix may include the entitlement on its own until
        // the minute seals. After close the modeled pair must be complete.
        return Err(FUNDING);
    }
    Ok(())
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
        self.economic.values().find_map(|row| {
            (matches!(row.action, CarryActionV1::FundingPayment { .. })
                && (open..bar.available_at).contains(&row.available_at))
            .then_some(row.received_at)
        })
    }

    pub(super) fn execute_modeled_funding(
        &mut self,
        source: &Source,
        source_event: u64,
    ) -> FinancialResult<()> {
        let mut row = self.modeled_risk_input(source, source_event)?.clone();
        match row.action {
            CarryActionV1::FundingEntitlement { .. } => {
                if self.state.entitlements.contains_key(&source_event) {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
            }
            CarryActionV1::FundingPayment { .. } => {}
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
