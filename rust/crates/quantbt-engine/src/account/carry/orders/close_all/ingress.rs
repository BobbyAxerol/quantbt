use super::*;
use std::collections::{BTreeMap, BTreeSet};

/// Runs before FinancialAccount construction, including unsupported future
/// input events. No observed runtime position or received projection is read.
pub(in crate::account::carry) fn validate_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
) -> FinancialResult<()> {
    let mut configs = BTreeMap::new();
    for event in &bundle.events {
        if let CarryActionV1::Order(OrderActionV1::ConfigureCloseAll(specs)) = &event.action {
            configs.insert(event.event_id, (event, specs));
        }
    }
    if configs.is_empty() {
        return Ok(());
    }
    if configs.len() != 1 || request.admission != FinancialAdmissionV1::ModelProposal {
        return invalid("close-all requires one modeled configuration");
    }
    let (configured, specs) = configs.values().next().expect("one configuration");
    if specs.is_empty() || specs.len() > CLOSE_ALL_MAXIMUM_TASKS_V1 || !configured.fees.is_empty() {
        return invalid("close-all task capacity/fee-free configuration");
    }
    let mut profiles = BTreeMap::new();
    for event in &bundle.events {
        match &event.action {
            CarryActionV1::Product(_) => {
                return invalid("close-all product-managed execution unsupported");
            }
            CarryActionV1::Order(OrderActionV1::Configure {
                profile,
                instruments,
                ..
            }) => {
                profiles.insert(event.event_id, (profile, instruments));
            }
            CarryActionV1::Order(OrderActionV1::AlgorithmObservation {
                source: crate::orders::algorithms_v1::TriggerSourceV1::Index,
                ..
            }) => return invalid("close-all index trigger observation unsupported"),
            CarryActionV1::Order(
                OrderActionV1::ConfigureCloseAll(_)
                | OrderActionV1::ConfigureRiskObservations(_)
                | OrderActionV1::ConfigureFees { .. }
                | OrderActionV1::Definition { .. }
                | OrderActionV1::ConfigureLiquidity(_)
                | OrderActionV1::Liquidity(_)
                | OrderActionV1::Opportunity(_)
                | OrderActionV1::AlgorithmObservation { .. }
                | OrderActionV1::Submit(_)
                | OrderActionV1::Decision { .. },
            ) => (),
            CarryActionV1::Order(_) => {
                return invalid(
                    "close-all incompatible algorithm/package/controller/recorded/generated ingress",
                );
            }
            CarryActionV1::FundingEstimate { .. }
            | CarryActionV1::FundingEntitlement { .. }
            | CarryActionV1::FundingPayment { .. }
            | CarryActionV1::FxObservation { .. }
            | CarryActionV1::FxInvalidation { .. }
            | CarryActionV1::MarkObservation { .. } => (),
            _ => {
                return invalid(
                    "close-all unsupported non-order carry authority/correction ingress",
                );
            }
        }
    }
    if profiles.len() != 1 {
        return invalid("close-all requires one native order profile");
    }
    let (profile, bindings) = profiles.values().next().expect("one profile");
    if request.operations.iter().any(|op| {
        matches!(
            op.kind,
            FinancialOperationKindV1::PositionFill { .. }
                | FinancialOperationKindV1::PositionSettlement { .. }
                | FinancialOperationKindV1::SpotFill { .. }
                | FinancialOperationKindV1::Correction { .. }
        )
    }) {
        return invalid("close-all external position mutations unsupported");
    }
    let mut policies = BTreeSet::new();
    let mut tasks = BTreeSet::new();
    let mut orders = BTreeSet::new();
    let mut commands = BTreeSet::new();
    let mut positions = BTreeSet::new();
    for spec in *specs {
        let _ = CloseAllStateV1::new(spec.clone(), profile.submit_latency_ns)?;
        validate_binding(spec, profile, bindings, &request.plan)?;
        if spec.starts_at < configured.available_at
            || !policies.insert(spec.policy_id)
            || !positions.insert((spec.account, spec.instrument))
            || !tasks.insert(spec.task_id)
            || !orders.insert(spec.order_id)
            || !commands.insert(spec.command_id_base)
            || !commands.insert(spec.command_id_base + 1)
        {
            return invalid("close-all duplicate identity/time/command namespace");
        }
    }
    for event in &bundle.events {
        if let CarryActionV1::Order(OrderActionV1::Definition { definition, .. }) = &event.action {
            if specs.iter().any(|s| {
                definition.binding.symbol == s.symbol
                    || definition.binding.kind
                        == (OrderInstrumentKindV1::Position {
                            instrument: s.instrument,
                        })
            }) {
                return invalid("close-all bound definition/aliases must remain immutable");
            }
        }
        if let CarryActionV1::Order(OrderActionV1::Submit(command)) = &event.action {
            let target = match &command.kind {
                OrderCommandKindV1::Place(p) => {
                    if tasks.contains(&p.task_id) {
                        return invalid("external command overlaps close-all task");
                    }
                    p.order_id
                }
                OrderCommandKindV1::Cancel { order_id }
                | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
            };
            if orders.contains(&target) || commands.contains(&command.command_id) {
                return invalid("external command overlaps close-all namespace");
            }
        }
    }
    Ok(())
}
