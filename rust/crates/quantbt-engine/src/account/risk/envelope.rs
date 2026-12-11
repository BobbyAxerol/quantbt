use super::{
    assessment::{merge_flags, snapshot, status},
    types::*,
    validation::invalid,
};
use crate::account::{carry::LiquidityPointV1, native_currency::*};
use std::collections::{BTreeMap, btree_map::Entry};

pub(super) fn completion_paths(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    actual: &RiskSnapshotV1,
    working_quota: Option<(BalanceKeyV1, i64)>,
    ledger_through: i64,
) -> FinancialResult<Vec<RiskCompletionPathV1>> {
    let count = 1_usize << request.commitments.len();
    let mut paths = Vec::with_capacity(count);
    paths.push(RiskCompletionPathV1 {
        completed_mask: 0,
        completed_commitments: Vec::new(),
        snapshot: Some(actual.clone()),
        rejection: None,
    });
    for mask in 1..count {
        let mut fork = account.fork_checkpoint()?;
        let mut error = None;
        let mut completed_commitments = Vec::new();
        let mut accrued = BTreeMap::new();
        for (index, packet) in request.commitments.iter().enumerate() {
            if mask & (1 << index) == 0 {
                continue;
            }
            completed_commitments.push(packet.commitment_id);
            if error.is_none() {
                error = apply_completion_packet(
                    &mut fork,
                    &packet.operations,
                    request,
                    ladder,
                    &mut accrued,
                    ledger_through,
                )
                .err();
            }
        }
        let result = if let Some(error) = error {
            Err(error)
        } else {
            snapshot(
                &fork,
                request,
                ladder,
                mask as u16,
                working_quota,
                ledger_through,
            )
        };
        let (snapshot, rejection) = match result {
            Ok(value) => (Some(value), None),
            Err(error) => (None, Some(error)),
        };
        paths.push(RiskCompletionPathV1 {
            completed_mask: mask as u16,
            completed_commitments,
            snapshot,
            rejection,
        });
    }
    Ok(paths)
}

fn apply_completion_packet(
    fork: &mut FinancialAccountV1,
    operations: &[FinancialOperationV1],
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    accrued: &mut BTreeMap<(BalanceKeyV1, i64, i64), i64>,
    ledger_through: i64,
) -> FinancialResult<()> {
    for operation in operations {
        // Validation admitted only native order accruals. Every draw at
        // this cutoff projects the same old loan interval in its own packet.
        if let FinancialOperationKindV1::AccrueInterest { account, amount } = operation.kind {
            let key = (
                (account, amount.currency),
                operation.economic_at,
                operation.available_at,
            );
            match accrued.entry(key) {
                Entry::Occupied(previous) if *previous.get() == amount.count => continue,
                Entry::Occupied(_) => return Err(FinancialErrorV1::DuplicateConflict),
                Entry::Vacant(first) => {
                    first.insert(amount.count);
                }
            }
        }
        apply_operation(fork, operation, request, ladder, ledger_through)?;
    }
    Ok(())
}

pub(super) fn apply_packet(
    fork: &mut FinancialAccountV1,
    operations: &[FinancialOperationV1],
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
) -> FinancialResult<()> {
    for operation in operations {
        apply_operation(fork, operation, request, ladder, request.frame.as_of)?;
    }
    Ok(())
}

fn apply_operation(
    fork: &mut FinancialAccountV1,
    operation: &FinancialOperationV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    ledger_through: i64,
) -> FinancialResult<()> {
    if operation.available_at > ledger_through || operation.economic_at > ledger_through {
        return invalid("risk packet uses future financial facts");
    }
    if fork.applied.contains_key(&operation.operation_id) {
        return Err(FinancialErrorV1::DuplicateConflict);
    }
    validate_credit(fork, operation, request, ladder)?;
    fork.apply(
        std::slice::from_ref(operation),
        FinancialAdmissionV1::ModelProposal,
        FinancialFaultV1::None,
    )?;
    Ok(())
}

pub(super) fn validate_credit(
    account: &FinancialAccountV1,
    operation: &FinancialOperationV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
) -> FinancialResult<()> {
    let FinancialOperationKindV1::Borrow {
        account: physical,
        amount,
    } = &operation.kind
    else {
        return Ok(());
    };
    let live = ladder
        .iter()
        .find(|p| p.account == *physical && p.currency == amount.currency);
    let terms = request
        .planner
        .as_ref()
        .and_then(|p| {
            p.credit
                .iter()
                .find(|c| c.account == *physical && c.currency == amount.currency)
        })
        .map(|c| &c.terms)
        .or_else(|| {
            let terms = live?.borrow_terms.as_ref()?;
            (request.profiles.iter().any(|profile| {
                profile.account == *physical
                    && (terms.law.order_quota().is_some()
                        || (profile.method.uses_okx_auto_borrow() && terms.free_count == 0))
                    && profile.method.okx_account_policy().is_some_and(|policy| {
                        policy
                            .loans
                            .iter()
                            .any(|loan| loan.currency == amount.currency)
                    })
            }))
            .then_some(terms)
        })
        .ok_or(FinancialErrorV1::BorrowCapacity)?;
    if live
        .and_then(|p| p.borrow_terms.as_ref())
        .is_some_and(|actual| actual != terms)
    {
        return Err(FinancialErrorV1::BorrowCapacity);
    }
    let now = request.frame.as_of;
    if terms.available_at > operation.economic_at
        || terms.available_at > now
        || i128::from(now) - i128::from(terms.available_at) > i128::from(terms.maximum_age_ns)
        || ladder
            .iter()
            .any(|p| p.account == *physical && p.currency == amount.currency && p.recalled)
    {
        return Err(FinancialErrorV1::BorrowCapacity);
    }
    account.validate_key((*physical, amount.currency))?;
    let principal = account
        .state
        .balances
        .get(&(*physical, amount.currency))
        .map(|b| b.principal)
        .unwrap_or(0);
    let projected = add(principal, amount.count)?;
    if amount.count <= 0
        || projected > terms.capacity
        || projected > account.plan.currencies[amount.currency.0 as usize].principal_limit
    {
        return Err(FinancialErrorV1::BorrowCapacity);
    }
    Ok(())
}

pub(super) fn adverse(
    actual: &RiskSnapshotV1,
    paths: &[RiskCompletionPathV1],
) -> Vec<RiskAdverseUnitV1> {
    actual
        .units
        .iter()
        .map(|base| {
            let mut result = RiskAdverseUnitV1 {
                account: base.account,
                minimum_nav: base.nav,
                minimum_collateral: base.eligible_collateral,
                maximum_initial_shortfall: base.initial_shortfall,
                maximum_maintenance_shortfall: base.maintenance_shortfall,
                maximum_currency_shortfall_risk_value: base.currency_shortfall_risk_value,
                flags: base.flags.clone(),
                status: base.status,
            };
            for unit in paths
                .iter()
                .filter_map(|p| p.snapshot.as_ref())
                .flat_map(|s| &s.units)
                .filter(|u| u.account == base.account)
            {
                result.minimum_nav = extrema(result.minimum_nav, unit.nav, f64::min);
                result.minimum_collateral = extrema(
                    result.minimum_collateral,
                    unit.eligible_collateral,
                    f64::min,
                );
                result.maximum_initial_shortfall = extrema(
                    result.maximum_initial_shortfall,
                    unit.initial_shortfall,
                    f64::max,
                );
                result.maximum_maintenance_shortfall = extrema(
                    result.maximum_maintenance_shortfall,
                    unit.maintenance_shortfall,
                    f64::max,
                );
                result.maximum_currency_shortfall_risk_value = extrema(
                    result.maximum_currency_shortfall_risk_value,
                    unit.currency_shortfall_risk_value,
                    f64::max,
                );
                merge_flags(&mut result.flags, &unit.flags);
            }
            result.status = status(&result.flags);
            result
        })
        .collect()
}

fn extrema(a: Option<f64>, b: Option<f64>, f: fn(f64, f64) -> f64) -> Option<f64> {
    a.zip(b).map(|(a, b)| f(a, b))
}
