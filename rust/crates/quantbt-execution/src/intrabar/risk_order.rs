//! Opt-in chronological scalar brackets on the existing intrabar account owner.

use super::multi_tp_walk::choose_event;
use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum IntrabarRiskOrderPolicyV1 {
    LegacyProtectionFirstV1 = 1,
    ChronologicalPathV1 = 2,
}

impl TryFrom<u8> for IntrabarRiskOrderPolicyV1 {
    type Error = String;

    fn try_from(code: u8) -> Result<Self, String> {
        match code {
            1 => Ok(Self::LegacyProtectionFirstV1),
            2 => Ok(Self::ChronologicalPathV1),
            _ => Err(
                "intrabar risk order policy must be 1 (legacy) or 2 (chronological path v1)"
                    .to_owned(),
            ),
        }
    }
}

impl IntrabarRiskOrderPolicyV1 {
    pub const fn name(self) -> &'static str {
        match self {
            Self::LegacyProtectionFirstV1 => "legacy_protection_first_v1",
            Self::ChronologicalPathV1 => "chronological_path_v1",
        }
    }
}

impl IntrabarRequestV1 {
    pub fn with_risk_order_policy(
        mut self,
        policy: IntrabarRiskOrderPolicyV1,
    ) -> Result<Self, String> {
        if policy == IntrabarRiskOrderPolicyV1::ChronologicalPathV1
            && (!matches!(
                self.contract.same_bar_policy,
                INTRABAR_SAME_BAR_OHLC_PATH | INTRABAR_SAME_BAR_OLHC_PATH
            ) || self.entry_margin_policy != IntrabarEntryMarginPolicyV1::PostEntryFeeV1)
        {
            return Err(
                "chronological_path_v1 requires explicit OHLC/OLHC and post_entry_fee_v1 admission"
                    .to_owned(),
            );
        }
        self.risk_order_policy = policy;
        self.refresh_policy_fingerprint();
        Ok(self)
    }

    pub const fn risk_order_policy(&self) -> IntrabarRiskOrderPolicyV1 {
        self.risk_order_policy
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn advance_ordered_risk_bar(
        &self,
        t: usize,
        state: &mut IntrabarStateV1,
        last_ref: &mut f64,
        flags: &mut u32,
        bar_fee: &mut f64,
        bar_funding: &mut f64,
        sequence: &mut i64,
        result: &mut IntrabarExecutionResultV1,
        work: &mut Option<&mut ExecutionWorkProbeV1>,
    ) -> Result<bool, String> {
        if [state.active_stop, state.active_take_profit]
            .iter()
            .any(|price| !price.is_nan() && (!price.is_finite() || *price <= 0.0))
        {
            return Err(
                "chronological_path_v1 resolved protection must be positive and finite or absent"
                    .to_owned(),
            );
        }
        let open = self.open(t);
        let close = self.close(t);
        let side = sign(state.position);
        let tick = self.account.tick_size;
        // New entries own their actual fill basis, not the opening reference.
        self.multi_tp_mark(state, last_ref, open)?;
        let stop_hit = state.active_stop.is_finite()
            && state.active_stop > 0.0
            && if side > 0 {
                snap_protective_touch(self.low(t), state.active_stop, tick) <= state.active_stop
            } else {
                snap_protective_touch(self.high(t), state.active_stop, tick) >= state.active_stop
            };
        let tp_hit = state.active_take_profit.is_finite()
            && state.active_take_profit > 0.0
            && if side > 0 {
                snap_protective_touch(self.high(t), state.active_take_profit, tick)
                    >= state.active_take_profit
            } else {
                snap_protective_touch(self.low(t), state.active_take_profit, tick)
                    <= state.active_take_profit
            };
        if stop_hit && tp_hit && *flags & INTRABAR_FLAG_AMBIGUOUS == 0 {
            *flags |= INTRABAR_FLAG_AMBIGUOUS;
            result.ambiguity_count += 1;
            result.record_ambiguity(t as i64, self.contract.same_bar_policy);
        }
        if self.multi_tp_risk_at_point(t, state, open, flags, bar_fee, sequence, result, work)? {
            return Ok(false);
        }
        let points = if self.contract.same_bar_policy == INTRABAR_SAME_BAR_OHLC_PATH {
            [open, open, self.high(t), self.low(t), close]
        } else {
            [open, open, self.low(t), self.high(t), close]
        };
        for segment in 0..4 {
            let end = points[segment + 1];
            let mut event = self.ordered_risk_event(state, *last_ref, end)?;
            // The extra opening point admits gap protection after opening funding.
            // At close: price risk, settlement, risk, then endpoint protection.
            let close_boundary = segment == 3
                && (event.is_none()
                    || event.is_some_and(|(fraction, _)| fraction == 1.0)
                    || *last_ref == end);
            if close_boundary {
                self.multi_tp_mark(state, last_ref, end)?;
                if self
                    .multi_tp_risk_at_point(t, state, end, flags, bar_fee, sequence, result, work)?
                {
                    return Ok(false);
                }
                self.multi_tp_close_funding(t, state, end, flags, bar_funding, result)?;
                if self
                    .multi_tp_risk_at_point(t, state, end, flags, bar_fee, sequence, result, work)?
                {
                    return Ok(false);
                }
                event = self.ordered_risk_event(state, end, end)?;
            }
            let Some((fraction, priority)) = event else {
                if !close_boundary {
                    self.multi_tp_mark(state, last_ref, end)?;
                }
                continue;
            };
            let reference = if fraction == 0.0 {
                *last_ref
            } else if fraction == 1.0 {
                end
            } else {
                *last_ref + (end - *last_ref) * fraction
            };
            if !close_boundary {
                self.multi_tp_mark(state, last_ref, reference)?;
            }
            let (price, reason) = if priority == -2 {
                (
                    self.market_price(reference, -side),
                    INTRABAR_FILL_LIQUIDATION,
                )
            } else if priority == -1 {
                (self.market_price(reference, -side), INTRABAR_FILL_STOP_LOSS)
            } else {
                let target = state.active_take_profit;
                let price = if segment == 0
                    && self.contract.take_profit_gap_policy == INTRABAR_TP_OPEN_PRICE_IMPROVEMENT
                {
                    let improved = quantize_price(open, -side, self.account.tick_size);
                    if side > 0 {
                        improved.max(target)
                    } else {
                        improved.min(target)
                    }
                } else {
                    target
                };
                (price, INTRABAR_FILL_TAKE_PROFIT)
            };
            let qty = state.position.abs();
            self.multi_tp_fill(
                t, state, reference, qty, price, 0.0, reason, -1, flags, bar_fee, sequence, result,
                work,
            )?;
            return Ok(reason != INTRABAR_FILL_LIQUIDATION);
        }
        Ok(false)
    }

    fn ordered_risk_event(
        &self,
        state: &IntrabarStateV1,
        start: f64,
        end: f64,
    ) -> Result<Option<(f64, i16)>, String> {
        let side = sign(state.position);
        let mut event = self
            .multi_tp_risk_fraction(state, start, end)?
            .map(|fraction| (fraction, -2));
        for (threshold, at_or_above, priority) in [
            (state.active_stop, side < 0, -1),
            (state.active_take_profit, side > 0, 0),
        ] {
            if threshold.is_finite() && threshold > 0.0 {
                choose_event(
                    &mut event,
                    protective_crossing(
                        start,
                        end,
                        threshold,
                        at_or_above,
                        self.account.tick_size,
                    )?,
                    priority,
                );
            }
        }
        Ok(event)
    }
}
