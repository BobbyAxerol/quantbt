//! Research-only controller metadata over one existing CarrySession account.
//! The optional state is absent on legacy requests. No fill operation is built here.
mod execution;
mod state;
#[cfg(test)]
mod tests;

use crate::{
    account::{carry::*, native_currency::*},
    orders::{bar_controller_v1::*, execution_v1::*},
};
use quantbt_domain::quantity_contract::{DecimalQuantumV1, ExactDecimalV1, PriceDomain};
pub(in crate::account::carry) use state::BarControllerStateV1;
use state::*;

fn invalid<T>(reason: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(reason))
}

fn quantum(text: &str) -> FinancialResult<DecimalQuantumV1> {
    Ok(DecimalQuantumV1::new(text.parse::<ExactDecimalV1>()?)?)
}

fn source_clock(event: &CarryEventV1, bar: u64, range: bool) -> FinancialResult<()> {
    let start = i64::try_from(bar).map_err(|_| FinancialErrorV1::Overflow)?;
    if start % BAR_HOUR_NS_V1 != 0 || !event.fees.is_empty() {
        return invalid("bar controller aligned hour/fee-free source required");
    }
    let economic = if range {
        start.checked_add(BAR_HOUR_NS_V1)
    } else {
        Some(start)
    }
    .ok_or(FinancialErrorV1::Overflow)?;
    let delay = if range {
        BAR_RANGE_DELAY_NS_V1
    } else {
        BAR_OPEN_DELAY_NS_V1
    };
    let at = economic
        .checked_add(delay)
        .ok_or(FinancialErrorV1::Overflow)?;
    if (event.economic_at, event.available_at, event.received_at) != (economic, at, at) {
        return invalid("bar controller source clock differs from frozen modeled delays");
    }
    Ok(())
}

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn configure_bar_controller(
        &mut self,
        event: &CarryEventV1,
        config: &BarControllerConfigV1,
    ) -> FinancialResult<()> {
        self.configure_bar_controller_with_budget(event, config, None)
    }

    pub(in crate::account::carry::orders) fn configure_bar_controller_v2(
        &mut self,
        event: &CarryEventV1,
        config: &BarControllerConfigV1,
        audit_budget: &BarControllerAuditBudgetV2,
    ) -> FinancialResult<()> {
        audit_budget.validate()?;
        self.configure_bar_controller_with_budget(event, config, Some(audit_budget.clone()))
    }

    fn configure_bar_controller_with_budget(
        &mut self,
        event: &CarryEventV1,
        config: &BarControllerConfigV1,
        audit_budget: Option<BarControllerAuditBudgetV2>,
    ) -> FinancialResult<()> {
        if self.bar_controller.is_some()
            || self.mode != FinancialAdmissionV1::ModelProposal
            || config.policy_id == 0
            || config.command_id_base == 0
            || config.budget_count <= 0
            || !event.fees.is_empty()
            || event.available_at != event.economic_at
            || event.received_at != event.available_at
        {
            return invalid("bar controller configuration lifetime/model/identity");
        }
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if [
            order.profile.submit_latency_ns,
            order.profile.cancel_latency_ns,
            order.profile.amend_latency_ns,
            order.profile.feedback_latency_ns,
        ]
        .iter()
        .any(|v| *v != 0)
            || order.liquidity.is_some()
            || !order.algorithms.is_empty()
            || !order.packages.is_empty()
            || order.business_plan.is_some()
            || order.risk.is_none()
            || order.risk_observations.is_none()
        {
            return invalid(
                "bar controller requires zero-latency modeled orders and committed-price native risk",
            );
        }
        let binding = order
            .bindings
            .get(&config.symbol)
            .ok_or(FinancialErrorV1::UnknownInstrument)?;
        let instrument = self
            .account
            .plan
            .instruments
            .get(config.instrument.0 as usize)
            .ok_or(FinancialErrorV1::UnknownInstrument)?;
        let usd = self
            .account
            .plan
            .currencies
            .get(BAR_USD_V1.0 as usize)
            .ok_or(FinancialErrorV1::UnknownCurrency)?;
        if binding.kind
            != (OrderInstrumentKindV1::Position {
                instrument: config.instrument,
            })
            || binding.price_quantum != quantum("0.01")?
            || binding.quantity_quantum != quantum("0.001")?
            || order.price_tick_multiples.get(&config.symbol) != Some(&1)
            || instrument.settlement != BAR_USD_V1
            || instrument.multiplier != "1".parse::<ExactDecimalV1>()?
            || instrument.product != FinancialProductV1::Linear
            || instrument.price_domain != PriceDomain::Positive
            || instrument.quantity_quantum != binding.quantity_quantum
            || usd.quantum != quantum("0.00000001")?
            || self
                .account
                .plan
                .currencies
                .iter()
                .any(|v| v.principal_limit != 0)
            || !self.account.plan.accounts.contains(&config.account)
            || self
                .account
                .state()
                .balances
                .values()
                .any(|v| v.principal != 0 || v.interest != 0)
            || self
                .account
                .state()
                .positions
                .get(&(config.account, config.instrument))
                .is_some_and(|v| v.lots != 0)
            || order
                .bindings
                .values()
                .filter(|b| b.kind == binding.kind)
                .count()
                != 1
            || self.state.products.managed.contains(&config.instrument)
        {
            return invalid(
                "bar controller USD-index product/grid/exclusive-flat/no-borrow binding",
            );
        }
        let id_limit = config
            .command_id_base
            .checked_add(order.profile.maximum_orders as u64)
            .filter(|v| *v <= i64::MAX as u64)
            .ok_or(FinancialErrorV1::Overflow)?;
        if self.retention == FinancialRetentionV1::Audit {
            let required = self.economic.values().try_fold(0_usize, |count, row| {
                let rows = match row.action {
                    CarryActionV1::Order(OrderActionV1::BarControllerOpen(_)) => 5,
                    CarryActionV1::Order(OrderActionV1::BarControllerRange(_)) => 2,
                    _ => 0,
                };
                count.checked_add(rows).ok_or(FinancialErrorV1::Capacity)
            })?;
            let limit = audit_budget
                .as_ref()
                .map_or(BAR_AUDIT_LIMIT_V1, |budget| budget.maximum_rows);
            if required > limit {
                return Err(FinancialErrorV1::Capacity);
            }
        }
        let state = BarControllerStateV1 {
            config: config.clone(),
            id_limit,
            next_id: config.command_id_base,
            bar: None,
            pending: None,
            levels: None,
            exit_latched: false,
            audit: Vec::new(),
            audit_dropped: 0,
            audit_budget,
        };
        for row in order.commands.values() {
            check_external(&state, &row.command)?;
        }
        for row in self.economic.values() {
            match &row.action {
                CarryActionV1::Order(OrderActionV1::Submit(command)) => {
                    check_external(&state, command)?
                }
                CarryActionV1::Order(
                    OrderActionV1::ConfigureAlgorithms(_)
                    | OrderActionV1::ConfigurePackages(_)
                    | OrderActionV1::ConfigurePackagesBudgeted { .. }
                    | OrderActionV1::ConfigureLiquidity(_)
                    | OrderActionV1::ConfigureBusinessResponses(_)
                    | OrderActionV1::ObservedReport { .. }
                    | OrderActionV1::ObservedCorrectionGroup(_)
                    | OrderActionV1::ObservedCorrectionBatch(_),
                ) => return invalid("bar controller incompatible future execution authority"),
                CarryActionV1::Order(OrderActionV1::Opportunity(p))
                    if p.symbol == config.symbol
                        || (config.command_id_base..id_limit).contains(&p.liquidity_id) =>
                {
                    return invalid("bar controller instrument has external liquidity");
                }
                _ => (),
            }
        }
        if self.financial.values().any(|op| matches!(op.kind,
            FinancialOperationKindV1::PositionFill { instrument, .. } if instrument == config.instrument)) {
            return invalid("bar controller instrument has direct financial fills");
        }
        self.bar_controller = Some(state);
        self.controller_work.configure(config);
        Ok(())
    }

    pub(in crate::account::carry::orders) fn guard_bar_controller_commands(
        &self,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        if let Some(state) = &self.bar_controller {
            for command in commands {
                check_external(state, command)?;
            }
        }
        Ok(())
    }

    pub(in crate::account::carry::orders) fn guard_bar_controller_action(
        &self,
        action: &OrderActionV1,
    ) -> FinancialResult<()> {
        let Some(state) = &self.bar_controller else {
            return Ok(());
        };
        match action {
            OrderActionV1::ConfigureAlgorithms(_)
            | OrderActionV1::ConfigurePackages(_)
            | OrderActionV1::ConfigurePackagesControlled { .. }
            | OrderActionV1::ConfigurePackagesBudgeted { .. }
            | OrderActionV1::ConfigurePackageParentControls(_)
            | OrderActionV1::ConfigureLiquidity(_)
            | OrderActionV1::ConfigureBusinessResponses(_)
            | OrderActionV1::ObservedReport { .. }
            | OrderActionV1::ObservedCorrectionGroup(_)
            | OrderActionV1::ObservedCorrectionBatch(_) => {
                invalid("bar controller exclusive modeled execution authority")
            }
            OrderActionV1::Definition { definition, .. }
                if definition.binding.symbol == state.config.symbol =>
            {
                invalid("bar controller definition changes unsupported")
            }
            OrderActionV1::Opportunity(p)
                if (p.symbol == state.config.symbol
                    || (state.config.command_id_base..state.id_limit)
                        .contains(&p.liquidity_id))
                    && !state.pending.as_ref().is_some_and(|v| {
                        v.id == p.liquidity_id
                            && p.symbol == state.config.symbol
                            && v.price == p.price_ticks
                            && v.side == p.side
                            && v.capacity == p.lots
                    }) =>
            {
                invalid("external opportunity for bar-controlled symbol")
            }
            _ => Ok(()),
        }
    }

    /// Physical audit access only, never placed in a received client context.
    /// Retention is bounded and audit_dropped is always explicit.
    pub fn bar_controller_snapshot(&self) -> Option<BarControllerSnapshotV1> {
        let state = self.bar_controller.as_ref()?;
        let position = self
            .account
            .state()
            .positions
            .get(&(state.config.account, state.config.instrument))
            .copied()
            .unwrap_or_default();
        Some(BarControllerSnapshotV1 {
            config: state.config.clone(),
            product: BAR_CONTROLLER_PRODUCT_V1,
            bar_id: state.bar.as_ref().map(|v| v.input.bar_id),
            position_lots: position.lots,
            average_entry: position.average_entry,
            pending_order_id: state.pending.as_ref().map(|v| v.id),
            residual_exit_latched: state.exit_latched,
            audit_available: self.retention == FinancialRetentionV1::Audit,
            audit: state.audit.clone(),
            audit_dropped: state.audit_dropped,
            audit_budget: state.audit_budget.clone(),
        })
    }
}

fn check_external(state: &BarControllerStateV1, command: &OrderCommandV1) -> FinancialResult<()> {
    let target = match &command.kind {
        OrderCommandKindV1::Place(p) => {
            if p.symbol == state.config.symbol || p.task_id == state.config.policy_id {
                return invalid("external command targets bar-controlled instrument/task");
            }
            p.order_id
        }
        OrderCommandKindV1::Cancel { order_id } | OrderCommandKindV1::Amend { order_id, .. } => {
            *order_id
        }
    };
    if (state.config.command_id_base..state.id_limit).contains(&target)
        || (state.config.command_id_base..state.id_limit).contains(&command.command_id)
    {
        return invalid("external command overlaps bar-controller namespace");
    }
    Ok(())
}
