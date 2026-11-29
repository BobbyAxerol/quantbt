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
        let (fills, unfunded_spot) = self.account.restated_reduction_evidence(preview)?;
        if fills.is_empty() && unfunded_spot.is_empty() {
            return Ok(());
        }
        let roots = self.owned_reduction_roots();
        if unfunded_spot.iter().any(|id| roots.contains(id)) {
            return Err(FinancialErrorV1::InvalidInput(
                "fill correction would invalidate an owned spot reduce-only execution",
            ));
        }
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
        let spots = revised.history.iter().filter_map(|operation| match operation.kind {
            FinancialOperationKindV1::SpotFill { account, base, base_count, .. }
                if base_count < 0 && roots.contains(&operation.operation_id) => {
                    Some((operation.operation_id, (account, base)))
                }
            _ => None,
        }).collect();
        validate_spot_reduction_postings(revised, &spots,
            "checkpoint restatement would invalidate an owned spot reduce-only execution")
    }
}

pub(super) fn validate_spot_reduction_postings(
    account: &FinancialAccountV1, reductions: &BTreeMap<u64, BalanceKeyV1>, reason: &'static str,
) -> FinancialResult<()> {
    if reductions.is_empty() {
        return Ok(());
    }
    let mut available: BTreeMap<_, _> = reductions.values().map(|&key| {
        (key, account.opening.balances.get(&key).map_or(0, |balance| balance.available))
    }).collect();
    let mut seen = BTreeSet::new();
    for posting in &account.postings {
        let reduction = reductions.get(&posting.operation_id);
        if let Some(key) = reduction
            && seen.insert(posting.operation_id) && available[key] < 0
        {
            return Err(FinancialErrorV1::InvalidInput(reason));
        }
        let key = (posting.account, posting.currency);
        if posting.bucket == BalanceBucketV1::Available && let Some(balance) = available.get_mut(&key) {
            *balance = posting.after_count;
            if reduction == Some(&key) && *balance < 0 {
                return Err(FinancialErrorV1::InvalidInput(reason));
            }
        }
    }
    if seen.len() != reductions.len() {
        return Err(FinancialErrorV1::InvalidInput("reduce-only checkpoint lacks native spot postings"));
    }
    Ok(())
}
