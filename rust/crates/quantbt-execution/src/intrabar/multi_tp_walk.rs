//! Ordered multi-target exits that post only through IntrabarStateV1.

use quantbt_engine::chronology::risk_crossing_with_residual;

use super::multi_tp::{MultiTpCampaignV1, grid_value};
use super::*;

impl IntrabarRequestV1 {
    #[allow(clippy::too_many_arguments)]
    pub(super) fn advance_multi_tp_bar(
        &self,
        t: usize,
        state: &mut IntrabarStateV1,
        campaign: &mut MultiTpCampaignV1,
        last_ref: &mut f64,
        flags: &mut u32,
        bar_fee: &mut f64,
        bar_funding: &mut f64,
        sequence: &mut i64,
        result: &mut IntrabarExecutionResultV1,
        work: &mut Option<&mut ExecutionWorkProbeV1>,
    ) -> Result<bool, String> {
        let open = self.open(t);
        let close = self.close(t);
        if state.position == 0.0 {
            *last_ref = close;
            return Ok(false);
        }
        let expected =
            f64::from(campaign.side) * grid_value(campaign.remaining_lots, self.account.qty_step)?;
        if state.position != expected || !state.active_stop.is_finite() || state.active_stop <= 0.0
        {
            return Err(
                "multi-TP campaign does not match the existing intrabar position/stop".to_owned(),
            );
        }
        self.multi_tp_mark(state, last_ref, open)?;
        let tick = self.account.tick_size;
        let stop_hit = if campaign.side > 0 {
            snap_protective_touch(self.low(t), state.active_stop, tick) <= state.active_stop
        } else {
            snap_protective_touch(self.high(t), state.active_stop, tick) >= state.active_stop
        };
        let target_hit = campaign
            .target_prices
            .iter()
            .zip(&campaign.remaining_target_lots)
            .any(|(price, lots)| {
                *lots > 0
                    && if campaign.side > 0 {
                        snap_protective_touch(self.high(t), *price, tick) >= *price
                    } else {
                        snap_protective_touch(self.low(t), *price, tick) <= *price
                    }
            });
        if stop_hit && target_hit && *flags & INTRABAR_FLAG_AMBIGUOUS == 0 {
            *flags |= INTRABAR_FLAG_AMBIGUOUS;
            result.ambiguity_count += 1;
            result.record_ambiguity(t as i64, self.contract.same_bar_policy);
        }
        if self.multi_tp_risk_at_point(t, state, open, flags, bar_fee, sequence, result, work)? {
            campaign.remaining_lots = 0;
            *last_ref = close;
            return Ok(false);
        }
        let points = if self.contract.same_bar_policy == INTRABAR_SAME_BAR_OHLC_PATH {
            [open, open, self.high(t), self.low(t), close]
        } else {
            [open, open, self.low(t), self.high(t), close]
        };
        for segment in 0..4 {
            let end = points[segment + 1];
            let mut close_boundary = false;
            while state.position != 0.0 {
                // Negative indices establish risk, stop, then stable target tie order.
                let mut event = None;
                choose_event(
                    &mut event,
                    protective_crossing(
                        *last_ref,
                        end,
                        state.active_stop,
                        campaign.side < 0,
                        tick,
                    )?,
                    -1,
                );
                for (index, (price, lots)) in campaign
                    .target_prices
                    .iter()
                    .zip(&campaign.remaining_target_lots)
                    .enumerate()
                {
                    if *lots > 0 {
                        choose_event(
                            &mut event,
                            protective_crossing(*last_ref, end, *price, campaign.side > 0, tick)?,
                            index as i16,
                        );
                    }
                }
                let event = self.risk_before_protection(
                    state,
                    *last_ref,
                    end,
                    event,
                    &campaign.target_prices,
                )?;
                // Ordered risk checks price arrival before settlement; legacy keeps
                // its funding-first endpoint. Protection follows settlement in both.
                if segment == 3
                    && !close_boundary
                    && (event.is_none()
                        || event.is_some_and(|(fraction, _, _)| fraction == 1.0)
                        || *last_ref == end)
                {
                    self.multi_tp_mark(state, last_ref, end)?;
                    if self.risk_order_policy == IntrabarRiskOrderPolicyV1::ChronologicalPathV1
                        && self.multi_tp_risk_at_point(
                            t, state, end, flags, bar_fee, sequence, result, work,
                        )?
                    {
                        campaign.remaining_lots = 0;
                        *last_ref = close;
                        return Ok(false);
                    }
                    self.multi_tp_close_funding(t, state, end, flags, bar_funding, result)?;
                    close_boundary = true;
                    if self.multi_tp_risk_at_point(
                        t, state, end, flags, bar_fee, sequence, result, work,
                    )? {
                        campaign.remaining_lots = 0;
                        *last_ref = close;
                        return Ok(false);
                    }
                    continue;
                }
                let Some((_, index, reference)) = event else {
                    self.multi_tp_mark(state, last_ref, end)?;
                    break;
                };
                self.multi_tp_mark(state, last_ref, reference)?;
                if index == -2 {
                    let price = self.market_price(reference, exit_side(state.position));
                    let qty = state.position.abs();
                    self.multi_tp_fill(
                        t,
                        state,
                        reference,
                        qty,
                        price,
                        0.0,
                        INTRABAR_FILL_LIQUIDATION,
                        -1,
                        flags,
                        bar_fee,
                        sequence,
                        result,
                        work,
                    )?;
                    campaign.remaining_lots = 0;
                    *last_ref = close;
                    return Ok(false);
                }
                let (lots, price, reason) = if index == -1 {
                    (
                        campaign.remaining_lots,
                        self.market_price(reference, exit_side(state.position)),
                        INTRABAR_FILL_STOP_LOSS,
                    )
                } else {
                    let target_price = campaign.target_prices[index as usize];
                    let price = if segment == 0
                        && self.contract.take_profit_gap_policy
                            == INTRABAR_TP_OPEN_PRICE_IMPROVEMENT
                    {
                        let improved =
                            quantize_price(open, exit_side(state.position), self.account.tick_size);
                        if campaign.side > 0 {
                            improved.max(target_price)
                        } else {
                            improved.min(target_price)
                        }
                    } else {
                        target_price
                    };
                    (
                        campaign.remaining_target_lots[index as usize],
                        price,
                        INTRABAR_FILL_TAKE_PROFIT,
                    )
                };
                if lots <= 0 || lots > campaign.remaining_lots {
                    return Err("multi-TP exit quota exceeds actual residual lots".to_owned());
                }
                let remaining = campaign.remaining_lots - lots;
                let residual = if remaining == 0 {
                    0.0
                } else {
                    f64::from(campaign.side) * grid_value(remaining, self.account.qty_step)?
                };
                let qty = grid_value(lots, self.account.qty_step)?;
                self.multi_tp_fill(
                    t, state, reference, qty, price, residual, reason, index, flags, bar_fee,
                    sequence, result, work,
                )?;
                campaign.remaining_lots = remaining;
                if index >= 0 {
                    campaign.remaining_target_lots[index as usize] = 0;
                }
                if remaining == 0 {
                    *last_ref = close;
                    return Ok(true);
                }
                state.active_take_profit = campaign.next_price();
                if self.multi_tp_risk_at_point(
                    t, state, reference, flags, bar_fee, sequence, result, work,
                )? {
                    campaign.remaining_lots = 0;
                    *last_ref = close;
                    return Ok(false);
                }
            }
        }
        *last_ref = close;
        Ok(false)
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn multi_tp_risk_at_point(
        &self,
        t: usize,
        state: &mut IntrabarStateV1,
        reference: f64,
        flags: &mut u32,
        bar_fee: &mut f64,
        sequence: &mut i64,
        result: &mut IntrabarExecutionResultV1,
        work: &mut Option<&mut ExecutionWorkProbeV1>,
    ) -> Result<bool, String> {
        if state.position == 0.0
            || self
                .multi_tp_risk_fraction(state, reference, reference)?
                .is_none()
        {
            return Ok(false);
        }
        let price = self.market_price(reference, exit_side(state.position));
        let qty = state.position.abs();
        self.multi_tp_fill(
            t,
            state,
            reference,
            qty,
            price,
            0.0,
            INTRABAR_FILL_LIQUIDATION,
            -1,
            flags,
            bar_fee,
            sequence,
            result,
            work,
        )?;
        Ok(true)
    }

    // Stop the linear risk calculation at the first executable threshold.
    // Comparing two fractions over a longer segment can reverse an exact
    // maintenance tie by one ULP when only the later extreme moves.
    pub(super) fn risk_before_protection(
        &self,
        state: &IntrabarStateV1,
        start: f64,
        end: f64,
        protection: Option<(f64, i16)>,
        targets: &[f64],
    ) -> Result<Option<(f64, i16, f64)>, String> {
        let (span, boundary) = match protection {
            None => (1.0, end),
            Some((0.0, _)) => (0.0, start),
            Some((1.0, _)) => (1.0, end),
            Some((span, -1)) => (span, state.active_stop),
            Some((span, index)) => (span, targets[index as usize]),
        };
        if let Some(fraction) = self.multi_tp_risk_fraction(state, start, boundary)? {
            let reference = if fraction == 0.0 {
                start
            } else if fraction == 1.0 {
                boundary
            } else {
                start + (boundary - start) * fraction
            };
            return Ok(Some((span * fraction, -2, reference)));
        }
        Ok(protection.map(|(fraction, index)| (fraction, index, boundary)))
    }

    pub(super) fn multi_tp_risk_fraction(
        &self,
        state: &IntrabarStateV1,
        start: f64,
        end: f64,
    ) -> Result<Option<f64>, String> {
        risk_crossing_with_residual(
            state.equity,
            state.residual,
            &[state.position],
            &[start],
            &[end],
            &[start],
            &[end],
            &[self.account.contract_size],
            &[self.account.maintenance_ratio],
            Some(&[self.account.qty_step]),
        )
    }

    pub(super) fn multi_tp_mark(
        &self,
        state: &mut IntrabarStateV1,
        reference: &mut f64,
        price: f64,
    ) -> Result<(), String> {
        let next = state.projected(self.signed_exposure(state.position, price - *reference), 0.);
        let equity = next.equity;
        if !price.is_finite()
            || price <= 0.0
            || !reference.is_finite()
            || *reference <= 0.0
            || !equity.is_finite()
        {
            return Err("multi-TP mark produced a nonfinite or invalid price/equity".to_owned());
        }
        *state = next;
        *reference = price;
        Ok(())
    }

    pub(super) fn multi_tp_close_funding(
        &self,
        t: usize,
        state: &mut IntrabarStateV1,
        reference: f64,
        flags: &mut u32,
        bar_funding: &mut f64,
        result: &mut IntrabarExecutionResultV1,
    ) -> Result<(), String> {
        if self.contract.bar_timestamp_semantics != INTRABAR_BAR_TIMESTAMP_CLOSE
            || !self.market.funding_mask[t]
            || state.position == 0.0
        {
            return Ok(());
        }
        let cost = self.signed_exposure(state.position, reference) * self.market.funding[t];
        let next = state.projected(0., cost);
        let equity = next.equity;
        let funding = *bar_funding + cost;
        let total = result.total_funding + cost;
        if !cost.is_finite() || !equity.is_finite() || !funding.is_finite() || !total.is_finite() {
            return Err("multi-TP close funding produced nonfinite accounting".to_owned());
        }
        *state = next;
        *bar_funding = funding;
        result.total_funding = total;
        if let Some(outcomes) = result.executed_outcomes.as_mut() {
            outcomes.record_funding_with_action(
                t,
                state.position,
                cost,
                if state.position != 0.0 {
                    result.active_multi_tp_campaign_id
                } else {
                    0
                },
            );
        }
        *flags |= INTRABAR_FLAG_FUNDING;
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn multi_tp_fill(
        &self,
        t: usize,
        state: &mut IntrabarStateV1,
        reference: f64,
        qty: f64,
        price: f64,
        residual: f64,
        reason: i16,
        target_index: i16,
        flags: &mut u32,
        bar_fee: &mut f64,
        sequence: &mut i64,
        result: &mut IntrabarExecutionResultV1,
        work: &mut Option<&mut ExecutionWorkProbeV1>,
    ) -> Result<(), String> {
        let side = exit_side(state.position);
        let fee = self.fee(qty, price);
        let pre_fill_equity = state.equity;
        let maintenance_margin = if reason == INTRABAR_FILL_LIQUIDATION {
            self.margin_at(state.position, reference).1
        } else {
            0.0
        };
        // Only the closed quantity sees execution slippage; residual stays at reference.
        let next = state.projected(
            self.signed_exposure(f64::from(sign(state.position)) * qty, price - reference),
            fee,
        );
        let equity = next.equity;
        let next_sequence = sequence
            .checked_add(1)
            .ok_or_else(|| "multi-TP sequence overflow".to_owned())?;
        let next_fill = result
            .fill_count
            .checked_add(1)
            .ok_or_else(|| "multi-TP fill count overflow".to_owned())?;
        let total_fee = result.total_fee + fee;
        let next_bar_fee = *bar_fee + fee;
        let turnover = result.total_turnover + qty * price * self.account.contract_size;
        if !qty.is_finite()
            || qty <= 0.0
            || qty > state.position.abs()
            || !price.is_finite()
            || price <= 0.0
            || !residual.is_finite()
            || !fee.is_finite()
            || !equity.is_finite()
            || !total_fee.is_finite()
            || !next_bar_fee.is_finite()
            || !turnover.is_finite()
            || !maintenance_margin.is_finite()
        {
            return Err("multi-TP exit produced invalid native accounting".to_owned());
        }
        let mut fill = IntrabarFillV1::new(
            t,
            *sequence,
            side,
            qty,
            price,
            fee,
            reason,
            *flags & INTRABAR_FLAG_AMBIGUOUS != 0,
            self.contract.same_bar_policy,
        );
        if reason == INTRABAR_FILL_TAKE_PROFIT {
            fill.target_index = target_index;
        }
        let position_before = state.position;
        *state = next;
        state.position = residual;
        *bar_fee = next_bar_fee;
        result.total_fee = total_fee;
        result.record_fill(
            fill,
            self.account.contract_size,
            position_before,
            state.position,
            state.average_entry,
        );
        result.fill_count = next_fill;
        *sequence = next_sequence;
        if let Some(probe) = work.as_deref_mut() {
            if matches!(reason, INTRABAR_FILL_STOP_LOSS | INTRABAR_FILL_TAKE_PROFIT) {
                probe.record_commands(1);
            }
            probe.record_fills(1);
        }
        *flags |= INTRABAR_FLAG_EXIT_FILLED;
        match reason {
            INTRABAR_FILL_STOP_LOSS => *flags |= INTRABAR_FLAG_STOP_FILLED,
            INTRABAR_FILL_TAKE_PROFIT => *flags |= INTRABAR_FLAG_TP_FILLED,
            INTRABAR_FILL_LIQUIDATION => {
                *flags |= INTRABAR_FLAG_LIQUIDATION;
                state.liquidated = true;
                state.liquidation_bar = t as i64;
                result.capture_multi_tp_liquidation(
                    t,
                    reference,
                    pre_fill_equity,
                    maintenance_margin,
                    state.equity,
                );
                if let Some(outcomes) = result.executed_outcomes.as_mut() {
                    outcomes.record_zero_equity_adjustment(t, state.equity);
                }
                state.equity = 0.0;
                state.residual = 0.;
            }
            _ => unreachable!("multi-TP emits only protective exits and liquidation"),
        }
        if residual == 0.0 {
            state.clear_position();
        }
        Ok(())
    }
}

pub(super) fn choose_event(event: &mut Option<(f64, i16)>, fraction: Option<f64>, index: i16) {
    if let Some(fraction) = fraction
        && event.is_none_or(|(previous, priority)| {
            fraction < previous || (fraction == previous && index < priority)
        })
    {
        *event = Some((fraction, index));
    }
}
