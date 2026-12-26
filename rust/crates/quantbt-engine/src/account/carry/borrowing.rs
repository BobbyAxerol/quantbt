use super::{CarrySessionV1, math::interest_count, types::*};
use crate::account::native_currency::*;
use quantbt_domain::ids::{AccountId, CurrencyId};

impl CarrySessionV1 {
    pub(crate) fn accrue_into(
        &self,
        event: &CarryEventV1,
        state: &mut CarryStateV1,
        account: AccountId,
        currency: CurrencyId,
        operations: &mut Vec<FinancialOperationV1>,
    ) -> FinancialResult<i64> {
        self.accrue_for_event(event, state, account, currency, operations, false)
    }

    fn accrue_for_event(
        &self,
        event: &CarryEventV1,
        state: &mut CarryStateV1,
        account: AccountId,
        currency: CurrencyId,
        operations: &mut Vec<FinancialOperationV1>,
        allow_unused_expired: bool,
    ) -> FinancialResult<i64> {
        let loan = state
            .borrow
            .get_mut(&(account, currency))
            .ok_or(FinancialErrorV1::InvalidInput("missing borrow terms"))?;
        let interest = interest_count(
            self.spec(currency)?,
            self.balance(account, currency)?.principal,
            &loan.terms,
            loan.accrued_through,
            event.economic_at,
            allow_unused_expired,
        )?;
        loan.accrued_through = event.economic_at;
        if interest > 0 {
            operations.push(Self::operation(
                event,
                operations.len() as u64,
                FinancialOperationKindV1::AccrueInterest {
                    account,
                    amount: ResourceAmountV1 {
                        currency,
                        count: interest,
                    },
                },
            )?);
        }
        Ok(interest)
    }

    fn okx_linear_upl_offset(
        &self,
        at: i64,
        account: AccountId,
        currency: CurrencyId,
    ) -> FinancialResult<Option<i64>> {
        use quantbt_domain::quantity_contract::RoundingMode;

        let mut frame = self.frame.clone();
        frame.as_of = at;
        let value = self.account.full_valuation(&frame)?;
        let mut offset = Fraction::whole(0);
        for row in value
            .positions
            .iter()
            .filter(|row| row.key.0 == account && row.settlement == currency)
        {
            let (_, instrument, _) = split_position_key_v1(row.key)?;
            if self.account.plan.instruments[instrument.0 as usize].product
                != FinancialProductV1::Linear
            {
                continue;
            }
            if row.economic_value_native.is_none() {
                return Ok(None);
            }
            if row.quantity != 0.0 {
                let Some(mark) = frame.instrument_marks[instrument.0 as usize] else {
                    return Ok(None);
                };
                offset = offset.minus(&self.account.marked_pnl_counts(row.key, mark.value)?);
            }
        }
        // Offset winners and losers before the single ceiling on the liability.
        offset.count(RoundingMode::Ceiling).map(Some)
    }

    pub(crate) fn borrowing(
        &self,
        event: &CarryEventV1,
        state: &mut CarryStateV1,
        operations: &mut Vec<FinancialOperationV1>,
        trace: &mut CarryTraceV1,
    ) -> FinancialResult<bool> {
        use CarryActionV1 as A;
        use FinancialOperationKindV1 as K;
        let (account, currency) = match &event.action {
            A::BorrowTerms {
                account, currency, ..
            }
            | A::Borrow {
                account, currency, ..
            }
            | A::Accrue {
                account, currency, ..
            }
            | A::Repay {
                account, currency, ..
            }
            | A::Recall { account, currency } => (*account, *currency),
            A::OkxForcedRepayV1 { account, debt, .. }
            | A::OkxForcedRepayUplV1 { account, debt, .. } => (*account, debt.currency),
            _ => return Ok(false),
        };
        let balance = self.balance(account, currency)?;
        trace.account = Some(account);
        trace.currency = Some(currency);
        match &event.action {
            A::BorrowTerms { terms, .. } => {
                self.guard_order_quota_activation((account, currency), terms.law)?;
                if terms.available_at != event.available_at
                    || event.economic_at != event.available_at
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "late borrow terms need authorized correction",
                    ));
                }
                interest_count(
                    self.spec(currency)?,
                    0,
                    terms,
                    event.economic_at,
                    event.economic_at,
                    false,
                )?;
                if state.borrow.contains_key(&(account, currency)) {
                    // Renewal can replace an expired rate when the previous
                    // terms have no accrued exposure to price.
                    trace.amount_count =
                        self.accrue_for_event(event, state, account, currency, operations, true)?;
                }
                let recalled = state
                    .borrow
                    .get(&(account, currency))
                    .is_some_and(|old| old.recalled);
                state.borrow.insert(
                    (account, currency),
                    BorrowStateV1 {
                        terms: terms.clone(),
                        accrued_through: event.economic_at,
                        recalled,
                    },
                );
                trace.disposition = CarryDispositionV1::Observation;
            }
            A::Borrow { count, .. } => {
                if *count <= 0 {
                    return Err(FinancialErrorV1::InvalidInput(
                        "positive borrowing required",
                    ));
                }
                self.accrue_into(event, state, account, currency, operations)?;
                let loan = &state.borrow[&(account, currency)];
                trace.requested_count = *count;
                if loan.terms.law.order_quota().is_some()
                    || loan.recalled
                    || add(balance.principal, *count)? > loan.terms.capacity
                    || add(balance.principal, *count)? > self.spec(currency)?.principal_limit
                {
                    trace.disposition = CarryDispositionV1::Rejected;
                } else {
                    operations.push(Self::operation(
                        event,
                        operations.len() as u64,
                        K::Borrow {
                            account,
                            amount: ResourceAmountV1 {
                                currency,
                                count: *count,
                            },
                        },
                    )?);
                    if self.venue_borrow_allowed(account, event.available_at, operations)? {
                        trace.amount_count = *count;
                    } else {
                        operations.pop();
                        trace.disposition = CarryDispositionV1::Rejected;
                    }
                }
            }
            A::Accrue { capitalize, .. } => {
                let new = self.accrue_into(event, state, account, currency, operations)?;
                trace.eligible_count = balance.principal;
                trace.amount_count = new;
                if *capitalize {
                    let count = add(balance.interest, new)?;
                    if count > 0 {
                        // Capitalization honors the debt contract even when
                        // it exceeds a new-borrow quota; it is not new cash.
                        operations.push(Self::operation(
                            event,
                            operations.len() as u64,
                            K::CapitalizeInterest {
                                account,
                                amount: ResourceAmountV1 { currency, count },
                            },
                        )?);
                    }
                }
            }
            A::Repay {
                budget,
                interest_first,
                partial,
                ..
            } => {
                if *budget <= 0 {
                    return Err(FinancialErrorV1::InvalidInput("positive repayment budget"));
                }
                let accrued = self.accrue_into(event, state, account, currency, operations)?;
                let interest = add(balance.interest, accrued)?;
                let due = add(balance.principal, interest)?;
                let requested = (*budget).min(due);
                let funds = self
                    .funds_after_accrual((account, currency), operations, balance.available)?
                    .max(0);
                trace.requested_count = requested;
                if !partial && requested > funds {
                    trace.disposition = CarryDispositionV1::Shortfall;
                } else {
                    let paid = requested.min(funds);
                    let first = if *interest_first {
                        interest
                    } else {
                        balance.principal
                    };
                    let first_paid = paid.min(first);
                    let second_paid = paid - first_paid;
                    for (is_interest, count) in [
                        (*interest_first, first_paid),
                        (!interest_first, second_paid),
                    ] {
                        if count > 0 {
                            let amount = ResourceAmountV1 { currency, count };
                            operations.push(Self::operation(
                                event,
                                operations.len() as u64,
                                if is_interest {
                                    K::PayInterest { account, amount }
                                } else {
                                    K::Repay { account, amount }
                                },
                            )?);
                        }
                    }
                    trace.amount_count = paid;
                    if paid < requested {
                        trace.disposition = CarryDispositionV1::Shortfall;
                    }
                }
            }
            A::OkxForcedRepayV1 {
                collateral,
                bridge,
                debt,
                ..
            }
            | A::OkxForcedRepayUplV1 {
                collateral,
                bridge,
                debt,
                ..
            } => {
                let use_upl = matches!(event.action, A::OkxForcedRepayUplV1 { .. });
                let configured = self
                    .order_execution
                    .as_ref()
                    .and_then(|orders| orders.risk.as_deref())
                    .is_some_and(|risk| {
                        risk.profiles.iter().any(|profile| {
                            profile.account == account
                                && profile.method.uses_okx_derivative_mr8()
                                && (!use_upl || !profile.method.uses_okx_auto_borrow())
                                && profile.method.okx_account_policy().is_some_and(|policy| {
                                    policy.loans.iter().any(|terms| terms.currency == currency)
                                })
                        })
                    });
                if self.mode != FinancialAdmissionV1::ModelProposal
                    || !configured
                    || event.economic_at != event.available_at
                    || event.received_at != event.available_at
                    || !event.fees.is_empty()
                    || bridge.currency == currency
                    || bridge.count <= 0
                    || debt.count <= 0
                    || collateral.is_some_and(|asset| {
                        asset.count <= 0
                            || asset.currency == currency
                            || asset.currency == bridge.currency
                    })
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "OKX forced repayment requires qualified native conversion",
                    ));
                }
                let loan = self
                    .state
                    .borrow
                    .get(&(account, currency))
                    .ok_or(FinancialErrorV1::InvalidInput("missing borrow terms"))?;
                if event.available_at < loan.terms.available_at
                    || i128::from(event.available_at) - i128::from(loan.terms.available_at)
                        > i128::from(loan.terms.maximum_age_ns)
                {
                    trace.disposition = CarryDispositionV1::Rejected;
                    return Ok(true);
                }
                let free = loan.terms.free_count;
                let accrued = self.accrue_into(event, state, account, currency, operations)?;
                let interest = add(balance.interest, accrued)?;
                let booked_due = add(balance.principal, interest)?;
                let liability = if use_upl {
                    let Some(mark_offset) =
                        self.okx_linear_upl_offset(event.available_at, account, currency)?
                    else {
                        trace.disposition = CarryDispositionV1::Rejected;
                        return Ok(true);
                    };
                    let cash = add(balance.available, balance.reserved)?;
                    add(add(booked_due, balance.payable)?, mark_offset)?
                        .checked_sub(cash)
                        .ok_or(FinancialErrorV1::Overflow)?
                        .max(0)
                } else {
                    booked_due
                };
                let excess = liability.saturating_sub(free).max(0);
                trace.requested_count = excess;
                if excess == 0 {
                    trace.disposition = CarryDispositionV1::Observation;
                    return Ok(true);
                }
                let own = if use_upl {
                    0
                } else {
                    balance.available.max(0).min(excess)
                };
                let uncovered = excess - own;
                if uncovered > 0 {
                    let source = collateral.unwrap_or(*bridge);
                    let source_balance = self.balance(account, source.currency)?;
                    let source_equity = source_balance.settled_liquid_inventory()
                        - i128::from(source_balance.reserved);
                    if debt.count > uncovered
                        || source_balance.available < source.count
                        || source_equity < i128::from(source.count)
                    {
                        trace.disposition = CarryDispositionV1::Shortfall;
                        return Ok(true);
                    }
                    for (input, output) in collateral
                        .iter()
                        .map(|asset| (*asset, *bridge))
                        .chain([(*bridge, *debt)])
                    {
                        operations.push(Self::operation(
                            event,
                            operations.len() as u64,
                            K::AssetConversion {
                                account,
                                input,
                                output,
                                from_locked: false,
                                to_receivable: false,
                            },
                        )?);
                    }
                }
                let covered = add(own, if uncovered == 0 { 0 } else { debt.count })?;
                // A conversion against UPL tops up the native wallet. Only
                // existing interest and principal can produce repayment rows.
                let paid = covered.min(booked_due);
                let paid_interest = interest.min(paid);
                for (count, is_interest) in [(paid_interest, true), (paid - paid_interest, false)] {
                    if count > 0 {
                        let amount = ResourceAmountV1 { currency, count };
                        operations.push(Self::operation(
                            event,
                            operations.len() as u64,
                            if is_interest {
                                K::PayInterest { account, amount }
                            } else {
                                K::Repay { account, amount }
                            },
                        )?);
                    }
                }
                trace.amount_count = covered;
                if covered < excess {
                    trace.disposition = CarryDispositionV1::Shortfall;
                }
            }
            A::Recall { .. } => {
                // The source keeps its economic clock in the trace. A modeled
                // working-credit recall affects the ledger when it is known,
                // so it cannot rewind a draw whose accrual cursor is newer.
                let at_cursor;
                let effect = if event.economic_at < event.available_at
                    && self.uses_okx_working_credit((account, currency))
                {
                    at_cursor = CarryEventV1 {
                        economic_at: event.available_at,
                        ..event.clone()
                    };
                    &at_cursor
                } else {
                    event
                };
                trace.amount_count =
                    self.accrue_for_event(effect, state, account, currency, operations, true)?;
                state.borrow.get_mut(&(account, currency)).unwrap().recalled = true;
                trace.requested_count = add(
                    balance.principal,
                    add(balance.interest, trace.amount_count)?,
                )?;
                if trace.requested_count > balance.available.max(0) {
                    trace.disposition = CarryDispositionV1::Shortfall;
                }
            }
            _ => unreachable!(),
        }
        Ok(true)
    }
}
