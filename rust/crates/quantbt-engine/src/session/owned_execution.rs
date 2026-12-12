//! Versioned owner policy on the existing FullSession financial authority.
//!
//! These lots observe committed fills. They do not admit orders, mark equity,
//! hold cash or implement another matcher. FullSession invokes the policy at
//! its actual chronological frontiers.

use std::collections::HashMap;

#[cfg(test)]
mod capacity_floor_tests;
pub(super) mod cost;
mod input_extension;
#[cfg(test)]
mod integration_tests;
mod lifecycle;
mod minimum;
mod price;
pub use minimum::{below_grid_minimum, grid_notional};
pub use price::offset_price;
mod observed_sources;
mod runtime;
mod state;
pub mod wire;
pub use state::{
    NativeOwnedExecutionV1, OwnedCycleV1, OwnedExecutionCheckpointV1, OwnedTargetResolutionV1,
};

pub const OWNED_EXECUTION_SCHEMA_V1: &str = "quantbt.native_event.owned_execution.v1";
pub const ACCOUNT_OWNER_V1: i64 = 0;
pub const DEFAULT_OWNER_LIMIT_V1: usize = 16_384;

fn capacity_tolerance_v2(capacity: f64, step: f64) -> f64 {
    let capacity = capacity.abs();
    let bits = capacity.to_bits();
    let ulp = if capacity == f64::MAX {
        capacity - f64::from_bits(bits - 1)
    } else {
        f64::from_bits(bits + 1) - capacity
    };
    if step > 0.0 {
        (8.0 * ulp).min(step * 1e-8)
    } else {
        8.0 * ulp
    }
}

/// Floor a declared budget without granting a lot through an absolute epsilon.
pub fn capacity_quantity_floor_v2(available: f64, step: f64) -> Result<f64, String> {
    if !available.is_finite() || !step.is_finite() || available < 0.0 || step < 0.0 {
        return Err("finite nonnegative capacity and lot step required".to_owned());
    }
    if step == 0.0 {
        return Ok(available);
    }
    let units = available / step;
    if !units.is_finite() || units > 9_007_199_254_740_991.0 {
        return Err("quantized capacity exceeds the exact f64 integer-count range".to_owned());
    }
    let candidate = units.round_ties_even() * step;
    if candidate.is_finite()
        && candidate <= available + capacity_tolerance_v2(candidate.max(available), step)
    {
        return Ok(candidate);
    }
    let mut lower = units.floor() * step;
    if lower > available + capacity_tolerance_v2(lower.max(available), step) {
        lower = (units.floor() - 1.0).max(0.0) * step;
    }
    if !lower.is_finite() {
        return Err("quantized capacity cannot produce a finite quantity".to_owned());
    }
    Ok(lower)
}

/// Normalize only a declared instrument lattice, never an absolute dust epsilon.
pub fn normalize_quantity_v1(value: f64, step: f64) -> Result<f64, String> {
    if !value.is_finite() || !step.is_finite() || step < 0.0 {
        return Err("finite quantity and nonnegative instrument step required".to_owned());
    }
    if step == 0.0 {
        return Ok(value);
    }
    let units = (value / step).round();
    let actual = units * step;
    if !actual.is_finite()
        || (actual - value).abs() > (1e-12 * actual.abs().max(value.abs())).max(step * 1e-8)
    {
        return Err("committed quantity is outside its declared lot lattice".to_owned());
    }
    Ok(if units == 0.0 { 0.0 } else { actual })
}

#[must_use]
pub fn updated_entry_basis_v1(before: f64, basis: f64, added: f64, price: f64, after: f64) -> f64 {
    if before == 0.0 {
        price
    } else {
        basis + (price - basis) * (added.abs() / after.abs())
    }
}

pub fn target_limit_price_v1(price: f64, side: i8, offset: f64) -> Result<f64, String> {
    let actual = offset_price(price, -f64::from(side) * offset, true);
    if !price.is_finite()
        || price <= 0.0
        || ![-1, 1].contains(&side)
        || !offset.is_finite()
        || !(0.0..1.0).contains(&offset)
        || !actual.is_finite()
        || actual <= 0.0
    {
        return Err("target limit price arithmetic overflow or underflow".to_owned());
    }
    Ok(actual)
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedProtectionPolicyV1 {
    pub take_profit_pct: Option<f64>,
    pub stop_loss_pct: Option<f64>,
    pub adopt_inventory: bool,
    pub allow_reversal: bool,
    pub refill_after_partial_tp: bool,
}

impl OwnedProtectionPolicyV1 {
    pub fn validate(&self) -> Result<(), String> {
        if self.take_profit_pct.is_none() && self.stop_loss_pct.is_none() {
            return Err("owned policy requires percentage protection".to_owned());
        }
        for pct in [self.take_profit_pct, self.stop_loss_pct]
            .into_iter()
            .flatten()
        {
            if !pct.is_finite() || pct <= 0.0 || pct >= 1.0 {
                return Err("owned protection percentages must be in (0,1)".to_owned());
            }
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum OwnedOrderRoleV1 {
    Plain,
    Entry,
    TakeProfit,
    StopLoss,
    Target,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum TargetBasisV1 {
    Units,
    Notional,
    Weight,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedTargetV1 {
    pub value: f64,
    pub basis: TargetBasisV1,
    pub limit_offset_pct: Option<f64>,
}

impl OwnedTargetV1 {
    pub fn validate(&self) -> Result<(), String> {
        if !self.value.is_finite()
            || self
                .limit_offset_pct
                .is_some_and(|p| !p.is_finite() || !(0.0..1.0).contains(&p))
        {
            return Err("finite target and limit offset in [0,1) required".to_owned());
        }
        Ok(())
    }
}

/// Nonfinancial source metadata; a source index cannot change meaning in a run.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedCommandPolicyV1 {
    pub source_index: i64,
    pub owner: i64,
    pub role: OwnedOrderRoleV1,
    pub close_group_on_flat: bool,
    pub exclusive_symbol: bool,
    pub protection: Option<OwnedProtectionPolicyV1>,
    pub target: Option<OwnedTargetV1>,
}

impl OwnedCommandPolicyV1 {
    pub fn validate(&self) -> Result<(), String> {
        if self.source_index < 0 || self.owner < 0 {
            return Err("nonnegative source and owner identities required".to_owned());
        }
        if let Some(policy) = &self.protection {
            policy.validate()?;
        }
        if (matches!(
            self.role,
            OwnedOrderRoleV1::Entry | OwnedOrderRoleV1::TakeProfit | OwnedOrderRoleV1::StopLoss
        ) || self.exclusive_symbol)
            && self.protection.is_none()
        {
            return Err(
                "managed role/exclusivity requires an explicit protection policy".to_owned(),
            );
        }
        if let Some(target) = &self.target {
            target.validate()?;
            if self.role != OwnedOrderRoleV1::Target
                || !self
                    .protection
                    .as_ref()
                    .is_some_and(|p| p.adopt_inventory && p.allow_reversal)
            {
                return Err("target requires explicit owned adoption/reversal".to_owned());
            }
        } else if self.role == OwnedOrderRoleV1::Target {
            return Err("target role requires typed sizing policy".to_owned());
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedLotV1 {
    pub owner: i64,
    pub symbol: usize,
    pub quantity: f64,
    pub basis: f64,
    #[serde(skip)]
    pub(super) cost_remainder: f64,
    pub realized: f64,
    pub fees: f64,
    pub funding: f64,
    pub terminated_mtm: f64,
    pub adjustment: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedAllocationV1 {
    pub owner: i64,
    pub quantity: f64,
    pub gross: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedFillFactV1 {
    pub bar: usize,
    pub order_id: i64,
    pub owner: i64,
    pub symbol: usize,
    pub quantity: f64,
    pub price: f64,
    pub fee: f64,
    pub allocations: Vec<OwnedAllocationV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedLotMarkV1 {
    pub lot: OwnedLotV1,
    pub unrealized: f64,
    pub net_pnl: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedMarkV1 {
    pub bar: usize,
    pub rows: Vec<OwnedLotMarkV1>,
    pub total_net_pnl: f64,
    pub account_pnl: f64,
}

/// Owner-first then insertion-order NETTING allocations from actual executions.
#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub struct NativeOwnerBookV1 {
    steps: Vec<f64>,
    multipliers: Vec<f64>,
    quantity_scales: Vec<f64>,
    indices: HashMap<(i64, usize), usize>,
    pub lots: Vec<OwnedLotV1>,
    pub fills: Vec<OwnedFillFactV1>,
    pub marks: Vec<OwnedMarkV1>,
    pub fill_count: usize,
    pub enabled: bool,
    pub activation_fill_count: Option<usize>,
    pub retain_details: bool,
    pub limit: usize,
}

/// Current lots and history cursors; never clone the historical fill/mark tape.
#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub struct OwnerBookCheckpointV1 {
    lots: Vec<OwnedLotV1>,
    quantity_scales: Vec<f64>,
    fills_len: usize,
    marks_len: usize,
    last_mark: Option<OwnedMarkV1>,
    fill_count: usize,
    enabled: bool,
    activation_fill_count: Option<usize>,
}

impl NativeOwnerBookV1 {
    fn validate_checkpoint_shape(&self, symbols: usize, owners: usize) -> Result<(), String> {
        if self.steps.len() != symbols
            || self.multipliers.len() != symbols
            || self.quantity_scales.len() != symbols
            || self.lots.len() > self.limit
            || self.fills.len() > self.limit
            || self.marks.len() > self.limit
            || self.indices.len() != self.lots.len()
            || self.fills.len() > self.fill_count
            || self
                .activation_fill_count
                .is_some_and(|n| n > self.fill_count)
            || self
                .quantity_scales
                .iter()
                .any(|v| !v.is_finite() || *v < 0.0)
            || self.lots.iter().enumerate().any(|(i, l)| {
                l.symbol >= symbols
                    || l.owner < 0
                    || l.owner as usize >= owners
                    || self.indices.get(&(l.owner, l.symbol)) != Some(&i)
                    || [
                        l.quantity,
                        l.basis,
                        l.cost_remainder,
                        l.realized,
                        l.fees,
                        l.funding,
                        l.terminated_mtm,
                        l.adjustment,
                    ]
                    .iter()
                    .any(|v| !v.is_finite())
            })
            || self.fills.iter().any(|f| {
                f.symbol >= symbols
                    || f.owner < 0
                    || f.owner as usize >= owners
                    || [f.quantity, f.price, f.fee].iter().any(|v| !v.is_finite())
                    || f.quantity == 0.0
                    || f.price <= 0.0
                    || f.fee < 0.0
                    || f.allocations.iter().any(|a| {
                        a.owner < 0
                            || a.owner as usize >= owners
                            || !a.quantity.is_finite()
                            || !a.gross.is_finite()
                    })
            })
            || self.marks.iter().any(|m| {
                !m.total_net_pnl.is_finite()
                    || !m.account_pnl.is_finite()
                    || m.rows.iter().any(|r| {
                        r.lot.symbol >= symbols
                            || !r.unrealized.is_finite()
                            || !r.net_pnl.is_finite()
                    })
            })
        {
            return Err("invalid committed owner book history".to_owned());
        }
        Ok(())
    }

    fn checkpoint_configuration_matches(&self, other: &Self) -> bool {
        self.steps == other.steps
            && self.multipliers == other.multipliers
            && self.retain_details == other.retain_details
            && self.limit == other.limit
    }

    #[must_use]
    pub fn checkpoint(&self) -> OwnerBookCheckpointV1 {
        OwnerBookCheckpointV1 {
            lots: self.lots.clone(),
            quantity_scales: self.quantity_scales.clone(),
            fills_len: self.fills.len(),
            marks_len: self.marks.len(),
            last_mark: self.marks.last().cloned(),
            fill_count: self.fill_count,
            enabled: self.enabled,
            activation_fill_count: self.activation_fill_count,
        }
    }

    pub fn restore(&mut self, checkpoint: &OwnerBookCheckpointV1) {
        self.lots.clone_from(&checkpoint.lots);
        self.quantity_scales.clone_from(&checkpoint.quantity_scales);
        self.indices.clear();
        for (index, lot) in self.lots.iter().enumerate() {
            self.indices.insert((lot.owner, lot.symbol), index);
        }
        self.fills.truncate(checkpoint.fills_len);
        self.marks.truncate(checkpoint.marks_len);
        if let Some(mark) = &checkpoint.last_mark
            && let Some(last) = self.marks.last_mut()
        {
            *last = mark.clone();
        }
        self.fill_count = checkpoint.fill_count;
        self.enabled = checkpoint.enabled;
        self.activation_fill_count = checkpoint.activation_fill_count;
    }

    pub fn new(
        steps: Vec<f64>,
        multipliers: Vec<f64>,
        retain_details: bool,
        limit: usize,
    ) -> Result<Self, String> {
        if steps.is_empty()
            || steps.len() != multipliers.len()
            || limit == 0
            || steps.iter().any(|x| !x.is_finite() || *x < 0.0)
            || multipliers.iter().any(|x| !x.is_finite() || *x <= 0.0)
        {
            return Err(
                "aligned finite instrument steps/multipliers and a positive owner bound required"
                    .to_owned(),
            );
        }
        let symbols = steps.len();
        Ok(Self {
            steps,
            multipliers,
            quantity_scales: vec![0.0; symbols],
            indices: HashMap::new(),
            lots: Vec::new(),
            fills: Vec::new(),
            marks: Vec::new(),
            fill_count: 0,
            enabled: false,
            activation_fill_count: None,
            retain_details,
            limit,
        })
    }

    pub fn enable(&mut self) {
        if !self.enabled {
            self.enabled = true;
            self.activation_fill_count = Some(self.fill_count);
        }
    }

    pub fn reset(&mut self) {
        self.indices.clear();
        self.lots.clear();
        self.fills.clear();
        self.marks.clear();
        self.quantity_scales.fill(0.0);
        self.fill_count = 0;
        self.enabled = false;
        self.activation_fill_count = None;
    }

    #[must_use]
    pub fn quantity(&self, owner: i64, symbol: usize) -> f64 {
        self.indices
            .get(&(owner, symbol))
            .map_or(0.0, |index| self.lots[*index].quantity)
    }

    #[must_use]
    pub fn basis(&self, owner: i64, symbol: usize) -> f64 {
        self.indices
            .get(&(owner, symbol))
            .map_or(0.0, |index| self.lots[*index].basis)
    }

    pub fn check_fill_capacity(&self, owner: i64, symbol: usize) -> Result<(), String> {
        if owner < 0 || symbol >= self.steps.len() {
            return Err("owned fill identity outside instrument/owner domain".to_owned());
        }
        if (!self.indices.contains_key(&(owner, symbol)) && self.lots.len() >= self.limit)
            || (self.enabled && self.retain_details && self.fills.len() >= self.limit)
        {
            return Err("native owner inventory/detail capacity exceeded before fill".to_owned());
        }
        Ok(())
    }

    fn ensure_lot(&mut self, owner: i64, symbol: usize) -> usize {
        if let Some(index) = self.indices.get(&(owner, symbol)) {
            return *index;
        }
        let index = self.lots.len();
        self.lots.push(OwnedLotV1 {
            owner,
            symbol,
            ..OwnedLotV1::default()
        });
        self.indices.insert((owner, symbol), index);
        index
    }

    #[allow(clippy::too_many_arguments)]
    pub fn fill(
        &mut self,
        bar: usize,
        order_id: i64,
        owner: i64,
        symbol: usize,
        delta: f64,
        price: f64,
        fee: f64,
    ) -> Result<(), String> {
        self.check_fill_capacity(owner, symbol)?;
        let step = self.steps[symbol];
        normalize_quantity_v1(delta, step)?;
        if delta == 0.0 || !price.is_finite() || price <= 0.0 || !fee.is_finite() || fee < 0.0 {
            return Err(
                "finite positive execution price/quantity and nonnegative fee required".to_owned(),
            );
        }
        let own = self.ensure_lot(owner, symbol);
        self.lots[own].fees += fee;
        self.quantity_scales[symbol] = self.quantity_scales[symbol].max(delta.abs());
        let mut remaining = delta;
        let mut allocations = Vec::new();
        let keys = std::iter::once(own)
            .chain((0..self.lots.len()).filter(|index| *index != own))
            .collect::<Vec<_>>();
        for index in keys {
            let lot = &mut self.lots[index];
            if remaining == 0.0
                || lot.symbol != symbol
                || lot.quantity == 0.0
                || lot.quantity.signum() == remaining.signum()
            {
                continue;
            }
            let closed = remaining.abs().min(lot.quantity.abs());
            let signed = closed.copysign(remaining);
            let gross = cost::reduce(
                lot.quantity,
                lot.basis,
                &mut lot.cost_remainder,
                closed,
                price,
                self.multipliers[symbol],
                lot.realized,
            );
            lot.realized += gross;
            lot.quantity = normalize_quantity_v1(lot.quantity + signed, step)?;
            remaining = normalize_quantity_v1(remaining - signed, step)?;
            if lot.quantity == 0.0 {
                lot.basis = 0.0;
                lot.cost_remainder = 0.0;
            }
            allocations.push(OwnedAllocationV1 {
                owner: lot.owner,
                quantity: signed,
                gross,
            });
        }
        if remaining != 0.0 {
            let lot = &mut self.lots[own];
            let after = normalize_quantity_v1(lot.quantity + remaining, step)?;
            let basis = updated_entry_basis_v1(lot.quantity, lot.basis, remaining, price, after);
            lot.cost_remainder = cost::add(
                lot.quantity,
                lot.basis,
                lot.cost_remainder,
                remaining,
                price,
                basis,
            );
            lot.basis = basis;
            lot.quantity = after;
            allocations.push(OwnedAllocationV1 {
                owner,
                quantity: remaining,
                gross: 0.0,
            });
        }
        if self.enabled && self.retain_details {
            self.fills.push(OwnedFillFactV1 {
                bar,
                order_id,
                owner,
                symbol,
                quantity: delta,
                price,
                fee,
                allocations,
            });
        }
        self.fill_count += 1;
        Ok(())
    }

    pub fn funding(&mut self, symbol: usize, cost: f64) -> Result<(), String> {
        if symbol >= self.steps.len() || !cost.is_finite() {
            return Err("finite aligned funding cost required".to_owned());
        }
        let active = self
            .lots
            .iter()
            .enumerate()
            .filter(|(_, lot)| lot.symbol == symbol && lot.quantity != 0.0)
            .map(|(i, _)| i)
            .collect::<Vec<_>>();
        let total = active.iter().map(|i| self.lots[*i].quantity).sum::<f64>();
        if total == 0.0 {
            return if cost == 0.0 {
                Ok(())
            } else {
                Err("funding without actual owned entitlement".to_owned())
            };
        }
        let mut assigned = 0.0;
        let mut updates = Vec::with_capacity(active.len());
        for (offset, index) in active.iter().enumerate() {
            let amount = if offset + 1 == active.len() {
                cost - assigned
            } else {
                cost * self.lots[*index].quantity / total
            };
            let updated = self.lots[*index].funding + amount;
            assigned += amount;
            if !updated.is_finite() || !assigned.is_finite() {
                return Err("owned funding arithmetic overflow".to_owned());
            }
            updates.push((*index, updated));
        }
        for (index, updated) in updates {
            self.lots[index].funding = updated;
        }
        Ok(())
    }

    pub fn terminate(&mut self, prices: &[f64], pre_equity: f64) -> Result<(), String> {
        if prices.len() != self.steps.len()
            || prices.iter().any(|p| !p.is_finite() || *p <= 0.0)
            || !pre_equity.is_finite()
        {
            return Err("actual finite termination prices/equity required".to_owned());
        }
        let active = self
            .lots
            .iter()
            .enumerate()
            .filter(|(_, lot)| lot.quantity != 0.0)
            .map(|(i, lot)| {
                (
                    i,
                    (lot.quantity * prices[lot.symbol] * self.multipliers[lot.symbol]).abs(),
                )
            })
            .collect::<Vec<_>>();
        let total = active.iter().map(|(_, w)| *w).sum::<f64>();
        if total == 0.0 {
            self.check_fill_capacity(ACCOUNT_OWNER_V1, 0)?;
            let index = self.ensure_lot(ACCOUNT_OWNER_V1, 0);
            self.lots[index].adjustment -= pre_equity;
            return Ok(());
        }
        let mut assigned = 0.0;
        for (offset, (index, weight)) in active.iter().enumerate() {
            let lot = &mut self.lots[*index];
            lot.terminated_mtm += cost::mark(
                lot.quantity,
                lot.basis,
                lot.cost_remainder,
                prices[lot.symbol],
                self.multipliers[lot.symbol],
            );
            let amount = if offset + 1 == active.len() {
                -pre_equity - assigned
            } else {
                -pre_equity * weight / total
            };
            lot.adjustment += amount;
            assigned += amount;
            lot.quantity = 0.0;
            lot.basis = 0.0;
            lot.cost_remainder = 0.0;
        }
        Ok(())
    }

    pub fn snapshot(
        &self,
        bar: usize,
        prices: &[f64],
        positions: &[f64],
        account_pnl: f64,
    ) -> Result<OwnedMarkV1, String> {
        if prices.len() != self.steps.len()
            || positions.len() != prices.len()
            || !account_pnl.is_finite()
            || prices.iter().any(|p| !p.is_finite() || *p <= 0.0)
        {
            return Err("aligned actual account mark required".to_owned());
        }
        let mut quantities = vec![0.0; prices.len()];
        let mut rows = Vec::with_capacity(self.lots.len());
        let mut owner_total = crate::chronology::SimultaneousSum::default();
        for lot in &self.lots {
            let unrealized = cost::mark(
                lot.quantity,
                lot.basis,
                lot.cost_remainder,
                prices[lot.symbol],
                self.multipliers[lot.symbol],
            );
            let net_pnl = lot.realized + unrealized + lot.terminated_mtm - lot.fees - lot.funding
                + lot.adjustment;
            if !unrealized.is_finite() || !net_pnl.is_finite() {
                return Err("native owner PnL arithmetic overflow".to_owned());
            }
            quantities[lot.symbol] += lot.quantity;
            owner_total.add(net_pnl);
            rows.push(OwnedLotMarkV1 {
                lot: OwnedLotV1 {
                    cost_remainder: 0.,
                    ..lot.clone()
                },
                unrealized,
                net_pnl,
            });
        }
        for (symbol, (actual, expected)) in quantities.iter().zip(positions).enumerate() {
            let scale = self.quantity_scales[symbol]
                .max(actual.abs())
                .max(expected.abs());
            if !expected.is_finite()
                || (actual - expected).abs()
                    > 8.0 * f64::EPSILON * scale + self.steps[symbol] * 1e-8
            {
                return Err("native owner quantities do not reconcile to account".to_owned());
            }
        }
        let pnl = owner_total.total();
        if !pnl.is_finite()
            || (pnl - account_pnl).abs() > 1e-9 + 1e-10 * pnl.abs().max(account_pnl.abs())
        {
            return Err("native owner PnL does not reconcile to account NAV".to_owned());
        }
        Ok(OwnedMarkV1 {
            bar,
            rows,
            total_net_pnl: pnl,
            account_pnl,
        })
    }

    pub fn record(
        &mut self,
        bar: usize,
        prices: &[f64],
        positions: &[f64],
        account_pnl: f64,
    ) -> Result<(), String> {
        if !self.enabled || !self.retain_details {
            return Ok(());
        }
        let mark = self.snapshot(bar, prices, positions, account_pnl)?;
        if self.marks.last().is_some_and(|m| m.bar == bar) {
            *self.marks.last_mut().unwrap() = mark;
        } else {
            if self.marks.len() >= self.limit {
                return Err("native owner mark capacity exceeded".to_owned());
            }
            self.marks.push(mark);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests;
