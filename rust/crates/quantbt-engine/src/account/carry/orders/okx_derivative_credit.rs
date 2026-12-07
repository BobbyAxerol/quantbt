//! Qualified settlement credit for modeled linear orders.
use super::metadata::{event_times, order_error};
use crate::{
    account::{carry::*, native_currency::*, risk::RiskRequestV1},
    orders::{execution_v1::*, lifecycle_v1::EconomicOrdinalV1},
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) const CREDIT_REMAINDER_CANCELED: &str = "BORROW_CAPACITY_REMAINDER_CANCELED";

#[derive(Default)]
struct WorkingCreditExposure {
    pending: Vec<(usize, i64, i64)>,
    candidate: i128,
}

impl CarrySessionV1 {
    pub(in crate::account::carry) fn uses_okx_working_credit(&self, key: BalanceKeyV1) -> bool {
        self.mode == FinancialAdmissionV1::ModelProposal
            && self
                .order_execution
                .as_ref()
                .and_then(|orders| orders.risk.as_deref())
                .is_some_and(|risk| {
                    risk.profiles.iter().any(|profile| {
                        profile.account == key.0
                            && profile.method.uses_okx_working_credit()
                            && profile.method.okx_account_policy().is_some_and(|policy| {
                                policy.loans.iter().any(|loan| loan.currency == key.1)
                            })
                    })
                })
    }

    pub(super) fn uses_okx_derivative_credit(&self, key: BalanceKeyV1) -> bool {
        self.order_execution
            .as_ref()
            .and_then(|orders| orders.risk.as_deref())
            .is_some_and(|risk| {
                risk.profiles.iter().any(|profile| {
                    profile.account == key.0
                        && profile.method.uses_okx_auto_borrow()
                        && profile.method.okx_account_policy().is_some_and(|policy| {
                            policy.loans.iter().any(|loan| loan.currency == key.1)
                        })
                })
            })
    }

    pub(super) fn okx_derivative_credit_order(
        &self,
        order: &NativeOrderV1,
    ) -> FinancialResult<Option<BalanceKeyV1>> {
        if self.mode != FinancialAdmissionV1::ModelProposal
            || !matches!(order.place.demand, OrderDemandV1::Lots(_))
            || !matches!(order.place.style, OrderStyleV1::Limit { .. })
        {
            return Ok(None);
        }
        let state = self.order_execution.as_ref().expect("order owner");
        if state.package_atomic_preview || state.business_plan.is_some() {
            return Ok(None);
        }
        let Some(risk) = &state.risk else {
            return Ok(None);
        };
        let Some(profile) = risk.profiles.iter().find(|profile| {
            profile.account == order.place.account && profile.method.uses_okx_auto_borrow()
        }) else {
            return Ok(None);
        };
        let working = profile.method.uses_okx_working_credit();
        let qualified = match order.place.tif {
            OrderTimeInForceV1::Ioc => state.liquidity.is_none() || working,
            OrderTimeInForceV1::Fok => state.liquidity.is_some() && working,
            OrderTimeInForceV1::Gtc => working,
            _ => false,
        };
        if !qualified {
            return Ok(None);
        }
        let binding = self.effective_order_binding(order)?;
        let OrderInstrumentKindV1::Position { instrument } = binding.kind else {
            return Ok(None);
        };
        let definition = &self.account.plan.instruments[instrument.0 as usize];
        let key = (order.place.account, definition.settlement);
        if definition.product != FinancialProductV1::Linear
            || !self.uses_okx_derivative_credit(key)
            || binding
                .maker_fees
                .iter()
                .chain(&binding.taker_fees)
                .any(|fee| fee.currency != u32::from(key.1.0))
        {
            return Ok(None);
        }
        Ok(Some(key))
    }

    pub(super) fn okx_derivative_reservable(
        &self,
        order: &NativeOrderV1,
        key: BalanceKeyV1,
    ) -> FinancialResult<i64> {
        let balance = self.balance(key.0, key.1)?;
        add(balance.available, self.order_quota_owned(order, key.1)?)
    }

    pub(super) fn derivative_credit_hold(
        required: &[ResourceAmountV1],
        key: BalanceKeyV1,
        owned: i64,
    ) -> i64 {
        required
            .iter()
            .find(|amount| amount.currency == key.1)
            .map_or(0, |amount| amount.count.saturating_sub(owned.max(0)).max(0))
    }

    pub(super) fn derivative_credit_remainder(
        &self,
        order: &NativeOrderV1,
        operations: &[FinancialOperationV1],
        required: &mut Vec<ResourceAmountV1>,
    ) -> FinancialResult<Option<(BalanceKeyV1, i64)>> {
        let Some(key) = self.okx_derivative_credit_order(order)? else {
            return Ok(None);
        };
        let preview = self.account.preview_batch(
            operations,
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )?;
        let available = preview
            .effects(&self.account)?
            .balances
            .iter()
            .find(|effect| effect.key == key)
            .map(|effect| effect.after.available)
            .unwrap_or(self.balance(key.0, key.1)?.available)
            .max(0);
        let hold = Self::derivative_credit_hold(required, key, available);
        if let Some(line) = required.iter_mut().find(|line| line.currency == key.1) {
            line.count = line.count.min(available);
        }
        required.retain(|line| line.count > 0);
        Ok((hold > 0).then_some((key, hold)))
    }

    pub(super) fn derivative_credit_limit(
        &self,
        key: BalanceKeyV1,
        at: i64,
    ) -> FinancialResult<Option<i64>> {
        let Some(loan) = self.state.borrow.get(&key) else {
            return Ok(None);
        };
        if loan.recalled
            || loan.terms.law.order_quota().is_some()
            || loan.terms.free_count != 0
            || at < loan.terms.available_at
            || i128::from(at) - i128::from(loan.terms.available_at)
                > i128::from(loan.terms.maximum_age_ns)
        {
            return Ok(None);
        }
        Ok(Some(
            loan.terms.capacity.min(self.spec(key.1)?.principal_limit),
        ))
    }

    fn check_derivative_credit_capacity(
        &self,
        key: BalanceKeyV1,
        count: i64,
        at: i64,
    ) -> FinancialResult<()> {
        if count == 0 {
            return Ok(());
        }
        let limit = self
            .derivative_credit_limit(key, at)?
            .ok_or(FinancialErrorV1::BorrowCapacity)?;
        if add(self.balance(key.0, key.1)?.principal, count)? > limit {
            return Err(FinancialErrorV1::BorrowCapacity);
        }
        Ok(())
    }

    pub(super) fn projected_derivative_credit_interest(
        &self,
        key: BalanceKeyV1,
        at: i64,
        applied_borrow: Option<&FinancialOperationV1>,
    ) -> FinancialResult<i64> {
        let loan = self
            .state
            .borrow
            .get(&key)
            .ok_or(FinancialErrorV1::BorrowCapacity)?;
        let mut principal = self.balance(key.0, key.1)?.principal;
        let mut accrued_through = loan.accrued_through;
        // A carry Borrow preview already closed the old interval in its
        // ledger fork. Only forecast from that draw to this cutoff.
        if let Some(operation) = applied_borrow
            && let FinancialOperationKindV1::Borrow { account, amount } = operation.kind
            && (account, amount.currency) == key
        {
            principal = add(principal, amount.count)?;
            accrued_through = operation.economic_at;
        }
        crate::account::carry::math::interest_count(
            self.spec(key.1)?,
            principal,
            &loan.terms,
            accrued_through,
            at,
            false,
        )
    }

    pub(super) fn working_derivative_credit(
        &self,
        order: &NativeOrderV1,
        key: BalanceKeyV1,
        at: i64,
        prefix: &[FinancialOperationV1],
    ) -> FinancialResult<i64> {
        let required = self.order_required_resources_at(order, at, prefix)?;
        Ok(Self::derivative_credit_hold(
            &required,
            key,
            self.order_quota_owned(order, key.1)?,
        ))
    }

    /// The completion envelope checks the candidate after each pending subset.
    /// Also check the same subsets after the candidate executes first. Terms
    /// updates may already have left some subsets short before this visit.
    pub(super) fn check_working_derivative_credit_after(
        &self,
        candidate: &NativeOrderV1,
        operations: &[FinancialOperationV1],
        request: &RiskRequestV1,
        remainder: Option<(BalanceKeyV1, i64)>,
    ) -> FinancialResult<BTreeSet<usize>> {
        if !request.profiles.iter().any(|profile| {
            profile.account == candidate.place.account && profile.method.uses_okx_working_credit()
        }) {
            return Ok(BTreeSet::new());
        }

        let at = request.frame.as_of;
        let mut wallets = BTreeMap::<BalanceKeyV1, WorkingCreditExposure>::new();
        if let Some((key, count)) = remainder
            && self.okx_derivative_credit_order(candidate)? == Some(key)
        {
            wallets.entry(key).or_default().candidate = i128::from(count);
        }
        for (index, commitment) in request.commitments.iter().enumerate() {
            let (_, pending) = self.order_snapshot(commitment.commitment_id)?;
            if pending.place.tif == OrderTimeInForceV1::Gtc
                && let Some(key) = self.okx_derivative_credit_order(&pending)?
            {
                let before = commitment
                    .operations
                    .iter()
                    .find_map(|operation| match operation.kind {
                        FinancialOperationKindV1::Borrow { account, amount }
                            if (account, amount.currency) == key =>
                        {
                            Some(amount.count)
                        }
                        _ => None,
                    })
                    .unwrap_or(0);
                let after = self.working_derivative_credit(&pending, key, at, operations)?;
                if before != 0 || after != 0 {
                    wallets
                        .entry(key)
                        .or_default()
                        .pending
                        .push((1 << index, before, after));
                }
            }
        }
        // The candidate packet can increase principal but contains no
        // repayments. Include its draws without releasing another order's cash.
        for operation in operations {
            if let FinancialOperationKindV1::Borrow { account, amount } = operation.kind
                && let Some(wallet) = wallets.get_mut(&(account, amount.currency))
            {
                wallet.candidate += i128::from(amount.count);
            }
        }
        let mut unavailable = BTreeSet::new();
        for (key, wallet) in wallets {
            let limit = self.derivative_credit_limit(key, at)?.unwrap_or(0);
            let headroom = i128::from((limit - self.balance(key.0, key.1)?.principal).max(0));
            let full_before: i128 = wallet.pending.iter().map(|(_, n, _)| i128::from(*n)).sum();
            let full_after: i128 = wallet.pending.iter().map(|(_, _, n)| i128::from(*n)).sum();
            if full_before.max(full_after + wallet.candidate) <= headroom {
                continue;
            }
            for mask in 0..(1 << request.commitments.len()) {
                let (mut before, mut after) = (0, wallet.candidate);
                for &(bit, original, projected) in &wallet.pending {
                    if mask & bit != 0 {
                        before += i128::from(original);
                        after += i128::from(projected);
                    }
                }
                if after > headroom.max(before) {
                    return Err(FinancialErrorV1::BorrowCapacity);
                }
                if before > headroom {
                    unavailable.insert(mask);
                }
            }
        }
        Ok(unavailable)
    }

    /// Keep an executable partial when only its new working reserve fails.
    /// Recheck the same fill and any actual draw with the remainder removed.
    pub(super) fn cancel_unfunded_credit_leaves(
        &self,
        old: &NativeOrderV1,
        next: &mut NativeOrderV1,
        event: &CarryEventV1,
        operations: &mut Vec<FinancialOperationV1>,
        ordinal: EconomicOrdinalV1,
        allow_price_levels: bool,
    ) -> FinancialResult<()> {
        if let Some(id) = next.reservation_id.take() {
            let popped = operations.pop();
            if !matches!(popped.map(|op| op.kind),
                Some(FinancialOperationKindV1::Reserve(reservation)) if reservation.id == id)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "missing partial order reserve",
                ));
            }
        }
        self.check_order_risk_inner(
            old,
            operations,
            event.available_at,
            allow_price_levels,
            false,
            None,
        )?;
        next.lifecycle
            .cancel_effective_with_ordinal(event_times(event), ordinal)
            .map_err(order_error)?;
        Ok(())
    }

    pub(super) fn preview_derivative_order_credit(
        &self,
        old: &NativeOrderV1,
        next: &NativeOrderV1,
        event: &CarryEventV1,
        operations: &mut Vec<FinancialOperationV1>,
    ) -> FinancialResult<()> {
        let minimum_draw = if next.place.tif == OrderTimeInForceV1::Gtc
            && let Some(key) = self.okx_derivative_credit_order(next)?
        {
            let binding = self.effective_order_binding(next)?;
            if !next.place.post_only
                && binding.maker_fees != binding.taker_fees
                && self
                    .order_execution
                    .as_ref()
                    .is_some_and(|orders| orders.liquidity.is_none())
            {
                // An ordinary quote can name either fee role. A standing book
                // order instead has a native passive execution route.
                return Err(FinancialErrorV1::InvalidInput(
                    "pending order risk completion has ambiguous fee role",
                ));
            }
            let required = self.order_required_resources(next, event)?;
            Self::derivative_credit_hold(&required, key, self.okx_derivative_reservable(old, key)?)
        } else {
            0
        };
        self.attach_okx_derivative_credit(next, event, operations, minimum_draw)?;
        Ok(())
    }

    /// Stage the settlement shortage revealed by the native cash journal.
    /// Admission may ask for a conservative working bound in its disposable
    /// completion packet. The actual fill calls this with a zero lower bound.
    pub(super) fn attach_okx_derivative_credit(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
        operations: &mut Vec<FinancialOperationV1>,
        minimum_draw: i64,
    ) -> FinancialResult<Option<BalanceKeyV1>> {
        let Some(key) = self.okx_derivative_credit_order(order)? else {
            return Ok(None);
        };
        let shortage = self
            .account
            .position_cash_shortfall(operations, key)?
            .max(minimum_draw);
        if shortage == 0 {
            return Ok(None);
        }
        let at = event.available_at;
        if event.economic_at != at {
            return Err(FinancialErrorV1::BorrowCapacity);
        }
        self.check_derivative_credit_capacity(key, shortage, at)?;

        let start = operations
            .iter()
            .position(|op| op.kind.position_fill().is_some())
            .ok_or(FinancialErrorV1::InvalidInput(
                "derivative credit requires a fill",
            ))?;
        let fills = operations.split_off(start);
        let mut accrual = Vec::new();
        self.accrue_into(event, &mut self.state.clone(), key.0, key.1, &mut accrual)?;
        for kind in accrual.into_iter().map(|operation| operation.kind).chain([
            FinancialOperationKindV1::Borrow {
                account: key.0,
                amount: ResourceAmountV1 {
                    currency: key.1,
                    count: shortage,
                },
            },
        ]) {
            let mut operation = self.order_operation(operations.len() as u64, event, kind)?;
            operation.correlation_id = order.place.order_id;
            operations.push(operation);
        }
        for mut fill in fills {
            self.reindex_quota_fill(&mut fill, operations.len(), event)?;
            operations.push(fill);
        }
        Ok(Some(key))
    }
}
