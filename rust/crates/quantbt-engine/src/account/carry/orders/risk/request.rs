use super::invalid;
use crate::{
    account::{native_currency::*, risk::*},
    orders::execution_v1::NativeOrderV1,
};
use quantbt_domain::ids::AccountId;
use std::collections::BTreeSet;

pub(super) fn order_risk_request(
    template: &RiskRequestV1,
    at: i64,
) -> FinancialResult<RiskRequestV1> {
    if template.frame.as_of > at {
        return invalid("order risk cannot rewind its configured frontier");
    }
    if !template.commitments.is_empty() {
        return invalid("order risk template commitments lack accepted-order identity mapping");
    }
    if template
        .horizons
        .iter()
        .any(|horizon| *horizon < template.frame.as_of)
        || template.horizons.windows(2).any(|pair| pair[0] >= pair[1])
    {
        return invalid("order risk template liquidity horizons are invalid");
    }
    let mut request = template.clone();
    request.frame.as_of = at;
    for scenario in &mut request.scenarios {
        if scenario.frame.as_of != template.frame.as_of {
            return invalid("order risk scenario frontier differs from base");
        }
        scenario.frame.as_of = at;
    }
    // Preserve absolute due horizons; elapsed horizons collapse to the present.
    for horizon in &mut request.horizons {
        *horizon = (*horizon).max(at);
    }
    request.horizons.dedup();
    // Admission is not a planner invocation or an automatic liquidation/borrow.
    request.planner = None;
    Ok(request)
}

pub(super) fn candidate_operations(
    account: &FinancialAccountV1,
    candidate: &NativeOrderV1,
    operations: &[FinancialOperationV1],
) -> FinancialResult<Vec<FinancialOperationV1>> {
    let mut operations = operations.to_vec();
    let staged: BTreeSet<_> = operations
        .iter()
        .filter_map(|operation| match &operation.kind {
            FinancialOperationKindV1::Reserve(reservation) => Some(reservation.id),
            _ => None,
        })
        .collect();
    for operation in &mut operations {
        if let Some(use_) = &operation.reservation
            && !account.state().reservations.contains_key(&use_.id)
            && !staged.contains(&use_.id)
        {
            if candidate.reservation_id != Some(use_.id) || !use_.required_remainder.is_empty() {
                return Err(FinancialErrorV1::InvalidReservation);
            }
            // Admission precedes reserve commit. A prospective token is not
            // money; spend actual available balances in the envelope.
            operation.reservation = None;
        }
    }
    Ok(operations)
}

pub(super) fn candidate_account(
    account: &FinancialAccountV1,
    operations: &[FinancialOperationV1],
    at: i64,
) -> FinancialResult<AccountId> {
    candidate_account_inner(account, operations, at, false)
}

pub(super) fn candidate_depth_account(
    account: &FinancialAccountV1,
    operations: &[FinancialOperationV1],
    at: i64,
) -> FinancialResult<AccountId> {
    candidate_account_inner(account, operations, at, true)
}

fn candidate_account_inner(
    account: &FinancialAccountV1,
    operations: &[FinancialOperationV1],
    at: i64,
    allow_price_levels: bool,
) -> FinancialResult<AccountId> {
    if operations.is_empty() || operations.len() > RISK_MAX_PACKET_OPERATIONS_V1 {
        return Err(FinancialErrorV1::Capacity);
    }
    let mut principal = None;
    let mut principal_shape = None;
    let mut ids = BTreeSet::new();
    for operation in operations {
        if operation.available_at != at || operation.economic_at > at {
            return invalid("order risk packet must be available at its preflight frontier");
        }
        if account.applied.contains_key(&operation.operation_id)
            || !ids.insert(operation.operation_id)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        let shape = if let Some((account, instrument, position_side, lots, _)) =
            operation.kind.position_fill()
        {
            Some((
                account,
                1_u8,
                instrument.0,
                position_side as u32,
                lots.signum(),
            ))
        } else {
            match operation.kind {
                FinancialOperationKindV1::SpotFill {
                    account,
                    base,
                    quote,
                    base_count,
                    ..
                } => Some((
                    account,
                    0_u8,
                    u32::from(base.0),
                    u32::from(quote.0),
                    base_count.signum(),
                )),
                _ => None,
            }
        };
        if let Some(shape) = shape {
            if principal.is_some() && (!allow_price_levels || principal_shape != Some(shape)) {
                return invalid(
                    "order risk packet needs one same-side principal across price levels",
                );
            }
            principal = Some(shape.0);
            principal_shape = Some(shape);
        }
    }
    let physical = principal.ok_or(FinancialErrorV1::InvalidInput(
        "order risk packet needs a fill",
    ))?;
    for operation in operations {
        let owner = match &operation.kind {
            FinancialOperationKindV1::PositionFill { account, .. }
            | FinancialOperationKindV1::PositionFillBySide { account, .. }
            | FinancialOperationKindV1::SpotFill { account, .. }
            | FinancialOperationKindV1::Fee { account }
            | FinancialOperationKindV1::Borrow { account, .. }
            | FinancialOperationKindV1::AccrueInterest { account, .. } => *account,
            FinancialOperationKindV1::Reserve(reservation) => reservation.account,
            FinancialOperationKindV1::Release { id } => account
                .state()
                .reservations
                .get(id)
                .map(|reservation| reservation.account)
                .or_else(|| {
                    operations
                        .iter()
                        .find_map(|operation| match &operation.kind {
                            FinancialOperationKindV1::Reserve(reservation)
                                if reservation.id == *id =>
                            {
                                Some(reservation.account)
                            }
                            _ => None,
                        })
                })
                .ok_or(FinancialErrorV1::InvalidReservation)?,
            _ => return invalid("unsupported order risk packet operation"),
        };
        if owner != physical {
            return invalid("order risk packet crosses physical accounts");
        }
    }
    Ok(physical)
}
