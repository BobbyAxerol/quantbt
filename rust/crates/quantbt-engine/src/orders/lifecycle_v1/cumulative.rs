//! Effective quantities for cumulative reports. The source rows remain immutable.
use super::{ordering::compare_economic, *};
use std::{
    cmp::Ordering,
    collections::BTreeMap,
    ops::Bound::{Excluded, Unbounded},
};

#[derive(Default)]
pub(super) struct CumulativeBook {
    snapshots: BTreeMap<u64, (ExecutionReportV1, u64)>,
}

impl CumulativeBook {
    pub(super) fn before(history: &[ReportRecordV1]) -> OrderResultV1<Self> {
        let mut book = Self::default();
        let mut remaining = history;
        while let Some((row, tail)) = remaining.split_first() {
            match row.admission {
                ReportAdmissionV1::CumulativeConfirmation => remaining = tail,
                ReportAdmissionV1::AuthorizedCumulativeGroup {
                    count, frontier, ..
                } => {
                    let group = remaining
                        .get(..usize::from(count))
                        .ok_or(OrderErrorV1::InvalidCorrection)?;
                    book.apply_group(group, frontier)?;
                    remaining = &remaining[group.len()..];
                }
                _ => {
                    book.apply(row.report, row.admission, false)?;
                    remaining = tail;
                }
            }
        }
        Ok(book)
    }

    pub(super) fn at(&self, sequence: u64) -> Option<u64> {
        self.snapshots.get(&sequence).map(|(_, quantity)| *quantity)
    }

    pub(super) fn latest(&self) -> Option<(ExecutionReportV1, u64)> {
        self.snapshots
            .last_key_value()
            .map(|(_, snapshot)| *snapshot)
    }

    /// Sweep the retained sequence once. A member quantity describes its
    /// snapshot after every correction at or before that sequence.
    pub(super) fn apply_group(
        &mut self,
        group: &[ReportRecordV1],
        frontier: CumulativeCorrectionFrontierV1,
    ) -> OrderResultV1<Vec<i128>> {
        let [first, ..] = group else {
            return Err(OrderErrorV1::InvalidCorrection);
        };
        let count = u16::try_from(group.len()).map_err(|_| OrderErrorV1::InvalidCorrection)?;
        let (last, _) = self.latest().ok_or(OrderErrorV1::InvalidCorrection)?;
        if last.id != frontier.through || first.report.times.available < last.times.available {
            return Err(OrderErrorV1::InvalidCorrection);
        }
        let mut members = BTreeMap::new();
        let mut previous_sequence = None;
        for member in group {
            let ReportAdmissionV1::AuthorizedCumulativeGroup {
                previous,
                first: group_first,
                count: group_count,
                frontier: member_frontier,
            } = member.admission
            else {
                return Err(OrderErrorV1::InvalidCorrection);
            };
            let ExecutionValueV1::Cumulative { sequence, quantity } = member.report.value else {
                return Err(OrderErrorV1::ReportModeMismatch);
            };
            let (prior, _) = self
                .snapshots
                .get(&sequence)
                .ok_or(OrderErrorV1::InvalidCorrection)?;
            if group_first != first.report.id
                || group_count != count
                || member_frontier != frontier
                || previous_sequence.is_some_and(|prior| sequence <= prior)
                || member.report.order != first.report.order
                || member.report.order != prior.order
                || prior.id != previous
                || prior.order_revision != member.report.order_revision
                || prior.times.economic != member.report.times.economic
                || prior.economic_ordinal != member.report.economic_ordinal
                || member.report.revision <= prior.revision
                || member.report.times.available != first.report.times.available
                || member.report.times.available < prior.times.available
                || member.report.times.received != first.report.times.received
            {
                return Err(OrderErrorV1::InvalidCorrection);
            }
            previous_sequence = Some(sequence);
            members.insert(sequence, (member.report, quantity));
        }
        let mut deltas = Vec::with_capacity(group.len());
        let mut offset = 0i128;
        let mut previous_total = 0;
        for (&sequence, (report, quantity)) in &mut self.snapshots {
            let shifted = i128::from(*quantity) + offset;
            if let Some(&(member, total)) = members.get(&sequence) {
                let delta = i128::from(total) - shifted;
                offset += delta;
                deltas.push(delta);
                *report = member;
                *quantity = total;
            } else {
                *quantity =
                    u64::try_from(shifted).map_err(|_| OrderErrorV1::CumulativeRegression)?;
            }
            if *quantity < previous_total {
                return Err(OrderErrorV1::CumulativeRegression);
            }
            previous_total = *quantity;
        }
        if previous_total != frontier.quantity {
            return Err(OrderErrorV1::InvalidCorrection);
        }
        Ok(deltas)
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
        if let ReportAdmissionV1::AuthorizedCumulativeRestatement {
            previous,
            through,
            through_quantity,
        } = admission
        {
            let (target, prior_quantity) = self
                .snapshots
                .get(&sequence)
                .copied()
                .ok_or(OrderErrorV1::InvalidCorrection)?;
            let (frontier, prior_total) = self.latest().ok_or(OrderErrorV1::InvalidCorrection)?;
            let delta = i128::from(quantity) - i128::from(prior_quantity);
            if target.id != previous
                || frontier.id != through
                || target.id == frontier.id
                || delta == 0
                || i128::from(prior_total) + delta != i128::from(through_quantity)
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
        &self,
        sequence: u64,
        quantity: u64,
        report: ExecutionReportV1,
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
                prior.times.economic,
                prior.economic_ordinal,
                report.times.economic,
                report.economic_ordinal,
            );
            if economic_order == Some(sequence_order.reverse()) {
                return Err(OrderErrorV1::CumulativeTimeRegression);
            }
        }
        Ok(())
    }

    // A revision without a trade still constrains the carried total.
    // Revision IDs are opaque. Iterate in acceptance order.
    pub(super) fn validate_revised_limits(
        &self,
        revisions: &[AcceptedRevisionV1],
    ) -> OrderResultV1<()> {
        let mut snapshots = self.snapshots.values().peekable();
        let mut reported = 0;
        for revision in revisions {
            while let Some((_, total)) =
                snapshots.next_if(|(row, _)| row.order_revision == revision.id)
            {
                reported = *total;
            }
            let accepted = revision.terms.total;
            if reported > accepted {
                return Err(OrderErrorV1::Overfill { accepted, reported });
            }
        }
        if let Some((row, _)) = snapshots.next() {
            return Err(OrderErrorV1::UnknownRevision(row.order_revision));
        }
        Ok(())
    }
}
