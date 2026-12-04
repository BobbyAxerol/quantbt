//! Immutable source-creator predicates; live order eligibility stays in the engine.

use std::collections::{BTreeMap, BTreeSet};

use crate::{CommandAction, DomainError, OrderCommandV5};

pub const CANCEL_CREATOR_SCOPE_SCHEMA_V1: &str = "quantbt.native_event.cancel_creator_scope.v1";
pub const CANCEL_CREATOR_SCOPE_MAX_RELATIONS_V1: usize = 1_000_000;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CancelCreatorScopeV1 {
    command_indices: Box<[i64]>,
    offsets: Box<[i64]>,
    creator_indices: Box<[i64]>,
}

impl CancelCreatorScopeV1 {
    pub fn new(
        command_indices: Vec<i64>,
        offsets: Vec<i64>,
        creator_indices: Vec<i64>,
    ) -> Result<Self, DomainError> {
        let invalid = || DomainError::InvalidShape("invalid cancel creator scope CSR");
        if command_indices.is_empty()
            || command_indices.len() > CANCEL_CREATOR_SCOPE_MAX_RELATIONS_V1
            || creator_indices.len() > CANCEL_CREATOR_SCOPE_MAX_RELATIONS_V1
            || offsets.len() != command_indices.len() + 1
            || offsets.first() != Some(&0)
            || offsets.last().copied() != i64::try_from(creator_indices.len()).ok()
            || command_indices
                .iter()
                .any(|value| u32::try_from(*value).is_err())
            || creator_indices
                .iter()
                .any(|value| u32::try_from(*value).is_err())
            || command_indices.windows(2).any(|pair| pair[0] >= pair[1])
            || offsets
                .windows(2)
                .any(|pair| pair[0] < 0 || pair[0] > pair[1])
        {
            return Err(invalid());
        }
        for pair in offsets.windows(2) {
            let start = usize::try_from(pair[0]).map_err(|_| invalid())?;
            let end = usize::try_from(pair[1]).map_err(|_| invalid())?;
            if end > creator_indices.len()
                || creator_indices[start..end]
                    .windows(2)
                    .any(|ids| ids[0] >= ids[1])
            {
                return Err(invalid());
            }
        }
        Ok(Self {
            command_indices: command_indices.into_boxed_slice(),
            offsets: offsets.into_boxed_slice(),
            creator_indices: creator_indices.into_boxed_slice(),
        })
    }

    #[must_use]
    pub fn command_indices(&self) -> &[i64] {
        &self.command_indices
    }

    #[must_use]
    pub fn offsets(&self) -> &[i64] {
        &self.offsets
    }

    #[must_use]
    pub fn creator_indices(&self) -> &[i64] {
        &self.creator_indices
    }

    #[must_use]
    pub fn creators_for(&self, command_index: i64) -> Option<&[i64]> {
        let index = self.command_indices.binary_search(&command_index).ok()?;
        Some(&self.creator_indices[self.offsets[index] as usize..self.offsets[index + 1] as usize])
    }

    #[must_use]
    pub fn allows(&self, command_index: i64, creator_index: i64) -> bool {
        self.creators_for(command_index)
            .is_none_or(|creators| creators.binary_search(&creator_index).is_ok())
    }

    /// Validate a complete immutable tape before a session/account exists.
    pub fn validate_tape<'a>(
        &self,
        commands: impl IntoIterator<Item = &'a OrderCommandV5>,
    ) -> Result<(), DomainError> {
        let mut actions = BTreeMap::new();
        let mut creators = BTreeSet::new();
        for command in commands {
            let index = i64::from(command.command_index);
            if actions.insert(index, command.action).is_some() {
                return Err(DomainError::InvalidShape(
                    "scoped command source indices must be unique",
                ));
            }
            if matches!(
                command.action,
                CommandAction::Place | CommandAction::Replace
            ) {
                creators.insert(index);
            }
        }
        if self
            .command_indices
            .iter()
            .any(|index| actions.get(index) != Some(&CommandAction::CancelAll))
            || self
                .creator_indices
                .iter()
                .any(|index| !creators.contains(index))
        {
            return Err(DomainError::InvalidShape(
                "scope must name CANCEL_ALL and source creators in its tape",
            ));
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_relation_row_matches_none_unlisted_command_remains_unrestricted() {
        let scope = CancelCreatorScopeV1::new(vec![4, 9], vec![0, 0, 2], vec![1, 7]).unwrap();
        assert!(!scope.allows(4, 1));
        assert!(scope.allows(9, 1));
        assert!(scope.allows(9, 7));
        assert!(!scope.allows(9, 2));
        assert!(scope.allows(8, 2));
    }

    #[test]
    fn invalid_bounds_offsets_duplicates_and_nonmonotonic_rows_reject() {
        for (commands, offsets, creators) in [
            (vec![], vec![0], vec![]),
            (vec![-1], vec![0, 0], vec![]),
            (vec![i64::MAX], vec![0, 0], vec![]),
            (vec![1], vec![0, 1], vec![-1]),
            (vec![1], vec![0, 1], vec![i64::MAX]),
            (vec![1, 1], vec![0, 0, 0], vec![]),
            (vec![2, 1], vec![0, 0, 0], vec![]),
            (vec![1], vec![1, 1], vec![2]),
            (vec![1], vec![0, 2], vec![2]),
            (vec![1, 2], vec![0, 2, 1], vec![2]),
            (vec![1], vec![0, 2], vec![2, 2]),
            (vec![1], vec![0, 2], vec![3, 2]),
        ] {
            assert!(CancelCreatorScopeV1::new(commands, offsets, creators).is_err());
        }
    }

    #[test]
    fn wide_unsigned_domain_and_clones_preserve_exact_source_identity() {
        let scope =
            CancelCreatorScopeV1::new(vec![i64::from(u32::MAX)], vec![0, 1], vec![0]).unwrap();
        let clone = scope.clone();
        assert_eq!(scope, clone);
        assert!(clone.allows(i64::from(u32::MAX), 0));
        assert!(!clone.allows(i64::from(u32::MAX), 1));
    }
}
