use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};
use quantbt_domain::ids::TimestampNs;

impl CarrySessionV1 {
    /// Exchange audit access for result adaptation, not a strategy context.
    pub fn order_execution(&self) -> Option<&OrderExecutionStateV1> {
        self.order_execution.as_ref()
    }

    pub fn enable_order_callbacks(&mut self) -> FinancialResult<()> {
        if self.frontier.is_some()
            || self.durable_identity.is_some()
            || self.order_execution.is_some()
            || self.poisoned
            || !self.economic.values().any(|event| {
                matches!(
                    &event.action,
                    CarryActionV1::Order(OrderActionV1::Configure { .. })
                )
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                "enable callbacks before order execution",
            ));
        }
        self.order_callbacks = true;
        Ok(())
    }

    /// The adapter supplies the immutable admitted input horizon, not a future
    /// market read. Stop immediately at the next eligible client decision.
    pub fn advance_to_order_decision(
        &mut self,
        horizon: i64,
    ) -> FinancialResult<Option<OrderDecisionViewV1>> {
        self.advance_to_order_decision_with_feedback(horizon, OrderFeedbackDeliveryV1::Legacy)
    }

    pub fn advance_to_order_decision_with_feedback(
        &mut self,
        horizon: i64,
        delivery: OrderFeedbackDeliveryV1,
    ) -> FinancialResult<Option<OrderDecisionViewV1>> {
        if self.poisoned || !self.order_callbacks {
            return Err(FinancialErrorV1::InvalidInput(
                "order callback session not ready",
            ));
        }
        if self
            .order_execution
            .as_ref()
            .is_some_and(|order| order.paused_for_callback)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "resolve current order callback before advance",
            ));
        }
        if self.frontier.is_some_and(|frontier| horizon < frontier) {
            return Err(FinancialErrorV1::InvalidInput("retrograde order horizon"));
        }
        self.clock
            .seal_through(TimestampNs(horizon))
            .map_err(|_| FinancialErrorV1::InvalidInput("order input horizon"))?;
        loop {
            if let Some(id) = self.failed_event {
                let publication = self
                    .bar_terminal_publication(id)
                    .ok_or(FinancialErrorV1::Poisoned)?;
                return self.advance_pending_bar_terminal(horizon, publication, delivery);
            }
            let previous = self.clock.frontier().map(|at| at.ts);
            let Some(node) = self
                .clock
                .pop_next()
                .map_err(|_| FinancialErrorV1::InvalidInput("order clock dispatch"))?
            else {
                break;
            };
            self.dispatch_node_with_feedback(&node, delivery, previous)?;
            if self.failed_event.is_some() {
                continue;
            }
            if self
                .order_execution
                .as_ref()
                .is_some_and(|order| order.paused_for_callback)
            {
                // Drain eligible work at this clock before exposing a sealed view.
                // The next receive timestamp must still belong to the inbox.
                if delivery == OrderFeedbackDeliveryV1::SealedBatch
                    && self.clock.next_ready_time() == Some(node.at.ts)
                {
                    continue;
                }
                self.frame.as_of = node.at.ts.0;
                self.refresh_share_values()?;
                return self.order_decision_view().map(Some);
            }
        }
        self.frontier = Some(horizon);
        self.frame.as_of = horizon;
        self.refresh_share_values()?;
        self.flush_observation_grids(horizon, true)?;
        Ok(None)
    }

    pub fn submit_order_commands(&mut self, commands: &[OrderCommandV1]) -> FinancialResult<()> {
        if self.modeled_cross_markets().is_some() && !commands.is_empty() {
            return Err(FinancialErrorV1::InvalidInput(
                "MODELED_BAR_CROSS_MARKET_CALLBACK_ORDER",
            ));
        }
        self.observe_submitted_commands(
            super::super::CommandWorkOriginV1::Callback,
            commands.len(),
        );
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !self.order_callbacks
            || !order.paused_for_callback
            || order.callback_failed
            || self.poisoned
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order callback submission boundary",
            ));
        }
        let event = order
            .last_decision_event
            .ok_or(FinancialErrorV1::InvalidInput("missing decision event"))?;
        let (_, at) = order
            .last_decision
            .ok_or(FinancialErrorV1::InvalidInput("missing decision frontier"))?;
        self.guard_modeled_suffix_callback_capacity(at, commands)?;
        if self.failed_event.is_some() {
            if self.modeled_bar_path_enabled() {
                self.guard_client_order_commands(commands)?;
                self.guard_modeled_path_commands(commands)?;
                // IDs and shape can still be validated without making new
                // orders or inspecting hidden account effects.
                order.prepare_submissions(commands, at)?;
            }
            // The adapter has validated the shape. Keep the callback boundary
            // without admitting work against a terminal economic owner.
            self.order_execution
                .as_mut()
                .expect("configured order owner")
                .paused_for_callback = false;
            return Ok(());
        }
        self.preflight_frontier_capacity()?;
        self.stage_order_commands(event, commands, at)?;
        let cause = self
            .economic
            .get(&event)
            .cloned()
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing callback decision event",
            ))?;
        self.capture_order_frontier(
            &cause,
            OrderFrontierPhaseV1::CorrectiveDispatchCompleted,
            crate::orders::algorithms_v1::AlgorithmLocusV1::Client,
        )?;
        self.order_execution
            .as_mut()
            .expect("configured order owner")
            .paused_for_callback = false;
        Ok(())
    }

    /// Dirty strategy state is not retried and committed native facts remain.
    /// The native adapter may return a partial artifact but cannot resume it.
    pub fn fail_order_callback(&mut self) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !order.paused_for_callback {
            return Err(FinancialErrorV1::InvalidInput("no active order callback"));
        }
        order.callback_failed = true;
        order.paused_for_callback = false;
        self.failed_event = order.last_decision_event;
        self.poisoned = true;
        Ok(())
    }

    pub fn order_decision_view(&self) -> FinancialResult<OrderDecisionViewV1> {
        #[cfg(feature = "runtime-profiling")]
        let _profile = crate::runtime_profile::Span::new("orders.decision_view", 1);
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !self.order_callbacks
            || !order.paused_for_callback
            || order.callback_failed
            || self.poisoned
        {
            return Err(FinancialErrorV1::InvalidInput(
                "no eligible order decision view",
            ));
        }
        let (decision_id, received_at) = order
            .last_decision
            .ok_or(FinancialErrorV1::InvalidInput("missing decision"))?;
        let event_id = order
            .last_decision_event
            .ok_or(FinancialErrorV1::InvalidInput("missing decision event"))?;
        Ok(OrderDecisionViewV1 {
            decision_id,
            event_id,
            received_at,
            known_liquidity: order
                .received_liquidity
                .as_ref()
                .filter(|_| !self.modeled_bar_path_enabled())
                .map_or_else(Vec::new, |book| book.snapshots_at(received_at)),
            known_balances: order
                .received
                .balances
                .iter()
                .map(|(&(account, currency), &counts)| (account, currency, counts))
                .collect(),
            known_positions: order
                .received
                .positions
                .iter()
                .map(|(&(account, instrument), &lots)| (account, instrument, lots))
                .collect(),
            delivered_financial_reports: order.received.delivered_count(),
            received_reports: self
                .received_imported_order_reports()
                .unwrap_or_else(|| order.received_reports_snapshot()),
            received_account_reports: order
                .received_account_report_ids
                .iter()
                .map(|id| order.account_reports[id].report.clone())
                .collect(),
        })
    }
}
