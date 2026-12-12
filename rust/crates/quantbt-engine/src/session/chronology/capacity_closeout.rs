//! Latched actual reductions using the existing account and shared capacity.
use super::*;

pub const CAPACITY_CLOSEOUT_SCHEMA_V2: &str = "quantbt.native_event.capacity_closeout.v2";
pub const REJECT_LATCHED_LIQUIDATION_V2: i64 = 14;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CapacityCloseoutOrderV2 {
    pub bar: usize,
    pub point: ChronologyPointV1,
    pub execution: ForcedCloseoutOrderV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CapacityCloseoutWitnessV2 {
    pub triggered_bar: usize,
    pub reason: i64,
    pub trigger_point: ChronologyPointV1,
    pub trigger_positions: Vec<f64>,
    pub trigger_prices: Vec<f64>,
    pub trigger_equity: f64,
    pub trigger_fill_count: Option<u64>,
    pub last_attempt_bar: Option<usize>,
    pub completed_bar: Option<usize>,
    pub equity_after_final_fills: Option<f64>,
    pub insolvency_writeoff: f64,
    pub orders: Vec<CapacityCloseoutOrderV2>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CapacityCloseoutProgressV2 {
    pub witness: CapacityCloseoutWitnessV2,
    pub additional_fee_rate: f64,
    pub current_equity: f64,
    pub remaining_positions: Vec<f64>,
}

impl CapacityCloseoutWitnessV2 {
    pub(super) fn validate_shape(&self, symbols: usize, bars: usize) -> Result<(), String> {
        if self.triggered_bar >= bars
            || !(1..=3).contains(&self.reason)
            || self.trigger_positions.len() != symbols
            || self.trigger_prices.len() != symbols
            || !self.trigger_positions.iter().any(|q| *q != 0.0)
            || self.trigger_positions.iter().any(|q| !q.is_finite())
            || self
                .trigger_prices
                .iter()
                .any(|p| !p.is_finite() || *p <= 0.0)
            || !self.trigger_point.fraction.is_finite()
            || !(0.0..=1.0).contains(&self.trigger_point.fraction)
            || self.trigger_point.opening_ns >= self.trigger_point.closing_ns
            || !self.trigger_equity.is_finite()
            || !self.insolvency_writeoff.is_finite()
            || self.insolvency_writeoff < 0.0
            || self.orders.len() > 16_384
            || self
                .last_attempt_bar
                .is_some_and(|b| b < self.triggered_bar || b >= bars)
            || self.completed_bar.is_some() != self.equity_after_final_fills.is_some()
            || self
                .completed_bar
                .is_some_and(|b| b < self.triggered_bar || b >= bars)
            || self
                .equity_after_final_fills
                .is_some_and(|v| !v.is_finite() || self.insolvency_writeoff != (-v).max(0.0))
            || (self.completed_bar.is_none() && self.insolvency_writeoff != 0.0)
        {
            return Err("invalid committed capacity liquidation state".to_owned());
        }
        let mut previous = self.triggered_bar;
        for (index, row) in self.orders.iter().enumerate() {
            let e = &row.execution;
            if row.bar < previous
                || row.bar >= bars
                || e.order_id != SYSTEM_ORDER_ID_BASE_V1 + index as i64
                || e.owner < 0
                || e.symbol >= symbols
                || !matches!(e.side, -1 | 1)
                || [e.quantity, e.price, e.turnover]
                    .iter()
                    .any(|v| !v.is_finite() || *v <= 0.0)
                || [e.ordinary_fee, e.additional_fee]
                    .iter()
                    .any(|v| !v.is_finite() || *v < 0.0)
                || !row.point.fraction.is_finite()
                || !(0.0..=1.0).contains(&row.point.fraction)
            {
                return Err("invalid committed capacity liquidation order".to_owned());
            }
            previous = row.bar;
        }
        if self
            .completed_bar
            .is_some_and(|bar| self.orders.last().is_none_or(|r| r.bar != bar))
        {
            return Err("capacity liquidation completed without its final actual order".to_owned());
        }
        Ok(())
    }
}

impl FullSession {
    pub fn set_capacity_closeout_v2(&mut self, additional_fee_rate: f64) -> Result<(), String> {
        self.runtime.ensure_ready().map_err(|e| e.to_string())?;
        if !additional_fee_rate.is_finite()
            || !(0.0..1.0).contains(&additional_fee_rate)
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.orders_len() != 0
            || self.positions.iter().any(|q| *q != 0.0)
            || self.equity != self.initial_capital
            || !self.owned_has_capacity()
            || self.execution_model != ExecutionModelPlanV1::legacy(self.slippage)?
        {
            return Err(
                "capacity liquidation requires pristine chronological shared-capacity owner"
                    .to_owned(),
            );
        }
        let state = self
            .chronology
            .as_mut()
            .ok_or("capacity liquidation requires V4/V5 chronology")?;
        if state.identity.forced_closeout_fee.is_some()
            || state.identity.capacity_closeout_fee.is_some()
        {
            return Err("liquidation execution policy is immutable once configured".to_owned());
        }
        state.identity.capacity_closeout_fee = Some(additional_fee_rate);
        Ok(())
    }

    #[must_use]
    pub fn capacity_closeout_fee_v2(&self) -> Option<f64> {
        self.chronology
            .as_ref()
            .and_then(|s| s.identity.capacity_closeout_fee)
    }

    #[must_use]
    pub fn capacity_closeout_witness_v2(&self) -> Option<&CapacityCloseoutWitnessV2> {
        self.chronology
            .as_ref()
            .and_then(|s| s.capacity_closeout.as_ref())
    }

    /// A detached observation of the current committed owner, never a replay.
    pub fn capacity_closeout_progress_v2(
        &self,
    ) -> Result<Option<CapacityCloseoutProgressV2>, String> {
        let status = self.runtime_status();
        if !status.ready
            || status.failure.is_some()
            || status.uncertain_bar.is_some()
            || status.tentative_bar.is_some()
            || self.bar_transaction.is_some()
            || status.committed_bar != self.last_bar
        {
            return Err(
                "capacity liquidation observation requires a committed ready owner".to_owned(),
            );
        }
        let Some(witness) = self.capacity_closeout_witness_v2() else {
            return Ok(None);
        };
        witness.validate_shape(self.market.n_symbols, self.n_bars())?;
        let fee = self
            .capacity_closeout_fee_v2()
            .ok_or("capacity liquidation fee policy missing")?;
        let completed = witness.completed_bar.is_some();
        if completed != self.liquidated
            || !self.equity.is_finite()
            || self.positions.iter().any(|q| !q.is_finite())
            || (completed
                && (self.positions.iter().any(|q| *q != 0.0)
                    || witness.completed_bar != Some(self.liquidation_bar as usize)
                    || witness.equity_after_final_fills.unwrap() + witness.insolvency_writeoff
                        != self.equity))
            || (!completed && !self.positions.iter().any(|q| *q != 0.0))
            || witness
                .orders
                .iter()
                .any(|r| r.execution.additional_fee != r.execution.turnover * fee)
        {
            return Err("capacity liquidation progress differs from its actual account".to_owned());
        }
        Ok(Some(CapacityCloseoutProgressV2 {
            witness: witness.clone(),
            additional_fee_rate: fee,
            current_equity: self.equity,
            remaining_positions: self.positions.clone(),
        }))
    }

    pub(in crate::session) fn capacity_closeout_pending_v2(&self) -> bool {
        self.capacity_closeout_witness_v2()
            .is_some_and(|w| w.completed_bar.is_none())
    }

    pub(in crate::session) fn capacity_closeout_latched_v2(&self) -> bool {
        self.capacity_closeout_witness_v2().is_some()
    }

    pub(super) fn latch_capacity_closeout_v2(&mut self, bar: usize, reason: i64) {
        if self.capacity_closeout_latched_v2() {
            return;
        }
        let fills = self.executed_outcome_fill_count_v2();
        let state = self.chronology.as_mut().unwrap();
        state.capacity_closeout = Some(CapacityCloseoutWitnessV2 {
            triggered_bar: bar,
            reason,
            trigger_point: state.point,
            trigger_positions: self.positions.clone(),
            trigger_prices: state.prices.clone(),
            trigger_equity: self.equity,
            trigger_fill_count: fills,
            last_attempt_bar: None,
            completed_bar: None,
            equity_after_final_fills: None,
            insolvency_writeoff: 0.0,
            orders: Vec::new(),
        });
        self.owned_finish_closeout_v1();
    }

    pub(super) fn advance_capacity_closeout_v2(
        &mut self,
        bar: usize,
        sink: &mut DetailSink<'_>,
    ) -> Result<(), String> {
        let rate = self
            .capacity_closeout_fee_v2()
            .ok_or("capacity liquidation policy missing")?;
        let witness = self
            .capacity_closeout_witness_v2()
            .ok_or("capacity liquidation is not latched")?;
        if witness.completed_bar.is_some() || witness.last_attempt_bar == Some(bar) {
            return Ok(());
        }
        self.chronology
            .as_mut()
            .unwrap()
            .capacity_closeout
            .as_mut()
            .unwrap()
            .last_attempt_bar = Some(bar);
        let maintenance_margin = self.close_margin(bar).1;
        let state = self.chronology.as_ref().unwrap();
        let final_witness = ChronologicalLiquidationV1 {
            event_offset: counts(sink).0,
            fill_offset: counts(sink).1,
            equity: self.equity,
            maintenance_margin,
            positions: self.positions.clone(),
            prices: state.prices.clone(),
            point: state.point,
            reason: self.capacity_closeout_witness_v2().unwrap().reason,
        };
        let mut lots = self.closeout_lots_v1();
        lots.sort_by_key(|(_, symbol, _)| *symbol);
        for (owner, symbol, inventory) in lots {
            let available = self
                .owned_execution
                .as_ref()
                .ok_or("shared capacity owner missing")?
                .available(symbol);
            let quantity = self.owned_normalize_quantity(inventory.abs().min(available), symbol)?;
            if quantity == 0.0 {
                continue;
            }
            let index = self.capacity_closeout_witness_v2().unwrap().orders.len();
            if index >= 16_384 {
                return Err("capacity liquidation system-order budget exceeded".to_owned());
            }
            let side = if inventory > 0.0 { SIDE_SELL } else { SIDE_BUY };
            let quote = self.valuation_price(bar, symbol);
            let mut fill = self
                .execution_model
                .preview_fill(
                    FillCostInputV1 {
                        symbol,
                        side: side as i8,
                        raw_price: quote,
                        requested_qty: quantity,
                        bar_volume: 0.0,
                        contract_multiplier: self.contract_sizes[symbol],
                        one_way_fee_rate: self.fee_rates[symbol],
                        apply_price_cost: true,
                    },
                    &self.liquidity_ledger,
                )?
                .ok_or("mandatory capacity reduction produced no fill")?;
            if fill.quantity != quantity {
                return Err("mandatory capacity quantity changed after preview".to_owned());
            }
            self.price_grid_fill(symbol, &mut fill);
            let ordinary_fee = fill.fee;
            let additional_fee = fill.turnover * rate;
            fill.fee += additional_fee;
            if !fill.fee.is_finite() {
                return Err("capacity liquidation fee overflow".to_owned());
            }
            let order_id = SYSTEM_ORDER_ID_BASE_V1 + index as i64;
            let mut codes = [0; CODE_WIDTH];
            codes[1] = symbol as i64;
            codes[2] = side;
            codes[3] = ORDER_MARKET;
            codes[4] = TIF_IOC;
            codes[5] = 1;
            codes[6] = order_id;
            codes[7..11].fill(-1);
            let mut order = Self::build_order(&codes, &[quantity, 0.0, 0.0], -1);
            order.command_index = -1;
            self.record_chronological_order(
                &order,
                counts(sink),
                EVENT_PLACE,
                STATUS_PENDING,
                0.0,
                0,
            );
            Self::add_event(
                sink,
                EVENT_PLACE,
                STATUS_PENDING,
                order_id,
                -1,
                symbol as i64,
            );
            self.commit_actual_fill_v1(bar, &order, fill, true, Some(owner))?;
            let state = self.chronology.as_mut().unwrap();
            state
                .capacity_closeout
                .as_mut()
                .unwrap()
                .orders
                .push(CapacityCloseoutOrderV2 {
                    bar,
                    point: state.point,
                    execution: ForcedCloseoutOrderV1 {
                        order_id,
                        owner,
                        symbol,
                        side: side as i8,
                        quantity: fill.quantity,
                        price: fill.price,
                        ordinary_fee,
                        additional_fee,
                        turnover: fill.turnover,
                    },
                });
            self.record_chronological_order(
                &order,
                counts(sink),
                EVENT_FILL,
                STATUS_FILLED,
                fill.quantity,
                0,
            );
            sink.fill(
                order_id,
                symbol as i64,
                side,
                fill.quantity,
                fill.price,
                fill.fee,
                13,
                FILL_AMBIGUITY_NONE,
                ORDER_MARKET,
            );
            Self::add_event(sink, EVENT_FILL, STATUS_FILLED, order_id, -1, symbol as i64);
        }
        if self.positions.iter().any(|q| *q != 0.0) {
            return Ok(());
        }
        if !self.equity.is_finite() {
            return Err("nonfinite flat capacity liquidation equity".to_owned());
        }
        let raw = self.equity;
        let writeoff = (-raw).max(0.0);
        if writeoff > 0.0 {
            self.owned_observe_termination(bar)?;
            self.observe_executed_closeout_adjustment_v1(bar, writeoff);
            self.equity += writeoff;
            self.equity_residual = 0.0;
        }
        self.liquidated = true;
        self.liquidation_bar = bar as i64;
        self.liquidation_reason = self.capacity_closeout_witness_v2().unwrap().reason;
        self.margin_cache.valid = false;
        self.bump_derived_versions(DerivedAccountInvalidationV1 {
            position: true,
            wallet: true,
            risk: true,
            ..Default::default()
        });
        self.invalidate_derived_account_cache();
        let state = self
            .chronology
            .as_mut()
            .unwrap()
            .capacity_closeout
            .as_mut()
            .unwrap();
        state.completed_bar = Some(bar);
        state.equity_after_final_fills = Some(raw);
        state.insolvency_writeoff = writeoff;
        let chronology = self.chronology.as_mut().unwrap();
        chronology
            .records
            .push(ChronologyRecordV1::Liquidation(final_witness.clone()));
        chronology.liquidation = Some(final_witness);
        Ok(())
    }
}

#[cfg(test)]
#[path = "capacity_closeout_tests.rs"]
mod tests;
