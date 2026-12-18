//! Validate the effects of a fill correction on every later owned reduction.
use super::quantities::reduction_fits;
use crate::account::{carry::*, native_currency::*};
use std::collections::{BTreeMap, BTreeSet};

impl CarrySessionV1 {
    pub(super) fn owned_reduction_roots(&self) -> BTreeSet<u64> {
        let Some(owner) = &self.order_execution else {
            return BTreeSet::new();
        };
        let reduce_only: BTreeSet<_> = owner
            .orders
            .iter()
            .filter(|(_, order)| order.place.reduce_only)
            .map(|(_, order)| order.place.order_id)
            .collect();
        owner
            .execution_operations
            .iter()
            .filter_map(|((order, _), link)| {
                link.filter(|_| reduce_only.contains(order))
                    .map(|(_, root)| root)
            })
            .chain(
                self.imported_correction()
                    .into_iter()
                    .flat_map(|handoff| handoff.links.iter())
                    .filter_map(|((order, _), (_, root))| {
                        reduce_only.contains(order).then_some(*root)
                    }),
            )
            .collect()
    }

    pub(super) fn validate_revised_reduce_only(
        &self,
        preview: &FinancialPreviewV1,
        reduction: Option<u64>,
    ) -> FinancialResult<()> {
        let (fills, unfunded_spot) = self.account.restated_reduction_evidence(preview)?;
        if fills.is_empty()
            && unfunded_spot.is_empty()
            && !preview.revisits_inventory(&self.account)
        {
            return Ok(());
        }
        let mut roots = self.owned_reduction_roots();
        roots.extend(reduction);
        if unfunded_spot.iter().any(|id| roots.contains(id)) {
            return Err(FinancialErrorV1::InvalidInput(
                "fill correction would invalidate an owned spot reduce-only execution",
            ));
        }
        for (fill, before) in fills {
            if let FinancialOperationKindV1::PositionFill { lots, .. } = fill.kind
                && roots.contains(&fill.operation_id)
                && !reduction_fits(before.lots, lots)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "fill correction would invalidate an owned reduce-only execution",
                ));
            }
        }
        self.account
            .validate_reduction_history(Some(preview), &roots)
    }

    pub(super) fn validate_revised_reduce_only_checkpoint(&self) -> FinancialResult<()> {
        let Some(revised) = &self.account.revised_audit else {
            return Ok(());
        };
        let roots = self.owned_reduction_roots();
        let lots: BTreeMap<_, _> = revised
            .history
            .iter()
            .filter_map(|op| match op.kind {
                FinancialOperationKindV1::PositionFill { lots, .. }
                    if roots.contains(&op.operation_id) =>
                {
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
        validate_spot_reduction_postings(
            revised,
            &roots,
            "checkpoint restatement would invalidate an owned spot reduce-only execution",
        )
    }
}

pub(super) fn validate_spot_reduction_postings(
    account: &FinancialAccountV1,
    roots: &BTreeSet<u64>,
    reason: &'static str,
) -> FinancialResult<()> {
    let reductions: BTreeMap<_, _> = account
        .history
        .iter()
        .filter(|operation| roots.contains(&operation.operation_id))
        .filter_map(|operation| {
            operation
                .spot_reduction_debit()
                .map(|debit| (operation.operation_id, debit))
        })
        .collect();
    if reductions.is_empty() {
        return Ok(());
    }
    let mut balances: BTreeMap<_, _> = reductions
        .values()
        .map(|&(key, _)| {
            (
                key,
                account
                    .opening
                    .balances
                    .get(&key)
                    .copied()
                    .unwrap_or_default(),
            )
        })
        .collect();
    // Recover the actual token from retained postings. Requested leaves
    // can exceed its funded remainder after a fee. Reconciliation installs
    // a fresh token when it resizes a working hold.
    let mut holds = BTreeMap::new();
    for (&id, reservation) in &account.opening.reservations {
        for row in &reservation.remaining {
            holds.insert(
                (id, (reservation.account, row.currency)),
                i128::from(row.count),
            );
        }
    }
    let mut seen = BTreeSet::new();
    for posting in &account.postings {
        let reduction = reductions.get(&posting.operation_id);
        if let Some(&(key, debit)) = reduction
            && seen.insert(posting.operation_id)
        {
            let own_hold = account
                .applied
                .get(&posting.operation_id)
                .and_then(|op| op.reservation.as_ref())
                .and_then(|token| holds.get(&(token.id, key)))
                .copied()
                .unwrap_or_default();
            if balances[&key].spot_sale_capacity(own_hold) < debit {
                return Err(FinancialErrorV1::InvalidInput(reason));
            }
        }
        let key = (posting.account, posting.currency);
        let Some(balance) = balances.get_mut(&key) else {
            continue;
        };
        match posting.bucket {
            BalanceBucketV1::Available => balance.available = posting.after_count,
            BalanceBucketV1::Reserved => {
                balance.reserved = posting.after_count;
                let op = account
                    .applied
                    .get(&posting.operation_id)
                    .ok_or(FinancialErrorV1::InvalidInput(reason))?;
                let token = match &op.kind {
                    FinancialOperationKindV1::Reserve(r) => Some(r.id),
                    FinancialOperationKindV1::Release { id } => Some(*id),
                    _ => op.reservation.as_ref().map(|r| r.id),
                };
                if let Some(id) = token {
                    *holds.entry((id, key)).or_default() +=
                        i128::from(posting.after_count) - i128::from(posting.before_count);
                }
            }
            BalanceBucketV1::Principal => balance.principal = posting.after_count,
            BalanceBucketV1::Interest => balance.interest = posting.after_count,
            BalanceBucketV1::Payable => balance.payable = posting.after_count,
            BalanceBucketV1::Locked | BalanceBucketV1::Receivable => {}
        }
        if reduction.is_some_and(|&(base, _)| base == key) && balance.available < 0 {
            return Err(FinancialErrorV1::InvalidInput(reason));
        }
    }
    if seen.len() != reductions.len() {
        return Err(FinancialErrorV1::InvalidInput(
            "reduce-only checkpoint lacks native spot postings",
        ));
    }
    Ok(())
}
