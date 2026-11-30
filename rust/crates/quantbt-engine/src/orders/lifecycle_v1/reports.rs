use super::ordering::{compare_economic, precedes};
use super::state::{reserve_slot, validate_times};
use super::*;
use std::cmp::Ordering;

impl SingleOrderV1 {
    /// Quantity reconciliation only. Commit the returned fact/correction with
    /// account effects in the shared owner's transaction, never independently.
    pub fn apply_report(
        &mut self,
        report: ExecutionReportV1,
        admission: ReportAdmissionV1,
    ) -> OrderResultV1<ReportEffectV1> {
        self.validate_order(report.order)?;
        if let Some(old) = self.reports.iter().find(|row| row.report.id == report.id) {
            if old.report != report || old.admission != admission {
                return Err(OrderErrorV1::ReportConflict(report.id));
            }
            let previous = match admission {
                ReportAdmissionV1::Original | ReportAdmissionV1::CumulativeConfirmation => None,
                ReportAdmissionV1::AuthorizedCorrection { previous } => self
                    .reports
                    .iter()
                    .find(|row| row.report.id == previous)
                    .map(|row| row.report),
            };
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
        let filled = match report.value {
            ExecutionValueV1::Incremental { quantity, .. } => {
                if quantity == 0 && previous.is_none() {
                    return Err(OrderErrorV1::InvalidTotal);
                }
                self.quantities
                    .filled
                    .checked_sub(previous.map_or(0, |old| old.value.quantity()))
                    .ok_or(OrderErrorV1::ArithmeticUnderflow)?
                    .checked_add(quantity)
                    .ok_or(OrderErrorV1::ArithmeticOverflow)?
            }
            ExecutionValueV1::Cumulative { .. } if confirmation => self.quantities.filled,
            ExecutionValueV1::Cumulative { .. } => self.cumulative_total(report)?,
        };
        let lifecycle = if self.lifecycle.is_working() {
            if filled == self.quantities.accepted_total {
                LifecycleV1::Terminal(TerminalStateV1 {
                    reason: TerminalReasonV1::Filled,
                    times: report.times,
                    economic_ordinal: report.economic_ordinal,
                })
            } else if filled == 0 {
                LifecycleV1::Working
            } else {
                LifecycleV1::PartiallyFilled
            }
        } else {
            self.lifecycle
        };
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

    pub(crate) fn confirms_cumulative_total(&self, report: &ExecutionReportV1) -> bool {
        let ExecutionValueV1::Cumulative { sequence, quantity } = report.value else { return false; };
        let eligible = match self.lifecycle {
            LifecycleV1::PartiallyFilled => true,
            LifecycleV1::Terminal(terminal) => terminal.reason == TerminalReasonV1::Filled
                && quantity == self.quantities.accepted_total
                && report.times.economic >= terminal.times.economic
                && report.times.available >= terminal.times.available,
            _ => false,
        };
        self.mode == ReportModeV1::Cumulative
            && eligible
            && quantity > 0
            && quantity == self.quantities.filled
            && self.current_revision().is_some_and(|revision| revision.id == report.order_revision)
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
                if latest.is_some() || report.revision != ReportRevisionV1(0)
                    || !self.confirms_cumulative_total(&report)
                {
                    return Err(OrderErrorV1::InvalidTotal);
                }
            }
            ReportAdmissionV1::AuthorizedCorrection { previous } => {
                let target = self
                    .reports
                    .iter()
                    .find(|row| row.report.id == previous
                        && row.admission != ReportAdmissionV1::CumulativeConfirmation)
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
        }
        Ok(())
    }

    fn validate_report_boundary(&self, report: ExecutionReportV1, confirmation: bool) -> OrderResultV1<()> {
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
                        confirmation || compare_economic(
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

    fn cumulative_total(&self, report: ExecutionReportV1) -> OrderResultV1<u64> {
        let ExecutionValueV1::Cumulative { sequence, quantity } = report.value else {
            return Err(OrderErrorV1::ReportModeMismatch);
        };
        let mut highest_sequence = sequence;
        let mut total = quantity;
        for row in &self.reports {
            if row.admission == ReportAdmissionV1::CumulativeConfirmation {
                continue;
            }
            let old = row.report;
            if old.value.same_key(report.value) {
                continue;
            }
            // Retain every revision, but compare only each snapshot's latest.
            if self
                .reports
                .iter()
                .rev()
                .find(|row| row.report.value.same_key(old.value))
                .is_none_or(|latest| latest.report.id != old.id)
            {
                continue;
            }
            let ExecutionValueV1::Cumulative {
                sequence: old_sequence,
                quantity: old_quantity,
            } = old.value
            else {
                return Err(OrderErrorV1::ReportModeMismatch);
            };
            if (old_sequence < sequence && old_quantity > quantity)
                || (old_sequence > sequence && old_quantity < quantity)
            {
                return Err(OrderErrorV1::CumulativeRegression);
            }
            let ordering = compare_economic(
                old.times.economic,
                old.economic_ordinal,
                report.times.economic,
                report.economic_ordinal,
            );
            if (old_sequence < sequence && ordering == Some(Ordering::Greater))
                || (old_sequence > sequence && ordering == Some(Ordering::Less))
            {
                return Err(OrderErrorV1::CumulativeTimeRegression);
            }
            if old_sequence > highest_sequence {
                highest_sequence = old_sequence;
                total = old_quantity;
            }
        }
        Ok(total)
    }
}
