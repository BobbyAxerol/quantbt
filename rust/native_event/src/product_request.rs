//! Product events lower into the existing financial causal session once.
use crate::financial_request::{
    currency, exact, instrument, int_attr, integer, ints, physical, price, unsigned,
};
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::{
    carry::*,
    native_currency::*,
    products::{risk::*, *},
};

fn err(v: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(v.to_string())
}
fn flag(v: i64) -> PyResult<bool> {
    match v {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(err("flag must be0 or1")),
    }
}
pub(crate) fn profile(v: &Bound<'_, PyAny>) -> PyResult<ProductProfileV1> {
    if v.getattr("exercise_style")?.extract::<String>()? != "european"
        || v.getattr("delivery_style")?.extract::<String>()? != "cash"
    {
        return Err(err("unsupported product exercise/delivery convention"));
    }
    let kind = match v.getattr("kind")?.extract::<String>()?.as_str() {
        "linear_future" => ProductKindV1::LinearFuture,
        "inverse_future" => ProductKindV1::InverseFuture,
        "premium_call" => ProductKindV1::PremiumCall,
        "premium_put" => ProductKindV1::PremiumPut,
        "futures_call" => ProductKindV1::FuturesCall,
        "futures_put" => ProductKindV1::FuturesPut,
        "inverse_call" => ProductKindV1::InverseCall,
        "inverse_put" => ProductKindV1::InversePut,
        "inverse_futures_call" => ProductKindV1::InverseFuturesCall,
        "inverse_futures_put" => ProductKindV1::InverseFuturesPut,
        _ => return Err(err("unsupported product subtype")),
    };
    Ok(ProductProfileV1 {
        instrument: instrument(int_attr(v, "instrument")?)?,
        kind,
        quote: currency(int_attr(v, "quote_currency")?)?,
        settlement: currency(int_attr(v, "settlement_currency")?)?,
        strike: exact(v, "strike")?,
        last_trade: int_attr(v, "last_trade")?,
        fixing_start: int_attr(v, "fixing_start")?,
        fixing_end: int_attr(v, "fixing_end")?,
        expires_at: int_attr(v, "expires_at")?,
        earliest_payment: int_attr(v, "earliest_payment")?,
        allow_early_termination: v.getattr("allow_early_termination")?.extract()?,
    })
}
pub(crate) fn factor(
    row: &Bound<'_, PyAny>,
    currencies: usize,
    instruments: usize,
) -> PyResult<ProductFactorV1> {
    for (name, size) in [
        ("fx_d1", currencies),
        ("fx_d2", currencies),
        ("mark_d1", instruments),
        ("mark_d2", instruments),
    ] {
        if row.getattr(name)?.len()? != size {
            return Err(err("risk factor dimensions"));
        }
    }
    let unit = match row.getattr("unit")?.extract::<String>()?.as_str() {
        "price" => 0,
        "volatility" => 1,
        "time_year" => 2,
        "fx" => 3,
        _ => return Err(err("unknown factor unit")),
    };
    Ok(ProductFactorV1 {
        factor_id: unsigned(int_attr(&row, "factor_id")?)?,
        unit,
        economic_at: int_attr(&row, "economic_at")?,
        available_at: int_attr(&row, "available_at")?,
        maximum_age_ns: int_attr(&row, "maximum_age_ns")?,
        smooth: row.getattr("smooth")?.extract()?,
        fx_d1: row.getattr("fx_d1")?.extract()?,
        fx_d2: row.getattr("fx_d2")?.extract()?,
        mark_d1: row.getattr("mark_d1")?.extract()?,
        mark_d2: row.getattr("mark_d2")?.extract()?,
    })
}
fn risk(v: &Bound<'_, PyAny>, frame: &FinancialValuationFrameV1) -> PyResult<ProductRiskRequestV1> {
    if v.getattr("source_role")?.extract::<String>()? != "supplied_or_model_fixed_state_v1" {
        return Err(err("unsupported risk source role"));
    }
    let mut factors = Vec::new();
    let mut scenarios = Vec::new();
    for row in v.getattr("factors")?.try_iter()? {
        if factors.len() >= PRODUCT_RISK_MAX_FACTORS_V1 {
            return Err(err("risk factor capacity"));
        }
        factors.push(factor(
            &row?,
            frame.fx_to_reporting.len(),
            frame.instrument_marks.len(),
        )?);
    }
    for row in v.getattr("scenarios")?.try_iter()? {
        let row = row?;
        if scenarios.len() >= PRODUCT_RISK_MAX_SCENARIOS_V1 {
            return Err(err("risk scenario capacity"));
        }
        let mut f = frame.clone();
        f.as_of = int_attr(&row, "as_of")?;
        f.fx_to_reporting = row
            .getattr("fx")?
            .try_iter()?
            .map(|r| price(&r?))
            .collect::<PyResult<_>>()?;
        f.instrument_marks = row
            .getattr("marks")?
            .try_iter()?
            .map(|r| price(&r?))
            .collect::<PyResult<_>>()?;
        if f.instrument_marks.len() != frame.instrument_marks.len()
            || f.fx_to_reporting.len() != frame.fx_to_reporting.len()
        {
            return Err(err("risk scenario dimensions"));
        }
        scenarios.push((unsigned(int_attr(&row, "scenario_id")?)?, f));
    }
    Ok(ProductRiskRequestV1 { factors, scenarios })
}
pub(crate) fn merge(
    value: &Bound<'_, PyAny>,
    frame: &FinancialValuationFrameV1,
    bundle: &mut Option<CarryBundleV1>,
) -> PyResult<()> {
    let v = value.getattr("product_bundle")?;
    if v.is_none() {
        return Ok(());
    }
    if int_attr(&v, "schema_version")? != 1 {
        return Err(err("product bundle schema"));
    }
    let maximum = usize::try_from(int_attr(&v, "maximum_events")?).map_err(err)?;
    if maximum == 0 || maximum > 1_000_000 {
        return Err(err("product event capacity"));
    }
    let density = usize::try_from(int_attr(&v, "max_events_per_timestamp")?).map_err(err)?;
    let microstep = u32::try_from(int_attr(&v, "max_microstep")?).map_err(err)?;
    let target = bundle.get_or_insert(CarryBundleV1 {
        version: 1,
        events: vec![],
        maximum_events: maximum,
        max_events_per_timestamp: density,
        max_microstep: microstep,
    });
    target.maximum_events = target.maximum_events.min(maximum);
    target.max_events_per_timestamp = target.max_events_per_timestamp.min(density);
    target.max_microstep = target.max_microstep.min(microstep);
    for row in v.getattr("events")?.try_iter()? {
        if target.events.len() >= target.maximum_events {
            return Err(err("combined financial event capacity"));
        }
        let row = row?;
        let kind = row.getattr("kind")?.extract::<String>()?;
        let p = ints(&row.getattr("payload")?)?;
        let scalar = exact(&row, "value")?;
        let definition = row.getattr("profile")?;
        let request = row.getattr("risk")?;
        if kind != "definition" && !definition.is_none()
            || kind != "risk" && !request.is_none()
            || kind != "fixing" && scalar.to_string() != "0"
        {
            return Err(err("unused product field"));
        }
        let action = match (kind.as_str(), p.as_slice()) {
            ("definition", []) if !definition.is_none() => {
                ProductActionV1::Define(profile(&definition)?)
            }
            ("fixing", [i, start, end, final_]) => ProductActionV1::Fixing {
                instrument: instrument(*i)?,
                value: scalar,
                window_start: *start,
                window_end: *end,
                final_fixing: flag(*final_)?,
            },
            ("variation", [a, i, f, pending]) => ProductActionV1::Variation {
                account: physical(*a)?,
                instrument: instrument(*i)?,
                fixing: unsigned(*f)?,
                pending: flag(*pending)?,
            },
            ("expiry", [a, i, f, pending]) => ProductActionV1::Expiry {
                account: physical(*a)?,
                instrument: instrument(*i)?,
                fixing: unsigned(*f)?,
                pending: flag(*pending)?,
            },
            ("expiry_retire_orders_v1", [a, i, f, pending]) => {
                ProductActionV1::ExpiryRetireOrdersV1 {
                    account: physical(*a)?,
                    instrument: instrument(*i)?,
                    fixing: unsigned(*f)?,
                    pending: flag(*pending)?,
                }
            }
            ("terminate", [a, i, f, pending]) => ProductActionV1::Terminate {
                account: physical(*a)?,
                instrument: instrument(*i)?,
                fixing: unsigned(*f)?,
                pending: flag(*pending)?,
            },
            ("payment", [id, n]) => ProductActionV1::Payment {
                settlement: unsigned(*id)?,
                count: *n,
            },
            ("halt", [i, halted]) => ProductActionV1::Halt {
                instrument: instrument(*i)?,
                halted: flag(*halted)?,
            },
            ("adjustment", [id, n]) => ProductActionV1::Adjustment {
                settlement: unsigned(*id)?,
                count: *n,
            },
            ("authorize_fill_restatement_v3", [id]) => {
                ProductActionV1::AuthorizeFillRestatementV3 {
                    correction_operation_id: unsigned(*id)?,
                }
            }
            ("claim_revision_v2", [id, total]) => ProductActionV1::ClaimRevisionV2 {
                settlement: unsigned(*id)?,
                revised_total: *total,
            },
            ("risk", []) if !request.is_none() => ProductActionV1::Risk(risk(&request, frame)?),
            _ => return Err(err("unsupported product action/payload")),
        };
        let causes = ints(&row.getattr("causes")?)?
            .into_iter()
            .map(unsigned)
            .collect::<PyResult<Vec<_>>>()?;
        let fees = row
            .getattr("fees")?
            .try_iter()?
            .map(|r| {
                let r = ints(&r?)?;
                if r.len() != 3 {
                    return Err(err("product fee row"));
                }
                Ok(FinancialFeeV1 {
                    currency: currency(r[0])?,
                    count: r[1],
                    source_id: unsigned(r[2])?,
                })
            })
            .collect::<PyResult<Vec<_>>>()?;
        if causes.len() > 16
            || fees.len() > 16
            || (!fees.is_empty()
                && matches!(kind.as_str(), "definition" | "fixing" | "halt" | "risk"))
        {
            return Err(err("product causal/fee binding"));
        }
        let available_at = int_attr(&row, "available_at")?;
        let received = row.getattr("received_at")?;
        target.events.push(CarryEventV1 {
            event_id: unsigned(int_attr(&row, "event_id")?)?,
            source_id: unsigned(int_attr(&row, "source_id")?)?,
            source_sequence: unsigned(int_attr(&row, "source_sequence")?)?,
            economic_at: int_attr(&row, "economic_at")?,
            available_at,
            received_at: if received.is_none() {
                available_at
            } else {
                integer(&received)?
            },
            microstep: u32::try_from(int_attr(&row, "microstep")?).map_err(err)?,
            revision: u32::try_from(int_attr(&row, "revision")?).map_err(err)?,
            causes,
            fees,
            action: CarryActionV1::Product(action),
        });
    }
    Ok(())
}
