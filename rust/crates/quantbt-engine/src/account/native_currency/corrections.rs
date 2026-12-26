//! Corrections rebuild financial facts only on the cold path. Original
//! as-observed journals remain immutable; no market/strategy execution replay.
use super::{
    transaction::{FinancialAccountV1, FinancialJournalV1},
    types::*,
};
use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

impl FinancialAccountV1 {
    pub(crate) fn stage_correction(
        &self,
        journal: &mut FinancialJournalV1,
        correction: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        if !journal.operations.is_empty() {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        self.stage_correction_set(journal, std::slice::from_ref(correction), 1)
    }

    pub(super) fn stage_correction_set(
        &self,
        journal: &mut FinancialJournalV1,
        corrections: &[FinancialOperationV1],
        suffix_start: usize,
    ) -> FinancialResult<()> {
        // As-observed net effects are posted once on the final member of the
        // source group. Every original operation and replacement remains auditable.
        let anchor = corrections
            .last()
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        let mut replacements: BTreeMap<u64, FinancialOperationV1> = BTreeMap::new();
        for operation in &self.history {
            if let FinancialOperationKindV1::Correction {
                target,
                replacement,
            } = &operation.kind
            {
                replacements.insert(*target, (**replacement).clone());
            }
        }
        let mut restated_positions = BTreeSet::new();
        let mut restated_spot_accounts = BTreeSet::new();
        for correction in corrections {
            let FinancialOperationKindV1::Correction {
                target,
                replacement,
            } = &correction.kind
            else {
                return Err(FinancialErrorV1::UnsupportedCorrection);
            };
            let original = self
                .applied
                .get(target)
                .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
            let previous = replacements.get(target).unwrap_or(original);
            if !correction.fees.is_empty()
                || correction.reservation.is_some()
                || replacement.operation_id != *target
                || replacement.source_event_id != original.source_event_id
                || replacement.economic_at != original.economic_at
                || replacement.definition_revision != original.definition_revision
                || replacement.revision
                    != previous
                        .revision
                        .checked_add(1)
                        .ok_or(FinancialErrorV1::Overflow)?
                || replacement.available_at != correction.available_at
                || !(same_fill_scope(&original.kind, &replacement.kind)
                    || same_direct_payable(original, replacement, correction))
            {
                return Err(FinancialErrorV1::UnsupportedCorrection);
            }
            match replacement.kind {
                FinancialOperationKindV1::PositionFill {
                    account,
                    instrument,
                    ..
                } => {
                    restated_positions.insert((account, instrument));
                }
                FinancialOperationKindV1::SpotFill { account, .. }
                | FinancialOperationKindV1::AccruePayable { account, .. }
                | FinancialOperationKindV1::Fee { account } => {
                    restated_spot_accounts.insert(account);
                }
                _ => {}
            }
            replacements.insert(*target, replacement.as_ref().clone());
        }
        let mut restated =
            FinancialAccountV1::new(Arc::clone(&self.plan), self.opening.clone(), self.retention)?;
        for original in &self.history {
            if matches!(original.kind, FinancialOperationKindV1::Correction { .. }) {
                continue;
            }
            let mut fact = replacements
                .get(&original.operation_id)
                .unwrap_or(original)
                .clone();
            if let FinancialOperationKindV1::PositionFill {
                account,
                instrument,
                lots,
                ..
            } = fact.kind
                && lots != 0
                && restated_positions.contains(&(account, instrument))
            {
                let key = (account, instrument);
                journal.restated_fill_positions.push((
                    fact.clone(),
                    restated
                        .state
                        .positions
                        .get(&key)
                        .copied()
                        .unwrap_or_default(),
                ));
            }
            // An authoritative corrected quantity of zero is a bust/void.
            // Any separately declared retained fee is still a real fee fact.
            let void_account = match fact.kind {
                FinancialOperationKindV1::SpotFill {
                    account,
                    base_count: 0,
                    ..
                } => Some(account),
                FinancialOperationKindV1::PositionFill {
                    account, lots: 0, ..
                } => Some(account),
                _ => None,
            };
            if let Some(account) = void_account {
                fact.kind = FinancialOperationKindV1::Fee { account };
            }
            // Source corrections revise financial fills, not the already
            // observed parent resource/remainder decisions. A void must still
            // execute the original terminal release, including a zero-fee bust.
            fact.reservation = original.reservation.clone();
            if matches!(fact.kind, FinancialOperationKindV1::SpotFill { account, base_count, .. }
                if restated_spot_accounts.contains(&account) && base_count < 0)
                && !restated.spot_reduction_funded(
                    &fact,
                    fact.reservation.as_ref().map(|reservation| reservation.id),
                )
            {
                journal.restated_unfunded_spot_fills.push(fact.operation_id);
            }
            // This is the restated accounting lens, not a synthetic historical
            // decision vintage. Only the immutable correction retains receive time.
            fact.available_at = original.available_at;
            // The original graph was validated when committed. Corrections are
            // omitted only in this mathematical restatement lens, so a fact
            // caused by one must not be rejected as a new historical decision.
            fact.causation_id = None;
            if let FinancialOperationKindV1::PositionSettlement {
                account,
                instrument,
                ..
            } = fact.kind
                && journal
                    .settlement_reprice_keys
                    .contains(&(account, instrument))
            {
                journal.settlement_positions.push((
                    original.operation_id,
                    restated
                        .state
                        .positions
                        .get(&(account, instrument))
                        .copied()
                        .unwrap_or_default(),
                    restated.cost_basis((account, instrument))?,
                ));
            }
            let fact_key = match fact.kind {
                FinancialOperationKindV1::PositionSettlement {
                    account,
                    instrument,
                    ..
                }
                | FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                    account,
                    instrument,
                    ..
                } => Some((account, instrument)),
                _ => None,
            };
            let modeled_key = fact_key.filter(|key| journal.settlement_reprice_keys.contains(key)
                || self.history.iter().any(|op| matches!(op.kind,
                    FinancialOperationKindV1::ModeledSettlementRevisionV3 { account, instrument, .. }
                        if (account, instrument) == *key)));
            if let Some(key) = modeled_key {
                restated.restate_modeled_fact_v3(&fact, key)?;
            } else {
                restated.apply(
                    &[fact],
                    FinancialAdmissionV1::RecordedFact,
                    FinancialFaultV1::None,
                )?;
            }
        }
        let balance_keys: BTreeSet<_> = self
            .state
            .balances
            .keys()
            .chain(restated.state.balances.keys())
            .copied()
            .collect();
        let buckets = [
            BalanceBucketV1::Available,
            BalanceBucketV1::Reserved,
            BalanceBucketV1::Locked,
            BalanceBucketV1::Principal,
            BalanceBucketV1::Interest,
            BalanceBucketV1::Receivable,
            BalanceBucketV1::Payable,
        ];
        for key in balance_keys {
            let old = self.state.balances.get(&key).copied().unwrap_or_default();
            let new = restated
                .state
                .balances
                .get(&key)
                .copied()
                .unwrap_or_default();
            for ((old, new), bucket) in old.fields().into_iter().zip(new.fields()).zip(buckets) {
                let delta = i64::try_from(i128::from(new) - i128::from(old))
                    .map_err(|_| FinancialErrorV1::Overflow)?;
                journal.change(self, anchor, key, bucket, delta)?;
            }
        }
        let position_keys: BTreeSet<_> = self
            .state
            .positions
            .keys()
            .chain(restated.state.positions.keys())
            .copied()
            .collect();
        for key in position_keys {
            let before = self.state.positions.get(&key).copied().unwrap_or_default();
            let after = restated
                .state
                .positions
                .get(&key)
                .copied()
                .unwrap_or_default();
            journal.bases.insert(key, restated.cost_basis(key)?);
            if before != after {
                journal.positions.insert(key, after);
                if journal.retention == FinancialRetentionV1::Audit {
                    journal.position_postings.push(PositionPostingV1 {
                        operation_id: anchor.operation_id,
                        source_event_id: anchor.source_event_id,
                        economic_at: anchor.economic_at,
                        available_at: anchor.available_at,
                        key,
                        before,
                        after,
                    });
                }
            }
        }
        for id in self
            .state
            .reservations
            .keys()
            .chain(restated.state.reservations.keys())
        {
            journal
                .reservations
                .insert(*id, restated.state.reservations.get(id).cloned());
        }
        for id in self
            .state
            .transfer_claims
            .keys()
            .chain(restated.state.transfer_claims.keys())
        {
            journal
                .transfer_claims
                .insert(*id, restated.state.transfer_claims.get(id).cloned());
        }
        journal
            .discrepancies
            .extend(restated.discrepancies.iter().cloned());
        if self.retention == FinancialRetentionV1::Audit {
            journal.revised_audit = Some(super::revised_audit::RevisedAuditStageV1 {
                account: Box::new(restated),
                starts: [
                    suffix_start,
                    journal.postings.len(),
                    journal.position_postings.len(),
                    journal.flows.len(),
                    journal.discrepancies.len(),
                ],
            });
        }
        Ok(())
    }
}

fn same_fill_scope(old: &FinancialOperationKindV1, new: &FinancialOperationKindV1) -> bool {
    use FinancialOperationKindV1 as K;
    match (old, new) {
        (
            K::SpotFill {
                account: a,
                base: b,
                quote: c,
                ..
            },
            K::SpotFill {
                account: x,
                base: y,
                quote: z,
                ..
            },
        ) => (a, b, c) == (x, y, z),
        (
            K::PositionFill {
                account: a,
                instrument: b,
                ..
            },
            K::PositionFill {
                account: x,
                instrument: y,
                ..
            },
        ) => (a, b) == (x, y),
        (K::Fee { account: a }, K::Fee { account: b }) => a == b,
        _ => false,
    }
}

// A direct payable can be resized, never moved to a different wallet.
// Generated settlements and payments retain their product-specific owners.
fn same_direct_payable(
    original: &FinancialOperationV1,
    replacement: &FinancialOperationV1,
    correction: &FinancialOperationV1,
) -> bool {
    use FinancialOperationKindV1::AccruePayable;
    matches!((&original.kind,&replacement.kind),
        (AccruePayable{account:a,amount:x}, AccruePayable{account:b,amount:y})
        if a==b && x.currency==y.currency)
        && original.operation_id < crate::account::carry::CARRY_OPERATION_BASE / 16
        && original.causation_id.is_none()
        && replacement.causation_id.is_none()
        && original.reservation.is_none()
        && replacement.reservation.is_none()
        && original.fees.is_empty()
        && replacement.fees.is_empty()
        && original.correlation_id == replacement.correlation_id
        && original.source_event_id == correction.source_event_id
        && correction.revision == replacement.revision
        && correction.economic_at >= original.economic_at
}
