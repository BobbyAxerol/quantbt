//! Read-only integer-lot projection from the canonical committed journal.
//! No matching, cash/basis accounting, strategy or second financial owner.
use super::{transaction::FinancialAccountV1, types::*};
use quantbt_domain::ids::{AccountId, InstrumentId};
use std::collections::{BTreeMap, BTreeSet};

type FundingPositionPrefix<'a> = &'a dyn Fn(&FinancialOperationV1) -> FinancialResult<bool>;

/// An audited lot journal through a detached owner's inclusive close.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(crate) struct FundingPositionHistoryV1 {
    pub(crate) opening_at: i64,
    pub(crate) observed_at: i64,
    opening: BTreeMap<PositionKeyV1, i64>,
    terminal: BTreeMap<PositionKeyV1, i64>,
    operations: Vec<FinancialOperationV1>,
}

fn position_fact(operation: &FinancialOperationV1) -> bool {
    use FinancialOperationKindV1 as Kind;
    match &operation.kind {
        Kind::PositionFill { .. }
        | Kind::PositionFillBySide { .. }
        | Kind::PositionSettlement { close: true, .. } => true,
        Kind::Correction { replacement, .. } => replacement.kind.position_fill().is_some(),
        _ => false,
    }
}

fn nonzero_lots(state: &super::FinancialStateV1) -> BTreeMap<PositionKeyV1, i64> {
    state
        .positions
        .iter()
        .filter_map(|(key, row)| (row.lots != 0).then_some((*key, row.lots)))
        .collect()
}

impl FundingPositionHistoryV1 {
    pub(crate) fn capture(
        account: &FinancialAccountV1,
        prior: Option<&Self>,
        opening_at: i64,
        observed_at: i64,
        budget: usize,
    ) -> Option<Self> {
        if account.retention != FinancialRetentionV1::Audit
            || account.poisoned
            || !account.complete_position_journal()
            || account.last_available_at.is_some_and(|at| at > observed_at)
            || prior.is_some_and(|row| row.observed_at != opening_at || !row.matches(account))
        {
            return None;
        }
        let inherited = prior.map_or(&[][..], |row| row.operations.as_slice());
        let operations: Vec<_> = inherited
            .iter()
            .chain(account.history.iter().filter(|row| position_fact(row)))
            .take(budget.saturating_add(1))
            .cloned()
            .collect();
        let history = Self {
            opening_at: prior.map_or(opening_at, |row| row.opening_at),
            observed_at,
            opening: prior
                .map_or_else(|| nonzero_lots(&account.opening), |row| row.opening.clone()),
            terminal: nonzero_lots(&account.state),
            operations,
        };
        (history.rows() <= budget && history.valid()).then_some(history)
    }

    pub(crate) fn rows(&self) -> usize {
        self.opening.len() + self.terminal.len() + self.operations.len()
    }

    pub(crate) fn valid(&self) -> bool {
        let mut roots = BTreeMap::new();
        let mut ids = BTreeSet::new();
        self.opening_at <= self.observed_at
            && self
                .operations
                .windows(2)
                .all(|pair| pair[0].available_at <= pair[1].available_at)
            && self.operations.iter().all(|row| {
                use FinancialOperationKindV1 as Kind;
                if row.available_at > self.observed_at || !ids.insert(row.operation_id) {
                    return false;
                }
                if let Some((account, instrument, side, _, _)) = row.kind.position_fill() {
                    if matches!(row.kind, Kind::PositionFillBySide { .. })
                        && side == PositionSideV1::Net
                    {
                        return false;
                    }
                    roots.insert(
                        row.operation_id,
                        (account, instrument, side, row.economic_at),
                    );
                    return row.economic_at >= self.opening_at;
                }
                match &row.kind {
                    Kind::PositionSettlement { close: true, .. } => {
                        row.economic_at >= self.opening_at
                    }
                    Kind::Correction {
                        target,
                        replacement,
                    } => replacement.kind.position_fill().is_some_and(
                        |(account, instrument, side, _, _)| {
                            roots.get(target)
                                == Some(&(account, instrument, side, replacement.economic_at))
                        },
                    ),
                    _ => false,
                }
            })
    }

    pub(crate) fn matches(&self, account: &FinancialAccountV1) -> bool {
        self.terminal == nonzero_lots(&account.opening)
            && self.opening.iter().all(|(&key, &lots)| {
                split_position_key_v1(key).is_ok_and(|(physical, instrument, side)| {
                    account.validate_position(physical, instrument).is_ok()
                        && side.accepts_lots(lots)
                        && fits_exact_position_lots(lots)
                })
            })
    }
}

impl FinancialAccountV1 {
    /// Latest known canonical kind, without applying an operation or changing a book.
    pub(crate) fn effective_operation_kind_v1(
        &self,
        target: u64,
    ) -> Option<&FinancialOperationKindV1> {
        let mut kind = &self.applied.get(&target)?.kind;
        for operation in &self.history {
            if let FinancialOperationKindV1::Correction {
                target: id,
                replacement,
            } = &operation.kind
                && *id == target
            {
                kind = &replacement.kind;
            }
        }
        Some(kind)
    }

    /// Read the canonical committed journal; no monetary operations are applied.
    pub(crate) fn has_position_settlement_v1(
        &self,
        account: AccountId,
        instrument: InstrumentId,
    ) -> bool {
        self.history.iter().any(|operation| {
            matches!(operation.kind,
            FinancialOperationKindV1::PositionSettlement { account: a, instrument: i, .. }
                if (a, i) == (account, instrument))
        })
    }

    #[cfg(test)]
    pub(crate) fn position_lots_before(
        &self,
        account: AccountId,
        instrument: InstrumentId,
        economic_at: i64,
        known_at: i64,
    ) -> FinancialResult<i64> {
        self.position_lots_before_with_history(account, instrument, economic_at, known_at, None)
    }

    fn complete_position_journal(&self) -> bool {
        self.history.len() == self.applied.len()
            && self
                .history
                .iter()
                .all(|op| self.applied.get(&op.operation_id) == Some(op))
            && self
                .history
                .iter()
                .map(|op| op.operation_id)
                .collect::<BTreeSet<_>>()
                .len()
                == self.history.len()
    }

    pub(crate) fn position_lots_before_with_history(
        &self,
        account: AccountId,
        instrument: InstrumentId,
        economic_at: i64,
        known_at: i64,
        prefix: Option<&FundingPositionHistoryV1>,
    ) -> FinancialResult<i64> {
        self.position_lots_before_by_side_with_history(
            account,
            instrument,
            PositionSideV1::Net,
            economic_at,
            known_at,
            prefix,
        )
    }

    pub(crate) fn position_lots_before_by_side_with_history(
        &self,
        account: AccountId,
        instrument: InstrumentId,
        side: PositionSideV1,
        economic_at: i64,
        known_at: i64,
        prefix: Option<&FundingPositionHistoryV1>,
    ) -> FinancialResult<i64> {
        self.position_lots_at_funding_fixing(
            (account, instrument, side),
            (economic_at, known_at),
            prefix,
            None,
        )
    }

    /// The carry clock can qualify an inclusive causal prefix at the fixing.
    pub(crate) fn position_lots_at_funding_fixing(
        &self,
        (account, instrument, side): (AccountId, InstrumentId, PositionSideV1),
        (economic_at, known_at): (i64, i64),
        prefix: Option<&FundingPositionHistoryV1>,
        in_causal_prefix: Option<FundingPositionPrefix<'_>>,
    ) -> FinancialResult<i64> {
        self.validate_position(account, instrument)?;
        let mixed_mode = match side {
            PositionSideV1::Net => self.has_hedge_position(account, instrument)?,
            PositionSideV1::Long | PositionSideV1::Short => {
                self.state.positions.contains_key(&(account, instrument))
            }
        };
        if mixed_mode {
            return Err(FinancialErrorV1::InvalidInput("mixed position modes"));
        }
        let key = position_key_v1(account, instrument, side)?;
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if known_at < economic_at || self.last_available_at.is_some_and(|at| at > known_at) {
            return Err(FinancialErrorV1::InvalidInput(
                "position history knowledge frontier",
            ));
        }
        if !self.complete_position_journal() {
            return Err(FinancialErrorV1::InvalidInput(
                "incomplete canonical position history",
            ));
        }
        let mut lots = self.opening.positions.get(&key).map_or(0, |p| p.lots);
        let inherited = match prefix {
            Some(row)
                if row.opening_at < economic_at
                    && row.observed_at <= known_at
                    && row.matches(self) =>
            {
                lots = row.opening.get(&key).copied().unwrap_or(0);
                row.operations.as_slice()
            }
            Some(_) => {
                return Err(FinancialErrorV1::InvalidInput(
                    "late funding entitlement requires original position history",
                ));
            }
            None => &[],
        };
        if !inherited.is_empty()
            && inherited.iter().chain(&self.history).any({
                let mut ids = BTreeSet::new();
                move |op| !ids.insert(op.operation_id)
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                "duplicate operation in inherited position history",
            ));
        }
        let operations = inherited.iter().chain(&self.history);
        // A causal fixing uses only revisions that reached its original
        // frontier. Other fixings keep the knowledge vintage at sealing.
        let included = |operation: &FinancialOperationV1| {
            in_causal_prefix.map_or(Ok(true), |in_prefix| in_prefix(operation))
        };
        let mut revisions = BTreeMap::new();
        for op in operations.clone() {
            if let FinancialOperationKindV1::Correction {
                target,
                replacement,
            } = &op.kind
                && (in_causal_prefix.is_none()
                    || (replacement.economic_at <= economic_at
                        && replacement
                            .kind
                            .position_fill()
                            .is_some_and(|(a, i, s, _, _)| {
                                (a, i, s) == (account, instrument, side)
                            })
                        && included(op)?))
            {
                revisions.insert(*target, replacement.as_ref());
            }
        }
        let mut changes = Vec::new();
        for (sequence, original) in operations.enumerate() {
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
            if original.economic_at > economic_at
                || (original.economic_at == economic_at && in_causal_prefix.is_none())
            {
                continue;
            }
            let fact = revisions
                .get(&original.operation_id)
                .copied()
                .unwrap_or(original);
            use FinancialOperationKindV1 as K;
            let change = if let Some((a, i, s, lots, _)) = fact.kind.position_fill() {
                ((a, i, s) == (account, instrument, side)).then_some(Some(lots))
            } else if side == PositionSideV1::Net
                && matches!(fact.kind, K::PositionSettlement {
                account: a, instrument: i, close: true, ..
            } if (a, i) == (account, instrument))
            {
                Some(None)
            } else {
                None
            };
            if let Some(change) = change
                && included(original)?
            {
                changes.push((original.economic_at, sequence, change));
            }
        }
        // Equal-time changes keep their committed ordering.
        changes.sort_by_key(|(at, sequence, _)| (*at, *sequence));
        for (_, _, change) in changes {
            lots = match change {
                Some(delta) => lots.checked_add(delta).ok_or(FinancialErrorV1::Overflow)?,
                None => 0,
            };
            if side != PositionSideV1::Net
                && (!side.accepts_lots(lots) || !fits_exact_position_lots(lots))
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "unqualified hedge position history",
                ));
            }
        }
        Ok(lots)
    }
}
