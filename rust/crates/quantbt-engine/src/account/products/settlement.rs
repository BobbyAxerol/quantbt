use super::*;
use crate::account::{carry::*, native_currency::*};

impl CarrySessionV1 {
    pub(crate) fn product_settlement(
        &self,
        event: &CarryEventV1,
        action: &ProductActionV1,
        state: &mut CarryStateV1,
        _frame: &mut FinancialValuationFrameV1,
        ops: &mut Vec<FinancialOperationV1>,
        row: &mut ProductTraceV1,
    ) -> FinancialResult<()> {
        use FinancialOperationKindV1 as K;
        use ProductActionV1 as A;
        match action {
            A::Variation {
                account,
                instrument,
                fixing,
                pending,
            }
            | A::Expiry {
                account,
                instrument,
                fixing,
                pending,
            }
            | A::ExpiryRetireOrdersV1 {
                account,
                instrument,
                fixing,
                pending,
            }
            | A::Terminate {
                account,
                instrument,
                fixing,
                pending,
            } => {
                let p = state
                    .products
                    .profiles
                    .get(instrument)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "settlement before product definition",
                    ))?
                    .clone();
                let f = state
                    .products
                    .fixings
                    .get(fixing)
                    .ok_or(FinancialErrorV1::InvalidInput("missing official fixing"))?;
                let close = !matches!(action, A::Variation { .. });
                let terminate = matches!(action, A::Terminate { .. });
                if (!close || terminate)
                    && (f.economic_at != event.economic_at
                        || state
                            .products
                            .position_changed_at
                            .get(&(*account, *instrument))
                            .is_some_and(|at| {
                                *at > event.economic_at
                                    || (event.available_at > event.economic_at
                                        && *at == event.economic_at)
                            }))
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "late settlement requires unchanged qualified position vintage",
                    ));
                }
                if f.instrument != *instrument
                    || f.available_at > event.available_at
                    || state.products.closed.contains(&(*account, *instrument))
                    || (terminate && (!p.allow_early_termination || p.kind.option()))
                    || (!terminate
                        && close
                        && (event.economic_at < p.expires_at || !f.final_fixing))
                    || (!close && (event.economic_at >= p.expires_at || f.final_fixing))
                    || (!pending && event.available_at < p.earliest_payment && close)
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "settlement fixing/calendar/lifecycle contract",
                    ));
                }
                let d = &self.account.plan.instruments[instrument.0 as usize];
                if !close && d.product == FinancialProductV1::Premium {
                    return Err(FinancialErrorV1::InvalidInput(
                        "premium-paid option cannot cash vary",
                    ));
                }
                let pos = self
                    .account
                    .state()
                    .positions
                    .get(&(*account, *instrument))
                    .copied()
                    .unwrap_or_default();
                let count = payoff::settlement_count(
                    d,
                    &p,
                    pos.lots,
                    self.account.cost_basis((*account, *instrument))?.as_ref(),
                    f.value,
                    close,
                    self.spec(p.settlement)?,
                )?;
                let price = decimal_float(f.value)?;
                ops.push(Self::operation(
                    event,
                    0,
                    K::PositionSettlement {
                        account: *account,
                        instrument: *instrument,
                        price: f.value,
                        payout: ResourceAmountV1 {
                            currency: p.settlement,
                            count,
                        },
                        close,
                        pending: *pending,
                    },
                )?);
                state.products.claims.insert(
                    event.event_id,
                    ProductClaimV1 {
                        account: *account,
                        instrument: *instrument,
                        currency: p.settlement,
                        remaining: if *pending { count } else { 0 },
                        amount: count,
                        earliest_payment: if close {
                            p.earliest_payment
                        } else {
                            event.available_at
                        },
                        revision: event.revision,
                    },
                );
                row.account = Some(*account);
                row.instrument = Some(*instrument);
                row.action = if close { 3 } else { 2 };
                row.currency = p.settlement;
                row.amount = count;
                row.remaining = if *pending { count } else { 0 };
                row.fixing = *fixing;
                row.quantity_before = pos.lots;
                row.quantity_after = if close { 0 } else { pos.lots };
                row.trade_basis = state
                    .products
                    .trade_basis
                    .get(&(*account, *instrument))
                    .copied()
                    .unwrap_or(pos.average_entry);
                row.settlement_basis = if close { 0.0 } else { price };
                if close {
                    state.products.closed.insert((*account, *instrument));
                }
                state
                    .products
                    .position_changed_at
                    .insert((*account, *instrument), event.economic_at);
            }
            A::Payment { settlement, count } => {
                let claim = state
                    .products
                    .claims
                    .get_mut(settlement)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown product settlement"))?;
                if *count <= 0
                    || i128::from(*count) > i128::from(claim.remaining).abs()
                    || event.available_at < claim.earliest_payment
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "settlement payment amount/availability",
                    ));
                }
                if self.mode == FinancialAdmissionV1::ModelProposal
                    && self
                        .order_execution()
                        .and_then(|owner| owner.risk.as_ref())
                        .is_some_and(|risk| {
                            risk.profiles.iter().any(|profile| {
                                profile.account == claim.account && profile.method.is_okx_options()
                            })
                        })
                    && event.fees.iter().any(|fee| fee.currency != claim.currency)
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "OKX option expiry payment fees must use its settlement currency",
                    ));
                }
                let signed = if claim.remaining > 0 {
                    *count
                } else {
                    negate(*count)?
                };
                ops.push(Self::operation(
                    event,
                    0,
                    if signed > 0 {
                        K::SettleReceivable {
                            account: claim.account,
                            amount: ResourceAmountV1 {
                                currency: claim.currency,
                                count: *count,
                            },
                        }
                    } else {
                        K::SettlePayable {
                            account: claim.account,
                            amount: ResourceAmountV1 {
                                currency: claim.currency,
                                count: *count,
                            },
                        }
                    },
                )?);
                claim.remaining = add(claim.remaining, negate(signed)?)?;
                row.account = Some(claim.account);
                row.instrument = Some(claim.instrument);
                row.currency = claim.currency;
                row.action = 4;
                row.amount = signed;
                row.remaining = claim.remaining;
                row.fixing = *settlement;
            }
            A::Adjustment { settlement, count } => {
                let claim = state.products.claims.get_mut(settlement).ok_or(
                    FinancialErrorV1::InvalidInput("unknown corrected settlement"),
                )?;
                if event.revision <= claim.revision
                    || claim.remaining != 0
                    || self
                        .account()
                        .product_claim_total_revision_v3(*settlement)
                        .is_some()
                {
                    return Err(FinancialErrorV1::UnsupportedCorrection);
                }
                ops.push(Self::operation(
                    event,
                    0,
                    K::SettledCashflow {
                        account: claim.account,
                        amount: ResourceAmountV1 {
                            currency: claim.currency,
                            count: *count,
                        },
                        channel: SettledCashflowChannelV1::Settlement,
                    },
                )?);
                claim.revision = event.revision;
                row.account = Some(claim.account);
                row.instrument = Some(claim.instrument);
                row.currency = claim.currency;
                row.action = 6;
                row.amount = *count;
                row.fixing = *settlement;
            }
            A::ClaimRevisionV2 {
                settlement,
                revised_total,
            } => {
                self.revise_product_claim_v2(event, *settlement, *revised_total, state, ops, row)?;
            }
            _ => return Err(FinancialErrorV1::InvalidInput("product lifecycle action")),
        }
        Ok(())
    }
}
