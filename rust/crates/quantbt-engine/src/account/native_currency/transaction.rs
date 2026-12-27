use std::collections::{BTreeMap, BTreeSet};
use std::sync::{
    Arc,
    atomic::{AtomicU64, Ordering},
};

use quantbt_domain::ids::{AccountId, InstrumentId};

use super::{exact_basis::CostBasisV1, types::*};

static NEXT_OWNER: AtomicU64 = AtomicU64::new(1);

type FinancialEffectsObserver<'a> =
    dyn FnMut(&FinancialOperationV1, super::FinancialEffectsV1) -> FinancialResult<()> + 'a;
mod checkpoint;
mod correction_lineage;
pub use correction_lineage::FinancialCorrectionLineageV1;
mod spent_identities;
pub use spent_identities::SpentIdentitiesV1;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialStateV1 {
    pub balances: BTreeMap<BalanceKeyV1, NativeBalanceV1>,
    pub positions: BTreeMap<PositionKeyV1, FinancialPositionV1>,
    pub reservations: BTreeMap<u64, FinancialReservationV1>,
    pub transfer_claims: BTreeMap<u64, FinancialTransferClaimV1>,
}

impl FinancialStateV1 {
    pub fn has_hedge_positions(&self) -> bool {
        self.positions
            .keys()
            .any(|(_, stored)| stored.0 >= POSITION_INSTRUMENT_LIMIT)
    }
}

#[derive(Debug, serde::Serialize, serde::Deserialize)]
pub struct FinancialAccountV1 {
    pub(crate) revised_audit: Option<Box<FinancialAccountV1>>,
    pub(crate) plan: SharedFinancialPlanV1,
    pub(crate) state: FinancialStateV1,
    pub(crate) opening: FinancialStateV1,
    pub(crate) history: Vec<FinancialOperationV1>,
    pub(crate) applied: BTreeMap<u64, FinancialOperationV1>,
    pub(crate) source_applied: BTreeMap<(u64, u32), u64>,
    completed_external_causes: BTreeSet<u64>,
    pub(crate) retention: FinancialRetentionV1,
    pub(crate) postings: Vec<NativePostingV1>,
    pub(crate) position_postings: Vec<PositionPostingV1>,
    pub(crate) flows: Vec<CapitalFlowV1>,
    pub(crate) discrepancies: Vec<FinancialDiscrepancyV1>,
    pub(crate) generation: u64,
    pub(crate) last_committed: Option<u64>,
    pub(crate) last_available_at: Option<i64>,
    pub(crate) poisoned: bool,
    pub(crate) posting_count: u64,
    pub(crate) original_nonzero_fill_count: Option<u64>,
    pub(crate) owner: u64,
    // Rebuilt from the sealed predecessor; never part of a checkpoint.
    #[serde(skip)]
    spent: Arc<SpentIdentitiesV1>,
    // Exact averages of open positions, derived from opening and history.
    #[serde(skip)]
    pub(super) bases: BTreeMap<PositionKeyV1, CostBasisV1>,
}

pub(crate) struct FinancialJournalV1 {
    // Transient, private V3 composition context. No checkpoint layout change.
    pub settlement_reprice_keys: BTreeSet<PositionKeyV1>,
    pub settlement_positions: Vec<(u64, FinancialPositionV1, Option<CostBasisV1>)>,
    pub restated_fill_positions: Vec<(FinancialOperationV1, FinancialPositionV1)>,
    pub restated_unfunded_spot_fills: Vec<u64>,
    pub revised_audit: Option<super::revised_audit::RevisedAuditStageV1>,
    pub balances: BTreeMap<BalanceKeyV1, NativeBalanceV1>,
    pub positions: BTreeMap<PositionKeyV1, FinancialPositionV1>,
    pub bases: BTreeMap<PositionKeyV1, Option<CostBasisV1>>,
    pub reservations: BTreeMap<u64, Option<FinancialReservationV1>>,
    pub transfer_claims: BTreeMap<u64, Option<FinancialTransferClaimV1>>,
    pub operations: Vec<FinancialOperationV1>,
    pub postings: Vec<NativePostingV1>,
    pub position_postings: Vec<PositionPostingV1>,
    pub flows: Vec<CapitalFlowV1>,
    pub discrepancies: Vec<FinancialDiscrepancyV1>,
    pub posting_count: u64,
    pub retention: FinancialRetentionV1,
    pub fault: FinancialFaultV1,
}

pub struct FinancialPreviewV1 {
    pub(super) owner: u64,
    pub(super) generation: u64,
    pub(super) journal: FinancialJournalV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct FinancialCommitV1 {
    pub applied_operations: usize,
    pub posting_count: u64,
    pub last_committed_operation: Option<u64>,
}

impl FinancialAccountV1 {
    pub fn new(
        plan: SharedFinancialPlanV1,
        opening: FinancialStateV1,
        retention: FinancialRetentionV1,
    ) -> FinancialResult<Self> {
        if plan.accounts.is_empty()
            || plan.currencies.is_empty()
            || plan.maximum_operations == 0
            || plan.currencies.len() > u16::MAX as usize
            || plan.instruments.len() > POSITION_INSTRUMENT_LIMIT as usize
            || plan.accounts.iter().copied().collect::<BTreeSet<_>>().len() != plan.accounts.len()
            || plan.currencies.iter().any(|c| c.principal_limit < 0)
        {
            return Err(FinancialErrorV1::InvalidInput("financial plan"));
        }
        for instrument in &plan.instruments {
            if instrument.settlement.0 as usize >= plan.currencies.len()
                || decimal_float(instrument.multiplier)? <= 0.0
                || (instrument.product == FinancialProductV1::Inverse
                    && instrument.price_domain
                        != quantbt_domain::quantity_contract::PriceDomain::Positive)
                || matches!(
                    instrument.price_domain,
                    quantbt_domain::quantity_contract::PriceDomain::Bounded
                )
            {
                return Err(FinancialErrorV1::InvalidInput("instrument definition"));
            }
        }
        let owner = NEXT_OWNER
            .try_update(Ordering::Relaxed, Ordering::Relaxed, |v| v.checked_add(1))
            .map_err(|_| FinancialErrorV1::Overflow)?;
        let mut account = Self {
            revised_audit: None,
            plan,
            state: opening.clone(),
            opening,
            history: Vec::new(),
            applied: BTreeMap::new(),
            source_applied: BTreeMap::new(),
            completed_external_causes: BTreeSet::new(),
            retention,
            postings: Vec::new(),
            position_postings: Vec::new(),
            flows: Vec::new(),
            discrepancies: Vec::new(),
            generation: 0,
            last_committed: None,
            last_available_at: None,
            poisoned: false,
            posting_count: 0,
            original_nonzero_fill_count: Some(0),
            owner,
            spent: Arc::default(),
            bases: BTreeMap::new(),
        };
        for (&key, balance) in &account.state.balances {
            account.validate_key(key)?;
            if [
                balance.reserved,
                balance.locked,
                balance.principal,
                balance.interest,
                balance.receivable,
                balance.payable,
            ]
            .iter()
            .any(|v| *v < 0)
            {
                return Err(FinancialErrorV1::InvalidInput("opening liability/custody"));
            }
            balance.net()?;
            for count in balance.fields() {
                account.plan.currencies[key.1.0 as usize]
                    .quantum
                    .amount(count)?;
            }
        }
        account.validate_position_book(&account.state)?;
        account.assert_reservations()?;
        account.assert_claims()?;
        account.bases = account.derived_bases()?;
        Ok(account)
    }

    pub(crate) fn position_cash_shortfall(
        &self,
        operations: &[FinancialOperationV1],
        key: BalanceKeyV1,
    ) -> FinancialResult<i64> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        self.validate_key(key)?;
        if self
            .state
            .balances
            .get(&key)
            .is_some_and(|balance| balance.available < 0)
        {
            return Err(FinancialErrorV1::InsufficientSpendable);
        }
        let mut journal =
            FinancialJournalV1::new(FinancialRetentionV1::Audit, FinancialFaultV1::None);
        self.extend_journal(
            &mut journal,
            operations,
            FinancialAdmissionV1::RecordedFact,
            None,
        )?;
        let lowest = journal
            .postings
            .iter()
            .filter(|posting| {
                (posting.account, posting.currency) == key
                    && posting.bucket == BalanceBucketV1::Available
            })
            .map(|posting| posting.after_count)
            .fold(0, i64::min);
        negate(lowest)
    }

    pub fn preview_batch(
        &self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
        fault: FinancialFaultV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        self.preview_batch_inner(operations, mode, fault, None)
    }

    /// Observe authoritative per-operation deltas in this same uncommitted
    /// journal. Failure drops the preview; nothing is published or posted.
    pub(crate) fn preview_batch_observed(
        &self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
        fault: FinancialFaultV1,
        observer: &mut FinancialEffectsObserver<'_>,
    ) -> FinancialResult<FinancialPreviewV1> {
        self.preview_batch_inner(operations, mode, fault, Some(observer))
    }

    fn preview_batch_inner(
        &self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
        fault: FinancialFaultV1,
        observer: Option<&mut FinancialEffectsObserver<'_>>,
    ) -> FinancialResult<FinancialPreviewV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        let mut journal = FinancialJournalV1::new(self.retention, fault);
        self.extend_journal(&mut journal, operations, mode, observer)?;
        Ok(FinancialPreviewV1 {
            owner: self.owner,
            generation: self.generation,
            journal,
        })
    }

    /// Preview an explicit group of actual corrections at one knowledge time.
    ///
    /// Members replace distinct committed roots and share a dedicated known
    /// cause. The revised ledger applies all replacements in economic order.
    /// The as-observed net postings belong to the last declared member.
    /// Any owned reservation adjustments are checked against that final book.
    pub fn preview_correction_group(
        &self,
        corrections: &[FinancialOperationV1],
        reservation_adjustments: &[FinancialOperationV1],
        fault: FinancialFaultV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        self.preview_correction_group_with_keys(
            corrections,
            reservation_adjustments,
            BTreeSet::new(),
            fault,
        )
    }

    pub(super) fn preview_correction_group_with_keys(
        &self,
        corrections: &[FinancialOperationV1],
        reservation_adjustments: &[FinancialOperationV1],
        settlement_reprice_keys: BTreeSet<PositionKeyV1>,
        fault: FinancialFaultV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        let Some(first) = corrections.first() else {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        };
        let cause = first
            .causation_id
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        let mut targets = BTreeSet::new();
        let invalid_correction = corrections.len() < 2
            || corrections.iter().any(|op| {
                let FinancialOperationKindV1::Correction {
                    target,
                    replacement,
                } = &op.kind
                else {
                    return true;
                };
                op.available_at != first.available_at
                    || op.causation_id != Some(cause)
                    || op.source_event_id != replacement.source_event_id
                    || op.economic_at != replacement.economic_at
                    || replacement.revision != op.revision
                    || !targets.insert(*target)
            });
        let invalid_adjustment = reservation_adjustments.iter().any(|op| {
            !matches!(
                op.kind,
                FinancialOperationKindV1::Reserve(_) | FinancialOperationKindV1::Release { .. }
            ) || op.causation_id != Some(cause)
                || op.economic_at != first.available_at
                || op.available_at != first.available_at
        });
        if invalid_correction || invalid_adjustment {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        if !self.applied.contains_key(&cause) && !self.completed_external_causes.contains(&cause) {
            return Err(FinancialErrorV1::InvalidInput("unknown cause"));
        }
        let mut journal = FinancialJournalV1::new(self.retention, fault);
        journal.settlement_reprice_keys = settlement_reprice_keys;
        let mut prior = self
            .history
            .iter()
            .filter(|op| op.causation_id == Some(cause))
            .peekable();
        if prior.peek().is_some() {
            if !prior.eq(corrections.iter().chain(reservation_adjustments)) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            Self::validate_fault_stage(fault)?;
        } else {
            let mut seen = BTreeSet::new();
            for operation in corrections {
                if !seen.insert(operation.operation_id)
                    || !self.preflight_operation(&journal, operation, self.last_available_at)?
                {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                journal.operations.push(operation.clone());
            }
            self.stage_correction_set(&mut journal, corrections, corrections.len())?;
            if fault == FinancialFaultV1::AfterPostings {
                return Err(FinancialErrorV1::InjectedPrecommit);
            }
            self.extend_journal(
                &mut journal,
                reservation_adjustments,
                FinancialAdmissionV1::ModelProposal,
                None,
            )?;
        }
        Ok(FinancialPreviewV1 {
            owner: self.owner,
            generation: self.generation,
            journal,
        })
    }

    pub(crate) fn probe_after_correction_group(
        &self,
        mut preview: FinancialPreviewV1,
        probe: FinancialOperationV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if preview.owner != self.owner || preview.generation != self.generation {
            return Err(FinancialErrorV1::StalePreview);
        }
        self.extend_journal(
            &mut preview.journal,
            &[probe],
            FinancialAdmissionV1::RecordedFact,
            None,
        )?;
        Ok(preview)
    }

    pub(super) fn extend_journal(
        &self,
        journal: &mut FinancialJournalV1,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
        mut observer: Option<&mut FinancialEffectsObserver<'_>>,
    ) -> FinancialResult<()> {
        let fault = journal.fault;
        let mut seen: BTreeSet<_> = journal
            .operations
            .iter()
            .map(|op| op.operation_id)
            .collect();
        let mut frontier = journal
            .operations
            .last()
            .map(|op| op.available_at)
            .or(self.last_available_at);
        for operation in operations {
            if !seen.insert(operation.operation_id) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            if !self.preflight_operation(journal, operation, frontier)? {
                continue;
            }
            let before = observer
                .as_ref()
                .map(|_| (journal.balances.clone(), journal.positions.clone()));
            self.stage_operation(journal, operation, mode)?;
            if fault == FinancialFaultV1::AfterPostings {
                return Err(FinancialErrorV1::InjectedPrecommit);
            }
            if let (Some(observe), Some((balances, positions))) = (observer.as_mut(), before) {
                observe(
                    operation,
                    self.staged_effects(&balances, &positions, journal),
                )?;
            }
            journal.operations.push(operation.clone());
            frontier = Some(operation.available_at);
        }
        Self::validate_fault_stage(fault)
    }

    fn preflight_operation(
        &self,
        journal: &FinancialJournalV1,
        operation: &FinancialOperationV1,
        frontier: Option<i64>,
    ) -> FinancialResult<bool> {
        if let Some(old) = self.applied.get(&operation.operation_id) {
            return if old == operation {
                Ok(false)
            } else {
                Err(FinancialErrorV1::DuplicateConflict)
            };
        }
        if self.spent_identity(operation) {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        let previous_source = self
            .source_applied
            .range((operation.source_event_id, 0)..=(operation.source_event_id, u32::MAX))
            .next_back();
        let linked_revision = matches!(&operation.kind, FinancialOperationKindV1::Correction { target, .. }
            if self.applied.get(target).is_some_and(|original| original.source_event_id == operation.source_event_id)
                && previous_source.is_some_and(|((_, revision), _)| operation.revision > *revision));
        if (previous_source.is_some() && !linked_revision)
            || journal
                .operations
                .iter()
                .any(|v| v.source_event_id == operation.source_event_id)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if self
            .history
            .len()
            .checked_add(journal.operations.len())
            .is_none_or(|n| n >= self.plan.maximum_operations)
        {
            return Err(FinancialErrorV1::Capacity);
        }
        if operation.available_at < operation.economic_at
            || frontier.is_some_and(|time| time > operation.available_at)
        {
            return Err(FinancialErrorV1::InvalidInput("operation knowledge order"));
        }
        if operation.causation_id.is_some_and(|id| {
            !self.applied.contains_key(&id)
                && !self.completed_external_causes.contains(&id)
                && !journal.operations.iter().any(|v| v.operation_id == id)
        }) {
            return Err(FinancialErrorV1::InvalidInput("unknown cause"));
        }
        if journal.fault == FinancialFaultV1::AfterValidate {
            return Err(FinancialErrorV1::InjectedPrecommit);
        }
        Ok(true)
    }

    fn validate_fault_stage(fault: FinancialFaultV1) -> FinancialResult<()> {
        if matches!(
            fault,
            FinancialFaultV1::AfterReserve | FinancialFaultV1::AfterRiskPreview
        ) {
            return Err(FinancialErrorV1::InvalidInput(
                "requested fault stage is not visited by this batch",
            ));
        }
        Ok(())
    }

    pub fn commit(
        &mut self,
        preview: FinancialPreviewV1,
        fault: FinancialFaultV1,
    ) -> FinancialResult<FinancialCommitV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if preview.owner != self.owner || preview.generation != self.generation {
            return Err(FinancialErrorV1::StalePreview);
        }
        if fault == FinancialFaultV1::BeforeCommit {
            return Err(FinancialErrorV1::InjectedPrecommit);
        }
        let mut journal = preview.journal;
        let applied_operations = journal.operations.len();
        let new_count = self
            .posting_count
            .checked_add(journal.posting_count)
            .ok_or(FinancialErrorV1::Overflow)?;
        let new_generation = self
            .generation
            .checked_add(u64::from(applied_operations > 0))
            .ok_or(FinancialErrorV1::Overflow)?;
        let original_nonzero_fill_count =
            count_original_nonzero_fills(self.original_nonzero_fill_count, &journal.operations);
        for (key, value) in journal.balances {
            self.state.balances.insert(key, value);
        }
        for (key, value) in journal.positions {
            self.state.positions.insert(key, value);
        }
        for (key, basis) in journal.bases {
            if let Some(basis) = basis {
                self.bases.insert(key, basis);
            } else {
                self.bases.remove(&key);
            }
        }
        for (key, value) in journal.reservations {
            if let Some(value) = value {
                self.state.reservations.insert(key, value);
            } else {
                self.state.reservations.remove(&key);
            }
        }
        for (id, value) in journal.transfer_claims {
            if let Some(value) = value {
                self.state.transfer_claims.insert(id, value);
            } else {
                self.state.transfer_claims.remove(&id);
            }
        }
        let staged = journal.revised_audit.take();
        let (mut revised, starts) = if let Some(staged) = staged {
            (Some(staged.account), staged.starts)
        } else {
            (self.revised_audit.take(), [0; 5])
        };
        if let Some(revised) = revised.as_mut() {
            revised.append_revised_facts(
                &self.state,
                &journal.operations[starts[0]..],
                &journal.postings[starts[1]..],
                &journal.position_postings[starts[2]..],
                &journal.flows[starts[3]..],
                &journal.discrepancies[starts[4]..],
            );
        }
        self.revised_audit = revised;
        for operation in journal.operations {
            self.last_committed = Some(operation.operation_id);
            self.last_available_at = Some(operation.available_at);
            self.applied
                .insert(operation.operation_id, operation.clone());
            self.source_applied.insert(
                (operation.source_event_id, operation.revision),
                operation.operation_id,
            );
            self.history.push(operation);
        }
        self.postings.extend(journal.postings);
        self.position_postings.extend(journal.position_postings);
        self.flows.extend(journal.flows);
        self.discrepancies.extend(journal.discrepancies);
        self.posting_count = new_count;
        self.generation = new_generation;
        self.original_nonzero_fill_count = original_nonzero_fill_count;
        if matches!(
            fault,
            FinancialFaultV1::AfterCommit | FinancialFaultV1::RequiredOutput
        ) {
            self.poisoned = true;
            return Err(FinancialErrorV1::CommittedOutputIncomplete);
        }
        Ok(FinancialCommitV1 {
            applied_operations,
            posting_count: self.posting_count,
            last_committed_operation: self.last_committed,
        })
    }

    pub fn apply(
        &mut self,
        operations: &[FinancialOperationV1],
        mode: FinancialAdmissionV1,
        fault: FinancialFaultV1,
    ) -> FinancialResult<FinancialCommitV1> {
        let preview = self.preview_batch(operations, mode, fault)?;
        self.commit(preview, fault)
    }
    pub fn state(&self) -> &FinancialStateV1 {
        &self.state
    }
    pub fn position(
        &self,
        account: AccountId,
        instrument: InstrumentId,
        side: PositionSideV1,
    ) -> FinancialResult<FinancialPositionV1> {
        self.validate_position_side(account, instrument, side)?;
        let key = position_key_v1(account, instrument, side)?;
        Ok(self.state.positions.get(&key).copied().unwrap_or_default())
    }
    pub fn has_hedge_positions(&self) -> bool {
        self.state.has_hedge_positions()
    }
    pub fn has_hedge_position(
        &self,
        account: AccountId,
        instrument: InstrumentId,
    ) -> FinancialResult<bool> {
        self.validate_position(account, instrument)?;
        let long = position_key_v1(account, instrument, PositionSideV1::Long)?;
        let short = position_key_v1(account, instrument, PositionSideV1::Short)?;
        Ok(self.state.positions.contains_key(&long) || self.state.positions.contains_key(&short))
    }
    pub(crate) fn complete_external_cause(&mut self, id: u64) {
        self.completed_external_causes.insert(id);
    }

    pub(crate) fn external_cause_completed_v3(&self, id: u64) -> bool {
        self.completed_external_causes.contains(&id)
    }
    /// In-process financial checkpoint only. A fresh owner prevents committing
    /// a preview from the original into the restored account (including ABA).
    pub fn fork_checkpoint(&self) -> FinancialResult<Self> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        let mut copy = Self::new(Arc::clone(&self.plan), self.opening.clone(), self.retention)?;
        copy.state = self.state.clone();
        copy.history = self.history.clone();
        copy.applied = self.applied.clone();
        copy.source_applied = self.source_applied.clone();
        copy.completed_external_causes = self.completed_external_causes.clone();
        copy.spent = Arc::clone(&self.spent);
        copy.postings = self.postings.clone();
        copy.position_postings = self.position_postings.clone();
        copy.flows = self.flows.clone();
        copy.discrepancies = self.discrepancies.clone();
        copy.generation = self.generation;
        copy.last_committed = self.last_committed;
        copy.last_available_at = self.last_available_at;
        copy.posting_count = self.posting_count;
        copy.original_nonzero_fill_count = self.original_nonzero_fill_count;
        copy.bases = if self
            .state
            .positions
            .iter()
            .all(|(key, row)| row.lots == 0 || self.bases.contains_key(key))
        {
            self.bases.clone()
        } else {
            copy.derived_bases()? // restored from a packet, which has none
        };
        copy.revised_audit = self
            .revised_audit
            .as_ref()
            .map(|value| value.fork_checkpoint().map(Box::new))
            .transpose()?;
        Ok(copy)
    }
    pub fn postings(&self) -> &[NativePostingV1] {
        &self.postings
    }
    pub fn position_postings(&self) -> &[PositionPostingV1] {
        &self.position_postings
    }
    pub fn flows(&self) -> &[CapitalFlowV1] {
        &self.flows
    }
    pub fn discrepancies(&self) -> &[FinancialDiscrepancyV1] {
        &self.discrepancies
    }
    pub const fn posting_count(&self) -> u64 {
        self.posting_count
    }
    /// Committed original nonzero fill rows, independent of audit retention.
    /// Corrections and retries add no fills. Overflow yields `None` until reset
    /// and never prevents financial mutation.
    pub const fn original_nonzero_fill_count(&self) -> Option<u64> {
        self.original_nonzero_fill_count
    }
    #[cfg(test)]
    pub(super) fn set_original_nonzero_fill_count_for_test(&mut self, count: Option<u64>) {
        self.original_nonzero_fill_count = count;
    }
    pub const fn poisoned(&self) -> bool {
        self.poisoned
    }
    pub const fn last_committed_operation(&self) -> Option<u64> {
        self.last_committed
    }
    pub fn operation_count(&self) -> usize {
        self.history.len()
    }
    pub fn liquidity(&self, key: BalanceKeyV1) -> FinancialResult<NativeLiquidityV1> {
        self.validate_key(key)?;
        let balance = self.state.balances.get(&key).copied().unwrap_or_default();
        Ok(NativeLiquidityV1 {
            available_balance: balance.available,
            spendable_count: balance.available.max(0),
            reserved_count: balance.reserved,
            locked_count: balance.locked,
            borrow_capacity_count: self.plan.currencies[key.1.0 as usize]
                .principal_limit
                .saturating_sub(balance.principal)
                .max(0),
            withdrawable_count: None,
            available_margin_count: None,
        })
    }
    pub fn reset(&mut self) -> FinancialResult<()> {
        *self = Self::new(Arc::clone(&self.plan), self.opening.clone(), self.retention)?;
        Ok(())
    }
    pub(crate) fn validate_key(&self, key: BalanceKeyV1) -> FinancialResult<()> {
        if !self.plan.accounts.contains(&key.0) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        if key.1.0 as usize >= self.plan.currencies.len() {
            return Err(FinancialErrorV1::UnknownCurrency);
        }
        Ok(())
    }
    pub(crate) fn validate_position(
        &self,
        account: AccountId,
        instrument: InstrumentId,
    ) -> FinancialResult<()> {
        if !self.plan.accounts.contains(&account) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        if instrument.0 as usize >= self.plan.instruments.len() {
            return Err(FinancialErrorV1::UnknownInstrument);
        }
        Ok(())
    }
    fn validate_position_side(
        &self,
        account: AccountId,
        instrument: InstrumentId,
        side: PositionSideV1,
    ) -> FinancialResult<()> {
        self.validate_position(account, instrument)?;
        if side != PositionSideV1::Net {
            let definition = &self.plan.instruments[instrument.0 as usize];
            if !matches!(
                definition.product,
                FinancialProductV1::Linear | FinancialProductV1::Inverse
            ) || definition.price_domain
                != quantbt_domain::quantity_contract::PriceDomain::Positive
            {
                return Err(FinancialErrorV1::InvalidInput("hedge position instrument"));
            }
        }
        Ok(())
    }
    pub(super) fn validate_position_book(&self, state: &FinancialStateV1) -> FinancialResult<()> {
        for (&key, position) in &state.positions {
            let (account, instrument, side) = split_position_key_v1(key)?;
            self.validate_position_side(account, instrument, side)?;
            let definition = &self.plan.instruments[instrument.0 as usize];
            if !position.average_entry.is_finite()
                || !fits_exact_position_lots(position.lots)
                || !side.accepts_lots(position.lots)
                || (position.lots == 0 && position.average_entry != 0.0)
                || (position.lots != 0 && !definition.accepts_price(position.average_entry))
            {
                return Err(FinancialErrorV1::InvalidInput("opening position"));
            }
            if side != PositionSideV1::Net && state.positions.contains_key(&(account, instrument)) {
                return Err(FinancialErrorV1::InvalidInput("mixed position modes"));
            }
        }
        Ok(())
    }
    pub(super) fn position_key_for_posting(
        &self,
        journal: &FinancialJournalV1,
        account: AccountId,
        instrument: InstrumentId,
        side: PositionSideV1,
    ) -> FinancialResult<PositionKeyV1> {
        self.validate_position_side(account, instrument, side)?;
        let present = |side| -> FinancialResult<bool> {
            let key = position_key_v1(account, instrument, side)?;
            Ok(journal.positions.contains_key(&key) || self.state.positions.contains_key(&key))
        };
        let mixed = match side {
            PositionSideV1::Net => {
                present(PositionSideV1::Long)? || present(PositionSideV1::Short)?
            }
            PositionSideV1::Long | PositionSideV1::Short => present(PositionSideV1::Net)?,
        };
        if mixed {
            return Err(FinancialErrorV1::InvalidInput("mixed position modes"));
        }
        position_key_v1(account, instrument, side)
    }
    pub fn assert_reservations(&self) -> FinancialResult<()> {
        let mut totals: BTreeMap<BalanceKeyV1, i64> = BTreeMap::new();
        for (&id, reservation) in &self.state.reservations {
            if id != reservation.id {
                return Err(FinancialErrorV1::InvalidReservation);
            }
            let mut unique = BTreeSet::new();
            for amount in &reservation.remaining {
                let key = (reservation.account, amount.currency);
                self.validate_key(key)?;
                if amount.count <= 0 || !unique.insert(amount.currency) {
                    return Err(FinancialErrorV1::InvalidReservation);
                }
                totals.insert(
                    key,
                    add(totals.get(&key).copied().unwrap_or(0), amount.count)?,
                );
            }
        }
        for (&key, balance) in &self.state.balances {
            if balance.reserved != totals.remove(&key).unwrap_or(0) {
                return Err(FinancialErrorV1::InvalidReservation);
            }
        }
        if totals.values().any(|v| *v != 0) {
            return Err(FinancialErrorV1::InvalidReservation);
        }
        Ok(())
    }
    pub fn assert_claims(&self) -> FinancialResult<()> {
        let mut totals: BTreeMap<BalanceKeyV1, i64> = BTreeMap::new();
        for (&id, claim) in &self.state.transfer_claims {
            self.validate_key((claim.from, claim.amount.currency))?;
            self.validate_key((claim.to, claim.amount.currency))?;
            if id != claim.claim_id || claim.from == claim.to || claim.amount.count <= 0 {
                return Err(FinancialErrorV1::InvalidInput("transfer claim"));
            }
            let key = (claim.from, claim.amount.currency);
            totals.insert(
                key,
                add(totals.get(&key).copied().unwrap_or(0), claim.amount.count)?,
            );
        }
        for (key, amount) in totals {
            if self
                .state
                .balances
                .get(&key)
                .copied()
                .unwrap_or_default()
                .receivable
                < amount
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "claim exceeds receivable custody",
                ));
            }
        }
        Ok(())
    }
}

fn count_original_nonzero_fills(
    count: Option<u64>,
    operations: &[FinancialOperationV1],
) -> Option<u64> {
    // Only top-level committed facts count, never correction replacement trees.
    operations
        .iter()
        .try_fold(count?, |count, operation| match &operation.kind {
            FinancialOperationKindV1::SpotFill { base_count, .. } if *base_count != 0 => {
                count.checked_add(1)
            }
            FinancialOperationKindV1::PositionFill { lots, .. }
            | FinancialOperationKindV1::PositionFillBySide { lots, .. }
                if *lots != 0 =>
            {
                count.checked_add(1)
            }
            _ => Some(count),
        })
}

impl FinancialJournalV1 {
    pub(super) fn new(retention: FinancialRetentionV1, fault: FinancialFaultV1) -> Self {
        Self {
            settlement_reprice_keys: BTreeSet::new(),
            settlement_positions: Vec::new(),
            restated_fill_positions: Vec::new(),
            restated_unfunded_spot_fills: Vec::new(),
            revised_audit: None,
            balances: BTreeMap::new(),
            positions: BTreeMap::new(),
            bases: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
            operations: Vec::new(),
            postings: Vec::new(),
            position_postings: Vec::new(),
            flows: Vec::new(),
            discrepancies: Vec::new(),
            posting_count: 0,
            retention,
            fault,
        }
    }
    pub(crate) fn hit(&self, point: FinancialFaultV1) -> FinancialResult<()> {
        if self.fault == point {
            Err(FinancialErrorV1::InjectedPrecommit)
        } else {
            Ok(())
        }
    }
    pub(crate) fn balance(
        &self,
        account: &FinancialAccountV1,
        key: BalanceKeyV1,
    ) -> NativeBalanceV1 {
        self.balances
            .get(&key)
            .or_else(|| account.state.balances.get(&key))
            .copied()
            .unwrap_or_default()
    }
    pub(crate) fn reservation(
        &self,
        account: &FinancialAccountV1,
        id: u64,
    ) -> Option<FinancialReservationV1> {
        self.reservations
            .get(&id)
            .cloned()
            .unwrap_or_else(|| account.state.reservations.get(&id).cloned())
    }
    pub(crate) fn claim(
        &self,
        account: &FinancialAccountV1,
        id: u64,
    ) -> Option<FinancialTransferClaimV1> {
        self.transfer_claims
            .get(&id)
            .cloned()
            .unwrap_or_else(|| account.state.transfer_claims.get(&id).cloned())
    }
    pub(crate) fn protected_claims(
        &self,
        account: &FinancialAccountV1,
        key: BalanceKeyV1,
    ) -> FinancialResult<i64> {
        let mut total = 0;
        for (&id, old) in &account.state.transfer_claims {
            if let Some(claim) = self
                .transfer_claims
                .get(&id)
                .map_or(Some(old), |value| value.as_ref())
                && (claim.from, claim.amount.currency) == key
            {
                total = add(total, claim.amount.count)?;
            }
        }
        for (&id, claim) in &self.transfer_claims {
            if !account.state.transfer_claims.contains_key(&id)
                && let Some(claim) = claim
                && (claim.from, claim.amount.currency) == key
            {
                total = add(total, claim.amount.count)?;
            }
        }
        Ok(total)
    }
    pub(crate) fn change(
        &mut self,
        account: &FinancialAccountV1,
        operation: &FinancialOperationV1,
        key: BalanceKeyV1,
        bucket: BalanceBucketV1,
        delta: i64,
    ) -> FinancialResult<()> {
        account.validate_key(key)?;
        if delta == 0 {
            return Ok(());
        }
        let mut balance = self.balance(account, key);
        let value = match bucket {
            BalanceBucketV1::Available => &mut balance.available,
            BalanceBucketV1::Reserved => &mut balance.reserved,
            BalanceBucketV1::Locked => &mut balance.locked,
            BalanceBucketV1::Principal => &mut balance.principal,
            BalanceBucketV1::Interest => &mut balance.interest,
            BalanceBucketV1::Receivable => &mut balance.receivable,
            BalanceBucketV1::Payable => &mut balance.payable,
        };
        let before = *value;
        *value = add(before, delta)?;
        if bucket != BalanceBucketV1::Available && *value < 0 {
            return Err(FinancialErrorV1::InsufficientLiability);
        }
        let after = *value;
        balance.net()?;
        self.balances.insert(key, balance);
        self.posting_count = self
            .posting_count
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        if self.retention == FinancialRetentionV1::Audit {
            self.postings.push(NativePostingV1 {
                operation_id: operation.operation_id,
                source_event_id: operation.source_event_id,
                economic_at: operation.economic_at,
                available_at: operation.available_at,
                definition_revision: operation.definition_revision,
                account: key.0,
                currency: key.1,
                bucket,
                before_count: before,
                after_count: after,
            });
        }
        Ok(())
    }
}
