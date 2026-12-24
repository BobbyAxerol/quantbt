//! Protect a working close against earlier, still executable additions to its basis.
use super::*;
use crate::account::risk::RISK_MAX_COMMITMENTS_V1;

impl CarrySessionV1 {
    pub(super) fn cover_pending_basis(
        &self,
        close: &NativeOrderV1,
        arriving: Option<&NativeOrderV1>,
        (economic_at, available_at): (i64, i64),
        prefix: &[FinancialOperationV1],
        required: &mut Vec<ResourceAmountV1>,
        project: impl Fn(&[FinancialOperationV1]) -> FinancialResult<Vec<ResourceAmountV1>>,
    ) -> FinancialResult<()> {
        let OrderInstrumentKindV1::Position { instrument } = self.order_binding(close)?.kind else {
            return Ok(());
        };
        let definition = &self.account.plan.instruments[instrument.0 as usize];
        if !matches!(
            definition.product,
            FinancialProductV1::Linear | FinancialProductV1::Inverse
        ) {
            return Ok(());
        }
        let orders = self.order_execution.as_ref().expect("bound order");
        if orders.risk.is_none() {
            return Ok(());
        }
        let side = self.hedge_order_side(close.place.order_id)?;
        let mut additions = Vec::new();
        let working = orders.indexes.active_priority_iter().map(|handle| {
            orders
                .orders
                .get(handle)
                .ok_or(FinancialErrorV1::InvalidInput("stale order risk index"))
        });
        // An arriving revision replaces its installed one and is priced last.
        for peer in working
            .filter(|row| match (row, arriving) {
                (Ok(peer), Some(new)) => peer.place.order_id != new.place.order_id,
                _ => true,
            })
            .chain(arriving.map(Ok))
        {
            let peer = peer?;
            if peer.place.account != close.place.account
                || peer.place.order_id == close.place.order_id
                || peer.place.side != -close.place.side
                || peer.place.reduce_only
                || !peer.lifecycle.lifecycle().is_working()
                || peer.lifecycle.quantities().working == 0
                || self.order_binding(peer)?.kind
                    != (OrderInstrumentKindV1::Position { instrument })
                || self.hedge_order_side(peer.place.order_id)? != side
            {
                continue;
            }
            if additions.len() >= RISK_MAX_COMMITMENTS_V1 - 1 {
                return Err(FinancialErrorV1::Capacity);
            }
            let binding = self.effective_order_binding(peer)?;
            let role = if peer.place.post_only || self.reserves_as_working_maker(peer)? {
                OrderLiquidityRoleV1::Maker
            } else {
                OrderLiquidityRoleV1::Taker
            };
            let lots = self.demand_lots_with_binding(
                peer,
                &binding,
                peer.reserve_price_ticks,
                role,
                binding.maximum_lots,
            )?;
            let witness = self.order_risk_completion_witness(peer, &binding, role, lots)?;
            let mut op = witness.preview_operation(
                &binding,
                role,
                &self.account.plan,
                peer.place.account,
                lots.checked_mul(i64::from(peer.place.side))
                    .ok_or(FinancialErrorV1::Overflow)?,
                orders.next_operation,
                economic_at,
            )?;
            self.bind_order_position_fill(peer, &mut op)?;
            op.available_at = available_at;
            // This is a non-posting basis prefix. The peer retains its own
            // fees, cash and reservation. The joint risk check still prices all three.
            op.fees.clear();
            additions.push(op);
        }
        if additions.is_empty() {
            return Ok(());
        }
        // Same subset bound and priority as the order completion envelope.
        // The empty subset is already in required. Keep the maximum, never
        // sum mutually exclusive debits or release a peer's collateral.
        let mut path = prefix.to_vec();
        for mask in 1..(1usize << additions.len()) {
            path.truncate(prefix.len());
            for (bit, addition) in additions.iter().enumerate() {
                if mask & (1 << bit) != 0 {
                    let id = orders
                        .next_operation
                        .checked_add(path.len() as u64)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    path.push(FinancialOperationV1 {
                        operation_id: id,
                        source_event_id: id,
                        ..addition.clone()
                    });
                }
            }
            for amount in project(&path)? {
                if let Some(slot) = required.iter_mut().find(|r| r.currency == amount.currency) {
                    slot.count = slot.count.max(amount.count);
                } else {
                    required.push(amount);
                }
            }
        }
        required.sort_by_key(|r| r.currency);
        Ok(())
    }
}
