//! Cold explanation only: all arithmetic is already owned by native risk.
use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::account::{native_currency::split_position_key_v1, risk::*};

pub(crate) fn unit_values(u: &RiskUnitReportV1) -> [Option<f64>; 8] {
    [
        u.nav,
        u.eligible_collateral,
        u.gross_exposure,
        u.initial_margin,
        u.maintenance_margin,
        u.initial_shortfall,
        u.maintenance_shortfall,
        u.currency_shortfall_risk_value,
    ]
}
fn flags<'py>(py: Python<'py>, f: &RiskFlagsV1) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    for (name, value) in [
        ("unavailable", f.unavailable),
        ("negative_nav", f.negative_nav),
        ("margin_breach", f.margin_breach),
        ("currency_shortfall", f.currency_shortfall),
        ("borrow_recall_pending", f.borrow_recall_pending),
        ("settlement_pending", f.settlement_pending),
    ] {
        d.set_item(name, value)?;
    }
    Ok(d)
}
fn unit<'py>(py: Python<'py>, u: &RiskUnitReportV1) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("account", u.account.0)?;
    let positions = PyList::empty(py);
    let sides = PyList::empty(py);
    let mut hedge = false;
    for (i, q) in &u.position_lots {
        let (_, instrument, side) = split_position_key_v1((u.account, *i))
            .map_err(|err| pyo3::exceptions::PyValueError::new_err(err.to_string()))?;
        let side = crate::financial_audit_account::hedge_audit_side(side);
        hedge |= side.is_some();
        sides.append(side)?;
        let row = PyList::empty(py);
        row.append(instrument.0)?;
        row.append(*q)?;
        positions.append(row)?;
    }
    d.set_item("position_lots", positions)?;
    if hedge {
        d.set_item("position_sides", sides)?;
    }
    let exposures = PyList::empty(py);
    for (c, q) in &u.currency_exposures {
        let row = PyList::empty(py);
        row.append(c.0)?;
        row.append(*q)?;
        exposures.append(row)?;
    }
    d.set_item("currency_exposures", exposures)?;
    let factors = PyList::empty(py);
    for f in &u.factors {
        let row = PyDict::new(py);
        row.set_item("factor_id", f.factor_id)?;
        row.set_item("unit", f.unit)?;
        row.set_item("delta", f.delta)?;
        row.set_item("gamma", f.gamma)?;
        row.set_item("target", f.target)?;
        row.set_item("tolerance", f.tolerance)?;
        row.set_item("above_band", f.above_band)?;
        row.set_item("status", f.status)?;
        factors.append(row)?;
    }
    d.set_item("factors", factors)?;
    d.set_item("profile_id", u.profile_id)?;
    d.set_item("profile_revision", u.profile_revision)?;
    d.set_item(
        "method",
        u.method.as_ref().map(|m| {
            if matches!(m, RiskMethodV1::TieredGross(_)) {
                "TieredGross".to_owned()
            } else if m.is_venue_linear() {
                "VenueLinear".to_owned()
            } else if m.is_binance_account() {
                "BinanceAccount".to_owned()
            } else if m.is_okx_account() {
                "OkxAccount".to_owned()
            } else if m.is_okx_options() {
                "OkxOptions".to_owned()
            } else {
                format!("{m:?}")
            }
        }),
    )?;
    if let Some(RiskMethodV1::TieredGross(schedule)) = &u.method {
        d.set_item("margin_manifest_sha256", &schedule.manifest_sha256)?;
        d.set_item("margin_resolved_sha256", &schedule.resolved_sha256)?;
    }
    if let Some(RiskMethodV1::VenueLinear(policy)) = &u.method {
        use quantbt_engine::account::risk::RiskVenueLinearRulesV1;
        d.set_item(
            "venue_policy",
            match &policy.rules {
                RiskVenueLinearRulesV1::Binance(_) => "binance_linear_usdm_v1",
                RiskVenueLinearRulesV1::Okx { .. } => "okx_linear_risk_unit_v1",
            },
        )?;
        d.set_item("venue_source_sha256", &policy.source_sha256)?;
        d.set_item("venue_policy_sha256", &policy.policy_sha256)?;
        if let Some(venue) = &u.venue_linear {
            let components = PyDict::new(py);
            for &(name, value) in &venue.components {
                components.set_item(name, value)?;
            }
            components.set_item("mark", venue.mark)?;
            components.set_item("asset_index", venue.asset_index)?;
            components.set_item("notional_usd", venue.notional_usd)?;
            d.set_item("venue_components", components)?;
        }
    }
    if let Some(RiskMethodV1::BinanceAccount(policy)) = &u.method {
        let has_coin_m = policy.futures.iter().any(|row| {
            matches!(
                row.schedule.basis,
                quantbt_engine::account::risk::RiskMaintenanceBasisV1::InverseSettlementNotional
            )
        });
        let name = if has_coin_m {
            "binance_account_usdm_coinm_spot_margin_v1"
        } else {
            "binance_account_usdm_spot_margin_v1"
        };
        d.set_item("venue_policy", name)?;
        d.set_item("venue_source_sha256", &policy.source_sha256)?;
        d.set_item("venue_policy_sha256", &policy.policy_sha256)?;
        if let Some(venue) = &u.binance_account {
            let components = PyDict::new(py);
            for (name, value) in [
                ("equity_before_open_loss_usd", venue.equity_before_open_loss),
                ("open_loss_usd", venue.open_loss),
                ("futures_initial_margin_usd", venue.futures_initial_margin),
                (
                    "futures_maintenance_margin_usd",
                    venue.futures_maintenance_margin,
                ),
                ("loan_initial_margin_usd", venue.loan_initial_margin),
                ("loan_maintenance_margin_usd", venue.loan_maintenance_margin),
            ] {
                components.set_item(name, value)?;
            }
            d.set_item("venue_components", components)?;
        }
    }
    let okx = match &u.method {
        Some(RiskMethodV1::OkxOptions(p)) => Some((
            &p.source_sha256,
            &p.policy_sha256,
            "okx_derivatives_declared_stress_v1",
            false,
        )),
        Some(
            RiskMethodV1::OkxAccount(p)
            | RiskMethodV1::OkxAccountDerivativeMr8(p)
            | RiskMethodV1::OkxAccountAutoBorrow(p)
            | RiskMethodV1::OkxAccountWorkingCredit(p),
        ) => Some((
            &p.source_sha256,
            &p.policy_sha256,
            "okx_account_stress_timeline_v1",
            true,
        )),
        _ => None,
    };
    if let Some((source, policy, name, expanded)) = okx {
        use quantbt_engine::account::risk::OKX_STRESS_COMPONENTS;
        d.set_item("venue_policy", name)?;
        d.set_item("venue_source_sha256", source)?;
        d.set_item("venue_policy_sha256", policy)?;
        if let Some(report) = &u.okx_options {
            let components = PyDict::new(py);
            if expanded {
                d.set_item("grid_as_of_ns", report.grid_as_of)?;
                components.set_item("MR8_potential_usd", report.borrow_potential)?;
                if u.method
                    .as_ref()
                    .is_some_and(RiskMethodV1::uses_okx_derivative_mr8)
                {
                    components.set_item(
                        "MR8_derivative_deficit_usd",
                        report.derivative_borrow_deficit,
                    )?;
                }
                components.set_item("MR8_IM_usd", report.borrow_initial)?;
                components.set_item("MR8_MM_usd", report.borrow_maintenance)?;
            }
            for row in &report.units {
                if expanded {
                    components
                        .set_item(format!("unit_{}_spot_in_use", row.unit_id), row.spot_in_use)?;
                }
                for (name, amount) in OKX_STRESS_COMPONENTS
                    .into_iter()
                    .zip(row.stresses)
                    .chain([("MR7", row.reduction_floor), ("MM", row.maintenance_margin)])
                {
                    components.set_item(format!("unit_{}_{}_usd", row.unit_id, name), amount)?;
                }
            }
            d.set_item("venue_components", components)?;
        }
    }
    if let Some(id) = u.method.as_ref().and_then(RiskMethodV1::pool_id) {
        d.set_item("margin_pool_id", id)?;
        d.set_item("margin_numbers_scope", "PHYSICAL_MEMBER_BEFORE_POOLING")?;
    }
    for (name, value) in [
        "nav",
        "eligible_collateral",
        "gross_exposure",
        "initial_margin",
        "maintenance_margin",
        "initial_shortfall",
        "maintenance_shortfall",
        "currency_shortfall_risk_value",
    ]
    .iter()
    .zip(unit_values(u))
    {
        d.set_item(*name, value)?;
    }
    d.set_item("status", format!("{:?}", u.status))?;
    d.set_item("flags", flags(py, &u.flags)?)?;
    d.set_item(
        "issues",
        u.issues
            .iter()
            .map(|i| format!("{i:?}"))
            .collect::<Vec<_>>(),
    )?;
    let liquidity = PyList::empty(py);
    for row in &u.liquidity {
        let v = PyDict::new(py);
        v.set_item("currency", row.currency.0)?;
        for (name, value) in [
            ("horizon", row.horizon),
            ("available_count", row.available_count),
            ("reserved_count", row.reserved_count),
            ("locked_count", row.locked_count),
            (
                "eligible_settled_inflow_count",
                row.eligible_settled_inflow_count,
            ),
            ("due_outflow_count", row.due_outflow_count),
            ("liquidity_count", row.liquidity_count),
            ("shortfall_count", row.shortfall_count),
        ] {
            v.set_item(name, value)?;
        }
        v.set_item("shortfall_risk_value", row.shortfall_risk_value)?;
        v.set_item("recalled", row.recalled)?;
        v.set_item("settlement_pending", row.settlement_pending)?;
        liquidity.append(v)?;
    }
    d.set_item("liquidity", liquidity)?;
    let scenarios = PyList::empty(py);
    for row in &u.scenarios {
        let v = PyDict::new(py);
        v.set_item("scenario_id", row.scenario_id)?;
        for (name, value) in [
            ("nav", row.nav),
            ("eligible_collateral", row.eligible_collateral),
            ("nav_loss", row.nav_loss),
            ("collateral_loss", row.collateral_loss),
            ("loss", row.loss),
        ] {
            v.set_item(name, value)?;
        }
        scenarios.append(v)?;
    }
    d.set_item("scenarios", scenarios)?;
    Ok(d)
}
fn snapshot<'py>(py: Python<'py>, s: &RiskSnapshotV1) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("status", format!("{:?}", s.status))?;
    d.set_item("flags", flags(py, &s.flags)?)?;
    let units = PyList::empty(py);
    for u in &s.units {
        units.append(unit(py, u)?)?;
    }
    d.set_item("units", units)?;
    if !s.pools.is_empty() {
        let pools = PyList::empty(py);
        for pool in &s.pools {
            let row = PyDict::new(py);
            row.set_item("pool_id", pool.pool_id)?;
            row.set_item(
                "physical_accounts",
                pool.accounts.iter().map(|a| a.0).collect::<Vec<_>>(),
            )?;
            for (name, value) in [
                ("nav", pool.nav),
                ("eligible_collateral", pool.eligible_collateral),
                ("gross_exposure", pool.gross_exposure),
                ("initial_margin", pool.initial_margin),
                ("maintenance_margin", pool.maintenance_margin),
                ("initial_shortfall", pool.initial_shortfall),
                ("maintenance_shortfall", pool.maintenance_shortfall),
            ] {
                row.set_item(name, value)?;
            }
            if !pool.scenarios.is_empty() {
                let scenarios = PyList::empty(py);
                for scenario in &pool.scenarios {
                    let point = PyDict::new(py);
                    point.set_item("scenario_id", scenario.scenario_id)?;
                    point.set_item("nav", scenario.nav)?;
                    point.set_item("eligible_collateral", scenario.eligible_collateral)?;
                    point.set_item("nav_loss", scenario.nav_loss)?;
                    point.set_item("collateral_loss", scenario.collateral_loss)?;
                    point.set_item("loss", scenario.loss)?;
                    scenarios.append(point)?;
                }
                row.set_item("scenarios", scenarios)?;
            }
            pools.append(row)?;
        }
        d.set_item("margin_pools", pools)?;
    }
    Ok(d)
}
fn path<'py>(py: Python<'py>, p: &RiskCompletionPathV1) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("completed_mask", p.completed_mask)?;
    d.set_item("completed_commitments", &p.completed_commitments)?;
    d.set_item(
        "snapshot",
        p.snapshot.as_ref().map(|s| snapshot(py, s)).transpose()?,
    )?;
    d.set_item("rejection", p.rejection.as_ref().map(|e| e.to_string()))?;
    Ok(d)
}
pub(crate) fn report<'py>(py: Python<'py>, r: &RiskReportV1) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema_version", r.version)?;
    d.set_item("as_of", r.as_of)?;
    d.set_item("risk_currency", r.risk_currency.0)?;
    d.set_item("actual", snapshot(py, &r.actual)?)?;
    d.set_item("projected", path(py, &r.projected)?)?;
    let paths = PyList::empty(py);
    for p in &r.completion_paths {
        paths.append(path(py, p)?)?;
    }
    d.set_item("completion_paths", paths)?;
    let adverse = PyList::empty(py);
    for a in &r.adverse {
        let row = PyDict::new(py);
        row.set_item("account", a.account.0)?;
        row.set_item("status", format!("{:?}", a.status))?;
        row.set_item("flags", flags(py, &a.flags)?)?;
        for (name, value) in [
            ("minimum_nav", a.minimum_nav),
            ("minimum_collateral", a.minimum_collateral),
            ("maximum_initial_shortfall", a.maximum_initial_shortfall),
            (
                "maximum_maintenance_shortfall",
                a.maximum_maintenance_shortfall,
            ),
            (
                "maximum_currency_shortfall_risk_value",
                a.maximum_currency_shortfall_risk_value,
            ),
        ] {
            row.set_item(name, value)?;
        }
        adverse.append(row)?;
    }
    d.set_item("adverse", adverse)?;
    let p = &r.planner;
    let planner = PyDict::new(py);
    planner.set_item("status", format!("{:?}", p.status))?;
    planner.set_item(
        "restrict_new_risk",
        p.restrict_new_risk.iter().map(|a| a.0).collect::<Vec<_>>(),
    )?;
    planner.set_item("cancel_commitments", &p.cancel_commitments)?;
    planner.set_item("ranked_action_ids", &p.ranked_action_ids)?;
    planner.set_item("attempted", p.attempted)?;
    planner.set_item("retry_budget", p.retry_budget)?;
    let actions = PyList::empty(py);
    for a in &p.actions {
        let row = PyDict::new(py);
        row.set_item("action_id", a.action_id)?;
        row.set_item("disposition", format!("{:?}", a.disposition))?;
        row.set_item(
            "financial_error",
            a.financial_error.as_ref().map(|e| e.to_string()),
        )?;
        row.set_item(
            "maintenance_deficit_reduction",
            a.maintenance_deficit_reduction,
        )?;
        row.set_item(
            "currency_shortfall_reduction",
            a.currency_shortfall_reduction,
        )?;
        row.set_item("actual_fee_cost", a.actual_fee_cost)?;
        row.set_item(
            "preview",
            a.preview.as_ref().map(|s| snapshot(py, s)).transpose()?,
        )?;
        actions.append(row)?;
    }
    planner.set_item("actions", actions)?;
    d.set_item("planner", planner)?;
    d.set_item(
        "execution_integration_pending",
        r.execution_integration_pending,
    )?;
    Ok(d)
}
