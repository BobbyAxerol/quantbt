//! Reclassify a signed claim without inventing settlement cash or a fill.
use super::{transaction::FinancialJournalV1, *};

impl FinancialAccountV1 {
    pub(crate) fn stage_pending_settlement_revision_v2(
        &self,
        journal: &mut FinancialJournalV1,
        op: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        use BalanceBucketV1 as B;
        use FinancialOperationKindV1 as K;
        let (K::PendingSettlementRevisionV2 {
            account,
            instrument,
            settlement_operation_id,
            settlement_id,
            currency,
            previous_total,
            revised_total,
            previous_remaining,
            revised_remaining,
        }
        | K::ModeledSettlementRevisionV3 {
            account,
            instrument,
            settlement_operation_id,
            settlement_id,
            currency,
            previous_total,
            revised_total,
            previous_remaining,
            revised_remaining,
            ..
        }) = op.kind
        else {
            unreachable!()
        };
        if !op.fees.is_empty() || op.reservation.is_some() {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        if matches!(op.kind, K::ModeledSettlementRevisionV3 { .. })
            && !journal
                .settlement_reprice_keys
                .contains(&(account, instrument))
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        self.validate_position(account, instrument)?;
        self.validate_key((account, currency))?;
        let original = self
            .applied
            .get(&settlement_operation_id)
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        let K::PositionSettlement {
            account: a,
            instrument: i,
            payout,
            ..
        } = original.kind
        else {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        };
        if (a, i, payout.currency, original.correlation_id)
            != (account, instrument, currency, settlement_id)
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let mut prior_total = payout.count;
        let mut prior_revision = original.revision;
        for previous in self.history.iter().chain(journal.operations.iter()) {
            if let K::PendingSettlementRevisionV2 {
                settlement_operation_id: target,
                revised_total,
                ..
            }
            | K::ModeledSettlementRevisionV3 {
                settlement_operation_id: target,
                revised_total,
                ..
            } = previous.kind
                && target == settlement_operation_id
            {
                prior_total = revised_total;
                prior_revision = previous.revision;
            }
        }
        if previous_total != prior_total
            || op.revision
                != prior_revision
                    .checked_add(1)
                    .ok_or(FinancialErrorV1::Overflow)?
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let delta = i128::from(revised_total) - i128::from(previous_total);
        if i128::from(revised_remaining) - i128::from(previous_remaining) != delta {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        // Bucket deltas must each fit the existing native journal count. Keep
        // signs in i128 until conversion, including i64::MIN payable claims.
        let receivable = i64::try_from(
            i128::from(revised_remaining).max(0) - i128::from(previous_remaining).max(0),
        )
        .map_err(|_| FinancialErrorV1::Overflow)?;
        let payable = i64::try_from(
            (-i128::from(revised_remaining)).max(0) - (-i128::from(previous_remaining)).max(0),
        )
        .map_err(|_| FinancialErrorV1::Overflow)?;
        let key = (account, instrument);
        let before = journal
            .positions
            .get(&key)
            .or_else(|| self.state.positions.get(&key))
            .copied()
            .unwrap_or_default();
        // Foreign payout and instrument realization currencies never add.
        let realization = if currency == self.plan.instruments[instrument.0 as usize].settlement {
            i64::try_from(delta).map_err(|_| FinancialErrorV1::Overflow)?
        } else {
            0
        };
        let after = FinancialPositionV1 {
            realized_native_count: add(before.realized_native_count, realization)?,
            ..before
        };
        journal.change(self, op, (account, currency), B::Receivable, receivable)?;
        journal.change(self, op, (account, currency), B::Payable, payable)?;
        journal.positions.insert(key, after);
        if journal.retention == FinancialRetentionV1::Audit {
            journal.position_postings.push(PositionPostingV1 {
                operation_id: op.operation_id,
                source_event_id: op.source_event_id,
                economic_at: op.economic_at,
                available_at: op.available_at,
                key,
                before,
                after,
            });
        }
        Ok(())
    }

    pub(crate) fn product_settlement_origin_v2(
        &self,
        settlement: u64,
    ) -> Option<&FinancialOperationV1> {
        self.history.iter().find(|operation| {
            operation.correlation_id == settlement
                && matches!(
                    operation.kind,
                    FinancialOperationKindV1::PositionSettlement { .. }
                )
        })
    }

    pub(crate) fn has_product_claim_revision_v2(&self, settlement: u64) -> bool {
        self.history.iter().any(|operation| matches!(operation.kind,
            FinancialOperationKindV1::PendingSettlementRevisionV2 { settlement_id, .. } if settlement_id == settlement))
    }

    pub(crate) fn product_claim_total_revision_v3(&self, settlement: u64) -> Option<u32> {
        self.history
            .iter()
            .rev()
            .find_map(|operation| match operation.kind {
                FinancialOperationKindV1::PendingSettlementRevisionV2 { settlement_id, .. }
                | FinancialOperationKindV1::ModeledSettlementRevisionV3 { settlement_id, .. }
                    if settlement_id == settlement =>
                {
                    Some(operation.revision)
                }
                _ => None,
            })
    }

    pub(crate) fn next_modeled_claim_ordinal_v3(&self) -> FinancialResult<u64> {
        let count = self
            .history
            .iter()
            .filter(|op| {
                matches!(
                    op.kind,
                    FinancialOperationKindV1::ModeledSettlementRevisionV3 { .. }
                )
            })
            .count();
        u64::try_from(count).map_err(|_| FinancialErrorV1::Capacity)
    }
}
