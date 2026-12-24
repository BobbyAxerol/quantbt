//! Exchange-side rights of protective orders over the lots they protect.
//!
//! A bracket or trailing policy may close only inventory acquired through its
//! own entry. The account keeps one net position per instrument, so lots have
//! no owner tag. What the net position does prove is an upper bound: a policy
//! cannot still own more lots than the position has ever had since its fills.
//! Once an outside order, an expiry or a liquidation takes the position below
//! that right, the difference is gone and later inventory cannot revive it.
//! Which of two policies on the same side lost the lots is not observable here.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{algorithms_v1::AlgorithmStateV1, execution_v1::*},
};
use std::collections::BTreeMap;

const INVALID: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("released protection rights in checkpoint");

impl OrderExecutionStateV1 {
    /// Entry fills minus this policy's own exit fills, from exchange facts.
    fn protected_fills(&self, policy: &AlgorithmStateV1) -> i64 {
        policy.child_orders().fold(0_i64, |sum, (id, entry)| {
            let lots = i64::try_from(id)
                .ok()
                .and_then(|id| self.aliases.resolve(id))
                .and_then(|handle| self.orders.get(handle))
                .map_or(0, |order| order.actual_fill_lots);
            if entry {
                sum.saturating_add(lots)
            } else {
                sum.saturating_sub(lots)
            }
        })
    }
}

impl CarrySessionV1 {
    /// Lots a protective child may still close, or None for any other order.
    pub(super) fn protection_right(&self, order: &NativeOrderV1) -> Option<i64> {
        let state = self.order_execution.as_ref()?;
        if !order.place.reduce_only || state.algorithms.is_empty() {
            return None;
        }
        let policy = state
            .algorithms
            .values()
            .find(|row| row.protects_entries() && row.owns_order(order.place.order_id))?;
        Some(
            state
                .protected_fills(policy)
                .saturating_sub(policy.released_protection())
                .max(0),
        )
    }

    /// Run after every modeled fill, once the position and the child fill
    /// counts agree, and after each event that posted money or inventory by
    /// another route: an expiry, a liquidation or a recorded fact.
    pub(in crate::account::carry) fn release_closed_protection(&mut self) -> FinancialResult<()> {
        let Some(state) = self.order_execution.as_ref() else {
            return Ok(());
        };
        let mut lost = Vec::new();
        for (&id, policy) in &state.algorithms {
            if !policy.protects_entries() {
                continue;
            }
            let right = state
                .protected_fills(policy)
                .saturating_sub(policy.released_protection());
            if right <= 0 {
                continue;
            }
            let template = &policy.spec().template;
            // Spot balances include inventory that never came from an order,
            // so a balance cannot bound the right of one policy.
            let Some(OrderInstrumentKindV1::Position { instrument }) =
                state.bindings.get(&template.symbol).map(|row| &row.kind)
            else {
                continue;
            };
            let side = self.hedge_order_side(template.order_id)?;
            let lots = self
                .account
                .position(template.account, *instrument, side)?
                .lots;
            let held = if lots.signum() == i64::from(template.side) {
                lots.checked_abs().ok_or(FinancialErrorV1::Overflow)?
            } else {
                0
            };
            if right > held {
                lost.push((id, right - held));
            }
        }
        if let Some(state) = self.order_execution.as_mut() {
            for (id, lots) in lost {
                state
                    .algorithms
                    .get_mut(&id)
                    .ok_or(INVALID)?
                    .release_protection(lots)?;
            }
        }
        Ok(())
    }

    pub(in crate::account::carry) fn released_protection_rows(&self) -> BTreeMap<u64, i64> {
        self.order_execution
            .iter()
            .flat_map(|state| &state.algorithms)
            .map(|(&id, policy)| (id, policy.released_protection()))
            .filter(|&(_, lots)| lots != 0)
            .collect()
    }

    pub(in crate::account::carry) fn restore_released_protection(
        &mut self,
        rows: BTreeMap<u64, i64>,
    ) -> FinancialResult<()> {
        let state = self.order_execution.as_mut().ok_or(INVALID)?;
        if rows.is_empty() {
            return Err(INVALID);
        }
        for (id, lots) in rows {
            let fills = state
                .algorithms
                .get(&id)
                .filter(|policy| policy.protects_entries())
                .map(|policy| state.protected_fills(policy))
                .ok_or(INVALID)?;
            if lots <= 0 || lots > fills {
                return Err(INVALID);
            }
            state
                .algorithms
                .get_mut(&id)
                .ok_or(INVALID)?
                .restore_released_protection(lots);
        }
        Ok(())
    }
}
