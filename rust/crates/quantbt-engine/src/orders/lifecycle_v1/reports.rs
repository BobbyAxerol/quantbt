use super::cumulative::CumulativeBook;
use super::ordering::{compare_economic, precedes};
use super::state::{reserve_slot, validate_times};
use super::*;
use crate::session::causal_clock::EventTimesV1;
use std::cmp::Ordering;
use std::collections::{BTreeMap, BTreeSet};

impl SingleOrderV1 {
    /// Quantity reconciliation only. Commit the returned fact/correction with
    /// account effects in the shared owner's transaction, never independently.
    pub fn apply_report(
        &mut self,
        report: ExecutionReportV1,
        admission: ReportAdmissionV1,
    ) -> OrderResultV1<ReportEffectV1> {
        self.validate_order(report.order)?;
        if matches!(
            admission,
            ReportAdmissionV1::AuthorizedCumulativeGroup { .. }
        ) {
            return Err(OrderErrorV1::InvalidCorrection);
        }
        if let Some(old) = self.reports.iter().find(|row| row.report.id == report.id) {
            if old.report != report || old.admission != admission {
                return Err(OrderErrorV1::ReportConflict(report.id));
            }
            let previous = admission.correction_target().and_then(|previous| {
                self.reports
                    .iter()
                    .find(|row| row.report.id == previous)
                    .map(|row| row.report)
            });
            return Ok(ReportEffectV1 {
                quantities: self.unchanged()?,
                previous,
                current: report,
            });
        }
        validate_times(report.times)?;
        match (self.mode, report.value) {
            (ReportModeV1::Incremental, ExecutionValueV1::Incremental { .. })
            | (ReportModeV1::Cumulative, ExecutionValueV1::Cumulative { .. }) => {}
            _ => return Err(OrderErrorV1::ReportModeMismatch),
        }
        let previous = self
            .reports
            .iter()
            .rev()
            .find(|row| row.report.value.same_key(report.value))
            .map(|row| row.report);
        self.validate_correction(report, admission, previous)?;
        let confirmation = admission == ReportAdmissionV1::CumulativeConfirmation;
        self.validate_report_boundary(report, confirmation)?;
        let (filled, filled_by) = match report.value {
            ExecutionValueV1::Incremental { quantity, .. } => {
                if quantity == 0 && previous.is_none() {
                    return Err(OrderErrorV1::InvalidTotal);
                }
                let filled = self
                    .quantities
                    .filled
                    .checked_sub(previous.map_or(0, |old| old.value.quantity()))
                    .ok_or(OrderErrorV1::ArithmeticUnderflow)?
                    .checked_add(quantity)
                    .ok_or(OrderErrorV1::ArithmeticOverflow)?;
                let check_prior = self
                    .current_revision()
                    .is_some_and(|r| r.id != report.order_revision);
                let completing =
                    self.lifecycle.is_working() && filled == self.quantities.accepted_total;
                let frontier = if check_prior
                    || (completing
                        && self
                            .reports
                            .iter()
                            .any(|r| r.report.times.economic >= report.times.economic))
                {
                    self.incremental_frontier(Some(report), check_prior)?
                        .unwrap_or(report)
                } else {
                    report
                };
                (filled, frontier)
            }
            ExecutionValueV1::Cumulative { .. } if confirmation => (self.quantities.filled, report),
            ExecutionValueV1::Cumulative { .. } => {
                let mut book = CumulativeBook::before(&self.reports)?;
                book.apply(report, admission, true)?;
                let (frontier, total) = book.latest().ok_or(OrderErrorV1::InvalidTotal)?;
                if self.revisions.len() > 1 {
                    book.validate_revised_limits(&self.revisions)?;
                }
                (total, frontier)
            }
        };
        let lifecycle = self.lifecycle_after_report(filled, filled_by, report.times);
        let after = self.with_quantity(lifecycle, self.quantities.accepted_total, filled)?;
        let quantities = QuantityChangeV1::new(self.quantities, after, true)?;
        reserve_slot(
            &mut self.reports,
            self.limits.reports,
            RetentionKindV1::Reports,
        )?;
        self.reports.push(ReportRecordV1 { report, admission });
        self.lifecycle = lifecycle;
        self.quantities = after;
        Ok(ReportEffectV1 {
            quantities,
            previous,
            current: report,
        })
    }

    /// Reconcile several snapshots under a single source declaration. The
    /// returned per-member deltas bind the distinct revised financial fills.
    pub fn apply_cumulative_corrections(
        &mut self,
        members: &[(ExecutionReportV1, ReportIdV1)],
        frontier: CumulativeCorrectionFrontierV1,
    ) -> OrderResultV1<(QuantityChangeV1, Vec<i128>)> {
        if members.len() < 2 {
            return Err(OrderErrorV1::InvalidCorrection);
        }
        self.apply_cumulative_correction_leg(members, frontier)
    }

    pub(crate) fn apply_cumulative_correction_leg(
        &mut self,
        members: &[(ExecutionReportV1, ReportIdV1)],
        frontier: CumulativeCorrectionFrontierV1,
    ) -> OrderResultV1<(QuantityChangeV1, Vec<i128>)> {
        if self.mode != ReportModeV1::Cumulative {
            return Err(OrderErrorV1::ReportModeMismatch);
        }
        let [(first, _), ..] = members else {
            return Err(OrderErrorV1::InvalidCorrection);
        };
        let first = *first;
        let count = u16::try_from(members.len()).map_err(|_| OrderErrorV1::InvalidCorrection)?;
        let rows: Vec<_> = members
            .iter()
            .map(|&(report, previous)| ReportRecordV1 {
                report,
                admission: ReportAdmissionV1::AuthorizedCumulativeGroup {
                    previous,
                    first: first.id,
                    count,
                    frontier,
                },
            })
            .collect();
        if let Some(index) = self
            .reports
            .iter()
            .position(|row| row.report.id == first.id)
        {
            let end = index
                .checked_add(rows.len())
                .ok_or(OrderErrorV1::ArithmeticOverflow)?;
            if self.reports.get(index..end) != Some(rows.as_slice()) {
                return Err(OrderErrorV1::ReportConflict(first.id));
            }
            return Ok((self.unchanged()?, Vec::new()));
        }
        let mut identities = std::collections::BTreeSet::new();
        for row in &rows {
            let report = row.report;
            self.validate_order(report.order)?;
            validate_times(report.times)?;
            self.validate_report_boundary(report, false)?;
            if !identities.insert(report.id)
                || self.reports.iter().any(|old| old.report.id == report.id)
            {
                return Err(OrderErrorV1::ReportConflict(report.id));
            }
        }
        let mut book = CumulativeBook::before(&self.reports)?;
        let deltas = book.apply_group(&rows, frontier)?;
        book.validate_revised_limits(&self.revisions)?;
        let (filled_by, total) = book.latest().ok_or(OrderErrorV1::InvalidTotal)?;
        let lifecycle = self.lifecycle_after_report(total, filled_by, first.times);
        let after = self.with_quantity(lifecycle, self.quantities.accepted_total, total)?;
        let quantities = QuantityChangeV1::new(self.quantities, after, true)?;
        if self
            .reports
            .len()
            .checked_add(rows.len())
            .is_none_or(|n| n > self.limits.reports)
        {
            return Err(OrderErrorV1::CapacityExceeded(RetentionKindV1::Reports));
        }
        self.reports
            .try_reserve(rows.len())
            .map_err(|_| OrderErrorV1::AllocationFailed(RetentionKindV1::Reports))?;
        self.reports.extend(rows);
        self.lifecycle = lifecycle;
        self.quantities = after;
        Ok((quantities, deltas))
    }

    fn lifecycle_after_report(
        &self,
        filled: u64,
        filled_by: ExecutionReportV1,
        knowledge: EventTimesV1,
    ) -> LifecycleV1 {
        if !self.lifecycle.is_working() {
            return self.lifecycle;
        }
        if filled == self.quantities.accepted_total {
            LifecycleV1::Terminal(TerminalStateV1 {
                reason: TerminalReasonV1::Filled,
                times: EventTimesV1 {
                    economic: filled_by.times.economic,
                    ..knowledge
                },
                economic_ordinal: filled_by.economic_ordinal,
            })
        } else if filled == 0 {
            LifecycleV1::Working
        } else {
            LifecycleV1::PartiallyFilled
        }
    }

    pub(crate) fn confirms_cumulative_total(&self, report: &ExecutionReportV1) -> bool {
        let ExecutionValueV1::Cumulative { sequence, quantity } = report.value else {
            return false;
        };
        let eligible = match self.lifecycle {
            LifecycleV1::PartiallyFilled => true,
            LifecycleV1::Terminal(terminal) => match terminal.reason {
                TerminalReasonV1::Filled => {
                    quantity == self.quantities.accepted_total
                        && report.times.economic >= terminal.times.economic
                        && report.times.available >= terminal.times.available
                }
                // A pre-close duplicate total arriving after cancellation
                // is still a receipt, not a new economic snapshot that
                // would freeze the quantity of the last actual execution.
                TerminalReasonV1::Canceled | TerminalReasonV1::Expired => precedes(
                    report.times.economic,
                    report.economic_ordinal,
                    terminal.times.economic,
                    terminal.economic_ordinal,
                ),
                TerminalReasonV1::Rejected => false,
            },
            _ => false,
        };
        self.mode == ReportModeV1::Cumulative
            && eligible
            && quantity > 0
            && quantity == self.quantities.filled
            && self
                .current_revision()
                .is_some_and(|revision| revision.id == report.order_revision)
            && self.reports.iter().all(|row| {
                matches!(row.report.value,
                    ExecutionValueV1::Cumulative { sequence: prior, .. } if prior < sequence)
                    && row.report.times.economic <= report.times.economic
                    && row.report.times.available <= report.times.available
            })
    }

    fn validate_correction(
        &self,
        report: ExecutionReportV1,
        admission: ReportAdmissionV1,
        latest: Option<ExecutionReportV1>,
    ) -> OrderResultV1<()> {
        match admission {
            ReportAdmissionV1::Original => {
                if latest.is_some() || report.revision != ReportRevisionV1(0) {
                    return Err(OrderErrorV1::CorrectionRequired);
                }
            }
            ReportAdmissionV1::CumulativeConfirmation => {
                if latest.is_some()
                    || report.revision != ReportRevisionV1(0)
                    || !self.confirms_cumulative_total(&report)
                {
                    return Err(OrderErrorV1::InvalidTotal);
                }
            }
            ReportAdmissionV1::AuthorizedCorrection { previous }
            | ReportAdmissionV1::AuthorizedCumulativeRestatement { previous, .. } => {
                if matches!(
                    admission,
                    ReportAdmissionV1::AuthorizedCumulativeRestatement { .. }
                ) && self.mode != ReportModeV1::Cumulative
                {
                    return Err(OrderErrorV1::ReportModeMismatch);
                }
                let target = self
                    .reports
                    .iter()
                    .find(|row| {
                        row.report.id == previous
                            && row.admission != ReportAdmissionV1::CumulativeConfirmation
                    })
                    .ok_or(OrderErrorV1::UnknownCorrectionTarget(previous))?
                    .report;
                if latest != Some(target)
                    || !target.value.same_key(report.value)
                    || target.order_revision != report.order_revision
                    || target.times.economic != report.times.economic
                    || target.economic_ordinal != report.economic_ordinal
                    || report.times.available < target.times.available
                {
                    return Err(OrderErrorV1::InvalidCorrection);
                }
                if report.revision <= target.revision {
                    return Err(OrderErrorV1::NonIncreasingCorrectionRevision);
                }
            }
            ReportAdmissionV1::AuthorizedCumulativeGroup { .. } => {
                return Err(OrderErrorV1::InvalidCorrection);
            }
        }
        Ok(())
    }

    fn validate_report_boundary(
        &self,
        report: ExecutionReportV1,
        confirmation: bool,
    ) -> OrderResultV1<()> {
        let index = self
            .revisions
            .iter()
            .position(|row| row.id == report.order_revision)
            .ok_or(OrderErrorV1::UnknownRevision(report.order_revision))?;
        let next_index = index
            .checked_add(1)
            .ok_or(OrderErrorV1::ArithmeticOverflow)?;
        let revision = self.revisions[index];
        if compare_economic(
            report.times.economic,
            report.economic_ordinal,
            revision.effective_at,
            revision.economic_ordinal,
        ) == Some(Ordering::Less)
            || self.revisions.get(next_index).is_some_and(|next| {
                !precedes(
                    report.times.economic,
                    report.economic_ordinal,
                    next.effective_at,
                    next.economic_ordinal,
                )
            })
        {
            return Err(OrderErrorV1::ReportOutsideRevision);
        }
        match self.lifecycle {
            LifecycleV1::Working | LifecycleV1::PartiallyFilled => Ok(()),
            LifecycleV1::Terminal(terminal) => {
                let eligible = match terminal.reason {
                    TerminalReasonV1::Canceled | TerminalReasonV1::Expired => precedes(
                        report.times.economic,
                        report.economic_ordinal,
                        terminal.times.economic,
                        terminal.economic_ordinal,
                    ),
                    TerminalReasonV1::Filled => {
                        confirmation
                            || compare_economic(
                                report.times.economic,
                                report.economic_ordinal,
                                terminal.times.economic,
                                terminal.economic_ordinal,
                            ) != Some(Ordering::Greater)
                    }
                    TerminalReasonV1::Rejected => false,
                };
                if eligible {
                    Ok(())
                } else {
                    Err(OrderErrorV1::AfterTerminalBoundary)
                }
            }
            _ => Err(OrderErrorV1::InvalidTransition),
        }
    }

    pub(crate) fn effective_cumulative_quantity(&self, sequence: u64) -> OrderResultV1<u64> {
        CumulativeBook::before(&self.reports)?
            .at(sequence)
            .ok_or(OrderErrorV1::InvalidCorrection)
    }

    // The last packet delivered can belong to an earlier execution. Use
    // the latest effective version of each fill, retaining its original
    // economic position. A bust contributes neither lots nor a closing edge.
    pub(super) fn incremental_frontier(
        &self,
        candidate: Option<ExecutionReportV1>,
        check_prior: bool,
    ) -> OrderResultV1<Option<ExecutionReportV1>> {
        let mut seen = BTreeSet::new();
        let mut totals = BTreeMap::new();
        let mut last: Option<ExecutionReportV1> = None;
        for report in candidate
            .into_iter()
            .chain(self.reports.iter().rev().map(|row| row.report))
        {
            let ExecutionValueV1::Incremental { fill, quantity, .. } = report.value else {
                return Err(OrderErrorV1::ReportModeMismatch);
            };
            if !seen.insert(fill) || quantity == 0 {
                continue;
            }
            if check_prior {
                let total = totals.entry(report.order_revision).or_insert(0_u64);
                *total = total
                    .checked_add(quantity)
                    .ok_or(OrderErrorV1::ArithmeticOverflow)?;
            }
            if let Some(previous) = last {
                match compare_economic(
                    previous.times.economic,
                    previous.economic_ordinal,
                    report.times.economic,
                    report.economic_ordinal,
                ) {
                    Some(Ordering::Less) => last = Some(report),
                    None => {
                        last = Some(ExecutionReportV1 {
                            economic_ordinal: None,
                            ..previous
                        })
                    }
                    _ => {}
                }
            } else {
                last = Some(report);
            }
        }
        if check_prior {
            let mut filled = 0_u64;
            for rev in &self.revisions {
                filled = filled
                    .checked_add(totals.remove(&rev.id).unwrap_or(0))
                    .ok_or(OrderErrorV1::ArithmeticOverflow)?;
                if filled > rev.terms.total {
                    return Err(OrderErrorV1::Overfill {
                        accepted: rev.terms.total,
                        reported: filled,
                    });
                }
            }
            if let Some(id) = totals.keys().next() {
                return Err(OrderErrorV1::UnknownRevision(*id));
            }
        }
        Ok(last)
    }

    pub(crate) fn validate_cumulative_restatements(&self) -> OrderResultV1<()> {
        if self.mode == ReportModeV1::Cumulative
            && (self.revisions.len() > 1
                || self.reports.iter().any(|row| {
                    matches!(
                        row.admission,
                        ReportAdmissionV1::AuthorizedCumulativeRestatement { .. }
                            | ReportAdmissionV1::AuthorizedCumulativeGroup { .. }
                    )
                }))
        {
            let book = CumulativeBook::before(&self.reports)?;
            if book.latest().map_or(0, |(_, quantity)| quantity) != self.quantities.filled {
                return Err(OrderErrorV1::InvalidTotal);
            }
            book.validate_revised_limits(&self.revisions)?;
        }
        Ok(())
    }
}
