//! Identities already posted by the predecessors of an imported owner.
//!
//! The successor's own journal starts empty. Without these rows a predecessor
//! fact delivered again would be booked as new money. Operation and source
//! numbers are two separate spaces and are never merged.
use super::*;
use crate::account::carry::CARRY_OPERATION_BASE;

/// Order owners number their own operations inside this range and may restart
/// it for each owner, so a repeated number there is not a repeated fact.
const OWNER_GENERATED: std::ops::Range<u64> = (1 << 61)..CARRY_OPERATION_BASE;

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct SpentIdentitiesV1 {
    operations: BTreeMap<u64, u64>,
    sources: BTreeMap<u64, u32>,
}

impl SpentIdentitiesV1 {
    /// Rows are (operation, source event, revision) of root postings.
    pub fn new(rows: impl IntoIterator<Item = (u64, u64, u32)>) -> Self {
        let mut spent = Self::default();
        for (operation, source, revision) in rows {
            if OWNER_GENERATED.contains(&operation) {
                continue;
            }
            spent.operations.insert(operation, source);
            let latest = spent.sources.entry(source).or_insert(revision);
            *latest = (*latest).max(revision);
        }
        spent
    }

    fn admits(&self, operation: &FinancialOperationV1) -> bool {
        if self.operations.contains_key(&operation.operation_id) {
            return false;
        }
        let Some(latest) = self.sources.get(&operation.source_event_id) else {
            return true;
        };
        // Same law as inside one owner: only a later linked correction of a
        // fact from this source may use the source again.
        matches!(&operation.kind, FinancialOperationKindV1::Correction { target, .. }
            if self.operations.get(target) == Some(&operation.source_event_id))
            && operation.revision > *latest
    }
}

impl FinancialAccountV1 {
    /// Bind the predecessors' spent identities. This is owner context, rebuilt
    /// from the sealed predecessor on every import and restore; the checkpoint
    /// layout does not change. A book that already posted one of them is refused.
    pub(crate) fn bind_spent_identities(
        &mut self,
        spent: Arc<SpentIdentitiesV1>,
    ) -> FinancialResult<()> {
        self.validate_spent_identities(&spent)?;
        self.spent = spent;
        Ok(())
    }

    pub(crate) fn validate_spent_identities(
        &self,
        spent: &SpentIdentitiesV1,
    ) -> FinancialResult<()> {
        if self.history.iter().any(|row| !spent.admits(row)) {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        Ok(())
    }

    pub(super) fn spent_identity(&self, operation: &FinancialOperationV1) -> bool {
        !self.spent.admits(operation)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fact(operation_id: u64, source_event_id: u64) -> FinancialOperationV1 {
        FinancialOperationV1 {
            operation_id,
            source_event_id,
            causation_id: None,
            correlation_id: 0,
            economic_at: 1,
            available_at: 1,
            definition_revision: 1,
            revision: 0,
            kind: FinancialOperationKindV1::Release { id: 1 },
            fees: vec![],
            reservation: None,
        }
    }

    fn correction(target: u64, source: u64, revision: u32) -> FinancialOperationV1 {
        let mut row = fact(90, source);
        row.revision = revision;
        row.kind = FinancialOperationKindV1::Correction {
            target,
            replacement: Box::new(fact(target, source)),
        };
        row
    }

    #[test]
    fn operation_and_source_numbers_are_two_spaces() {
        let spent = SpentIdentitiesV1::new([(32, 1032, 0), (40, 1040, 2)]);
        for (operation, source, admitted) in [
            (32, 2000, false),
            (50, 1032, false),
            (1032, 2000, true),
            (50, 32, true),
            (50, 2000, true),
        ] {
            assert_eq!(spent.admits(&fact(operation, source)), admitted);
        }
    }

    #[test]
    fn only_a_later_linked_correction_reuses_a_source() {
        let spent = SpentIdentitiesV1::new([(32, 1032, 0), (40, 1040, 0), (41, 1040, 2)]);
        for (target, source, revision, admitted) in [
            (32, 1032, 1, true),
            (32, 1032, 0, false),
            (40, 1040, 2, false),
            (40, 1040, 3, true),
            (32, 1040, 3, false),
            (99, 1032, 1, false),
        ] {
            assert_eq!(
                spent.admits(&correction(target, source, revision)),
                admitted
            );
        }
    }

    #[test]
    fn owner_generated_numbers_may_restart_but_event_numbers_may_not() {
        let generated = 1 << 61;
        let derived = CARRY_OPERATION_BASE + 7 * 16;
        let spent = SpentIdentitiesV1::new([(generated, generated, 0), (derived, derived, 0)]);
        assert!(spent.admits(&fact(generated, generated)));
        assert!(!spent.admits(&fact(derived, derived)));
    }
}
