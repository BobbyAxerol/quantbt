//! Opt-in namespace checks do not tighten any legacy request by themselves.
use super::{limits::Limits, parse::error};
use pyo3::prelude::*;
use quantbt_engine::account::{
    carry::*,
    native_currency::*,
    risk::{RiskRequestV1, declared_binance_inverse_hedge},
};
use quantbt_engine::orders::execution_v1::{
    HEDGE_ORDER_SIDES_SETUP_END, HEDGE_ORDER_SIDES_SETUP_EVENT_ID, OrderActionV1,
    WorkingOrderHandoffV1,
};
use std::collections::BTreeMap;

pub(super) const SETUP_ID: u64 = 1 << 56;
pub(super) const INTERNAL_SOURCE: u64 = 1 << 63;
const ORDER_OPERATION_BASE: u64 = 1 << 61;

fn external_order_source(action: &CarryActionV1) -> bool {
    matches!(
        action,
        CarryActionV1::Order(
            OrderActionV1::ConfigureBarController(_)
                | OrderActionV1::ConfigureBarControllerV2 { .. }
                | OrderActionV1::BarControllerOpen(_)
                | OrderActionV1::BarControllerRange(_)
                | OrderActionV1::MaintenanceCheck(_)
                | OrderActionV1::BinanceTakeoverScopeV1(_)
                | OrderActionV1::BinanceTakeoverV1(_)
                | OrderActionV1::BinanceTakeoverNativeIocV1 { .. }
                | OrderActionV1::OkxLiquidationCheckV1(_)
                | OrderActionV1::OkxLiquidationSearchV1(_)
                | OrderActionV1::MaintenanceCheckBySide { .. }
                | OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. }
                | OrderActionV1::ConfigureHedgeOrderSidesV1(_)
        )
    )
}

fn permitted_source_action(action: &CarryActionV1) -> bool {
    !matches!(action, CarryActionV1::Order(_)) || external_order_source(action)
}

pub(super) fn bind_external_order_setup(events: &mut [CarryEventV1], dependencies: &[u64]) {
    let hedge_scopes: std::collections::BTreeMap<_, _> = events
        .iter()
        .filter_map(|event| match &event.action {
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding)) => {
                Some(((binding.account, binding.symbol), event.event_id))
            }
            _ => None,
        })
        .collect();
    for event in events
        .iter_mut()
        .filter(|event| external_order_source(&event.action))
    {
        for dependency in dependencies {
            if !event.causes.contains(dependency) {
                event.causes.push(*dependency);
            }
        }
        if let CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide { authority, .. }) =
            &event.action
            && let Some(&setup) = hedge_scopes.get(&(authority.account, authority.symbol))
            && !event.causes.contains(&setup)
        {
            event.causes.push(setup);
        }
    }
}

fn external_event(value: u64) -> PyResult<()> {
    if value >= SETUP_ID {
        return Err(error(
            "external event/operation/cause ID intrudes into reserved namespace (>=2^56)",
        ));
    }
    Ok(())
}

fn external_source(value: u64) -> PyResult<()> {
    if value >= INTERNAL_SOURCE {
        return Err(error(
            "external source ID intrudes into reserved namespace (>=2^63)",
        ));
    }
    Ok(())
}

fn reservation(value: u64) -> PyResult<()> {
    if value >= ORDER_OPERATION_BASE {
        return Err(error(
            "external reservation ID intrudes into order financial namespace (>=2^61)",
        ));
    }
    Ok(())
}

pub(super) fn operation(op: &FinancialOperationV1, depth: usize) -> PyResult<()> {
    if depth > 1 {
        return Err(error("nested financial correction is unsupported"));
    }
    external_event(op.operation_id)?;
    external_event(op.source_event_id)?;
    if let Some(id) = op.causation_id {
        external_event(id)?;
    }
    for fee in &op.fees {
        external_source(fee.source_id)?;
    }
    if let Some(used) = &op.reservation {
        reservation(used.id)?;
    }
    match &op.kind {
        FinancialOperationKindV1::Correction {
            target,
            replacement,
        } => {
            external_event(*target)?;
            operation(replacement, depth + 1)?;
        }
        FinancialOperationKindV1::Reserve(value) => reservation(value.id)?,
        FinancialOperationKindV1::Release { id } => reservation(*id)?,
        _ => (),
    }
    // Correlation, task, definition and revision identities are not event IDs.
    Ok(())
}

pub(super) fn external_inputs(
    native: &FinancialReplayRequestV1,
    risk: Option<&RiskRequestV1>,
    carry: Option<&CarryBundleV1>,
    started_at: i64,
    working: Option<&WorkingOrderHandoffV1>,
) -> PyResult<()> {
    if native.version != 1 || native.valuation.as_of < started_at {
        return Err(error("financial version/horizon precedes order setup"));
    }
    if let Some(working) = working {
        if !working.matches_opening_reservations(&native.opening) {
            return Err(error(
                "opening reservation differs from the sealed native book",
            ));
        }
    } else {
        for value in native.opening.reservations.values() {
            reservation(value.id)?;
        }
    }
    for op in &native.operations {
        operation(op, 0)?;
        if op.available_at != op.economic_at || op.available_at < started_at {
            return Err(error(
                "existing financial facts require a local economic clock at/after started_at",
            ));
        }
    }
    if let Some(risk) = risk {
        for commitment in &risk.commitments {
            for op in &commitment.operations {
                operation(op, 0)?;
            }
        }
        if let Some(planner) = &risk.planner {
            for action in &planner.actions {
                for op in &action.operations {
                    operation(op, 0)?;
                }
            }
        }
    }
    if let Some(carry) = carry {
        let coin_hedge =
            risk.is_some_and(|request| declared_binance_inverse_hedge(request, &native.plan));
        for event in &carry.events {
            if let CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding)) =
                &event.action
            {
                if !(HEDGE_ORDER_SIDES_SETUP_EVENT_ID..HEDGE_ORDER_SIDES_SETUP_END)
                    .contains(&event.event_id)
                    || event.source_id != event.event_id
                    || event.source_sequence != 0
                    || event.microstep != 0
                    || event.revision != 0
                    || event.economic_at != started_at
                    || event.available_at != started_at
                    || event.received_at != started_at
                    || !event.causes.is_empty()
                    || !event.fees.is_empty()
                    || native.admission != FinancialAdmissionV1::ModelProposal
                    || !native.plan.accounts.contains(&binding.account)
                    || native.plan.instruments.is_empty()
                    || (!coin_hedge
                        && native
                            .plan
                            .instruments
                            .iter()
                            .any(|item| item.product != FinancialProductV1::Linear))
                    || binding
                        .position_sides
                        .iter()
                        .any(|(&id, &side)| id > i64::MAX as u64 || side == PositionSideV1::Net)
                {
                    return Err(error("invalid modeled hedge order sides setup"));
                }
            } else {
                external_event(event.event_id)?;
            }
            external_source(event.source_id)?;
            if event.source_id == 0 || !permitted_source_action(&event.action) {
                return Err(error(
                    "existing carry must contain external carry/product actions only",
                ));
            }
            for cause in &event.causes {
                external_event(*cause)?;
            }
            for fee in &event.fees {
                external_source(fee.source_id)?;
            }
            if event.economic_at > event.available_at
                || event.available_at > event.received_at
                || event.available_at < started_at
            {
                return Err(error(
                    "existing carry times must be ordered and available at/after started_at",
                ));
            }
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "guards_tests.rs"]
mod tests;

#[derive(PartialEq)]
enum Input<'a> {
    Financial(&'a FinancialOperationV1),
    Carry(&'a CarryEventV1),
}

/// Only cold identity/density checks. The existing causal clock still owns
/// source edges, actor availability, cycles and generated-event admission.
pub(super) fn combined(
    native: &FinancialReplayRequestV1,
    carry: Option<&CarryBundleV1>,
    added: &[CarryEventV1],
    limits: Limits,
) -> PyResult<()> {
    let mut ids = BTreeMap::new();
    let mut sources = BTreeMap::new();
    let mut density = BTreeMap::new();
    let mut register = |id, input, at, source, sequence, microstep| -> PyResult<()> {
        if let Some(old) = ids.get(&id) {
            if *old != input {
                return Err(error("conflicting event/operation ID in combined inputs"));
            }
            return Ok(());
        }
        if ids.len() >= limits.maximum_events || microstep > limits.max_microstep {
            return Err(error("combined clock event/microstep capacity"));
        }
        if sources.insert((source, sequence), id).is_some() {
            return Err(error("duplicate source sequence in combined inputs"));
        }
        let count = density.entry(at).or_insert(0usize);
        *count += 1;
        if *count > limits.max_events_per_timestamp {
            return Err(error("combined max_events_per_timestamp exceeded"));
        }
        ids.insert(id, input);
        Ok(())
    };
    for (index, op) in native.operations.iter().enumerate() {
        register(
            op.operation_id,
            Input::Financial(op),
            op.available_at,
            0,
            index as u64,
            0,
        )?;
    }
    for event in carry
        .into_iter()
        .flat_map(|bundle| &bundle.events)
        .chain(added)
    {
        let at = match &event.action {
            CarryActionV1::Order(action) => {
                let (actor, _) = action.actor_phase();
                match actor {
                    quantbt_engine::session::causal_clock::ActorV1::Client => event.received_at,
                    _ => event.available_at,
                }
            }
            _ => event.available_at,
        };
        register(
            event.event_id,
            Input::Carry(event),
            at,
            event.source_id,
            event.source_sequence,
            event.microstep,
        )?;
    }
    Ok(())
}
