//! Cold ingress/SoA adaptation for the native account's opt-in observations.
use numpy::{PyArray1, PyArrayMethods};
use pyo3::{exceptions::PyValueError, prelude::*, types::PyBool};
use quantbt_engine::account::native_currency::*;

pub(crate) fn lower(
    request: &Bound<'_, PyAny>,
    horizon: i64,
) -> PyResult<Option<FinancialObservationPlan>> {
    if !request.hasattr("observation_plan")? {
        return Ok(None);
    }
    let value = request.getattr("observation_plan")?;
    if value.is_none() {
        return Ok(None);
    }
    let integer = crate::financial_request::int_attr;
    let version = integer(&value, "schema_version")?;
    if ![1, 2].contains(&version) {
        return Err(PyValueError::new_err(
            "unsupported financial observation schema",
        ));
    }
    let flag = value.getattr("capture_events")?;
    if !flag.is_instance_of::<PyBool>() {
        return Err(PyValueError::new_err("capture_events must be bool"));
    }
    let plan = FinancialObservationPlanV1 {
        opening_at: integer(&value, "opening_at")?,
        grid_times: crate::financial_request::ints(&value.getattr("grid_times")?)?,
        capture_events: flag.extract()?,
        maximum_snapshots: usize::try_from(integer(&value, "maximum_snapshots")?)
            .map_err(|_| PyValueError::new_err("invalid observation capacity"))?,
    };
    let plan = if version == 1 {
        FinancialObservationPlan::V1(plan)
    } else {
        FinancialObservationPlan::V2(FinancialObservationPlanV2 {
            plan,
            maximum_cells: usize::try_from(integer(&value, "maximum_cells")?)
                .map_err(|_| PyValueError::new_err("invalid observation cell budget"))?,
        })
    };
    plan.validate(horizon)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    Ok(Some(plan))
}

#[pyclass(frozen, module = "_quantbt_native")]
pub struct FinancialObservationOutputCore {
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub complete: bool,
    #[pyo3(get)]
    pub issues: Vec<Vec<String>>,
    clocks: Vec<i64>,
    identities: Vec<u64>,
    kinds: Vec<u8>,
    nav: Vec<f64>,
    valid: Vec<bool>,
    account_offsets: Vec<i64>,
    account_ids: Vec<u32>,
    account_nav: Vec<f64>,
    account_valid: Vec<bool>,
    wallet_offsets: Vec<i64>,
    wallet_keys: Vec<u32>,
    wallet_counts: Vec<i64>,
    position_offsets: Vec<i64>,
    position_keys: Vec<u32>,
    position_lots: Vec<i64>,
    position_basis: Vec<f64>,
    position_value: Vec<f64>,
    position_valid: Vec<bool>,
    flow_counts: Vec<u64>,
    price_offsets: Vec<i64>,
    price_keys: Vec<u32>,
    price_clocks: Vec<i64>,
    price_revisions: Vec<u64>,
    price_values: Vec<f64>,
}

impl FinancialObservationOutputCore {
    pub(crate) fn adapt(history: &FinancialObservationHistoryV1) -> Self {
        let mut out = Self {
            schema_version: 1,
            complete: history.complete,
            issues: vec![],
            clocks: vec![],
            identities: vec![],
            kinds: vec![],
            nav: vec![],
            valid: vec![],
            account_offsets: vec![0],
            account_ids: vec![],
            account_nav: vec![],
            account_valid: vec![],
            wallet_offsets: vec![0],
            wallet_keys: vec![],
            wallet_counts: vec![],
            position_offsets: vec![0],
            position_keys: vec![],
            position_lots: vec![],
            position_basis: vec![],
            position_value: vec![],
            position_valid: vec![],
            flow_counts: vec![],
            price_offsets: vec![0],
            price_keys: vec![],
            price_clocks: vec![],
            price_revisions: vec![],
            price_values: vec![],
        };
        for row in history.rows() {
            let c = row.clock;
            out.clocks
                .extend([c.sampled_at, c.economic_at, c.available_at, c.received_at]);
            out.identities
                .extend([c.event_id, c.source_id, c.source_sequence]);
            out.kinds.push(c.kind);
            out.nav.push(row.valuation.nav.unwrap_or(f64::NAN));
            out.valid.push(row.valuation.nav.is_some());
            out.issues.push(
                row.valuation
                    .issues
                    .iter()
                    .map(|issue| format!("{issue:?}"))
                    .collect(),
            );
            for (id, nav) in &row.valuation.accounts {
                out.account_ids.push(id.0);
                out.account_nav.push(nav.unwrap_or(f64::NAN));
                out.account_valid.push(nav.is_some());
            }
            out.account_offsets.push(out.account_ids.len() as i64);
            for (key, balance) in &row.balances {
                out.wallet_keys.extend([key.0.0, u32::from(key.1.0)]);
                out.wallet_counts.extend(balance.fields());
            }
            out.wallet_offsets.push((out.wallet_keys.len() / 2) as i64);
            let mut valuations = row.valuation.positions.iter().peekable();
            for (key, position) in &row.positions {
                out.position_keys.extend([key.0.0, key.1.0]);
                out.position_lots.push(position.lots);
                out.position_basis.push(position.average_entry);
                let value = if valuations.peek().is_some_and(|p| p.key == *key) {
                    valuations.next().and_then(|p| p.economic_value_native)
                } else {
                    None
                };
                out.position_value.push(value.unwrap_or(f64::NAN));
                out.position_valid.push(value.is_some());
            }
            out.position_offsets.push(out.position_lots.len() as i64);
            out.flow_counts.push(row.flow_count as u64);
            for (kind, id, price) in &row.prices {
                out.price_keys.extend([*kind, *id]);
                out.price_clocks.extend([
                    price.economic_at,
                    price.available_at,
                    price.maximum_age_ns,
                ]);
                out.price_revisions.push(price.revision);
                out.price_values.push(price.value);
            }
            out.price_offsets.push(out.price_values.len() as i64);
        }
        out
    }
}

macro_rules! getters {
    ($($name:ident: $ty:ty),* $(,)?) => {
        #[pymethods]
        impl FinancialObservationOutputCore {
            $(#[getter]
            fn $name<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<$ty>> {
                let result = PyArray1::from_vec(py, self.$name.clone());
                drop(result.readwrite().make_nonwriteable()); result
            })*
        }
    }
}
getters!(clocks:i64,identities:u64,kinds:u8,nav:f64,valid:bool,
    account_offsets:i64,account_ids:u32,account_nav:f64,account_valid:bool,
    wallet_offsets:i64,wallet_keys:u32,wallet_counts:i64,
    position_offsets:i64,position_keys:u32,position_lots:i64,position_basis:f64,
    position_value:f64,position_valid:bool,flow_counts:u64,
    price_offsets:i64,price_keys:u32,price_clocks:i64,price_revisions:u64,price_values:f64);
