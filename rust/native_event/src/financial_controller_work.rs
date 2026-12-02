//! Additive frozen raw controller observations; never a V1 scored-bar override.
use pyo3::prelude::*;
use quantbt_engine::account::carry::BarControllerWorkSnapshotV1;

#[derive(Clone)]
#[pyclass(frozen, from_py_object, module = "_quantbt_native")]
pub(crate) struct FinancialBarControllerWorkCoreV1 {
    inner: BarControllerWorkSnapshotV1,
}

impl FinancialBarControllerWorkCoreV1 {
    pub(crate) fn new(inner: BarControllerWorkSnapshotV1) -> Self {
        Self { inner }
    }
}

#[pymethods]
impl FinancialBarControllerWorkCoreV1 {
    #[getter]
    fn schema_version(&self) -> u32 {
        self.inner.schema_version
    }
    #[getter]
    fn unit(&self) -> &'static str {
        self.inner.unit
    }
    #[getter]
    fn account_owner(&self) -> u64 {
        self.inner.account_owner
    }
    #[getter]
    fn account_generation(&self) -> u64 {
        self.inner.account_generation
    }
    #[getter]
    fn request_declares_controller(&self) -> bool {
        self.inner.request_declares_controller
    }
    #[getter]
    fn configured(&self) -> bool {
        self.inner.configured
    }
    #[getter]
    fn controller_state_present(&self) -> bool {
        self.inner.controller_state_present
    }
    #[getter]
    fn policy_id(&self) -> Option<u64> {
        self.inner.policy_id
    }
    #[getter]
    fn policy_account(&self) -> Option<u32> {
        self.inner.policy_account
    }
    #[getter]
    fn symbol(&self) -> Option<u32> {
        self.inner.symbol
    }
    #[getter]
    fn instrument(&self) -> Option<u32> {
        self.inner.instrument
    }
    #[getter]
    fn open_dispatch_attempts(&self) -> Option<u64> {
        self.inner.open_dispatch_attempts
    }
    #[getter]
    fn range_dispatch_attempts(&self) -> Option<u64> {
        self.inner.range_dispatch_attempts
    }
    #[getter]
    fn opened_bar_phases(&self) -> Option<u64> {
        self.inner.opened_bar_phases
    }
    #[getter]
    fn started_range_phases(&self) -> Option<u64> {
        self.inner.started_range_phases
    }
    #[getter]
    fn completed_range_phases(&self) -> Option<u64> {
        self.inner.completed_range_phases
    }
    #[getter]
    fn duplicate_open_dispatches(&self) -> Option<u64> {
        self.inner.duplicate_open_dispatches
    }
    #[getter]
    fn duplicate_range_dispatches(&self) -> Option<u64> {
        self.inner.duplicate_range_dispatches
    }
    #[getter]
    fn last_open_bar_id(&self) -> Option<u64> {
        self.inner.last_open_bar_id
    }
    #[getter]
    fn last_range_bar_id(&self) -> Option<u64> {
        self.inner.last_range_bar_id
    }
    #[getter]
    fn last_completed_bar_id(&self) -> Option<u64> {
        self.inner.last_completed_bar_id
    }
    #[getter]
    fn failed_event(&self) -> Option<u64> {
        self.inner.failed_event
    }
    #[getter]
    fn uncertain_event(&self) -> Option<u64> {
        self.inner.uncertain_event
    }
    #[getter]
    fn capture_complete(&self) -> bool {
        self.inner.capture_complete
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use quantbt_engine::account::carry::{CONTROLLER_WORK_SCHEMA_V1, CONTROLLER_WORK_UNIT_V1};

    fn snapshot() -> BarControllerWorkSnapshotV1 {
        BarControllerWorkSnapshotV1 {
            schema_version: CONTROLLER_WORK_SCHEMA_V1,
            unit: CONTROLLER_WORK_UNIT_V1,
            account_owner: 1,
            account_generation: 4,
            request_declares_controller: true,
            configured: true,
            controller_state_present: true,
            policy_id: Some(7),
            policy_account: Some(0),
            symbol: Some(2),
            instrument: Some(0),
            open_dispatch_attempts: Some(2),
            range_dispatch_attempts: Some(1),
            opened_bar_phases: Some(1),
            started_range_phases: Some(1),
            completed_range_phases: Some(1),
            duplicate_open_dispatches: Some(1),
            duplicate_range_dispatches: Some(0),
            last_open_bar_id: Some(0),
            last_range_bar_id: Some(0),
            last_completed_bar_id: Some(0),
            failed_event: None,
            uncertain_event: None,
            capture_complete: true,
        }
    }

    #[test]
    fn controller_snapshot_is_frozen_detached_and_preserves_known_failed_prefix() {
        Python::initialize();
        Python::attach(|py| {
            let mut value = snapshot();
            let saved = Py::new(py, FinancialBarControllerWorkCoreV1::new(value)).unwrap();
            assert!(
                saved
                    .bind(py)
                    .setattr("completed_range_phases", 999)
                    .is_err()
            );
            value.completed_range_phases = Some(2);
            assert_eq!(value.completed_range_phases, Some(2));
            assert_eq!(
                saved
                    .bind(py)
                    .getattr("completed_range_phases")
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                1
            );
            let mut failed = snapshot();
            failed.failed_event = Some(0);
            let failed = FinancialBarControllerWorkCoreV1::new(failed);
            assert_eq!(failed.failed_event(), Some(0));
            assert_eq!(failed.completed_range_phases(), Some(1));
            assert!(failed.capture_complete());
            let mut uncertain = snapshot();
            uncertain.uncertain_event = Some(8);
            uncertain.capture_complete = false;
            let uncertain = FinancialBarControllerWorkCoreV1::new(uncertain);
            assert!(!uncertain.capture_complete());
            assert_eq!(uncertain.completed_range_phases(), Some(1));
        });
    }
}

// Q121 snapshot owned-extraction compatibility witnesses.
#[cfg(test)]
mod snapshot_owned_extraction_compatibility_tests {
    use super::*;
    use pyo3::exceptions::PyTypeError;
    use pyo3::types::PyDict;
    use quantbt_engine::account::carry::{
        CONTROLLER_WORK_SCHEMA_V1, CONTROLLER_WORK_UNIT_V1, FinancialWorkSnapshotV1,
        SubmittedCommandWorkV1,
    };

    #[test]
    fn controller_snapshot_clone_compatibility() {
        Python::initialize();
        Python::attach(|py| {
            let snapshot = BarControllerWorkSnapshotV1 {
                schema_version: CONTROLLER_WORK_SCHEMA_V1,
                unit: CONTROLLER_WORK_UNIT_V1,
                account_owner: 43,
                account_generation: 7,
                request_declares_controller: true,
                configured: true,
                controller_state_present: true,
                policy_id: Some(41),
                policy_account: Some(3),
                symbol: Some(5),
                instrument: Some(8),
                open_dispatch_attempts: Some(9),
                range_dispatch_attempts: Some(6),
                opened_bar_phases: Some(8),
                started_range_phases: Some(5),
                completed_range_phases: Some(4),
                duplicate_open_dispatches: Some(1),
                duplicate_range_dispatches: Some(1),
                last_open_bar_id: Some(17),
                last_range_bar_id: Some(16),
                last_completed_bar_id: Some(15),
                failed_event: Some(23),
                uncertain_event: None,
                capture_complete: true,
            };
            let fixtures = [
                snapshot,
                BarControllerWorkSnapshotV1 {
                    account_generation: 8,
                    open_dispatch_attempts: None,
                    completed_range_phases: None,
                    last_completed_bar_id: None,
                    failed_event: None,
                    uncertain_event: Some(31),
                    capture_complete: false,
                    ..snapshot
                },
            ];
            for expected in fixtures {
                let saved = Py::new(py, FinancialBarControllerWorkCoreV1::new(expected)).unwrap();
                let object = saved.bind(py).as_any();
                let shared = object
                    .extract::<PyRef<'_, FinancialBarControllerWorkCoreV1>>()
                    .unwrap();
                let guard = object
                    .extract::<PyClassGuard<'_, FinancialBarControllerWorkCoreV1>>()
                    .unwrap();
                let mut extracted = object
                    .extract::<FinancialBarControllerWorkCoreV1>()
                    .unwrap();
                assert_eq!(extracted.inner, expected);
                assert_eq!(shared.inner, expected);
                assert_eq!(guard.inner, expected);

                extracted.inner.account_owner = 999;
                extracted.inner.policy_id = Some(997);
                extracted.inner.completed_range_phases = Some(991);
                extracted.inner.uncertain_event = Some(983);
                extracted.inner.capture_complete = !expected.capture_complete;
                assert_ne!(extracted.inner, expected);
                assert_eq!(shared.inner, expected);
                assert_eq!(guard.inner, expected);
                assert_eq!(
                    object
                        .getattr("account_owner")
                        .unwrap()
                        .extract::<u64>()
                        .unwrap(),
                    expected.account_owner
                );
                assert_eq!(
                    object
                        .getattr("account_generation")
                        .unwrap()
                        .extract::<u64>()
                        .unwrap(),
                    expected.account_generation
                );
                assert_eq!(
                    object
                        .getattr("policy_id")
                        .unwrap()
                        .extract::<Option<u64>>()
                        .unwrap(),
                    expected.policy_id
                );
                assert_eq!(
                    object
                        .getattr("completed_range_phases")
                        .unwrap()
                        .extract::<Option<u64>>()
                        .unwrap(),
                    expected.completed_range_phases
                );
                assert_eq!(
                    object
                        .getattr("failed_event")
                        .unwrap()
                        .extract::<Option<u64>>()
                        .unwrap(),
                    expected.failed_event
                );
                assert_eq!(
                    object
                        .getattr("uncertain_event")
                        .unwrap()
                        .extract::<Option<u64>>()
                        .unwrap(),
                    expected.uncertain_event
                );
                assert_eq!(
                    object
                        .getattr("capture_complete")
                        .unwrap()
                        .extract::<bool>()
                        .unwrap(),
                    expected.capture_complete
                );
            }

            let dictionary = PyDict::new(py);
            let other = Py::new(
                py,
                crate::financial_work::FinancialActualWorkCore::new(FinancialWorkSnapshotV1 {
                    schema_version: 1,
                    account_owner: 43,
                    account_generation: 7,
                    original_nonzero_fills: Some(13),
                    order_contract: true,
                    bar_controller_contract: false,
                    commands: SubmittedCommandWorkV1 {
                        callback: Some(5),
                        ..SubmittedCommandWorkV1::default()
                    },
                }),
            )
            .unwrap();
            for wrong in [dictionary.as_any(), other.bind(py).as_any()] {
                let error = wrong
                    .extract::<FinancialBarControllerWorkCoreV1>()
                    .map_err(PyErr::from)
                    .err()
                    .unwrap();
                assert!(error.is_instance_of::<PyTypeError>(py));
                let error = wrong
                    .extract::<PyRef<'_, FinancialBarControllerWorkCoreV1>>()
                    .map_err(PyErr::from)
                    .err()
                    .unwrap();
                assert!(error.is_instance_of::<PyTypeError>(py));
                let error = wrong
                    .extract::<PyClassGuard<'_, FinancialBarControllerWorkCoreV1>>()
                    .map_err(PyErr::from)
                    .err()
                    .unwrap();
                assert!(error.is_instance_of::<PyTypeError>(py));
            }
        });
    }
}
