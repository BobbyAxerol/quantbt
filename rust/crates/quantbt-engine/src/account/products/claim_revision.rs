//! The product owner binds an actual claim to one atomic native journal entry.
use crate::account::{carry::*, native_currency::*, products::*};

impl CarrySessionV1 {
    pub(crate) fn revise_product_claim_v2(
        &self,
        event: &CarryEventV1,
        settlement: u64,
        revised_total: i64,
        state: &mut CarryStateV1,
        ops: &mut Vec<FinancialOperationV1>,
        row: &mut ProductTraceV1,
    ) -> FinancialResult<()> {
        let claim = state
            .products
            .claims
            .get_mut(&settlement)
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        if !event.fees.is_empty()
            || event.revision
                != claim
                    .revision
                    .checked_add(1)
                    .ok_or(FinancialErrorV1::Overflow)?
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let origin = self
            .account()
            .product_settlement_origin_v2(settlement)
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        let paid = i128::from(claim.amount) - i128::from(claim.remaining);
        let remaining = i64::try_from(i128::from(revised_total) - paid)
            .map_err(|_| FinancialErrorV1::Overflow)?;
        let delta = i64::try_from(i128::from(revised_total) - i128::from(claim.amount))
            .map_err(|_| FinancialErrorV1::Overflow)?;
        ops.push(Self::operation(
            event,
            0,
            FinancialOperationKindV1::PendingSettlementRevisionV2 {
                account: claim.account,
                instrument: claim.instrument,
                settlement_operation_id: origin.operation_id,
                settlement_id: settlement,
                currency: claim.currency,
                previous_total: claim.amount,
                revised_total,
                previous_remaining: claim.remaining,
                revised_remaining: remaining,
            },
        )?);
        claim.amount = revised_total;
        claim.remaining = remaining;
        claim.revision = event.revision;
        row.account = Some(claim.account);
        row.instrument = Some(claim.instrument);
        row.currency = claim.currency;
        row.action = 8;
        row.amount = delta;
        row.remaining = remaining;
        row.fixing = settlement;
        Ok(())
    }
}
