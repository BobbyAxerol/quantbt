//! Validate authored maintenance mandates before constructing an account.
use super::invalid;
use crate::{
    account::{
        carry::{CarryActionV1, CarryBundleV1, CarryEventV1},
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
        if let CarryActionV1::Order(OrderActionV1::MaintenanceCheck(check)) = &event.action
            && let Some((prior, _)) = checks.insert(event.event_id, (event, check))
            && prior != event
        {
            return invalid("conflicting maintenance check event identity");
        }
    }
    if checks.is_empty() {
        return Ok(());
    }
    if request.admission != FinancialAdmissionV1::ModelProposal {
        return invalid("maintenance IOC requires modeled admission");
    }
    let modeled_bounds = bundle.events.iter().find_map(|row| match &row.action {
        CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(spec))
            if spec.fidelity.has_modeled_maintenance() =>
        {
            spec.fidelity.modeled_suffix_bounds()
        }
        _ => None,
    });
    if modeled_bounds.is_some() && checks.len() > 8 {
        return invalid("modeled BAR maintenance exceeds the mandate bound");
    }
    let shared_pool = modeled_bounds.is_some() && request.plan.accounts.len() == 2;
    if shared_pool && checks.len() != 1 {
        return invalid("modeled BAR shared gross pool requires one maintenance mandate");
    }
    let delayed = modeled_bounds
        .map(|(open, _)| validate_delayed_checks(&checks, bundle, open))
        .transpose()?
        .unwrap_or_default();
    let mut config = None;
    let mut source_v2 = false;
    let mut order_ids = BTreeSet::new();
    let mut command_ids = BTreeSet::new();
    let mut task_ids = BTreeSet::new();
    let mut bracket = None;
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
            CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(specs))
                if modeled_bounds.is_some() =>
            {
                let [spec] = specs.as_slice() else {
                    return invalid("modeled BAR maintenance requires one bracket");
                };
                if bracket.replace(spec).is_some() {
                    return invalid("modeled BAR maintenance requires one bracket");
                }
            }
            CarryActionV1::Order(OrderActionV1::Decision { .. }) if modeled_bounds.is_some() => {}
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
    let mut modeled_quotes = BTreeSet::new();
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
        if let Some((open, end)) = modeled_bounds {
            let owner_method_matches = if shared_pool {
                check.account == request.plan.accounts[0]
                    && matches!(owner.method, RiskMethodV1::CrossGross(_))
            } else {
                matches!(owner.method, RiskMethodV1::Gross)
            };
            if business_plan.is_some() || profile.submit_latency_ns != 0 || !owner_method_matches {
                return invalid(
                    "modeled BAR maintenance requires the declared immediate gross policy",
                );
            }
            let spec = bracket.ok_or(FinancialErrorV1::InvalidInput(
                "modeled BAR maintenance requires one bracket",
            ))?;
            let overlaps = |base: u64, id: u64| {
                id.checked_sub(base)
                    .is_some_and(|step| step <= spec.maximum_actions as u64)
            };
            if overlaps(spec.template.order_id, check.order_id)
                || overlaps(spec.command_id_base, check.command_id)
                || spec.template.task_id == check.task_id
            {
                return invalid("modeled BAR maintenance overlaps bracket identity");
            }
            if let Some(quote) = validate_modeled_authority(
                event,
                check,
                bundle,
                open,
                end,
                request,
                delayed.get(&event.event_id).copied(),
            )? && !modeled_quotes.insert(quote)
            {
                return invalid("modeled BAR maintenance quote already binds another mandate");
            }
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

const MINUTE: i64 = 60_000_000_000;

fn validate_delayed_checks<'a>(
    checks: &BTreeMap<u64, (&'a CarryEventV1, &'a OrderMaintenanceCheckV1)>,
    bundle: &CarryBundleV1,
    open: i64,
) -> FinancialResult<BTreeMap<u64, &'a CarryEventV1>> {
    let mut delayed = BTreeMap::new();
    let mut detections = BTreeSet::new();
    let minute = |at: i64| (i128::from(at) - i128::from(open)).div_euclid(i128::from(MINUTE));
    for (arrival, arrival_check) in checks.values() {
        let mut linked = arrival.causes.iter().filter_map(|id| checks.get(id));
        let Some((detection, detection_check)) = linked.next() else {
            continue;
        };
        if linked.next().is_some()
            || !detections.insert(detection.event_id)
            || detection.available_at >= arrival.available_at
            || minute(detection.available_at) != minute(arrival.available_at)
            || (detection_check.account, detection_check.symbol)
                != (arrival_check.account, arrival_check.symbol)
            || bundle.events.iter().any(|row| {
                detection.causes.contains(&row.event_id)
                    && matches!(
                        row.action,
                        CarryActionV1::Order(OrderActionV1::Opportunity(_))
                    )
            })
        {
            return invalid(
                "delayed BAR maintenance requires one earlier quote-free same-minute detection",
            );
        }
        delayed.insert(arrival.event_id, *detection);
    }
    if detections.iter().any(|id| delayed.contains_key(id)) {
        return invalid("delayed BAR maintenance checks cannot chain");
    }
    Ok(delayed)
}

fn validate_modeled_authority(
    event: &CarryEventV1,
    check: &OrderMaintenanceCheckV1,
    bundle: &CarryBundleV1,
    open: i64,
    end: i64,
    request: &FinancialReplayRequestV1,
    detection: Option<&CarryEventV1>,
) -> FinancialResult<Option<u64>> {
    let at = event.available_at;
    if !(open..end).contains(&at) {
        return invalid("modeled BAR mandate is outside the execution interval");
    }
    let elapsed = i128::from(at) - i128::from(open);
    let minute_open = at - (elapsed % i128::from(MINUTE)) as i64;
    if at == minute_open {
        return invalid("modeled BAR mandate must be strictly inside a minute");
    }
    let close = minute_open
        .checked_add(MINUTE)
        .ok_or(FinancialErrorV1::Overflow)?;
    let settled = request
        .plan
        .instruments
        .first()
        .ok_or(FinancialErrorV1::InvalidInput(
            "modeled BAR maintenance requires a native position",
        ))?
        .settlement;
    let mut marks = 0;
    let mut fx = 0;
    let mut liquidity_id = None;
    let due_funding = |row: &CarryEventV1| {
        matches!(row.action, CarryActionV1::FundingPayment { .. })
            && minute_open < row.available_at
            && row.available_at <= at
    };
    if bundle
        .events
        .iter()
        .any(|source| due_funding(source) && !event.causes.contains(&source.event_id))
    {
        return invalid("modeled BAR maintenance must bind due funding");
    }
    for source in bundle
        .events
        .iter()
        .filter(|row| event.causes.contains(&row.event_id))
    {
        match &source.action {
            CarryActionV1::MarkObservation {
                instrument,
                maximum_age_ns,
                ..
            } if instrument.0 == 0
                && source.economic_at >= minute_open
                && source.available_at <= at
                && i128::from(close) - i128::from(source.economic_at)
                    <= i128::from(*maximum_age_ns) =>
            {
                marks += 1
            }
            CarryActionV1::FxObservation {
                asset,
                maximum_age_ns,
                ..
            } if *asset == settled
                && source.economic_at >= minute_open
                && source.available_at <= at
                && i128::from(close) - i128::from(source.economic_at)
                    <= i128::from(*maximum_age_ns) =>
            {
                fx += 1
            }
            CarryActionV1::Order(OrderActionV1::Opportunity(quote))
                if quote.symbol == check.symbol
                    && quote.role == OrderLiquidityRoleV1::Taker
                    && source.economic_at >= minute_open
                    && source.received_at <= at
                    && detection.is_none_or(|row| source.economic_at > row.available_at)
                    && i128::from(at) - i128::from(source.economic_at)
                        <= i128::from(quote.maximum_age_ns) =>
            {
                if liquidity_id.replace(quote.liquidity_id).is_some() {
                    return invalid(
                        "modeled BAR maintenance requires at most one quote per mandate",
                    );
                }
            }
            CarryActionV1::Order(
                OrderActionV1::Configure { .. }
                | OrderActionV1::ConfigureRiskObservationsV2(_)
                | OrderActionV1::ConfigureLiquidity(_),
            ) => {}
            CarryActionV1::Order(OrderActionV1::MaintenanceCheck(_))
                if detection.is_some_and(|row| row.event_id == source.event_id) => {}
            CarryActionV1::FundingPayment { .. } if due_funding(source) => {}
            _ => return invalid("invalid modeled BAR maintenance cause"),
        }
    }
    if marks != 1 || fx != 1 {
        return invalid(
            "modeled BAR maintenance requires distinct qualified mark, FX and optional quote causes",
        );
    }
    Ok(liquidity_id)
}
