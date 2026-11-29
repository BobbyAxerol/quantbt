//! Validate the effects of a fill correction on every later owned reduction.
use super::quantities::reduction_fits;
use crate::account::{carry::*, native_currency::*};
use std::collections::{BTreeMap, BTreeSet};

impl CarrySessionV1 {
    fn owned_reduction_roots(&self) -> BTreeSet<u64> {
        let Some(owner) = &self.order_execution else {
            return BTreeSet::new();
        };
        let reduce_only: BTreeSet<_> = owner.orders.iter()
            .filter(|(_, order)| order.place.reduce_only)
            .map(|(_, order)| order.place.order_id)
            .collect();
        owner.execution_operations.iter()
            .filter_map(|((order, _), link)| {
                link.filter(|_| reduce_only.contains(order)).map(|(_, root)| root)
            })
            .collect()
    }

    pub(super) fn validate_revised_reduce_only(
        &self, preview: &FinancialPreviewV1,
    ) -> FinancialResult<()> {
        let fills = self.account.restated_fill_positions(preview)?;
        if fills.is_empty() {
            return Ok(());
        }
        let roots = self.owned_reduction_roots();
        for (fill, before) in fills {
            if let FinancialOperationKindV1::PositionFill { lots, .. } = fill.kind
                && roots.contains(&fill.operation_id) && !reduction_fits(before.lots, lots)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "fill correction would invalidate an owned reduce-only execution",
                ));
            }
        }
        Ok(())
    }

    pub(super) fn validate_revised_reduce_only_checkpoint(&self) -> FinancialResult<()> {
        let Some(revised) = &self.account.revised_audit else {
            return Ok(());
        };
        let roots = self.owned_reduction_roots();
        let lots: BTreeMap<_, _> = revised.history.iter()
            .filter_map(|op| match op.kind {
                FinancialOperationKindV1::PositionFill { lots, .. } if roots.contains(&op.operation_id) => {
                    Some((op.operation_id, lots))
                }
                _ => None,
            })
            .collect();
        for posting in &revised.position_postings {
            if let Some(&signed_lots) = lots.get(&posting.operation_id)
                && !reduction_fits(posting.before.lots, signed_lots)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "checkpoint restatement would invalidate an owned reduce-only execution",
                ));
            }
        }
        Ok(())
    }
}
