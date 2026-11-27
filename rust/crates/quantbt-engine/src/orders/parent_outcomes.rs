//! Compact accepted-revision facts, independent of terminal reporting retention.

use super::ParentFillBasisV1;
use super::parent_fill_basis::BasisBitsV1;
use std::collections::HashMap;

const EVER_FILLED: u8 = 1;
const FULL_FILL_REACHED: u8 = 2;
const TERMINAL: u8 = 4;
const VALID_FLAGS: u8 = EVER_FILLED | FULL_FILL_REACHED | TERMINAL;
const MAX_TOTAL_RECORDS: usize = 10_000_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ParentOutcomeFactsV1 {
    pub primary_id: i64,
    pub ever_filled: bool,
    pub full_fill_reached: bool,
    pub terminal: bool,
}

/// An explicit full copy of committed facts and their latest alias bindings.
#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ParentOutcomeSnapshotV1 {
    max_records: usize,
    primary_ids: Vec<i64>,
    flags: Vec<u8>,
    aliases: HashMap<i64, usize>,
    fill_basis: Option<Vec<BasisBitsV1>>,
}

#[derive(Debug)]
enum UndoV1 {
    Flags { index: usize, previous: u8 },
    Alias { alias: i64, previous: Option<usize> },
    FillBasis { index: usize, previous: BasisBitsV1 },
}

/// Session-local history costs O(accepted revisions and distinct aliases).
/// Beginning a bar is O(1); rollback visits only that bar's changed facts.
#[derive(Debug)]
pub struct ParentOutcomeStoreV1 {
    max_records: usize,
    primary_ids: Vec<i64>,
    flags: Vec<u8>,
    aliases: HashMap<i64, usize>,
    fill_basis: Option<Vec<BasisBitsV1>>,
    transaction_start: Option<usize>,
    undo: Vec<UndoV1>,
}

impl ParentOutcomeStoreV1 {
    pub(crate) fn checkpoint_configuration(&self) -> (usize, bool) {
        (self.max_records, self.fill_basis.is_some())
    }

    /// The caller may tighten, but never relax, the session's total-order bound.
    #[must_use]
    pub fn new(max_records: usize) -> Self {
        Self {
            max_records,
            primary_ids: Vec::new(),
            flags: Vec::new(),
            aliases: HashMap::new(),
            fill_basis: None,
            transaction_start: None,
            undo: Vec::new(),
        }
    }

    pub fn set_fill_basis_capture(&mut self, enabled: bool) -> Result<(), String> {
        self.ensure_committed()?;
        if !self.primary_ids.is_empty() {
            return Err(
                "parent fill basis capture must be configured before accepted revisions".to_owned(),
            );
        }
        if enabled {
            self.fill_basis.get_or_insert_with(Vec::new);
        } else {
            self.fill_basis = None;
        }
        Ok(())
    }

    #[must_use]
    pub fn fill_basis_enabled(&self) -> bool {
        self.fill_basis.is_some()
    }

    #[must_use]
    pub fn fill_basis(&self, alias: i64) -> Option<ParentFillBasisV1> {
        let index = *self.aliases.get(&alias)?;
        self.fill_basis_for_revision(index)
    }

    /// Campaigns bind an accepted revision, not a subsequently rebound alias.
    #[must_use]
    pub fn fill_basis_for_revision(&self, index: usize) -> Option<ParentFillBasisV1> {
        Some(self.fill_basis.as_ref()?.get(index)?.view())
    }

    /// Append a fresh accepted revision, even when its primary ID was used before.
    /// A negative primary is preserved when a nonnegative alias makes it reachable.
    pub fn register(&mut self, primary_id: i64, aliases: &[i64]) -> Result<Option<usize>, String> {
        let binding_count = aliases
            .iter()
            .filter(|&&alias| alias >= 0)
            .count()
            .checked_add(usize::from(primary_id >= 0))
            .ok_or_else(|| "parent outcome alias count overflow".to_owned())?;
        if binding_count == 0 {
            return Ok(None);
        }
        let index = self.primary_ids.len();
        if index >= self.max_records || index >= MAX_TOTAL_RECORDS {
            return Err("parent outcome record limit exceeded".to_owned());
        }

        let missing_aliases = aliases
            .iter()
            .filter(|&&alias| alias >= 0 && !self.aliases.contains_key(&alias))
            .count()
            .checked_add(usize::from(
                primary_id >= 0 && !self.aliases.contains_key(&primary_id),
            ))
            .ok_or_else(|| "parent outcome alias count overflow".to_owned())?;

        // Reserve every growing owner before changing facts or alias bindings.
        self.primary_ids
            .try_reserve(1)
            .map_err(|_| "parent outcome primary-ID allocation failed".to_owned())?;
        self.flags
            .try_reserve(1)
            .map_err(|_| "parent outcome flag allocation failed".to_owned())?;
        if let Some(basis) = self.fill_basis.as_mut() {
            basis
                .try_reserve(1)
                .map_err(|_| "parent fill basis allocation failed".to_owned())?;
        }
        self.aliases
            .try_reserve(missing_aliases)
            .map_err(|_| "parent outcome alias allocation failed".to_owned())?;
        if self.transaction_start.is_some() {
            self.undo
                .try_reserve(binding_count)
                .map_err(|_| "parent outcome journal allocation failed".to_owned())?;
        }

        self.primary_ids.push(primary_id);
        self.flags.push(0);
        if let Some(basis) = self.fill_basis.as_mut() {
            basis.push(BasisBitsV1::default());
        }
        self.bind_alias(primary_id, index);
        for &alias in aliases {
            self.bind_alias(alias, index);
        }
        Ok(Some(index))
    }

    #[must_use]
    pub fn lookup(&self, alias: i64) -> Option<ParentOutcomeFactsV1> {
        let &index = self.aliases.get(&alias)?;
        let flags = self.flags[index];
        Some(ParentOutcomeFactsV1 {
            primary_id: self.primary_ids[index],
            ever_filled: flags & EVER_FILLED != 0,
            full_fill_reached: flags & FULL_FILL_REACHED != 0,
            terminal: flags & TERMINAL != 0,
        })
    }

    /// The caller supplies only positive actual fills and authoritative demand completion.
    /// A legacy terminal FILLED label alone must not set `full`.
    pub fn observe_fill(&mut self, index: Option<usize>, full: bool) -> Result<(), String> {
        if self.fill_basis.is_some() && index.is_some() {
            return Err(
                "captured parent basis requires actual quantity and execution price".to_owned(),
            );
        }
        self.add_flags(
            index,
            EVER_FILLED | if full { FULL_FILL_REACHED } else { 0 },
        )
    }

    /// Disabled capture preserves the original flag-only path and its allocation.
    pub fn observe_actual_fill(
        &mut self,
        index: Option<usize>,
        full: bool,
        quantity: f64,
        price: f64,
    ) -> Result<(), String> {
        let Some(bases) = self.fill_basis.as_ref() else {
            return self.observe_fill(index, full);
        };
        let Some(index) = index else {
            return Ok(());
        };
        let previous = *bases
            .get(index)
            .ok_or("invalid parent fill basis revision index")?;
        let next = previous.with_fill(quantity, price)?;
        if self.transaction_start.is_some() {
            self.undo
                .try_reserve(2)
                .map_err(|_| "parent fill basis journal allocation failed".to_owned())?;
        }
        self.add_flags(
            Some(index),
            EVER_FILLED | if full { FULL_FILL_REACHED } else { 0 },
        )?;
        if self.transaction_start.is_some() {
            self.undo.push(UndoV1::FillBasis { index, previous });
        }
        self.fill_basis.as_mut().expect("captured basis")[index] = next;
        Ok(())
    }

    pub fn mark_terminal(&mut self, index: Option<usize>) -> Result<(), String> {
        self.add_flags(index, TERMINAL)
    }

    pub fn begin(&mut self) -> Result<(), String> {
        self.ensure_committed()?;
        self.transaction_start = Some(self.primary_ids.len());
        Ok(())
    }

    /// Restore bar-start facts and bindings, keeping the same transaction open.
    pub fn retry(&mut self) -> Result<(), String> {
        let start = self
            .transaction_start
            .ok_or_else(|| "no active parent outcome transaction to retry".to_owned())?;
        while let Some(change) = self.undo.pop() {
            match change {
                UndoV1::Flags { index, previous } => self.flags[index] = previous,
                UndoV1::FillBasis { index, previous } => {
                    self.fill_basis
                        .as_mut()
                        .expect("basis capture immutable during transaction")[index] = previous;
                }
                UndoV1::Alias { alias, previous } => match previous {
                    // Rebinding never removes a key, so restoration cannot grow the map.
                    Some(index) => {
                        *self.aliases.get_mut(&alias).expect("journal alias exists") = index
                    }
                    None => {
                        self.aliases.remove(&alias);
                    }
                },
            }
        }
        self.primary_ids.truncate(start);
        self.flags.truncate(start);
        if let Some(basis) = self.fill_basis.as_mut() {
            basis.truncate(start);
        }
        Ok(())
    }

    pub fn commit(&mut self) -> Result<(), String> {
        if self.transaction_start.is_none() {
            return Err("no active parent outcome transaction to commit".to_owned());
        }
        self.undo.clear();
        self.transaction_start = None;
        Ok(())
    }

    pub fn abort(&mut self) -> Result<(), String> {
        self.retry()?;
        self.transaction_start = None;
        Ok(())
    }

    pub fn snapshot(&self) -> Result<ParentOutcomeSnapshotV1, String> {
        self.ensure_committed()?;
        ParentOutcomeSnapshotV1::copy_from(
            self.max_records,
            &self.primary_ids,
            &self.flags,
            &self.aliases,
            self.fill_basis.as_deref(),
        )
    }

    pub fn restore_snapshot(&mut self, snapshot: &ParentOutcomeSnapshotV1) -> Result<(), String> {
        self.ensure_committed()?;
        if snapshot.max_records != self.max_records {
            return Err("parent outcome snapshot record limit mismatch".to_owned());
        }
        if snapshot.fill_basis.is_some() != self.fill_basis.is_some() {
            return Err("parent fill basis snapshot capture profile mismatch".to_owned());
        }
        if snapshot.primary_ids.len() != snapshot.flags.len()
            || snapshot.primary_ids.len() > self.max_records
            || snapshot.primary_ids.len() > MAX_TOTAL_RECORDS
            || snapshot.flags.iter().any(|&flags| {
                flags & !VALID_FLAGS != 0
                    || (flags & FULL_FILL_REACHED != 0 && flags & EVER_FILLED == 0)
            })
            || snapshot
                .aliases
                .iter()
                .any(|(&alias, &index)| alias < 0 || index >= snapshot.primary_ids.len())
        {
            return Err("invalid parent outcome snapshot".to_owned());
        }
        if snapshot.fill_basis.as_ref().is_some_and(|basis| {
            basis.len() != snapshot.flags.len()
                || basis
                    .iter()
                    .zip(&snapshot.flags)
                    .any(|(basis, flags)| !basis.valid(flags & EVER_FILLED != 0))
        }) {
            return Err("invalid parent actual-fill basis snapshot".to_owned());
        }
        let copy = ParentOutcomeSnapshotV1::copy_from(
            snapshot.max_records,
            &snapshot.primary_ids,
            &snapshot.flags,
            &snapshot.aliases,
            snapshot.fill_basis.as_deref(),
        )?;
        self.primary_ids = copy.primary_ids;
        self.flags = copy.flags;
        self.aliases = copy.aliases;
        self.fill_basis = copy.fill_basis;
        self.undo.clear();
        Ok(())
    }

    /// Discard the entire session, including any tentative bar, retaining buffers.
    pub fn clear(&mut self) {
        self.primary_ids.clear();
        self.flags.clear();
        self.aliases.clear();
        if let Some(basis) = self.fill_basis.as_mut() {
            basis.clear();
        }
        self.undo.clear();
        self.transaction_start = None;
    }

    /// Maintenance only: preserve live facts and any active undo journal.
    pub fn release_excess_capacity(&mut self, max_capacity: usize) {
        if self.primary_ids.capacity() > max_capacity {
            self.primary_ids.shrink_to(max_capacity);
        }
        if self.flags.capacity() > max_capacity {
            self.flags.shrink_to(max_capacity);
        }
        if let Some(basis) = self.fill_basis.as_mut() {
            if basis.capacity() > max_capacity {
                basis.shrink_to(max_capacity);
            }
        }
        if self.aliases.capacity() > max_capacity {
            self.aliases.shrink_to(max_capacity);
        }
        if self.undo.capacity() > max_capacity {
            self.undo.shrink_to(max_capacity);
        }
    }

    #[must_use]
    pub fn record_count(&self) -> usize {
        self.primary_ids.len()
    }

    #[must_use]
    pub fn alias_count(&self) -> usize {
        self.aliases.len()
    }

    /// Largest retained capacity of compact records, including opt-in basis.
    #[must_use]
    pub fn record_capacity(&self) -> usize {
        self.primary_ids
            .capacity()
            .max(self.flags.capacity())
            .max(self.fill_basis.as_ref().map_or(0, Vec::capacity))
    }

    #[must_use]
    pub fn alias_capacity(&self) -> usize {
        self.aliases.capacity()
    }

    fn ensure_committed(&self) -> Result<(), String> {
        if self.transaction_start.is_some() {
            return Err("a parent outcome transaction is already active".to_owned());
        }
        Ok(())
    }

    fn bind_alias(&mut self, alias: i64, index: usize) {
        if alias < 0 {
            return;
        }
        let previous = self.aliases.insert(alias, index);
        if self.transaction_start.is_some() && previous != Some(index) {
            self.undo.push(UndoV1::Alias { alias, previous });
        }
    }

    fn add_flags(&mut self, index: Option<usize>, added: u8) -> Result<(), String> {
        let Some(index) = index else {
            return Ok(());
        };
        let previous = *self
            .flags
            .get(index)
            .ok_or_else(|| "invalid parent outcome revision index".to_owned())?;
        let next = previous | added;
        if next == previous {
            return Ok(());
        }
        if self.transaction_start.is_some() {
            self.undo
                .try_reserve(1)
                .map_err(|_| "parent outcome journal allocation failed".to_owned())?;
            self.undo.push(UndoV1::Flags { index, previous });
        }
        self.flags[index] = next;
        Ok(())
    }
}

impl ParentOutcomeSnapshotV1 {
    pub(crate) fn checkpoint_configuration(&self) -> (usize, bool) {
        (self.max_records, self.fill_basis.is_some())
    }

    fn copy_from(
        max_records: usize,
        primary_ids: &[i64],
        flags: &[u8],
        aliases: &HashMap<i64, usize>,
        fill_basis: Option<&[BasisBitsV1]>,
    ) -> Result<Self, String> {
        let mut copied_ids = Vec::new();
        let mut copied_flags = Vec::new();
        let mut copied_aliases = HashMap::new();
        copied_ids
            .try_reserve_exact(primary_ids.len())
            .map_err(|_| "parent outcome snapshot primary-ID allocation failed".to_owned())?;
        copied_flags
            .try_reserve_exact(flags.len())
            .map_err(|_| "parent outcome snapshot flag allocation failed".to_owned())?;
        copied_aliases
            .try_reserve(aliases.len())
            .map_err(|_| "parent outcome snapshot alias allocation failed".to_owned())?;
        copied_ids.extend_from_slice(primary_ids);
        copied_flags.extend_from_slice(flags);
        copied_aliases.extend(aliases.iter().map(|(&alias, &index)| (alias, index)));
        let copied_basis = fill_basis
            .map(|basis| {
                let mut copy = Vec::new();
                copy.try_reserve_exact(basis.len())
                    .map_err(|_| "parent fill basis snapshot allocation failed".to_owned())?;
                copy.extend_from_slice(basis);
                Ok::<_, String>(copy)
            })
            .transpose()?;
        Ok(Self {
            max_records,
            primary_ids: copied_ids,
            flags: copied_flags,
            aliases: copied_aliases,
            fill_basis: copied_basis,
        })
    }
}

#[cfg(test)]
#[path = "parent_outcomes_basis_tests.rs"]
mod basis_tests;

#[cfg(test)]
mod tests {
    use super::*;

    fn facts(
        primary_id: i64,
        ever_filled: bool,
        full: bool,
        terminal: bool,
    ) -> ParentOutcomeFactsV1 {
        ParentOutcomeFactsV1 {
            primary_id,
            ever_filled,
            full_fill_reached: full,
            terminal,
        }
    }

    #[test]
    fn new_revision_resets_facts_and_rebinds_only_supplied_aliases() {
        let mut store = ParentOutcomeStoreV1::new(8);
        let original = store.register(10, &[11, 12]).unwrap();
        store.observe_fill(original, true).unwrap();
        store.mark_terminal(original).unwrap();
        let replacement = store.register(20, &[10, 11, 11, -1]).unwrap();
        assert_ne!(original, replacement);
        for alias in [10, 11, 20] {
            assert_eq!(store.lookup(alias), Some(facts(20, false, false, false)));
        }
        assert_eq!(store.lookup(12), Some(facts(10, true, true, true)));
        assert_eq!(store.lookup(-1), None);
        assert_eq!(store.record_count(), 2);
        assert_eq!(store.alias_count(), 4);

        store.observe_fill(original, false).unwrap();
        assert_eq!(store.lookup(10), Some(facts(20, false, false, false)));
        store.observe_fill(replacement, false).unwrap();
        let same_id_revision = store.register(20, &[10, 11]).unwrap();
        assert_ne!(same_id_revision, replacement);
        assert_eq!(store.lookup(20), Some(facts(20, false, false, false)));
    }

    #[test]
    fn anonymous_revisions_need_a_nonnegative_alias_and_preserve_primary() {
        let mut store = ParentOutcomeStoreV1::new(4);
        assert_eq!(store.register(-1, &[-1, i64::MIN]).unwrap(), None);
        assert_eq!(store.record_count(), 0);
        assert_eq!(store.alias_count(), 0);
        let index = store.register(-7, &[0, 0, -1, 4]).unwrap();
        assert_eq!(index, Some(0));
        assert_eq!(store.lookup(0), Some(facts(-7, false, false, false)));
        assert_eq!(store.lookup(4), store.lookup(0));
        assert_eq!(store.lookup(-7), None);
        assert_eq!(store.alias_count(), 2);
        store.observe_fill(None, true).unwrap();
        store.mark_terminal(None).unwrap();
        assert_eq!(store.lookup(0), Some(facts(-7, false, false, false)));
    }

    #[test]
    fn clipped_terminal_fill_is_first_fill_not_full_demand() {
        let mut store = ParentOutcomeStoreV1::new(4);
        let clipped = store.register(1, &[]).unwrap();
        store.observe_fill(clipped, false).unwrap();
        store.mark_terminal(clipped).unwrap();
        assert_eq!(store.lookup(1), Some(facts(1, true, false, true)));

        let unfilled = store.register(2, &[]).unwrap();
        store.mark_terminal(unfilled).unwrap();
        assert_eq!(store.lookup(2), Some(facts(2, false, false, true)));

        let completed = store.register(3, &[]).unwrap();
        store.observe_fill(completed, true).unwrap();
        store.observe_fill(completed, false).unwrap();
        assert_eq!(store.lookup(3), Some(facts(3, true, true, false)));
    }

    #[test]
    fn retry_twice_then_commit_restores_bar_start_not_previous_attempt() {
        let mut store = ParentOutcomeStoreV1::new(8);
        let old = store.register(1, &[2]).unwrap();
        store.observe_fill(old, false).unwrap();
        let before = store.snapshot().unwrap();
        store.begin().unwrap();
        assert!(store.undo.is_empty());
        for _ in 0..2 {
            store.observe_fill(old, true).unwrap();
            store.mark_terminal(old).unwrap();
            let replacement = store.register(3, &[1, 2, 3, 3]).unwrap();
            store.observe_fill(replacement, true).unwrap();
            store.mark_terminal(replacement).unwrap();
            let latest = store.register(4, &[1, 2, 3]).unwrap();
            store.observe_fill(latest, false).unwrap();
            store.retry().unwrap();
            assert_eq!(store.primary_ids, before.primary_ids);
            assert_eq!(store.flags, before.flags);
            assert_eq!(store.aliases, before.aliases);
            assert!(store.undo.is_empty());
            assert!(store.snapshot().is_err());
        }
        let chosen = store.register(5, &[1, 2]).unwrap();
        store.observe_fill(chosen, false).unwrap();
        store.commit().unwrap();
        assert_eq!(store.lookup(1), Some(facts(5, true, false, false)));
        assert_eq!(store.lookup(2), store.lookup(5));
        assert_eq!(store.lookup(3), None);
        assert_eq!(store.lookup(4), None);
        assert_eq!(store.record_count(), 2);
        assert_eq!(store.flags[old.unwrap()], EVER_FILLED);
        assert!(store.snapshot().is_ok());
        assert!(store.abort().is_err());
    }

    #[test]
    fn abort_restores_prior_facts_and_aliases_then_closes_transaction() {
        let mut store = ParentOutcomeStoreV1::new(8);
        let old = store.register(10, &[11]).unwrap();
        let before = store.snapshot().unwrap();
        store.begin().unwrap();
        store.observe_fill(old, true).unwrap();
        store.mark_terminal(old).unwrap();
        store.register(20, &[10, 11]).unwrap();
        store.release_excess_capacity(0);
        store.abort().unwrap();
        assert_eq!(store.snapshot().unwrap(), before);
        assert!(store.retry().is_err());
        store.begin().unwrap();
        store.retry().unwrap();
        store.retry().unwrap();
        store.commit().unwrap();
        assert_eq!(store.snapshot().unwrap(), before);
    }

    #[test]
    fn invalid_indexes_and_transaction_transitions_are_explicit_errors() {
        let mut store = ParentOutcomeStoreV1::new(2);
        assert!(store.observe_fill(Some(0), false).is_err());
        assert!(store.mark_terminal(Some(usize::MAX)).is_err());
        assert!(store.retry().is_err());
        assert!(store.commit().is_err());
        assert!(store.abort().is_err());
        let index = store.register(1, &[]).unwrap();
        let before = store.snapshot().unwrap();
        store.begin().unwrap();
        assert!(store.begin().is_err());
        assert!(store.snapshot().is_err());
        assert!(store.restore_snapshot(&before).is_err());
        assert!(store.observe_fill(Some(1), true).is_err());
        assert!(store.mark_terminal(Some(usize::MAX)).is_err());
        store.observe_fill(index, false).unwrap();
        store.abort().unwrap();
        assert_eq!(store.snapshot().unwrap(), before);
    }

    #[test]
    fn checkpoint_is_independent_and_requires_matching_record_limit() {
        let mut store = ParentOutcomeStoreV1::new(8);
        let first = store.register(1, &[2]).unwrap();
        store.observe_fill(first, true).unwrap();
        store.mark_terminal(first).unwrap();
        store.register(3, &[1, 2]).unwrap();
        let checkpoint = store.snapshot().unwrap();
        store.register(4, &[1, 2, 3]).unwrap();
        store.clear();
        store.restore_snapshot(&checkpoint).unwrap();
        assert_eq!(store.snapshot().unwrap(), checkpoint);
        assert_eq!(store.lookup(1), Some(facts(3, false, false, false)));
        assert_eq!(store.flags[first.unwrap()], VALID_FLAGS);
        let next = store.register(5, &[1, 2, 3]).unwrap();
        store.observe_fill(next, true).unwrap();
        assert_eq!(checkpoint.flags, vec![VALID_FLAGS, 0]);
        assert_eq!(checkpoint.aliases.get(&1), Some(&1));

        let mut incompatible = ParentOutcomeStoreV1::new(9);
        incompatible.register(100, &[]).unwrap();
        let before = incompatible.snapshot().unwrap();
        assert!(incompatible.restore_snapshot(&checkpoint).is_err());
        assert_eq!(incompatible.snapshot().unwrap(), before);
    }

    #[test]
    fn malformed_checkpoint_is_rejected_without_mutation() {
        let mut store = ParentOutcomeStoreV1::new(2);
        store.register(1, &[]).unwrap();
        let before = store.snapshot().unwrap();
        let mut invalid = before.clone();
        invalid.aliases.insert(2, 1);
        assert!(store.restore_snapshot(&invalid).is_err());
        invalid = before.clone();
        invalid.flags[0] = FULL_FILL_REACHED;
        assert!(store.restore_snapshot(&invalid).is_err());
        invalid.flags[0] = 8;
        assert!(store.restore_snapshot(&invalid).is_err());
        invalid = before.clone();
        invalid.flags.clear();
        assert!(store.restore_snapshot(&invalid).is_err());
        invalid = before.clone();
        invalid.aliases.insert(-1, 0);
        assert!(store.restore_snapshot(&invalid).is_err());
        assert_eq!(store.snapshot().unwrap(), before);
    }

    #[test]
    fn reset_discards_open_transaction_and_maintenance_releases_empty_capacity() {
        let mut store = ParentOutcomeStoreV1::new(128);
        for id in 0..64 {
            store.register(id, &[id + 1000]).unwrap();
        }
        let record_capacity = store.record_capacity();
        let alias_capacity = store.alias_capacity();
        assert!(record_capacity >= 64);
        assert!(alias_capacity >= 128);
        store.release_excess_capacity(0);
        assert_eq!(store.record_count(), 64);
        assert_eq!(store.alias_count(), 128);
        assert_eq!(store.lookup(1001), Some(facts(1, false, false, false)));

        store.begin().unwrap();
        let tentative = store.register(64, &[1000]).unwrap();
        store.observe_fill(tentative, true).unwrap();
        store.clear();
        assert_eq!(store.record_count(), 0);
        assert_eq!(store.alias_count(), 0);
        assert_eq!(store.lookup(1000), None);
        assert!(store.undo.is_empty());
        assert!(store.retry().is_err());
        assert!(store.observe_fill(tentative, false).is_err());
        assert!(store.snapshot().is_ok());
        store.release_excess_capacity(0);
        assert_eq!(store.record_capacity(), 0);
        assert_eq!(store.alias_capacity(), 0);
        assert_eq!(store.undo.capacity(), 0);
        assert_eq!(store.register(7, &[]).unwrap(), Some(0));
        assert_eq!(store.lookup(7), Some(facts(7, false, false, false)));
    }

    #[test]
    fn revision_budget_rejects_atomically_and_rollback_returns_tentative_credit() {
        let mut disabled = ParentOutcomeStoreV1::new(0);
        assert_eq!(disabled.register(-1, &[]).unwrap(), None);
        assert!(disabled.register(0, &[]).is_err());
        assert_eq!(disabled.record_capacity(), 0);
        assert_eq!(disabled.alias_capacity(), 0);

        let mut store = ParentOutcomeStoreV1::new(2);
        let first = store.register(1, &[]).unwrap();
        store.observe_fill(first, true).unwrap();
        store.begin().unwrap();
        store.register(2, &[1]).unwrap();
        let tentative_aliases = store.aliases.clone();
        let journal_len = store.undo.len();
        assert!(store.register(3, &[1, 4]).is_err());
        assert_eq!(store.aliases, tentative_aliases);
        assert_eq!(store.undo.len(), journal_len);
        assert_eq!(store.lookup(4), None);
        store.retry().unwrap();
        store.register(3, &[1]).unwrap();
        store.commit().unwrap();
        let committed = store.snapshot().unwrap();
        assert!(store.register(1, &[4]).is_err());
        assert_eq!(store.snapshot().unwrap(), committed);
    }

    #[test]
    fn bar_journal_contains_only_current_bar_changes_not_historical_facts() {
        let mut store = ParentOutcomeStoreV1::new(256);
        for id in 0..128 {
            store.register(id, &[]).unwrap();
        }
        let record_capacity = store.record_capacity();
        let alias_capacity = store.alias_capacity();
        store.begin().unwrap();
        assert_eq!(store.undo.capacity(), 0);
        store.observe_fill(Some(100), false).unwrap();
        store.observe_fill(Some(100), false).unwrap();
        assert_eq!(store.undo.len(), 1);
        store.mark_terminal(Some(100)).unwrap();
        assert_eq!(store.undo.len(), 2);
        store.retry().unwrap();
        assert_eq!(store.record_capacity(), record_capacity);
        assert_eq!(store.alias_capacity(), alias_capacity);
        assert_eq!(store.lookup(100), Some(facts(100, false, false, false)));
        store.abort().unwrap();
    }

    #[test]
    fn aliases_and_snapshots_preserve_exact_i64_ids_above_float_precision() {
        let id = (1_i64 << 53) + 1;
        let alias = id + 1;
        let mut store = ParentOutcomeStoreV1::new(8);
        let original = store.register(id, &[alias, i64::MAX]).unwrap();
        store.observe_fill(original, true).unwrap();
        let before = store.snapshot().unwrap();
        store.begin().unwrap();
        store.register(id + 2, &[id, alias]).unwrap();
        store.retry().unwrap();
        store.abort().unwrap();
        assert_eq!(store.lookup(id), Some(facts(id, true, true, false)));
        assert_eq!(store.lookup(alias), store.lookup(id));
        assert_eq!(store.lookup(i64::MAX), store.lookup(id));
        let replacement = store.register(alias, &[id]).unwrap();
        store.observe_fill(replacement, false).unwrap();
        assert_eq!(store.lookup(id), Some(facts(alias, true, false, false)));
        assert_eq!(store.lookup(i64::MAX), Some(facts(id, true, true, false)));
        store.restore_snapshot(&before).unwrap();
        assert_eq!(store.snapshot().unwrap(), before);
        assert_eq!(store.lookup(id), Some(facts(id, true, true, false)));
    }
}
