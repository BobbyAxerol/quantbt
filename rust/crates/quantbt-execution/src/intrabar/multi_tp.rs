//! Immutable contingent intent and actual-entry quotas for the existing owner.

use quantbt_domain::contingent_contract::{
    LevelSpecV1, QuantitySpecV1, allocate_targets_v1, resolve_level_v1,
};
use quantbt_domain::quantity_contract::{RoundingMode, round_ratio_count};

use super::*;

const MAX_EXACT_COUNT: i64 = 1_i64 << 53;

#[derive(Clone, Copy, Debug)]
pub struct MultiTpTargetV1 {
    pub level: LevelSpecV1,
    pub quantity: QuantitySpecV1,
    pub rounding: RoundingMode,
}

#[derive(Clone, Debug)]
pub struct IntrabarMultiTpPlanV1 {
    rows: Vec<Vec<MultiTpTargetV1>>,
}

impl IntrabarMultiTpPlanV1 {
    pub fn new(rows: Vec<Vec<MultiTpTargetV1>>) -> Result<Self, String> {
        let width = rows.first().map_or(0, Vec::len);
        if !(1..=64).contains(&width) || rows.iter().any(|row| row.len() != width) {
            return Err("multi-TP requires nonempty rows with fixed target count 1..64".to_owned());
        }
        for row in &rows {
            let mut shares = Vec::new();
            for target in row {
                match target.level {
                    LevelSpecV1::AbsoluteTicks(value) | LevelSpecV1::DistanceTicks(value) => {
                        positive_count(value)?;
                    }
                    LevelSpecV1::Fraction {
                        numerator,
                        denominator,
                    } => {
                        positive_count(numerator)?;
                        positive_count(denominator)?;
                    }
                }
                match target.quantity {
                    QuantitySpecV1::FixedLots(value) => {
                        positive_count(value)?;
                    }
                    share @ QuantitySpecV1::Share { .. } => shares.push(share),
                }
            }
            // Validate exact share totals without assigning hypothetical fixed quotas.
            if !shares.is_empty() {
                allocate_targets_v1(1, &shares).map_err(|error| error.to_string())?;
            }
        }
        Ok(Self { rows })
    }

    pub(super) fn mix_fingerprint(&self, base: [u8; 32]) -> [u8; 32] {
        let mut state = [0_u64; 4];
        for (index, word) in state.iter_mut().enumerate() {
            let mut bytes = [0_u8; 8];
            bytes.copy_from_slice(&base[index * 8..index * 8 + 8]);
            *word = u64::from_le_bytes(bytes);
        }
        fingerprint_push(&mut state, b"quantbt-intrabar-multi-tp-v1");
        fingerprint_push(&mut state, &(self.rows.len() as u64).to_le_bytes());
        fingerprint_push(&mut state, &(self.rows[0].len() as u64).to_le_bytes());
        for target in self.rows.iter().flatten() {
            let (kind, numerator, denominator) = match target.level {
                LevelSpecV1::AbsoluteTicks(value) => (0, value, 1),
                LevelSpecV1::DistanceTicks(value) => (1, value, 1),
                LevelSpecV1::Fraction {
                    numerator,
                    denominator,
                } => (2, numerator, denominator),
            };
            fingerprint_push(&mut state, &[kind]);
            fingerprint_push(&mut state, &numerator.to_le_bytes());
            fingerprint_push(&mut state, &denominator.to_le_bytes());
            let (kind, numerator, denominator) = match target.quantity {
                QuantitySpecV1::FixedLots(value) => (0, value, 1),
                QuantitySpecV1::Share {
                    numerator,
                    denominator,
                } => (1, numerator, denominator),
            };
            fingerprint_push(&mut state, &[kind]);
            fingerprint_push(&mut state, &numerator.to_le_bytes());
            fingerprint_push(&mut state, &denominator.to_le_bytes());
            let rounding = match target.rounding {
                RoundingMode::Exact => 0,
                RoundingMode::Floor => 1,
                RoundingMode::Ceiling => 2,
                RoundingMode::TowardZero => 3,
                RoundingMode::HalfEven => 4,
            };
            fingerprint_push(&mut state, &[rounding]);
        }
        let mut bytes = [0_u8; 32];
        for (index, word) in state.iter().enumerate() {
            bytes[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
        }
        bytes
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct MultiTpTerminalV1 {
    pub active: bool,
    pub initial_lots: i64,
    pub remaining_lots: i64,
    pub runner_initial_lots: i64,
    pub unfilled_target_lots: Vec<i64>,
    pub active_target_lots: Vec<i64>,
    pub target_prices: Vec<f64>,
}

#[derive(Clone, Debug)]
pub(super) struct MultiTpCampaignV1 {
    pub(super) side: i8,
    pub(super) initial_lots: i64,
    pub(super) remaining_lots: i64,
    pub(super) runner_initial_lots: i64,
    pub(super) remaining_target_lots: Vec<i64>,
    pub(super) target_prices: Vec<f64>,
}

impl MultiTpCampaignV1 {
    pub(super) fn next_price(&self) -> f64 {
        self.target_prices
            .iter()
            .zip(&self.remaining_target_lots)
            .filter(|(_, lots)| **lots > 0)
            .map(|(price, _)| *price)
            .reduce(|left, right| {
                if self.side > 0 {
                    left.min(right)
                } else {
                    left.max(right)
                }
            })
            .unwrap_or(f64::NAN)
    }

    pub(super) fn terminal(&self, active: bool) -> MultiTpTerminalV1 {
        MultiTpTerminalV1 {
            active,
            initial_lots: self.initial_lots,
            remaining_lots: if active { self.remaining_lots } else { 0 },
            runner_initial_lots: self.runner_initial_lots,
            unfilled_target_lots: self.remaining_target_lots.clone(),
            active_target_lots: if active {
                self.remaining_target_lots.clone()
            } else {
                vec![0; self.remaining_target_lots.len()]
            },
            target_prices: self.target_prices.clone(),
        }
    }
}

impl IntrabarRequestV1 {
    pub fn with_multi_tp(mut self, plan: IntrabarMultiTpPlanV1) -> Result<Self, String> {
        if self.multi_tp.is_some() {
            return Err("multi-TP plan is already configured".to_owned());
        }
        if plan.rows.len() != self.market.n_bars
            || !matches!(
                self.contract.same_bar_policy,
                INTRABAR_SAME_BAR_OHLC_PATH | INTRABAR_SAME_BAR_OLHC_PATH
            )
            || !self.account.qty_step.is_finite()
            || self.account.qty_step <= 0.0
            || !self.account.tick_size.is_finite()
            || self.account.tick_size <= 0.0
            || self
                .intent
                .take_profit_value
                .iter()
                .any(|value| value.is_finite())
        {
            return Err("multi-TP requires matching rows, modeled OHLC/OLHC, positive grids and no scalar TP".to_owned());
        }
        for (side, stop) in self
            .intent
            .entry_side
            .iter()
            .zip(self.intent.stop_value.iter())
        {
            if *side != 0 && (!stop.is_finite() || *stop <= 0.0) {
                return Err(
                    "multi-TP entry signals require positive finite initial stop data".to_owned(),
                );
            }
        }
        self.multi_tp = Some(plan);
        self.entry_margin_policy = IntrabarEntryMarginPolicyV1::PostEntryFeeV1;
        self.refresh_policy_fingerprint();
        Ok(self)
    }

    pub(super) fn resolve_multi_tp_entry(
        &self,
        signal_bar: usize,
        side: i8,
        qty: f64,
        price: f64,
        stop: f64,
    ) -> Result<Option<MultiTpCampaignV1>, String> {
        let Some(plan) = self.multi_tp.as_ref() else {
            return Ok(None);
        };
        let row = plan
            .rows
            .get(signal_bar)
            .ok_or_else(|| "multi-TP signal row is out of bounds".to_owned())?;
        if !matches!(side, -1 | 1)
            || !stop.is_finite()
            || stop <= 0.0
            || (side > 0 && stop >= price)
            || (side < 0 && stop <= price)
        {
            return Err(
                "multi-TP initial stop must be positive and adverse to the actual entry".to_owned(),
            );
        }
        let actual_lots = grid_count(qty, self.account.qty_step)?;
        let entry_ticks = grid_count(price, self.account.tick_size)?;
        let quantities: Vec<_> = row.iter().map(|target| target.quantity).collect();
        let allocation =
            allocate_targets_v1(actual_lots, &quantities).map_err(|error| error.to_string())?;
        let mut target_prices = Vec::with_capacity(row.len());
        for (target, lots) in row.iter().zip(&allocation.target_lots) {
            let ticks = resolve_level_v1(
                target.level,
                i128::from(entry_ticks),
                1,
                side,
                true,
                target.rounding,
            )
            .map_err(|error| error.to_string())?;
            let target_price = grid_value(ticks, self.account.tick_size)?;
            if (side > 0 && target_price < price) || (side < 0 && target_price > price) {
                return Err(
                    "multi-TP target must be favorable or equal to the actual entry".to_owned(),
                );
            }
            self.validate_multi_tp_minimum(*lots, target_price)?;
            target_prices.push(target_price);
        }
        // The existing owner permits whole-residual risk exits below entry
        // minima; a price gap must not strand that exposure. Target limits
        // retain their separately declared submitted-child minimum checks.
        Ok(Some(MultiTpCampaignV1 {
            side,
            initial_lots: actual_lots,
            remaining_lots: actual_lots,
            runner_initial_lots: allocation.runner_lots,
            remaining_target_lots: allocation.target_lots,
            target_prices,
        }))
    }

    fn validate_multi_tp_minimum(&self, lots: i64, price: f64) -> Result<(), String> {
        if lots == 0 {
            return Ok(());
        }
        let qty = grid_value(lots, self.account.qty_step)?;
        let notional = qty * price * self.account.contract_size;
        if !notional.is_finite()
            || super::below_grid_minimum(qty, self.account.qty_step, 1.0, 1.0, self.account.min_qty)
            || super::below_grid_minimum(
                qty,
                self.account.qty_step,
                price,
                self.account.contract_size,
                self.account.min_notional,
            )
        {
            return Err(
                "multi-TP allocation violates the native quantity/notional minimum".to_owned(),
            );
        }
        Ok(())
    }
}

fn positive_count(value: i64) -> Result<(), String> {
    let value = round_ratio_count(i128::from(value), 1, RoundingMode::Exact)
        .map_err(|error| error.to_string())?;
    if value <= 0 {
        return Err("multi-TP specification counts must be positive".to_owned());
    }
    Ok(())
}

fn grid_count(value: f64, step: f64) -> Result<i64, String> {
    let ratio = value / step;
    let count = ratio.round();
    if !value.is_finite()
        || value <= 0.0
        || !step.is_finite()
        || step <= 0.0
        || !ratio.is_finite()
        || !count.is_finite()
        || count < 1.0
        || count > MAX_EXACT_COUNT as f64
        || count * step != value
    {
        return Err(
            "multi-TP requires an exact positive float-grid round-trip within 2^53".to_owned(),
        );
    }
    let integer = count as i64;
    if (integer > 1 && (integer - 1) as f64 * step == value)
        || (integer < MAX_EXACT_COUNT && (integer + 1) as f64 * step == value)
    {
        return Err("multi-TP float-grid value has more than one integer count".to_owned());
    }
    Ok(integer)
}

pub(super) fn grid_value(count: i64, step: f64) -> Result<f64, String> {
    if !(1..=MAX_EXACT_COUNT).contains(&count) {
        return Err("multi-TP resolved count exceeds the exact float-grid range".to_owned());
    }
    let value = count as f64 * step;
    if grid_count(value, step)? != count {
        return Err("multi-TP resolved grid value does not round-trip".to_owned());
    }
    Ok(value)
}
