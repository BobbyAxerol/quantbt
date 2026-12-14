//! Validate authored maintenance mandates before constructing an account.
use super::invalid;
use crate::{
    account::{
        carry::{CarryActionV1, CarryBundleV1, CarryEventV1},
        native_currency::{
            FinancialAdmissionV1, FinancialErrorV1, FinancialProductV1, FinancialReplayRequestV1,
            FinancialResult, PositionSideV1,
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
    super::binance_takeover::validate_binance_takeover_ingress(request, bundle)?;
    super::okx_liquidation_ingress::validate_okx_liquidation_ingress(request, bundle)?;
    let mut checks = BTreeMap::new();
    for event in &bundle.events {
        if let CarryActionV1::Order(action) = &event.action
            && let Some(check) = action.maintenance_authority()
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
    let fidelity = bundle.events.iter().find_map(|row| match &row.action {
        CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(spec))
            if spec.fidelity.has_modeled_maintenance() =>
        {
            Some(spec.fidelity)
        }
        _ => None,
    });
    let modeled_bounds = fidelity.and_then(|profile| profile.modeled_suffix_bounds());
    let joint = fidelity.and_then(|profile| profile.modeled_cross_markets());
    if modeled_bounds.is_some() && checks.len() > 8 {
        return invalid("modeled BAR maintenance exceeds the mandate bound");
    }
    let shared_pool = modeled_bounds.is_some() && request.plan.accounts.len() > 1;
    let hedge_roster = bundle
        .events
        .iter()
        .filter(|row| {
            matches!(
                row.action,
                CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(_))
            )
        })
        .count();
    let physical_hedge = hedge_roster != 0;
    let multiple = shared_pool && (joint.is_some() || hedge_roster == 2);
    let cross_minute = checks.values().any(|(row, _)| {
        matches!(
            row.action,
            CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. })
        )
    });
    if shared_pool && joint.is_none() && !(cross_minute && physical_hedge) && checks.len() != 1 {
        return invalid("modeled BAR shared gross pool requires one maintenance mandate");
    }
    if cross_minute
        && (modeled_bounds.is_none() || (shared_pool && joint.is_none() && !physical_hedge))
    {
        return invalid("cross-minute BAR maintenance requires isolated modeled gross risk");
    }
    let delayed = modeled_bounds
        .map(|(open, end)| {
            validate_delayed_checks(
                &checks,
                bundle,
                open,
                end,
                request.valuation.as_of,
                multiple,
            )
        })
        .transpose()?
        .unwrap_or_default();
    // A cumulative prefix can carry only the explicit detection until its
    // declared arrival. An ordinary same-minute link remains isolated-only.
    if shared_pool && !cross_minute && !delayed.is_empty() {
        return invalid("BAR1M_RISK_DELAY: delayed maintenance requires isolated gross risk");
    }
    let mut config = None;
    let mut source_v2 = false;
    let mut order_ids = BTreeSet::new();
    let mut command_ids = BTreeSet::new();
    let mut task_ids = BTreeSet::new();
    let mut bracket = None;
    let mut business_plan = None;
    let mut business_events = BTreeMap::new();
    let mut hedge_scopes = BTreeMap::new();
    for event in &bundle.events {
        match &event.action {
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(scope)) => {
                if hedge_scopes
                    .insert((scope.account, scope.symbol), (event.available_at, scope))
                    .is_some()
                {
                    return invalid("maintenance requires distinct physical hedge bindings");
                }
            }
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
                if specs.is_empty() || specs.len() > 2 || bracket.replace(specs).is_some() {
                    return invalid("modeled BAR maintenance requires declared bracket owners");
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
    let quotes_by_event: BTreeMap<_, _> = bundle
        .events
        .iter()
        .filter_map(|event| match &event.action {
            CarryActionV1::Order(OrderActionV1::Opportunity(quote)) => {
                Some((event.event_id, (event, quote)))
            }
            _ => None,
        })
        .collect();
    let mut frontiers: BTreeMap<_, BTreeSet<_>> = BTreeMap::new();
    // A collateral-only member cannot acquire the two-trader latency contract.
    let delayed_hedge_pool = profile.submit_latency_ns > 0
        && modeled_bounds.is_none()
        && request.plan.accounts.len() == 2
        && hedge_scopes.len() == 2
        && hedge_scopes
            .values()
            .all(|(_, scope)| !scope.position_sides.is_empty())
        && request
            .plan
            .accounts
            .iter()
            .all(|a| hedge_scopes.keys().any(|(owner, _)| owner == a))
        && risk
            .profiles
            .iter()
            .all(|p| matches!(p.method, RiskMethodV1::CrossGross(_)))
        && crate::account::risk::declared_hedge_pool(risk, &request.plan.accounts).is_some();
    let mut ranked_arrivals = BTreeSet::new();
    let mut checks_by_command = BTreeMap::new();
    let mut modeled_quotes = BTreeMap::new();
    let mut venue_quotes = BTreeSet::new();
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
        let Some(owner) = risk.profiles.iter().find(|p| p.account == check.account) else {
            return invalid("maintenance IOC requires an owned risk profile");
        };
        if !(product == Some(FinancialProductV1::Linear)
            || (owner.method.is_okx_options() && product == Some(FinancialProductV1::Premium))
            || (owner.method.is_binance_account() && product == Some(FinancialProductV1::Inverse)))
        {
            return invalid("maintenance IOC requires a qualified derivative instrument");
        }
        if let CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide {
            position_side, ..
        }) = &event.action
        {
            let Some(&(scope_at, scope)) = hedge_scopes.get(&(check.account, check.symbol)) else {
                return invalid("physical-side maintenance requires the declared hedge profile");
            };
            if *position_side == PositionSideV1::Net
                || scope.account != check.account
                || scope.symbol != check.symbol
                || scope.position_sides.get(&check.order_id) != Some(position_side)
                || scope_at > event.available_at
                || business_plan.is_some()
                || (profile.submit_latency_ns != 0
                    && !delayed_hedge_pool
                    && (modeled_bounds.is_some()
                        || request.plan.accounts.len() != 1
                        || !matches!(owner.method, RiskMethodV1::Gross)))
                || !matches!(
                    owner.method,
                    RiskMethodV1::Gross
                        | RiskMethodV1::CrossGross(_)
                        | RiskMethodV1::CrossScenario(_)
                )
            {
                return invalid(
                    "maintenance authority does not match hedge side or permitted latency",
                );
            }
        } else if !hedge_scopes.is_empty() {
            let bound = hedge_scopes
                .get(&(check.account, check.symbol))
                .and_then(|(_, scope)| scope.position_sides.get(&check.order_id));
            if !cross_minute
                || !matches!(
                    event.action,
                    CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. })
                )
                || !matches!(bound, Some(PositionSideV1::Long | PositionSideV1::Short))
            {
                return invalid("hedge maintenance requires an explicit physical side");
            }
        }
        if let Some(detection) = delayed.get(&event.event_id)
            && let CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide {
                position_side, ..
            }) = event.action
            && let CarryActionV1::Order(action) = &detection.action
            && hedge_scopes
                .get(&(check.account, check.symbol))
                .and_then(|(_, scope)| {
                    scope
                        .position_sides
                        .get(&action.maintenance_authority()?.order_id)
                })
                != Some(&position_side)
        {
            return invalid("hedge maintenance detection and arrival side mismatch");
        }
        let group = match owner.method {
            RiskMethodV1::Gross | RiskMethodV1::TieredGross(_) => {
                (false, u64::from(check.account.0))
            }
            RiskMethodV1::BinanceAccount(_)
            | RiskMethodV1::OkxOptions(_)
            | RiskMethodV1::OkxAccount(_)
                if modeled_bounds.is_none()
                    && business_plan.is_none()
                    && profile.submit_latency_ns == 0 =>
            {
                (false, u64::from(check.account.0))
            }
            RiskMethodV1::CrossGross(id) => (true, id),
            RiskMethodV1::CrossScenario(id)
                if (modeled_bounds.is_none()
                    || (shared_pool && physical_hedge && joint.is_none()))
                    && business_plan.is_none()
                    && profile.submit_latency_ns == 0 =>
            {
                (true, id)
            }
            _ => {
                return invalid(
                    "maintenance IOC requires gross or immediate joint-scenario authority",
                );
            }
        };
        // Same-clock checks in a delayed hedge pool need distinct explicit
        // microsteps. Their ordering is local to this pool and timestamp.
        let rank = if modeled_bounds.is_some() || delayed_hedge_pool {
            event.microstep
        } else {
            0
        };
        if !delayed_hedge_pool
            && rank != 0
            && (rank > 4
                || !multiple
                || !cross_minute
                || !group.0
                || !delayed.contains_key(&event.event_id)
                || !ranked_arrivals.insert(rank))
        {
            return invalid("invalid modeled BAR pooled maintenance priority");
        }
        let priorities = frontiers.entry((group, event.available_at)).or_default();
        if (!priorities.is_empty()
            && (rank == 0 || priorities.contains(&0) || priorities.contains(&rank)))
            || !order_ids.insert(check.order_id)
            || !task_ids.insert(check.task_id)
            || !command_ids.insert(check.command_id)
        {
            return invalid("maintenance IOC must have distinct IDs and risk-group frontiers");
        }
        priorities.insert(rank);
        if let Some((open, end)) = modeled_bounds {
            let joint_instrument = if let Some(markets) = joint {
                let index = markets.symbols().position(|symbol| symbol == check.symbol);
                if index.is_none()
                    || i128::from(event.available_at) - i128::from(open) < i128::from(MINUTE)
                {
                    return invalid(
                        "modeled BAR cross-market maintenance requires a prior seal and a traded symbol",
                    );
                }
                index.map(|value| value as u32)
            } else {
                None
            };
            let owner_method_matches = if shared_pool {
                (joint.map_or(check.account == request.plan.accounts[0], |markets| {
                    markets.trades(check.account, request.plan.accounts[0])
                }) || hedge_scopes.contains_key(&(check.account, check.symbol)))
                    && matches!(
                        owner.method,
                        RiskMethodV1::CrossGross(_) | RiskMethodV1::CrossScenario(_)
                    )
            } else {
                matches!(owner.method, RiskMethodV1::Gross)
            };
            if business_plan.is_some() || profile.submit_latency_ns != 0 || !owner_method_matches {
                return invalid(
                    "modeled BAR maintenance requires the declared immediate gross policy",
                );
            }
            let brackets = bracket.ok_or(FinancialErrorV1::InvalidInput(
                "modeled BAR maintenance requires one bracket",
            ))?;
            if brackets.iter().any(|spec| {
                let overlaps = |base: u64, id: u64| {
                    id.checked_sub(base)
                        .is_some_and(|step| step <= spec.maximum_actions as u64)
                };
                overlaps(spec.template.order_id, check.order_id)
                    || overlaps(spec.command_id_base, check.command_id)
                    || spec.template.task_id == check.task_id
            }) {
                return invalid("modeled BAR maintenance overlaps bracket identity");
            }
            if let Some((quote_id, liquidity_id)) = validate_modeled_authority(
                event,
                check,
                bundle,
                open..end,
                request,
                delayed.get(&event.event_id).copied(),
                joint_instrument,
            )? && let Some((prior_quote, at, prior_rank)) =
                modeled_quotes.insert(liquidity_id, (quote_id, event.available_at, rank))
                && (prior_quote != quote_id
                    || at != event.available_at
                    || prior_rank == 0
                    || rank == 0)
            {
                return invalid("modeled BAR maintenance quote already binds another mandate");
            }
        }
        if modeled_bounds.is_none()
            && (owner.method.is_binance_account() || owner.method.is_okx_options())
        {
            let mut quotes = event
                .causes
                .iter()
                .filter_map(|cause| quotes_by_event.get(cause).copied());
            if let Some((source, quote)) = quotes.next()
                && (quote.role != OrderLiquidityRoleV1::Taker
                    || quotes.next().is_some()
                    || !venue_quotes.insert(quote.liquidity_id)
                    || source.received_at > event.available_at
                    || source.available_at >= event.available_at
                    || quote.symbol != check.symbol
                    || check.limit_ticks != quote.price_ticks
                    || i128::from(event.available_at) - i128::from(source.available_at)
                        > i128::from(quote.maximum_age_ns))
            {
                return invalid("venue liquidation requires one qualified quote per IOC");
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
    end: i64,
    as_of: i64,
    multiple: bool,
) -> FinancialResult<BTreeMap<u64, &'a CarryEventV1>> {
    let mut delayed = BTreeMap::new();
    let mut detections = BTreeSet::new();
    let minute = |at: i64| (i128::from(at) - i128::from(open)).div_euclid(i128::from(MINUTE));
    let mut explicit_arrivals = BTreeMap::new();
    let hedge = bundle.events.iter().any(|row| {
        matches!(
            row.action,
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(_))
        )
    });
    let quote_cause = |detection: &CarryEventV1| {
        bundle.events.iter().any(|row| {
            detection.causes.contains(&row.event_id)
                && matches!(
                    row.action,
                    CarryActionV1::Order(OrderActionV1::Opportunity(_))
                )
        })
    };
    for (arrival, arrival_check) in checks.values() {
        if let CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 {
            arrival_event_id,
            arrival_at,
            ..
        }) = arrival.action
            && (explicit_arrivals
                .insert(arrival_event_id, arrival_at)
                .is_some()
                || (!multiple && (explicit_arrivals.len() > 1 || checks.len() > 2))
                || !(1..(1 << 56)).contains(&arrival_event_id)
                || arrival_event_id == arrival.event_id
                || arrival_at >= end
                || if hedge {
                    minute(arrival_at) <= minute(arrival.available_at)
                } else {
                    minute(arrival_at) != minute(arrival.available_at) + 1
                }
                || (i128::from(arrival_at) - i128::from(open)) % i128::from(MINUTE) == 0
                || quote_cause(arrival))
        {
            return invalid(
                "cross-minute BAR maintenance requires a quote-free detection and a distinct interior arrival",
            );
        }
        let mut linked = arrival.causes.iter().filter_map(|id| checks.get(id));
        let Some((detection, detection_check)) = linked.next() else {
            continue;
        };
        let correct_link = match detection.action {
            CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 {
                arrival_event_id,
                arrival_at,
                ..
            }) => (arrival_event_id, arrival_at) == (arrival.event_id, arrival.available_at),
            _ => minute(detection.available_at) == minute(arrival.available_at),
        };
        if linked.next().is_some()
            || !matches!(
                arrival.action,
                CarryActionV1::Order(OrderActionV1::MaintenanceCheck(_))
            ) && !(matches!(
                arrival.action,
                CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide { .. })
            ) && matches!(
                detection.action,
                CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. })
            ))
            || !detections.insert(detection.event_id)
            || detection.available_at >= arrival.available_at
            || !correct_link
            || (detection_check.account, detection_check.symbol)
                != (arrival_check.account, arrival_check.symbol)
            || quote_cause(detection)
        {
            return invalid(
                "delayed BAR maintenance requires the earlier quote-free detection for this arrival position and clock",
            );
        }
        delayed.insert(arrival.event_id, *detection);
    }
    if detections.iter().any(|id| delayed.contains_key(id)) {
        return invalid("delayed BAR maintenance checks cannot chain");
    }
    if !explicit_arrivals.is_empty()
        && (checks.len() != explicit_arrivals.len() + delayed.len()
            || explicit_arrivals
                .iter()
                .any(|(id, at)| *at <= as_of && !delayed.contains_key(id)))
    {
        return invalid("cross-minute BAR maintenance requires its declared arrival");
    }
    Ok(delayed)
}

fn validate_modeled_authority(
    event: &CarryEventV1,
    check: &OrderMaintenanceCheckV1,
    bundle: &CarryBundleV1,
    execution_window: std::ops::Range<i64>,
    request: &FinancialReplayRequestV1,
    detection: Option<&CarryEventV1>,
    joint_instrument: Option<u32>,
) -> FinancialResult<Option<(u64, u64)>> {
    let at = event.available_at;
    if !execution_window.contains(&at) {
        return invalid("modeled BAR mandate is outside the execution interval");
    }
    let open = execution_window.start;
    let elapsed = i128::from(at) - i128::from(open);
    let minute_open = at - (elapsed % i128::from(MINUTE)) as i64;
    if at == minute_open {
        return invalid("modeled BAR mandate must be strictly inside a minute");
    }
    let close = minute_open
        .checked_add(MINUTE)
        .ok_or(FinancialErrorV1::Overflow)?;
    let joint = joint_instrument.is_some();
    let joint_detection = joint
        && matches!(
            event.action,
            CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. })
        );
    // A detection only records breach at the decision cursor. A later IOC
    // checks the quoted leg and FX through close, then checks all positions
    // again at posting before mutating the shared ledger.
    let coverage_at = if joint_detection { at } else { close };
    let mut settlements: BTreeSet<_> = request
        .plan
        .instruments
        .iter()
        .map(|row| row.settlement)
        .collect();
    if joint
        && let Some((_, collateral)) =
            super::super::modeled_path_execution::modeled_extra_collateral_wallet(request)?
    {
        settlements.insert(collateral);
    }
    let mut marks = BTreeSet::new();
    let mut fx = BTreeSet::new();
    let mut quote_identity = None;
    let due_funding = |row: &CarryEventV1| {
        matches!(
            row.action,
            CarryActionV1::FundingPayment { .. } | CarryActionV1::FundingCorrection { .. }
        ) && minute_open < row.available_at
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
            } => {
                let target = instrument.0 == 0 || joint_instrument == Some(instrument.0);
                let (earliest, through) = if target {
                    (minute_open, coverage_at)
                } else {
                    (open, at)
                };
                if (!joint && !target)
                    || instrument.0 as usize >= request.plan.instruments.len()
                    || source.economic_at < earliest
                    || source.available_at > at
                    || i128::from(through) - i128::from(source.economic_at)
                        > i128::from(*maximum_age_ns)
                {
                    return invalid("invalid modeled BAR maintenance mark authority");
                }
                if !marks.insert(*instrument) {
                    return invalid("modeled BAR maintenance requires one current mark per market");
                }
            }
            CarryActionV1::FxObservation {
                asset,
                maximum_age_ns,
                ..
            } if settlements.contains(asset)
                && source.economic_at >= minute_open
                && source.available_at <= at
                && i128::from(coverage_at) - i128::from(source.economic_at)
                    <= i128::from(*maximum_age_ns) =>
            {
                if !fx.insert(*asset) {
                    return invalid(
                        "modeled BAR maintenance requires one FX observation per settlement",
                    );
                }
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
                if quote_identity
                    .replace((source.event_id, quote.liquidity_id))
                    .is_some()
                {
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
            CarryActionV1::Order(
                OrderActionV1::MaintenanceCheck(_)
                | OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. },
            ) if detection.is_some_and(|row| row.event_id == source.event_id) => {}
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding))
                if matches!(
                    event.action,
                    CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide { .. })
                ) && binding.account == check.account
                    && binding.symbol == check.symbol => {}
            CarryActionV1::FundingPayment { .. } | CarryActionV1::FundingCorrection { .. }
                if due_funding(source) => {}
            _ => return invalid("invalid modeled BAR maintenance cause"),
        }
    }
    if marks.len()
        != (if joint {
            request.plan.instruments.len()
        } else {
            1
        })
        || fx != settlements
    {
        return invalid(
            "modeled BAR maintenance requires distinct qualified mark, FX and optional quote causes",
        );
    }
    if joint {
        for instrument in marks {
            let latest = bundle.events.iter().filter(|source| {
                source.available_at <= at && matches!(source.action,
                    CarryActionV1::MarkObservation { instrument: target, .. } if target == instrument)
            }).max_by_key(|source| (source.available_at, source.event_id));
            if latest.is_none_or(|source| !event.causes.contains(&source.event_id)) {
                return invalid(
                    "modeled BAR cross-market maintenance requires the latest available marks",
                );
            }
        }
        for currency in fx {
            let latest = bundle
                .events
                .iter()
                .filter(|source| {
                    source.available_at <= at
                        && matches!(source.action,
                    CarryActionV1::FxObservation { asset, .. } if asset == currency)
                })
                .max_by_key(|source| (source.available_at, source.event_id));
            if latest.is_none_or(|source| !event.causes.contains(&source.event_id)) {
                return invalid(
                    "modeled BAR cross-market maintenance requires the latest available FX",
                );
            }
        }
    }
    Ok(quote_identity)
}

#[cfg(test)]
mod tests {
    use super::{
        super::test_support::{A, fixture},
        *,
    };
    use crate::{
        account::{carry::CARRY_SCHEMA_V1, native_currency::FinancialRetentionV1},
        orders::liquidity_v1::{LiquidityFidelityV1, LiquiditySpecV1},
    };
    use quantbt_domain::ids::AccountId;
    use std::sync::Arc;

    #[test]
    fn coherent_pool_refuses_same_minute_delayed_maintenance_links() {
        let (session, _) = fixture(100, 0);
        let mut plan = session.account.plan.clone();
        let shared = Arc::make_mut(&mut plan);
        shared.accounts.push(AccountId(1));
        shared.instruments.push(shared.instruments[0].clone());
        let mut opening = session.account.state().clone();
        opening.positions.clear();
        let mut valuation = session.frame.clone();
        valuation.as_of = 2 * MINUTE;
        let request = FinancialReplayRequestV1 {
            version: 1,
            plan,
            opening,
            operations: vec![],
            admission: FinancialAdmissionV1::ModelProposal,
            retention: FinancialRetentionV1::Audit,
            valuation,
        };
        let event = |event_id, at, causes, action| CarryEventV1 {
            event_id,
            source_id: event_id,
            source_sequence: 0,
            economic_at: at,
            available_at: at,
            received_at: at,
            microstep: 0,
            revision: 0,
            causes,
            fees: vec![],
            action: CarryActionV1::Order(action),
        };
        let check = |id, at, causes| {
            event(
                id,
                at,
                causes,
                OrderActionV1::MaintenanceCheck(OrderMaintenanceCheckV1 {
                    account: A,
                    symbol: 0,
                    order_id: id,
                    task_id: id,
                    command_id: id,
                    maximum_lots: 1,
                    limit_ticks: 100,
                }),
            )
        };
        let mut bundle = CarryBundleV1 {
            version: CARRY_SCHEMA_V1,
            events: vec![
                event(
                    1,
                    0,
                    vec![],
                    OrderActionV1::ConfigureLiquidity(LiquiditySpecV1 {
                        revision: 1,
                        model_id: 1,
                        fidelity: LiquidityFidelityV1::ModeledBarPathCrossMarketV1 {
                            execution_open_at: 0,
                            execution_end_at: 2 * MINUTE,
                            primary_symbol: 0,
                            hedge_symbol: 1,
                        },
                        maximum_levels: 1,
                        maximum_age_ns: MINUTE,
                        participation_ppm: Some(1_000_000),
                    }),
                ),
                check(2, MINUTE + 20, vec![]),
                check(3, MINUTE + 30, vec![2]),
            ],
            maximum_events: 16,
            max_events_per_timestamp: 16,
            max_microstep: 16,
        };
        assert_eq!(
            validate_maintenance_ingress(&request, &bundle),
            invalid("BAR1M_RISK_DELAY: delayed maintenance requires isolated gross risk")
        );
        // Two independent checks can reach the next ingress gate.
        bundle.events[2].causes.clear();
        assert_eq!(
            validate_maintenance_ingress(&request, &bundle),
            invalid("maintenance IOC requires a declared order risk owner")
        );
    }
}
