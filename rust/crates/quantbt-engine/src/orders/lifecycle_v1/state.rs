use super::ordering::{compare_economic, precedes};
use super::*;
use crate::session::causal_clock::EventTimesV1;
use std::cmp::Ordering;

/// One passive value suitable for the existing arena or specialized storage.
/// Clone is an in-process checkpoint, not a second execution/account authority.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct SingleOrderV1 {
    pub(super) order: OrderIdV1,
    pub(super) task: TaskIdV1,
    pub(super) mode: ReportModeV1,
    pub(super) limits: HistoryLimitsV1,
    pub(super) lifecycle: LifecycleV1,
    pub(super) quantities: QuantityStateV1,
    pub(super) pending: Option<usize>,
    pub(super) commands: Vec<CommandRecordV1>,
    pub(super) revisions: Vec<AcceptedRevisionV1>,
    pub(super) reports: Vec<ReportRecordV1>,
}

impl SingleOrderV1 {
    pub(crate) fn validate_checkpoint(&self) -> Result<(), &'static str> {
        if self.limits.commands == 0
            || self.limits.accepted_revisions == 0
            || self.limits.reports == 0
            || self.commands.len() > self.limits.commands
            || self.revisions.len() > self.limits.accepted_revisions
            || self.reports.len() > self.limits.reports
            || self.pending.is_some_and(|i| i >= self.commands.len())
            || QuantityStateV1::derive(
                self.quantities.original_total,
                self.quantities.accepted_total,
                self.quantities.filled,
                self.lifecycle,
            )
            .ok()
                != Some(self.quantities)
        {
            return Err("invalid durable order lifecycle");
        }
        if self.mode == ReportModeV1::Incremental && self.revisions.len() > 1 {
            self.incremental_frontier(None, true)
                .map_err(|_| "invalid durable incremental revision totals")?;
        }
        Ok(())
    }
    pub fn new(
        order: OrderIdV1,
        task: TaskIdV1,
        mode: ReportModeV1,
        limits: HistoryLimitsV1,
    ) -> OrderResultV1<Self> {
        if limits.commands == 0 || limits.accepted_revisions == 0 || limits.reports == 0 {
            return Err(OrderErrorV1::InvalidLimits);
        }
        Ok(Self {
            order,
            task,
            mode,
            limits,
            lifecycle: LifecycleV1::Created,
            quantities: QuantityStateV1::default(),
            pending: None,
            commands: Vec::new(),
            revisions: Vec::new(),
            reports: Vec::new(),
        })
    }

    pub fn order_id(&self) -> OrderIdV1 {
        self.order
    }

    pub fn task_id(&self) -> TaskIdV1 {
        self.task
    }

    pub fn report_mode(&self) -> ReportModeV1 {
        self.mode
    }

    pub fn lifecycle(&self) -> LifecycleV1 {
        self.lifecycle
    }

    pub fn quantities(&self) -> QuantityStateV1 {
        self.quantities
    }

    pub fn pending_command(&self) -> Option<CommandRequestV1> {
        self.pending.map(|index| self.commands[index].request)
    }

    pub fn pending_action(&self) -> Option<PendingActionV1> {
        self.pending_command().map(|request| match request.kind {
            CommandKindV1::Submit { .. } => PendingActionV1::Submit(request.id),
            CommandKindV1::Amend { .. } => PendingActionV1::Amend(request.id),
            CommandKindV1::Cancel => PendingActionV1::Cancel(request.id),
        })
    }

    pub fn current_revision(&self) -> Option<AcceptedRevisionV1> {
        self.revisions.last().copied()
    }

    pub fn command_history(&self) -> &[CommandRecordV1] {
        &self.commands
    }

    pub fn revision_history(&self) -> &[AcceptedRevisionV1] {
        &self.revisions
    }

    pub fn report_history(&self) -> &[ReportRecordV1] {
        &self.reports
    }

    pub(super) fn unchanged(&self) -> OrderResultV1<QuantityChangeV1> {
        QuantityChangeV1::new(self.quantities, self.quantities, false)
    }

    pub(super) fn with_quantity(
        &self,
        lifecycle: LifecycleV1,
        accepted: u64,
        filled: u64,
    ) -> OrderResultV1<QuantityStateV1> {
        QuantityStateV1::derive(self.quantities.original_total, accepted, filled, lifecycle)
    }

    pub(super) fn validate_order(&self, order: OrderIdV1) -> OrderResultV1<()> {
        if self.order != order {
            return Err(OrderErrorV1::WrongOrder(order));
        }
        Ok(())
    }

    pub(super) fn validate_boundary(
        &self,
        times: EventTimesV1,
        economic_ordinal: Option<EconomicOrdinalV1>,
    ) -> OrderResultV1<()> {
        validate_times(times)?;
        if self.current_revision().is_some_and(|revision| {
            compare_economic(
                times.economic,
                economic_ordinal,
                revision.effective_at,
                revision.economic_ordinal,
            ) == Some(Ordering::Less)
        }) {
            return Err(OrderErrorV1::RetrogradeResolution);
        }
        // Only a certified source/cause edge can override a boundary-first tie.
        if self.reports.iter().any(|row| {
            !precedes(
                row.report.times.economic,
                row.report.economic_ordinal,
                times.economic,
                economic_ordinal,
            )
        }) {
            return Err(OrderErrorV1::BoundaryBeforeExecution);
        }
        Ok(())
    }

    /// Explicit effective expiry; scheduling a GTD boundary remains owner work.
    /// Pending commands remain independently resolvable after this terminal fact.
    pub fn expire(&mut self, times: EventTimesV1) -> OrderResultV1<QuantityChangeV1> {
        self.apply_expiry(times, None)
    }

    /// Explicitly certified source/cause ordering for a same-timestamp expiry.
    pub fn expire_with_ordinal(
        &mut self,
        times: EventTimesV1,
        economic_ordinal: EconomicOrdinalV1,
    ) -> OrderResultV1<QuantityChangeV1> {
        self.apply_expiry(times, Some(economic_ordinal))
    }

    /// An owner-certified IOC/STP/venue cancellation fact, not an invented
    /// successful client cancel command. Pending command identities survive.
    pub fn cancel_effective_with_ordinal(
        &mut self,
        times: EventTimesV1,
        economic_ordinal: EconomicOrdinalV1,
    ) -> OrderResultV1<QuantityChangeV1> {
        self.apply_closure(times, Some(economic_ordinal), TerminalReasonV1::Canceled)
    }

    fn apply_expiry(
        &mut self,
        times: EventTimesV1,
        economic_ordinal: Option<EconomicOrdinalV1>,
    ) -> OrderResultV1<QuantityChangeV1> {
        self.apply_closure(times, economic_ordinal, TerminalReasonV1::Expired)
    }

    fn apply_closure(
        &mut self,
        times: EventTimesV1,
        economic_ordinal: Option<EconomicOrdinalV1>,
        reason: TerminalReasonV1,
    ) -> OrderResultV1<QuantityChangeV1> {
        let terminal = TerminalStateV1 {
            reason,
            times,
            economic_ordinal,
        };
        if let LifecycleV1::Terminal(old) = self.lifecycle {
            if old == terminal {
                return self.unchanged();
            }
            return Err(OrderErrorV1::ExpiryConflict);
        }
        if !self.lifecycle.is_working() {
            return Err(OrderErrorV1::InvalidTransition);
        }
        self.validate_boundary(times, economic_ordinal)?;
        let lifecycle = LifecycleV1::Terminal(terminal);
        let after = self.with_quantity(
            lifecycle,
            self.quantities.accepted_total,
            self.quantities.filled,
        )?;
        let change = QuantityChangeV1::new(self.quantities, after, true)?;
        self.lifecycle = lifecycle;
        self.quantities = after;
        Ok(change)
    }
}

pub(super) fn validate_times(times: EventTimesV1) -> OrderResultV1<()> {
    if times.available < times.economic || times.received < times.available {
        return Err(OrderErrorV1::InvalidTimes);
    }
    Ok(())
}

pub(super) fn reserve_slot<T>(
    values: &mut Vec<T>,
    limit: usize,
    kind: RetentionKindV1,
) -> OrderResultV1<()> {
    let next = values
        .len()
        .checked_add(1)
        .ok_or(OrderErrorV1::ArithmeticOverflow)?;
    if next > limit {
        return Err(OrderErrorV1::CapacityExceeded(kind));
    }
    values
        .try_reserve_exact(1)
        .map_err(|_| OrderErrorV1::AllocationFailed(kind))
}
