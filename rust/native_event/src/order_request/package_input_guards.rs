use super::*;

fn operation_shape(row: &Bound<'_, PyAny>, depth: usize) -> PyResult<()> {
    if depth > 1 {
        return Err(error("nested financial correction"));
    }
    for name in ["operation_id", "source_event_id"] {
        bounded(row, name, 0, SETUP_ID - 1)?;
    }
    int_fields(row, &["economic_at", "available_at"], i64::MIN)?;
    int_fields(row, &["correlation_id", "definition_revision"], 0)?;
    small(row, "revision")?;
    text(row, "kind")?;
    text(row, "price")?;
    integers(row, "payload", 16, i64::MIN)?;
    int_rows(row, "fees", 3, 16)?;
    int_rows(row, "resources", 2, 65_536)?;
    for (name, maximum) in [
        ("reservation_id", (1 << 61) - 1),
        ("causation_id", SETUP_ID - 1),
    ] {
        if !row.getattr(name)?.is_none() {
            bounded(row, name, 0, maximum)?;
        }
    }
    let replacement = row.getattr("replacement")?;
    if !replacement.is_none() {
        operation_shape(&replacement, depth + 1)?;
    }
    Ok(())
}

fn packet_shape(row: &Bound<'_, PyAny>) -> PyResult<()> {
    let values = rows(row, "operations", 64)?;
    if values.is_empty() {
        return Err(error("empty risk operation packet"));
    }
    for value in values.iter() {
        operation_shape(&value, 0)?;
    }
    Ok(())
}

fn frame_shape(row: &Bound<'_, PyAny>, native: &FinancialReplayRequestV1) -> PyResult<()> {
    signed(row, "as_of")?;
    currency(row, "risk_currency", native)?;
    for (name, size) in [
        ("fx", native.plan.currencies.len()),
        ("marks", native.plan.instruments.len()),
    ] {
        let values = rows(row, name, size)?;
        if values.len() != size {
            return Err(error("package risk frame dimensions"));
        }
        for price in values.iter().filter(|value| !value.is_none()) {
            let value = number(&price, "value")?;
            int_fields(&price, &["economic_at", "available_at"], i64::MIN)?;
            int_fields(&price, &["revision", "maximum_age_ns"], 0)?;
            if signed(&price, "economic_at")? > signed(&price, "available_at")?
                || (name == "fx" && value <= 0.0)
            {
                return Err(error("risk price value/clocks"));
            }
        }
    }
    Ok(())
}

pub(super) fn risk_shape(
    row: &Bound<'_, PyAny>,
    native: &FinancialReplayRequestV1,
) -> PyResult<()> {
    if bounded(row, "schema_version", 1, 1)? != 1 {
        return Err(error("package risk schema"));
    }
    frame_shape(&row.getattr("frame")?, native)?;
    for profile in rows(row, "profiles", native.plan.accounts.len())?.iter() {
        physical(signed(&profile, "account")?)?;
        int_fields(&profile, &["profile_id", "revision", "maximum_age_ns"], 0)?;
        int_fields(&profile, &["effective_at", "available_at"], i64::MIN)?;
        text(&profile, "method")?;
        numeric_fields(
            &profile.getattr("margin")?,
            &[
                "initial_rate",
                "maintenance_rate",
                "initial_floor",
                "maintenance_floor",
                "initial_addon",
                "maintenance_addon",
            ],
            true,
        )?;
        for schedule in rows(&profile, "collateral", native.plan.currencies.len())?.iter() {
            currency(&schedule, "currency", native)?;
            text(&schedule, "mode")?;
            flag(&schedule, "locked_eligible")?;
            let tiers = rows(&schedule, "tiers", 256)?;
            if tiers.is_empty() {
                return Err(error("empty collateral tiers"));
            }
            for tier in tiers.iter() {
                if !(0.0..=1.0).contains(&number(&tier, "factor")?) {
                    return Err(error("collateral factor bounds"));
                }
                if !tier.getattr("upper_bound")?.is_none() {
                    number(&tier, "upper_bound")?;
                }
            }
        }
    }
    for scenario in rows(row, "scenarios", 256)?.iter() {
        count(&scenario, "scenario_id", 0)?;
        frame_shape(&scenario.getattr("frame")?, native)?;
        let values = rows(
            &scenario,
            "collateral_factors",
            native.plan.currencies.len(),
        )?;
        if values.len() != native.plan.currencies.len() {
            return Err(error("scenario collateral dimensions"));
        }
        for value in values.iter() {
            if !(0.0..=1.0).contains(&real(&value, "collateral factor")?) {
                return Err(error("scenario collateral factor"));
            }
        }
    }
    for obligation in rows(row, "obligations", 4096)?.iter() {
        int_fields(&obligation, &["obligation_id", "count"], 0)?;
        physical(signed(&obligation, "account")?)?;
        currency(&obligation, "currency", native)?;
        int_fields(&obligation, &["due_at", "available_at"], i64::MIN)?;
        text(&obligation, "kind")?;
    }
    integers(row, "horizons", 64, i64::MIN)?;
    for commitment in rows(row, "commitments", 8)?.iter() {
        count(&commitment, "commitment_id", 0)?;
        physical(signed(&commitment, "account")?)?;
        numeric_fields(&commitment, &["initial_charge", "maintenance_charge"], true)?;
        packet_shape(&commitment)?;
    }
    for band in rows(row, "factor_bands", 64)?.iter() {
        physical(signed(&band, "account")?)?;
        factor(&band.getattr("factor")?, native)?;
        numeric_fields(&band, &["target"], false)?;
        numeric_fields(&band, &["tolerance"], true)?;
    }
    let planner = row.getattr("planner")?;
    if planner.is_none() {
        return Ok(());
    }
    bounded(&planner, "retry_budget", 0, 64)?;
    for action in rows(&planner, "actions", 64)?.iter() {
        count(&action, "action_id", 0)?;
        small(&action, "priority")?;
        text(&action, "kind")?;
        packet_shape(&action)?;
        for capacity in rows(&action, "capacities", 64)?.iter() {
            int_fields(&capacity, &["operation_id", "maximum_abs_count"], 0)?;
        }
    }
    for credit in rows(&planner, "credit", 4096)?.iter() {
        physical(signed(&credit, "account")?)?;
        currency(&credit, "currency", native)?;
        let terms = credit.getattr("terms")?;
        text(&terms, "rate")?;
        text(&terms, "law")?;
        count(&terms, "period_ns", 1)?;
        int_fields(
            &terms,
            &[
                "free_count",
                "capacity",
                "maximum_age_ns",
                "minimum_accrual_count",
            ],
            0,
        )?;
        int_fields(&terms, &["grace_until", "available_at"], i64::MIN)?;
    }
    Ok(())
}
