//! Cold-path signal-WFO transport over the shared invocation capture storage.

use std::sync::Arc;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyModule};
use quantbt_batch::target_wfo_work::{
    MAX_TARGET_WFO_WORK_ROWS, SIGNAL_WFO_WORK_SCHEMA_V1, TargetWfoWorkCaptureV1,
    TargetWfoWorkSnapshotV1,
};

#[pyclass(name = "NativeSignalWfoWorkCaptureV1", module = "_quantbt_native")]
pub(crate) struct NativeSignalWfoWorkCaptureCore {
    pub(crate) inner: TargetWfoWorkCaptureV1,
}

#[pymethods]
impl NativeSignalWfoWorkCaptureCore {
    #[new]
    #[pyo3(signature = (max_rows=MAX_TARGET_WFO_WORK_ROWS))]
    fn new(max_rows: usize) -> PyResult<Self> {
        Ok(Self {
            inner: TargetWfoWorkCaptureV1::new(max_rows).map_err(PyValueError::new_err)?,
        })
    }

    #[getter]
    fn max_rows(&self) -> usize {
        self.inner.max_rows()
    }

    fn snapshot(&self) -> PyResult<NativeSignalWfoWorkSnapshotCore> {
        Ok(NativeSignalWfoWorkSnapshotCore {
            inner: self.inner.snapshot().map_err(PyValueError::new_err)?,
        })
    }
}

#[pyclass(
    frozen,
    from_py_object,
    name = "NativeSignalWfoWorkSnapshotV1",
    module = "_quantbt_native"
)]
#[derive(Clone)]
pub(crate) struct NativeSignalWfoWorkSnapshotCore {
    pub(crate) inner: Arc<TargetWfoWorkSnapshotV1>,
}

#[pymethods]
impl NativeSignalWfoWorkSnapshotCore {
    #[getter]
    fn call_id(&self) -> u64 {
        self.inner.call_id
    }

    fn as_dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        super::target_wfo_work::snapshot_dict(py, &self.inner, SIGNAL_WFO_WORK_SCHEMA_V1)
    }
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<NativeSignalWfoWorkCaptureCore>()?;
    module.add_class::<NativeSignalWfoWorkSnapshotCore>()?;
    module.add("SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION", 1_u16)?;
    Ok(())
}
