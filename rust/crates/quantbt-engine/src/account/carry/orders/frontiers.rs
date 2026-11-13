//! Named post-commit boundaries; capture never schedules, matches or decides.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{algorithms_v1::AlgorithmLocusV1, execution_v1::*},
};

impl CarrySessionV1 {
    pub(super) fn preflight_order_frontier(&self, action: &OrderActionV1) -> FinancialResult<()> {
        if !matches!(
            action,
            OrderActionV1::Feedback { .. }
                | OrderActionV1::CommandArrival(_)
                | OrderActionV1::BusinessResponse { .. }
                | OrderActionV1::Expire { .. }
                | OrderActionV1::AlgorithmWake { .. }
                | OrderActionV1::Submit(_)
        ) {
            return Ok(());
        }
        self.preflight_frontier_capacity()
    }

    pub(super) fn preflight_frontier_capacity(&self) -> FinancialResult<()> {
        if self.order_execution.as_ref().is_some_and(|order| {
            order.business_plan.as_ref().is_some_and(|plan| {
                plan.capture_frontiers && order.frontiers.len() >= plan.maximum_frontiers
            })
        }) {
            return Err(FinancialErrorV1::Capacity);
        }
        Ok(())
    }

    pub(super) fn capture_report_frontier(
        &mut self,
        event: &CarryEventV1,
        action: &OrderActionV1,
    ) -> FinancialResult<()> {
        let (phase, actor) = match action {
            OrderActionV1::Feedback { .. } => (
                OrderFrontierPhaseV1::ClientReportApplied,
                AlgorithmLocusV1::Client,
            ),
            OrderActionV1::CommandArrival(_)
            | OrderActionV1::BusinessResponse { .. }
            | OrderActionV1::Expire { .. } => (
                OrderFrontierPhaseV1::NativeReportApplied,
                AlgorithmLocusV1::Native,
            ),
            OrderActionV1::AlgorithmWake { locus, .. } => {
                (OrderFrontierPhaseV1::CorrectiveDispatchCompleted, *locus)
            }
            OrderActionV1::Submit(_) => (
                OrderFrontierPhaseV1::CorrectiveDispatchCompleted,
                AlgorithmLocusV1::Client,
            ),
            _ => return Ok(()),
        };
        self.capture_order_frontier(event, phase, actor)
    }

    pub(super) fn capture_order_frontier(
        &mut self,
        event: &CarryEventV1,
        phase: OrderFrontierPhaseV1,
        actor: AlgorithmLocusV1,
    ) -> FinancialResult<()> {
        let Some(order) = self.order_execution.as_ref() else {
            return Ok(());
        };
        let Some(plan) = order
            .business_plan
            .as_ref()
            .filter(|plan| plan.capture_frontiers)
        else {
            return Ok(());
        };
        if order.frontiers.len() >= plan.maximum_frontiers {
            return Err(FinancialErrorV1::Capacity);
        }
        let report_id = match event.action {
            CarryActionV1::Order(OrderActionV1::Feedback { report_id }) => Some(report_id),
            _ => order
                .reports
                .iter()
                .rev()
                .find(|(_, row)| row.cause == event.event_id)
                .map(|(&id, _)| id),
        };
        if phase != OrderFrontierPhaseV1::CorrectiveDispatchCompleted && report_id.is_none() {
            return Ok(());
        }
        let mut algorithms: Vec<_> = order
            .algorithms
            .values()
            .filter(|state| state.spec().locus == actor)
            .map(|state| state.output())
            .collect();
        for state in &mut algorithms {
            state.trace.clear();
        }
        let at = if actor == AlgorithmLocusV1::Client {
            event.received_at
        } else {
            event.available_at
        };
        let snapshot = OrderReportFrontierV1 {
            event_id: event.event_id,
            report_id,
            at,
            microstep: event.microstep,
            phase,
            actor,
            economic_at: report_id
                .and_then(|id| order.reports.get(&id))
                .map_or(event.economic_at, |row| row.report.economic_at),
            available_at: report_id
                .and_then(|id| order.reports.get(&id))
                .map_or(event.available_at, |row| row.report.available_at),
            received_at: report_id
                .and_then(|id| order.reports.get(&id))
                .map_or(event.received_at, |row| row.report.received_at),
            dispatch_clocks: [event.economic_at, event.available_at, event.received_at],
            committed_operation_id: self.account.last_committed_operation(),
            balances: self
                .account
                .state()
                .balances
                .iter()
                .map(|(&key, row)| (key, row.fields()))
                .collect(),
            positions: self
                .account
                .state()
                .positions
                .iter()
                .map(|(&key, row)| (key, row.lots))
                .collect(),
            known_balances: order
                .received
                .balances
                .iter()
                .map(|(&key, &row)| (key, row))
                .collect(),
            known_positions: order
                .received
                .positions
                .iter()
                .map(|(&key, &row)| (key, row))
                .collect(),
            orders: order.frontier_orders(&self.account),
            algorithms,
        };
        self.order_execution
            .as_mut()
            .expect("orders")
            .frontiers
            .push(snapshot);
        Ok(())
    }
}
