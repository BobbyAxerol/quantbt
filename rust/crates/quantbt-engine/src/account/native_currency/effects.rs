//! Touched-key financial facts for delayed actor projections, independent of
//! audit retention. This view never executes or stores another financial book.

use super::{
    BalanceKeyV1, CostBasisV1, FinancialAccountV1, FinancialCommitV1, FinancialErrorV1,
    FinancialFaultV1, FinancialPositionV1, FinancialPreviewV1, FinancialResult, NativeBalanceV1,
    PositionKeyV1,
};

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialEffectsV1 {
    pub balances: Vec<FinancialBalanceEffectV1>,
    pub positions: Vec<FinancialPositionEffectV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialBalanceEffectV1 {
    pub key: BalanceKeyV1,
    pub before: NativeBalanceV1,
    pub after: NativeBalanceV1,
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialPositionEffectV1 {
    pub key: PositionKeyV1,
    pub before: FinancialPositionV1,
    pub after: FinancialPositionV1,
}

impl FinancialPreviewV1 {
    /// Owner-checked reservation projection for sizing an actual fill's
    /// remainder. This observes the same journal; it is not a second reserve.
    pub(crate) fn projected_reservation(
        &self,
        owner: &FinancialAccountV1,
        id: u64,
    ) -> FinancialResult<Option<super::FinancialReservationV1>> {
        if self.owner != owner.owner || self.generation != owner.generation || owner.poisoned {
            return Err(FinancialErrorV1::StalePreview);
        }
        Ok(self
            .journal
            .reservations
            .get(&id)
            .cloned()
            .unwrap_or_else(|| owner.state.reservations.get(&id).cloned()))
    }

    /// Exact basis of a projected position, under the same owner check.
    pub(crate) fn projected_basis(
        &self,
        owner: &FinancialAccountV1,
        key: PositionKeyV1,
    ) -> FinancialResult<Option<CostBasisV1>> {
        if self.owner != owner.owner || self.generation != owner.generation || owner.poisoned {
            return Err(FinancialErrorV1::StalePreview);
        }
        owner.staged_basis(&self.journal, key)
    }

    /// Capture only the journal's touched values, after preview and before
    /// commit. The caller may publish these facts only after commit succeeds.
    /// A stale/foreign preview cannot expose effects under another account.
    pub(crate) fn effects(
        &self,
        owner: &FinancialAccountV1,
    ) -> FinancialResult<FinancialEffectsV1> {
        if self.owner != owner.owner || self.generation != owner.generation || owner.poisoned {
            return Err(FinancialErrorV1::StalePreview);
        }
        Ok(FinancialEffectsV1 {
            balances: self
                .journal
                .balances
                .iter()
                .filter_map(|(&key, &after)| {
                    let before = owner.state.balances.get(&key).copied().unwrap_or_default();
                    (before != after).then_some(FinancialBalanceEffectV1 { key, before, after })
                })
                .collect(),
            positions: self
                .journal
                .positions
                .iter()
                .filter_map(|(&key, &after)| {
                    let before = owner.state.positions.get(&key).copied().unwrap_or_default();
                    (before != after).then_some(FinancialPositionEffectV1 { key, before, after })
                })
                .collect(),
        })
    }
}

impl FinancialAccountV1 {
    pub(crate) fn staged_effects(
        &self,
        previous_balances: &std::collections::BTreeMap<BalanceKeyV1, NativeBalanceV1>,
        previous_positions: &std::collections::BTreeMap<PositionKeyV1, FinancialPositionV1>,
        journal: &super::transaction::FinancialJournalV1,
    ) -> FinancialEffectsV1 {
        FinancialEffectsV1 {
            balances: journal
                .balances
                .iter()
                .filter_map(|(&key, &after)| {
                    let before = previous_balances
                        .get(&key)
                        .or_else(|| self.state.balances.get(&key))
                        .copied()
                        .unwrap_or_default();
                    (before != after).then_some(FinancialBalanceEffectV1 { key, before, after })
                })
                .collect(),
            positions: journal
                .positions
                .iter()
                .filter_map(|(&key, &after)| {
                    let before = previous_positions
                        .get(&key)
                        .or_else(|| self.state.positions.get(&key))
                        .copied()
                        .unwrap_or_default();
                    (before != after).then_some(FinancialPositionEffectV1 { key, before, after })
                })
                .collect(),
        }
    }

    /// Return observable effects only after the same financial transaction has
    /// committed successfully. A rejected preview cannot emit phantom feedback.
    pub fn commit_observed(
        &mut self,
        preview: FinancialPreviewV1,
        fault: FinancialFaultV1,
    ) -> FinancialResult<(FinancialCommitV1, FinancialEffectsV1)> {
        let effects = preview.effects(self)?;
        let committed = self.commit(preview, fault)?;
        Ok((committed, effects))
    }
}
