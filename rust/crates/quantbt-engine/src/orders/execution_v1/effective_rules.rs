//! Bounded modeled rules: selection and transition proposals, never postings.

use super::{financial::validate_binding, types::*};
use crate::account::native_currency::{FinancialErrorV1, FinancialPlanV1, FinancialResult};
use crate::orders::budget_v1::OrderFeeRuleV1;
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::collections::BTreeSet;

pub const MAX_EFFECTIVE_SCHEDULES_V1: usize = 64;
pub const MAX_FEE_TIERS_V1: usize = 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RuleFrontierV1 {
    pub effective_at: i64,
    pub available_at: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct EffectiveRuleStampV1 {
    pub revision: u64,
    pub effective_at: i64,
    pub available_at: i64,
}

impl EffectiveRuleStampV1 {
    pub fn eligible(self, frontier: RuleFrontierV1) -> bool {
        self.effective_at <= frontier.effective_at && self.available_at <= frontier.available_at
    }
}

/// One account, one native quote currency; no FX, rolling window or netting.
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FeeVolumeScopeV1 {
    pub account: AccountId,
    pub currency: CurrencyId,
}

/// Clone only for same-session checkpoint/staging, never candidate sharing.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CommittedFeeVolumeV1 {
    scope: FeeVolumeScopeV1,
    count: i64,
    next_execution_ordinal: u64,
}

impl CommittedFeeVolumeV1 {
    /// Opening volume must be independently qualified committed history.
    pub fn new(scope: FeeVolumeScopeV1, opening_count: i64) -> FinancialResult<Self> {
        if opening_count < 0 {
            return invalid("negative opening committed fee volume");
        }
        Ok(Self {
            scope,
            count: opening_count,
            next_execution_ordinal: 1,
        })
    }

    pub fn count(&self) -> i64 {
        self.count
    }
    pub fn next_execution_ordinal(&self) -> u64 {
        self.next_execution_ordinal
    }

    /// The owner supplies a NEW execution's actual gross quote-notional count.
    /// All checks precede the callback; only its successful financial commit
    /// advances volume. Output publication must happen outside this callback.
    pub fn commit_execution<T>(
        &mut self,
        ordinal: u64,
        actual_notional_count: i64,
        commit: impl FnOnce() -> FinancialResult<T>,
    ) -> FinancialResult<T> {
        if ordinal != self.next_execution_ordinal {
            return Err(FinancialErrorV1::StalePreview);
        }
        if actual_notional_count <= 0 {
            return invalid("fee volume requires positive actual execution notional");
        }
        let count = self
            .count
            .checked_add(actual_notional_count)
            .ok_or(FinancialErrorV1::Overflow)?;
        let next = ordinal.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
        let result = commit()?;
        self.count = count;
        self.next_execution_ordinal = next;
        Ok(result)
    }
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct VolumeFeeTierV1 {
    pub minimum_committed_count: i64,
    /// None inherits binding fees; Some(empty) explicitly waives this role.
    pub maker_override: Option<Vec<OrderFeeRuleV1>>,
    pub taker_override: Option<Vec<OrderFeeRuleV1>>,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct EffectiveFeeScheduleV1 {
    pub stamp: EffectiveRuleStampV1,
    pub tiers: Vec<VolumeFeeTierV1>,
}

/// Cloning preserves the frozen modeled rules within the same session.
#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
pub struct EffectiveFeeRulesV1 {
    scope: FeeVolumeScopeV1,
    volume_quantum: DecimalQuantumV1,
    schedules: Vec<EffectiveFeeScheduleV1>,
}

#[derive(Debug, Eq, PartialEq)]
pub struct SelectedOrderFeesV1<'a> {
    pub schedule_revision: u64,
    pub tier_minimum_count: i64,
    pub committed_volume_count: i64,
    pub rules: &'a [OrderFeeRuleV1],
}

impl EffectiveFeeRulesV1 {
    fn eligible_schedule(&self, frontier: RuleFrontierV1) -> Option<&EffectiveFeeScheduleV1> {
        self.schedules
            .iter()
            .rev()
            .find(|schedule| schedule.stamp.eligible(frontier))
    }

    /// Between two dispatches no fill can change the fee volume. A
    /// revision starts only once both its clocks have passed. A later
    /// effective revision already known at that instant takes precedence.
    pub(crate) fn schedule_changes(
        &self,
        after: i64,
        through: i64,
    ) -> impl Iterator<Item = i64> + '_ {
        self.schedules.iter().skip(1).filter_map(move |schedule| {
            let at = schedule.stamp.effective_at.max(schedule.stamp.available_at);
            if at <= after || at > through {
                return None;
            }
            let frontier = RuleFrontierV1 {
                effective_at: at,
                available_at: at,
            };
            self.eligible_schedule(frontier)
                .filter(|active| active.stamp.revision == schedule.stamp.revision)
                .map(|_| at)
        })
    }

    pub(crate) fn fees_vary_by_volume(&self, frontier: RuleFrontierV1) -> bool {
        self.eligible_schedule(frontier).is_some_and(|schedule| {
            schedule.tiers.windows(2).any(|tiers| {
                tiers[0].maker_override != tiers[1].maker_override
                    || tiers[0].taker_override != tiers[1].taker_override
            })
        })
    }

    pub(crate) fn inherits_binding_only(&self) -> bool {
        self.schedules
            .iter()
            .flat_map(|schedule| &schedule.tiers)
            .all(|tier| tier.maker_override.is_none() && tier.taker_override.is_none())
    }

    pub(crate) fn references_currency(&self, currency: u32) -> bool {
        self.schedules
            .iter()
            .flat_map(|schedule| &schedule.tiers)
            .any(|tier| {
                [&tier.maker_override, &tier.taker_override]
                    .into_iter()
                    .flatten()
                    .any(|rules| {
                        rules.iter().any(|fee| {
                            fee.currency == currency
                                && (fee.minimum_count != 0 || fee.rate.coefficient() != 0)
                        })
                    })
            })
    }
    pub fn new(
        scope: FeeVolumeScopeV1,
        schedules: Vec<EffectiveFeeScheduleV1>,
        plan: &FinancialPlanV1,
    ) -> FinancialResult<Self> {
        if !plan.accounts.contains(&scope.account) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        let currency = plan
            .currencies
            .get(scope.currency.0 as usize)
            .ok_or(FinancialErrorV1::UnknownCurrency)?;
        if schedules.is_empty() || schedules.len() > MAX_EFFECTIVE_SCHEDULES_V1 {
            return invalid("effective fee schedule capacity");
        }
        for (index, schedule) in schedules.iter().enumerate() {
            if index > 0 && !successor(schedules[index - 1].stamp, schedule.stamp) {
                return invalid("fee revisions/effective times must strictly increase");
            }
            if schedule.tiers.is_empty()
                || schedule.tiers.len() > MAX_FEE_TIERS_V1
                || schedule.tiers[0].minimum_committed_count != 0
            {
                return invalid("fee tiers require a zero base and bounded capacity");
            }
            for (tier_index, tier) in schedule.tiers.iter().enumerate() {
                if tier_index > 0
                    && tier.minimum_committed_count
                        <= schedule.tiers[tier_index - 1].minimum_committed_count
                {
                    return invalid("fee volume thresholds must strictly increase");
                }
                for rules in [&tier.maker_override, &tier.taker_override]
                    .into_iter()
                    .flatten()
                {
                    validate_fees(rules, plan)?;
                }
            }
        }
        Ok(Self {
            scope,
            volume_quantum: currency.quantum,
            schedules,
        })
    }

    /// The fill crossing a threshold still uses the pre-commit tier. The next
    /// eligible fill observes the increased volume, regardless of client receipt.
    pub fn select<'a>(
        &'a self,
        frontier: RuleFrontierV1,
        volume: &CommittedFeeVolumeV1,
        role: OrderLiquidityRoleV1,
        binding: &'a OrderInstrumentBindingV1,
        plan: &FinancialPlanV1,
    ) -> FinancialResult<SelectedOrderFeesV1<'a>> {
        validate_binding(binding, plan)?;
        let quote = match binding.kind {
            OrderInstrumentKindV1::Spot { quote, .. } => quote,
            OrderInstrumentKindV1::Position { instrument } => {
                plan.instruments[instrument.0 as usize].settlement
            }
        };
        if volume.scope != self.scope
            || quote != self.scope.currency
            || plan.currencies[quote.0 as usize].quantum != self.volume_quantum
        {
            return invalid("fee volume scope/native quote unit mismatch");
        }
        let schedule = self
            .eligible_schedule(frontier)
            .ok_or(FinancialErrorV1::InvalidInput(
                "no currently available effective fee schedule",
            ))?;
        let tier = schedule
            .tiers
            .iter()
            .rev()
            .find(|t| t.minimum_committed_count <= volume.count)
            .ok_or(FinancialErrorV1::InvalidInput("missing committed fee tier"))?;
        let rules = match role {
            OrderLiquidityRoleV1::Maker => tier
                .maker_override
                .as_deref()
                .unwrap_or(&binding.maker_fees),
            OrderLiquidityRoleV1::Taker => tier
                .taker_override
                .as_deref()
                .unwrap_or(&binding.taker_fees),
        };
        validate_fees(rules, plan)?;
        Ok(SelectedOrderFeesV1 {
            schedule_revision: schedule.stamp.revision,
            tier_minimum_count: tier.minimum_committed_count,
            committed_volume_count: volume.count,
            rules,
        })
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct EffectiveOrderDefinitionV1 {
    pub stamp: EffectiveRuleStampV1,
    pub display_alias: String,
    pub binding: OrderInstrumentBindingV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WorkingDefinitionPolicyV1 {
    CancelAll,
    RevalidateOrCancel,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WorkingDefinitionOrderV1 {
    pub order_id: u64,
    pub validated_definition_revision: u64,
    pub style: OrderStyleV1,
    pub demand: OrderDemandV1,
    pub filled_lots: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WorkingDefinitionActionV1 {
    Cancel {
        reason: &'static str,
    },
    /// Exact representation only; MUST still pass owner financial/risk preflight.
    Revalidate {
        style: OrderStyleV1,
        total_lots: i64,
        filled_lots: i64,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DefinitionTransitionPlanV1 {
    pub symbol: u32,
    pub from_revision: u64,
    pub to_revision: u64,
    /// Activation requires Q121-06 to preserve physical position amounts.
    pub requires_position_quantity_rebase: bool,
    pub orders: Vec<(u64, WorkingDefinitionActionV1)>,
}

/// Both plans are compiled snapshots, not mutable accounts. No activation,
/// holdings migration, reserve release, price rounding or fill rewrite occurs.
#[allow(clippy::too_many_arguments)]
pub fn plan_definition_transition(
    old: &EffectiveOrderDefinitionV1,
    new: &EffectiveOrderDefinitionV1,
    old_plan: &FinancialPlanV1,
    new_plan: &FinancialPlanV1,
    frontier: RuleFrontierV1,
    policy: WorkingDefinitionPolicyV1,
    working: &[WorkingDefinitionOrderV1],
    maximum_working_orders: usize,
) -> FinancialResult<DefinitionTransitionPlanV1> {
    if !successor(old.stamp, new.stamp)
        || !old.stamp.eligible(frontier)
        || !new.stamp.eligible(frontier)
    {
        return invalid("definition transition unavailable or non-increasing");
    }
    if old.binding.symbol != new.binding.symbol || old.binding.kind != new.binding.kind {
        return invalid("unsupported economic identity change; requires Q121-06 migration");
    }
    validate_plan_change(&old.binding, old_plan, new_plan)?;
    for (definition, plan) in [(old, old_plan), (new, new_plan)] {
        if definition.stamp.revision != definition.binding.definition_revision
            || definition.display_alias.trim().is_empty()
            || definition.display_alias.len() > 256
        {
            return invalid("definition revision/alias mismatch");
        }
        validate_binding(&definition.binding, plan)?;
    }
    if working.len() > maximum_working_orders {
        return Err(FinancialErrorV1::Capacity);
    }
    let mut ids = BTreeSet::new();
    let mut orders = Vec::with_capacity(working.len());
    for order in working {
        if !ids.insert(order.order_id)
            || order.validated_definition_revision != old.stamp.revision
            || order.filled_lots < 0
            || matches!(order.style, OrderStyleV1::Limit { price_ticks } if price_ticks <= 0)
        {
            return invalid("duplicate/stale/invalid working definition order");
        }
        match order.demand {
            OrderDemandV1::Lots(total) if total <= order.filled_lots => {
                return invalid("working order has no positive leaves");
            }
            OrderDemandV1::Quote { count, .. } if count <= 0 => {
                return invalid("invalid working quote demand");
            }
            _ => (),
        }
        let action = match policy {
            WorkingDefinitionPolicyV1::CancelAll => WorkingDefinitionActionV1::Cancel {
                reason: "definition policy cancels working order",
            },
            WorkingDefinitionPolicyV1::RevalidateOrCancel => {
                revalidate_order(order, &old.binding, &new.binding)?
            }
        };
        orders.push((order.order_id, action));
    }
    Ok(DefinitionTransitionPlanV1 {
        symbol: old.binding.symbol,
        from_revision: old.stamp.revision,
        to_revision: new.stamp.revision,
        requires_position_quantity_rebase: matches!(
            old.binding.kind,
            OrderInstrumentKindV1::Position { .. }
        ) && old.binding.quantity_quantum
            != new.binding.quantity_quantum,
        orders,
    })
}

fn revalidate_order(
    order: &WorkingDefinitionOrderV1,
    old: &OrderInstrumentBindingV1,
    new: &OrderInstrumentBindingV1,
) -> FinancialResult<WorkingDefinitionActionV1> {
    let OrderDemandV1::Lots(total) = order.demand else {
        return invalid(
            "unsupported quote-budget definition revalidation; use explicit CancelAll policy",
        );
    };
    // Exact decimal amounts cross revisions; integer tick/lot counts never do.
    let proposal = (|| -> FinancialResult<WorkingDefinitionActionV1> {
        let total_lots = recount(total, old.quantity_quantum, new.quantity_quantum)?;
        let filled_lots = recount(
            order.filled_lots,
            old.quantity_quantum,
            new.quantity_quantum,
        )?;
        let style = match order.style {
            OrderStyleV1::Market => OrderStyleV1::Market,
            OrderStyleV1::Limit { price_ticks } => OrderStyleV1::Limit {
                price_ticks: recount(price_ticks, old.price_quantum, new.price_quantum)?,
            },
        };
        if total_lots < new.minimum_lots
            || total_lots > new.maximum_lots
            || total_lots <= filled_lots
            || matches!(style, OrderStyleV1::Limit { price_ticks } if price_ticks <= 0
                || new.lower_price_ticks.is_some_and(|bound| price_ticks < bound)
                || new.upper_price_ticks.is_some_and(|bound| price_ticks > bound))
        {
            return invalid("working order violates revised size/price bounds");
        }
        Ok(WorkingDefinitionActionV1::Revalidate {
            style,
            total_lots,
            filled_lots,
        })
    })();
    match proposal {
        Err(FinancialErrorV1::NumericContract("OFF_GRID", _)) => {
            Ok(WorkingDefinitionActionV1::Cancel {
                reason: "working price/quantity off revised grid",
            })
        }
        Err(FinancialErrorV1::InvalidInput(reason)) => {
            Ok(WorkingDefinitionActionV1::Cancel { reason })
        }
        other => other,
    }
}

fn recount(count: i64, old: DecimalQuantumV1, new: DecimalQuantumV1) -> FinancialResult<i64> {
    Ok(new.count(old.amount(count)?, RoundingMode::Exact)?)
}

fn validate_plan_change(
    binding: &OrderInstrumentBindingV1,
    old: &FinancialPlanV1,
    new: &FinancialPlanV1,
) -> FinancialResult<()> {
    if old.currencies != new.currencies
        || old.accounts != new.accounts
        || old.instruments.len() != new.instruments.len()
    {
        return invalid("unsupported currency/account/product plan change; requires Q121-06");
    }
    for (index, (before, after)) in old.instruments.iter().zip(&new.instruments).enumerate() {
        let mut allowed = before.clone();
        if matches!(binding.kind, OrderInstrumentKindV1::Position { instrument } if instrument.0 as usize == index)
        {
            allowed.quantity_quantum = after.quantity_quantum;
        }
        if allowed != *after {
            return invalid(
                "unsupported product/multiplier/settlement/price-domain change; requires Q121-06",
            );
        }
    }
    Ok(())
}

fn validate_fees(rules: &[OrderFeeRuleV1], plan: &FinancialPlanV1) -> FinancialResult<()> {
    if rules.len() > 16 {
        return invalid("effective fee rule capacity");
    }
    for rule in rules {
        if rule.minimum_count < 0 || rule.currency as usize >= plan.currencies.len() {
            return invalid("effective fee currency/minimum");
        }
    }
    Ok(())
}

fn successor(old: EffectiveRuleStampV1, new: EffectiveRuleStampV1) -> bool {
    old.revision < new.revision && old.effective_at < new.effective_at
}

fn invalid<T>(reason: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(reason))
}

#[cfg(test)]
#[path = "effective_rules_tests.rs"]
mod tests;
