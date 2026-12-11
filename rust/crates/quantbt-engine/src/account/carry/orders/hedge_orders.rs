//! The opt-in order binding stays on the existing causal tape. Market routing
//! uses the physical symbol and account; only the financial position has a side.
use crate::{
    account::{
        carry::*,
        native_currency::*,
        risk::{RiskMethodV1, declared_binance_inverse_hedge, declared_hedge_pool},
    },
    orders::execution_v1::*,
};

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn hedge_order_sides(
        &self,
    ) -> Option<&HedgeOrderSidesV1> {
        match &self.economic.get(&HEDGE_ORDER_SIDES_SETUP_EVENT_ID)?.action {
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding)) => {
                Some(binding)
            }
            _ => None,
        }
    }

    pub(super) fn hedge_scopes(&self) -> impl Iterator<Item = (u64, &HedgeOrderSidesV1)> {
        self.economic
            .range(HEDGE_ORDER_SIDES_SETUP_EVENT_ID..HEDGE_ORDER_SIDES_SETUP_END)
            .filter_map(|(&id, event)| match &event.action {
                CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding)) => {
                    Some((id, binding))
                }
                _ => None,
            })
    }

    fn hedge_scope_for_order(
        &self,
        order_id: u64,
    ) -> FinancialResult<(&HedgeOrderSidesV1, PositionSideV1)> {
        self.hedge_scopes()
            .find_map(|(_, binding)| {
                binding
                    .position_sides
                    .get(&order_id)
                    .map(|side| (binding, *side))
            })
            .ok_or(FinancialErrorV1::InvalidInput("HEDGE_ORDER_SIDE_REQUIRED"))
    }

    pub(in crate::account::carry::orders) fn hedge_order_side(
        &self,
        order_id: u64,
    ) -> FinancialResult<PositionSideV1> {
        match self.hedge_order_sides() {
            None => Ok(PositionSideV1::Net),
            Some(_) => self.hedge_scope_for_order(order_id).map(|(_, side)| side),
        }
    }

    pub(super) fn validate_hedge_order_setup(
        &self,
        event: &CarryEventV1,
        binding: &HedgeOrderSidesV1,
    ) -> FinancialResult<()> {
        let invalid = FinancialErrorV1::InvalidInput("HEDGE_ORDER_SETUP_SCOPE");
        let modeled_profile = self.economic.values().find_map(|row| match &row.action {
            CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(book))
                if book.fidelity.has_modeled_maintenance() =>
            {
                Some(book.fidelity)
            }
            _ => None,
        });
        let modeled = modeled_profile.is_some();
        let joint = modeled_profile.and_then(|fidelity| fidelity.modeled_cross_markets());
        let coin = !modeled
            && self
                .order_execution
                .as_ref()
                .and_then(|owner| owner.risk.as_deref())
                .is_some_and(|risk| declared_binance_inverse_hedge(risk, &self.account.plan));
        let marker_count = self.hedge_scopes().count();
        let single_market = self.account.plan.instruments.len() == 1
            && self.account.plan.currencies.len() == if modeled || coin { 2 } else { 1 };
        let expanded = marker_count > 1 || !single_market;
        let invalid_scope = if let Some(markets) = joint {
            self.account.plan.accounts.len() < 2
                || !markets.trades(binding.account, self.account.plan.accounts[0])
                || !markets.symbols().any(|symbol| symbol == binding.symbol)
        } else if modeled {
            !single_market || marker_count > self.account.plan.accounts.len()
        } else {
            expanded && self.account.plan.accounts.len() < 2
        };
        let order_instrument = self
            .order_execution
            .as_ref()
            .and_then(|orders| orders.bindings.get(&binding.symbol))
            .and_then(|definition| match definition.kind {
                OrderInstrumentKindV1::Position { instrument } => Some(instrument.0),
                _ => None,
            });
        let instrument = if self.order_execution.is_some() {
            order_instrument
        } else {
            Some(binding.symbol)
        };
        if !(HEDGE_ORDER_SIDES_SETUP_EVENT_ID..HEDGE_ORDER_SIDES_SETUP_END)
            .contains(&event.event_id)
            || event.event_id - HEDGE_ORDER_SIDES_SETUP_EVENT_ID >= marker_count as u64
            || self.hedge_order_sides().is_none()
            || !self.account.plan.accounts.contains(&binding.account)
            || invalid_scope
            || instrument
                .and_then(|id| self.account.plan.instruments.get(id as usize))
                .is_none_or(|item| {
                    item.product
                        != if coin {
                            FinancialProductV1::Inverse
                        } else {
                            FinancialProductV1::Linear
                        }
                        || !item.accepts_price(1.0)
                        || item.accepts_price(0.0)
                })
            || self.hedge_scopes().any(|(id, other)| {
                id != event.event_id
                    && ((binding.account, binding.symbol) == (other.account, other.symbol)
                        || binding
                            .position_sides
                            .keys()
                            .any(|id| other.position_sides.contains_key(id)))
            })
            || binding
                .position_sides
                .iter()
                .any(|(&id, &side)| id > i64::MAX as u64 || side == PositionSideV1::Net)
        {
            return Err(invalid);
        }
        match &self.order_execution {
            None if self.mode == FinancialAdmissionV1::RecordedFact
                && binding.position_sides.is_empty() =>
            {
                Ok(())
            }
            Some(order)
                if self.mode == FinancialAdmissionV1::ModelProposal
                    && (joint.is_some() || expanded && !modeled || order.bindings.len() == 1)
                    && order.orders.is_empty()
                    && self
                        .hedge_scopes()
                        .map(|(_, scope)| scope.position_sides.len())
                        .sum::<usize>()
                        <= order.profile.maximum_orders
                    && order.risk.as_ref().is_some_and(|risk| {
                        if self.account.plan.accounts.len() > 1 {
                            declared_hedge_pool(risk, &self.account.plan.accounts).is_some()
                        } else {
                            risk.profiles.len() == 1
                                && risk.profiles[0].account == binding.account
                                && (coin || risk.profiles[0].method == RiskMethodV1::Gross)
                        }
                    }) =>
            {
                Ok(())
            }
            _ => Err(invalid),
        }
    }

    pub(super) fn guard_hedge_order_action(&self, action: &OrderActionV1) -> FinancialResult<()> {
        if self.hedge_order_sides().is_none() {
            return Ok(());
        }
        match action {
            OrderActionV1::ConfigureLiquidity(book) if !book.fidelity.is_bar_model() => Ok(()),
            OrderActionV1::ConfigureLiquidity(book) if book.fidelity.has_modeled_maintenance() => {
                Ok(())
            }
            OrderActionV1::ConfigureAlgorithms(_)
            | OrderActionV1::AlgorithmWake { .. }
            | OrderActionV1::BarLiquidityFeedback { .. }
            | OrderActionV1::BarLiquidityFeedbackV2 { .. }
            | OrderActionV1::ModeledBarPathFailedV1 { .. }
            | OrderActionV1::ModeledBarPathSuffixStepV1 { .. }
            | OrderActionV1::ModeledBarProtectionAgendaV1 { .. }
            | OrderActionV1::ModeledBarProtectionVisitV1 { .. }
                if self.modeled_maintenance_enabled() =>
            {
                Ok(())
            }
            OrderActionV1::Configure { .. }
            | OrderActionV1::ConfigureHedgeOrderSidesV1(_)
            | OrderActionV1::ConfigureRiskObservations(_)
            | OrderActionV1::ConfigureRiskObservationsV2(_)
            | OrderActionV1::Submit(_)
            | OrderActionV1::CommandArrival(_)
            | OrderActionV1::Opportunity(_)
            | OrderActionV1::Match { .. }
            | OrderActionV1::Liquidity(_)
            | OrderActionV1::LiquidityMatch { .. }
            | OrderActionV1::LiquidityPrint { .. }
            | OrderActionV1::LiquidityFeedback { .. }
            | OrderActionV1::Feedback { .. }
            | OrderActionV1::AccountFeedback { .. }
            | OrderActionV1::Decision { .. }
            | OrderActionV1::Expire { .. }
            | OrderActionV1::MaintenanceCheckBySide { .. } => Ok(()),
            _ => Err(FinancialErrorV1::InvalidInput("HEDGE_ORDER_SCOPE")),
        }
    }

    pub(super) fn guard_hedge_order_commands(
        &self,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        if self.hedge_order_sides().is_none() {
            return Ok(());
        }
        for command in commands {
            match &command.kind {
                OrderCommandKindV1::Place(place) => {
                    let (binding, side) = self.hedge_scope_for_order(place.order_id)?;
                    let increases = match side {
                        PositionSideV1::Long => place.side == 1,
                        PositionSideV1::Short => place.side == -1,
                        PositionSideV1::Net => false,
                    };
                    if place.account != binding.account
                        || place.symbol != binding.symbol
                        || !matches!(place.side, -1 | 1)
                        || !matches!(place.demand, OrderDemandV1::Lots(_))
                        || side == PositionSideV1::Net
                        || increases == place.reduce_only
                    {
                        return Err(FinancialErrorV1::InvalidInput("HEDGE_ORDER_DIRECTION"));
                    }
                }
                OrderCommandKindV1::Amend { order_id, .. }
                | OrderCommandKindV1::Cancel { order_id } => {
                    self.hedge_order_side(*order_id)?;
                }
            }
        }
        Ok(())
    }

    pub(super) fn bind_order_position_fill(
        &self,
        order: &NativeOrderV1,
        operation: &mut FinancialOperationV1,
    ) -> FinancialResult<()> {
        let position_side = self.hedge_order_side(order.place.order_id)?;
        if position_side == PositionSideV1::Net {
            return Ok(());
        }
        let FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            lots,
            price,
        } = operation.kind
        else {
            return Err(FinancialErrorV1::InvalidInput("HEDGE_ORDER_SCOPE"));
        };
        operation.kind = FinancialOperationKindV1::PositionFillBySide {
            account,
            instrument,
            position_side,
            lots,
            price,
        };
        Ok(())
    }
}
