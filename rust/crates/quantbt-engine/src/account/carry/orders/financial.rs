//! Order proposals use the existing financial journal and product guards.
//! Effects are observable only after commit; no order-side cash/PnL book.

use crate::account::{carry::*, native_currency::*};
use std::collections::BTreeSet;

pub(super) struct PreparedOrderFinancialV1 {
    pub preview: FinancialPreviewV1,
    pub operation_effects: Vec<(u64, FinancialEffectsV1)>,
    state: CarryStateV1,
    clock_dispatches: usize,
}

impl CarrySessionV1 {
    /// Raw account facts cannot bypass an actual order's source/lifecycle
    /// correction protocol. That protocol commits both owners together.
    pub(in crate::account::carry) fn validate_raw_order_correction(
        &self,
        operation: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        if let FinancialOperationKindV1::Correction { target, .. } = &operation.kind
            && self.order_quota_active()
            && self.account.applied.get(target).is_some_and(|operation| {
                matches!(&operation.kind,
                FinancialOperationKindV1::Borrow { account, amount }
                | FinancialOperationKindV1::AccrueInterest { account, amount }
                if self.state.borrow.get(&(*account, amount.currency))
                    .is_some_and(|loan| loan.terms.law.order_quota().is_some()))
            })
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        if let FinancialOperationKindV1::Correction { target, .. } = &operation.kind
            && self.order_execution.as_ref().is_some_and(|owner| {
                owner
                    .execution_operations
                    .values()
                    .flatten()
                    .any(|(operation, root)| *target == *operation || *target == *root)
                    || self.imported_correction().is_some_and(|handoff| {
                        handoff
                            .links
                            .values()
                            .any(|(operation, root)| *target == *operation || *target == *root)
                    })
            })
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        Ok(())
    }

    pub(super) fn prepare_order_financial(
        &self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<PreparedOrderFinancialV1> {
        self.prepare_order_financial_inner(operations, mode, false, None)
    }

    pub(super) fn prepare_order_financial_observed(
        &self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
        credit: Option<BalanceKeyV1>,
    ) -> FinancialResult<PreparedOrderFinancialV1> {
        self.prepare_order_financial_inner(operations, mode, true, credit)
    }

    pub(super) fn prepare_quota_order_financial(
        &self,
        operations: &[FinancialOperationV1],
        key: BalanceKeyV1,
    ) -> FinancialResult<PreparedOrderFinancialV1> {
        self.prepare_order_financial_inner(
            operations,
            FinancialAdmissionV1::ModelProposal,
            false,
            Some(key),
        )
    }

    fn prepare_order_financial_inner(
        &self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
        capture_effects: bool,
        quota: Option<BalanceKeyV1>,
    ) -> FinancialResult<PreparedOrderFinancialV1> {
        if operations.len() == 1
            && self
                .modeled_correction_authority_v3(&operations[0])?
                .is_some()
        {
            self.validate_financial_dependency(&operations[0])?;
            if let Some(packet) =
                self.prepare_modeled_product_correction_v3(&operations[0], mode)?
            {
                let operation_effects = if capture_effects {
                    vec![(
                        operations[0].operation_id,
                        packet.preview.effects(&self.account)?,
                    )]
                } else {
                    Vec::new()
                };
                return Ok(PreparedOrderFinancialV1 {
                    preview: packet.preview,
                    operation_effects,
                    state: packet.state,
                    clock_dispatches: self.clock.dispatched_count(),
                });
            }
        } else if operations.len() > 1
            && operations.iter().any(|op| {
                self.modeled_correction_authority_v3(op)
                    .map_or(true, |authority| authority.is_some())
            })
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let mut state = self.state.clone();
        let mut positions = BTreeSet::new();
        let mut repeated_position = false;
        for operation in operations {
            match operation.kind {
                FinancialOperationKindV1::SpotFill { .. }
                | FinancialOperationKindV1::Reserve(_)
                | FinancialOperationKindV1::Release { .. }
                | FinancialOperationKindV1::Fee { .. }
                | FinancialOperationKindV1::Correction { .. } => (),
                FinancialOperationKindV1::AccrueInterest { account, amount }
                    if quota == Some((account, amount.currency)) => {}
                FinancialOperationKindV1::Borrow { account, amount }
                    if quota == Some((account, amount.currency)) =>
                {
                    let loan = state
                        .borrow
                        .get_mut(&(account, amount.currency))
                        .filter(|loan| {
                            loan.terms.law.order_quota().is_some()
                                || self.uses_okx_derivative_credit((account, amount.currency))
                        })
                        .ok_or(FinancialErrorV1::BorrowCapacity)?;
                    loan.accrued_through = operation.economic_at;
                }
                FinancialOperationKindV1::PositionFill {
                    account,
                    instrument,
                    ..
                } => {
                    if !positions.insert((account, instrument)) {
                        repeated_position = true;
                    }
                }
                FinancialOperationKindV1::PositionFillBySide {
                    account,
                    instrument,
                    position_side,
                    ..
                } => {
                    if !positions.insert(position_key_v1(account, instrument, position_side)?) {
                        repeated_position = true;
                    }
                }
                _ => {
                    return Err(FinancialErrorV1::InvalidInput(
                        "unsupported order financial operation",
                    ));
                }
            }
            self.validate_financial_dependency(operation)?;
        }
        let mut operation_effects = Vec::new();
        let has_correction = operations
            .iter()
            .any(|op| matches!(op.kind, FinancialOperationKindV1::Correction { .. }));
        let inherited = if has_correction {
            self.correction_account()?
        } else {
            None
        };
        let account = inherited.as_ref().unwrap_or(&self.account);
        let preview = if capture_effects || repeated_position {
            account.preview_batch_observed(
                operations,
                mode,
                FinancialFaultV1::None,
                &mut |operation, effects| {
                    if let FinancialOperationKindV1::PositionFill {
                        account,
                        instrument,
                        ..
                    } = operation.kind
                    {
                        let before = effects
                            .positions
                            .iter()
                            .find(|effect| effect.key == (account, instrument))
                            .ok_or(FinancialErrorV1::InvalidInput(
                                "missing per-operation position observation",
                            ))?
                            .before;
                        self.update_trade_basis_from_position(&mut state, operation, before)?;
                    }
                    if capture_effects {
                        operation_effects.push((operation.operation_id, effects));
                    }
                    Ok(())
                },
            )?
        } else {
            for operation in operations {
                self.update_trade_basis(&mut state, operation)?;
            }
            account.preview_batch(operations, mode, FinancialFaultV1::None)?
        };
        let preview = if inherited.is_some() {
            self.local_correction_preview(account, preview)?
        } else {
            preview
        };
        if has_correction {
            let projected = preview.effects(&self.account)?;
            self.bind_corrected_product_trade_basis(&mut state, operations, Some(&projected));
        }
        Ok(PreparedOrderFinancialV1 {
            preview,
            operation_effects,
            state,
            clock_dispatches: self.clock.dispatched_count(),
        })
    }

    pub(super) fn commit_order_financial(
        &mut self,
        packet: PreparedOrderFinancialV1,
    ) -> FinancialResult<FinancialEffectsV1> {
        self.commit_recorded_financial(packet, None)
    }

    pub(super) fn commit_recorded_financial(
        &mut self,
        packet: PreparedOrderFinancialV1,
        reduction: Option<u64>,
    ) -> FinancialResult<FinancialEffectsV1> {
        if packet.clock_dispatches != self.clock.dispatched_count() {
            return Err(FinancialErrorV1::StalePreview);
        }
        self.validate_revised_reduce_only(&packet.preview, reduction)?;
        let (_, effects) = self
            .account
            .commit_observed(packet.preview, FinancialFaultV1::None)?;
        self.state = packet.state;
        Ok(effects)
    }

    pub(super) fn install_order_transaction(&mut self, mut stage: Self) {
        // The private fork isolates preview tokens. Publishing it keeps the
        // live stream owner and the generations advanced by the transaction.
        stage.account.owner = self.account.owner;
        stage.order_execution.as_mut().expect("orders").owner = self.account.owner;
        *self = stage;
    }

    pub(super) fn prepare_order_correction_group(
        &self,
        corrections: &[FinancialOperationV1],
        reservations: &[FinancialOperationV1],
    ) -> FinancialResult<PreparedOrderFinancialV1> {
        for operation in corrections.iter().chain(reservations) {
            self.validate_financial_dependency(operation)?;
        }
        let (preview, mut state) =
            match self.prepare_modeled_product_correction_group_v3(corrections, reservations)? {
                Some(prepared) => prepared,
                None => {
                    let inherited = self.correction_account()?;
                    let account = inherited.as_ref().unwrap_or(&self.account);
                    let preview = account.preview_correction_group(
                        corrections,
                        reservations,
                        FinancialFaultV1::None,
                    )?;
                    (
                        self.local_correction_preview(account, preview)?,
                        self.state.clone(),
                    )
                }
            };
        let projected = preview.effects(&self.account)?;
        self.bind_corrected_product_trade_basis(&mut state, corrections, Some(&projected));
        Ok(PreparedOrderFinancialV1 {
            preview,
            operation_effects: Vec::new(),
            state,
            clock_dispatches: self.clock.dispatched_count(),
        })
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

#[cfg(test)]
mod product_revision_tests;
