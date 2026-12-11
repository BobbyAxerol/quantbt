//! Potential credit is derived from working leaves and the order's owned reserve.
use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};
use quantbt_domain::ids::CurrencyId;

impl CarrySessionV1 {
    pub(in crate::account::carry) fn order_quota_active(&self) -> bool {
        self.state
            .borrow
            .values()
            .any(|loan| loan.terms.law.order_quota().is_some())
    }

    pub(super) fn uses_okx_order_quota(&self, key: BalanceKeyV1) -> bool {
        self.order_execution
            .as_ref()
            .and_then(|orders| orders.risk.as_deref())
            .is_some_and(|risk| {
                risk.profiles.iter().any(|profile| {
                    profile.account == key.0
                        && profile.method.okx_account_policy().is_some_and(|policy| {
                            policy.loans.iter().any(|loan| loan.currency == key.1)
                        })
                })
            })
    }

    pub(in crate::account::carry) fn guard_order_quota_activation(
        &self,
        key: BalanceKeyV1,
        law: RateLawV1,
    ) -> FinancialResult<()> {
        let existing = self
            .state
            .borrow
            .get(&key)
            .is_some_and(|loan| loan.terms.law.order_quota().is_some());
        if !existing && law.order_quota().is_none() {
            return Ok(());
        }
        if let RateLawV1::OrderQuotaPerPeriod { quantum, .. } = law
            && quantum != self.spec(key.1)?.quantum.step()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order loan quota currency quantum mismatch",
            ));
        }
        if existing && law.order_quota().is_none()
            || self.mode != FinancialAdmissionV1::ModelProposal
            || self.order_execution.as_ref().is_some_and(|state| {
                (state.risk.is_some() && !self.uses_okx_order_quota(key))
                    || state.liquidity.is_some()
                    || !state.algorithms.is_empty()
                    || !state.packages.is_empty()
                    || !state.close_all.is_empty()
                    || state.business_plan.is_some()
                    || state
                        .orders
                        .iter()
                        .any(|(_, order)| order.place.account == key.0)
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order loan quota requires a fresh ordinary modeled order owner",
            ));
        }
        Ok(())
    }

    pub(super) fn guard_order_quota_action(&self, action: &OrderActionV1) -> FinancialResult<()> {
        let qualified_setup = match action {
            OrderActionV1::Configure {
                risk: Some(risk), ..
            } => self
                .state
                .borrow
                .iter()
                .filter(|(_, loan)| loan.terms.law.order_quota().is_some())
                .all(|(key, _)| {
                    risk.profiles.iter().any(|profile| {
                        profile.account == key.0
                            && profile.method.okx_account_policy().is_some_and(|policy| {
                                policy.loans.iter().any(|loan| loan.currency == key.1)
                            })
                    })
                }),
            _ => false,
        };
        if self.order_quota_active()
            && !qualified_setup
            && !matches!(
                action,
                OrderActionV1::Configure { risk: None, .. }
                    | OrderActionV1::ConfigureRiskObservationsV2(_)
                    | OrderActionV1::Submit(_)
                    | OrderActionV1::CommandArrival(_)
                    | OrderActionV1::Opportunity(_)
                    | OrderActionV1::Match { .. }
                    | OrderActionV1::Expire { .. }
                    | OrderActionV1::Feedback { .. }
                    | OrderActionV1::AccountFeedback { .. }
                    | OrderActionV1::Decision { .. }
            )
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order loan quota supports ordinary modeled quote matching",
            ));
        }
        Ok(())
    }

    pub(super) fn order_quota_base(
        &self,
        order: &NativeOrderV1,
    ) -> FinancialResult<Option<CurrencyId>> {
        if !self.order_quota_active() || order.place.side != -1 || order.place.reduce_only {
            return Ok(None);
        }
        let binding = self.effective_order_binding(order)?;
        let OrderInstrumentKindV1::Spot { base, quote } = binding.kind else {
            return Ok(None);
        };
        if self
            .state
            .borrow
            .get(&(order.place.account, base))
            .is_none_or(|loan| loan.terms.law.order_quota().is_none())
        {
            return Ok(None);
        }
        if binding.quantity_quantum.step() != self.spec(base)?.quantum.step()
            || !matches!(order.place.demand, OrderDemandV1::Lots(_))
            || !matches!(order.place.style, OrderStyleV1::Limit { .. })
            || !matches!(
                order.place.tif,
                OrderTimeInForceV1::Gtc | OrderTimeInForceV1::Gtd { .. }
            )
            || binding
                .maker_fees
                .iter()
                .chain(&binding.taker_fees)
                .any(|fee| fee.currency != u32::from(quote.0))
        {
            return Err(FinancialErrorV1::InvalidInput(
                "ORDER_QUOTA_UNSUPPORTED_ORDER",
            ));
        }
        Ok(Some(base))
    }

    pub(super) fn order_quota_owned(
        &self,
        order: &NativeOrderV1,
        base: CurrencyId,
    ) -> FinancialResult<i64> {
        let Some(id) = order.reservation_id else {
            return Ok(0);
        };
        let reservation = self
            .account
            .state()
            .reservations
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidReservation)?;
        if reservation.account != order.place.account
            || reservation.remaining.len() != 1
            || reservation.remaining[0].currency != base
        {
            return Err(FinancialErrorV1::InvalidReservation);
        }
        Ok(reservation.remaining[0].count)
    }

    fn order_quota_leaves(order: &NativeOrderV1) -> FinancialResult<i64> {
        i64::try_from(order.lifecycle.quantities().working).map_err(|_| FinancialErrorV1::Overflow)
    }

    fn order_quota_capacity(
        &self,
        order: &NativeOrderV1,
        base: CurrencyId,
        count: i64,
        at: i64,
    ) -> FinancialResult<()> {
        if count == 0 {
            return Ok(());
        }
        let key = (order.place.account, base);
        let loan = &self.state.borrow[&key];
        let capacity = loan.terms.capacity.min(self.spec(base)?.principal_limit);
        let used = add(
            add(self.balance(key.0, base)?.principal, count)?,
            self.pending_order_quota(key, Some(order.place.order_id))?,
        )?;
        if loan.recalled
            || used > capacity
            || at < loan.terms.available_at
            || i128::from(at) - i128::from(loan.terms.available_at)
                > i128::from(loan.terms.maximum_age_ns)
        {
            return Err(FinancialErrorV1::BorrowCapacity);
        }
        Ok(())
    }

    pub(in crate::account::carry) fn pending_order_quota(
        &self,
        key: BalanceKeyV1,
        excluded: Option<u64>,
    ) -> FinancialResult<i64> {
        let Some(state) = self.order_execution.as_ref() else {
            return Ok(0);
        };
        let base = key.1;
        let mut pending = 0;
        for handle in state.indexes.active_priority_iter() {
            let working = state
                .orders
                .get(handle)
                .ok_or(FinancialErrorV1::InvalidInput("stale quota order index"))?;
            if excluded != Some(working.place.order_id)
                && working.place.account == key.0
                && self.order_quota_base(working)? == Some(base)
            {
                let held = Self::order_quota_leaves(working)?
                    .saturating_sub(self.order_quota_owned(working, base)?);
                pending = add(pending, held)?;
            }
        }
        Ok(pending)
    }

    pub(super) fn order_quota_reservation(
        &self,
        order: &NativeOrderV1,
        base: CurrencyId,
        resources: Vec<ResourceAmountV1>,
        owned_limit: i64,
        projected_draw: i64,
        at: i64,
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        let required = Self::order_quota_leaves(order)?;
        if resources.as_slice()
            != [ResourceAmountV1 {
                currency: base,
                count: required,
            }]
        {
            return Err(FinancialErrorV1::InvalidInput(
                "ORDER_QUOTA_UNSUPPORTED_DEBIT",
            ));
        }
        let owned = required.min(owned_limit.max(0));
        // The live book still has the pre-fill principal. Count any draw in
        // this packet with the quota held by the working remainder.
        self.order_quota_capacity(order, base, add(required - owned, projected_draw)?, at)?;
        Ok((owned > 0)
            .then_some(ResourceAmountV1 {
                currency: base,
                count: owned,
            })
            .into_iter()
            .collect())
    }

    pub(super) fn order_quota_available(
        &self,
        order: &NativeOrderV1,
        base: CurrencyId,
    ) -> FinancialResult<i64> {
        add(
            self.balance(order.place.account, base)?.available,
            self.order_quota_owned(order, base)?,
        )
    }

    pub(super) fn preview_order_quota(
        &self,
        mut operations: Vec<FinancialOperationV1>,
        order: &NativeOrderV1,
        base: CurrencyId,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        let mut fill = operations.pop().expect("completion fill");
        self.append_order_quota_draw(
            &mut operations,
            order,
            base,
            event,
            &fill,
            self.order_quota_available(order, base)?,
        )?;
        self.reindex_quota_fill(&mut fill, operations.len(), event)?;
        operations.push(fill);
        let key = (order.place.account, base);
        if self.uses_okx_order_quota(key) {
            self.check_order_risk(order, &operations, event.available_at)?;
        }
        self.prepare_quota_order_financial(&operations, key)?;
        Ok(())
    }

    pub(super) fn reindex_quota_fill(
        &self,
        fill: &mut FinancialOperationV1,
        offset: usize,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        let identity = self.order_operation(offset as u64, event, fill.kind.clone())?;
        fill.operation_id = identity.operation_id;
        fill.source_event_id = identity.source_event_id;
        Ok(())
    }

    pub(super) fn append_order_quota_draw(
        &self,
        operations: &mut Vec<FinancialOperationV1>,
        order: &NativeOrderV1,
        base: CurrencyId,
        event: &CarryEventV1,
        fill: &FinancialOperationV1,
        owned: i64,
    ) -> FinancialResult<(i64, i64)> {
        let account = order.place.account;
        let ((owner, currency), spent) =
            fill.spot_reduction_debit()
                .ok_or(FinancialErrorV1::InvalidInput(
                    "ORDER_QUOTA_UNSUPPORTED_DEBIT",
                ))?;
        let spent = i64::try_from(spent).map_err(|_| FinancialErrorV1::Overflow)?;
        if (owner, currency) != (account, base) || spent > Self::order_quota_leaves(order)? {
            return Err(FinancialErrorV1::InvalidInput(
                "ORDER_QUOTA_UNSUPPORTED_DEBIT",
            ));
        }
        let draw = (spent - owned.max(0)).max(0);
        self.order_quota_capacity(order, base, draw, event.available_at)?;
        if draw > 0 {
            let mut accrual = Vec::new();
            self.accrue_into(event, &mut self.state.clone(), account, base, &mut accrual)?;
            for kind in accrual.into_iter().map(|operation| operation.kind).chain([
                FinancialOperationKindV1::Borrow {
                    account,
                    amount: ResourceAmountV1 {
                        currency: base,
                        count: draw,
                    },
                },
            ]) {
                let mut operation = self.order_operation(operations.len() as u64, event, kind)?;
                operation.correlation_id = order.place.order_id;
                operations.push(operation);
            }
        }
        Ok((spent, draw))
    }
}
