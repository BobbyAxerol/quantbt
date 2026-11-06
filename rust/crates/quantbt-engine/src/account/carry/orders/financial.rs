//! Order proposals use the existing financial journal and product guards.
//! Effects are observable only after commit; no order-side cash/PnL book.

use crate::account::{carry::*, native_currency::*};
use std::collections::BTreeSet;

pub(super) struct PreparedOrderFinancialV1 {
    pub preview: FinancialPreviewV1,
    state: CarryStateV1,
    clock_dispatches: usize,
}

impl CarrySessionV1 {
    pub(super) fn prepare_order_financial(
        &self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<PreparedOrderFinancialV1> {
        let mut state = self.state.clone();
        let mut positions = BTreeSet::new();
        for operation in operations {
            match operation.kind {
                FinancialOperationKindV1::SpotFill { .. }
                | FinancialOperationKindV1::Reserve(_)
                | FinancialOperationKindV1::Release { .. }
                | FinancialOperationKindV1::Fee { .. }
                | FinancialOperationKindV1::Correction { .. } => (),
                FinancialOperationKindV1::PositionFill {
                    account,
                    instrument,
                    ..
                } => {
                    // This08 matcher is single-price.09 adds a multi-depth
                    // financial packet with per-operation basis observation.
                    if !positions.insert((account, instrument)) {
                        return Err(FinancialErrorV1::InvalidInput(
                            "multi-price position packet requires qualified basis observer",
                        ));
                    }
                }
                _ => {
                    return Err(FinancialErrorV1::InvalidInput(
                        "unsupported order financial operation",
                    ));
                }
            }
            self.validate_financial_dependency(operation)?;
            self.update_trade_basis(&mut state, operation)?;
        }
        let preview = self
            .account
            .preview_batch(operations, mode, FinancialFaultV1::None)?;
        Ok(PreparedOrderFinancialV1 {
            preview,
            state,
            clock_dispatches: self.clock.dispatched_count(),
        })
    }

    pub(super) fn commit_order_financial(
        &mut self,
        packet: PreparedOrderFinancialV1,
    ) -> FinancialResult<FinancialEffectsV1> {
        if packet.clock_dispatches != self.clock.dispatched_count() {
            return Err(FinancialErrorV1::StalePreview);
        }
        let (_, effects) = self
            .account
            .commit_observed(packet.preview, FinancialFaultV1::None)?;
        self.state = packet.state;
        Ok(effects)
    }
}

/// Required native spending is derived from the very same financial preview,
/// including output-paid fees, third assets and directed currency rounding.
pub(super) fn required_spending(
    effects: &FinancialEffectsV1,
) -> FinancialResult<Vec<ResourceAmountV1>> {
    let mut resources = Vec::new();
    for effect in &effects.balances {
        let debit = i128::from(effect.before.available) - i128::from(effect.after.available);
        if debit > 0 {
            resources.push(ResourceAmountV1 {
                currency: effect.key.1,
                count: i64::try_from(debit).map_err(|_| FinancialErrorV1::Overflow)?,
            });
        }
    }
    Ok(resources)
}
