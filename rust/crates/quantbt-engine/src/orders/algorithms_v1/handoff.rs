//! Versioned owned-entry handoff. No matching or money is performed here.
use super::{state::AlgorithmStateV1, types::*};
use crate::orders::execution_v1::*;

fn crosses(entry: OrderStyleV1, exit: OrderStyleV1, side: i8) -> bool {
    match (entry, exit) {
        (OrderStyleV1::Market, _) | (_, OrderStyleV1::Market) => true,
        (OrderStyleV1::Limit { price_ticks: a }, OrderStyleV1::Limit { price_ticks: b }) => {
            if side == 1 {
                a >= b
            } else {
                a <= b
            }
        }
    }
}

impl AlgorithmStateV1 {
    pub(super) fn await_crossing_entry_handoff(&mut self, exit: OrderStyleV1, at: i64) -> bool {
        if !matches!(self.spec.policy, AlgorithmPolicyV1::BracketHandoffV2 { .. }) {
            return false;
        }
        let mut waiting = false;
        for index in 0..self.children.len() {
            let child = &self.children[index];
            if child.role != AlgorithmChildRoleV1::Entry || child.terminal {
                continue;
            }
            let pending_crosses = child.pending.as_ref().is_some_and(|pending| {
                pending.price.is_some_and(|price_ticks| {
                    crosses(OrderStyleV1::Limit { price_ticks }, exit, child.place.side)
                })
            });
            if child.cancel.is_some()
                || crosses(child.place.style, exit, child.place.side)
                || pending_crosses
            {
                waiting = true;
                self.request_cancel(
                    index,
                    AlgorithmCancelCauseV1::EntryAfterProtectionTrigger,
                    at,
                );
            }
        }
        waiting
    }
}
