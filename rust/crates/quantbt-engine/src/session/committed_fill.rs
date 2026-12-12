//! One financial commit authority for normal and account-mandated executions.
use super::*;
use crate::execution_model::ExecutionFillV1;

impl FullSession {
    pub(super) fn commit_actual_fill_v1(
        &mut self,
        bar: usize,
        order: &OrderState,
        fill: ExecutionFillV1,
        parent_fully_filled: bool,
        forced_owner: Option<i64>,
    ) -> Result<f64, String> {
        let symbol = order.symbol as usize;
        if let Some(state) = &self.owned_execution
            && state.capacity_values().is_some()
        {
            state.validate_capacity_commit_v2(symbol, fill.quantity)?;
        }
        if let (Some(state), Some(owner)) = (&self.owned_execution, forced_owner) {
            state.book.check_fill_capacity(owner, symbol)?;
        } else {
            self.owned_check_fill_capacity(order.command_index, symbol)?;
        }
        let current = self.positions[symbol];
        let delta = fill.quantity * f64::from(order.side);
        let close = self.valuation_price(bar, symbol);
        let pnl = self.signed_exposure(symbol, delta, close - fill.price);
        if self.chronology.is_some() {
            self.equity =
                crate::chronology::post_equity(self.equity, &mut self.equity_residual, pnl);
            self.equity =
                crate::chronology::post_equity(self.equity, &mut self.equity_residual, -fill.fee);
        } else {
            self.equity += pnl - fill.fee;
        }
        let next = self.owned_normalize_quantity(current + delta, symbol)?;
        self.positions[symbol] = next;
        self.update_margin_cache_after_fill(bar, symbol, current, next);
        self.bump_derived_versions(DerivedAccountInvalidationV1 {
            position: true,
            wallet: true,
            fee: true,
            ..Default::default()
        });
        self.execution_model
            .commit_fill(fill, symbol, &mut self.liquidity_ledger)?;
        if let (Some(state), Some(owner)) = (&mut self.owned_execution, forced_owner) {
            // V1 has no capacity; V2 spends the same ledger as ordinary fills.
            if state.capacity_values().is_some() {
                state.commit_capacity(symbol, fill.quantity)?;
            }
            state.book.fill(
                bar,
                order.order_id,
                owner,
                symbol,
                delta,
                fill.price,
                fill.fee,
            )?;
        } else {
            self.owned_observe_fill(
                bar,
                order.command_index,
                order.order_id,
                symbol,
                delta,
                fill.price,
                fill.fee,
            )?;
        }
        self.parent_outcomes.observe_actual_fill(
            order.parent_outcome_index,
            parent_fully_filled,
            fill.quantity,
            fill.price,
        )?;
        self.record_execution_work_fills(1);
        self.observe_executed_fill(
            bar,
            symbol,
            i64::from(order.side),
            fill.quantity,
            fill.price,
            fill.fee,
            current,
            next,
        );
        Ok(next)
    }
}
