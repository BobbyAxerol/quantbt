//! One private preview for a fill correction and its modeled claim tail.
//! The product owner supplies authority; the account keeps all numeric law.
use super::{transaction::FinancialJournalV1, *};
use std::collections::{BTreeMap, BTreeSet};

type RestatedFill = (FinancialOperationV1, FinancialPositionV1);
type SettledPosition = (u64, FinancialPositionV1, Option<CostBasisV1>);
type RestatedReductionEvidence<'p> = (&'p [RestatedFill], &'p [u64]);

impl FinancialAccountV1 {
    pub(crate) fn preview_modeled_correction_v3(
        &self,
        operation: &FinancialOperationV1,
        key: PositionKeyV1,
        mode: FinancialAdmissionV1,
        fault: FinancialFaultV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        let FinancialOperationKindV1::Correction { replacement, .. } = &operation.kind else {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        };
        if !matches!(replacement.kind, FinancialOperationKindV1::PositionFill { account, instrument, .. }
            if (account, instrument) == key)
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let mut journal = FinancialJournalV1::new(self.retention, fault);
        journal.settlement_reprice_keys.insert(key);
        self.extend_journal(&mut journal, std::slice::from_ref(operation), mode, None)?;
        Ok(FinancialPreviewV1 {
            owner: self.owner,
            generation: self.generation,
            journal,
        })
    }

    pub(crate) fn preview_modeled_correction_group_v3(
        &self,
        corrections: &[FinancialOperationV1],
        keys: BTreeSet<PositionKeyV1>,
    ) -> FinancialResult<FinancialPreviewV1> {
        self.preview_correction_group_with_keys(corrections, &[], keys, FinancialFaultV1::None)
    }

    pub(crate) fn modeled_settlement_positions_v3<'p>(
        &self,
        preview: &'p FinancialPreviewV1,
    ) -> FinancialResult<&'p [SettledPosition]> {
        self.check_modeled_preview_v3(preview)?;
        Ok(&preview.journal.settlement_positions)
    }

    fn check_modeled_preview_v3(&self, preview: &FinancialPreviewV1) -> FinancialResult<()> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if preview.owner != self.owner || preview.generation != self.generation {
            return Err(FinancialErrorV1::StalePreview);
        }
        if preview.journal.settlement_reprice_keys.is_empty()
            || preview.journal.operations.is_empty()
            || preview
                .journal
                .operations
                .iter()
                .any(|op| !matches!(op.kind, FinancialOperationKindV1::Correction { .. }))
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        Ok(())
    }

    pub(crate) fn modeled_fill_positions_v3<'p>(
        &self,
        preview: &'p FinancialPreviewV1,
    ) -> FinancialResult<&'p [RestatedFill]> {
        self.check_modeled_preview_v3(preview)?;
        Ok(&preview.journal.restated_fill_positions)
    }

    pub(crate) fn restated_reduction_evidence<'p>(
        &self,
        preview: &'p FinancialPreviewV1,
    ) -> FinancialResult<RestatedReductionEvidence<'p>> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if preview.owner != self.owner || preview.generation != self.generation {
            return Err(FinancialErrorV1::StalePreview);
        }
        Ok((
            &preview.journal.restated_fill_positions,
            &preview.journal.restated_unfunded_spot_fills,
        ))
    }

    pub(crate) fn extend_modeled_correction_v3(
        &self,
        mut preview: FinancialPreviewV1,
        tail: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        self.check_modeled_preview_v3(&preview)?;
        let corrections: BTreeMap<_, _> = preview
            .journal
            .operations
            .iter()
            .filter_map(|op| {
                let FinancialOperationKindV1::Correction { replacement, .. } = &op.kind else {
                    return None;
                };
                let FinancialOperationKindV1::PositionFill {
                    account,
                    instrument,
                    ..
                } = replacement.kind
                else {
                    return None;
                };
                Some((op.operation_id, ((account, instrument), op.available_at)))
            })
            .collect();
        let mut roots = BTreeSet::new();
        if tail.len() != preview.journal.settlement_positions.len()
            || tail.iter().any(|op| {
                let FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                    account,
                    instrument,
                    settlement_operation_id,
                    ..
                } = op.kind
                else {
                    return true;
                };
                let key = (account, instrument);
                !preview.journal.settlement_reprice_keys.contains(&key)
                    || !roots.insert(settlement_operation_id)
                    || !preview
                        .journal
                        .settlement_positions
                        .iter()
                        .any(|(id, ..)| *id == settlement_operation_id)
                    || op.causation_id.and_then(|id| corrections.get(&id))
                        != Some(&(key, op.available_at))
                    || op.source_event_id != op.operation_id
                    || op.operation_id < (1 << 62)
                    || op.operation_id > i64::MAX as u64
                    || op.operation_id % 16 != 15
                    || op.economic_at != op.available_at
            })
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        self.extend_journal(&mut preview.journal, tail, mode, None)?;
        Ok(preview)
    }

    /// Reconcile the working order's resources on its already restated book.
    pub(crate) fn extend_modeled_order_reservations_v3(
        &self,
        mut preview: FinancialPreviewV1,
        changes: &[FinancialOperationV1],
    ) -> FinancialResult<FinancialPreviewV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if preview.owner != self.owner || preview.generation != self.generation {
            return Err(FinancialErrorV1::StalePreview);
        }
        if preview.journal.settlement_reprice_keys.len() != 1 {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let &(account, _) = preview
            .journal
            .settlement_reprice_keys
            .first()
            .expect("one position key");
        if preview.journal.settlement_positions.is_empty()
            || preview.journal.operations.len() != 1 + preview.journal.settlement_positions.len()
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        for operation in changes {
            let owned = match &operation.kind {
                FinancialOperationKindV1::Reserve(reservation) => reservation.account == account,
                FinancialOperationKindV1::Release { id } => preview
                    .projected_reservation(self, *id)?
                    .is_some_and(|reservation| reservation.account == account),
                _ => false,
            };
            if !owned {
                return Err(FinancialErrorV1::InvalidReservation);
            }
        }
        self.extend_journal(
            &mut preview.journal,
            changes,
            FinancialAdmissionV1::ModelProposal,
            None,
        )?;
        Ok(preview)
    }

    pub(crate) fn extend_modeled_group_reservations_v3(
        &self,
        mut preview: FinancialPreviewV1,
        changes: &[FinancialOperationV1],
    ) -> FinancialResult<FinancialPreviewV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if preview.owner != self.owner || preview.generation != self.generation {
            return Err(FinancialErrorV1::StalePreview);
        }
        let first = preview
            .journal
            .operations
            .first()
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        if preview.journal.settlement_positions.is_empty()
            || changes.iter().any(|op| {
                !matches!(
                    op.kind,
                    FinancialOperationKindV1::Reserve(_) | FinancialOperationKindV1::Release { .. }
                ) || op.causation_id != first.causation_id
                    || op.economic_at != first.available_at
                    || op.available_at != first.available_at
            })
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        self.extend_journal(
            &mut preview.journal,
            changes,
            FinancialAdmissionV1::ModelProposal,
            None,
        )?;
        Ok(preview)
    }

    /// Re-apply a committed fact only in the private correction lens. Ordinary
    /// new settlements still reject nonzero payouts on zero inventory.
    pub(super) fn restate_modeled_fact_v3(
        &mut self,
        fact: &FinancialOperationV1,
        key: PositionKeyV1,
    ) -> FinancialResult<()> {
        let mut journal = FinancialJournalV1::new(self.retention, FinancialFaultV1::None);
        journal.settlement_reprice_keys.insert(key);
        self.extend_journal(
            &mut journal,
            std::slice::from_ref(fact),
            FinancialAdmissionV1::RecordedFact,
            None,
        )?;
        let preview = FinancialPreviewV1 {
            owner: self.owner,
            generation: self.generation,
            journal,
        };
        self.commit(preview, FinancialFaultV1::None).map(|_| ())
    }
}

#[cfg(test)]
mod tests;
