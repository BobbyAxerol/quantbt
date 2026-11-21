//! Typed actual-fill policy lowering, never a fill/VWAP/account reconstruction.
use super::super::parse::*;
use pyo3::prelude::*;
use quantbt_domain::{
    contingent_contract::{LevelSpecV1, QuantitySpecV1},
    quantity_contract::RoundingMode,
};
use quantbt_engine::orders::algorithms_v1::*;

fn exact(row: &Bound<'_, PyAny>, module: &str, class: &str) -> PyResult<()> {
    let expected = row.py().import(module)?.getattr(class)?;
    if !row.get_type().is(&expected) {
        return Err(error(format!("exact {class} required")));
    }
    Ok(())
}

fn level(row: &Bound<'_, PyAny>) -> PyResult<LevelSpecV1> {
    exact(row, "quantbt.contracts.contingent", "LevelSpecV1")?;
    let numerator = count(row, "numerator", 1)?;
    let denominator = count(row, "denominator", 1)?;
    Ok(match text(row, "kind")?.as_str() {
        "absolute_ticks" if denominator == 1 => LevelSpecV1::AbsoluteTicks(numerator),
        "distance_ticks" if denominator == 1 => LevelSpecV1::DistanceTicks(numerator),
        "fraction" => LevelSpecV1::Fraction {
            numerator,
            denominator,
        },
        _ => return Err(error("invalid actual-fill contingent level")),
    })
}

fn quantity(row: &Bound<'_, PyAny>) -> PyResult<QuantitySpecV1> {
    exact(row, "quantbt.contracts.contingent", "QuantitySpecV1")?;
    let numerator = count(row, "numerator", 1)?;
    let denominator = count(row, "denominator", 1)?;
    Ok(match text(row, "kind")?.as_str() {
        "fixed_lots" if denominator == 1 => QuantitySpecV1::FixedLots(numerator),
        "share" if numerator <= denominator => QuantitySpecV1::Share {
            numerator,
            denominator,
        },
        _ => return Err(error("invalid actual-fill contingent quantity")),
    })
}

fn rounding(row: &Bound<'_, PyAny>) -> PyResult<RoundingMode> {
    exact(row, "quantbt.contracts.numeric", "RoundingMode")?;
    Ok(match text(row, "value")?.as_str() {
        "exact" => RoundingMode::Exact,
        "floor" => RoundingMode::Floor,
        "ceiling" => RoundingMode::Ceiling,
        "toward_zero" => RoundingMode::TowardZero,
        "half_even" => RoundingMode::HalfEven,
        _ => return Err(error("invalid actual-fill rounding mode")),
    })
}

pub(super) fn policy(row: &Bound<'_, PyAny>) -> PyResult<FillBracketSpecV1> {
    exact(row, "quantbt.core.order_contingent", "ActualFillBracket")?;
    let stop_limit = row.getattr("stop_limit")?;
    let stop_expiry = row.getattr("stop_expires_at")?;
    Ok(FillBracketSpecV1 {
        activation: match text(row, "activation")?.as_str() {
            "first_fill" => ProtectionActivationV1::PartialFill,
            "full_fill" => ProtectionActivationV1::FullFill,
            "parent_terminal_with_fill" => ProtectionActivationV1::ParentTerminalWithFill,
            _ => {
                return Err(error(
                    "actual-fill activation must be first/full/parent-terminal",
                ));
            }
        },
        anchor: match text(row, "anchor")?.as_str() {
            "first_fill" => FillBracketAnchorV1::FirstFill,
            "activation_vwap" => FillBracketAnchorV1::ActivationVwap,
            _ => {
                return Err(error(
                    "actual-fill anchor must be first_fill/activation_vwap",
                ));
            }
        },
        oco: match text(row, "oco")?.as_str() {
            "fill" => OcoCancelV1::Fill,
            "trigger" => OcoCancelV1::Trigger,
            _ => return Err(error("OCO cause must be fill/trigger")),
        },
        source: super::source(row, "source")?,
        stop: level(&row.getattr("stop")?)?,
        stop_limit: if stop_limit.is_none() {
            None
        } else {
            Some(level(&stop_limit)?)
        },
        stop_rounding: rounding(&row.getattr("stop_rounding")?)?,
        stop_expires_at: if stop_expiry.is_none() {
            None
        } else {
            Some(integer(&stop_expiry, "stop_expires_at")?)
        },
        take_profits: rows(row, "take_profits", 64)?
            .iter()
            .map(|target| {
                exact(&target, "quantbt.core.order_contingent", "FillProfitTarget")?;
                Ok(FillProfitTargetV1 {
                    trigger: level(&target.getattr("trigger")?)?,
                    limit: level(&target.getattr("limit")?)?,
                    quantity: quantity(&target.getattr("quantity")?)?,
                    rounding: rounding(&target.getattr("rounding")?)?,
                })
            })
            .collect::<PyResult<Vec<_>>>()?,
    })
}
