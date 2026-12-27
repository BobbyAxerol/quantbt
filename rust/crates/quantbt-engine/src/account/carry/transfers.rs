use super::{CarrySessionV1, math::scaled_count, types::*};
use crate::account::native_currency::*;
use crate::orders::execution_v1::OrderInstrumentKindV1;

impl CarrySessionV1 {
    pub(crate) fn transfers(
        &self,
        event: &CarryEventV1,
        state: &mut CarryStateV1,
        operations: &mut Vec<FinancialOperationV1>,
        trace: &mut CarryTraceV1,
    ) -> FinancialResult<bool> {
        use CarryActionV1 as A;
        use FinancialOperationKindV1 as K;
        match &event.action {
            A::WithdrawalPermission {
                account,
                currency,
                enabled,
            } => {
                self.balance(*account, *currency)?;
                state.withdrawals.insert((*account, *currency), *enabled);
                trace.account = Some(*account);
                trace.currency = Some(*currency);
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::TransferRequest {
                from,
                to,
                currency,
                count,
            } => {
                let b = self.balance(*from, *currency)?;
                self.balance(*to, *currency)?;
                if *count <= 0 || from == to {
                    return Err(FinancialErrorV1::InvalidInput("transfer request"));
                }
                trace.account = Some(*from);
                trace.currency = Some(*currency);
                trace.requested_count = *count;
                // The spot-only session already stages changes against live
                // wallet holds. An incidental funding position is not itself
                // a margin contract on that cash inventory.
                let spot_custody = self.order_execution.as_ref().is_some_and(|orders| {
                    orders.risk.is_none()
                        && !orders.bindings.is_empty()
                        && orders.bindings.values().all(|binding| {
                            matches!(binding.kind, OrderInstrumentKindV1::Spot { .. })
                        })
                });
                if !state
                    .withdrawals
                    .get(&(*from, *currency))
                    .copied()
                    .unwrap_or(true)
                    || b.available < *count
                    // This route has no live collateral release authorization.
                    // A terminal risk snapshot cannot underwrite a withdrawal.
                    || (self.mode == FinancialAdmissionV1::ModelProposal
                        && !spot_custody
                        && self.account.state().positions.iter().any(|((account, _), pos)| {
                            account == from && pos.lots != 0
                        }))
                {
                    trace.disposition = CarryDispositionV1::Rejected;
                } else {
                    operations.push(Self::operation(
                        event,
                        0,
                        K::TransferPending(FinancialTransferClaimV1 {
                            claim_id: event.event_id,
                            from: *from,
                            to: *to,
                            amount: ResourceAmountV1 {
                                currency: *currency,
                                count: *count,
                            },
                        }),
                    )?);
                    trace.amount_count = *count;
                }
            }
            A::TransferCredit { request, count } | A::TransferReturn { request, count } => {
                let claim = self
                    .account
                    .state()
                    .transfer_claims
                    .get(request)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown pending transfer"))?;
                if *count <= 0 || *count > claim.amount.count {
                    return Err(FinancialErrorV1::InvalidInput("partial transfer count"));
                }
                trace.account = Some(claim.from);
                trace.currency = Some(claim.amount.currency);
                trace.amount_count = *count;
                operations.push(Self::operation(
                    event,
                    0,
                    if matches!(event.action, A::TransferCredit { .. }) {
                        K::SettleTransfer {
                            claim_id: *request,
                            count: *count,
                        }
                    } else {
                        K::ReturnTransfer {
                            claim_id: *request,
                            count: *count,
                        }
                    },
                )?);
            }
            A::RedeemRequest {
                account,
                asset,
                output,
                count,
                ratio,
                expires_at,
                capacity,
                minimum,
            } => {
                let b = self.balance(*account, *asset)?;
                self.balance(*account, *output)?;
                if *count <= 0
                    || *capacity < 0
                    || *minimum <= 0
                    || *count < *minimum
                    || asset == output
                    || decimal_float(*ratio)? <= 0.0
                    || *expires_at < event.available_at
                {
                    return Err(FinancialErrorV1::InvalidInput("redemption terms/quote"));
                }
                trace.account = Some(*account);
                trace.currency = Some(*asset);
                trace.requested_count = *count;
                if b.available < *count
                    || !state
                        .withdrawals
                        .get(&(*account, *asset))
                        .copied()
                        .unwrap_or(true)
                {
                    trace.disposition = CarryDispositionV1::Rejected;
                } else {
                    operations.push(Self::operation(
                        event,
                        0,
                        K::Lock {
                            account: *account,
                            amount: ResourceAmountV1 {
                                currency: *asset,
                                count: *count,
                            },
                        },
                    )?);
                    state.redemptions.insert(
                        event.event_id,
                        RedemptionV1 {
                            account: *account,
                            asset: *asset,
                            output: *output,
                            ratio: *ratio,
                            expires_at: *expires_at,
                            minimum: *minimum,
                            requested: *count,
                            locked: *count,
                            pending: 0,
                            paid: 0,
                            capacity_remaining: *capacity,
                            canceled: false,
                        },
                    );
                    trace.amount_count = *count;
                }
            }
            A::RedeemAccept {
                request,
                input_count,
            } => {
                let r = state
                    .redemptions
                    .get_mut(request)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown redemption"))?;
                trace.account = Some(r.account);
                trace.currency = Some(r.output);
                trace.requested_count = *input_count;
                if *input_count <= 0 {
                    return Err(FinancialErrorV1::InvalidInput("redemption partial amount"));
                }
                if r.canceled
                    || event.available_at > r.expires_at
                    || *input_count > r.locked
                    || *input_count > r.capacity_remaining
                    || *input_count < r.minimum
                {
                    trace.disposition = CarryDispositionV1::Rejected;
                } else {
                    let count = scaled_count(
                        self.spec(r.asset)?,
                        *input_count,
                        r.ratio,
                        self.spec(r.output)?,
                    )?;
                    if count <= 0 {
                        trace.disposition = CarryDispositionV1::Rejected;
                    } else {
                        operations.push(Self::operation(
                            event,
                            0,
                            K::AssetConversion {
                                account: r.account,
                                input: ResourceAmountV1 {
                                    currency: r.asset,
                                    count: *input_count,
                                },
                                output: ResourceAmountV1 {
                                    currency: r.output,
                                    count,
                                },
                                from_locked: true,
                                to_receivable: true,
                            },
                        )?);
                        r.locked -= *input_count;
                        r.capacity_remaining -= *input_count;
                        r.pending = add(r.pending, count)?;
                        trace.eligible_count = *input_count;
                        trace.amount_count = count;
                    }
                }
            }
            A::RedeemPayment {
                request,
                output_count,
            } => {
                let r = state
                    .redemptions
                    .get_mut(request)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown redemption"))?;
                if *output_count <= 0 || *output_count > r.pending {
                    return Err(FinancialErrorV1::InvalidInput("redemption payment"));
                }
                operations.push(Self::operation(
                    event,
                    0,
                    K::SettleReceivable {
                        account: r.account,
                        amount: ResourceAmountV1 {
                            currency: r.output,
                            count: *output_count,
                        },
                    },
                )?);
                r.pending -= *output_count;
                r.paid = add(r.paid, *output_count)?;
                trace.account = Some(r.account);
                trace.currency = Some(r.output);
                trace.amount_count = *output_count;
            }
            A::RedeemCancel { request } => {
                let r = state
                    .redemptions
                    .get_mut(request)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown redemption"))?;
                if r.canceled {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                if r.locked > 0 {
                    operations.push(Self::operation(
                        event,
                        0,
                        K::Unlock {
                            account: r.account,
                            amount: ResourceAmountV1 {
                                currency: r.asset,
                                count: r.locked,
                            },
                        },
                    )?);
                }
                trace.account = Some(r.account);
                trace.currency = Some(r.asset);
                trace.amount_count = r.locked;
                r.locked = 0;
                r.canceled = true;
            }
            _ => return Ok(false),
        }
        Ok(true)
    }
}
