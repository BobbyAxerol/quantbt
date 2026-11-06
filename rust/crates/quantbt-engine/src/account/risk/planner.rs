use super::{
    assessment::snapshot,
    envelope,
    types::*,
    validation::{current_price, finite},
};
use crate::account::{carry::LiquidityPointV1, native_currency::*};
use std::collections::BTreeSet;

pub(super) fn plan(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    actual: &RiskSnapshotV1,
    adverse: &[RiskAdverseUnitV1],
) -> FinancialResult<RiskPlannerReportV1> {
    let restrict_new_risk: Vec<_> = adverse
        .iter()
        .filter(|u| u.status != RiskStatusV1::SolventAndLiquid)
        .map(|u| u.account)
        .collect();
    let cancel_commitments = request
        .commitments
        .iter()
        .filter(|p| restrict_new_risk.contains(&p.account))
        .map(|p| p.commitment_id)
        .collect();
    let mut result = RiskPlannerReportV1 {
        status: RiskPlannerStatusV1::NotRequested,
        restrict_new_risk,
        cancel_commitments,
        ranked_action_ids: Vec::new(),
        actions: Vec::new(),
        attempted: 0,
        retry_budget: 0,
    };
    let Some(planner) = &request.planner else {
        return Ok(result);
    };
    result.retry_budget = planner.retry_budget;
    if actual.flags.unavailable {
        result.status = RiskPlannerStatusV1::Unavailable;
    }
    let remedy_required = actual.flags.negative_nav
        || actual.flags.currency_shortfall
        || actual
            .units
            .iter()
            .any(|u| u.maintenance_shortfall.is_some_and(|v| v > 0.0));
    let mut order: Vec<_> = planner.actions.iter().collect();
    order.sort_by_key(|p| (p.priority, p.action_id));
    for action in order {
        if result.attempted >= planner.retry_budget {
            result.actions.push(rejected(
                action,
                RiskActionDispositionV1::RetryBudgetExhausted,
                None,
            ));
            continue;
        }
        result.attempted += 1;
        result
            .actions
            .push(evaluate(account, request, ladder, actual, action)?);
    }
    let mut ranked: Vec<_> = result
        .actions
        .iter()
        .filter(|a| a.disposition == RiskActionDispositionV1::Ranked)
        .collect();
    ranked.sort_by(|a, b| {
        let priority = |id| {
            planner
                .actions
                .iter()
                .find(|p| p.action_id == id)
                .unwrap()
                .priority
        };
        priority(a.action_id)
            .cmp(&priority(b.action_id))
            .then_with(|| {
                b.maintenance_deficit_reduction
                    .unwrap()
                    .total_cmp(&a.maintenance_deficit_reduction.unwrap())
            })
            .then_with(|| {
                b.currency_shortfall_reduction
                    .unwrap()
                    .total_cmp(&a.currency_shortfall_reduction.unwrap())
            })
            .then_with(|| {
                a.actual_fee_cost
                    .unwrap()
                    .total_cmp(&b.actual_fee_cost.unwrap())
            })
            .then_with(|| a.action_id.cmp(&b.action_id))
    });
    result.ranked_action_ids = ranked.iter().map(|a| a.action_id).collect();
    result.status = if actual.flags.unavailable {
        RiskPlannerStatusV1::Unavailable
    } else if !remedy_required {
        RiskPlannerStatusV1::NoActionRequired
    } else if result.ranked_action_ids.is_empty() {
        RiskPlannerStatusV1::Stalled
    } else {
        RiskPlannerStatusV1::Planned
    };
    Ok(result)
}

fn evaluate(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    actual: &RiskSnapshotV1,
    action: &RiskActionPacketV1,
) -> FinancialResult<RiskActionResultV1> {
    if actual.flags.unavailable {
        return Ok(rejected(
            action,
            RiskActionDispositionV1::RejectedUnavailable,
            None,
        ));
    }
    if let Some(disposition) = packet_disposition(action) {
        return Ok(rejected(action, disposition, None));
    }
    let mut fork = account.fork_checkpoint()?;
    for operation in &action.operations {
        if !valid_reduction(&fork, action.kind, operation)? {
            return Ok(rejected(
                action,
                RiskActionDispositionV1::RejectedOperation,
                None,
            ));
        }
        if let Err(error) =
            envelope::apply_packet(&mut fork, std::slice::from_ref(operation), request, ladder)
        {
            let disposition = if error == FinancialErrorV1::BorrowCapacity {
                RiskActionDispositionV1::RejectedCredit
            } else {
                RiskActionDispositionV1::RejectedFinancialApply
            };
            return Ok(rejected(action, disposition, Some(error)));
        }
    }
    let preview = match snapshot(&fork, request, ladder, 0) {
        Ok(preview) => preview,
        Err(error) => {
            return Ok(rejected(
                action,
                RiskActionDispositionV1::RejectedUnavailable,
                Some(error),
            ));
        }
    };
    if preview.flags.unavailable {
        let mut result = rejected(action, RiskActionDispositionV1::RejectedUnavailable, None);
        result.preview = Some(preview);
        return Ok(result);
    }
    if action.kind == RiskActionKindV1::Borrow
        && actual
            .units
            .iter()
            .zip(&preview.units)
            .any(|(before, after)| {
                before
                    .initial_shortfall
                    .zip(after.initial_shortfall)
                    .is_none_or(|(a, b)| b > a + tolerance(a, b))
            })
    {
        let mut result = rejected(
            action,
            RiskActionDispositionV1::RejectedCredit,
            Some(FinancialErrorV1::BorrowCapacity),
        );
        result.preview = Some(preview);
        return Ok(result);
    }
    let mut maintenance_reduction = 0.0;
    let mut currency_reduction = 0.0;
    let mut disposition = RiskActionDispositionV1::Ranked;
    for (before, after) in actual.units.iter().zip(&preview.units) {
        let (Some(before_mm), Some(after_mm), Some(before_currency), Some(after_currency)) = (
            before.maintenance_shortfall,
            after.maintenance_shortfall,
            before.currency_shortfall_risk_value,
            after.currency_shortfall_risk_value,
        ) else {
            return Ok(rejected(
                action,
                RiskActionDispositionV1::RejectedUnavailable,
                None,
            ));
        };
        if after_mm > before_mm + tolerance(before_mm, after_mm) {
            disposition = RiskActionDispositionV1::RejectedWorsensMaintenance;
        }
        if disposition != RiskActionDispositionV1::RejectedWorsensMaintenance
            && before
                .liquidity
                .iter()
                .zip(&after.liquidity)
                .any(|(a, b)| a.shortfall_count == 0 && b.shortfall_count > 0)
        {
            disposition = RiskActionDispositionV1::RejectedNewCurrencyShortfall;
        }
        maintenance_reduction = finite(maintenance_reduction + finite(before_mm - after_mm)?)?;
        currency_reduction =
            finite(currency_reduction + finite(before_currency - after_currency)?)?;
    }
    if disposition == RiskActionDispositionV1::Ranked
        && maintenance_reduction <= tolerance(maintenance_reduction, 0.0)
        && currency_reduction <= tolerance(currency_reduction, 0.0)
    {
        disposition = RiskActionDispositionV1::RejectedNotImproving;
    }
    let mut fee = 0.0;
    for charge in action.operations.iter().flat_map(|op| &op.fees) {
        if charge.count == 0 {
            continue;
        }
        let currency = charge.currency.0 as usize;
        let Some(fx) = current_price(request.frame.fx_to_reporting[currency], request.frame.as_of)
        else {
            return Ok(rejected(
                action,
                RiskActionDispositionV1::RejectedUnavailable,
                None,
            ));
        };
        fee = finite(
            fee + finite(native_float(&account.plan.currencies[currency], charge.count)? * fx)?,
        )?;
    }
    Ok(RiskActionResultV1 {
        action_id: action.action_id,
        disposition,
        financial_error: None,
        maintenance_deficit_reduction: Some(maintenance_reduction),
        currency_shortfall_reduction: Some(currency_reduction),
        actual_fee_cost: Some(fee),
        preview: Some(preview),
    })
}

fn packet_disposition(action: &RiskActionPacketV1) -> Option<RiskActionDispositionV1> {
    let mut seen = BTreeSet::new();
    for op in &action.operations {
        let count = match (&action.kind, &op.kind) {
            (
                RiskActionKindV1::Repay
                | RiskActionKindV1::Reduce
                | RiskActionKindV1::PartialLiquidation,
                FinancialOperationKindV1::Repay { amount, .. }
                | FinancialOperationKindV1::PayInterest { amount, .. },
            ) => amount.count,
            (RiskActionKindV1::Borrow, FinancialOperationKindV1::Borrow { amount, .. }) => {
                amount.count
            }
            (
                RiskActionKindV1::Reduce
                | RiskActionKindV1::Hedge
                | RiskActionKindV1::PartialLiquidation,
                FinancialOperationKindV1::PositionFill { lots, .. },
            ) => *lots,
            (
                RiskActionKindV1::Reduce
                | RiskActionKindV1::Hedge
                | RiskActionKindV1::PartialLiquidation,
                FinancialOperationKindV1::SpotFill { base_count, .. },
            ) => *base_count,
            (_, FinancialOperationKindV1::Fee { .. }) => 0,
            (_, FinancialOperationKindV1::Release { .. }) => 0,
            _ => return Some(RiskActionDispositionV1::RejectedOperation),
        };
        let Some(capacity) = action
            .capacities
            .iter()
            .find(|c| c.operation_id == op.operation_id)
        else {
            return Some(RiskActionDispositionV1::RejectedCapacity);
        };
        if !seen.insert(op.operation_id) || count.unsigned_abs() > capacity.maximum_abs_count as u64
        {
            return Some(RiskActionDispositionV1::RejectedCapacity);
        }
    }
    let has_primary_operation = action.operations.iter().any(|op| {
        !matches!(
            op.kind,
            FinancialOperationKindV1::Fee { .. } | FinancialOperationKindV1::Release { .. }
        )
    });
    if !has_primary_operation {
        return Some(RiskActionDispositionV1::RejectedOperation);
    }
    if seen.len() != action.capacities.len() {
        return Some(RiskActionDispositionV1::RejectedCapacity);
    }
    None
}

fn valid_reduction(
    account: &FinancialAccountV1,
    kind: RiskActionKindV1,
    operation: &FinancialOperationV1,
) -> FinancialResult<bool> {
    if !matches!(
        kind,
        RiskActionKindV1::Reduce | RiskActionKindV1::PartialLiquidation
    ) {
        return Ok(true);
    }
    Ok(match &operation.kind {
        FinancialOperationKindV1::PositionFill {
            account: physical,
            instrument,
            lots,
            ..
        } => {
            let before = i128::from(
                account
                    .state
                    .positions
                    .get(&(*physical, *instrument))
                    .map(|p| p.lots)
                    .unwrap_or(0),
            );
            let after = before + i128::from(*lots);
            before != 0
                && after.abs() <= before.abs()
                && (after == 0 || after.signum() == before.signum())
        }
        FinancialOperationKindV1::SpotFill {
            account: physical,
            base,
            base_count,
            ..
        } => {
            account.validate_key((*physical, *base))?;
            let b = account
                .state
                .balances
                .get(&(*physical, *base))
                .copied()
                .unwrap_or_default();
            let held = i128::from(b.owned()?)
                - i128::from(b.principal)
                - i128::from(b.interest)
                - i128::from(b.payable);
            *base_count < 0 && -i128::from(*base_count) <= held.max(0)
        }
        _ => true,
    })
}

fn rejected(
    action: &RiskActionPacketV1,
    disposition: RiskActionDispositionV1,
    error: Option<FinancialErrorV1>,
) -> RiskActionResultV1 {
    RiskActionResultV1 {
        action_id: action.action_id,
        disposition,
        financial_error: error,
        maintenance_deficit_reduction: None,
        currency_shortfall_reduction: None,
        actual_fee_cost: None,
        preview: None,
    }
}

fn tolerance(a: f64, b: f64) -> f64 {
    1e-8 + 1e-12 * a.abs().max(b.abs())
}
