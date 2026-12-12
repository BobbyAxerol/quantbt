//! Actual system market executions on the existing chronological account.
use super::*;
#[cfg(test)]
mod tests;

pub const FORCED_CLOSEOUT_SCHEMA_V1: &str = "quantbt.native_event.forced_closeout.v1";
pub const SYSTEM_ORDER_ID_BASE_V1: i64 = i64::MAX - 16_384;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ForcedCloseoutOrderV1 {
    pub order_id: i64,
    pub owner: i64,
    pub symbol: usize,
    pub side: i8,
    pub quantity: f64,
    pub price: f64,
    pub ordinary_fee: f64,
    pub additional_fee: f64,
    pub turnover: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ForcedCloseoutWitnessV1 {
    pub bar: usize,
    pub additional_fee_rate: f64,
    pub equity_after_fills: f64,
    pub insolvency_writeoff: f64,
    pub residual_equity: f64,
    pub complete: bool,
    pub orders: Vec<ForcedCloseoutOrderV1>,
}

impl FullSession {
    pub(super) fn closeout_lots_v1(&self) -> Vec<(i64, usize, f64)> {
        match &self.owned_execution {
            Some(state) if state.book.enabled => state
                .book
                .lots
                .iter()
                .filter(|lot| lot.quantity != 0.0)
                .map(|lot| (lot.owner, lot.symbol, lot.quantity))
                .collect(),
            _ => self
                .positions
                .iter()
                .enumerate()
                .filter(|(_, q)| **q != 0.0)
                .map(|(s, q)| (owned_execution::ACCOUNT_OWNER_V1, s, *q))
                .collect(),
        }
    }

    pub(super) fn project_closeout_equity_v1(
        &self,
        mut equity: f64,
        mut residual: f64,
        prices: &[f64],
    ) -> Result<f64, String> {
        let rate = self
            .forced_closeout_fee_v1()
            .ok_or("forced closeout policy missing")?;
        for (_, symbol, quantity) in self.closeout_lots_v1() {
            let side = if quantity > 0.0 { SIDE_SELL } else { SIDE_BUY };
            let mut fill = self
                .execution_model
                .preview_fill(
                    FillCostInputV1 {
                        symbol,
                        side: side as i8,
                        raw_price: prices[symbol],
                        requested_qty: quantity.abs(),
                        bar_volume: 0.0,
                        contract_multiplier: self.contract_sizes[symbol],
                        one_way_fee_rate: self.fee_rates[symbol],
                        apply_price_cost: true,
                    },
                    &self.liquidity_ledger,
                )?
                .ok_or("mandatory closeout projection requires an actual full fill")?;
            self.price_grid_fill(symbol, &mut fill);
            equity = crate::chronology::post_equity(
                equity,
                &mut residual,
                self.signed_exposure(symbol, -quantity, prices[symbol] - fill.price),
            );
            equity = crate::chronology::post_equity(
                equity,
                &mut residual,
                -(fill.fee + fill.turnover * rate),
            );
        }
        if !equity.is_finite() {
            return Err("nonfinite forced closeout projection".to_owned());
        }
        Ok(equity.max(0.0))
    }

    pub fn set_forced_closeout_v1(&mut self, additional_fee_rate: f64) -> Result<(), String> {
        self.runtime.ensure_ready().map_err(|e| e.to_string())?;
        if !additional_fee_rate.is_finite()
            || !(0.0..1.0).contains(&additional_fee_rate)
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.orders_len() != 0
            || self.positions.iter().any(|q| *q != 0.0)
            || self.equity != self.initial_capital
            || self.owned_has_capacity()
            || self.execution_model != ExecutionModelPlanV1::legacy(self.slippage)?
        {
            return Err("forced closeout requires pristine chronological full-quantity account and bounded fee".to_owned());
        }
        let state = self
            .chronology
            .as_mut()
            .ok_or("forced closeout requires V4/V5 chronology")?;
        if state.identity.forced_closeout_fee.is_some() {
            return Err("forced closeout policy is immutable once configured".to_owned());
        }
        state.identity.forced_closeout_fee = Some(additional_fee_rate);
        Ok(())
    }

    #[must_use]
    pub fn forced_closeout_fee_v1(&self) -> Option<f64> {
        self.chronology
            .as_ref()
            .and_then(|s| s.identity.forced_closeout_fee)
    }

    #[must_use]
    pub fn forced_closeout_witness_v1(&self) -> Option<&ForcedCloseoutWitnessV1> {
        self.chronology
            .as_ref()
            .and_then(|s| s.forced_closeout.as_ref())
    }

    pub(in crate::session) fn halted_equity_v1(&self) -> f64 {
        if self.forced_closeout_fee_v1().is_some() || self.capacity_closeout_fee_v2().is_some() {
            self.equity
        } else {
            0.0
        }
    }

    pub(super) fn execute_forced_closeout_v1(
        &mut self,
        bar: usize,
        reason: i64,
        sink: &mut DetailSink<'_>,
    ) -> Result<(), String> {
        let rate = self
            .forced_closeout_fee_v1()
            .ok_or("forced closeout policy missing")?;
        if self.owned_has_capacity() {
            return Err("full-quantity closeout cannot erase liquidity obligations".to_owned());
        }
        let lots = self.closeout_lots_v1();
        if lots.is_empty() || lots.len() > 16_384 {
            return Err("bounded actual native inventory required for forced closeout".to_owned());
        }
        self.chronology.as_mut().unwrap().forced_closeout = Some(ForcedCloseoutWitnessV1 {
            bar,
            additional_fee_rate: rate,
            equity_after_fills: self.equity,
            insolvency_writeoff: 0.0,
            residual_equity: self.equity,
            complete: false,
            orders: Vec::new(),
        });
        for (index, (owner, symbol, quantity)) in lots.into_iter().enumerate() {
            let side = if quantity > 0.0 { SIDE_SELL } else { SIDE_BUY };
            let quote = self.valuation_price(bar, symbol);
            let order_id = SYSTEM_ORDER_ID_BASE_V1 + index as i64;
            let mut codes = [0; CODE_WIDTH];
            codes[1] = symbol as i64;
            codes[2] = side;
            codes[3] = ORDER_MARKET;
            codes[4] = TIF_IOC;
            codes[5] = 1;
            codes[6] = order_id;
            codes[7..11].fill(-1);
            let mut order = Self::build_order(&codes, &[quantity.abs(), 0.0, 0.0], -1);
            order.command_index = -1;
            let mut fill = self
                .execution_model
                .preview_fill(
                    FillCostInputV1 {
                        symbol,
                        side: side as i8,
                        raw_price: quote,
                        requested_qty: quantity.abs(),
                        bar_volume: 0.0,
                        contract_multiplier: self.contract_sizes[symbol],
                        one_way_fee_rate: self.fee_rates[symbol],
                        apply_price_cost: true,
                    },
                    &self.liquidity_ledger,
                )?
                .ok_or("native mandatory full closeout produced no fill")?;
            if fill.quantity != quantity.abs() {
                return Err(
                    "native mandatory full closeout left unqualified partial quantity".to_owned(),
                );
            }
            self.price_grid_fill(symbol, &mut fill);
            let ordinary_fee = fill.fee;
            let additional_fee = fill.turnover * rate;
            fill.fee += additional_fee;
            if !fill.fee.is_finite() {
                return Err("native actual closeout fee overflow".to_owned());
            }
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
            self.chronology
                .as_mut()
                .unwrap()
                .forced_closeout
                .as_mut()
                .unwrap()
                .orders
                .push(ForcedCloseoutOrderV1 {
                    order_id,
                    owner,
                    symbol,
                    side: side as i8,
                    quantity: fill.quantity,
                    price: fill.price,
                    ordinary_fee,
                    additional_fee,
                    turnover: fill.turnover,
                });
            let witness = self
                .chronology
                .as_mut()
                .unwrap()
                .forced_closeout
                .as_mut()
                .unwrap();
            witness.equity_after_fills = self.equity;
            witness.residual_equity = self.equity;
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
        if self.positions.iter().any(|q| *q != 0.0) || !self.equity.is_finite() {
            return Err("actual native closeout did not reach finite flat inventory".to_owned());
        }
        let raw = self.equity;
        let writeoff = (-raw).max(0.0);
        if writeoff > 0.0 {
            self.owned_observe_termination(bar)?;
            self.observe_executed_closeout_adjustment_v1(bar, writeoff);
            self.equity += writeoff;
            self.equity_residual = 0.0;
        }
        self.owned_finish_closeout_v1();
        self.liquidated = true;
        self.liquidation_bar = bar as i64;
        self.liquidation_reason = reason;
        self.margin_cache.valid = false;
        self.bump_derived_versions(DerivedAccountInvalidationV1 {
            position: true,
            wallet: true,
            risk: true,
            ..Default::default()
        });
        self.invalidate_derived_account_cache();
        let witness = self
            .chronology
            .as_mut()
            .unwrap()
            .forced_closeout
            .as_mut()
            .unwrap();
        witness.equity_after_fills = raw;
        witness.insolvency_writeoff = writeoff;
        witness.residual_equity = self.equity;
        witness.complete = true;
        Ok(())
    }
}
