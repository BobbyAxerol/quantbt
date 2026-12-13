//! Read-only economic inventory checks for recorded reductions.
//! The normal admission check still owns spendability at publication.
use super::{transaction::FinancialJournalV1, *};
use std::collections::{BTreeMap, BTreeSet};

impl FinancialPreviewV1 {
    pub(crate) fn revisits_inventory(&self, account: &FinancialAccountV1) -> bool {
        self.journal.operations.iter().any(|op| {
            matches!(op.kind, FinancialOperationKindV1::Correction { .. })
                || account
                    .last_available_at
                    .is_some_and(|at| op.economic_at < at)
        })
    }
}

impl FinancialAccountV1 {
    /// Only a crossed publication order needs this second check. Keep the
    /// original source order at equal economic times, even after a correction.
    pub(crate) fn validate_reduction_history(
        &self,
        preview: Option<&FinancialPreviewV1>,
        roots: &BTreeSet<u64>,
    ) -> FinancialResult<()> {
        use FinancialOperationKindV1 as K;
        if roots.is_empty() {
            return Ok(());
        }
        let tail = preview.map_or(&[][..], |p| p.journal.operations.as_slice());
        let history = self.history.iter().chain(tail);
        if history
            .clone()
            .filter(|op| !matches!(op.kind, K::Correction { .. }))
            .map(|op| op.economic_at)
            .is_sorted()
        {
            return Ok(());
        }
        let mut replacements = BTreeMap::new();
        for op in history.clone() {
            if let K::Correction {
                target,
                replacement,
            } = &op.kind
            {
                replacements.insert(*target, replacement.as_ref());
            }
        }
        let mut facts: Vec<_> = history
            .filter(|op| !matches!(op.kind, K::Correction { .. }))
            .map(|op| {
                (
                    op,
                    replacements.get(&op.operation_id).copied().unwrap_or(op),
                )
            })
            .collect();
        let has_sales = facts.iter().any(|(_, fact)| {
            roots.contains(&fact.operation_id) && fact.spot_reduction_debit().is_some()
        });
        let mut cash = BTreeMap::<u64, Vec<(BalanceKeyV1, i128)>>::new();
        if has_sales {
            self.visit_inventory_postings(preview, &facts, |row| {
                let delta = i128::from(row.after_count) - i128::from(row.before_count);
                let change = match row.bucket {
                    BalanceBucketV1::Available | BalanceBucketV1::Reserved => delta,
                    BalanceBucketV1::Principal
                    | BalanceBucketV1::Interest
                    | BalanceBucketV1::Payable => -delta,
                    BalanceBucketV1::Locked | BalanceBucketV1::Receivable => return,
                };
                cash.entry(row.operation_id)
                    .or_default()
                    .push(((row.account, row.currency), change));
            })?;
        }
        facts.sort_by_key(|(root, _)| root.economic_at);
        let mut balances = BTreeMap::new();
        let mut positions = BTreeMap::new();
        let opening = |key: &BalanceKeyV1| {
            self.opening
                .balances
                .get(key)
                .copied()
                .unwrap_or_default()
                .settled_liquid_inventory()
        };
        for (_, fact) in facts {
            let reduce = roots.contains(&fact.operation_id);
            if let Some((a, i, side, lots, _)) = fact.kind.position_fill()
                && lots != 0
            {
                let key = position_key_v1(a, i, side)?;
                let before = positions
                    .entry(key)
                    .or_insert_with(|| self.opening.positions.get(&key).map_or(0, |p| p.lots));
                if reduce && !reduction_fits(*before, lots) {
                    return Err(FinancialErrorV1::InvalidInput(
                        "recorded reduction exceeds economic inventory",
                    ));
                }
                *before = before.checked_add(lots).ok_or(FinancialErrorV1::Overflow)?;
            } else if let K::PositionSettlement {
                account,
                instrument,
                close: true,
                ..
            } = fact.kind
            {
                positions.insert((account, instrument), 0);
            }
            if reduce
                && let Some((key, debit)) = fact.spot_reduction_debit()
                && *balances.entry(key).or_insert_with(|| opening(&key)) < debit
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "recorded spot reduction exceeds economic inventory",
                ));
            }
            if let Some(rows) = cash.get(&fact.operation_id) {
                for &(key, delta) in rows {
                    *balances.entry(key).or_insert_with(|| opening(&key)) += delta;
                }
            }
        }
        Ok(())
    }

    fn visit_inventory_postings(
        &self,
        preview: Option<&FinancialPreviewV1>,
        facts: &[(&FinancialOperationV1, &FinancialOperationV1)],
        mut visit: impl FnMut(&NativePostingV1),
    ) -> FinancialResult<()> {
        if self.retention == FinancialRetentionV1::Audit {
            let stage = preview.and_then(|p| p.journal.revised_audit.as_ref());
            let book = stage
                .map(|s| s.account.as_ref())
                .or(self.revised_audit.as_deref())
                .unwrap_or(self);
            book.postings.iter().for_each(&mut visit);
            if let Some(p) = preview {
                let start = stage.map_or(0, |s| s.starts[1]);
                p.journal.postings[start..].iter().for_each(visit);
            }
            return Ok(());
        }
        // Compact and score retain operations but omit postings. Reuse the
        // native staging kernel in publication order, without committing or
        // rerunning decisions. Only the resulting deltas are reordered.
        let base = Self::new(
            self.plan.clone(),
            self.opening.clone(),
            FinancialRetentionV1::Audit,
        )?;
        let mut journal =
            FinancialJournalV1::new(FinancialRetentionV1::Audit, FinancialFaultV1::None);
        for &(root, fact) in facts {
            let mut row = fact.clone();
            row.reservation = root.reservation.clone();
            row.available_at = root.available_at;
            use FinancialOperationKindV1 as K;
            if let K::SpotFill {
                account,
                base_count: 0,
                ..
            }
            | K::PositionFill {
                account, lots: 0, ..
            } = row.kind
            {
                row.kind = K::Fee { account };
            }
            base.stage_operation(&mut journal, &row, FinancialAdmissionV1::RecordedFact)?;
            journal.postings.iter().for_each(&mut visit);
            journal.postings.clear();
        }
        Ok(())
    }
}

pub(crate) fn reduction_fits(before: i64, signed_lots: i64) -> bool {
    before.signum() == -signed_lots.signum() && before.unsigned_abs() >= signed_lots.unsigned_abs()
}
