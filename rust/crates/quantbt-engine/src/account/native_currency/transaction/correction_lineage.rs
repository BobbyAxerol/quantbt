//! Use the predecessor's native facts only when rebuilding a correction vintage.
use super::*;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialCorrectionLineageV1 {
    plan: SharedFinancialPlanV1,
    opening: FinancialStateV1,
    terminal: FinancialStateV1,
    operations: Vec<FinancialOperationV1>,
}

impl FinancialCorrectionLineageV1 {
    pub(crate) fn capture(
        account: &FinancialAccountV1,
        inherited: Option<&Self>,
        maximum_operations: usize,
    ) -> Option<Self> {
        let prior = inherited.map_or(&[][..], |lineage| lineage.operations.as_slice());
        if account.poisoned
            || account.retention != FinancialRetentionV1::Audit
            || prior.len().checked_add(account.history.len())? > maximum_operations
            || inherited.is_some_and(|lineage| !lineage.matches(account))
        {
            return None;
        }
        Some(Self {
            plan: account.plan.clone(),
            opening: inherited.map_or_else(
                || account.opening.clone(),
                |lineage| lineage.opening.clone(),
            ),
            terminal: account.state.clone(),
            operations: prior.iter().chain(&account.history).cloned().collect(),
        })
    }

    pub(crate) fn matches(&self, successor: &FinancialAccountV1) -> bool {
        self.plan == successor.plan && self.terminal == successor.opening
    }

    pub(crate) fn operation(&self, id: u64) -> Option<&FinancialOperationV1> {
        self.operations.iter().find(|fact| fact.operation_id == id)
    }

    pub(crate) fn contains_source(&self, source: u64) -> bool {
        self.operations
            .iter()
            .any(|fact| fact.source_event_id == source)
    }

    pub(crate) fn replacement(&self, id: u64) -> Option<&FinancialOperationV1> {
        self.operations
            .iter()
            .rev()
            .find_map(|fact| match &fact.kind {
                FinancialOperationKindV1::Correction {
                    target,
                    replacement,
                } if *target == id => Some(replacement.as_ref()),
                _ => None,
            })
    }

    pub(crate) fn recognizes_claim(
        &self,
        id: u64,
        claim: &crate::account::products::ProductClaimV1,
    ) -> bool {
        use FinancialOperationKindV1 as Kind;
        let mut settlements = self.operations.iter().filter(|op| {
            op.correlation_id == id && matches!(op.kind, Kind::PositionSettlement { .. })
        });
        let Some(root) = settlements.next() else {
            return false;
        };
        let Kind::PositionSettlement {
            account,
            instrument,
            payout,
            close: true,
            ..
        } = root.kind
        else {
            return false;
        };
        if settlements.next().is_some()
            || (account, instrument, payout.currency)
                != (claim.account, claim.instrument, claim.currency)
        {
            return false;
        }
        let vintage = self
            .operations
            .iter()
            .rev()
            .find_map(|op| match op.kind {
                Kind::PendingSettlementRevisionV2 {
                    settlement_operation_id,
                    revised_total,
                    ..
                }
                | Kind::ModeledSettlementRevisionV3 {
                    settlement_operation_id,
                    revised_total,
                    ..
                } if settlement_operation_id == root.operation_id => {
                    Some((revised_total, op.revision))
                }
                _ => None,
            })
            .unwrap_or((payout.count, root.revision));
        vintage == (claim.amount, claim.revision)
    }

    /// The opening book states its averages in binary64. The predecessor's own
    /// operations still give them exactly, together with the successor's fills.
    pub(crate) fn carry_bases(&self, successor: &mut FinancialAccountV1) -> FinancialResult<()> {
        let exact = self.correction_account(successor)?.derived_bases()?;
        successor.bases.extend(exact);
        Ok(())
    }

    pub(crate) fn correction_account(
        &self,
        successor: &FinancialAccountV1,
    ) -> FinancialResult<FinancialAccountV1> {
        let invalid = || {
            FinancialErrorV1::InvalidInput("correction lineage differs from the predecessor book")
        };
        if successor.poisoned || !self.matches(successor) {
            return Err(invalid());
        }
        let mut view =
            FinancialAccountV1::new(self.plan.clone(), self.opening.clone(), successor.retention)?;
        view.completed_external_causes
            .clone_from(&successor.completed_external_causes);
        view.spent.clone_from(&successor.spent);
        view.append_revised_facts(&successor.state, &self.operations, &[], &[], &[], &[]);
        view.append_revised_facts(&successor.state, &successor.history, &[], &[], &[], &[]);
        if view.history.len() != view.applied.len()
            || view.history.len() != view.source_applied.len()
            || view
                .history
                .windows(2)
                .any(|pair| pair[0].available_at > pair[1].available_at)
        {
            return Err(invalid());
        }
        Ok(view)
    }

    pub(crate) fn local_preview(
        &self,
        successor: &FinancialAccountV1,
        view: &FinancialAccountV1,
        mut preview: FinancialPreviewV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        if successor.poisoned
            || !self.matches(successor)
            || view.state != successor.state
            || preview.owner != view.owner
            || preview.generation != view.generation
            || !view.history.starts_with(&self.operations)
            || !view.history.ends_with(&successor.history)
            || self.operations.len() + successor.history.len() != view.history.len()
            || view.completed_external_causes != successor.completed_external_causes
        {
            return Err(FinancialErrorV1::StalePreview);
        }
        preview.owner = successor.owner;
        preview.generation = successor.generation;
        Ok(preview)
    }
}
