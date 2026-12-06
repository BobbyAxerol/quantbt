//! Qualified credit at an ordinary modeled derivative IOC fill.
use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};

impl CarrySessionV1 {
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
            || order.place.tif != OrderTimeInForceV1::Ioc
            || !matches!(order.place.demand, OrderDemandV1::Lots(_))
            || !matches!(order.place.style, OrderStyleV1::Limit { .. })
        {
            return Ok(None);
        }
        let state = self.order_execution.as_ref().expect("order owner");
        if state.liquidity.is_some()
            || state.package_atomic_preview
            || state.business_plan.is_some()
        {
            return Ok(None);
        }
        let Some(risk) = &state.risk else {
            return Ok(None);
        };
        if !risk
            .profiles
            .iter()
            .any(|profile| profile.method.uses_okx_auto_borrow())
        {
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
        let released = order
            .reservation_id
            .and_then(|id| self.account.state().reservations.get(&id))
            .filter(|reservation| reservation.account == key.0)
            .and_then(|reservation| {
                reservation
                    .remaining
                    .iter()
                    .find(|line| line.currency == key.1)
            })
            .map_or(0, |line| line.count);
        add(balance.available, released)
    }

    /// Journal the projection with existing cash/fee rules, then insert only
    /// the chargeable settlement shortfall. The caller still previews risk and
    /// commits all records together, or drops the packet on rejection.
    pub(super) fn attach_okx_derivative_credit(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
        operations: &mut Vec<FinancialOperationV1>,
    ) -> FinancialResult<Option<BalanceKeyV1>> {
        let Some(key) = self.okx_derivative_credit_order(order)? else {
            return Ok(None);
        };
        let shortage = self.account.position_cash_shortfall(operations, key)?;
        if shortage == 0 {
            return Ok(None);
        }
        let loan = self
            .state
            .borrow
            .get(&key)
            .ok_or(FinancialErrorV1::BorrowCapacity)?;
        let at = event.available_at;
        if loan.recalled
            || loan.terms.law.order_quota().is_some()
            || loan.terms.free_count != 0
            || event.economic_at != at
            || at < loan.terms.available_at
            || i128::from(at) - i128::from(loan.terms.available_at)
                > i128::from(loan.terms.maximum_age_ns)
            || add(self.balance(key.0, key.1)?.principal, shortage)?
                > loan.terms.capacity.min(self.spec(key.1)?.principal_limit)
        {
            return Err(FinancialErrorV1::BorrowCapacity);
        }

        let mut fill = operations.pop().expect("derivative credit requires a fill");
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
        self.reindex_quota_fill(&mut fill, operations.len(), event)?;
        operations.push(fill);
        Ok(Some(key))
    }
}
