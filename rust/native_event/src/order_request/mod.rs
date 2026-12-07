//! Cold, opt-in lowering into the existing CarrySession actor/financial owner.
//!
//! Proposed OrderExecutionBundle fields (defaults apply only to absent attrs):
//! maximum_events: int = 65_536, max_events_per_timestamp: int = 4_096,
//! max_microstep: int = 1_024. Event/density bounds are 1..=1_000_000;
//! microstep is 0..=u32::MAX. Effective limits are minima with existing carry.
//! maximum_events includes financial inputs, setup, decisions and generated
//! nodes retained by the existing clock; no automatic capacity growth occurs.
//!
//! Setup is event 2^56. Decision ordinal n (1-based, tuple order) is both event
//! and decision ID 2^56+n. Each internal source is 2^63|event_id, sequence zero.
//! External fields are preserved; setup is their sole added causal dependency.
mod algorithms;
mod business;
mod campaign_slots;
mod close_all;
mod commands;
mod guards;
mod limits;
mod liquidity;
mod model;
mod packages;
mod parse;
mod recorded;
mod recorded_algorithms;
mod risk_observations;
mod setup_dependencies;
use setup_dependencies::{ALGORITHM_SETUP_ID, LIQUIDITY_SETUP_ID};
mod rules;

use guards::{INTERNAL_SOURCE, SETUP_ID};
use limits::Limits;
use parse::*;
use pyo3::prelude::*;
use quantbt_engine::{
    account::{carry::*, native_currency::FinancialReplayRequestV1, risk::RiskRequestV1},
    orders::execution_v1::*,
};

/// Initial admission risk is not the final-report risk snapshot. Decode both
/// with the same shared schema and keep the original observation vintages.
pub(crate) fn initial_risk(
    request: &Bound<'_, PyAny>,
    native: &FinancialReplayRequestV1,
) -> PyResult<Option<RiskRequestV1>> {
    let Some(bundle) = optional_attr(request, "order_bundle")? else {
        return Ok(None);
    };
    if bundle.is_none() {
        return Ok(None);
    }
    let Some(value) = optional_attr(&bundle, "initial_risk")? else {
        return Ok(None);
    };
    let mut frame = native.valuation.clone();
    frame.as_of = signed(&bundle, "started_at")?;
    crate::risk_request::lower_record(&value, &frame, &native.plan)
}

pub(crate) fn callback_commands(
    values: &Bound<'_, PyAny>,
    maximum: usize,
) -> PyResult<Vec<OrderCommandV1>> {
    use pyo3::types::PyTuple;
    if !values.is_exact_instance_of::<PyTuple>() {
        return Err(error("callback commands must be an immutable tuple"));
    }
    let values = values.cast::<PyTuple>()?;
    if values.len() > maximum {
        return Err(error("callback command capacity"));
    }
    values.iter().map(|row| commands::command(&row)).collect()
}

pub(crate) fn recorded_algorithm_callbacks_permitted(commands: &[OrderCommandV1]) -> bool {
    recorded_algorithms::callback_commands_permitted(commands)
}

pub(crate) fn has_recorded_risk(carry: Option<&CarryBundleV1>) -> bool {
    carry.is_some_and(|bundle| {
        bundle.events.iter().any(|event| {
            matches!(
                event.action,
                CarryActionV1::Order(OrderActionV1::ConfigureRiskObservations(
                    OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1
                ))
            )
        })
    })
}

fn internal(id: u64, at: i64, action: OrderActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: INTERNAL_SOURCE | id,
        source_sequence: 0,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 0,
        causes: if id == SETUP_ID {
            vec![]
        } else {
            vec![SETUP_ID]
        },
        fees: vec![],
        action: CarryActionV1::Order(action),
    }
}

fn external(
    row: &Bound<'_, PyAny>,
    action: OrderActionV1,
    started_at: i64,
    limits: Limits,
) -> PyResult<CarryEventV1> {
    let economic_at = signed(row, "economic_at")?;
    let available_at = signed(row, "available_at")?;
    let received_at = signed(row, "received_at")?;
    if economic_at > available_at || available_at > received_at || available_at < started_at {
        return Err(error(
            "event times require economic_at <= available_at <= received_at and available_at >= started_at",
        ));
    }
    let microstep = small(row, "microstep")?;
    if microstep > limits.max_microstep {
        return Err(error("external microstep exceeds combined max_microstep"));
    }
    Ok(CarryEventV1 {
        event_id: bounded(row, "event_id", 0, SETUP_ID - 1)?,
        source_id: bounded(row, "source_id", 1, INTERNAL_SOURCE - 1)?,
        source_sequence: unsigned(row, "source_sequence")?,
        economic_at,
        available_at,
        received_at,
        microstep,
        revision: 0,
        causes: vec![SETUP_ID],
        fees: vec![],
        action: CarryActionV1::Order(action),
    })
}

/// Returns false only when order_bundle is absent/None. On any error, carry is
/// unchanged. Call once after financial/risk/carry/product lowering, before
/// constructing the existing CarrySession; this function creates no runtime.
pub(crate) fn merge(
    request: &Bound<'_, PyAny>,
    native: &FinancialReplayRequestV1,
    risk: Option<&RiskRequestV1>,
    carry: &mut Option<CarryBundleV1>,
    working: Option<&WorkingOrderHandoffV1>,
    streaming: bool,
) -> PyResult<bool> {
    let Some(bundle) = optional_attr(request, "order_bundle")? else {
        return Ok(false);
    };
    if bundle.is_none() {
        return Ok(false);
    }
    let order_schema = unsigned(&bundle, "schema_version")?;
    if !matches!(order_schema, 1 | 2) {
        return Err(error("unsupported schema_version"));
    }
    if order_schema == 2 || recorded_algorithms::is_variant(&bundle)? {
        recorded_algorithms::validate(&bundle, request)?;
    }
    let limits = Limits::read(&bundle, carry.as_ref())?;
    let business_plan = business::plan(&bundle)?;
    let risk_observations = risk_observations::source(&bundle, risk, native)?;
    let product_lifecycle = optional_attr(request, "product_bundle")?.is_some_and(|v| !v.is_none());
    let modeled_option_expiry = product_lifecycle
        && risk_observations == Some(OrderRiskObservationSourceV1::CommittedCarryPricesV2)
        && risk.is_some_and(|request| {
            request.profiles.len() == 1 && request.profiles[0].method.is_okx_options()
        })
        && carry.as_ref().is_some_and(|bundle| {
            bundle.events.iter().all(|row| match &row.action {
                CarryActionV1::Product(action) => {
                    action.supports_modeled_okx_expiry()
                        && match action {
                            quantbt_engine::account::products::ProductActionV1::Define(profile) => {
                                native
                                    .plan
                                    .instruments
                                    .get(profile.instrument.0 as usize)
                                    .is_some_and(|definition| {
                                        definition.settlement == profile.settlement
                                    })
                            }
                            _ => true,
                        }
                }
                CarryActionV1::MarkObservation { .. } | CarryActionV1::FxObservation { .. } => true,
                _ => false,
            })
        });
    if risk_observations.is_some()
        && product_lifecycle
        && risk_observations != Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1)
        && !modeled_option_expiry
    {
        return Err(error(
            "committed order-risk observations do not support product-managed marks",
        ));
    }
    if risk_observations == Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1)
        && carry.as_ref().is_some_and(|bundle| {
            bundle.events.iter().any(|event| {
                matches!(&event.action,
            CarryActionV1::Product(action) if !action.supports_recorded_gross_margin())
            })
        })
    {
        return Err(error(
            "recorded order risk requires ordinary linear futures expiry and payment",
        ));
    }
    let scheduled = rows(&bundle, "scheduled_commands", limits.maximum_events)?;
    let opportunities = rows(&bundle, "opportunities", limits.maximum_events)?;
    let decisions = rows(&bundle, "decision_times", limits.maximum_events)?;
    let fee_profiles = rows(&bundle, "fee_profiles", 16)?;
    let definitions = rows(&bundle, "definition_events", 4096)?;
    let reports = optional_attr(&bundle, "recorded_reports")?
        .map(|_| rows(&bundle, "recorded_reports", limits.maximum_events))
        .transpose()?;
    let liquidity_bundle =
        optional_attr(&bundle, "liquidity_bundle")?.filter(|value| !value.is_none());
    let algorithm_bundle =
        optional_attr(&bundle, "algorithm_bundle")?.filter(|value| !value.is_none());
    let package_bundle = optional_attr(&bundle, "package_bundle")?.filter(|value| !value.is_none());
    let recorded = reports.as_ref().is_some_and(|rows| !rows.is_empty());
    if modeled_option_expiry
        && (!decisions.is_empty()
            || liquidity_bundle.is_some()
            || algorithm_bundle.is_some()
            || package_bundle.is_some()
            || business_plan.is_some())
    {
        return Err(error(
            "OKX cash expiry requires ordinary scheduled option orders",
        ));
    }
    if risk_observations == Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1)
        && (order_schema != 1
            || !opportunities.is_empty()
            || !fee_profiles.is_empty()
            || !definitions.is_empty()
            || business_plan.is_some()
            || carry.as_ref().is_some_and(|bundle| {
                bundle
                    .events
                    .iter()
                    .any(|event| matches!(event.action, CarryActionV1::Order(_)))
            }))
    {
        return Err(error(
            "recorded order risk requires ordinary recorded execution as the sole order fill source",
        ));
    }
    if recorded
        && (!opportunities.is_empty()
            || liquidity_bundle.is_some()
            || (algorithm_bundle.is_some() && order_schema != 2)
            || package_bundle.is_some()
            || !fee_profiles.is_empty()
            || !definitions.is_empty()
            || business_plan.is_some())
    {
        return Err(error(
            "recorded reports cannot mix synthetic execution or fee/definition revisions",
        ));
    }
    let algorithm_rows = algorithm_bundle
        .as_ref()
        .map(|value| rows(value, "observations", 100_000))
        .transpose()?;
    let liquidity_rows = match &liquidity_bundle {
        Some(value) => {
            if unsigned(value, "schema_version")? != 1
                || (!opportunities.is_empty()
                    && !crate::financial_transport::modeled_bar_maintenance_fidelity(&text(
                        &value.getattr("profile")?,
                        "fidelity",
                    )?))
            {
                return Err(error(
                    "unsupported liquidity schema or mixed opportunity budgets",
                ));
            }
            Some(rows(value, "events", 100_000)?)
        }
        None => None,
    };
    limits.input_size(&[
        native.operations.len(),
        carry.as_ref().map_or(0, |bundle| bundle.events.len()),
        1,
        business_plan
            .as_ref()
            .map_or(0, |plan| 1 + plan.responses.len()),
        usize::from(risk_observations.is_some()),
        scheduled.len(),
        opportunities.len(),
        decisions.len(),
        fee_profiles.len(),
        definitions.len(),
        reports.as_ref().map_or(0, |value| value.len()),
        liquidity_rows.as_ref().map_or(0, |value| value.len() + 1),
        algorithm_rows.as_ref().map_or(0, |value| value.len() + 1),
    ])?;
    let started_at = signed(&bundle, "started_at")?;
    guards::external_inputs(native, risk, carry.as_ref(), started_at, working)?;
    let profile = model::profile(&bundle.getattr("profile")?)?;
    let instruments = model::instruments(&bundle, &native.plan)?;
    let slot_policy = campaign_slots::policy(&bundle, native, risk, carry.as_ref(), &instruments)?;
    let close_all_specs = if let Some(value) = &algorithm_bundle {
        match unsigned(value, "schema_version")? {
            1 => Vec::new(),
            2 => {
                if recorded
                    || package_bundle.is_some()
                    || business_plan.is_some()
                    || !definitions.is_empty()
                    || !fee_profiles.is_empty()
                    || !native.operations.is_empty()
                    || carry.as_ref().is_some_and(|b| !b.events.is_empty())
                    || optional_attr(request, "product_bundle")?.is_some_and(|v| !v.is_none())
                {
                    return Err(error(
                        "close-all cannot mix external lifecycle/operation controllers",
                    ));
                }
                close_all::specs(
                    value,
                    &scheduled,
                    &instruments,
                    &profile,
                    native,
                    started_at,
                )?
            }
            _ => return Err(error("unsupported algorithm schema")),
        }
    } else {
        Vec::new()
    };
    let mut added = Vec::with_capacity(1 + scheduled.len() + opportunities.len() + decisions.len());
    added.push(internal(
        SETUP_ID,
        started_at,
        OrderActionV1::Configure {
            profile: profile.clone(),
            instruments,
            // Keep its own risk numeraire, frame, scenarios and currency rules.
            risk: risk.map(|request| Box::new(request.clone())),
        },
    ));
    let risk_observations_setup_id = risk_observations::setup_id(risk_observations);
    if let Some(source) = risk_observations {
        added.push(internal(
            risk_observations_setup_id,
            started_at,
            if source == OrderRiskObservationSourceV1::CommittedCarryPricesV2 {
                // Reporting horizon is not an immutable setup-source clock.
                // The receiver also binds this copy to started_at; keep raw
                // price clocks, ages and revisions unchanged across append.
                let mut opening = native.valuation.clone();
                opening.as_of = started_at;
                OrderActionV1::ConfigureRiskObservationsV2(Box::new(opening))
            } else {
                OrderActionV1::ConfigureRiskObservations(source)
            },
        ));
    }
    if let Some(value) = &liquidity_bundle {
        let liquidity = liquidity::spec(&value.getattr("profile")?)?;
        let action = if optional_attr(value, "stp_accounts")?.is_some() {
            let accounts = rows(value, "stp_accounts", 256)?
                .iter()
                .map(|row| {
                    let mode = match row.getattr("mode")?.extract::<&str>()? {
                        "cancel_taker" => SyntheticStpModeV1::CancelTaker,
                        "cancel_maker" => SyntheticStpModeV1::CancelMaker,
                        "cancel_both" => SyntheticStpModeV1::CancelBoth,
                        _ => return Err(error("unknown synthetic depth STP mode")),
                    };
                    Ok(SyntheticStpAccountV1 {
                        account: crate::financial_request::physical(bounded(
                            &row,
                            "account",
                            0,
                            u64::from(u32::MAX),
                        )?
                            as i64)?,
                        group: bounded(&row, "group", 0, u64::MAX)?,
                        mode,
                    })
                })
                .collect::<PyResult<Vec<_>>>()?;
            OrderActionV1::ConfigureSyntheticDepthStp {
                liquidity,
                accounts,
            }
        } else {
            OrderActionV1::ConfigureLiquidity(liquidity)
        };
        added.push(internal(LIQUIDITY_SETUP_ID, started_at, action));
    }
    if let Some(value) = &algorithm_bundle {
        if !close_all_specs.is_empty() {
            added.push(internal(
                ALGORITHM_SETUP_ID,
                started_at,
                OrderActionV1::ConfigureCloseAll(close_all_specs),
            ));
        } else {
            let specs = algorithms::specs(value, &scheduled, started_at, native.valuation.as_of)?;
            if specs.iter().any(|spec| {
                !added.iter().any(|event| {
                    matches!(&event.action,
            CarryActionV1::Order(OrderActionV1::Configure { instruments, .. })
            if instruments.iter().any(|binding| binding.symbol == spec.template.symbol))
                })
            }) {
                return Err(error("algorithm instrument not bound"));
            }
            added.push(internal(
                ALGORITHM_SETUP_ID,
                started_at,
                OrderActionV1::ConfigureAlgorithms(specs),
            ));
        }
        if let Some(values) = &algorithm_rows {
            for row in values.iter() {
                added.push(external(
                    &row,
                    algorithms::observation(&row)?,
                    started_at,
                    limits,
                )?);
            }
        }
    }
    for (index, row) in fee_profiles.iter().enumerate() {
        // High setup subrange leaves existing decision IDs stable. The shared
        // setup cause still orders configuration before any command arrival.
        added.push(internal(
            SETUP_ID + (1 << 55) + index as u64,
            started_at,
            rules::fees(&row)?,
        ));
    }
    for row in definitions.iter() {
        let action = rules::definition(&row, &native.plan)?;
        added.push(external(&row, action, started_at, limits)?);
    }
    for row in scheduled.iter() {
        let command = commands::command(&row.getattr("command")?)?;
        if recorded {
            let lots = match &command.kind {
                OrderCommandKindV1::Place(intent) => {
                    matches!(intent.demand, OrderDemandV1::Lots(_))
                }
                OrderCommandKindV1::Amend { total, .. } => matches!(total, OrderDemandV1::Lots(_)),
                OrderCommandKindV1::Cancel { .. } => true,
            };
            if !lots {
                return Err(error("recorded reports require lots-based commands"));
            }
        }
        let event = external(&row, OrderActionV1::Submit(command), started_at, limits)?;
        if let CarryActionV1::Order(OrderActionV1::Submit(command)) = &event.action {
            commands::scheduled_time(command, &profile, event.received_at)?;
        }
        added.push(event);
    }
    for row in opportunities.iter() {
        let action = OrderActionV1::Opportunity(commands::opportunity(&row)?);
        added.push(external(&row, action, started_at, limits)?);
    }
    if let Some(values) = reports {
        for row in values.iter() {
            added.push(external(
                &row,
                recorded::action(&row, profile.report_mode)?,
                started_at,
                limits,
            )?);
        }
    }
    if let Some(values) = liquidity_rows {
        for row in values.iter() {
            added.push(external(&row, liquidity::event(&row)?, started_at, limits)?);
        }
    }
    for (index, value) in decisions.iter().enumerate() {
        let at = integer(&value, "decision_times item")?;
        if at < started_at {
            return Err(error("decision time precedes started_at"));
        }
        let id = SETUP_ID
            .checked_add(index as u64 + 1)
            .filter(|id| *id < (1 << 57))
            .ok_or_else(|| error("decision namespace capacity"))?;
        added.push(internal(
            id,
            at,
            OrderActionV1::Decision { decision_id: id },
        ));
    }
    if let Some(value) = &package_bundle {
        packages::merge(
            value,
            &scheduled,
            native,
            started_at,
            limits,
            carry.as_ref().map_or(0, |bundle| bundle.events.len()),
            &mut added,
        )?;
    }
    risk_observations::validate_updates(risk_observations, &added, native)?;
    setup_dependencies::bind(
        &mut added,
        risk_observations,
        liquidity_bundle.is_some(),
        algorithm_bundle.is_some(),
    );
    if let Some(specs) = added.iter().find_map(|row| match &row.action {
        CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(specs)) => Some(specs),
        _ => None,
    }) {
        algorithms::financial_combinations(specs, &added)?;
    }
    if let Some(plan) = business_plan {
        business::merge(
            &bundle,
            plan,
            started_at,
            (!streaming).then_some(native.valuation.as_of),
            limits,
            &mut added,
        )?;
    }
    if let Some(policy) = slot_policy {
        for event in &mut added {
            if event.event_id != SETUP_ID {
                event.causes.push(CAMPAIGN_ENTRY_SETUP_EVENT_ID);
            }
        }
        added.push(internal(
            CAMPAIGN_ENTRY_SETUP_EVENT_ID,
            started_at,
            OrderActionV1::ConfigureCampaignEntrySlots(policy),
        ));
    }
    guards::combined(native, carry.as_ref(), &added, limits)?;
    let target = carry.get_or_insert_with(|| CarryBundleV1 {
        version: 1,
        events: Vec::new(),
        maximum_events: limits.maximum_events,
        max_events_per_timestamp: limits.max_events_per_timestamp,
        max_microstep: limits.max_microstep,
    });
    target.maximum_events = limits.maximum_events;
    target.max_events_per_timestamp = limits.max_events_per_timestamp;
    target.max_microstep = limits.max_microstep;
    let mut carry_order_setup = vec![SETUP_ID];
    if risk_observations.is_some() {
        carry_order_setup.push(risk_observations_setup_id);
    }
    guards::bind_external_order_setup(&mut target.events, &carry_order_setup);
    target.events.extend(added);
    Ok(true)
}
