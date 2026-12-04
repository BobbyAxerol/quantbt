//! Actual-fill price provenance and cumulative quotas, not exit commitments.
//! The algorithm owner filters entry reports and stages this state together with
//! child snapshots. Ingress/reconciliation errors must roll back that candidate.

use std::collections::BTreeMap;

use quantbt_domain::contingent_contract::{
    LevelSpecV1, QuantitySpecV1, allocate_targets_v1, resolve_level_v1,
};
use quantbt_domain::ids::AccountId;
use quantbt_domain::quantity_contract::{RoundingMode, checked_count};

use super::types::{
    MAXIMUM_ALGORITHM_REPORTS_V1, MAXIMUM_PROFIT_TARGETS_V1, OcoCancelV1, ProfitTargetV1,
    ProtectionActivationV1, TriggerSourceV1,
};
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use crate::orders::execution_v1::{OrderReportKindV1, OrderReportV1};

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum FillBracketAnchorV1 {
    FirstFill,
    ActivationVwap,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FillProfitTargetV1 {
    pub trigger: LevelSpecV1,
    pub limit: LevelSpecV1,
    pub quantity: QuantitySpecV1,
    pub rounding: RoundingMode,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FillBracketSpecV1 {
    pub activation: ProtectionActivationV1,
    pub anchor: FillBracketAnchorV1,
    pub oco: OcoCancelV1,
    pub source: TriggerSourceV1,
    pub stop: LevelSpecV1,
    pub stop_limit: Option<LevelSpecV1>,
    pub stop_rounding: RoundingMode,
    /// The algorithm owner validates this against its submit/deadline/template.
    pub stop_expires_at: Option<i64>,
    pub take_profits: Vec<FillProfitTargetV1>,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ResolvedFillBracketV1 {
    /// Absolute price-encoding counts, after one grid-tick rounding.
    pub stop_ticks: i64,
    pub stop_limit_ticks: Option<i64>,
    /// Frozen prices and current cumulative quotas, never new child demand.
    pub take_profits: Vec<ProfitTargetV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FillBracketFirstFillV1 {
    pub report_id: u64,
    pub order_id: u64,
    pub price_ticks: i64,
    pub lots: i64,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
}

impl FillBracketFirstFillV1 {
    fn key(self) -> (i64, u64) {
        (self.economic_at, self.report_id)
    }
}

/// Owned snapshot; later reports cannot mutate an earlier output.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FillBracketOutputV1 {
    pub spec: FillBracketSpecV1,
    pub side: i8,
    pub requested_lots: i64,
    pub known_entry_lots: i64,
    pub detail_lots: i64,
    pub activation_lots: i64,
    pub quota_basis_lots: i64,
    /// None until activation; includes independent share-floor dust.
    pub runner_lots: Option<i64>,
    pub grid_multiple: Option<i64>,
    pub activated_at: Option<i64>,
    /// Zero before activation, one at activation, then one per basis increase.
    pub revision: u64,
    /// Frozen exact price-count ratio, not grid ticks or a rounded VWAP.
    pub anchor_numerator: Option<i128>,
    pub anchor_denominator: Option<i128>,
    /// Raw sum(price encoding counts * detail lots), including later fills.
    pub price_lots_sum: i128,
    pub activation_price_lots_sum: Option<i128>,
    pub first_fill: Option<FillBracketFirstFillV1>,
    pub activation_first_fill: Option<FillBracketFirstFillV1>,
    pub detail_count: usize,
    /// May remain true after activation; frozen levels never need a new price.
    pub waiting_for_details: bool,
    pub waiting_for_grid: bool,
    pub resolved: Option<ResolvedFillBracketV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
struct EntryBasis {
    latest_key: (i64, u64),
    latest_lots: i64,
    snapshots: BTreeMap<(i64, u64), i64>,
    /// Disjoint half-open cumulative-lot intervals [start, end).
    intervals: BTreeMap<i64, i64>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FillBracketStateV1 {
    spec: FillBracketSpecV1,
    side: i8,
    requested_lots: i64,
    quantities: Vec<QuantitySpecV1>,
    identity: Option<(u64, u32, AccountId)>,
    reports: BTreeMap<u64, OrderReportV1>,
    entries: BTreeMap<u64, EntryBasis>,
    reported_entry_lots: i64,
    known_entry_lots: i64,
    detail_lots: i64,
    price_lots_sum: i128,
    detail_count: usize,
    first_fill: Option<FillBracketFirstFillV1>,
    grid_multiple: Option<i64>,
    activated_at: Option<i64>,
    activation_lots: i64,
    activation_price_lots_sum: Option<i128>,
    activation_first_fill: Option<FillBracketFirstFillV1>,
    anchor: Option<(i128, i128)>,
    quota_basis_lots: i64,
    runner_lots: Option<i64>,
    revision: u64,
    resolved: Option<ResolvedFillBracketV1>,
    reconciled_at: Option<i64>,
    parent_full: bool,
    parent_terminal: bool,
}

impl FillBracketStateV1 {
    pub(super) fn activation_first_report_id(&self) -> Option<u64> {
        self.activation_first_fill.map(|fill| fill.report_id)
    }

    pub fn new(spec: FillBracketSpecV1, side: i8, requested_lots: i64) -> FinancialResult<Self> {
        if !matches!(side, -1 | 1) || requested_lots <= 0 {
            return Err(Error::InvalidInput("fill bracket side/requested lots"));
        }
        if !(1..=MAXIMUM_PROFIT_TARGETS_V1).contains(&spec.take_profits.len()) {
            return Err(Error::InvalidInput("fill bracket requires 1..64 targets"));
        }
        validate_level(spec.stop, side, false)?;
        if let Some(level) = spec.stop_limit {
            validate_level(level, side, false)?;
        }
        let mut quantities = Vec::with_capacity(spec.take_profits.len());
        for target in &spec.take_profits {
            validate_level(target.trigger, side, true)?;
            validate_level(target.limit, side, true)?;
            if spec.activation != ProtectionActivationV1::FullFill
                && matches!(target.quantity, QuantitySpecV1::FixedLots(_))
            {
                return Err(Error::InvalidInput(
                    "fill bracket fixed targets require strict full activation",
                ));
            }
            quantities.push(target.quantity);
        }
        // Validate exact shares and requested-lot oversubscription before any
        // account is created. Activation will allocate from actual lots again.
        allocate_targets_v1(requested_lots, &quantities)?;
        Ok(Self {
            spec,
            side,
            requested_lots,
            quantities,
            identity: None,
            reports: BTreeMap::new(),
            entries: BTreeMap::new(),
            reported_entry_lots: 0,
            known_entry_lots: 0,
            detail_lots: 0,
            price_lots_sum: 0,
            detail_count: 0,
            first_fill: None,
            grid_multiple: None,
            activated_at: None,
            activation_lots: 0,
            activation_price_lots_sum: None,
            activation_first_fill: None,
            anchor: None,
            quota_basis_lots: 0,
            runner_lots: None,
            revision: 0,
            resolved: None,
            reconciled_at: None,
            parent_full: false,
            parent_terminal: false,
        })
    }

    pub fn bind_grid(&mut self, multiple: i64) -> FinancialResult<()> {
        if multiple <= 0 {
            return Err(Error::InvalidInput("fill bracket positive immutable grid"));
        }
        if self.grid_multiple.is_some_and(|old| old != multiple) {
            return Err(Error::DuplicateConflict);
        }
        self.grid_multiple = Some(multiple);
        Ok(())
    }

    /// Called only for canonical actor-eligible entry reports. The owner checks
    /// child/command membership; this module additionally binds campaign identity.
    /// Keyed retries and neighboring lot intervals avoid historical rescans.
    pub fn observe_entry_report(&mut self, report: &OrderReportV1) -> FinancialResult<()> {
        if let Some(old) = self.reports.get(&report.report_id) {
            return if old == report {
                Ok(())
            } else {
                Err(Error::DuplicateConflict)
            };
        }
        if self.reports.len() >= MAXIMUM_ALGORITHM_REPORTS_V1 || report.fees.len() > 16 {
            return Err(Error::Capacity);
        }
        if report.kind == OrderReportKindV1::Corrected || report.fill_delta_lots < 0 {
            return Err(Error::UnsupportedCorrection);
        }
        if report.available_at < report.economic_at
            || report.received_at < report.available_at
            || report.side.is_some_and(|side| side != self.side)
            || report.actual_fill_lots < 0
            || report.fill_delta_lots > report.actual_fill_lots
            || report.actual_fill_lots > self.requested_lots
        {
            return Err(Error::InvalidInput(
                "fill bracket report identity/time/lots",
            ));
        }
        if let Some((task, symbol, account)) = self.identity
            && (report.task_id.is_some_and(|value| value != task)
                || report.symbol.is_some_and(|value| value != symbol)
                || report.account.is_some_and(|value| value != account))
        {
            return Err(Error::InvalidInput("fill bracket foreign entry identity"));
        }
        let identity = match (report.task_id, report.symbol, report.account, report.side) {
            (Some(task), Some(symbol), Some(account), Some(_)) => Some((task, symbol, account)),
            _ => None,
        };
        let positive = report.fill_delta_lots > 0;
        if positive
            && (report.kind != OrderReportKindV1::Filled
                || report
                    .execution_detail_watermark
                    .is_some_and(|id| id != report.report_id)
                || report.fill_price_ticks.is_some_and(|price| price <= 0))
        {
            return Err(Error::InvalidInput(
                "fill bracket execution detail attribution",
            ));
        }
        let complete = positive
            && identity.is_some()
            && report.execution_detail_watermark == Some(report.report_id)
            && report.fill_price_ticks.is_some();
        let key = (report.available_at, report.report_id);
        let old_entry = self.entries.get(&report.order_id);
        if let Some(old) = old_entry {
            let regression_before = old
                .snapshots
                .range(..key)
                .next_back()
                .is_some_and(|(_, lots)| *lots > report.actual_fill_lots);
            let regression_after = old
                .snapshots
                .range(key..)
                .next()
                .is_some_and(|(_, lots)| *lots < report.actual_fill_lots);
            if regression_before || regression_after {
                return Err(Error::UnsupportedCorrection);
            }
        }
        let newer = old_entry.is_none_or(|old| key > old.latest_key);
        let reported_entry_lots = if newer {
            self.reported_entry_lots
                .checked_sub(old_entry.map_or(0, |old| old.latest_lots))
                .and_then(|lots| lots.checked_add(report.actual_fill_lots))
                .ok_or(Error::Overflow)?
        } else {
            self.reported_entry_lots
        };
        let mut detail_lots = self.detail_lots;
        let mut price_lots_sum = self.price_lots_sum;
        let mut first_fill = self.first_fill;
        let start = report.actual_fill_lots - report.fill_delta_lots;
        if complete {
            if let Some(old) = old_entry {
                let overlap_before = old
                    .intervals
                    .range(..=start)
                    .next_back()
                    .is_some_and(|(_, end)| *end > start);
                let overlap_after = old
                    .intervals
                    .range(start..)
                    .next()
                    .is_some_and(|(next, _)| *next < report.actual_fill_lots);
                if overlap_before || overlap_after {
                    return Err(Error::DuplicateConflict);
                }
            }
            let price = report.fill_price_ticks.ok_or(Error::InvalidInput(
                "fill bracket missing positive detail price",
            ))?;
            let product = i128::from(price)
                .checked_mul(i128::from(report.fill_delta_lots))
                .ok_or(Error::Overflow)?;
            detail_lots = detail_lots
                .checked_add(report.fill_delta_lots)
                .ok_or(Error::Overflow)?;
            price_lots_sum = price_lots_sum.checked_add(product).ok_or(Error::Overflow)?;
            let fill = FillBracketFirstFillV1 {
                report_id: report.report_id,
                order_id: report.order_id,
                price_ticks: price,
                lots: report.fill_delta_lots,
                economic_at: report.economic_at,
                available_at: report.available_at,
                received_at: report.received_at,
            };
            if first_fill.is_none_or(|old| fill.key() < old.key()) {
                first_fill = Some(fill);
            }
        }
        // Commit only after every fallible check, without cloning the journal.
        let entry = self
            .entries
            .entry(report.order_id)
            .or_insert_with(|| EntryBasis {
                latest_key: key,
                latest_lots: report.actual_fill_lots,
                snapshots: BTreeMap::new(),
                intervals: BTreeMap::new(),
            });
        entry.snapshots.insert(key, report.actual_fill_lots);
        if newer {
            entry.latest_key = key;
            entry.latest_lots = report.actual_fill_lots;
        }
        if complete {
            entry.intervals.insert(start, report.actual_fill_lots);
            self.detail_count += 1;
        }
        self.identity = self.identity.or(identity);
        self.reported_entry_lots = reported_entry_lots;
        self.detail_lots = detail_lots;
        self.price_lots_sum = price_lots_sum;
        self.first_fill = first_fill;
        self.reports.insert(report.report_id, report.clone());
        Ok(())
    }

    pub fn reconcile(
        &mut self,
        actual_entry_lots: i64,
        parent_full: bool,
        parent_terminal: bool,
        at: i64,
    ) -> FinancialResult<()> {
        if actual_entry_lots < self.known_entry_lots
            || actual_entry_lots < self.detail_lots
            || actual_entry_lots < self.reported_entry_lots
            || (self.parent_full && !parent_full)
            || (self.parent_terminal && !parent_terminal)
            || (parent_full && actual_entry_lots != self.requested_lots)
        {
            return Err(Error::UnsupportedCorrection);
        }
        if actual_entry_lots < 0 || actual_entry_lots > self.requested_lots {
            return Err(Error::InvalidInput("fill bracket actual entry lots"));
        }
        if self.reconciled_at.is_some_and(|old| at < old) {
            return Err(Error::InvalidInput(
                "fill bracket retrograde actor frontier",
            ));
        }
        let eligible = actual_entry_lots > 0
            && match self.spec.activation {
                ProtectionActivationV1::PartialFill => true,
                ProtectionActivationV1::FullFill => parent_full,
                ProtectionActivationV1::ParentTerminalWithFill => parent_terminal,
            };
        let activating = self.resolved.is_none()
            && eligible
            && self.detail_lots == actual_entry_lots
            && self.grid_multiple.is_some();
        let resizing = self.resolved.is_some() && actual_entry_lots > self.quota_basis_lots;
        if activating || resizing {
            // Complete price details gate activation only. Later canonical lot
            // counts can resize quotas against frozen levels while a price
            // detail is missing; output keeps that support gap explicit.
            let quotas = allocate_targets_v1(actual_entry_lots, &self.quantities)?;
            let anchor = if activating {
                let first = self.first_fill.ok_or(Error::InvalidInput(
                    "fill bracket complete prefix without first fill",
                ))?;
                match self.spec.anchor {
                    FillBracketAnchorV1::FirstFill => (i128::from(first.price_ticks), 1),
                    FillBracketAnchorV1::ActivationVwap => {
                        (self.price_lots_sum, i128::from(self.detail_lots))
                    }
                }
            } else {
                self.anchor
                    .ok_or(Error::InvalidInput("fill bracket missing frozen anchor"))?
            };
            let mut resolved = if activating {
                self.resolve_prices(anchor)?
            } else {
                self.resolved
                    .clone()
                    .ok_or(Error::InvalidInput("fill bracket missing frozen levels"))?
            };
            for (target, lots) in resolved.take_profits.iter_mut().zip(quotas.target_lots) {
                target.lots = lots;
            }
            let revision = self.revision.checked_add(1).ok_or(Error::Overflow)?;
            if activating {
                self.activated_at = Some(at);
                self.activation_lots = actual_entry_lots;
                self.activation_price_lots_sum = Some(self.price_lots_sum);
                self.activation_first_fill = self.first_fill;
                self.anchor = Some(anchor);
            }
            // Quotas are cumulative ceilings. The owner subtracts actual exits
            // and all working/submit/cancel-pending commitments before issuing.
            self.resolved = Some(resolved);
            self.quota_basis_lots = actual_entry_lots;
            self.runner_lots = Some(quotas.runner_lots);
            self.revision = revision;
        }
        self.known_entry_lots = actual_entry_lots;
        self.parent_full = parent_full;
        self.parent_terminal = parent_terminal;
        self.reconciled_at = Some(at);
        Ok(())
    }

    pub fn resolved(&self) -> Option<&ResolvedFillBracketV1> {
        self.resolved.as_ref()
    }

    pub fn output(&self) -> FillBracketOutputV1 {
        FillBracketOutputV1 {
            spec: self.spec.clone(),
            side: self.side,
            requested_lots: self.requested_lots,
            known_entry_lots: self.known_entry_lots,
            detail_lots: self.detail_lots,
            activation_lots: self.activation_lots,
            quota_basis_lots: self.quota_basis_lots,
            runner_lots: self.runner_lots,
            grid_multiple: self.grid_multiple,
            activated_at: self.activated_at,
            revision: self.revision,
            anchor_numerator: self.anchor.map(|anchor| anchor.0),
            anchor_denominator: self.anchor.map(|anchor| anchor.1),
            price_lots_sum: self.price_lots_sum,
            activation_price_lots_sum: self.activation_price_lots_sum,
            first_fill: self.first_fill,
            activation_first_fill: self.activation_first_fill,
            detail_count: self.detail_count,
            waiting_for_details: self.detail_lots != self.known_entry_lots,
            waiting_for_grid: self.known_entry_lots > 0 && self.grid_multiple.is_none(),
            resolved: self.resolved.clone(),
        }
    }

    fn resolve_prices(&self, anchor: (i128, i128)) -> FinancialResult<ResolvedFillBracketV1> {
        let multiple = self
            .grid_multiple
            .ok_or(Error::InvalidInput("fill bracket missing price grid"))?;
        let grid_denominator = anchor
            .1
            .checked_mul(i128::from(multiple))
            .ok_or(Error::Overflow)?;
        let level = |spec, profit, rounding| -> FinancialResult<i64> {
            let grid_ticks = resolve_level_v1(
                spec,
                anchor.0,
                grid_denominator,
                self.side,
                profit,
                rounding,
            )?;
            Ok(checked_count(
                i128::from(grid_ticks)
                    .checked_mul(i128::from(multiple))
                    .ok_or(Error::Overflow)?,
            )?)
        };
        let directional = |price: i64, profit: bool| -> FinancialResult<()> {
            let scaled = i128::from(price)
                .checked_mul(anchor.1)
                .ok_or(Error::Overflow)?;
            let upward = (self.side == 1) == profit;
            if (upward && scaled <= anchor.0) || (!upward && scaled >= anchor.0) {
                return Err(Error::InvalidInput("fill bracket rounded level direction"));
            }
            Ok(())
        };
        let stop_ticks = level(self.spec.stop, false, self.spec.stop_rounding)?;
        directional(stop_ticks, false)?;
        let stop_limit_ticks = self
            .spec
            .stop_limit
            .map(|spec| level(spec, false, self.spec.stop_rounding))
            .transpose()?;
        if let Some(limit) = stop_limit_ticks {
            directional(limit, false)?;
            if (self.side == 1 && limit > stop_ticks) || (self.side == -1 && limit < stop_ticks) {
                return Err(Error::InvalidInput("fill bracket stop-limit direction"));
            }
        }
        let mut take_profits = Vec::with_capacity(self.spec.take_profits.len());
        let mut previous = None;
        for target in &self.spec.take_profits {
            let trigger_ticks = level(target.trigger, true, target.rounding)?;
            let limit_ticks = level(target.limit, true, target.rounding)?;
            directional(trigger_ticks, true)?;
            directional(limit_ticks, true)?;
            if previous.is_some_and(|old| {
                (self.side == 1 && trigger_ticks <= old)
                    || (self.side == -1 && trigger_ticks >= old)
            }) {
                return Err(Error::InvalidInput("fill bracket target trigger order"));
            }
            take_profits.push(ProfitTargetV1 {
                trigger_ticks,
                limit_ticks,
                lots: 0,
            });
            previous = Some(trigger_ticks);
        }
        Ok(ResolvedFillBracketV1 {
            stop_ticks,
            stop_limit_ticks,
            take_profits,
        })
    }
}

fn validate_level(spec: LevelSpecV1, side: i8, profit: bool) -> FinancialResult<()> {
    let invalid = match spec {
        LevelSpecV1::AbsoluteTicks(value) | LevelSpecV1::DistanceTicks(value) => value <= 0,
        LevelSpecV1::Fraction {
            numerator,
            denominator,
        } => {
            numerator <= 0
                || denominator <= 0
                || ((side == 1) != profit && numerator >= denominator)
        }
    };
    if invalid {
        return Err(Error::InvalidInput(
            "fill bracket positive level specification",
        ));
    }
    Ok(())
}

#[cfg(test)]
mod tests;
