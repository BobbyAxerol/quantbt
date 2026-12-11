//! Bounded cold lowering into the shared financial risk contract.
use crate::financial_request::{
    currency, exact, instrument, int_attr, integer, operation, physical, price, unsigned,
};
use pyo3::{exceptions::PyValueError, prelude::*, types::PyInt};
use quantbt_engine::account::{
    carry::{BorrowTermsV1, RateLawV1},
    native_currency::*,
    risk::*,
};

fn error(value: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(value.to_string())
}
fn rows<'py>(v: &Bound<'py, PyAny>, name: &str, limit: usize) -> PyResult<Vec<Bound<'py, PyAny>>> {
    let mut output = Vec::new();
    for row in v.getattr(name)?.try_iter()? {
        if output.len() == limit {
            return Err(error(format!("risk {name} capacity")));
        }
        output.push(row?);
    }
    Ok(output)
}
fn frame(
    v: &Bound<'_, PyAny>,
    template: &FinancialValuationFrameV1,
) -> PyResult<FinancialValuationFrameV1> {
    let mut result = template.clone();
    result.as_of = int_attr(v, "as_of")?;
    result.reporting_currency = currency(int_attr(v, "risk_currency")?)?;
    result.fx_to_reporting = rows(v, "fx", template.fx_to_reporting.len())?
        .iter()
        .map(price)
        .collect::<PyResult<_>>()?;
    result.instrument_marks = rows(v, "marks", template.instrument_marks.len())?
        .iter()
        .map(price)
        .collect::<PyResult<_>>()?;
    if result.fx_to_reporting.len() != template.fx_to_reporting.len()
        || result.instrument_marks.len() != template.instrument_marks.len()
    {
        return Err(error("risk frame dimensions"));
    }
    // Collateral eligibility is separately versioned in the risk profile.
    result.collateral_haircuts.fill(1.0);
    result.locked_collateral_eligible.fill(false);
    Ok(result)
}
fn operations(v: &Bound<'_, PyAny>) -> PyResult<Vec<FinancialOperationV1>> {
    rows(v, "operations", RISK_MAX_PACKET_OPERATIONS_V1)?
        .iter()
        .map(|v| operation(v, 0))
        .collect()
}
fn maintenance_schedule(v: &Bound<'_, PyAny>) -> PyResult<RiskMaintenanceScheduleV1> {
    let basis = match v.getattr("basis")?.extract::<String>()?.as_str() {
        "native_lots" => RiskMaintenanceBasisV1::Lots {
            contract_step: exact(v, "contract_step")?,
            contract_multiplier: exact(v, "contract_multiplier")?,
        },
        "settlement_notional" => RiskMaintenanceBasisV1::SettlementNotional,
        "inverse_settlement_notional" => RiskMaintenanceBasisV1::InverseSettlementNotional,
        _ => return Err(error("unsupported tiered maintenance basis")),
    };
    let mut tiers = Vec::new();
    for tier in rows(v, "tiers", 256)? {
        tiers.push(RiskMaintenanceTierV1 {
            upper_bound: tier.getattr("upper_bound")?.extract()?,
            rate: tier.getattr("rate")?.extract()?,
            deduction: tier.getattr("deduction")?.extract()?,
        });
    }
    Ok(RiskMaintenanceScheduleV1 {
        instrument: instrument(int_attr(v, "instrument")?)?,
        basis,
        tiers,
        manifest_sha256: v.getattr("manifest_sha256")?.extract()?,
        resolved_sha256: v.getattr("resolved_sha256")?.extract()?,
    })
}

fn venue_linear(v: &Bound<'_, PyAny>) -> PyResult<RiskVenueLinearPolicyV1> {
    let rules = match v.getattr("venue")?.extract::<String>()?.as_str() {
        "binance" => RiskVenueLinearRulesV1::Binance(maintenance_schedule(
            &v.getattr("maintenance_schedule")?,
        )?),
        "okx" => RiskVenueLinearRulesV1::Okx {
            spot_shock: v.getattr("spot_shock")?.extract()?,
            extreme_shock: v.getattr("extreme_shock")?.extract()?,
            basis_rate: v.getattr("basis_rate")?.extract()?,
            minimum_charge_rate: v.getattr("minimum_charge_rate")?.extract()?,
            maximum_raw_charge_usd: v.getattr("maximum_raw_charge_usd")?.extract()?,
            depeg_rate: v.getattr("depeg_rate")?.extract()?,
        },
        _ => return Err(error("unsupported venue linear margin policy")),
    };
    Ok(RiskVenueLinearPolicyV1 {
        rules,
        source_sha256: v.getattr("source_sha256")?.extract()?,
        policy_sha256: v.getattr("policy_sha256")?.extract()?,
    })
}

fn okx_units(v: &Bound<'_, PyAny>) -> PyResult<Vec<RiskOkxOptionUnitV1>> {
    rows(v, "units", 32)?
        .iter()
        .map(|unit| {
            let groups = unit.getattr("stress")?;
            let scenarios = OKX_STRESS_COMPONENTS.map(|name| {
                groups
                    .getattr(name.to_ascii_lowercase().as_str())?
                    .extract::<Vec<u64>>()
            });
            let [mr1, mr2, mr3, mr4, mr5, mr6, mr9] = scenarios;
            Ok(RiskOkxOptionUnitV1 {
                unit_id: unsigned(int_attr(unit, "unit_id")?)?,
                contracts: rows(unit, "contracts", 256)?
                    .iter()
                    .map(|row| {
                        Ok(RiskOkxOptionChargeV1 {
                            instrument: instrument(int_attr(row, "instrument")?)?,
                            long_per_lot_usd: row.getattr("long_per_lot_usd")?.extract()?,
                            short_per_lot_usd: row.getattr("short_per_lot_usd")?.extract()?,
                        })
                    })
                    .collect::<PyResult<_>>()?,
                scenarios: [mr1?, mr2?, mr3?, mr4?, mr5?, mr6?, mr9?],
                maximum_raw_charge_usd: unit.getattr("maximum_raw_charge_usd")?.extract()?,
            })
        })
        .collect()
}

fn okx_options(
    v: &Bound<'_, PyAny>,
    template: &FinancialValuationFrameV1,
) -> PyResult<RiskOkxOptionsPolicyV1> {
    Ok(RiskOkxOptionsPolicyV1 {
        anchor: frame(&v.getattr("anchor")?, template)?,
        source_sha256: v.getattr("source_sha256")?.extract()?,
        policy_sha256: v.getattr("policy_sha256")?.extract()?,
        units: okx_units(v)?,
    })
}

fn scenario(
    value: &Bound<'_, PyAny>,
    template: &FinancialValuationFrameV1,
) -> PyResult<RiskScenarioV1> {
    Ok(RiskScenarioV1 {
        scenario_id: unsigned(int_attr(value, "scenario_id")?)?,
        frame: frame(&value.getattr("frame")?, template)?,
        collateral_factors: rows(value, "collateral_factors", template.fx_to_reporting.len())?
            .iter()
            .map(|f| f.extract())
            .collect::<PyResult<_>>()?,
    })
}

fn okx_account(
    value: &Bound<'_, PyAny>,
    template: &FinancialValuationFrameV1,
) -> PyResult<RiskOkxAccountPolicyV1> {
    let currencies = template.fx_to_reporting.len();
    Ok(RiskOkxAccountPolicyV1 {
        source_sha256: value.getattr("source_sha256")?.extract()?,
        policy_sha256: value.getattr("policy_sha256")?.extract()?,
        units: okx_units(value)?,
        grids: rows(value, "grids", 32)?
            .iter()
            .map(|row| {
                let anchor = frame(&row.getattr("anchor")?, template)?;
                let scenarios = rows(row, "scenarios", RISK_MAX_SCENARIOS_V1)?
                    .iter()
                    .map(|row| scenario(row, &anchor))
                    .collect::<PyResult<_>>()?;
                let deltas = rows(row, "deltas", template.instrument_marks.len())?
                    .iter()
                    .map(|delta| delta.extract())
                    .collect::<PyResult<_>>()?;
                Ok(RiskOkxStressFrameV1 {
                    anchor,
                    scenarios,
                    deltas,
                })
            })
            .collect::<PyResult<_>>()?,
        spot_offsets: rows(value, "spot_offsets", currencies)?
            .iter()
            .map(|row| {
                Ok(RiskOkxSpotOffsetV1 {
                    unit_id: unsigned(int_attr(row, "unit_id")?)?,
                    currency: currency(int_attr(row, "currency")?)?,
                    maximum_spot_in_use: row.getattr("maximum_spot_in_use")?.extract()?,
                })
            })
            .collect::<PyResult<_>>()?,
        loans: rows(value, "loans", currencies)?
            .iter()
            .map(|row| {
                Ok(RiskOkxLoanScheduleV1 {
                    currency: currency(int_attr(row, "currency")?)?,
                    initial_rate: row.getattr("initial_rate")?.extract()?,
                    maintenance: rows(row, "maintenance", 64)?
                        .iter()
                        .map(|tier| {
                            Ok(RiskCollateralTierV1 {
                                upper_bound: tier.getattr("upper_bound")?.extract()?,
                                factor: tier.getattr("factor")?.extract()?,
                            })
                        })
                        .collect::<PyResult<_>>()?,
                })
            })
            .collect::<PyResult<_>>()?,
    })
}

fn profile(v: &Bound<'_, PyAny>, template: &FinancialValuationFrameV1) -> PyResult<RiskProfileV1> {
    let currencies = template.fx_to_reporting.len();
    let method = match v.getattr("method")?.extract::<String>()?.as_str() {
        "gross" => RiskMethodV1::Gross,
        "scenario" => RiskMethodV1::Scenario,
        "venue_exact" => RiskMethodV1::VenueExact,
        "tiered_gross" => RiskMethodV1::TieredGross(std::sync::Arc::new(maintenance_schedule(
            &v.getattr("maintenance_schedule")?,
        )?)),
        "venue_linear" => RiskMethodV1::VenueLinear(std::sync::Arc::new(venue_linear(
            &v.getattr("venue_policy")?,
        )?)),
        "okx_account_margin" => {
            let policy = std::sync::Arc::new(okx_account(v, template)?);
            let derivative_mr8 =
                v.hasattr("derivative_mr8")? && v.getattr("derivative_mr8")?.extract::<bool>()?;
            let auto_borrow = v.hasattr("derivative_auto_borrow")?
                && v.getattr("derivative_auto_borrow")?.extract::<bool>()?;
            let working_credit = v.hasattr("derivative_working_credit")?
                && v.getattr("derivative_working_credit")?.extract::<bool>()?;
            if working_credit {
                if !auto_borrow || !derivative_mr8 {
                    return Err(error(
                        "OKX working credit requires derivative auto-borrow and MR8",
                    ));
                }
                RiskMethodV1::OkxAccountWorkingCredit(policy)
            } else if auto_borrow {
                if !derivative_mr8 {
                    return Err(error("OKX derivative auto-borrow requires derivative MR8"));
                }
                RiskMethodV1::OkxAccountAutoBorrow(policy)
            } else if derivative_mr8 {
                RiskMethodV1::OkxAccountDerivativeMr8(policy)
            } else {
                RiskMethodV1::OkxAccount(policy)
            }
        }
        "okx_options_margin" => {
            RiskMethodV1::OkxOptions(std::sync::Arc::new(okx_options(v, template)?))
        }
        "binance_account_margin" => {
            RiskMethodV1::BinanceAccount(std::sync::Arc::new(RiskBinanceAccountPolicyV1 {
                source_sha256: v.getattr("source_sha256")?.extract()?,
                policy_sha256: v.getattr("policy_sha256")?.extract()?,
                futures: rows(v, "futures", 256)?
                    .iter()
                    .map(|item| {
                        Ok(RiskBinanceFuturesMarginV1 {
                            schedule: maintenance_schedule(&item.getattr("schedule")?)?,
                            initial_rate: item.getattr("initial_rate")?.extract()?,
                        })
                    })
                    .collect::<PyResult<_>>()?,
                loans: rows(v, "loans", currencies)?
                    .iter()
                    .map(|item| {
                        Ok(RiskBinanceLoanMarginV1 {
                            currency: currency(int_attr(item, "currency")?)?,
                            initial_rate: item.getattr("initial_rate")?.extract()?,
                            maintenance_rate: item.getattr("maintenance_rate")?.extract()?,
                        })
                    })
                    .collect::<PyResult<_>>()?,
            }))
        }
        method @ ("cross_gross" | "cross_scenario") => {
            let id = v.getattr("pool_id")?;
            if !id.is_exact_instance_of::<PyInt>() {
                return Err(error(
                    "cross margin pool_id must be an exact unsigned integer",
                ));
            }
            let id = id.extract()?;
            if method == "cross_gross" {
                RiskMethodV1::CrossGross(id)
            } else {
                RiskMethodV1::CrossScenario(id)
            }
        }
        _ => return Err(error("unsupported risk method")),
    };
    let mut collateral = Vec::new();
    for row in rows(v, "collateral", currencies)? {
        let mode = match row.getattr("mode")?.extract::<String>()?.as_str() {
            "marginal" => RiskTierModeV1::Marginal,
            "whole_balance" => RiskTierModeV1::WholeBalance,
            _ => return Err(error("unsupported collateral tier mode")),
        };
        let mut tiers = Vec::new();
        for tier in rows(&row, "tiers", 256)? {
            tiers.push(RiskCollateralTierV1 {
                upper_bound: tier.getattr("upper_bound")?.extract()?,
                factor: tier.getattr("factor")?.extract()?,
            });
        }
        collateral.push(RiskCollateralScheduleV1 {
            currency: currency(int_attr(&row, "currency")?)?,
            mode,
            tiers,
            locked_eligible: row.getattr("locked_eligible")?.extract()?,
        });
    }
    let m = v.getattr("margin")?;
    Ok(RiskProfileV1 {
        account: physical(int_attr(v, "account")?)?,
        profile_id: unsigned(int_attr(v, "profile_id")?)?,
        revision: unsigned(int_attr(v, "revision")?)?,
        effective_at: int_attr(v, "effective_at")?,
        available_at: int_attr(v, "available_at")?,
        maximum_age_ns: int_attr(v, "maximum_age_ns")?,
        method,
        collateral,
        margin: RiskMarginParametersV1 {
            initial_rate: m.getattr("initial_rate")?.extract()?,
            maintenance_rate: m.getattr("maintenance_rate")?.extract()?,
            initial_floor: m.getattr("initial_floor")?.extract()?,
            maintenance_floor: m.getattr("maintenance_floor")?.extract()?,
            initial_addon: m.getattr("initial_addon")?.extract()?,
            maintenance_addon: m.getattr("maintenance_addon")?.extract()?,
        },
    })
}
fn planner(v: &Bound<'_, PyAny>) -> PyResult<Option<RiskPlannerRequestV1>> {
    if v.is_none() {
        return Ok(None);
    }
    let mut actions = Vec::new();
    for row in rows(v, "actions", RISK_MAX_ACTIONS_V1)? {
        let kind = match row.getattr("kind")?.extract::<String>()?.as_str() {
            "repay" => RiskActionKindV1::Repay,
            "reduce" => RiskActionKindV1::Reduce,
            "hedge" => RiskActionKindV1::Hedge,
            "partial_liquidation" => RiskActionKindV1::PartialLiquidation,
            "borrow" => RiskActionKindV1::Borrow,
            _ => return Err(error("unsupported risk action kind")),
        };
        let capacities = rows(&row, "capacities", RISK_MAX_PACKET_OPERATIONS_V1)?
            .iter()
            .map(|c| {
                Ok(RiskActionCapacityV1 {
                    operation_id: unsigned(int_attr(c, "operation_id")?)?,
                    maximum_abs_count: int_attr(c, "maximum_abs_count")?,
                })
            })
            .collect::<PyResult<_>>()?;
        actions.push(RiskActionPacketV1 {
            action_id: unsigned(int_attr(&row, "action_id")?)?,
            priority: u32::try_from(int_attr(&row, "priority")?).map_err(error)?,
            kind,
            operations: operations(&row)?,
            capacities,
        });
    }
    let mut credit = Vec::new();
    for row in rows(v, "credit", 4096)? {
        let t = row.getattr("terms")?;
        let law = match t.getattr("law")?.extract::<String>()?.as_str() {
            "per_period" => RateLawV1::PerPeriod,
            "nominal_apr" => RateLawV1::NominalApr,
            "effective_apy" => RateLawV1::EffectiveApy,
            _ => return Err(error("unsupported credit rate law")),
        };
        credit.push(RiskCreditV1 {
            account: physical(int_attr(&row, "account")?)?,
            currency: currency(int_attr(&row, "currency")?)?,
            terms: BorrowTermsV1 {
                rate: exact(&t, "rate")?,
                law,
                period_ns: int_attr(&t, "period_ns")?,
                free_count: int_attr(&t, "free_count")?,
                capacity: int_attr(&t, "capacity")?,
                grace_until: int_attr(&t, "grace_until")?,
                available_at: int_attr(&t, "available_at")?,
                maximum_age_ns: int_attr(&t, "maximum_age_ns")?,
                minimum_accrual_count: int_attr(&t, "minimum_accrual_count")?,
            },
        });
    }
    Ok(Some(RiskPlannerRequestV1 {
        retry_budget: usize::try_from(int_attr(v, "retry_budget")?).map_err(error)?,
        actions,
        credit,
    }))
}
pub(crate) fn lower(
    v: &Bound<'_, PyAny>,
    template: &FinancialValuationFrameV1,
    plan: &FinancialPlanV1,
) -> PyResult<Option<RiskRequestV1>> {
    let v = v.getattr("risk_request")?;
    lower_record(&v, template, plan)
}

/// The same cold risk decoder binds an order's initial snapshot and the final
/// report separately. Their frontiers must be supplied explicitly by the owner.
pub(crate) fn lower_record(
    v: &Bound<'_, PyAny>,
    template: &FinancialValuationFrameV1,
    plan: &FinancialPlanV1,
) -> PyResult<Option<RiskRequestV1>> {
    if v.is_none() {
        return Ok(None);
    }
    if int_attr(v, "schema_version")? != 1 {
        return Err(error("unsupported financial risk schema"));
    }
    let mut template = template.clone();
    if template.fx_to_reporting.len() > plan.currencies.len()
        || template.instrument_marks.len() > plan.instruments.len()
    {
        return Err(error("financial/risk binding dimensions"));
    }
    template.fx_to_reporting.resize(plan.currencies.len(), None);
    template
        .instrument_marks
        .resize(plan.instruments.len(), None);
    let base = frame(&v.getattr("frame")?, &template)?;
    if base.as_of != template.as_of {
        return Err(error("risk/financial frontier mismatch"));
    }
    let profiles: Vec<RiskProfileV1> = rows(v, "profiles", plan.accounts.len())?
        .iter()
        .map(|p| profile(p, &base))
        .collect::<PyResult<_>>()?;
    let mut scenarios = Vec::new();
    for s in rows(v, "scenarios", RISK_MAX_SCENARIOS_V1)? {
        let scenario = scenario(&s, &base)?;
        if profiles.iter().any(|p| p.method.is_pooled_scenario())
            && scenario.frame.as_of != base.as_of
        {
            return Err(error(
                "joint portfolio margin scenario frontier differs from base",
            ));
        }
        scenarios.push(scenario);
    }
    let mut obligations = Vec::new();
    for o in rows(v, "obligations", 4096)? {
        let kind = match o.getattr("kind")?.extract::<String>()?.as_str() {
            "external_outflow" => RiskObligationKindV1::ExternalOutflow,
            "payable" => RiskObligationKindV1::Payable,
            "borrow_recall" => RiskObligationKindV1::BorrowRecall,
            _ => return Err(error("unsupported risk obligation kind")),
        };
        obligations.push(RiskObligationV1 {
            obligation_id: unsigned(int_attr(&o, "obligation_id")?)?,
            account: physical(int_attr(&o, "account")?)?,
            currency: currency(int_attr(&o, "currency")?)?,
            count: int_attr(&o, "count")?,
            due_at: int_attr(&o, "due_at")?,
            available_at: int_attr(&o, "available_at")?,
            kind,
        });
    }
    let horizons = rows(v, "horizons", 64)?
        .iter()
        .map(integer)
        .collect::<PyResult<_>>()?;
    let mut commitments = Vec::new();
    for c in rows(v, "commitments", RISK_MAX_COMMITMENTS_V1)? {
        commitments.push(RiskCommitmentV1 {
            commitment_id: unsigned(int_attr(&c, "commitment_id")?)?,
            account: physical(int_attr(&c, "account")?)?,
            operations: operations(&c)?,
            initial_charge: c.getattr("initial_charge")?.extract()?,
            maintenance_charge: c.getattr("maintenance_charge")?.extract()?,
        });
    }
    let factor_bands = rows(v, "factor_bands", 64)?
        .iter()
        .map(|b| {
            Ok(RiskFactorBandV1 {
                account: physical(int_attr(b, "account")?)?,
                factor: crate::product_request::factor(
                    &b.getattr("factor")?,
                    base.fx_to_reporting.len(),
                    base.instrument_marks.len(),
                )?,
                target: b.getattr("target")?.extract()?,
                tolerance: b.getattr("tolerance")?.extract()?,
            })
        })
        .collect::<PyResult<_>>()?;
    Ok(Some(RiskRequestV1 {
        version: 1,
        frame: base,
        profiles,
        scenarios,
        obligations,
        horizons,
        commitments,
        planner: planner(&v.getattr("planner")?)?,
        factor_bands,
    }))
}
