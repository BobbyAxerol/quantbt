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
        // A modeled report cannot reach the client before its cause or
        // before publication of a bar it depends on.
        let received_at =
            self.bar_response_receipt(event, order, self.nominal_model_receipt(event)?);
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
        let report = self.command_rejection_report(event, command, order, reason)?;
        self.publish_order_report(event.event_id, report, empty_effects())
    }

    pub(super) fn command_rejection_report(
        &self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
        order: Option<&NativeOrderV1>,
        reason: &'static str,
    ) -> FinancialResult<OrderReportV1> {
        let id = match command.kind {
            OrderCommandKindV1::Place(ref place) => place.order_id,
            OrderCommandKindV1::Cancel { order_id }
            | OrderCommandKindV1::Amend { order_id, .. } => order_id,
        };
        self.base_order_report(
            event,
            order,
            id,
            command.command_id,
            OrderReportKindV1::Rejected,
            Some(reason),
        )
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

    // Command acknowledgements belong to the request. Executions belong
    // to the accepted terms, even while a later edit is in flight.
    pub(super) fn execution_report(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        revision_id: u64,
        kind: OrderReportKindV1,
        reason: Option<&'static str>,
    ) -> FinancialResult<OrderReportV1> {
        let revision = order
            .lifecycle
            .revision_history()
            .iter()
            .rev()
            .find(|revision| revision.id.0 == revision_id)
            .ok_or(FinancialErrorV1::InvalidInput(
                "execution report lacks accepted revision",
            ))?;
        let mut report = self.base_order_report(
            event,
            Some(order),
            order.place.order_id,
            revision.command.0,
            kind,
            reason,
        )?;
        // The absolute quantities still describe the ledger at publication.
        report.revision_id = revision.id.0;
        Ok(report)
    }

    pub(super) fn fill_report(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        opportunity: &OrderOpportunityV1,
        fees: &[FinancialFeeV1],
        reason: Option<&'static str>,
    ) -> FinancialResult<OrderReportV1> {
        let mut report = self.execution_report(
            event,
            order,
            order.place.revision_id,
            OrderReportKindV1::Filled,
            reason,
        )?;
        report.fill_price_ticks = Some(opportunity.price_ticks);
        report.liquidity_role = Some(opportunity.role);
        report.fees = fees.iter().map(|fee| (fee.currency, fee.count)).collect();
        Ok(report)
    }

    pub(super) fn terminal_report(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        expired: bool,
        reason: &'static str,
    ) -> FinancialResult<OrderReportV1> {
        self.execution_report(
            event,
            order,
            order.place.revision_id,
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
