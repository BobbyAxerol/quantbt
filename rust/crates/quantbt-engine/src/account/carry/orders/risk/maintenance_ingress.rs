//! Validate authored maintenance mandates before constructing an account.
use super::invalid;
use crate::{
    account::{
        carry::{CarryActionV1, CarryBundleV1},
        native_currency::{
            FinancialAdmissionV1, FinancialErrorV1, FinancialProductV1, FinancialReplayRequestV1,
            FinancialResult,
        },
        risk::RiskMethodV1,
    },
    orders::{execution_v1::*, lifecycle_v1::ReportModeV1},
};
use std::collections::{BTreeMap, BTreeSet};

pub(in crate::account::carry) fn validate_maintenance_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
) -> FinancialResult<()> {
    let mut checks = BTreeMap::new();
    for event in &bundle.events {
        if let CarryActionV1::Order(OrderActionV1::MaintenanceCheck(check)) = &event.action {
            if let Some((prior, _)) = checks.insert(event.event_id, (event, check)) {
                if prior != event {
                    return invalid("conflicting maintenance check event identity");
                }
            }
        }
    }
    if checks.is_empty() {
        return Ok(());
    }
    if request.admission != FinancialAdmissionV1::ModelProposal {
        return invalid("maintenance IOC requires modeled admission");
    }
    let mut config = None;
    let mut source_v2 = false;
    let mut order_ids = BTreeSet::new();
    let mut command_ids = BTreeSet::new();
    let mut task_ids = BTreeSet::new();
    let mut business_plan = None;
    let mut business_events = BTreeMap::new();
    for event in &bundle.events {
        match &event.action {
            CarryActionV1::Order(OrderActionV1::Configure {
                profile,
                instruments,
                risk,
            }) => {
                if config
                    .replace((event.available_at, profile, instruments, risk.as_deref()))
                    .is_some()
                {
                    return invalid("maintenance IOC requires a single order owner");
                }
            }
            CarryActionV1::Order(OrderActionV1::ConfigureRiskObservationsV2(_)) => source_v2 = true,
            CarryActionV1::Order(OrderActionV1::ConfigureBusinessResponses(plan)) => {
                if business_plan.replace(plan).is_some() {
                    return invalid("maintenance IOC requires a single business response plan");
                }
            }
            CarryActionV1::Order(OrderActionV1::BusinessResponse { .. }) => {
                if business_events
                    .insert(event.event_id, event)
                    .is_some_and(|prior| prior != event)
                {
                    return invalid("conflicting maintenance business response event identity");
                }
            }
            CarryActionV1::Order(OrderActionV1::Submit(cmd)) => {
                command_ids.insert(cmd.command_id);
                match &cmd.kind {
                    OrderCommandKindV1::Place(place) => {
                        order_ids.insert(place.order_id);
                        task_ids.insert(place.task_id);
                    }
                    OrderCommandKindV1::Cancel { order_id }
                    | OrderCommandKindV1::Amend { order_id, .. } => {
                        order_ids.insert(*order_id);
                    }
                }
            }
            CarryActionV1::Order(
                OrderActionV1::ConfigureAlgorithms(_)
                | OrderActionV1::ConfigureCloseAll(_)
                | OrderActionV1::ConfigureBarController(_)
                | OrderActionV1::ConfigureBarControllerV2 { .. }
                | OrderActionV1::ConfigurePackages(_)
                | OrderActionV1::ConfigurePackagesControlled { .. }
                | OrderActionV1::ConfigurePackagesBudgeted { .. }
                | OrderActionV1::Decision { .. }
                | OrderActionV1::ObservedReport { .. }
                | OrderActionV1::ObservedCorrectionGroup(_)
                | OrderActionV1::ObservedCorrectionBatch(_),
            )
            | CarryActionV1::Product(_) => {
                return invalid("maintenance IOC requires static modeled orders");
            }
            _ => {}
        }
    }
    let Some((started_at, profile, instruments, Some(risk))) = config else {
        return invalid("maintenance IOC requires a declared order risk owner");
    };
    if !source_v2 || profile.report_mode != ReportModeV1::Incremental {
        return invalid("maintenance IOC requires incremental orders and live V2 risk");
    }
    let mut frontiers = BTreeSet::new();
    let mut checks_by_command = BTreeMap::new();
    for (event, check) in checks.values() {
        if event.economic_at != event.available_at
            || event.available_at != event.received_at
            || event.available_at < started_at
            || event.revision != 0
            || !event.fees.is_empty()
            || check.order_id == 0
            || check.order_id > i64::MAX as u64
            || check.task_id == 0
            || check.command_id == 0
            || check.maximum_lots <= 0
            || check.limit_ticks <= 0
            || !request.plan.accounts.contains(&check.account)
        {
            return invalid("invalid maintenance IOC mandate clocks, identity or units");
        }
        let product = instruments
            .iter()
            .find(|b| b.symbol == check.symbol)
            .and_then(|binding| match binding.kind {
                OrderInstrumentKindV1::Position { instrument } => request
                    .plan
                    .instruments
                    .get(instrument.0 as usize)
                    .map(|d| d.product),
                OrderInstrumentKindV1::Spot { .. } => None,
            });
        if product != Some(FinancialProductV1::Linear) {
            return invalid("maintenance IOC requires a declared linear instrument");
        }
        let Some(owner) = risk.profiles.iter().find(|p| p.account == check.account) else {
            return invalid("maintenance IOC requires an owned gross risk profile");
        };
        let group = match owner.method {
            RiskMethodV1::Gross | RiskMethodV1::TieredGross(_) => {
                (false, u64::from(check.account.0))
            }
            RiskMethodV1::CrossGross(id) => (true, id),
            _ => return invalid("maintenance IOC requires gross risk"),
        };
        if !frontiers.insert((group, event.available_at))
            || !order_ids.insert(check.order_id)
            || !task_ids.insert(check.task_id)
            || !command_ids.insert(check.command_id)
        {
            return invalid("maintenance IOC must have distinct IDs and risk-group frontiers");
        }
        checks_by_command.insert(check.command_id, (*event, *check));
    }
    if let Some(plan) = business_plan {
        for response in &plan.responses {
            let response_event =
                business_events
                    .get(&response.event_id)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "missing maintenance business response event",
                    ))?;
            let mut causes = response_event.causes.iter().filter_map(|id| checks.get(id));
            let cause = causes.next();
            let valid = match checks_by_command.get(&response.command_id) {
                None => cause.is_none(),
                Some((event, check)) => {
                    cause.is_some_and(|(row, _)| row.event_id == event.event_id)
                        && causes.next().is_none()
                        && response.order_id == check.order_id
                        && response.revision_id == 0
                        && response.economic_at >= event.available_at
                        && response.effective_at > event.available_at
                        && matches!(
                            response.outcome,
                            OrderBusinessOutcomeV1::PlaceAccepted
                                | OrderBusinessOutcomeV1::PlaceRejected
                        )
                }
            };
            if !valid {
                return invalid(
                    "maintenance business response must bind its mandate identity and follow its decision clock",
                );
            }
        }
    }
    Ok(())
}
