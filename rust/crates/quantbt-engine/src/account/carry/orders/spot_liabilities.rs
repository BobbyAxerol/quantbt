//! Project reductions against changes in settled inventory before publishing the
//! account journal. A release and its smaller replacement are indivisible.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::QueueStateV1},
};
use quantbt_domain::ids::OrderHandle;
use std::collections::BTreeMap;

pub(super) struct SpotLiabilityPlan {
    pub operations: Vec<FinancialOperationV1>,
    pub preview: FinancialPreviewV1,
    pub tokens: Vec<(OrderHandle, Option<u64>)>,
    pub queue: Option<QueueStateV1>,
}

impl CarrySessionV1 {
    pub(super) fn spot_liability_plan(
        &self,
        operations: &[FinancialOperationV1],
    ) -> FinancialResult<Option<SpotLiabilityPlan>> {
        use FinancialOperationKindV1 as K;
        let Some(state) = self.order_execution.as_ref() else {
            return Ok(None);
        };
        if self.mode != FinancialAdmissionV1::ModelProposal {
            return Ok(None);
        }
        // Direct facts and derived interest both lead their respective batch.
        // The following repayment may need the units freed by this accrual.
        let Some(first) = operations.first() else {
            return Ok(None);
        };
        let kind = match &first.kind {
            K::Correction { replacement, .. } => &replacement.kind,
            kind => kind,
        };
        // Correlation IDs are caller-controlled on external operations. Only
        // a carry-generated operation may use its bill as the release cause.
        let funding = first.operation_id >= CARRY_OPERATION_BASE
            && self
                .economic
                .get(&first.correlation_id)
                .is_some_and(|event| {
                    matches!(
                        event.action,
                        CarryActionV1::FundingPayment { .. }
                            | CarryActionV1::FundingCorrection { .. }
                    )
                });
        // A funding bill can settle in one wallet, charge another and
        // credit a third. Its fee-only form has no settlement row at all.
        let (account, recipient, single_currency) = match kind {
            K::SettledCashflow {
                account,
                channel: SettledCashflowChannelV1::Funding,
                ..
            }
            | K::Fee { account }
                if funding =>
            {
                (*account, None, None)
            }
            // Only the source owns a pending claim. A credit can also
            // change the source wallet through its explicit fee.
            K::TransferPending(claim) => (claim.from, None, None),
            K::SettleTransfer { claim_id, .. } | K::ReturnTransfer { claim_id, .. } => {
                let Some(claim) = self.account.state().transfer_claims.get(claim_id) else {
                    // Let the journal reject an unknown or exhausted claim.
                    return Ok(None);
                };
                let recipient = matches!(kind, K::SettleTransfer { .. }).then_some(claim.to);
                (claim.from, recipient, None)
            }
            K::Lock { account, .. } | K::Unlock { account, .. } => (*account, None, None),
            K::AccrueInterest { account, amount }
            | K::AccruePayable { account, amount }
            | K::SettleReceivable { account, amount }
            | K::SettlePayable { account, amount }
            | K::PayInterest { account, amount }
            | K::Repay { account, amount }
            | K::Borrow { account, amount } => (*account, None, Some(amount.currency)),
            _ => return Ok(None),
        };
        let mut sellers = Vec::new();
        let mut resizable = BTreeMap::new();
        for handle in state.indexes.active_priority_iter() {
            let Some(order) = state.orders.get(handle) else {
                continue;
            };
            if order.place.reduce_only
                && order.place.side == -1
                && (order.place.account == account || recipient == Some(order.place.account))
                && matches!(
                    order.place.tif,
                    OrderTimeInForceV1::Gtc | OrderTimeInForceV1::Gtd { .. }
                )
                && let OrderInstrumentKindV1::Spot { base, .. } = self.order_binding(order)?.kind
                && single_currency.is_none_or(|currency| currency == base)
            {
                let key = (order.place.account, base);
                // A recorded fill pins the entire working remainder until
                // its source revises it. Bind only committed financial links
                // (external IDs per observed/binding), never future reports.
                let id = order.place.order_id;
                let range = (id, 0)..=(id, u64::MAX);
                let recorded = state
                    .execution_operations
                    .range(range.clone())
                    .any(|(_, link)| link.is_some_and(|(operation, _)| operation < 1 << 56))
                    || self.imported_correction().is_some_and(|history| {
                        history
                            .links
                            .range(range)
                            .any(|(_, (operation, _))| *operation < 1 << 56)
                    });
                if recorded {
                    continue;
                }
                let held_base = resizable.entry(key).or_insert(0_i128);
                if let Some(token) = order.reservation_id {
                    let held = self
                        .account
                        .state()
                        .reservations
                        .get(&token)
                        .ok_or(FinancialErrorV1::InvalidReservation)?;
                    if let Some(base) = held.remaining.iter().find(|r| r.currency == key.1) {
                        *held_base += i128::from(base.count);
                    }
                }
                sellers.push((handle, order, key));
            }
        }
        if sellers.is_empty() {
            return Ok(None);
        }
        let at = first.available_at;
        // Voluntary custody changes must fund the entire batch, including
        // source fees, before any hold can be resized. Derived interest
        // still precedes its dependent repayment.
        let custody = !funding && single_currency.is_none();
        // Measure the net bill including its fee before deciding how much
        // inventory to release. This projection may overdraw free cash and
        // must never be committed. Recheck the entire proposal below.
        let initial = if funding {
            self.account.preview_batch(
                operations,
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )?
        } else {
            let prefix = if custody {
                operations
            } else {
                &operations[..1]
            };
            self.account
                .preview_batch(prefix, self.mode, FinancialFaultV1::None)?
        };
        let effects = initial.effects(&self.account)?;
        let mut shrinking = BTreeMap::new();
        for delta in &effects.balances {
            let Some(&held) = resizable.get(&delta.key) else {
                continue;
            };
            // All holds except modeled reductions of this exact base
            // stay senior, including fee collateral for other symbols.
            let pinned = i128::from(delta.after.reserved) - held;
            if pinned < 0 {
                return Err(FinancialErrorV1::InvalidReservation);
            }
            let inventory = delta.after.settled_liquid_inventory();
            if inventory < delta.before.settled_liquid_inventory() {
                shrinking.insert(delta.key, (inventory - pinned).max(0));
            }
        }
        let cause = if funding {
            first.correlation_id
        } else {
            first.operation_id
        };
        let mut combined = Vec::new();
        let mut tokens = Vec::new();
        // Preserve senior reservations. Never finance a later hold out of
        // the same owned units or enlarge one using another seller's release.
        for &(handle, order, key) in &sellers {
            let Some(owned) = shrinking.get_mut(&key) else {
                continue;
            };
            let Some(id) = order.reservation_id else {
                continue;
            };
            let held = self
                .account
                .state()
                .reservations
                .get(&id)
                .ok_or(FinancialErrorV1::InvalidReservation)?;
            let Some(base) = held.remaining.iter().find(|r| r.currency == key.1) else {
                continue;
            };
            if i128::from(base.count) <= *owned {
                *owned -= i128::from(base.count);
                continue;
            }
            let bound = self.reduced_spot_resources(order, at, *owned)?;
            let mut smaller = held.clone();
            smaller.remaining.retain_mut(|r| {
                r.count = r.count.min(
                    bound
                        .iter()
                        .find(|b| b.currency == r.currency)
                        .map_or(0, |b| b.count),
                );
                r.count > 0
            });
            let make =
                |offset: usize, kind| self.order_operation_at(offset as u64, cause, at, at, kind);
            combined.push(make(combined.len(), K::Release { id })?);
            let replacement =
                if let Some(base) = smaller.remaining.iter().find(|r| r.currency == key.1) {
                    *owned -= i128::from(base.count);
                    smaller.id = state
                        .next_operation
                        .checked_add(combined.len() as u64)
                        .ok_or(FinancialErrorV1::Capacity)?;
                    let token = smaller.id;
                    combined.push(make(combined.len(), K::Reserve(smaller))?);
                    Some(token)
                } else {
                    None
                };
            tokens.push((handle, replacement));
        }
        self.preflight_order_install(tokens.len(), combined.len())?;
        if funding {
            // Release only the displaced reductions before charging the bill.
            combined.extend_from_slice(operations);
        } else if custody {
            combined.splice(..0, operations.iter().cloned());
        } else {
            combined.insert(0, first.clone());
            combined.extend_from_slice(&operations[1..]);
        }
        let preview = if !funding && (combined.len() == 1 || (custody && tokens.is_empty())) {
            initial
        } else {
            self.account
                .preview_batch(&combined, self.mode, FinancialFaultV1::None)?
        };
        let mut queue = None;
        if state
            .liquidity
            .as_ref()
            .is_some_and(|book| !book.spec().fidelity.is_bar_model())
        {
            let final_effects = preview.effects(&self.account)?;
            let mut edits = tokens.iter().peekable();
            // One joint preview includes collateral released as a side effect
            // of shrinking a different market. Keep global price-time order.
            for (handle, old, _) in sellers {
                let mut order = old.clone();
                if edits.peek().is_some_and(|(target, _)| *target == handle) {
                    order.reservation_id = edits.next().expect("ordered edits").1;
                }
                let OrderStyleV1::Limit { price_ticks } = order.place.style else {
                    continue;
                };
                if state.liquidity_arrivals.contains(&order.place.order_id) {
                    continue;
                }
                let Some(cap) =
                    self.queue_spot_capacity(&order, Some((&preview, &final_effects)))?
                else {
                    continue;
                };
                if Some(cap) == self.queue_spot_capacity(old, None)? {
                    continue;
                }
                let role = OrderLiquidityRoleV1::Maker;
                let desired = self.demand_lots(&order, price_ticks, role, i64::MAX)?;
                let lots = self.funded_spot_demand(&order, price_ticks, role, desired, cap)?;
                let current = queue
                    .take()
                    .unwrap_or_else(|| state.liquidity_queue.clone());
                queue = Some(self.queue_at_lots(at, &order, false, current, price_ticks, lots)?);
            }
        }
        Ok(Some(SpotLiabilityPlan {
            operations: combined,
            preview,
            tokens,
            queue,
        }))
    }

    pub(in crate::account::carry) fn funds_after_accrual(
        &self,
        key: BalanceKeyV1,
        operations: &[FinancialOperationV1],
        available: i64,
    ) -> FinancialResult<i64> {
        let Some(plan) = self.spot_liability_plan(operations)? else {
            return Ok(available);
        };
        Ok(plan
            .preview
            .effects(&self.account)?
            .balances
            .iter()
            .find(|r| r.key == key)
            .map_or(available, |r| r.after.available))
    }
}
