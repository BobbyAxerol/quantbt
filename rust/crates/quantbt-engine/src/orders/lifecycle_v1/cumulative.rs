//! Effective quantities for cumulative reports. The source rows remain immutable.
use super::{ordering::compare_economic, *};
use std::{cmp::Ordering, collections::BTreeMap, ops::Bound::{Excluded, Unbounded}};

#[derive(Default)]
pub(super) struct CumulativeBook {
    snapshots: BTreeMap<u64, (ExecutionReportV1, u64)>,
}

impl CumulativeBook {
    pub(super) fn before(history: &[ReportRecordV1]) -> OrderResultV1<Self> {
        let mut book = Self::default();
        for row in history {
            if row.admission != ReportAdmissionV1::CumulativeConfirmation {
                book.apply(row.report, row.admission, false)?;
            }
        }
        Ok(book)
    }

    pub(super) fn at(&self, sequence: u64) -> Option<u64> {
        self.snapshots.get(&sequence).map(|(_, quantity)| *quantity)
    }

    pub(super) fn latest(&self) -> Option<(ExecutionReportV1, u64)> {
        self.snapshots.last_key_value().map(|(_, snapshot)| *snapshot)
    }

    pub(super) fn apply(
        &mut self,
        report: ExecutionReportV1,
        admission: ReportAdmissionV1,
        validate: bool,
    ) -> OrderResultV1<()> {
        let ExecutionValueV1::Cumulative { sequence, quantity } = report.value else {
            return Err(OrderErrorV1::ReportModeMismatch);
        };
        if let ReportAdmissionV1::AuthorizedCumulativeRestatement { previous, through, through_quantity } = admission {
            let (target, prior_quantity) = self.snapshots.get(&sequence)
                .copied().ok_or(OrderErrorV1::InvalidCorrection)?;
            let (frontier, prior_total) = self.latest().ok_or(OrderErrorV1::InvalidCorrection)?;
            let delta = i128::from(quantity) - i128::from(prior_quantity);
            if target.id != previous || frontier.id != through || target.id == frontier.id
                || delta == 0 || i128::from(prior_total) + delta != i128::from(through_quantity)
                || report.times.available < frontier.times.available
            {
                return Err(OrderErrorV1::InvalidCorrection);
            }
            for (_, snapshot) in self.snapshots.range_mut((Excluded(sequence), Unbounded)) {
                snapshot.1 = u64::try_from(i128::from(snapshot.1) + delta)
                    .map_err(|_| OrderErrorV1::InvalidCorrection)?;
            }
        }
        if validate {
            self.validate_snapshot(sequence, quantity, report)?;
        }
        self.snapshots.insert(sequence, (report, quantity));
        Ok(())
    }

    fn validate_snapshot(
        &self, sequence: u64, quantity: u64, report: ExecutionReportV1,
    ) -> OrderResultV1<()> {
        for (&prior_sequence, &(prior, prior_quantity)) in &self.snapshots {
            let sequence_order = prior_sequence.cmp(&sequence);
            if sequence_order == Ordering::Equal {
                continue;
            }
            if prior_quantity.cmp(&quantity) == sequence_order.reverse() {
                return Err(OrderErrorV1::CumulativeRegression);
            }
            let economic_order = compare_economic(
                prior.times.economic, prior.economic_ordinal, report.times.economic, report.economic_ordinal,
            );
            if economic_order == Some(sequence_order.reverse()) {
                return Err(OrderErrorV1::CumulativeTimeRegression);
            }
        }
        Ok(())
    }

    pub(super) fn validate_revised_limits(&self, sequence: u64, revisions: &[AcceptedRevisionV1]) -> OrderResultV1<()> {
        for (_, (report, reported)) in self.snapshots.range(sequence..) {
            let accepted = revisions.iter().find(|row| row.id == report.order_revision)
                .ok_or(OrderErrorV1::UnknownRevision(report.order_revision))?.terms.total;
            if *reported > accepted {
                return Err(OrderErrorV1::Overfill { accepted, reported: *reported });
            }
        }
        Ok(())
    }
}
