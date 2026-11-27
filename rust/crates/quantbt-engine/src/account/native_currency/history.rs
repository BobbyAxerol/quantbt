//! Read-only integer-lot projection from the canonical committed journal.
//! No matching, cash/basis accounting, strategy or second financial owner.
use super::{transaction::FinancialAccountV1, types::*};
use quantbt_domain::ids::{AccountId, InstrumentId};
use std::collections::{BTreeMap, BTreeSet};

impl FinancialAccountV1 {
    /// Latest known canonical kind, without applying an operation or changing a book.
    pub(crate) fn effective_operation_kind_v1(&self, target: u64) -> Option<&FinancialOperationKindV1> {
        let mut kind = &self.applied.get(&target)?.kind;
        for operation in &self.history {
            if let FinancialOperationKindV1::Correction { target: id, replacement } = &operation.kind
                && *id == target {
                kind = &replacement.kind;
            }
        }
        Some(kind)
    }

    /// Read the canonical committed journal; no monetary operations are applied.
    pub(crate) fn has_position_settlement_v1(&self, account: AccountId, instrument: InstrumentId) -> bool {
        self.history.iter().any(|operation| matches!(operation.kind,
            FinancialOperationKindV1::PositionSettlement { account: a, instrument: i, .. }
                if (a, i) == (account, instrument)))
    }

    pub(crate) fn position_lots_before(
        &self,
        account: AccountId,
        instrument: InstrumentId,
        economic_at: i64,
        known_at: i64,
    ) -> FinancialResult<i64> {
        self.validate_position(account, instrument)?;
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if known_at < economic_at || self.last_available_at.is_some_and(|at| at > known_at) {
            return Err(FinancialErrorV1::InvalidInput(
                "position history knowledge frontier",
            ));
        }
        if self.history.len() != self.applied.len()
            || self
                .history
                .iter()
                .any(|op| self.applied.get(&op.operation_id) != Some(op))
            || self
                .history
                .iter()
                .map(|op| op.operation_id)
                .collect::<BTreeSet<_>>()
                .len()
                != self.history.len()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "incomplete canonical position history",
            ));
        }
        // Corrections known before sealing revise the original fill, not the
        // publication-time position. Later corrections cannot reach this query.
        let mut revisions = BTreeMap::new();
        for op in &self.history {
            if let FinancialOperationKindV1::Correction {
                target,
                replacement,
            } = &op.kind
            {
                revisions.insert(*target, replacement.as_ref());
            }
        }
        let mut lots = self
            .opening
            .positions
            .get(&(account, instrument))
            .map_or(0, |p| p.lots);
        let mut changes = Vec::new();
        for (sequence, original) in self.history.iter().enumerate() {
            if matches!(original.kind, FinancialOperationKindV1::PositionSettlement {
                account: a, instrument: i, close: true, ..
            } if (a, i) == (account, instrument))
                && (original.economic_at == economic_at
                    || (original.economic_at < economic_at
                        && original.available_at > original.economic_at))
            {
                // This journal does not encode settlement-vs-funding phase
                // order or a late expiry's entitlement rights. Do not guess.
                return Err(FinancialErrorV1::InvalidInput(
                    "unqualified settlement phase in funding history",
                ));
            }
            if original.economic_at >= economic_at {
                continue;
            }
            let fact = revisions
                .get(&original.operation_id)
                .copied()
                .unwrap_or(original);
            use FinancialOperationKindV1 as K;
            let change = match fact.kind {
                K::PositionFill {
                    account: a,
                    instrument: i,
                    lots,
                    ..
                } if (a, i) == (account, instrument) => Some(Some(lots)),
                K::PositionSettlement {
                    account: a,
                    instrument: i,
                    close: true,
                    ..
                } if (a, i) == (account, instrument) => Some(None),
                _ => None,
            };
            if let Some(change) = change {
                changes.push((original.economic_at, sequence, change));
            }
        }
        // Equal-time changes keep their committed ordering. Strict boundary
        // exclusion implements the existing funding-before-fill convention.
        changes.sort_by_key(|(at, sequence, _)| (*at, *sequence));
        for (_, _, change) in changes {
            lots = match change {
                Some(delta) => lots.checked_add(delta).ok_or(FinancialErrorV1::Overflow)?,
                None => 0,
            };
        }
        Ok(lots)
    }
}
