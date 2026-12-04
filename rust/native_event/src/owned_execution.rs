//! Shape/identity checks and detached transport only. FullSession owns policy.
use crate::FullReactiveSessionCore;
use numpy::{PyReadonlyArray1, PyReadonlyArray2, PyUntypedArrayMethods};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};
use quantbt_domain::generated_owned_execution_contracts as w;
use quantbt_engine::session::owned_execution::{self as engine, OwnedLotMarkV1};

fn fingerprint(value: &str) -> PyResult<()> {
    if value != w::OWNED_EXECUTION_FINGERPRINT {
        return Err(PyValueError::new_err(
            "owned execution fingerprint mismatch",
        ));
    }
    Ok(())
}

#[pyfunction]
pub(crate) fn owned_execution_descriptor_v1(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let row = PyDict::new(py);
    row.set_item("schema", w::OWNED_EXECUTION_SCHEMA)?;
    row.set_item("fingerprint", w::OWNED_EXECUTION_FINGERPRINT)?;
    row.set_item("authority", "FullSession")?;
    row.set_item("code_width", w::CODE_WIDTH)?;
    row.set_item("value_width", w::VALUE_WIDTH)?;
    row.set_item("legacy_boolean_abi_unchanged", true)?;
    row.set_item("limit", w::DEFAULT_LIMIT)?;
    Ok(row)
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn configure(
    owner: &mut FullReactiveSessionCore,
    steps: PyReadonlyArray1<'_, f64>,
    minima: PyReadonlyArray1<'_, f64>,
    capacity: Option<PyReadonlyArray1<'_, f64>>,
    retain: bool,
    limit: usize,
    fp: &str,
) -> PyResult<()> {
    fingerprint(fp)?;
    owner
        .inner
        .set_owned_execution_v1(
            steps.as_slice()?.to_vec(),
            minima.as_slice()?.to_vec(),
            capacity
                .map(|c| c.as_slice().map(<[f64]>::to_vec))
                .transpose()?,
            retain,
            limit,
        )
        .map_err(PyValueError::new_err)
}

pub(crate) fn register(
    owner: &mut FullReactiveSessionCore,
    owners: usize,
    codes: PyReadonlyArray2<'_, i64>,
    values: PyReadonlyArray2<'_, f64>,
    fp: &str,
) -> PyResult<()> {
    fingerprint(fp)?;
    let c = codes.shape();
    let v = values.shape();
    if c[0] > w::DEFAULT_LIMIT || c != [v[0], w::CODE_WIDTH] || v[1] != w::VALUE_WIDTH {
        return Err(PyValueError::new_err(
            "aligned bounded owned policy columns required",
        ));
    }
    let rows = engine::wire::decode(codes.as_slice()?, values.as_slice()?, c[0])
        .map_err(PyValueError::new_err)?;
    owner
        .inner
        .register_owned_commands_v1(owners, rows)
        .map_err(PyValueError::new_err)
}

type LotRow = (i64, usize, f64, f64, f64, f64, f64, f64, f64, f64, f64);
fn lot(row: &OwnedLotMarkV1) -> LotRow {
    let l = &row.lot;
    (
        l.owner,
        l.symbol,
        l.quantity,
        l.basis,
        l.realized,
        l.fees,
        l.funding,
        l.terminated_mtm,
        l.adjustment,
        row.unrealized,
        row.net_pnl,
    )
}

pub(crate) fn binding<'py>(
    owner: &FullReactiveSessionCore,
    py: Python<'py>,
) -> PyResult<Bound<'py, PyDict>> {
    let state = owner
        .inner
        .owned_execution_view_v1()
        .ok_or_else(|| PyValueError::new_err("owned rules not configured"))?;
    let profile = owner
        .inner
        .chronological_profile()
        .ok_or_else(|| PyValueError::new_err("owned clock missing"))?;
    let row = PyDict::new(py);
    row.set_item("source_binding_version", 2)?;
    row.set_item("execution_contract_id", profile.contract_id())?;
    row.set_item(
        "owned_execution_fingerprint",
        w::OWNED_EXECUTION_FINGERPRINT,
    )?;
    row.set_item("quantity_steps", PyTuple::new(py, state.quantity_steps())?)?;
    Ok(row)
}

pub(crate) fn snapshot(
    owner: &FullReactiveSessionCore,
    py: Python<'_>,
    details: bool,
) -> PyResult<Py<PyDict>> {
    let status = owner.inner.runtime_status();
    if !status.ready
        || status.failure.is_some()
        || status.uncertain_bar.is_some()
        || status.tentative_bar.is_some()
        || owner.inner.active_bar_transaction().is_some()
    {
        return Err(PyValueError::new_err(
            "owned snapshot requires the actual ready committed owner",
        ));
    }
    let state = owner
        .inner
        .owned_execution_view_v1()
        .ok_or_else(|| PyValueError::new_err("owned execution is not configured"))?;
    let profile = owner
        .inner
        .chronological_profile()
        .ok_or_else(|| PyValueError::new_err("owned chronological profile missing"))?;
    let mark = owner
        .inner
        .owned_execution_mark_v1()
        .map_err(PyValueError::new_err)?
        .unwrap();
    let row = PyDict::new(py);
    row.set_item("schema", w::OWNED_EXECUTION_SCHEMA)?;
    row.set_item("fingerprint", w::OWNED_EXECUTION_FINGERPRINT)?;
    row.set_item("contract_id", profile.contract_id())?;
    row.set_item("quantity_steps", PyTuple::new(py, state.quantity_steps())?)?;
    row.set_item("enabled", state.book.enabled)?;
    row.set_item("owner_count", state.owner_count())?;
    row.set_item("fill_count", state.book.fill_count)?;
    row.set_item("detail_start_fill", state.book.activation_fill_count)?;
    row.set_item("retain_details", state.book.retain_details)?;
    row.set_item("limit", state.limit_value())?;
    row.set_item("bar", status.committed_bar)?;
    row.set_item("rows", PyTuple::new(py, mark.rows.iter().map(lot))?)?;
    row.set_item("total_net_pnl", mark.total_net_pnl)?;
    row.set_item("account_pnl", mark.account_pnl)?;
    row.set_item(
        "capacity_totals",
        PyTuple::new(py, state.capacity_totals())?,
    )?;
    row.set_item(
        "closed_groups",
        if details {
            PyTuple::new(py, state.closed_groups())?
        } else {
            PyTuple::empty(py)
        },
    )?;
    row.set_item(
        "policies",
        PyTuple::new(
            py,
            state.active_policies().iter().map(|c| {
                (
                    c.owner,
                    c.symbol,
                    c.policy.take_profit_pct,
                    c.policy.stop_loss_pct,
                    c.policy.adopt_inventory,
                    c.policy.allow_reversal,
                    c.policy.refill_after_partial_tp,
                    c.groups.clone(),
                    c.entered,
                    c.closing,
                    c.exclusive_symbol,
                    c.sign,
                )
            }),
        )?,
    )?;
    row.set_item(
        "working_flags",
        PyTuple::new(py, owner.inner.owned_working_flags_v1())?,
    )?;
    row.set_item(
        "fills",
        if details {
            PyTuple::new(
                py,
                state.book.fills.iter().map(|f| {
                    (
                        f.bar,
                        f.order_id,
                        f.owner,
                        f.symbol,
                        f.quantity,
                        f.price,
                        f.fee,
                        f.allocations
                            .iter()
                            .map(|a| (a.owner, a.quantity, a.gross))
                            .collect::<Vec<_>>(),
                    )
                }),
            )?
        } else {
            PyTuple::empty(py)
        },
    )?;
    row.set_item(
        "marks",
        if details {
            PyTuple::new(
                py,
                state.book.marks.iter().map(|m| {
                    (
                        m.bar,
                        m.rows.iter().map(lot).collect::<Vec<_>>(),
                        m.total_net_pnl,
                        m.account_pnl,
                    )
                }),
            )?
        } else {
            PyTuple::empty(py)
        },
    )?;
    let target_start = if details {
        0
    } else {
        state.targets.partition_point(|t| t.bar < mark.bar)
    };
    row.set_item(
        "targets",
        PyTuple::new(
            py,
            state.targets[target_start..].iter().map(|t| {
                (
                    t.source_index,
                    t.bar,
                    t.owner,
                    t.symbol,
                    t.desired_units,
                    t.valuation_price,
                    t.account_equity,
                    t.actual_owner_units,
                )
            }),
        )?,
    )?;
    Ok(row.unbind())
}
