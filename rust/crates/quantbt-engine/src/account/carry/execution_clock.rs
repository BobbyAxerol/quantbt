//! Detached facts from the same actual clock/account, never a replay or sort
//! inference. This output-only data adds no serialized owner/checkpoint field.
use super::*;
use crate::{
    account::native_currency::*,
    orders::execution_v1::{
        ModeledWorkingOrderHandoffV1, OrderActionV1, TerminalOrderFeedbackV1, WorkingOrderHandoffV1,
    },
    session::causal_clock::*,
};
use std::collections::BTreeMap;

pub(super) type RecordedRootEvents<'a> =
    BTreeMap<u64, Vec<(u64, usize, &'a FinancialOperationV1, bool)>>;

#[derive(Clone, Debug, PartialEq)]
pub struct FinancialClockEventV2 {
    pub event_id: u64,
    pub dispatch_ordinal: usize,
    pub at: ClockInstantV1,
    pub times: EventTimesV1,
    pub actor: ActorV1,
    pub phase: ClockPhaseV1,
    pub source_id: u64,
    pub source_sequence: u64,
    pub role: &'static str,
}

#[cfg(test)]
mod tests;

#[derive(Clone, Debug, PartialEq)]
pub struct FinancialRootClockV2 {
    pub operation_id: u64,
    pub kind: &'static str,
    pub event_id: Option<u64>,
    pub dispatch_ordinal: Option<usize>,
    pub binding: &'static str,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FinancialActionReceiptV1 {
    pub event_id: u64,
    pub source_event_id: u64,
    pub report_id: u64,
    pub order_id: Option<u64>,
    pub account: Option<u32>,
    pub received_at: i64,
    pub dispatch_ordinal: Option<usize>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FinancialExecutionClockV2 {
    pub account_owner: u64,
    pub account_generation: u64,
    pub last_committed_operation: Option<u64>,
    pub last_available_at: Option<i64>,
    pub observed_at: i64,
    pub registered_events: usize,
    pub pending_events: usize,
    pub complete_owner: bool,
    pub root_mapping_complete: bool,
    pub events: Vec<FinancialClockEventV2>,
    pub roots: Vec<FinancialRootClockV2>,
    pub funding_fixing_anchors: Option<Vec<(u64, u64)>>,
    pub action_receipts: Option<Vec<FinancialActionReceiptV1>>,
    pub terminal_order_feedback: Option<TerminalOrderFeedbackV1>,
    pub working_order_handoff: Option<WorkingOrderHandoffV1>,
    pub modeled_working_order_handoff: Option<ModeledWorkingOrderHandoffV1>,
    pub terminal_correction_orders: Option<WorkingOrderHandoffV1>,
    pub correction_handoff: Option<ImportedCorrectionHandoffV1>,
    pub funding_handoff: Option<ImportedFundingBoundaryV3>,
    pub product_lifecycle: Option<ImportedProductLifecycleV1>,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum ReceiptCapture {
    Recorded,
    RecordedStream { opening_at: i64 },
    Modeled,
    ModeledTerminal,
    ModeledWorking,
}

impl CarrySessionV1 {
    fn capture_funding_fixing_anchors(&self, budget: usize) -> Option<Vec<(u64, u64)>> {
        let mut anchors = Vec::new();
        let mut late = false;
        for &id in self.state.entitlements.keys() {
            let Some(fixing) = self.economic.get(&id) else {
                continue;
            };
            if fixing.economic_at == fixing.available_at {
                continue;
            }
            late = true;
            if self.imported_funding_lots(id).ok()?.is_some() {
                // The predecessor's ordinal is outside this physical clock.
                return None;
            }
            if let Some((_, anchor)) = self.funding_causal_prefix(fixing).ok()? {
                if anchors.len() == budget.min(4096) {
                    return None;
                }
                anchors.push((id, anchor));
            }
        }
        late.then_some(anchors)
    }

    pub(super) fn recorded_root_events<'a>(
        &'a self,
        in_scope: impl Fn(&CarryEventV1) -> bool,
    ) -> RecordedRootEvents<'a> {
        let mut recorded = RecordedRootEvents::new();
        for event in self.economic.values().filter(|event| in_scope(event)) {
            let Some((_, Some(ordinal))) = self.clock.registered_dispatch_v1(event.event_id) else {
                continue;
            };
            let mut insert = |op: &'a FinancialOperationV1, grouped| {
                recorded.entry(op.operation_id).or_default().push((
                    event.event_id,
                    ordinal,
                    op,
                    grouped,
                ));
            };
            match &event.action {
                CarryActionV1::Order(OrderActionV1::ObservedReport {
                    operation: Some(op),
                    ..
                }) => {
                    insert(op, false);
                }
                CarryActionV1::Order(OrderActionV1::ObservedCorrectionGroup(group)) => {
                    for member in &group.members {
                        insert(&member.operation, true);
                    }
                }
                CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(legs)) => {
                    for member in legs.iter().flat_map(|leg| &leg.members) {
                        insert(&member.operation, true);
                    }
                }
                _ => {}
            }
        }
        recorded
    }

    pub(super) fn financial_root_source(
        &self,
        op: &FinancialOperationV1,
        recorded: &RecordedRootEvents<'_>,
    ) -> Option<(u64, &'static str)> {
        if self.financial.get(&op.operation_id) == Some(op) {
            return Some((op.operation_id, "RAW_INPUT"));
        }
        let report = recorded.get(&op.operation_id).and_then(|candidates| {
            // An immutable retry does not become a second posting source.
            let mut body = op.clone();
            body.reservation = None;
            candidates
                .iter()
                .filter(|(id, _, original, grouped)| {
                    if *grouped {
                        let mut member = body.clone();
                        member.causation_id = original.causation_id;
                        body.causation_id == Some(*id) && **original == member
                    } else {
                        **original == body
                    }
                })
                .min_by_key(|(_, ordinal, _, _)| *ordinal)
                .map(|(id, _, _, _)| (*id, "RECORDED_REPORT"))
        });
        report.or_else(|| {
            let cause = op.causation_id?;
            self.economic
                .get(&cause)
                .filter(|event| matches!(event.action, CarryActionV1::Order(_)))
                .map(|_| (cause, "GENERATED_CAUSE"))
        })
    }

    fn capture_action_receipts_v1(
        &self,
        budget: usize,
        modeled: bool,
    ) -> Option<Vec<FinancialActionReceiptV1>> {
        use crate::orders::execution_v1::OrderRiskObservationSourceV1;
        let order = self.order_execution.as_ref()?;
        let mode = if modeled {
            OrderRiskObservationSourceV1::CommittedCarryPricesV2
        } else {
            OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1
        };
        if order.risk_observations != Some(mode) {
            return None;
        }
        let count = order
            .reports
            .len()
            .checked_add(order.account_reports.len())?;
        if count > budget.min(4096) {
            return None;
        }
        let receipt = |event_id, cause, report_id, order_id, account, received_at, delivered| {
            let (event, dispatch_ordinal) = self.clock.registered_dispatch_v1(event_id)?;
            if event.actor != ActorV1::Client
                || event.phase != ClockPhaseV1::Feedback
                || event.times.received.0 != received_at
                || event.causes.as_slice() != [EventIdV1(cause)]
                || delivered != dispatch_ordinal.is_some()
            {
                return None;
            }
            Some(FinancialActionReceiptV1 {
                event_id,
                source_event_id: cause,
                report_id,
                order_id,
                account,
                received_at,
                dispatch_ordinal,
            })
        };
        let mut rows = Vec::with_capacity(count);
        for entry in order.reports.values() {
            let report = &entry.report;
            rows.push(receipt(
                entry.feedback_event_id,
                entry.cause,
                report.report_id,
                Some(report.order_id),
                report.account.map(|account| account.0),
                report.received_at,
                entry.delivered,
            )?);
        }
        for (index, entry) in order.account_reports.values().enumerate() {
            let report = &entry.report;
            let mut owners = entry
                .effects
                .balances
                .iter()
                .map(|effect| effect.key.0)
                .chain(entry.effects.positions.iter().map(|effect| effect.key.0));
            let account = match owners.next() {
                Some(first) => owners.all(|owner| owner == first).then_some(first),
                // A booked funding credit can be consumed entirely by its fee.
                None => match &self.economic.get(&report.source_event_id)?.action {
                    CarryActionV1::FundingPayment { entitlement, .. } => {
                        Some(self.state.entitlements.get(entitlement)?.account)
                    }
                    CarryActionV1::FundingCorrection { payment, .. } => {
                        let entitlement = self.state.funding_payments.get(payment)?.entitlement;
                        Some(self.state.entitlements.get(&entitlement)?.account)
                    }
                    CarryActionV1::Order(
                        OrderActionV1::ImportCashReceiptsV1(cash)
                        | OrderActionV1::ImportTerminalOrderReceiptsV1 { cash, .. }
                        | OrderActionV1::ImportWorkingOrdersV1 { cash, .. }
                        | OrderActionV1::ImportModeledWorkingOrdersV1 { cash, .. }
                        | OrderActionV1::ImportAccountReceiptsV2 { cash, .. },
                    ) => {
                        // The opening seed publishes the first account reports in roster order.
                        let row = cash.get(index)?;
                        if row.operation_ids != report.operation_ids || !row.effects.is_empty() {
                            return None;
                        }
                        row.account
                    }
                    _ => None,
                },
            };
            rows.push(receipt(
                entry.feedback_event_id,
                report.source_event_id,
                report.report_id,
                None,
                account.map(|account| account.0),
                report.received_at,
                entry.delivered,
            )?);
        }
        Some(rows)
    }

    pub fn capture_execution_clock_v2(
        &self,
        observed_at: i64,
        max_rows: usize,
    ) -> FinancialResult<Option<FinancialExecutionClockV2>> {
        self.capture_execution_clock(observed_at, max_rows, ReceiptCapture::Recorded)
    }

    pub fn capture_execution_clock_with_recorded_stream_v1(
        &self,
        opening_at: i64,
        observed_at: i64,
        max_rows: usize,
    ) -> FinancialResult<Option<FinancialExecutionClockV2>> {
        self.capture_execution_clock(
            observed_at,
            max_rows,
            ReceiptCapture::RecordedStream { opening_at },
        )
    }

    pub fn capture_execution_clock_with_modeled_receipts_v1(
        &self,
        observed_at: i64,
        max_rows: usize,
    ) -> FinancialResult<Option<FinancialExecutionClockV2>> {
        self.capture_execution_clock(observed_at, max_rows, ReceiptCapture::Modeled)
    }

    pub fn capture_execution_clock_with_modeled_handoff_v1(
        &self,
        observed_at: i64,
        max_rows: usize,
    ) -> FinancialResult<Option<FinancialExecutionClockV2>> {
        self.capture_execution_clock(observed_at, max_rows, ReceiptCapture::ModeledTerminal)
    }

    pub fn capture_execution_clock_with_modeled_working_v1(
        &self,
        observed_at: i64,
        max_rows: usize,
    ) -> FinancialResult<Option<FinancialExecutionClockV2>> {
        self.capture_execution_clock(observed_at, max_rows, ReceiptCapture::ModeledWorking)
    }

    fn capture_execution_clock(
        &self,
        observed_at: i64,
        max_rows: usize,
        capture: ReceiptCapture,
    ) -> FinancialResult<Option<FinancialExecutionClockV2>> {
        let recorded_stream = matches!(capture, ReceiptCapture::RecordedStream { .. });
        let modeled_receipts = !matches!(capture, ReceiptCapture::Recorded) && !recorded_stream;
        let modeled_handoff = matches!(
            capture,
            ReceiptCapture::ModeledTerminal | ReceiptCapture::ModeledWorking
        );
        if self.retention != FinancialRetentionV1::Audit {
            return Ok(None);
        }
        if max_rows == 0 || self.frontier.is_some_and(|at| at > observed_at) {
            return Err(FinancialErrorV1::InvalidInput(
                "financial clock capture boundary/budget",
            ));
        }
        let root_count = self
            .account
            .history
            .iter()
            .filter(|op| {
                matches!(
                    op.kind,
                    FinancialOperationKindV1::PositionFill { .. }
                        | FinancialOperationKindV1::PositionFillBySide { .. }
                        | FinancialOperationKindV1::Correction { .. }
                )
            })
            .count();
        let registered = self.clock.registered_event_count_v2();
        // Native carry pages append these package membership rows after the
        // base dependency snapshot. Reserve them before any clock copy too.
        let mut package_rows = 0usize;
        if let Some(owner) = &self.order_execution {
            package_rows = owner.packages.len();
            for package in owner.packages.values() {
                package_rows = package_rows
                    .checked_add(package.nodes.len())
                    .ok_or(FinancialErrorV1::Overflow)?;
                for node in package.nodes.values() {
                    for count in [
                        node.orders.len(),
                        node.event_ids.len(),
                        node.received_reports.len(),
                        node.received_account_reports.len(),
                    ] {
                        package_rows = package_rows
                            .checked_add(count)
                            .ok_or(FinancialErrorV1::Overflow)?;
                    }
                }
            }
        }
        if registered
            .checked_add(root_count)
            .and_then(|rows| rows.checked_add(package_rows))
            .is_none_or(|rows| rows > max_rows)
        {
            return Err(FinancialErrorV1::Capacity);
        }
        let mut events = Vec::with_capacity(self.clock.dispatched_count());
        for (ordinal, event) in self.clock.dispatched_events_v2() {
            let role = if self.financial.contains_key(&event.id.0) {
                "raw_financial"
            } else {
                match self.economic.get(&event.id.0).map(|e| &e.action) {
                    Some(
                        CarryActionV1::FundingEntitlement { .. }
                        | CarryActionV1::FundingEntitlementBySide { .. },
                    ) => "funding_entitlement",
                    Some(CarryActionV1::Order(OrderActionV1::ImportProductReceiptsV1(_))) => {
                        "imported_product_receipts"
                    }
                    Some(CarryActionV1::Order(OrderActionV1::ImportCashReceiptsV1(_))) => {
                        "imported_cash_receipts"
                    }
                    Some(CarryActionV1::Order(OrderActionV1::ImportTerminalOrderReceiptsV1 {
                        ..
                    })) => "imported_terminal_order_receipts",
                    Some(CarryActionV1::Order(
                        OrderActionV1::ImportWorkingOrdersV1 { .. }
                        | OrderActionV1::ImportModeledWorkingOrdersV1 { .. },
                    )) => "imported_working_orders",
                    Some(CarryActionV1::Order(OrderActionV1::ImportAccountReceiptsV2 {
                        terminal,
                        working,
                        ..
                    })) => match (working, terminal) {
                        (Some(_), _) => "imported_working_orders",
                        (_, Some(_)) => "imported_terminal_order_receipts",
                        _ => "imported_cash_receipts",
                    },
                    Some(CarryActionV1::Order(
                        OrderActionV1::ObservedReport { .. }
                        | OrderActionV1::ObservedCorrectionGroup(_)
                        | OrderActionV1::ObservedCorrectionBatch(_),
                    )) => "recorded_report",
                    Some(
                        CarryActionV1::ImportFundingV1(_)
                        | CarryActionV1::ImportFundingWithHistoryV2(_)
                        | CarryActionV1::ImportFundingWithProofV3(_),
                    ) => "imported_funding",
                    Some(CarryActionV1::ImportProductLifecycleV1(_)) => {
                        "imported_product_lifecycle"
                    }
                    Some(CarryActionV1::Order(_)) => "order",
                    _ => "other",
                }
            };
            events.push(FinancialClockEventV2 {
                event_id: event.id.0,
                dispatch_ordinal: ordinal,
                at: event.at,
                times: event.times,
                actor: event.actor,
                phase: event.phase,
                source_id: event.source.0,
                source_sequence: event.source_sequence,
                role,
            });
        }
        events.sort_unstable_by_key(|event| event.dispatch_ordinal);
        if events
            .iter()
            .enumerate()
            .any(|(index, event)| event.dispatch_ordinal != index + 1)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "financial clock dispatch ordinals",
            ));
        }
        let by_event: BTreeMap<_, _> = events.iter().map(|event| (event.event_id, event)).collect();
        let recorded = self.recorded_root_events(|event| by_event.contains_key(&event.event_id));
        let mut roots = Vec::with_capacity(root_count);
        for op in &self.account.history {
            let kind = match op.kind {
                FinancialOperationKindV1::PositionFill { .. } => "PositionFill",
                FinancialOperationKindV1::PositionFillBySide { .. } => "PositionFillBySide",
                FinancialOperationKindV1::Correction { .. } => "Correction",
                _ => continue,
            };
            let source = self.financial_root_source(op, &recorded);
            let bound = source.and_then(|(id, binding)| {
                by_event
                    .get(&id)
                    .filter(|event| {
                        event.actor == ActorV1::Exchange
                            && event.times.available.0 == op.available_at
                    })
                    .map(|event| (id, event.dispatch_ordinal, binding))
            });
            roots.push(FinancialRootClockV2 {
                operation_id: op.operation_id,
                kind,
                event_id: bound.map(|row| row.0),
                dispatch_ordinal: bound.map(|row| row.1),
                binding: bound.map_or("UNMAPPED", |row| row.2),
            });
        }
        let root_mapping_complete = roots.iter().all(|root| root.event_id.is_some());
        let remaining = max_rows - registered - root_count - package_rows;
        let action_receipts = self.capture_action_receipts_v1(remaining, modeled_receipts);
        let detached_receipts = action_receipts.as_ref().filter(|_| !modeled_receipts);
        let working_order_handoff = detached_receipts.and_then(|rows| {
            self.capture_order_handoff(observed_at, remaining - rows.len(), false, recorded_stream)
        });
        let modeled_working_order_handoff = action_receipts
            .as_ref()
            .filter(|_| capture == ReceiptCapture::ModeledWorking)
            .and_then(|rows| {
                self.capture_modeled_working_orders(observed_at, remaining - rows.len())
            });
        let terminal_order_feedback = action_receipts
            .as_ref()
            .filter(|_| {
                (!modeled_receipts || modeled_handoff)
                    && working_order_handoff.is_none()
                    && modeled_working_order_handoff.is_none()
            })
            .and_then(|rows| {
                self.capture_terminal_order_feedback(
                    observed_at,
                    remaining - rows.len(),
                    modeled_handoff,
                )
            });
        let terminal_correction_orders = detached_receipts
            .filter(|_| {
                working_order_handoff.is_none()
                    // The last working fill can become terminal in the middle
                    // segment. Keep its imported correction book available to
                    // a later fee revision even without an expiry claim.
                    && ((recorded_stream
                        && self.imported_correction().is_some_and(|prior| !prior.links.is_empty()))
                        || self.dormant_product_claims().is_some()
                        || self.state.products.claims.values().any(|claim| {
                            self.state
                                .products
                                .closed
                                .contains(&(claim.account, claim.instrument))
                        }))
            })
            .and_then(|rows| {
                self.capture_order_handoff(observed_at, remaining - rows.len(), true, false)
            });
        let correction_handoff = working_order_handoff
            .as_ref()
            .or(terminal_correction_orders.as_ref())
            .and_then(|_| self.capture_correction_handoff(remaining));
        let funding_handoff = match capture {
            ReceiptCapture::RecordedStream { opening_at } => {
                action_receipts.as_ref().and_then(|rows| {
                    self.capture_funding_handoff(opening_at, observed_at, remaining - rows.len())
                })
            }
            _ => None,
        };
        let product_lifecycle = action_receipts
            .as_ref()
            .filter(|_| recorded_stream)
            .and_then(|rows| self.capture_product_lifecycle(observed_at, remaining - rows.len()));
        let funding_fixing_anchors = self.capture_funding_fixing_anchors(
            remaining - action_receipts.as_ref().map_or(0, Vec::len),
        );
        Ok(Some(FinancialExecutionClockV2 {
            account_owner: self.account.owner,
            account_generation: self.account.generation,
            last_committed_operation: self.account.last_committed,
            last_available_at: self.account.last_available_at,
            observed_at,
            registered_events: registered,
            pending_events: self.clock.pending_len(),
            complete_owner: !self.poisoned && !self.account.poisoned(),
            root_mapping_complete,
            events,
            roots,
            funding_fixing_anchors,
            action_receipts,
            terminal_order_feedback,
            working_order_handoff,
            modeled_working_order_handoff,
            terminal_correction_orders,
            correction_handoff,
            funding_handoff,
            product_lifecycle,
        }))
    }
}
