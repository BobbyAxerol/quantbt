//! Preserve the original monetary and execution links without re-posting the prefix.
use super::*;
use crate::{account::native_currency::*, checkpoint_codec, orders::execution_v1::OrderActionV1};
use std::collections::BTreeMap;

pub const IMPORTED_CORRECTION_SETUP_ID: u64 =
    crate::orders::execution_v1::IMPORTED_RECEIPT_SETUP_ID + 1;
const MAX_BYTES: usize = 2 * 1024 * 1024;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ImportedCorrectionHandoffV1 {
    pub(crate) journal: FinancialCorrectionLineageV1,
    pub(crate) links: BTreeMap<(u64, u64), (u64, u64)>,
}

impl ImportedCorrectionHandoffV1 {
    pub fn encode(&self) -> Option<Vec<u8>> {
        let bytes = checkpoint_codec::encode(self).ok()?;
        (bytes.len() <= MAX_BYTES).then_some(bytes)
    }

    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES {
            return Err(FinancialErrorV1::Capacity);
        }
        checkpoint_codec::decode(bytes)
            .map_err(|_| FinancialErrorV1::InvalidInput("invalid imported correction lineage"))
    }

    pub(crate) fn validate(&self, account: &FinancialAccountV1) -> FinancialResult<()> {
        if !self.journal.matches(account)
            || self.links.values().any(|(operation, root)| {
                self.journal.operation(*operation).is_none()
                    || self.journal.operation(*root).is_none()
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                "imported correction lineage differs from the opening book",
            ));
        }
        Ok(())
    }
}

impl CarrySessionV1 {
    /// Refuse predecessor facts delivered again to this imported owner.
    /// Call it after the import and again after a checkpoint restore.
    pub fn bind_spent_identities(
        &mut self,
        spent: std::sync::Arc<SpentIdentitiesV1>,
    ) -> FinancialResult<()> {
        self.account.bind_spent_identities(spent)
    }

    pub(crate) fn imported_correction(&self) -> Option<&ImportedCorrectionHandoffV1> {
        match &self.economic.get(&IMPORTED_CORRECTION_SETUP_ID)?.action {
            CarryActionV1::Order(OrderActionV1::ImportCorrectionHistoryV1(handoff)) => {
                Some(handoff)
            }
            _ => None,
        }
    }

    pub(crate) fn capture_correction_handoff(
        &self,
        maximum_operations: usize,
    ) -> Option<ImportedCorrectionHandoffV1> {
        let owner = self.order_execution.as_ref()?;
        let prior = self.imported_correction();
        let journal = FinancialCorrectionLineageV1::capture(
            &self.account,
            prior.map(|row| &row.journal),
            maximum_operations,
        )?;
        let mut links = prior.map_or_else(BTreeMap::new, |row| row.links.clone());
        for (key, link) in &owner.execution_operations {
            if let Some(link) = link
                && links.insert(*key, *link).is_some()
            {
                return None;
            }
        }
        Some(ImportedCorrectionHandoffV1 { journal, links })
    }

    pub(crate) fn correction_account(&self) -> FinancialResult<Option<FinancialAccountV1>> {
        self.imported_correction()
            .map(|handoff| handoff.journal.correction_account(&self.account))
            .transpose()
    }

    pub(crate) fn local_correction_preview(
        &self,
        view: &FinancialAccountV1,
        preview: FinancialPreviewV1,
    ) -> FinancialResult<FinancialPreviewV1> {
        if let Some(handoff) = self.imported_correction() {
            handoff.journal.local_preview(&self.account, view, preview)
        } else {
            Ok(preview)
        }
    }
}
