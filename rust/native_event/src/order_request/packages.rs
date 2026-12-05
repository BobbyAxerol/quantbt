//! Cold package ingress. CarrySession remains the sole execution/account owner.
use super::{commands, guards::SETUP_ID, limits::Limits, parse::*};
use crate::financial_request::{currency as native_currency, physical};
use pyo3::{
    prelude::*,
    types::{PyFloat, PyInt, PyTuple},
};
use quantbt_domain::ids::CurrencyId;
use quantbt_engine::{
    account::{carry::*, native_currency::*, products::risk::ProductFactorV1},
    orders::{algorithms_v1::AlgorithmLocusV1, execution_v1::*, packages_v1::*},
};
use std::collections::{BTreeMap, BTreeSet};

#[path = "package_contracts.rs"]
mod contracts;
#[path = "package_input_guards.rs"]
mod input_guards;
#[path = "package_parent.rs"]
mod parent;
use contracts::{hedge_binding, reservations, validate};
use input_guards::risk_shape;

fn currency(
    row: &Bound<'_, PyAny>,
    name: &str,
    native: &FinancialReplayRequestV1,
) -> PyResult<CurrencyId> {
    let value = native_currency(signed(row, name)?)?;
    if value.0 as usize >= native.plan.currencies.len() {
        return Err(error("package currency not bound"));
    }
    Ok(value)
}

fn optional_id(row: &Bound<'_, PyAny>, name: &str) -> PyResult<Option<u64>> {
    if row.getattr(name)?.is_none() {
        Ok(None)
    } else {
        Ok(Some(unsigned(row, name)?))
    }
}

fn real(value: &Bound<'_, PyAny>, name: &str) -> PyResult<f64> {
    if !value.is_exact_instance_of::<PyFloat>() && !value.is_exact_instance_of::<PyInt>() {
        return Err(error(format!(
            "{name} requires an actual Python int/float, not bool/coercion"
        )));
    }
    let value = value.extract::<f64>()?;
    if !value.is_finite() {
        return Err(error(format!("{name} must be finite")));
    }
    Ok(value)
}

fn number(row: &Bound<'_, PyAny>, name: &str) -> PyResult<f64> {
    real(&row.getattr(name)?, name)
}

fn integers(
    row: &Bound<'_, PyAny>,
    name: &str,
    maximum: usize,
    minimum: i64,
) -> PyResult<Vec<i64>> {
    rows(row, name, maximum)?
        .iter()
        .map(|value| {
            let value = integer(&value, name)?;
            if value < minimum {
                return Err(error(format!("{name} item below {minimum}")));
            }
            Ok(value)
        })
        .collect()
}

fn ids(row: &Bound<'_, PyAny>, name: &str, maximum: usize) -> PyResult<Vec<u64>> {
    rows(row, name, maximum)?
        .iter()
        .map(|value| {
            if !value.is_exact_instance_of::<PyInt>() {
                return Err(error(format!("{name} requires actual integer IDs")));
            }
            value.extract::<u64>()
        })
        .collect()
}

fn int_fields(row: &Bound<'_, PyAny>, names: &[&str], minimum: i64) -> PyResult<()> {
    for name in names {
        count(row, name, minimum)?;
    }
    Ok(())
}

fn numeric_fields(row: &Bound<'_, PyAny>, names: &[&str], nonnegative: bool) -> PyResult<()> {
    for name in names {
        if number(row, name)? < 0.0 && nonnegative {
            return Err(error(format!("{name} must be nonnegative")));
        }
    }
    Ok(())
}

fn int_rows(row: &Bound<'_, PyAny>, name: &str, width: usize, maximum: usize) -> PyResult<()> {
    for value in rows(row, name, maximum)?.iter() {
        if !value.is_exact_instance_of::<PyTuple>() {
            return Err(error(format!("{name} rows must be tuples")));
        }
        let values = value.cast::<PyTuple>()?;
        if values.len() != width {
            return Err(error(format!("{name} row width")));
        }
        for value in values.iter() {
            integer(&value, name)?;
        }
    }
    Ok(())
}

fn factor(row: &Bound<'_, PyAny>, native: &FinancialReplayRequestV1) -> PyResult<ProductFactorV1> {
    count(row, "factor_id", 0)?;
    text(row, "unit")?;
    flag(row, "smooth")?;
    signed(row, "economic_at")?;
    signed(row, "available_at")?;
    count(row, "maximum_age_ns", 0)?;
    if signed(row, "economic_at")? > signed(row, "available_at")? {
        return Err(error("factor clocks"));
    }
    for (name, size) in [
        ("fx_d1", native.plan.currencies.len()),
        ("fx_d2", native.plan.currencies.len()),
        ("mark_d1", native.plan.instruments.len()),
        ("mark_d2", native.plan.instruments.len()),
    ] {
        let values = rows(row, name, size)?;
        if values.len() != size {
            return Err(error("package factor dimensions"));
        }
        for value in values.iter() {
            if !value.is_none() {
                real(&value, name)?;
            }
        }
    }
    crate::product_request::factor(
        row,
        native.plan.currencies.len(),
        native.plan.instruments.len(),
    )
}

fn hedge(row: &Bound<'_, PyAny>, native: &FinancialReplayRequestV1) -> PyResult<PackageHedgeV1> {
    let value = PackageHedgeV1 {
        node_id: unsigned(row, "node_id")?,
        factor: factor(&row.getattr("factor")?, native)?,
        risk_currency: currency(row, "risk_currency", native)?,
        target: number(row, "target")?,
        tolerance: number(row, "tolerance")?,
        exposure_per_lot: number(row, "exposure_per_lot")?,
        maximum_lots: count(row, "maximum_lots", 1)?,
    };
    if value.tolerance < 0.0 || value.exposure_per_lot == 0.0 {
        return Err(error("package hedge tolerance/exposure"));
    }
    Ok(value)
}

// These guards tighten only this opt-in ingress, before the shared decoders.
fn financial(
    row: &Bound<'_, PyAny>,
    reference_node: Option<u64>,
    account: quantbt_domain::ids::AccountId,
) -> PyResult<PackageLegActionV1> {
    integers(row, "payload", 7, i64::MIN)?;
    integers(row, "causes", 16, 0)?;
    int_rows(row, "fees", 3, 16)?;
    for name in ["kind", "rate", "reference", "law"] {
        text(row, name)?;
    }
    bounded(row, "event_id", 0, SETUP_ID - 1)?;
    bounded(row, "source_id", 1, i64::MAX as u64)?;
    count(row, "source_sequence", 0)?;
    int_fields(row, &["economic_at", "available_at"], i64::MIN)?;
    if !row.getattr("received_at")?.is_none() {
        signed(row, "received_at")?;
    }
    small(row, "microstep")?;
    small(row, "revision")?;
    let event = crate::carry_request::lower_event(row)?;
    if event.economic_at > event.available_at || event.available_at > event.received_at {
        return Err(error("financial template clocks"));
    }
    let reference_kind = matches!(
        &event.action,
        CarryActionV1::ClaimPayment { .. }
            | CarryActionV1::RedeemAccept { .. }
            | CarryActionV1::RedeemPayment { .. }
            | CarryActionV1::RedeemCancel { .. }
            | CarryActionV1::TransferCredit { .. }
            | CarryActionV1::TransferReturn { .. }
    );
    let valid = match &event.action {
        CarryActionV1::Borrow {
            account: owner,
            count,
            ..
        } => *owner == account && *count > 0,
        CarryActionV1::Accrue { account: owner, .. }
        | CarryActionV1::Recall { account: owner, .. } => *owner == account,
        CarryActionV1::Repay {
            account: owner,
            budget,
            ..
        } => *owner == account && *budget > 0,
        CarryActionV1::TransferRequest { from, count, .. } => *from == account && *count > 0,
        CarryActionV1::RedeemRequest {
            account: owner,
            count,
            ratio,
            capacity,
            minimum,
            ..
        } => {
            *owner == account
                && *count > 0
                && ratio.coefficient() > 0
                && *capacity >= 0
                && *minimum >= 0
        }
        CarryActionV1::ClaimPayment { count, .. }
        | CarryActionV1::TransferCredit { count, .. }
        | CarryActionV1::TransferReturn { count, .. } => *count > 0,
        CarryActionV1::RedeemAccept { input_count, .. } => *input_count > 0,
        CarryActionV1::RedeemPayment { output_count, .. } => *output_count > 0,
        CarryActionV1::RedeemCancel { .. } => true,
        _ => false,
    };
    if !valid || (reference_node.is_some() && !reference_kind) {
        return Err(error(
            "unsupported package financial template/scope/reference",
        ));
    }
    // Templates retain action/fees only; generated execution gets graph causality.
    Ok(PackageLegActionV1::Financial {
        action: Box::new(event.action),
        fees: event.fees,
        reference_node,
    })
}

fn spec(row: &Bound<'_, PyAny>, native: &FinancialReplayRequestV1) -> PyResult<PackageSpecV1> {
    let account = physical(signed(row, "account")?)?;
    let mut nodes = Vec::new();
    for node in rows(row, "nodes", 64)?.iter() {
        let command = optional_attr(&node, "command")?.filter(|value| !value.is_none());
        let event = optional_attr(&node, "event")?.filter(|value| !value.is_none());
        let action = match (command, event) {
            (Some(command), None) => PackageLegActionV1::Trade(commands::command(&command)?),
            (None, Some(event)) => {
                financial(&event, optional_id(&node, "reference_node")?, account)?
            }
            _ => {
                return Err(error(
                    "package node requires exactly one trade or financial template",
                ));
            }
        };
        let resource = node.getattr("resource")?;
        let resource = if resource.is_none() {
            None
        } else {
            Some(PackageResourceV1 {
                from_node: unsigned(&resource, "from_node")?,
                account: physical(signed(&resource, "account")?)?,
                currency: currency(&resource, "currency", native)?,
                maximum_count: count(&resource, "maximum_count", 1)?,
                numerator: bounded(&resource, "numerator", 1, u32::MAX as u64)? as u32,
                denominator: bounded(&resource, "denominator", 1, u32::MAX as u64)? as u32,
            })
        };
        let after = ids(&node, "after", 64)?;
        nodes.push(PackageLegV1 {
            node_id: unsigned(&node, "node_id")?,
            after,
            not_before: signed(&node, "not_before")?,
            resource,
            recovery: flag(&node, "recovery")?,
            action,
        });
    }
    let policy = match text(row, "policy")?.as_str() {
        "sequential" => PackagePolicyV1::Sequential,
        "concurrent" => PackagePolicyV1::Concurrent,
        "hedge_after_primary" => PackagePolicyV1::HedgeAfterPrimary,
        "sim_account_atomic" => PackagePolicyV1::SimAccountAtomic,
        "modeled_native_spread" => PackagePolicyV1::ModeledNativeSpread,
        "modeled_rfq" => PackagePolicyV1::ModeledRfq,
        "sim_account_atomic_multi_currency" => PackagePolicyV1::SimAccountAtomicMultiCurrency,
        "sim_account_atomic_net_output" => PackagePolicyV1::SimAccountAtomicNetOutput,
        _ => return Err(error("package policy")),
    };
    let recovery_policy = match text(row, "recovery_policy")?.as_str() {
        "abandon" => PackageRecoveryV1::Abandon,
        "retry" => PackageRecoveryV1::Retry,
        "hedge" => PackageRecoveryV1::Hedge,
        "unwind" => PackageRecoveryV1::Unwind,
        _ => return Err(error("package recovery policy")),
    };
    let locus = match text(row, "locus")?.as_str() {
        "client" => AlgorithmLocusV1::Client,
        "native" => AlgorithmLocusV1::Native,
        _ => return Err(error("package locus")),
    };
    let mandate = row.getattr("hedge")?;
    Ok(PackageSpecV1 {
        package_id: unsigned(row, "package_id")?,
        profile_revision: unsigned(row, "profile_revision")?,
        account,
        starts_at: signed(row, "starts_at")?,
        deadline_at: signed(row, "deadline_at")?,
        policy,
        nodes,
        locus,
        maximum_steps: bounded(row, "maximum_steps", 1, 4096)? as usize,
        maximum_attempts: bounded(row, "maximum_attempts", 1, 32)? as usize,
        retry_delay_ns: count(row, "retry_delay_ns", 1)?,
        recovery_policy,
        hedge: if mandate.is_none() {
            None
        } else {
            Some(hedge(&mandate, native)?)
        },
        target_units: count(row, "target_units", 1)?,
        net_limit_count: optional_count(row, "net_limit_count", i64::MIN)?,
        net_currency: if row.getattr("net_currency")?.is_none() {
            None
        } else {
            Some(currency(row, "net_currency", native)?)
        },
        fees_included: flag(row, "fees_included")?,
        sweep_currency: if row.getattr("sweep_currency")?.is_none() {
            None
        } else {
            Some(currency(row, "sweep_currency", native)?)
        },
        risk_recovery: flag(row, "risk_recovery")?,
    })
}

fn quote(
    row: &Bound<'_, PyAny>,
    specs: &[PackageSpecV1],
    native: &FinancialReplayRequestV1,
) -> PyResult<OrderActionV1> {
    if text(row, "fidelity")? != "modeled" {
        return Err(error("only modeled package quotes are admitted"));
    }
    let quote = PackageQuoteV1 {
        quote_id: unsigned(row, "quote_id")?,
        profile_revision: unsigned(row, "profile_revision")?,
        account: physical(signed(row, "account")?)?,
        package_id: unsigned(row, "package_id")?,
        firm: flag(row, "firm")?,
        revoked: flag(row, "revoked")?,
        valid_until: signed(row, "valid_until")?,
        minimum_units: count(row, "minimum_units", 1)?,
        maximum_units: count(row, "maximum_units", 1)?,
        net_currency: currency(row, "net_currency", native)?,
        net_price_count: signed(row, "net_price_count")?,
        fees_included: flag(row, "fees_included")?,
        ratios: integers(row, "ratios", 64, i64::MIN)?,
        prices: integers(row, "prices", 64, 1)?,
        parent_fok: flag(row, "parent_fok")?,
    };
    let spec = specs
        .iter()
        .find(|spec| spec.package_id == quote.package_id)
        .ok_or_else(|| error("unknown quoted package"))?;
    if !matches!(
        spec.policy,
        PackagePolicyV1::ModeledNativeSpread | PackagePolicyV1::ModeledRfq
    ) || quote.account != spec.account
        || quote.profile_revision != spec.profile_revision
        || Some(quote.net_currency) != spec.net_currency
        || quote.fees_included != spec.fees_included
        || quote.minimum_units > quote.maximum_units
        || quote.ratios.len() != spec.nodes.len()
        || quote.prices.len() != spec.nodes.len()
        || quote.ratios.contains(&0)
    {
        return Err(error(
            "quote scope/size/dimensions/fee convention/nonzero ratios",
        ));
    }
    for (node, ratio) in spec.nodes.iter().zip(&quote.ratios) {
        let PackageLegActionV1::Trade(OrderCommandV1 {
            kind: OrderCommandKindV1::Place(place),
            ..
        }) = &node.action
        else {
            return Err(error("quote requires lot-sized trades"));
        };
        let OrderDemandV1::Lots(lots) = place.demand else {
            return Err(error("quote requires lots demand"));
        };
        if lots.checked_mul(i64::from(place.side)) != Some(*ratio) {
            return Err(error(
                "quote signed ratios must match side times plan lot templates",
            ));
        }
    }
    Ok(OrderActionV1::PackageQuote(quote))
}

fn external(
    row: &Bound<'_, PyAny>,
    action: OrderActionV1,
    started_at: i64,
    limits: Limits,
) -> PyResult<CarryEventV1> {
    let mut event = super::external(row, action, started_at, limits)?;
    event.revision = small(row, "event_revision")?;
    let mut causes = BTreeSet::new();
    for cause in integers(row, "causes", 16, 0)? {
        let cause = cause as u64;
        if cause >= SETUP_ID || cause == event.event_id || !causes.insert(cause) {
            return Err(error("package cause namespace/self/duplicate"));
        }
        event.causes.push(cause);
    }
    event.causes.push(PACKAGE_SETUP_EVENT_ID);
    Ok(event)
}

pub(super) fn configuration(event: &CarryEventV1) -> bool {
    matches!(
        &event.action,
        CarryActionV1::Order(
            OrderActionV1::Configure { .. }
                | OrderActionV1::ConfigureLiquidity(_)
                | OrderActionV1::ConfigureSyntheticDepthStp { .. }
                | OrderActionV1::ConfigureAlgorithms(_)
                | OrderActionV1::ConfigureCloseAll(_)
                | OrderActionV1::ConfigureRiskObservations(_)
                | OrderActionV1::ConfigureRiskObservationsV2(_)
                | OrderActionV1::ConfigureFees { .. }
        )
    )
}

pub(super) fn merge(
    bundle: &Bound<'_, PyAny>,
    scheduled: &Bound<'_, PyTuple>,
    native: &FinancialReplayRequestV1,
    started_at: i64,
    limits: Limits,
    existing_events: usize,
    added: &mut Vec<CarryEventV1>,
) -> PyResult<()> {
    let version = unsigned(bundle, "schema_version")?;
    if !matches!(version, 1..=3) || native.admission != FinancialAdmissionV1::ModelProposal {
        return Err(error("package schema/model-proposal admission"));
    }
    let controls = if version == 2 {
        let bundle_class = bundle
            .py()
            .import("quantbt.core.package_execution")?
            .getattr("PackageExecutionBundleV2")?;
        if !bundle.get_type().is(&bundle_class) {
            return Err(error(
                "package schema 2 requires exact PackageExecutionBundleV2",
            ));
        }
        let controls = optional_attr(bundle, "parent_controls")?
            .ok_or_else(|| error("package schema 2 requires parent_controls"))?;
        let control_class = bundle
            .py()
            .import("quantbt.core.package_parent_control")?
            .getattr("PackageParentControlPlanV1")?;
        if !controls.get_type().is(&control_class) {
            return Err(error(
                "package schema 2 requires exact PackageParentControlPlanV1",
            ));
        }
        Some(controls)
    } else {
        if optional_attr(bundle, "parent_controls")?.is_some() {
            return Err(error("package parent_controls requires schema 2"));
        }
        None
    };
    let budgets = if version == 3 {
        let module = bundle.py().import("quantbt.core.package_execution")?;
        if !bundle
            .get_type()
            .is(&module.getattr("PackageExecutionBundleV3")?)
        {
            return Err(error(
                "package schema 3 requires exact PackageExecutionBundleV3",
            ));
        }
        let budget_class = module.getattr("PackageCashBudgetV1")?;
        let mut budgets = Vec::new();
        for row in rows(bundle, "cash_budgets", 64)?.iter() {
            if !row.get_type().is(&budget_class) {
                return Err(error(
                    "package cash_budgets requires exact PackageCashBudgetV1",
                ));
            }
            let package_ids = rows(&row, "package_ids", 64)?
                .iter()
                .map(|id| {
                    if !id.is_exact_instance_of::<PyInt>() {
                        return Err(error("cash budget package_id must be an exact integer"));
                    }
                    id.extract::<u64>()
                })
                .collect::<PyResult<_>>()?;
            budgets.push(PackageCashBudgetV1 {
                scope_id: bounded(&row, "scope_id", 1, u64::MAX)?,
                account: physical(signed(&row, "account")?)?,
                currency: currency(&row, "currency", native)?,
                maximum_count: signed(&row, "maximum_count")?,
                package_ids,
            });
        }
        Some(budgets)
    } else {
        if optional_attr(bundle, "cash_budgets")?.is_some() {
            return Err(error("package cash_budgets requires schema 3"));
        }
        None
    };
    let plan_rows = rows(bundle, "plans", 64)?;
    if plan_rows.is_empty() {
        return Err(error("package plans must be nonempty"));
    }
    let mut specs = Vec::new();
    let mut ids = BTreeSet::new();
    for row in plan_rows.iter() {
        let spec = spec(&row, native)?;
        validate(&spec, native, started_at)?;
        if !ids.insert(spec.package_id) {
            return Err(error("duplicate package_id"));
        }
        specs.push(spec);
    }
    if specs.iter().any(|plan| plan.policy.uses_atomic_execution())
        && added.iter().any(|event| {
            matches!(
                &event.action,
                CarryActionV1::Order(OrderActionV1::ConfigureSyntheticDepthStp { .. })
            )
        })
    {
        return Err(error(
            "synthetic depth STP cannot combine with atomic package matching",
        ));
    }
    if let Some(ref budgets) = budgets {
        validate_package_cash_budgets(&specs, budgets, native.plan.currencies.len())
            .map_err(error)?;
    }
    reservations(&specs, scheduled, added)?;
    let quotes = rows(bundle, "quotes", 100_000)?;
    let risks = rows(bundle, "risk_updates", 100_000)?;
    let hedges = rows(bundle, "hedge_updates", 100_000)?;
    let control_count = if let Some(ref component) = controls {
        rows(component, "commands", MAX_PARENT_COMMANDS_V1)?.len()
    } else {
        0
    };
    if quotes.len() + risks.len() + hedges.len() + control_count > 100_000 {
        return Err(error("combined package fact capacity"));
    }
    limits.input_size(&[
        native.operations.len(),
        existing_events,
        added.len(),
        1,
        quotes.len(),
        risks.len(),
        hedges.len(),
        control_count,
    ])?;
    let mut events = Vec::new();
    for row in quotes.iter() {
        events.push(external(
            &row,
            quote(&row, &specs, native)?,
            started_at,
            limits,
        )?);
    }
    for row in risks.iter() {
        let request = row.getattr("request")?;
        risk_shape(&request, native)?;
        let mut frame = native.valuation.clone();
        frame.as_of = signed(&row, "available_at")?;
        let request = crate::risk_request::lower_record(&request, &frame, &native.plan)?
            .ok_or_else(|| error("package risk update requires a request"))?;
        if !request.commitments.is_empty() || request.planner.is_some() {
            return Err(error(
                "package risk updates require fixed-state snapshots without commitments/planner",
            ));
        }
        super::guards::external_inputs(native, Some(&request), None, started_at, None)?;
        events.push(external(
            &row,
            OrderActionV1::PackageRiskUpdate(Box::new(request)),
            started_at,
            limits,
        )?);
    }
    for row in hedges.iter() {
        let package_id = unsigned(&row, "package_id")?;
        let revision = bounded(&row, "revision", 1, u64::MAX)?;
        let mandate = hedge(&row.getattr("hedge")?, native)?;
        let spec = specs
            .iter()
            .find(|spec| spec.package_id == package_id)
            .ok_or_else(|| error("unknown hedge-update package"))?;
        hedge_binding(spec, &mandate)?;
        let original = spec
            .hedge
            .as_ref()
            .ok_or_else(|| error("missing original hedge mandate"))?;
        if revision <= spec.profile_revision
            || original.node_id != mandate.node_id
            || original.factor.factor_id != mandate.factor.factor_id
            || original.factor.unit != mandate.factor.unit
            || original.risk_currency != mandate.risk_currency
        {
            return Err(error("hedge update revision/identity/numeraire"));
        }
        events.push(external(
            &row,
            OrderActionV1::PackageHedgeUpdate {
                package_id,
                revision,
                hedge: Box::new(mandate),
            },
            started_at,
            limits,
        )?);
    }
    let action = if let Some(ref component) = controls {
        let commands = parent::merge(
            component,
            &specs,
            native,
            started_at,
            limits,
            &mut events,
            PACKAGE_SETUP_EVENT_ID,
        )?;
        OrderActionV1::ConfigurePackagesControlled { specs, commands }
    } else if let Some(budgets) = budgets {
        OrderActionV1::ConfigurePackagesBudgeted { specs, budgets }
    } else {
        OrderActionV1::ConfigurePackages(specs)
    };
    let mut setup = super::internal(PACKAGE_SETUP_EVENT_ID, started_at, action);
    setup.causes = added
        .iter()
        .filter(|event| configuration(event))
        .map(|event| event.event_id)
        .collect();
    for event in added.iter_mut().filter(|event| !configuration(event)) {
        event.causes.push(PACKAGE_SETUP_EVENT_ID);
    }
    added.push(setup);
    added.extend(events);
    Ok(())
}
