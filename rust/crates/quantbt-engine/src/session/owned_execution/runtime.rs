//! Lifecycle of typed observer state on the existing native account.
use super::*;
use crate::session::FullSession;
use crate::session::{ORDER_STOP_LIMIT, ORDER_STOP_MARKET, OrderState};

impl FullSession {
    pub(in crate::session) fn owned_finish_closeout_v1(&mut self) {
        if let Some(state) = &mut self.owned_execution {
            state.cycles.clear();
        }
    }
    pub(in crate::session) fn owned_note_sources(
        &mut self,
        codes: &[i64],
        count: usize,
    ) -> Result<(), String> {
        if let Some(state) = &mut self.owned_execution {
            let mut coverage = state.observed_sources.clone();
            for row in 0..count {
                coverage.observe(codes[row * crate::session::CODE_WIDTH + 12], state.limit)?;
            }
            state.observed_sources = coverage;
        }
        Ok(())
    }
    pub fn owned_working_flags_v1(&self) -> Vec<(i64, bool, bool)> {
        self.lifecycle_indexes
            .live_priority_iter()
            .filter_map(|h| {
                self.orders
                    .get(h)
                    .map(|o| (o.order_id, o.policy_disabled, o.trigger_armed))
            })
            .collect()
    }
    #[allow(clippy::too_many_arguments)]
    pub fn set_owned_execution_v1(
        &mut self,
        steps: Vec<f64>,
        minimum_quantities: Vec<f64>,
        capacity: Option<Vec<f64>>,
        retain_details: bool,
        limit: usize,
    ) -> Result<(), String> {
        self.runtime.ensure_ready().map_err(|e| e.to_string())?;
        if self.chronology.is_none()
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.orders_len() != 0
            || self.owned_execution.is_some()
            || steps.len() != self.market.n_symbols
        {
            return Err(
                "owned execution requires one pristine configured chronological session".to_owned(),
            );
        }
        let state = NativeOwnedExecutionV1::new(
            steps,
            minimum_quantities,
            self.contract_sizes.to_vec(),
            self.n_bars(),
            capacity,
            retain_details,
            limit,
        )?;
        if self.forced_closeout_fee_v1().is_some() && state.capacity_values().is_some() {
            return Err(
                "full-quantity forced closeout cannot erase partial-liquidity obligations"
                    .to_owned(),
            );
        }
        self.owned_execution = Some(state);
        Ok(())
    }

    pub fn register_owned_commands_v1(
        &mut self,
        owner_count: usize,
        rows: Vec<OwnedCommandPolicyV1>,
    ) -> Result<(), String> {
        self.runtime.ensure_ready().map_err(|e| e.to_string())?;
        self.owned_execution
            .as_mut()
            .ok_or_else(|| "native owned execution is not configured".to_owned())?
            .register(owner_count, rows)
    }

    #[must_use]
    pub fn owned_execution_view_v1(&self) -> Option<&NativeOwnedExecutionV1> {
        self.owned_execution.as_ref()
    }

    pub fn owned_execution_mark_v1(&self) -> Result<Option<OwnedMarkV1>, String> {
        let Some(state) = &self.owned_execution else {
            return Ok(None);
        };
        let bar = self.last_bar.unwrap_or(0);
        let prices = (0..self.market.n_symbols)
            .map(|s| self.valuation_price(bar, s))
            .collect::<Vec<_>>();
        Ok(Some(state.book.snapshot(
            bar,
            &prices,
            &self.positions,
            (self.equity - self.initial_capital) + self.equity_residual,
        )?))
    }

    pub(in crate::session) fn owned_begin_bar(&mut self, bar: usize) -> Result<(), String> {
        if let Some(state) = &mut self.owned_execution {
            state.begin_bar(bar)?;
        }
        Ok(())
    }

    pub(in crate::session) fn owned_normalize_quantity(
        &self,
        quantity: f64,
        symbol: usize,
    ) -> Result<f64, String> {
        self.owned_execution
            .as_ref()
            .map_or(Ok(quantity), |state| state.normalize(quantity, symbol))
    }

    pub(in crate::session) fn owned_check_fill_capacity(
        &self,
        source: i64,
        symbol: usize,
    ) -> Result<(), String> {
        if let Some(state) = &self.owned_execution {
            state
                .book
                .check_fill_capacity(state.owner_of(source), symbol)?;
        }
        Ok(())
    }

    pub(in crate::session) fn owned_enable_source(&mut self, source: i64) {
        if let Some(state) = &mut self.owned_execution
            && state.owner_of(source) != ACCOUNT_OWNER_V1
        {
            state.book.enable();
        }
    }

    pub(in crate::session) fn owned_reduction_position(
        &self,
        order: &OrderState,
        physical: f64,
    ) -> f64 {
        self.owned_execution
            .as_ref()
            .filter(|s| s.book.enabled)
            .map_or(physical, |s| {
                s.book
                    .quantity(s.owner_of(order.command_index), order.symbol as usize)
            })
    }

    pub(in crate::session) fn owned_executable_quantity(
        &self,
        order: &OrderState,
        quantity: f64,
    ) -> Result<f64, String> {
        if let Some(state) = &self.owned_execution {
            state.normalize(
                quantity.min(state.available(order.symbol as usize)),
                order.symbol as usize,
            )
        } else {
            Ok(quantity)
        }
    }

    /// New requested leaves are floored before any AMEND field mutates.
    pub(in crate::session) fn owned_requested_amendment(
        &self,
        order: &OrderState,
        requested: f64,
    ) -> Result<f64, String> {
        let (step, minimum) = self.owned_execution.as_ref().map_or((0.0, 0.0), |state| {
            (
                state.quantity_steps()[order.symbol as usize],
                state.minimum_quantities()[order.symbol as usize],
            )
        });
        let quantity = capacity_quantity_floor_v2(requested, step)?;
        if quantity <= 0.0
            || (!order.reduce_only() && below_grid_minimum(quantity, step, 1.0, 1.0, minimum))
        {
            return Err("invalid requested quantity amendment".to_owned());
        }
        Ok(quantity)
    }

    pub(in crate::session) fn owned_below_minimum(
        &self,
        order: &OrderState,
        quantity: f64,
    ) -> bool {
        !order.reduce_only()
            && self.owned_execution.as_ref().is_some_and(|s| {
                below_grid_minimum(
                    quantity,
                    s.quantity_steps()[order.symbol as usize],
                    1.0,
                    1.0,
                    s.minimum_quantities[order.symbol as usize],
                )
            })
    }

    pub(in crate::session) fn owned_has_capacity(&self) -> bool {
        self.owned_execution
            .as_ref()
            .is_some_and(|s| s.capacity.is_some())
    }

    pub(in crate::session) fn owned_can_cross(&self, order: &OrderState) -> bool {
        if !order.trigger_armed
            && matches!(
                i64::from(order.order_type),
                ORDER_STOP_MARKET | ORDER_STOP_LIMIT
            )
        {
            return true;
        }
        self.owned_execution
            .as_ref()
            .is_none_or(|s| s.available(order.symbol as usize) > 0.0)
    }

    #[allow(clippy::too_many_arguments)]
    pub(in crate::session) fn owned_observe_fill(
        &mut self,
        bar: usize,
        source: i64,
        order: i64,
        symbol: usize,
        quantity: f64,
        price: f64,
        fee: f64,
    ) -> Result<(), String> {
        if let Some(state) = &mut self.owned_execution {
            state.commit_capacity(symbol, quantity.abs())?;
            state.book.fill(
                bar,
                order,
                state.owner_of(source),
                symbol,
                quantity,
                price,
                fee,
            )?;
        }
        Ok(())
    }

    pub(in crate::session) fn owned_observe_funding(
        &mut self,
        symbol: usize,
        cost: f64,
    ) -> Result<(), String> {
        if let Some(state) = &mut self.owned_execution {
            state.book.funding(symbol, cost)?;
        }
        Ok(())
    }

    pub(in crate::session) fn owned_observe_termination(
        &mut self,
        bar: usize,
    ) -> Result<(), String> {
        if self.owned_execution.is_none() {
            return Ok(());
        }
        let prices = (0..self.market.n_symbols)
            .map(|s| self.valuation_price(bar, s))
            .collect::<Vec<_>>();
        if let Some(state) = &mut self.owned_execution {
            state.book.terminate(&prices, self.equity)?;
        }
        Ok(())
    }

    pub(in crate::session) fn owned_record_mark(&mut self, bar: usize) -> Result<(), String> {
        if !self
            .owned_execution
            .as_ref()
            .is_some_and(|s| s.book.enabled && s.book.retain_details)
        {
            return Ok(());
        }
        let prices = (0..self.market.n_symbols)
            .map(|s| self.valuation_price(bar, s))
            .collect::<Vec<_>>();
        if let Some(state) = &mut self.owned_execution {
            state.book.record(
                bar,
                &prices,
                &self.positions,
                (self.equity - self.initial_capital) + self.equity_residual,
            )?;
        }
        Ok(())
    }
}
