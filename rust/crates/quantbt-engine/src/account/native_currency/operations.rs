//! Proposals and recorded facts use the same delta-producing operation kernels.
use super::{
    transaction::{FinancialAccountV1, FinancialJournalV1},
    types::*,
};
use quantbt_domain::enums::Side;
use quantbt_domain::quantity_contract::PriceDomain;
use std::collections::BTreeSet;

impl FinancialAccountV1 {
    pub(crate) fn stage_operation(
        &self,
        journal: &mut FinancialJournalV1,
        op: &FinancialOperationV1,
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<()> {
        use BalanceBucketV1 as B;
        use FinancialOperationKindV1 as K;
        if let K::Correction {
            target,
            replacement,
        } = &op.kind
        {
            if !op.fees.is_empty() || op.reservation.is_some() {
                return Err(FinancialErrorV1::UnsupportedCorrection);
            }
            return self.stage_correction(journal, op, *target, replacement);
        }
        let physical = operation_account(op)?;
        if !matches!(op.kind, K::Release { .. }) && !self.plan.accounts.contains(&physical) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        let mut output_credit = None;
        match &op.kind {
            K::Borrow { account, amount } => {
                self.positive(*account, *amount)?;
                let key = (*account, amount.currency);
                let principal = add(journal.balance(self, key).principal, amount.count)?;
                if principal > self.plan.currencies[amount.currency.0 as usize].principal_limit {
                    if mode == FinancialAdmissionV1::ModelProposal {
                        return Err(FinancialErrorV1::BorrowCapacity);
                    }
                    journal
                        .discrepancies
                        .push(FinancialDiscrepancyV1::BorrowLimit(key));
                }
                journal.hit(FinancialFaultV1::AfterRiskPreview)?;
                journal.change(self, op, key, B::Available, amount.count)?;
                journal.change(self, op, key, B::Principal, amount.count)?;
            }
            K::Repay { account, amount } => {
                self.positive(*account, *amount)?;
                self.spend(journal, op, *account, *amount, mode, false)?;
                journal.change(
                    self,
                    op,
                    (*account, amount.currency),
                    B::Principal,
                    negate(amount.count)?,
                )?;
            }
            K::AccrueInterest { account, amount }
            | K::AccrueReceivable { account, amount }
            | K::AccruePayable { account, amount } => {
                self.positive(*account, *amount)?;
                let bucket = match op.kind {
                    K::AccrueInterest { .. } => B::Interest,
                    K::AccrueReceivable { .. } => B::Receivable,
                    _ => B::Payable,
                };
                journal.change(self, op, (*account, amount.currency), bucket, amount.count)?;
            }
            K::CapitalizeInterest { account, amount } => {
                self.positive(*account, *amount)?;
                let key = (*account, amount.currency);
                journal.change(self, op, key, B::Interest, negate(amount.count)?)?;
                journal.change(self, op, key, B::Principal, amount.count)?;
            }
            K::PayInterest { account, amount } | K::SettlePayable { account, amount } => {
                self.positive(*account, *amount)?;
                self.spend(journal, op, *account, *amount, mode, false)?;
                let bucket = if matches!(op.kind, K::PayInterest { .. }) {
                    B::Interest
                } else {
                    B::Payable
                };
                journal.change(
                    self,
                    op,
                    (*account, amount.currency),
                    bucket,
                    negate(amount.count)?,
                )?;
            }
            K::SettleReceivable { account, amount } => {
                self.positive(*account, *amount)?;
                let key = (*account, amount.currency);
                journal.change(self, op, key, B::Receivable, negate(amount.count)?)?;
                journal.change(self, op, key, B::Available, amount.count)?;
                output_credit = Some(amount.currency);
            }
            K::Lock { account, amount } | K::Unlock { account, amount } => {
                self.positive(*account, *amount)?;
                let key = (*account, amount.currency);
                if matches!(op.kind, K::Lock { .. }) {
                    self.spend(journal, op, *account, *amount, mode, false)?;
                    journal.change(self, op, key, B::Locked, amount.count)?;
                } else {
                    journal.change(self, op, key, B::Locked, negate(amount.count)?)?;
                    journal.change(self, op, key, B::Available, amount.count)?;
                }
            }
            K::Capital { from, to, amount } => {
                if from == to || (from.is_none() && to.is_none()) {
                    return Err(FinancialErrorV1::InvalidInput("capital scopes"));
                }
                if let Some(from) = from {
                    self.positive(*from, *amount)?;
                    self.spend(journal, op, *from, *amount, mode, false)?;
                }
                if let Some(to) = to {
                    self.positive(*to, *amount)?;
                    journal.change(self, op, (*to, amount.currency), B::Available, amount.count)?;
                }
                journal.flows.push(CapitalFlowV1 {
                    operation_id: op.operation_id,
                    economic_at: op.economic_at,
                    from: *from,
                    to: *to,
                    amount: *amount,
                });
            }
            K::SpotFill {
                account,
                base,
                quote,
                base_count,
                price,
            } => {
                self.validate_key((*account, *base))?;
                self.validate_key((*account, *quote))?;
                if base == quote || *base_count == 0 || decimal_float(*price)? <= 0.0 {
                    return Err(FinancialErrorV1::InvalidInput("spot fill"));
                }
                let base_amount = self.plan.currencies[base.0 as usize]
                    .quantum
                    .amount(*base_count)?;
                let quote_spec = &self.plan.currencies[quote.0 as usize];
                let quote_count = quote_spec
                    .quantum
                    .count(base_amount.checked_mul(*price)?, quote_spec.rounding)?;
                if quote_count == 0 {
                    return Err(FinancialErrorV1::InvalidInput("zero rounded notional"));
                }
                let (spent, received) = if *base_count > 0 {
                    (
                        ResourceAmountV1 {
                            currency: *quote,
                            count: quote_count,
                        },
                        ResourceAmountV1 {
                            currency: *base,
                            count: *base_count,
                        },
                    )
                } else {
                    (
                        ResourceAmountV1 {
                            currency: *base,
                            count: negate(*base_count)?,
                        },
                        ResourceAmountV1 {
                            currency: *quote,
                            count: negate(quote_count)?,
                        },
                    )
                };
                self.spend(journal, op, *account, spent, mode, false)?;
                journal.change(
                    self,
                    op,
                    (*account, received.currency),
                    B::Available,
                    received.count,
                )?;
                output_credit = Some(received.currency);
            }
            K::PositionFill {
                account,
                instrument,
                lots,
                price,
            } => {
                self.validate_position(*account, *instrument)?;
                if *lots == 0 || lots.unsigned_abs() > 9_007_199_254_740_991 {
                    return Err(FinancialErrorV1::InvalidInput("position lots"));
                }
                let definition = &self.plan.instruments[instrument.0 as usize];
                let fill_price = decimal_float(*price)?;
                let price_valid = match definition.price_domain {
                    PriceDomain::Positive => fill_price > 0.0,
                    PriceDomain::Nonnegative => fill_price >= 0.0,
                    PriceDomain::Signed => true,
                    PriceDomain::Bounded => false,
                };
                if !price_valid {
                    return Err(FinancialErrorV1::InvalidInput("position price domain"));
                }
                let key = (*account, *instrument);
                let old = journal
                    .positions
                    .get(&key)
                    .or_else(|| self.state.positions.get(&key))
                    .copied()
                    .unwrap_or_default();
                let new_lots = add(old.lots, *lots)?;
                if new_lots.unsigned_abs() > 9_007_199_254_740_991 {
                    return Err(FinancialErrorV1::Overflow);
                }
                let old_qty = decimal_float(definition.quantity_quantum.amount(old.lots)?)?;
                let qty = decimal_float(definition.quantity_quantum.amount(*lots)?)?;
                let multiplier = decimal_float(definition.multiplier)?;
                let delta = super::super::positions::preview_position_delta(
                    old_qty,
                    old.average_entry,
                    if *lots > 0 { Side::Buy } else { Side::Sell },
                    qty.abs(),
                    fill_price,
                    multiplier,
                );
                if !delta.new_avg_entry.is_finite() {
                    return Err(FinancialErrorV1::Overflow);
                }
                let currency = definition.settlement;
                let spec = &self.plan.currencies[currency.0 as usize];
                let realized = book_float(spec, delta.realized_pnl)?;
                let cash = if definition.product == FinancialProductV1::Linear {
                    realized
                } else {
                    spec.quantum
                        .count(
                            definition
                                .quantity_quantum
                                .amount(*lots)?
                                .checked_mul(*price)?
                                .checked_mul(definition.multiplier)?,
                            spec.rounding,
                        )?
                        .checked_neg()
                        .ok_or(FinancialErrorV1::Overflow)?
                };
                if cash < 0 {
                    self.spend(
                        journal,
                        op,
                        *account,
                        ResourceAmountV1 {
                            currency,
                            count: negate(cash)?,
                        },
                        mode,
                        false,
                    )?;
                } else {
                    journal.change(self, op, (*account, currency), B::Available, cash)?;
                    output_credit = Some(currency);
                }
                let after = FinancialPositionV1 {
                    lots: new_lots,
                    average_entry: delta.new_avg_entry,
                    realized_native_count: add(old.realized_native_count, realized)?,
                };
                journal.positions.insert(key, after);
                if journal.retention == FinancialRetentionV1::Audit {
                    journal.position_postings.push(PositionPostingV1 {
                        operation_id: op.operation_id,
                        source_event_id: op.source_event_id,
                        economic_at: op.economic_at,
                        available_at: op.available_at,
                        key,
                        before: old,
                        after,
                    });
                }
            }
            K::Reserve(reservation) => {
                if !op.fees.is_empty()
                    || op.reservation.is_some()
                    || journal.reservation(self, reservation.id).is_some()
                    || self
                        .history
                        .iter()
                        .chain(journal.operations.iter())
                        .any(|v| matches!(&v.kind,K::Reserve(r) if r.id==reservation.id))
                {
                    return Err(FinancialErrorV1::InvalidReservation);
                }
                let mut seen = BTreeSet::new();
                if reservation.remaining.is_empty() {
                    return Err(FinancialErrorV1::InvalidReservation);
                }
                for amount in &reservation.remaining {
                    self.positive(reservation.account, *amount)?;
                    if !seen.insert(amount.currency) {
                        return Err(FinancialErrorV1::InvalidReservation);
                    }
                    self.spend(journal, op, reservation.account, *amount, mode, false)?;
                    journal.change(
                        self,
                        op,
                        (reservation.account, amount.currency),
                        B::Reserved,
                        amount.count,
                    )?;
                }
                journal
                    .reservations
                    .insert(reservation.id, Some(reservation.clone()));
                journal.hit(FinancialFaultV1::AfterReserve)?;
            }
            K::Release { id } => {
                if !op.fees.is_empty() || op.reservation.is_some() {
                    return Err(FinancialErrorV1::InvalidReservation);
                }
                let reservation = journal
                    .reservation(self, *id)
                    .ok_or(FinancialErrorV1::InvalidReservation)?;
                for amount in &reservation.remaining {
                    let key = (reservation.account, amount.currency);
                    journal.change(self, op, key, B::Reserved, negate(amount.count)?)?;
                    journal.change(self, op, key, B::Available, amount.count)?;
                }
                journal.reservations.insert(*id, None);
            }
            K::Fee { .. } => {}
            K::SettledCashflow {
                account, amount, ..
            } => {
                self.validate_key((*account, amount.currency))?;
                if amount.count < 0 {
                    self.spend(
                        journal,
                        op,
                        *account,
                        ResourceAmountV1 {
                            currency: amount.currency,
                            count: negate(amount.count)?,
                        },
                        mode,
                        false,
                    )?;
                } else {
                    journal.change(
                        self,
                        op,
                        (*account, amount.currency),
                        B::Available,
                        amount.count,
                    )?;
                }
            }
            K::Correction { .. } => unreachable!(),
        }
        let mut fees = BTreeSet::new();
        for fee in &op.fees {
            if !fees.insert(fee.source_id) {
                return Err(FinancialErrorV1::InvalidInput("duplicate fee source"));
            }
            self.validate_key((physical, fee.currency))?;
            if fee.count >= 0 {
                self.spend(
                    journal,
                    op,
                    physical,
                    ResourceAmountV1 {
                        currency: fee.currency,
                        count: fee.count,
                    },
                    mode,
                    output_credit == Some(fee.currency),
                )?;
            } else {
                journal.change(
                    self,
                    op,
                    (physical, fee.currency),
                    B::Available,
                    negate(fee.count)?,
                )?;
            }
        }
        if let Some(use_) = &op.reservation {
            self.finalize_reservation(journal, op, use_)?;
        }
        Ok(())
    }

    fn positive(
        &self,
        account: quantbt_domain::ids::AccountId,
        amount: ResourceAmountV1,
    ) -> FinancialResult<()> {
        self.validate_key((account, amount.currency))?;
        if amount.count <= 0 {
            return Err(FinancialErrorV1::InvalidInput("positive amount required"));
        }
        Ok(())
    }

    fn spend(
        &self,
        journal: &mut FinancialJournalV1,
        op: &FinancialOperationV1,
        account: quantbt_domain::ids::AccountId,
        amount: ResourceAmountV1,
        mode: FinancialAdmissionV1,
        from_received: bool,
    ) -> FinancialResult<()> {
        let key = (account, amount.currency);
        self.validate_key(key)?;
        if amount.count < 0 {
            return Err(FinancialErrorV1::InvalidInput("negative spend"));
        }
        if amount.count == 0 {
            return Ok(());
        }
        if let Some(use_) = &op.reservation
            && !from_received
        {
            let mut reservation = journal
                .reservation(self, use_.id)
                .ok_or(FinancialErrorV1::InvalidReservation)?;
            if reservation.account != account {
                return Err(FinancialErrorV1::InvalidReservation);
            }
            let remaining = reservation
                .remaining
                .iter_mut()
                .find(|v| v.currency == amount.currency);
            let reserved = remaining.as_ref().map_or(0, |v| v.count).min(amount.count);
            if reserved < amount.count && mode == FinancialAdmissionV1::ModelProposal {
                return Err(FinancialErrorV1::InvalidReservation);
            }
            journal.hit(FinancialFaultV1::AfterRiskPreview)?;
            if let Some(remaining) = remaining {
                remaining.count = add(remaining.count, negate(reserved)?)?;
            }
            journal.change(self, op, key, BalanceBucketV1::Reserved, negate(reserved)?)?;
            journal.reservations.insert(use_.id, Some(reservation));
            journal.hit(FinancialFaultV1::AfterReserve)?;
            let excess = amount.count - reserved;
            if excess > 0 {
                journal
                    .discrepancies
                    .push(FinancialDiscrepancyV1::ReservationOverrun(use_.id));
                journal.change(self, op, key, BalanceBucketV1::Available, negate(excess)?)?;
            }
        } else {
            if mode == FinancialAdmissionV1::ModelProposal
                && journal.balance(self, key).available < amount.count
            {
                return Err(FinancialErrorV1::InsufficientSpendable);
            }
            journal.hit(FinancialFaultV1::AfterRiskPreview)?;
            journal.change(
                self,
                op,
                key,
                BalanceBucketV1::Available,
                negate(amount.count)?,
            )?;
        }
        if journal.balance(self, key).available < 0 {
            if mode == FinancialAdmissionV1::ModelProposal {
                return Err(FinancialErrorV1::InsufficientSpendable);
            }
            journal
                .discrepancies
                .push(FinancialDiscrepancyV1::CurrencyShortfall(key));
        }
        Ok(())
    }

    fn finalize_reservation(
        &self,
        journal: &mut FinancialJournalV1,
        op: &FinancialOperationV1,
        use_: &ReservationUseV1,
    ) -> FinancialResult<()> {
        let mut reservation = journal
            .reservation(self, use_.id)
            .ok_or(FinancialErrorV1::InvalidReservation)?;
        let mut unique = BTreeSet::new();
        for required in &use_.required_remainder {
            if required.count <= 0
                || !unique.insert(required.currency)
                || !reservation
                    .remaining
                    .iter()
                    .any(|v| v.currency == required.currency && v.count >= required.count)
            {
                return Err(FinancialErrorV1::InvalidReservation);
            }
        }
        for resource in &reservation.remaining {
            let required = use_
                .required_remainder
                .iter()
                .find(|v| v.currency == resource.currency)
                .map_or(0, |v| v.count);
            let released = resource.count - required;
            let key = (reservation.account, resource.currency);
            journal.change(self, op, key, BalanceBucketV1::Reserved, negate(released)?)?;
            journal.change(self, op, key, BalanceBucketV1::Available, released)?;
        }
        reservation.remaining = use_.required_remainder.clone();
        journal.reservations.insert(
            use_.id,
            if reservation.remaining.is_empty() {
                None
            } else {
                Some(reservation)
            },
        );
        Ok(())
    }
}

fn operation_account(op: &FinancialOperationV1) -> FinancialResult<quantbt_domain::ids::AccountId> {
    use FinancialOperationKindV1 as K;
    Ok(match &op.kind {
        K::Borrow { account, .. }
        | K::Repay { account, .. }
        | K::AccrueInterest { account, .. }
        | K::CapitalizeInterest { account, .. }
        | K::PayInterest { account, .. }
        | K::AccrueReceivable { account, .. }
        | K::SettleReceivable { account, .. }
        | K::AccruePayable { account, .. }
        | K::SettlePayable { account, .. }
        | K::Lock { account, .. }
        | K::Unlock { account, .. }
        | K::SpotFill { account, .. }
        | K::PositionFill { account, .. }
        | K::Fee { account }
        | K::SettledCashflow { account, .. } => *account,
        K::Capital { from, to, .. } => from.or(*to).ok_or(FinancialErrorV1::UnknownAccount)?,
        K::Reserve(r) => r.account,
        K::Release { .. } => return Ok(quantbt_domain::ids::AccountId(0)),
        K::Correction { .. } => return Err(FinancialErrorV1::UnsupportedCorrection),
    })
}
