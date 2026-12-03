//! Additive typed UTC request boundary; FullSession remains financial authority.

use std::sync::Arc;

use numpy::{PyReadonlyArray1, PyReadonlyArray2, PyUntypedArrayMethods};
use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyType};
use quantbt_domain::ChronologicalCommandTapeV1;
use quantbt_domain::generated_chronology_contracts::CHRONOLOGY_BUNDLE_FINGERPRINT;
use quantbt_engine::{ChronologicalOHLCV1, OutputRequirementsV1, StaticOutputProfile};
use quantbt_execution::chronological::NativeChronologicalTemplateV2;
use quantbt_execution::chronological_request::{
    NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2, NativeChronologicalRequestV2,
    NativeChronologicalResultV2, NativeChronologicalRunnerV2, NativePublicEventScorePlanV1,
};

use crate::chronological_output::NativeChronologicalOutputCore;
use crate::{FullPreparedMarketCore, execution, full};

fn public_score_days(py: Python<'_>, value: Option<Py<PyAny>>) -> PyResult<Option<i64>> {
    match value {
        None => Ok(None),
        Some(value) if value.bind(py).is_none() => Ok(None),
        Some(value) => {
            if value.bind(py).is_instance_of::<PyBool>() {
                return Err(PyValueError::new_err(
                    "public_score_trading_days must be a positive nonboolean i64",
                ));
            }
            let days = value.extract::<i64>(py)?;
            if days <= 0 {
                return Err(PyValueError::new_err(
                    "public_score_trading_days must be positive",
                ));
            }
            Ok(Some(days))
        }
    }
}

#[pyfunction]
pub(crate) fn chronological_request_descriptor_v2(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let output = PyDict::new(py);
    output.set_item(
        "schema",
        "quantbt.native_event.chronological_request_descriptor.v2",
    )?;
    output.set_item("request_schema", NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2)?;
    output.set_item("output_schema", crate::chronological_output::OUTPUT_SCHEMA)?;
    output.set_item("bundle_fingerprint", CHRONOLOGY_BUNDLE_FINGERPRINT)?;
    output.set_item("expiry_unit", "UTC_nanoseconds_i64_with_presence_mask")?;
    output.set_item("workloads", ("static_command_tape",))?;
    output.set_item("account_authority", "FullSession")?;
    output.set_item("legacy_registry_unchanged", true)?;
    output.set_item(
        "public_score_schema",
        quantbt_engine::public_event_score::PUBLIC_EVENT_SCORE_SCHEMA_V1,
    )?;
    output.set_item("public_score_default", "disabled")?;
    Ok(output)
}

#[pyclass]
pub(crate) struct NativeChronologicalTemplateCoreV2 {
    inner: Arc<NativeChronologicalTemplateV2>,
    public_score_plan: Option<NativePublicEventScorePlanV1>,
}

#[pymethods]
impl NativeChronologicalTemplateCoreV2 {
    #[classmethod]
    #[pyo3(signature=(prepared,opening_ns,path,minimum_notionals,contract_sizes,leverages,fee_rates,initial_capital,maintenance_ratio,slippage_rate,use_funding,bundle_fingerprint,*,public_score_trading_days=None))]
    #[allow(clippy::too_many_arguments)]
    fn from_prepared(
        _cls: &Bound<'_, PyType>,
        py: Python<'_>,
        prepared: Py<FullPreparedMarketCore>,
        opening_ns: PyReadonlyArray1<'_, i64>,
        path: &str,
        minimum_notionals: PyReadonlyArray1<'_, f64>,
        contract_sizes: PyReadonlyArray1<'_, f64>,
        leverages: PyReadonlyArray1<'_, f64>,
        fee_rates: PyReadonlyArray1<'_, f64>,
        initial_capital: f64,
        maintenance_ratio: f64,
        slippage_rate: f64,
        use_funding: bool,
        bundle_fingerprint: &str,
        public_score_trading_days: Option<Py<PyAny>>,
    ) -> PyResult<Self> {
        let public_score_trading_days = public_score_days(py, public_score_trading_days)?;
        let path = crate::session_chronology::configuration_path(path, bundle_fingerprint)?;
        let instruments = execution::InstrumentTableV1::sequential(
            contract_sizes.as_slice()?.to_vec(),
            leverages.as_slice()?.to_vec(),
            fee_rates.as_slice()?.to_vec(),
        )
        .map_err(PyValueError::new_err)?;
        let account = execution::AccountModelV1::new(
            initial_capital,
            maintenance_ratio,
            slippage_rate,
            use_funding,
        )
        .map_err(PyValueError::new_err)?;
        let inner = NativeChronologicalTemplateV2::new(
            Arc::clone(&prepared.borrow(py).inner),
            instruments,
            account,
            ChronologicalOHLCV1::new(opening_ns.as_slice()?.to_vec(), path),
            minimum_notionals.as_slice()?.to_vec(),
        )
        .map_err(PyValueError::new_err)?;
        let public_score_plan = public_score_trading_days
            .map(|days| NativePublicEventScorePlanV1::new(&inner, days))
            .transpose()
            .map_err(PyValueError::new_err)?;
        Ok(Self {
            inner: Arc::new(inner),
            public_score_plan,
        })
    }

    fn window(&self, start: usize, end: usize) -> PyResult<Self> {
        let inner = self
            .inner
            .window(start, end)
            .map_err(PyValueError::new_err)?;
        let public_score_plan = self
            .public_score_plan
            .as_ref()
            .map(|plan| NativePublicEventScorePlanV1::new(&inner, plan.policy().trading_days()))
            .transpose()
            .map_err(PyValueError::new_err)?;
        Ok(Self {
            inner: Arc::new(inner),
            public_score_plan,
        })
    }
    #[getter]
    fn bars(&self) -> usize {
        self.inner.bar_count()
    }
    #[getter]
    fn symbols(&self) -> usize {
        self.inner.instruments().len()
    }
    #[getter]
    fn fingerprint(&self) -> String {
        self.inner.fingerprint_hex()
    }
    #[getter]
    fn policy_fingerprint(&self) -> String {
        self.inner
            .policy_fingerprint()
            .iter()
            .map(|value| format!("{value:02x}"))
            .collect()
    }

    #[getter]
    fn public_score_fingerprint(&self) -> Option<String> {
        self.public_score_plan
            .as_ref()
            .map(NativePublicEventScorePlanV1::fingerprint_hex)
    }

    #[getter]
    fn public_score_policy(&self, py: Python<'_>) -> PyResult<Option<Py<PyDict>>> {
        self.public_score_plan
            .as_ref()
            .map(|plan| {
                crate::chronological_public_score::encode_policy(
                    py,
                    plan.policy(),
                    &plan.fingerprint_hex(),
                )
                .map(Bound::unbind)
            })
            .transpose()
    }
}

#[allow(clippy::too_many_arguments)]
fn decode_tape(
    bars: usize,
    symbols: usize,
    ptr: &[i64],
    codes: &[i64],
    code_shape: &[usize],
    values: &[f64],
    value_shape: &[usize],
    expiry_ns: &[i64],
    expiry_present: &[bool],
) -> Result<ChronologicalCommandTapeV1, String> {
    if code_shape.len() != 2
        || value_shape.len() != 2
        || code_shape[1] != full::CODE_WIDTH
        || value_shape[1] != full::VALUE_WIDTH
        || code_shape[0] != value_shape[0]
        || code_shape[0].checked_mul(full::CODE_WIDTH) != Some(codes.len())
        || value_shape[0].checked_mul(full::VALUE_WIDTH) != Some(values.len())
        || code_shape[0] != expiry_ns.len()
        || expiry_ns.len() != expiry_present.len()
    {
        return Err("chronological request matrix/expiry shapes disagree".to_owned());
    }
    if codes
        .as_chunks::<{ full::CODE_WIDTH }>()
        .0
        .iter()
        .any(|row| u32::try_from(row[12]).is_err())
    {
        return Err("chronological source command index must fit u32 without coercion".to_owned());
    }
    // Translate shapes through the shared ingress with *no* legacy expiry.
    // Exact clocks and their absence travel separately, never as V5 bar units.
    let shapes = crate::translate_full_command_tape(
        bars,
        symbols,
        ptr,
        codes,
        code_shape,
        values,
        value_shape,
        &vec![-1; expiry_ns.len()],
    )?;
    let commands = (0..shapes.bars())
        .flat_map(|bar| shapes.commands_at(bar).iter().copied())
        .collect();
    let expiry = expiry_ns
        .iter()
        .zip(expiry_present)
        .map(|(&value, &present)| present.then_some(value))
        .collect();
    ChronologicalCommandTapeV1::new(shapes.offsets().to_vec(), commands, expiry)
        .map_err(|error| error.to_string())
}

#[pyclass]
pub(crate) struct NativeChronologicalRequestCoreV2 {
    inner: Arc<NativeChronologicalRequestV2>,
}

#[pymethods]
impl NativeChronologicalRequestCoreV2 {
    fn with_cancel_creator_scopes_v1(
        &self,
        command_indices: PyReadonlyArray1<'_, i64>,
        offsets: PyReadonlyArray1<'_, i64>,
        creator_indices: PyReadonlyArray1<'_, i64>,
    ) -> PyResult<Self> {
        let scopes = crate::cancel_creator_scope::decode(
            Some(command_indices),
            Some(offsets),
            Some(creator_indices),
        )?
        .expect("explicit scoped request");
        Ok(Self {
            inner: Arc::new(
                self.inner
                    .as_ref()
                    .clone()
                    .with_cancel_creator_scopes(scopes)
                    .map_err(PyValueError::new_err)?,
            ),
        })
    }

    #[getter]
    fn cancel_creator_scope_schema(&self) -> Option<&'static str> {
        self.inner
            .tape()
            .cancel_scopes()
            .map(|_| quantbt_domain::cancel_creator_scope::CANCEL_CREATOR_SCOPE_SCHEMA_V1)
    }

    #[classmethod]
    #[pyo3(signature=(template,command_ptr,command_codes,command_values,expiry_ns,expiry_present,*,output_profile=0,detail_row_limit=None,cancel_scope_command_indices=None,cancel_scope_offsets=None,cancel_scope_creator_indices=None))]
    #[allow(clippy::too_many_arguments)]
    fn from_template_command_tape(
        _cls: &Bound<'_, PyType>,
        template: PyRef<'_, NativeChronologicalTemplateCoreV2>,
        command_ptr: PyReadonlyArray1<'_, i64>,
        command_codes: PyReadonlyArray2<'_, i64>,
        command_values: PyReadonlyArray2<'_, f64>,
        expiry_ns: PyReadonlyArray1<'_, i64>,
        expiry_present: PyReadonlyArray1<'_, bool>,
        output_profile: u8,
        detail_row_limit: Option<usize>,
        cancel_scope_command_indices: Option<PyReadonlyArray1<'_, i64>>,
        cancel_scope_offsets: Option<PyReadonlyArray1<'_, i64>>,
        cancel_scope_creator_indices: Option<PyReadonlyArray1<'_, i64>>,
    ) -> PyResult<Self> {
        let profile = match output_profile {
            0 => StaticOutputProfile::Score,
            1 => StaticOutputProfile::Compact,
            2 => StaticOutputProfile::Audit,
            _ => {
                return Err(PyValueError::new_err(
                    "chronological output profile must be 0, 1 or 2",
                ));
            }
        };
        let requirements = match detail_row_limit {
            Some(limit) if profile == StaticOutputProfile::Audit => {
                OutputRequirementsV1::audit_with_detail_limit(limit)
            }
            Some(_) => {
                return Err(PyValueError::new_err(
                    "chronological detail limit requires audit profile",
                ));
            }
            None => OutputRequirementsV1::resolve(profile),
        };
        let mut tape = decode_tape(
            template.inner.bar_count(),
            template.inner.instruments().len(),
            command_ptr.as_slice()?,
            command_codes.as_slice()?,
            command_codes.shape(),
            command_values.as_slice()?,
            command_values.shape(),
            expiry_ns.as_slice()?,
            expiry_present.as_slice()?,
        )
        .map_err(PyValueError::new_err)?;
        if let Some(scopes) = crate::cancel_creator_scope::decode(
            cancel_scope_command_indices,
            cancel_scope_offsets,
            cancel_scope_creator_indices,
        )? {
            tape = tape
                .with_cancel_scopes(scopes)
                .map_err(|error| PyValueError::new_err(error.to_string()))?;
        }
        let mut inner =
            NativeChronologicalRequestV2::new(Arc::clone(&template.inner), tape, requirements)
                .map_err(PyValueError::new_err)?;
        if let Some(plan) = &template.public_score_plan {
            inner = inner
                .with_public_event_score_plan(plan.clone())
                .map_err(PyValueError::new_err)?;
        }
        Ok(Self {
            inner: Arc::new(inner),
        })
    }
    #[getter]
    fn fingerprint(&self) -> String {
        self.inner.fingerprint_hex()
    }

    #[getter]
    fn public_score_fingerprint(&self) -> Option<String> {
        self.inner
            .public_event_score_plan()
            .map(NativePublicEventScorePlanV1::fingerprint_hex)
    }

    #[getter]
    fn public_score_policy(&self, py: Python<'_>) -> PyResult<Option<Py<PyDict>>> {
        self.inner
            .public_event_score_plan()
            .map(|plan| {
                crate::chronological_public_score::encode_policy(
                    py,
                    plan.policy(),
                    &plan.fingerprint_hex(),
                )
                .map(Bound::unbind)
            })
            .transpose()
    }
    fn new_runner(&self) -> PyResult<NativeChronologicalRunnerCoreV2> {
        Ok(NativeChronologicalRunnerCoreV2 {
            request: Arc::clone(&self.inner),
            runner: Some(self.inner.new_runner().map_err(PyValueError::new_err)?),
            last_completed: None,
            attempts: 0,
            completed: 0,
            resets: 0,
            closed: false,
        })
    }
}

#[pyclass(unsendable)]
pub(crate) struct NativeChronologicalRunnerCoreV2 {
    request: Arc<NativeChronologicalRequestV2>,
    runner: Option<NativeChronologicalRunnerV2>,
    last_completed: Option<(u64, Arc<NativeChronologicalResultV2>)>,
    attempts: u64,
    completed: u64,
    resets: u64,
    closed: bool,
}

#[pymethods]
impl NativeChronologicalRunnerCoreV2 {
    fn execute_typed(&mut self, py: Python<'_>) -> PyResult<Py<NativeChronologicalOutputCore>> {
        if self.closed {
            return Err(PyRuntimeError::new_err("chronological runner is closed"));
        }
        let next = self
            .attempts
            .checked_add(1)
            .ok_or_else(|| PyRuntimeError::new_err("chronological attempt counter overflow"))?;
        let next_completed = self
            .completed
            .checked_add(1)
            .ok_or_else(|| PyRuntimeError::new_err("chronological completion counter overflow"))?;
        let mut runner = self
            .runner
            .take()
            .ok_or_else(|| PyRuntimeError::new_err("chronological runner unavailable"))?;
        self.attempts = next;
        let request = Arc::clone(&self.request);
        let (runner, result) = py.detach(move || {
            let result = runner.execute(&request);
            (runner, result)
        });
        self.runner = Some(runner);
        let result = Arc::new(result.map_err(PyValueError::new_err)?);
        self.completed = next_completed;
        self.last_completed = Some((next, Arc::clone(&result)));
        Py::new(py, NativeChronologicalOutputCore::new(result))
    }

    /// Last successful Rust output, including after a Python adaptation error.
    /// It is not a claim that a later failed attempt completed.
    #[getter]
    fn last_completed_output(
        &self,
        py: Python<'_>,
    ) -> PyResult<Option<Py<NativeChronologicalOutputCore>>> {
        self.last_completed
            .as_ref()
            .map(|(_, result)| Py::new(py, NativeChronologicalOutputCore::new(Arc::clone(result))))
            .transpose()
    }
    fn reset(&mut self) -> PyResult<()> {
        if self.closed {
            return Err(PyRuntimeError::new_err("chronological runner is closed"));
        }
        let resets = self
            .resets
            .checked_add(1)
            .ok_or_else(|| PyRuntimeError::new_err("chronological reset counter overflow"))?;
        self.runner
            .as_mut()
            .ok_or_else(|| PyRuntimeError::new_err("chronological runner unavailable"))?
            .reset_account_and_orders();
        self.resets = resets;
        Ok(())
    }
    fn close(&mut self) {
        self.runner = None;
        self.closed = true;
    }
    fn diagnostics(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let result = PyDict::new(py);
        result.set_item("execution_attempts", self.attempts)?;
        result.set_item("completed_executions", self.completed)?;
        result.set_item("reset_count", self.resets)?;
        result.set_item(
            "last_completed_attempt",
            self.last_completed.as_ref().map(|row| row.0),
        )?;
        result.set_item("closed", self.closed)?;
        Ok(result.unbind())
    }
}

#[cfg(test)]
#[path = "chronological_public_score_request_tests.rs"]
mod public_score_tests;

#[cfg(test)]
mod tests {
    use super::*;
    fn command() -> ([i64; 16], [f64; 3]) {
        (
            [0, 0, 1, 1, 3, 0, 1, -1, -1, -1, -1, 0, 7, -1, -1, -1],
            [1.0, 95.0, 0.0],
        )
    }
    #[test]
    fn exact_expiry_and_mask_do_not_pass_through_legacy_bar_translation() {
        let (code, values) = command();
        for expiry in [i64::MIN, -1, 0, 9_007_199_254_740_993, i64::MAX] {
            let tape = decode_tape(
                2,
                1,
                &[0, 0, 1],
                &code,
                &[1, 16],
                &values,
                &[1, 3],
                &[expiry],
                &[true],
            )
            .unwrap();
            assert_eq!(tape.expiry_ns(), &[Some(expiry)]);
            assert_eq!(tape.commands_at(1)[0].expire_bar, None);
            assert_eq!(tape.commands_at(1)[0].command_index, 7);
            let absent = decode_tape(
                2,
                1,
                &[0, 0, 1],
                &code,
                &[1, 16],
                &values,
                &[1, 3],
                &[expiry],
                &[false],
            )
            .unwrap();
            assert_eq!(absent.expiry_ns(), &[None]);
        }
    }
    #[test]
    fn command_index_rejects_legacy_clamping_and_unsigned_overflow() {
        let (mut code, values) = command();
        for index in [-1, i64::from(u32::MAX) + 1, i64::MAX] {
            code[12] = index;
            assert!(
                decode_tape(
                    2,
                    1,
                    &[0, 0, 1],
                    &code,
                    &[1, 16],
                    &values,
                    &[1, 3],
                    &[20],
                    &[true]
                )
                .unwrap_err()
                .contains("without coercion")
            );
        }
    }
    #[test]
    fn malformed_width_lengths_masks_and_offsets_are_structural_errors() {
        let (code, values) = command();
        for (cs, vs) in [
            (vec![], vec![1, 3]),
            (vec![1, 16], vec![1, 2]),
            (vec![usize::MAX, 16], vec![usize::MAX, 3]),
            (vec![1, 15], vec![1, 3]),
        ] {
            assert!(
                decode_tape(2, 1, &[0, 0, 1], &code, &cs, &values, &vs, &[20], &[true]).is_err()
            );
        }
        assert!(
            decode_tape(
                2,
                1,
                &[0, 0, 1],
                &code,
                &[1, 16],
                &values,
                &[1, 3],
                &[20],
                &[]
            )
            .is_err()
        );
        assert!(
            decode_tape(
                2,
                1,
                &[0, 0, 2],
                &code,
                &[1, 16],
                &values,
                &[1, 3],
                &[20],
                &[true]
            )
            .is_err()
        );
    }
}
