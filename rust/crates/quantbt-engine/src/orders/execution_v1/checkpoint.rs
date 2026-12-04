//! Validate durable indexes and received history without matching any orders.
use super::*;
use crate::{account::native_currency::*, orders::IndexOrderState};
use quantbt_domain::ids::{ExternalOrderId, SymbolId};
impl OrderExecutionStateV1 {
    pub(crate) fn rotate_durable_liquidity_authority(&mut self) -> FinancialResult<()> {
        if let Some(book) = &mut self.liquidity {
            crate::orders::liquidity_v1::rebind_durable_liquidity_v1(
                book,
                &mut self.liquidity_queue,
                &mut self.liquidity_prints,
            )?;
        } else if !self.liquidity_prints.is_empty() || self.liquidity_queue.trade_cursor().is_some()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "durable queued print without liquidity owner",
            ));
        }
        if let Some(book) = &mut self.received_liquidity {
            book.rotate_checkpoint_authority()?;
        }
        Ok(())
    }

    pub(crate) fn validate_durable_checkpoint(
        &self,
        account: &FinancialAccountV1,
    ) -> FinancialResult<()> {
        let invalid = || FinancialErrorV1::InvalidInput("invalid durable execution owner");
        let p = &self.profile;
        if self.owner != account.owner
            || self.callback_failed
            || self.package_atomic_preview
            || p.maximum_orders == 0
            || p.maximum_orders > 4096
            || p.maximum_reports_per_order == 0
            || p.maximum_reports_per_order > 4096
            || p.maximum_commands_per_callback == 0
            || p.maximum_commands_per_callback > 256
            || p.maximum_orders
                .checked_mul(p.maximum_reports_per_order)
                .is_none_or(|n| n > 1_000_000)
            || [
                p.submit_latency_ns,
                p.cancel_latency_ns,
                p.amend_latency_ns,
                p.feedback_latency_ns,
            ]
            .iter()
            .any(|v| *v < 0)
            || self.bindings.is_empty()
            || self.bindings.len() > 256
            || self.orders.len() > p.maximum_orders
            || self.paused_for_callback
                && (self.last_decision.is_none() || self.last_decision_event.is_none())
        {
            return Err(invalid());
        }
        for (&symbol, binding) in &self.bindings {
            if symbol >= 256 || binding.symbol != symbol {
                return Err(invalid());
            }
            financial::validate_binding(binding, &account.plan)?;
        }
        self.orders
            .validate_checkpoint_layout()
            .map_err(|_| invalid())?;
        self.aliases
            .validate(|h| self.orders.contains(h))
            .map_err(|_| invalid())?;
        let mut states = Vec::new();
        for (handle, order) in self.orders.iter() {
            order
                .lifecycle
                .validate_checkpoint()
                .map_err(|_| invalid())?;
            if !self.bindings.contains_key(&order.place.symbol)
                || !account.plan.accounts.contains(&order.place.account)
                || order.lifecycle.order_id().0 != order.place.order_id
                || order.lifecycle.task_id().0 != order.place.task_id
                || !matches!(order.place.side, -1 | 1)
                || order.actual_fill_lots < 0
                || order
                    .reservation_id
                    .is_some_and(|id| !account.state.reservations.contains_key(&id))
            {
                return Err(invalid());
            }
            states.push((
                handle,
                IndexOrderState {
                    symbol: SymbolId(order.place.symbol),
                    active: order.lifecycle.lifecycle().is_working(),
                    waiting_parent: false,
                    sequence: order.sequence,
                    parent_id: ExternalOrderId(-1),
                    oco_id: -1,
                    expire_bar: None,
                },
            ));
        }
        self.indexes
            .validate_complete(states.iter().copied())
            .map_err(|_| invalid())?;
        let states = states
            .into_iter()
            .collect::<std::collections::HashMap<_, _>>();
        self.indexes
            .validate(|h| states.get(&h).copied())
            .map_err(|_| invalid())?;
        if self
            .reports
            .iter()
            .any(|(id, row)| *id != row.report.report_id)
            || self
                .commands
                .iter()
                .any(|(id, row)| *id != row.command.command_id)
            || self
                .received_report_ids
                .iter()
                .any(|id| self.reports.get(id).is_none_or(|r| !r.delivered))
            || self
                .received_account_report_ids
                .iter()
                .any(|id| self.account_reports.get(id).is_none_or(|r| !r.delivered))
            || self.report_ids_by_order.iter().any(|(order, ids)| {
                ids.iter().any(|id| {
                    self.reports
                        .get(id)
                        .is_none_or(|r| r.report.order_id != *order)
                })
            })
        {
            return Err(invalid());
        }
        Ok(())
    }
}
