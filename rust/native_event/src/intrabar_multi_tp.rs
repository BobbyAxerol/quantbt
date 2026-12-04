//! Exact multi-TP ingress and cold export for the existing intrabar authority.

use numpy::{PyArray1, PyReadonlyArray3, PyUntypedArrayMethods};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_domain::contingent_contract::{LevelSpecV1, QuantitySpecV1};
use quantbt_domain::quantity_contract::RoundingMode;
use quantbt_execution::intrabar::{
    IntrabarEntryMarginPolicyV1, IntrabarFillV1, IntrabarMultiTpLiquidationV1,
    IntrabarMultiTpPlanV1, MultiTpTargetV1, MultiTpTerminalV1,
};

pub(super) fn decode_targets(
    targets: PyReadonlyArray3<'_, i64>,
    bars: usize,
    entry_margin_policy: IntrabarEntryMarginPolicyV1,
) -> PyResult<IntrabarMultiTpPlanV1> {
    if entry_margin_policy != IntrabarEntryMarginPolicyV1::PostEntryFeeV1 {
        return Err(PyValueError::new_err(
            "multi_tp_targets requires explicit entry_margin_policy=2 (post_entry_fee_v1)",
        ));
    }
    let shape = targets.shape();
    if shape[0] != bars || !(1..=64).contains(&shape[1]) || shape[2] != 7 {
        return Err(PyValueError::new_err(
            "multi_tp_targets must have shape (bars, targets, 7) with 1..64 targets and matching prepared bars",
        ));
    }
    // Exact dtype extraction does not guarantee aligned storage for a Rust view.
    if !targets.is_aligned() {
        return Err(PyValueError::new_err(
            "multi_tp_targets must have aligned int64 storage",
        ));
    }

    let values = targets.as_array();
    let mut rows = Vec::with_capacity(bars);
    for (bar, row) in values.outer_iter().enumerate() {
        let mut decoded = Vec::with_capacity(shape[1]);
        for (target, cell) in row.outer_iter().enumerate() {
            decoded.push(
                decode_cell([
                    cell[0], cell[1], cell[2], cell[3], cell[4], cell[5], cell[6],
                ])
                .map_err(|error| {
                    PyValueError::new_err(format!("multi_tp_targets[{bar}, {target}]: {error}"))
                })?,
            );
        }
        rows.push(decoded);
    }
    IntrabarMultiTpPlanV1::new(rows).map_err(PyValueError::new_err)
}

fn decode_cell(cell: [i64; 7]) -> Result<MultiTpTargetV1, &'static str> {
    let [
        level_kind,
        level_num,
        level_den,
        quantity_kind,
        qty_num,
        qty_den,
        rounding,
    ] = cell;
    let level = match level_kind {
        0 | 1 if level_den != 1 => {
            return Err("absolute/distance level denominator must be 1");
        }
        0 => LevelSpecV1::AbsoluteTicks(level_num),
        1 => LevelSpecV1::DistanceTicks(level_num),
        2 => LevelSpecV1::Fraction {
            numerator: level_num,
            denominator: level_den,
        },
        _ => return Err("level kind must be 0 (absolute), 1 (distance), or 2 (fraction)"),
    };
    let quantity = match quantity_kind {
        0 if qty_den != 1 => return Err("fixed quantity denominator must be 1"),
        0 => QuantitySpecV1::FixedLots(qty_num),
        1 => QuantitySpecV1::Share {
            numerator: qty_num,
            denominator: qty_den,
        },
        _ => return Err("quantity kind must be 0 (fixed lots) or 1 (share)"),
    };
    let rounding = match rounding {
        0 => RoundingMode::Exact,
        1 => RoundingMode::Floor,
        2 => RoundingMode::Ceiling,
        3 => RoundingMode::TowardZero,
        4 => RoundingMode::HalfEven,
        _ => {
            return Err(
                "rounding must be 0 (Exact), 1 (Floor), 2 (Ceiling), 3 (TowardZero), or 4 (HalfEven)",
            );
        }
    };
    Ok(MultiTpTargetV1 {
        level,
        quantity,
        rounding,
    })
}

pub(super) fn append_payload(
    py: Python<'_>,
    payload: &Bound<'_, PyDict>,
    policy: Option<&str>,
    terminal: Option<&MultiTpTerminalV1>,
    liquidation: Option<&IntrabarMultiTpLiquidationV1>,
    fills: &[IntrabarFillV1],
) -> PyResult<()> {
    let Some(policy) = policy else {
        return Ok(());
    };
    payload.set_item("multi_tp_policy_id", policy)?;
    match terminal {
        Some(terminal) => {
            let witness = PyDict::new(py);
            witness.set_item("active", terminal.active)?;
            witness.set_item("initial_lots", terminal.initial_lots)?;
            witness.set_item("remaining_lots", terminal.remaining_lots)?;
            witness.set_item("runner_initial_lots", terminal.runner_initial_lots)?;
            witness.set_item(
                "unfilled_target_lots",
                PyArray1::from_vec(py, terminal.unfilled_target_lots.clone()),
            )?;
            witness.set_item(
                "active_target_lots",
                PyArray1::from_vec(py, terminal.active_target_lots.clone()),
            )?;
            witness.set_item(
                "target_prices",
                PyArray1::from_vec(py, terminal.target_prices.clone()),
            )?;
            payload.set_item("multi_tp_terminal", witness)?;
        }
        None => payload.set_item("multi_tp_terminal", py.None())?,
    }
    match liquidation {
        Some(liquidation) => {
            let witness = PyDict::new(py);
            witness.set_item("bar", liquidation.bar)?;
            witness.set_item("reference_price", liquidation.reference_price)?;
            witness.set_item("pre_fill_equity", liquidation.pre_fill_equity)?;
            witness.set_item("maintenance_margin", liquidation.maintenance_margin)?;
            witness.set_item("post_fill_equity", liquidation.post_fill_equity)?;
            witness.set_item("zero_equity_adjustment", liquidation.zero_equity_adjustment)?;
            payload.set_item("multi_tp_liquidation", witness)?;
        }
        None => payload.set_item("multi_tp_liquidation", py.None())?,
    }
    let campaign_ids: Vec<u64> = fills.iter().map(|fill| fill.campaign_id).collect();
    let target_indices: Vec<i16> = fills.iter().map(|fill| fill.target_index).collect();
    payload.set_item("fill_campaign_id", PyArray1::from_vec(py, campaign_ids))?;
    payload.set_item("fill_target_index", PyArray1::from_vec(py, target_indices))?;
    Ok(())
}

#[cfg(test)]
#[path = "intrabar_multi_tp_tests.rs"]
mod tests;
