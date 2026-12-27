//! Private same-bar feedback binding over the canonical FullSession kernel.

use numpy::{PyReadonlyArray1, PyReadonlyArray2, PyUntypedArrayMethods};
use pyo3::exceptions::{PyRuntimeError, PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict, PyType};
use quantbt_engine::{
    CODE_WIDTH, CallerStateV1, FullSession, FullStepResult, OUTPUT_EVENTS, OUTPUT_FILLS,
    SessionCheckpointV1, StepBuffers, VALUE_WIDTH,
};

use crate::NativeExecutionTemplateCore;
use crate::feedback_financial::{
    FinancialFeedbackOwner, SEALED_BATCH_FEEDBACK, SEQUENTIAL_FEEDBACK, delivery_policy,
};

#[cfg(test)]
mod work_tests;

#[pyclass(frozen, skip_from_py_object)]
pub(crate) struct NativeSessionCheckpointCore {
    inner: SessionCheckpointV1,
}

#[pymethods]
impl NativeSessionCheckpointCore {
    fn __reduce__(&self) -> PyResult<()> {
        Err(PyTypeError::new_err(
            "in-process session checkpoint is not a durable whole-run serializer",
        ))
    }
}

#[pyclass(frozen, get_all, skip_from_py_object)]
#[derive(Debug, PartialEq)]
pub(crate) struct FeedbackStepCore {
    equity: f64,
    positions: Vec<f64>,
    fee: f64,
    turnover: f64,
    funding: f64,
    initial_margin: f64,
    maintenance_margin: f64,
    liquidated: bool,
    liquidation_bar: i64,
    liquidation_reason: i64,
    fill_order_id: Vec<i64>,
    fill_symbol: Vec<i64>,
    fill_side: Vec<i64>,
    fill_order_type: Vec<i64>,
    fill_reason: Vec<i64>,
    fill_ambiguity: Vec<i64>,
    fill_qty: Vec<f64>,
    fill_price: Vec<f64>,
    fill_fee: Vec<f64>,
    event_kind: Vec<i64>,
    event_status: Vec<i64>,
    event_order_id: Vec<i64>,
    event_target_id: Vec<i64>,
    event_symbol: Vec<i64>,
    event_reject_code: Vec<i64>,
}

impl FeedbackStepCore {
    fn from_buffers(result: FullStepResult, positions: Vec<f64>, buffers: &StepBuffers) -> Self {
        Self {
            equity: result.equity,
            positions,
            fee: result.fee,
            turnover: result.turnover,
            funding: result.funding,
            initial_margin: result.initial_margin,
            maintenance_margin: result.maintenance_margin,
            liquidated: result.liquidated,
            liquidation_bar: result.liquidation_bar,
            liquidation_reason: result.liquidation_reason,
            fill_order_id: buffers.fills.order_id.clone(),
            fill_symbol: buffers.fills.symbol.clone(),
            fill_side: buffers.fills.side.clone(),
            fill_order_type: buffers.fills.order_type.clone(),
            fill_reason: buffers.fills.reason.clone(),
            fill_ambiguity: buffers.fills.ambiguity.clone(),
            fill_qty: buffers.fills.qty.clone(),
            fill_price: buffers.fills.price.clone(),
            fill_fee: buffers.fills.fee.clone(),
            event_kind: buffers.events.kind.clone(),
            event_status: buffers.events.status.clone(),
            event_order_id: buffers.events.order_id.clone(),
            event_target_id: buffers.events.target_id.clone(),
            event_symbol: buffers.events.symbol.clone(),
            event_reject_code: buffers.events.reject_code.clone(),
        }
    }
}

#[pyclass]
pub(crate) struct NativeFeedbackSessionCore {
    pub(super) session: Option<FeedbackOwner>,
    buffers: StepBuffers,
}

#[expect(
    clippy::large_enum_variant,
    reason = "Inline owners preserve the existing allocation path for both feedback session types."
)]
pub(super) enum FeedbackOwner {
    Legacy(FullSession),
    Financial(FinancialFeedbackOwner),
}

impl NativeFeedbackSessionCore {
    fn wrap(session: FullSession) -> Self {
        Self {
            session: Some(FeedbackOwner::Legacy(session)),
            buffers: StepBuffers::default(),
        }
    }

    fn open_mut(&mut self) -> PyResult<&mut FullSession> {
        match self.session.as_mut() {
            Some(FeedbackOwner::Legacy(session)) => Ok(session),
            Some(FeedbackOwner::Financial(_)) => Err(PyRuntimeError::new_err(
                "legacy bar transaction API is not a committed financial callback",
            )),
            None => Err(PyRuntimeError::new_err("feedback session is closed")),
        }
    }

    fn open_ref(&self) -> PyResult<&FullSession> {
        match self.session.as_ref() {
            Some(FeedbackOwner::Legacy(session)) => Ok(session),
            Some(FeedbackOwner::Financial(_)) => Err(PyRuntimeError::new_err(
                "legacy FullSession operation is unavailable for financial callbacks",
            )),
            None => Err(PyRuntimeError::new_err("feedback session is closed")),
        }
    }

    fn financial_mut(&mut self) -> PyResult<&mut FinancialFeedbackOwner> {
        match self.session.as_mut() {
            Some(FeedbackOwner::Financial(session)) => Ok(session),
            Some(FeedbackOwner::Legacy(_)) => Err(PyRuntimeError::new_err(
                "financial callback API requires financial_request",
            )),
            None => Err(PyRuntimeError::new_err("feedback session is closed")),
        }
    }

    fn physical_work_ref(&self) -> PyResult<&FullSession> {
        match self.session.as_ref() {
            Some(FeedbackOwner::Legacy(session)) => Ok(session),
            Some(FeedbackOwner::Financial(_)) => Err(PyRuntimeError::new_err(
                "legacy physical work is unavailable for financial callbacks; use financial_actual_work_snapshot",
            )),
            None => Err(PyRuntimeError::new_err("feedback session is closed")),
        }
    }

    fn execute_step(
        &mut self,
        codes: &[i64],
        values: &[f64],
        expiry: &[i64],
    ) -> Result<FeedbackStepCore, String> {
        if expiry.len().checked_mul(CODE_WIDTH) != Some(codes.len())
            || expiry.len().checked_mul(VALUE_WIDTH) != Some(values.len())
        {
            return Err("feedback command buffers do not match command count".to_owned());
        }
        let session = match self.session.as_mut() {
            Some(FeedbackOwner::Legacy(session)) => session,
            Some(FeedbackOwner::Financial(_)) => {
                return Err("financial fills cannot enter tentative bar retry".to_owned());
            }
            None => return Err("feedback session is closed".to_owned()),
        };
        let bar = session
            .active_bar_transaction()
            .ok_or_else(|| "begin a bar transaction before step".to_owned())?;
        if session.next_bar() != bar {
            session.retry_bar_transaction()?;
        }
        self.buffers.clear();
        // P0 is the initial account snapshot, just as in the static tape runner.
        let (codes, values, expiry) = if bar == 0 {
            (&[][..], &[][..], &[][..])
        } else {
            (codes, values, expiry)
        };
        let result = session.step_with_buffers(
            bar,
            codes,
            values,
            expiry,
            expiry.len(),
            OUTPUT_FILLS | OUTPUT_EVENTS,
            false,
            &mut self.buffers,
        );
        match result {
            Ok(result) => Ok(FeedbackStepCore::from_buffers(
                result,
                session.positions.clone(),
                &self.buffers,
            )),
            Err(error) => {
                session.retry_bar_transaction()?;
                self.buffers.clear();
                Err(error)
            }
        }
    }
}

#[pymethods]
impl NativeFeedbackSessionCore {
    #[classmethod]
    #[pyo3(signature=(request,before,imported_action_prefix=None,*,feedback_policy=None))]
    fn from_financial_stream_v2(
        _cls: &Bound<'_, PyType>,
        request: &Bound<'_, PyAny>,
        before: &Bound<'_, PyAny>,
        imported_action_prefix: Option<&Bound<'_, PyAny>>,
        feedback_policy: Option<&str>,
    ) -> PyResult<Self> {
        Ok(Self {
            session: Some(FeedbackOwner::Financial(
                FinancialFeedbackOwner::new_stream_v2(
                    request,
                    before,
                    imported_action_prefix,
                    delivery_policy(feedback_policy)?,
                )?,
            )),
            buffers: StepBuffers::default(),
        })
    }

    fn append_financial_inputs_v2<'py>(
        &mut self,
        py: Python<'py>,
        request: &Bound<'_, PyAny>,
        before: &Bound<'_, PyAny>,
        financial_clocks: &Bound<'_, PyAny>,
        expected_generation: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyDict>> {
        if !expected_generation.is_exact_instance_of::<pyo3::types::PyInt>() {
            return Err(PyValueError::new_err(
                "stream generation requires exact uint64",
            ));
        }
        self.financial_mut()?.append_stream_v2(
            py,
            request,
            before,
            financial_clocks,
            expected_generation.extract()?,
        )
    }
    fn financial_stream_metadata_v2<'py>(
        &mut self,
        py: Python<'py>,
    ) -> PyResult<Bound<'py, PyDict>> {
        self.financial_mut()?.stream_metadata_v2(py)
    }
    fn financial_stream_state_v2<'py>(&mut self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        self.financial_mut()?.stream_state_v2(py)
    }
    fn binance_ioc_receipt_sha256(
        &mut self,
        maintenance_event_id: u64,
    ) -> PyResult<Option<String>> {
        self.financial_mut()?
            .binance_ioc_receipt_sha256(maintenance_event_id)
    }
    fn financial_stream_admission_v2<'py>(
        &mut self,
        py: Python<'py>,
        generation: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyDict>> {
        if !generation.is_exact_instance_of::<pyo3::types::PyInt>() {
            return Err(PyValueError::new_err(
                "exact uint64 admission generation required",
            ));
        }
        self.financial_mut()?
            .stream_admission_v2(py, generation.extract()?)
    }
    fn finalize_financial_stream_v2(&mut self, py: Python<'_>) -> PyResult<()> {
        self.financial_mut()?.finalize_stream_v2(py)
    }
    fn durable_financial_stream_checkpoint_v2<'py>(
        &mut self,
        py: Python<'py>,
        caller_schema: String,
        caller_state: &[u8],
    ) -> PyResult<Bound<'py, PyBytes>> {
        let caller = CallerStateV1::new(caller_schema, caller_state.to_vec())
            .map_err(PyValueError::new_err)?;
        self.financial_mut()?.durable_stream_v2(py, caller)
    }
    fn restore_financial_stream_checkpoint_v2<'py>(
        &mut self,
        py: Python<'py>,
        checkpoint: &[u8],
        expected_sha256: &[u8],
        caller_schema: &str,
    ) -> PyResult<Bound<'py, PyBytes>> {
        self.financial_mut()?
            .restore_stream_v2(py, checkpoint, expected_sha256, caller_schema)
    }

    #[classmethod]
    #[pyo3(signature=(request,*,feedback_policy=None))]
    fn from_financial_request(
        _cls: &Bound<'_, PyType>,
        request: &Bound<'_, PyAny>,
        feedback_policy: Option<&str>,
    ) -> PyResult<Self> {
        Ok(Self {
            session: Some(FeedbackOwner::Financial(FinancialFeedbackOwner::new(
                request,
                delivery_policy(feedback_policy)?,
            )?)),
            buffers: StepBuffers::default(),
        })
    }

    #[staticmethod]
    fn financial_feedback_delivery_v1() -> (&'static str, &'static str) {
        (SEQUENTIAL_FEEDBACK, SEALED_BATCH_FEEDBACK)
    }

    fn advance_orders(
        &mut self,
        py: Python<'_>,
    ) -> PyResult<Option<crate::order_output::OrderDecisionCore>> {
        self.financial_mut()?.advance(py)
    }

    fn submit_orders(&mut self, py: Python<'_>, commands: &Bound<'_, PyAny>) -> PyResult<()> {
        self.financial_mut()?.submit(py, commands)
    }

    fn fail_order_callback(&mut self) -> PyResult<()> {
        self.financial_mut()?.fail_callback()
    }

    fn financial_result(
        &mut self,
        py: Python<'_>,
    ) -> PyResult<crate::financial_output::FinancialReplayOutputCore> {
        self.financial_mut()?.result(py)
    }

    fn financial_actual_work_snapshot(
        &self,
    ) -> PyResult<crate::financial_work::FinancialActualWorkCore> {
        match self.session.as_ref() {
            Some(FeedbackOwner::Financial(session)) => session.completed_actual_work_snapshot(),
            Some(FeedbackOwner::Legacy(_)) => Err(PyRuntimeError::new_err(
                "financial work requires financial_request",
            )),
            None => Err(PyRuntimeError::new_err("feedback session is closed")),
        }
    }

    fn begin_physical_work_capture(&mut self, request_fingerprint: &str) -> PyResult<()> {
        self.physical_work_ref()?;
        let fingerprint = crate::session_physical_work::fingerprint(request_fingerprint)?;
        self.open_mut()?
            .start_interactive_execution_work(fingerprint)
            .map_err(PyValueError::new_err)
    }

    fn physical_work_snapshot<'py>(&self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.physical_work_ref()?
            .interactive_execution_work_snapshot()
            .map(|value| crate::session_physical_work::payload(py, &value))
            .transpose()
    }

    fn finish_physical_work_capture<'py>(
        &mut self,
        py: Python<'py>,
        succeeded: bool,
    ) -> PyResult<Bound<'py, PyDict>> {
        self.physical_work_ref()?;
        let value = self
            .open_mut()?
            .finish_interactive_execution_work(succeeded)
            .map_err(PyValueError::new_err)?;
        crate::session_physical_work::payload(py, &value)
    }

    #[classmethod]
    fn from_template(
        _cls: &Bound<'_, PyType>,
        template: PyRef<'_, NativeExecutionTemplateCore>,
    ) -> PyResult<Self> {
        template
            .inner
            .fresh_session()
            .map(Self::wrap)
            .map_err(PyValueError::new_err)
    }

    fn begin(&mut self, bar: usize) -> PyResult<()> {
        self.open_mut()?
            .begin_bar_transaction(bar)
            .map_err(PyValueError::new_err)?;
        self.buffers.clear();
        Ok(())
    }

    fn step(
        &mut self,
        codes: PyReadonlyArray2<'_, i64>,
        values: PyReadonlyArray2<'_, f64>,
        expiry: PyReadonlyArray1<'_, i64>,
    ) -> PyResult<FeedbackStepCore> {
        self.open_mut()?;
        let code_shape = codes.shape();
        let value_shape = values.shape();
        if code_shape[1] != CODE_WIDTH
            || value_shape[1] != VALUE_WIDTH
            || value_shape[0] != code_shape[0]
            || expiry.len() != code_shape[0]
        {
            return Err(PyValueError::new_err(
                "feedback commands require codes (n, 16), values (n, 3), expiry (n,)",
            ));
        }
        self.execute_step(codes.as_slice()?, values.as_slice()?, expiry.as_slice()?)
            .map_err(PyValueError::new_err)
    }

    fn commit(&mut self) -> PyResult<()> {
        self.open_mut()?
            .commit_bar_transaction()
            .map_err(PyValueError::new_err)?;
        self.buffers.clear();
        Ok(())
    }

    fn abort(&mut self) -> PyResult<()> {
        self.open_mut()?
            .abort_bar_transaction()
            .map_err(PyValueError::new_err)?;
        self.buffers.clear();
        Ok(())
    }

    fn reset(&mut self) -> PyResult<()> {
        self.open_mut()?.reset();
        self.buffers.clear();
        Ok(())
    }

    fn close(&mut self) {
        self.session = None;
        self.buffers = StepBuffers::default();
    }

    fn checkpoint(
        &self,
        caller_schema: String,
        caller_state: &[u8],
    ) -> PyResult<NativeSessionCheckpointCore> {
        let caller = CallerStateV1::new(caller_schema, caller_state.to_vec())
            .map_err(PyValueError::new_err)?;
        let session = self.open_ref()?;
        session
            .checkpoint_session(caller)
            .map(|inner| NativeSessionCheckpointCore { inner })
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    fn durable_checkpoint_v1<'py>(
        &self,
        py: Python<'py>,
        caller_schema: String,
        caller_state: &[u8],
    ) -> PyResult<Bound<'py, PyBytes>> {
        let caller = CallerStateV1::new(caller_schema, caller_state.to_vec())
            .map_err(PyValueError::new_err)?;
        if let Some(FeedbackOwner::Financial(owner)) = &self.session {
            return owner.durable_checkpoint_v1(py, caller);
        }
        let checkpoint = self
            .open_ref()?
            .checkpoint_session(caller)
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        let bytes = checkpoint
            .durable_bytes()
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        Ok(PyBytes::new(py, &bytes))
    }

    fn restore_durable_checkpoint_v1<'py>(
        &mut self,
        py: Python<'py>,
        checkpoint: &[u8],
        caller_schema: &str,
    ) -> PyResult<Bound<'py, PyBytes>> {
        if let Some(FeedbackOwner::Financial(owner)) = &mut self.session {
            return owner.restore_durable_checkpoint_v1(py, checkpoint, caller_schema);
        }
        let caller = self
            .open_mut()?
            .restore_durable_session(checkpoint, caller_schema)
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        self.buffers.clear();
        Ok(PyBytes::new(py, caller.bytes()))
    }

    fn enable_financial_durable_checkpoints_v1(&mut self) -> PyResult<()> {
        self.financial_mut()?.enable_durable_checkpoints_v1()
    }
    fn pending_financial_decision_v1(
        &mut self,
    ) -> PyResult<Option<crate::order_output::OrderDecisionCore>> {
        self.financial_mut()?.pending_decision_v1()
    }
    fn received_nav_at_pending_decision_v1(
        &mut self,
        py: Python<'_>,
        expected_decision_id: &Bound<'_, PyAny>,
        expected_event_id: &Bound<'_, PyAny>,
    ) -> PyResult<Option<f64>> {
        if !expected_decision_id.is_exact_instance_of::<pyo3::types::PyInt>()
            || !expected_event_id.is_exact_instance_of::<pyo3::types::PyInt>()
        {
            return Err(PyValueError::new_err(
                "capital resource decision and event IDs require exact uint64",
            ));
        }
        self.financial_mut()?.received_nav_at_pending_decision(
            py,
            expected_decision_id.extract()?,
            expected_event_id.extract()?,
        )
    }
    fn capital_resources_at_pending_decision_v1<'py>(
        &mut self,
        py: Python<'py>,
        expected_decision_id: &Bound<'_, PyAny>,
        expected_event_id: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyDict>> {
        if !expected_decision_id.is_exact_instance_of::<pyo3::types::PyInt>()
            || !expected_event_id.is_exact_instance_of::<pyo3::types::PyInt>()
        {
            return Err(PyValueError::new_err(
                "capital resource decision and event IDs require exact uint64",
            ));
        }
        self.financial_mut()?.capital_resources_at_pending_decision(
            py,
            expected_decision_id.extract()?,
            expected_event_id.extract()?,
            false,
        )
    }

    fn capital_resources_at_pending_decision_v2<'py>(
        &mut self,
        py: Python<'py>,
        expected_decision_id: &Bound<'_, PyAny>,
        expected_event_id: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyDict>> {
        if !expected_decision_id.is_exact_instance_of::<pyo3::types::PyInt>()
            || !expected_event_id.is_exact_instance_of::<pyo3::types::PyInt>()
        {
            return Err(PyValueError::new_err(
                "capital resource decision and event IDs require exact uint64",
            ));
        }
        self.financial_mut()?.capital_resources_at_pending_decision(
            py,
            expected_decision_id.extract()?,
            expected_event_id.extract()?,
            true,
        )
    }

    fn financial_continuation_work_v1<'py>(
        &mut self,
        py: Python<'py>,
    ) -> PyResult<Bound<'py, PyDict>> {
        self.financial_mut()?.continuation_work_v1(py)
    }

    fn restore<'py>(
        &mut self,
        py: Python<'py>,
        checkpoint: PyRef<'_, NativeSessionCheckpointCore>,
        caller_schema: &str,
    ) -> PyResult<Bound<'py, PyBytes>> {
        let state = self
            .open_mut()?
            .restore_session(&checkpoint.inner, caller_schema)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        self.buffers.clear();
        Ok(PyBytes::new(py, state.bytes()))
    }

    fn runtime_status<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let session = self.open_ref()?;
        let status = session.runtime_status();
        let value = PyDict::new(py);
        value.set_item("schema", "quantbt.session_runtime_status.v1")?;
        value.set_item("epoch", status.epoch)?;
        value.set_item("committed_bar", status.committed_bar)?;
        value.set_item("next_bar", status.next_bar)?;
        value.set_item("pending_orders", status.pending_orders)?;
        value.set_item("tentative_bar", status.tentative_bar)?;
        value.set_item("uncertain_bar", status.uncertain_bar)?;
        value.set_item("ready", status.ready)?;
        value.set_item("equity", session.equity)?;
        value.set_item("positions", session.positions.clone())?;
        value.set_item("liquidated", session.liquidated)?;
        value.set_item("failure", status.failure.map(|error| error.to_string()))?;
        value.set_item(
            "checkpoint_scope",
            "in_process_full_session_plus_explicit_caller_codec",
        )?;
        Ok(value)
    }

    #[getter]
    fn next_bar(&self) -> PyResult<usize> {
        self.open_ref().map(FullSession::next_bar)
    }
}
