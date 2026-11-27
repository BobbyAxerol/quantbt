//! Detached facts from the same actual clock/account, never a replay or sort
//! inference. This output-only data adds no serialized owner/checkpoint field.
use super::*;
use crate::{account::native_currency::*, orders::execution_v1::OrderActionV1,
    session::causal_clock::*};
use std::collections::BTreeMap;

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
}

impl CarrySessionV1 {
    pub fn capture_execution_clock_v2(&self, observed_at: i64, max_rows: usize)
        -> FinancialResult<Option<FinancialExecutionClockV2>> {
        if self.retention != FinancialRetentionV1::Audit { return Ok(None); }
        if max_rows == 0 || self.frontier.is_some_and(|at| at > observed_at) {
            return Err(FinancialErrorV1::InvalidInput("financial clock capture boundary/budget"));
        }
        let root_count = self.account.history.iter().filter(|op| matches!(op.kind,
            FinancialOperationKindV1::PositionFill { .. } | FinancialOperationKindV1::Correction { .. })).count();
        let registered = self.clock.registered_event_count_v2();
        // Native carry pages append these package membership rows after the
        // base dependency snapshot. Reserve them before any clock copy too.
        let mut package_rows = 0usize;
        if let Some(owner) = &self.order_execution {
            package_rows = owner.packages.len();
            for package in owner.packages.values() {
                package_rows = package_rows.checked_add(package.nodes.len()).ok_or(FinancialErrorV1::Overflow)?;
                for node in package.nodes.values() {
                    for count in [node.orders.len(),node.event_ids.len(),node.received_reports.len(),node.received_account_reports.len()] {
                        package_rows = package_rows.checked_add(count).ok_or(FinancialErrorV1::Overflow)?;
                    }
                }
            }
        }
        if registered.checked_add(root_count).and_then(|rows| rows.checked_add(package_rows))
            .is_none_or(|rows| rows > max_rows) {
            return Err(FinancialErrorV1::Capacity);
        }
        let mut events = Vec::with_capacity(self.clock.dispatched_count());
        for (ordinal, event) in self.clock.dispatched_events_v2() {
            let role = if self.financial.contains_key(&event.id.0) { "raw_financial" }
                else { match self.economic.get(&event.id.0).map(|e| &e.action) {
                    Some(CarryActionV1::FundingEntitlement { .. }) => "funding_entitlement",
                    Some(CarryActionV1::Order(OrderActionV1::ObservedReport { .. })) => "recorded_report",
                    Some(CarryActionV1::Order(_)) => "order",
                    _ => "other",
                }};
            events.push(FinancialClockEventV2 { event_id: event.id.0, dispatch_ordinal: ordinal,
                at: event.at, times: event.times, actor: event.actor, phase: event.phase,
                source_id: event.source.0, source_sequence: event.source_sequence, role });
        }
        events.sort_unstable_by_key(|event| event.dispatch_ordinal);
        if events.iter().enumerate().any(|(index, event)| event.dispatch_ordinal != index + 1) {
            return Err(FinancialErrorV1::InvalidInput("financial clock dispatch ordinals"));
        }
        let by_event: BTreeMap<_,_> = events.iter().map(|event| (event.event_id,event)).collect();
        let mut recorded: BTreeMap<u64, Vec<(u64, &FinancialOperationV1)>> = BTreeMap::new();
        for event in self.economic.values() {
            if by_event.contains_key(&event.event_id)
                && let CarryActionV1::Order(OrderActionV1::ObservedReport { operation: Some(op), .. }) = &event.action {
                recorded.entry(op.operation_id).or_default().push((event.event_id,op));
            }
        }
        let mut roots = Vec::with_capacity(root_count);
        for op in &self.account.history {
            let kind = match op.kind {
                FinancialOperationKindV1::PositionFill { .. } => "PositionFill",
                FinancialOperationKindV1::Correction { .. } => "Correction",
                _ => continue,
            };
            let mut source = None;
            if self.financial.get(&op.operation_id) == Some(op) {
                source = Some((op.operation_id,"RAW_INPUT"));
            } else if let Some(candidates) = recorded.get(&op.operation_id) {
                // A retry can repeat one immutable report. The actual first
                // successful publication owns this already committed root.
                let mut body = op.clone(); body.reservation = None;
                source = candidates.iter().filter(|(_, original)| **original == body)
                    .min_by_key(|(id,_)| by_event[id].dispatch_ordinal)
                    .map(|(id,_)| (*id,"RECORDED_REPORT"));
            }
            if source.is_none() && let Some(cause) = op.causation_id
                && self.economic.get(&cause).is_some_and(|event|
                    matches!(event.action,CarryActionV1::Order(_))) {
                source = Some((cause,"GENERATED_CAUSE"));
            }
            let bound = source.and_then(|(id,binding)| by_event.get(&id)
                .filter(|event| event.actor == ActorV1::Exchange && event.times.available.0 == op.available_at)
                .map(|event| (id,event.dispatch_ordinal,binding)));
            roots.push(FinancialRootClockV2 { operation_id: op.operation_id,kind,
                event_id: bound.map(|row| row.0),dispatch_ordinal: bound.map(|row| row.1),
                binding: bound.map_or("UNMAPPED",|row|row.2) });
        }
        let root_mapping_complete = roots.iter().all(|root| root.event_id.is_some());
        Ok(Some(FinancialExecutionClockV2 { account_owner:self.account.owner,
            account_generation:self.account.generation,last_committed_operation:self.account.last_committed,
            last_available_at:self.account.last_available_at,observed_at,registered_events:registered,
            pending_events:self.clock.pending_len(),complete_owner:!self.poisoned && !self.account.poisoned(),
            root_mapping_complete,events,roots }))
    }
}
