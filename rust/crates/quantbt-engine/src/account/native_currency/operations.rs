//! Proposals and recorded facts use the same delta-producing operation kernels.
use super::{
    exact_basis::{CostBasisV1, Fraction},
    transaction::{FinancialAccountV1, FinancialJournalV1},
    types::*,
};
use std::collections::{BTreeMap, BTreeSet};

impl FinancialOperationV1 {
    pub(crate) fn spot_reduction_debit(&self) -> Option<(BalanceKeyV1, i128)> {
        let FinancialOperationKindV1::SpotFill {
            account,
            base,
            base_count,
            ..
        } = self.kind
        else {
            return None;
        };
        if base_count >= 0 {
            return None;
        }
        let fees = self
            .fees
            .iter()
            .filter(|fee| fee.currency == base && fee.count > 0)
            .map(|fee| i128::from(fee.count))
            .sum::<i128>();
        Some(((account, base), fees - i128::from(base_count)))
    }
}

impl FinancialAccountV1 {
    pub(crate) fn spot_fill_resources(
        &self,
        account: quantbt_domain::ids::AccountId,
        base: quantbt_domain::ids::CurrencyId,
        quote: quantbt_domain::ids::CurrencyId,
        base_count: i64,
        price: quantbt_domain::quantity_contract::ExactDecimalV1,
    ) -> FinancialResult<(ResourceAmountV1, ResourceAmountV1)> {
        self.validate_key((account, base))?;
        self.validate_key((account, quote))?;
        if base == quote || base_count == 0 || decimal_float(price)? <= 0.0 {
            return Err(FinancialErrorV1::InvalidInput("spot fill"));
        }
        let base_amount = self.plan.currencies[base.0 as usize]
            .quantum
            .amount(base_count)?;
        let quote_spec = &self.plan.currencies[quote.0 as usize];
        let quote_count = quote_spec.quantum.product_count(
            &[
                base_amount,
                price,
                quantbt_domain::quantity_contract::ExactDecimalV1::new(-1, 0)?,
            ],
            quote_spec.rounding,
        )?;
        if quote_count == 0 {
            return Err(FinancialErrorV1::InvalidInput("zero rounded notional"));
        }
        Ok(if base_count > 0 {
            (
                ResourceAmountV1 {
                    currency: quote,
                    count: negate(quote_count)?,
                },
                ResourceAmountV1 {
                    currency: base,
                    count: base_count,
                },
            )
        } else {
            (
                ResourceAmountV1 {
                    currency: base,
                    count: negate(base_count)?,
                },
                ResourceAmountV1 {
                    currency: quote,
                    count: quote_count,
                },
            )
        })
    }

    pub(crate) fn stage_operation(
        &self,
        journal: &mut FinancialJournalV1,
        op: &FinancialOperationV1,
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<()> {
        use BalanceBucketV1 as B;
        use FinancialOperationKindV1 as K;
        if matches!(op.kind, K::Correction { .. }) {
            return self.stage_correction(journal, op);
        }
        let physical = match &op.kind {
            K::SettleTransfer { claim_id, .. } | K::ReturnTransfer { claim_id, .. } => {
                journal
                    .claim(self, *claim_id)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown transfer claim"))?
                    .from
            }
            _ => operation_account(op)?,
        };
        if !matches!(op.kind, K::Release { .. }) && !self.plan.accounts.contains(&physical) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        let mut output_credit = BTreeMap::new();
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
                output_credit.insert(amount.currency, amount.count);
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
                if add(journal.balance(self, key).receivable, negate(amount.count)?)?
                    < journal.protected_claims(self, key)?
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "transfer claim requires its declared destination",
                    ));
                }
                journal.change(self, op, key, B::Receivable, negate(amount.count)?)?;
                journal.change(self, op, key, B::Available, amount.count)?;
                output_credit.insert(amount.currency, amount.count);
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
                    output_credit.insert(amount.currency, amount.count);
                }
            }
            K::InventoryTransform {
                account,
                currency,
                available_delta,
                locked_delta,
            } => {
                self.validate_key((*account, *currency))?;
                journal.change(
                    self,
                    op,
                    (*account, *currency),
                    B::Available,
                    *available_delta,
                )?;
                journal.change(self, op, (*account, *currency), B::Locked, *locked_delta)?;
                if journal.balance(self, (*account, *currency)).available < 0 {
                    if mode == FinancialAdmissionV1::ModelProposal {
                        return Err(FinancialErrorV1::InsufficientSpendable);
                    }
                    journal
                        .discrepancies
                        .push(FinancialDiscrepancyV1::CurrencyShortfall((
                            *account, *currency,
                        )));
                }
                if *available_delta > 0 {
                    output_credit.insert(*currency, *available_delta);
                }
            }
            K::AssetConversion {
                account,
                input,
                output,
                from_locked,
                to_receivable,
            } => {
                self.positive(*account, *input)?;
                self.positive(*account, *output)?;
                if input.currency == output.currency {
                    return Err(FinancialErrorV1::InvalidInput(
                        "conversion assets must differ",
                    ));
                }
                if *from_locked {
                    journal.change(
                        self,
                        op,
                        (*account, input.currency),
                        B::Locked,
                        negate(input.count)?,
                    )?;
                } else {
                    self.spend(journal, op, *account, *input, mode, false)?;
                }
                journal.change(
                    self,
                    op,
                    (*account, output.currency),
                    if *to_receivable {
                        B::Receivable
                    } else {
                        B::Available
                    },
                    output.count,
                )?;
                if !to_receivable {
                    output_credit.insert(output.currency, output.count);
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
                    if from.is_none() {
                        output_credit.insert(amount.currency, amount.count);
                    }
                }
                journal.flows.push(CapitalFlowV1 {
                    operation_id: op.operation_id,
                    economic_at: op.economic_at,
                    from: *from,
                    to: *to,
                    amount: *amount,
                });
            }
            K::TransferPending(claim) => {
                self.positive(claim.from, claim.amount)?;
                self.validate_key((claim.to, claim.amount.currency))?;
                if claim.from==claim.to || journal.claim(self,claim.claim_id).is_some() || self.opening.transfer_claims.contains_key(&claim.claim_id)
                    || self.history.iter().chain(journal.operations.iter()).any(|old|matches!(&old.kind,K::TransferPending(old) if old.claim_id==claim.claim_id)) {
                    return Err(FinancialErrorV1::InvalidInput("duplicate/invalid transfer claim"));
                }
                self.spend(journal, op, claim.from, claim.amount, mode, false)?;
                journal.change(
                    self,
                    op,
                    (claim.from, claim.amount.currency),
                    B::Receivable,
                    claim.amount.count,
                )?;
                journal
                    .transfer_claims
                    .insert(claim.claim_id, Some(claim.clone()));
            }
            K::SettleTransfer { claim_id, count } | K::ReturnTransfer { claim_id, count } => {
                let mut claim = journal
                    .claim(self, *claim_id)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown transfer claim"))?;
                if *count <= 0 || *count > claim.amount.count {
                    return Err(FinancialErrorV1::InvalidInput(
                        "transfer amount outside pending claim",
                    ));
                }
                journal.change(
                    self,
                    op,
                    (claim.from, claim.amount.currency),
                    B::Receivable,
                    negate(*count)?,
                )?;
                let recipient = if matches!(op.kind, K::SettleTransfer { .. }) {
                    claim.to
                } else {
                    claim.from
                };
                journal.change(
                    self,
                    op,
                    (recipient, claim.amount.currency),
                    B::Available,
                    *count,
                )?;
                if recipient == physical {
                    output_credit.insert(claim.amount.currency, *count);
                }
                if recipient != claim.from {
                    journal.flows.push(CapitalFlowV1 {
                        operation_id: op.operation_id,
                        economic_at: op.economic_at,
                        from: Some(claim.from),
                        to: Some(claim.to),
                        amount: ResourceAmountV1 {
                            currency: claim.amount.currency,
                            count: *count,
                        },
                    });
                }
                claim.amount.count -= *count;
                journal.transfer_claims.insert(
                    *claim_id,
                    if claim.amount.count > 0 {
                        Some(claim)
                    } else {
                        None
                    },
                );
            }
            K::SpotFill {
                account,
                base,
                quote,
                base_count,
                price,
            } => {
                let (spent, received) =
                    self.spot_fill_resources(*account, *base, *quote, *base_count, *price)?;
                self.spend(journal, op, *account, spent, mode, false)?;
                journal.change(
                    self,
                    op,
                    (*account, received.currency),
                    B::Available,
                    received.count,
                )?;
                output_credit.insert(received.currency, received.count);
            }
            K::PositionFill { .. } | K::PositionFillBySide { .. } => {
                let (account, instrument, side, lots, price) = op.kind.position_fill().unwrap();
                if side == PositionSideV1::Net && matches!(op.kind, K::PositionFillBySide { .. }) {
                    return Err(FinancialErrorV1::InvalidInput(
                        "hedge fill requires position side",
                    ));
                }
                let key = self.position_key_for_posting(journal, account, instrument, side)?;
                if lots == 0 || !fits_exact_position_lots(lots) {
                    return Err(FinancialErrorV1::InvalidInput("position lots"));
                }
                let definition = &self.plan.instruments[instrument.0 as usize];
                let fill_price = decimal_float(price)?;
                let price_valid = definition.accepts_price(fill_price);
                if !price_valid {
                    return Err(FinancialErrorV1::InvalidInput("position price domain"));
                }
                let old = journal
                    .positions
                    .get(&key)
                    .or_else(|| self.state.positions.get(&key))
                    .copied()
                    .unwrap_or_default();
                let new_lots = position_lots_after_fill(old.lots, lots)?;
                if !side.accepts_lots(new_lots) {
                    return Err(FinancialErrorV1::InvalidInput("hedge fill crosses zero"));
                }
                let old_qty = decimal_float(definition.quantity_quantum.amount(old.lots)?)?;
                let qty = decimal_float(definition.quantity_quantum.amount(lots)?)?;
                let multiplier = decimal_float(definition.multiplier)?;
                let delta = super::product_operations::product_position_delta(
                    definition.product,
                    old_qty,
                    old.average_entry,
                    qty,
                    fill_price,
                    multiplier,
                );
                if !delta.new_avg_entry.is_finite() {
                    return Err(FinancialErrorV1::Overflow);
                }
                let currency = definition.settlement;
                let spec = &self.plan.currencies[currency.0 as usize];
                let basis = self.staged_basis(journal, key)?;
                let realized = match &basis {
                    Some(basis) if old.lots.signum() != lots.signum() => basis.realized_count(
                        definition,
                        spec,
                        spec.rounding,
                        lots.saturating_abs().min(old.lots.saturating_abs()) * old.lots.signum(),
                        &Fraction::decimal(price),
                    )?,
                    _ => 0,
                };
                let cash = if definition.product != FinancialProductV1::Premium {
                    realized
                } else {
                    let quantity = definition.quantity_quantum.amount(lots)?;
                    let signed_cash_quantity =
                        quantbt_domain::quantity_contract::ExactDecimalV1::new(
                            -quantity.coefficient(),
                            quantity.scale(),
                        )?;
                    spec.quantum.product_count(
                        &[signed_cash_quantity, price, definition.multiplier],
                        spec.rounding,
                    )?
                };
                if cash < 0 {
                    self.spend(
                        journal,
                        op,
                        account,
                        ResourceAmountV1 {
                            currency,
                            count: negate(cash)?,
                        },
                        mode,
                        false,
                    )?;
                } else {
                    journal.change(self, op, (account, currency), B::Available, cash)?;
                    if cash > 0 {
                        output_credit.insert(currency, cash);
                    }
                }
                let after = FinancialPositionV1 {
                    lots: new_lots,
                    average_entry: delta.new_avg_entry,
                    realized_native_count: add(old.realized_native_count, realized)?,
                };
                journal.positions.insert(key, after);
                let basis = CostBasisV1::after_fill(
                    basis.as_ref(),
                    definition.product,
                    old.lots,
                    lots,
                    price,
                )?;
                journal.bases.insert(key, basis);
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
            K::PositionSettlement {
                payout, pending, ..
            } => {
                self.stage_product_settlement(journal, op, mode)?;
                if !pending && payout.count > 0 {
                    output_credit.insert(payout.currency, payout.count);
                }
            }
            K::PendingSettlementRevisionV2 { .. } | K::ModeledSettlementRevisionV3 { .. } => {
                self.stage_pending_settlement_revision_v2(journal, op)?;
            }
            K::Reserve(reservation) => {
                if !op.fees.is_empty()
                    || op.reservation.is_some()
                    || journal.reservation(self, reservation.id).is_some()
                    || self.opening.reservations.contains_key(&reservation.id)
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
                let reservation = match journal.reservation(self, *id) {
                    Some(reservation) => reservation,
                    None if mode == FinancialAdmissionV1::RecordedFact => {
                        // Already exhausted/terminal resources refund zero.
                        journal.reservations.insert(*id, None);
                        return Ok(());
                    }
                    None => return Err(FinancialErrorV1::InvalidReservation),
                };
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
                    output_credit.insert(amount.currency, amount.count);
                }
            }
            K::Correction { .. } => unreachable!(),
        }
        self.stage_fees(journal, op, physical, mode, &mut output_credit)?;
        if let Some(use_) = &op.reservation {
            self.finalize_reservation(journal, op, use_, mode, physical)?;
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

    pub(crate) fn spot_reduction_funded(
        &self,
        operation: &FinancialOperationV1,
        reservation_id: Option<u64>,
    ) -> bool {
        let Some((key, debit)) = operation.spot_reduction_debit() else {
            return false;
        };
        let balance = self.state.balances.get(&key).copied().unwrap_or_default();
        let reservation = reservation_id.and_then(|id| self.state.reservations.get(&id));
        // Recorded reports and restatements check the actual debit against
        // the original wallet. They do not reassign modeled working holds.
        spot_reduction_capacity(balance, key, reservation, 0) >= debit
    }

    pub(super) fn spend(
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
            let mut reservation = match journal.reservation(self, use_.id) {
                Some(reservation) => reservation,
                None if mode == FinancialAdmissionV1::RecordedFact => {
                    // The fact still spends its real account. A zero-funded
                    // temporary view never invents collateral or resurrects an order.
                    journal
                        .discrepancies
                        .push(FinancialDiscrepancyV1::ReservationOverrun(use_.id));
                    FinancialReservationV1 {
                        id: use_.id,
                        account,
                        parent_id: 0,
                        package_id: 0,
                        remaining: Vec::new(),
                    }
                }
                None => return Err(FinancialErrorV1::InvalidReservation),
            };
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
        mode: FinancialAdmissionV1,
        physical: quantbt_domain::ids::AccountId,
    ) -> FinancialResult<()> {
        let mut reservation = match journal.reservation(self, use_.id) {
            Some(reservation) => reservation,
            None if mode == FinancialAdmissionV1::RecordedFact => FinancialReservationV1 {
                id: use_.id,
                account: physical,
                parent_id: 0,
                package_id: 0,
                remaining: Vec::new(),
            },
            None => return Err(FinancialErrorV1::InvalidReservation),
        };
        if reservation.account != physical {
            return Err(FinancialErrorV1::InvalidReservation);
        }
        let mut unique = BTreeSet::new();
        let mut funded_remainder = Vec::new();
        for required in &use_.required_remainder {
            self.validate_key((reservation.account, required.currency))?;
            if required.count <= 0 || !unique.insert(required.currency) {
                return Err(FinancialErrorV1::InvalidReservation);
            }
            let available = reservation
                .remaining
                .iter()
                .find(|v| v.currency == required.currency)
                .map_or(0, |v| v.count);
            let funded = required.count.min(available);
            if funded < required.count {
                if mode == FinancialAdmissionV1::ModelProposal {
                    return Err(FinancialErrorV1::InvalidReservation);
                }
                journal
                    .discrepancies
                    .push(FinancialDiscrepancyV1::UnfundedRemainder {
                        id: use_.id,
                        currency: required.currency,
                        required: required.count,
                        funded,
                    });
            }
            if funded > 0 {
                funded_remainder.push(ResourceAmountV1 {
                    currency: required.currency,
                    count: funded,
                });
            }
        }
        for resource in &reservation.remaining {
            let required = funded_remainder
                .iter()
                .find(|v| v.currency == resource.currency)
                .map_or(0, |v| v.count);
            let released = resource.count - required;
            let key = (reservation.account, resource.currency);
            journal.change(self, op, key, BalanceBucketV1::Reserved, negate(released)?)?;
            journal.change(self, op, key, BalanceBucketV1::Available, released)?;
        }
        reservation.remaining = funded_remainder;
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

fn spot_hold((account, base): BalanceKeyV1, reservation: Option<&FinancialReservationV1>) -> i128 {
    reservation
        .filter(|reservation| reservation.account == account)
        .and_then(|reservation| {
            reservation
                .remaining
                .iter()
                .find(|row| row.currency == base)
        })
        .map_or(0, |row| i128::from(row.count))
}

/// Only this order may use its own token. Other holds and debt are
/// simultaneous claims, even if another symbol's print arrives first.
/// The FIFO estimate alone may disregard transient IOC/FOK locks.
pub(crate) fn spot_reduction_capacity(
    balance: NativeBalanceV1,
    key: BalanceKeyV1,
    reservation: Option<&FinancialReservationV1>,
    transient: i128,
) -> i128 {
    balance.spot_sale_capacity(spot_hold(key, reservation) + transient)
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
        | K::InventoryTransform { account, .. }
        | K::AssetConversion { account, .. }
        | K::SpotFill { account, .. }
        | K::PositionFill { account, .. }
        | K::PositionFillBySide { account, .. }
        | K::PositionSettlement { account, .. }
        | K::PendingSettlementRevisionV2 { account, .. }
        | K::ModeledSettlementRevisionV3 { account, .. }
        | K::Fee { account }
        | K::SettledCashflow { account, .. } => *account,
        K::Capital { from, to, .. } => from.or(*to).ok_or(FinancialErrorV1::UnknownAccount)?,
        K::Reserve(r) => r.account,
        K::TransferPending(claim) => claim.from,
        K::SettleTransfer { .. } | K::ReturnTransfer { .. } => {
            return Err(FinancialErrorV1::InvalidInput(
                "transfer claim owner lookup required",
            ));
        }
        K::Release { .. } => return Ok(quantbt_domain::ids::AccountId(0)),
        K::Correction { .. } => return Err(FinancialErrorV1::UnsupportedCorrection),
    })
}
