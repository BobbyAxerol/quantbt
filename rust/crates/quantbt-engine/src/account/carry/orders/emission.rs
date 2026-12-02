use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};

impl CarrySessionV1 {
    pub(super) fn base_order_report(
        &self,
        event: &CarryEventV1,
        order: Option<&NativeOrderV1>,
        order_id: u64,
        command_id: u64,
        kind: OrderReportKindV1,
        reason: Option<&'static str>,
    ) -> FinancialResult<OrderReportV1> {
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let received_at = if matches!(
            event.action,
            CarryActionV1::Order(OrderActionV1::BusinessResponse { .. })
        ) {
            event.received_at
        } else {
            event
                .available_at
                .checked_add(state.profile.feedback_latency_ns)
                .ok_or(FinancialErrorV1::Overflow)?
                // A modeled child cannot reach the client before its cause.
                .max(event.received_at)
        };
        let quantities = order
            .map(|row| row.lifecycle.quantities())
            .unwrap_or_default();
        let count = |value: u64| i64::try_from(value).map_err(|_| FinancialErrorV1::Overflow);
        Ok(OrderReportV1 {
            report_id: 0,
            order_id,
            task_id: order.map(|row| row.place.task_id),
            command_id,
            revision_id: order.map_or(0, |row| row.place.revision_id),
            kind,
            economic_at: event.economic_at,
            available_at: event.available_at,
            received_at,
            symbol: order.map(|row| row.place.symbol),
            account: order.map(|row| row.place.account),
            side: order.map(|row| row.place.side),
            accepted_count: count(quantities.accepted_total)?,
            filled_count: count(quantities.filled)?,
            working_count: count(quantities.working)?,
            terminal_unfilled_count: count(quantities.terminal_remainder)?,
            actual_fill_lots: order.map_or(0, |row| row.actual_fill_lots),
            fill_delta_lots: 0,
            execution_detail_watermark: None,
            fill_price_ticks: None,
            liquidity_role: None,
            fees: vec![],
            reason,
        })
    }

    pub(super) fn emit_command_rejection(
        &mut self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
        order: Option<&NativeOrderV1>,
        reason: &'static str,
    ) -> FinancialResult<()> {
        let id = match command.kind {
            OrderCommandKindV1::Place(ref place) => place.order_id,
            OrderCommandKindV1::Cancel { order_id }
            | OrderCommandKindV1::Amend { order_id, .. } => order_id,
        };
        let report = self.base_order_report(
            event,
            order,
            id,
            command.command_id,
            OrderReportKindV1::Rejected,
            Some(reason),
        )?;
        self.publish_order_report(event.event_id, report, empty_effects())
    }

    pub(super) fn command_acceptance_report(
        &self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
        order: &NativeOrderV1,
    ) -> FinancialResult<OrderReportV1> {
        let kind = match command.kind {
            OrderCommandKindV1::Place(_) => OrderReportKindV1::Accepted,
            OrderCommandKindV1::Cancel { .. } => OrderReportKindV1::Canceled,
            OrderCommandKindV1::Amend { .. } => OrderReportKindV1::Amended,
        };
        self.base_order_report(
            event,
            Some(order),
            order.place.order_id,
            command.command_id,
            kind,
            None,
        )
    }

    pub(super) fn emit_command_acceptance(
        &mut self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
        order: &NativeOrderV1,
        effects: FinancialEffectsV1,
    ) -> FinancialResult<()> {
        let report = self.command_acceptance_report(event, command, order)?;
        self.publish_order_report(event.event_id, report, effects)
    }

    pub(super) fn fill_report(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        opportunity: &OrderOpportunityV1,
        fees: &[FinancialFeeV1],
        reason: Option<&'static str>,
    ) -> FinancialResult<OrderReportV1> {
        let mut report = self.base_order_report(
            event,
            Some(order),
            order.place.order_id,
            order.last_command_id,
            OrderReportKindV1::Filled,
            reason,
        )?;
        report.fill_price_ticks = Some(opportunity.price_ticks);
        report.liquidity_role = Some(opportunity.role);
        report.fees = fees.iter().map(|fee| (fee.currency, fee.count)).collect();
        Ok(report)
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn emit_order_fill(
        &mut self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        opportunity: &OrderOpportunityV1,
        _lots: i64,
        fees: Vec<FinancialFeeV1>,
        effects: FinancialEffectsV1,
        reason: Option<&'static str>,
    ) -> FinancialResult<()> {
        let report = self.fill_report(event, order, opportunity, &fees, reason)?;
        self.publish_order_report(event.event_id, report, effects)
    }

    pub(super) fn terminal_report(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        expired: bool,
        reason: &'static str,
    ) -> FinancialResult<OrderReportV1> {
        self.base_order_report(
            event,
            Some(order),
            order.place.order_id,
            order.last_command_id,
            if expired {
                OrderReportKindV1::Expired
            } else {
                OrderReportKindV1::Canceled
            },
            Some(reason),
        )
    }

    pub(super) fn emit_order_terminal(
        &mut self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        expired: bool,
        reason: &'static str,
        effects: FinancialEffectsV1,
    ) -> FinancialResult<()> {
        let report = self.terminal_report(event, order, expired, reason)?;
        self.publish_order_report(event.event_id, report, effects)
    }
}

pub(super) fn empty_effects() -> FinancialEffectsV1 {
    FinancialEffectsV1 {
        balances: vec![],
        positions: vec![],
    }
}
