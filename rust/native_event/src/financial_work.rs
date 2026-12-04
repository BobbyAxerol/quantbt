//! Frozen scalar owner observations. Reading cannot advance or value finance.
use pyo3::prelude::*;
use quantbt_engine::account::carry::FinancialWorkSnapshotV1;

pub(crate) fn observe_callback_tuple(
    previous: Option<u64>,
    commands: &Bound<'_, PyAny>,
) -> Option<u64> {
    use pyo3::types::PyTuple;
    if !commands.is_exact_instance_of::<PyTuple>() {
        return None;
    }
    let count = u64::try_from(commands.cast::<PyTuple>().ok()?.len()).ok()?;
    previous?.checked_add(count)
}

#[derive(Clone)]
#[pyclass(frozen, from_py_object, module = "_quantbt_native")]
pub(crate) struct FinancialActualWorkCore {
    inner: FinancialWorkSnapshotV1,
    typed_callback_submissions: Option<u64>,
    controller_work: Option<quantbt_engine::account::carry::BarControllerWorkSnapshotV1>,
}

impl FinancialActualWorkCore {
    pub(crate) fn new(inner: FinancialWorkSnapshotV1) -> Self {
        Self {
            typed_callback_submissions: inner.commands.callback,
            inner,
            controller_work: None,
        }
    }

    pub(crate) fn with_controller_work(
        mut self,
        work: Option<quantbt_engine::account::carry::BarControllerWorkSnapshotV1>,
    ) -> Self {
        self.controller_work = work;
        self
    }

    pub(crate) fn replace_callback_ingress(mut self, attempts: Option<u64>) -> Self {
        self.inner.commands.callback = match (attempts, self.typed_callback_submissions) {
            (Some(raw), Some(typed)) if raw >= typed => Some(raw),
            _ => None,
        };
        self
    }

    pub(crate) fn with_carry_commands(
        mut self,
        work: quantbt_engine::account::carry::SubmittedCommandWorkV1,
        order_contract: bool,
        bar_controller_contract: bool,
    ) -> Self {
        self.inner.commands = work;
        self.typed_callback_submissions = work.callback;
        self.inner.order_contract = order_contract;
        self.inner.bar_controller_contract = bar_controller_contract;
        self
    }
}

#[pymethods]
impl FinancialActualWorkCore {
    #[getter]
    fn bar_controller_work(
        &self,
    ) -> Option<crate::financial_controller_work::FinancialBarControllerWorkCoreV1> {
        self.controller_work
            .map(crate::financial_controller_work::FinancialBarControllerWorkCoreV1::new)
    }
    #[getter]
    fn schema_version(&self) -> u32 {
        self.inner.schema_version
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
    fn fill_definition(&self) -> &'static str {
        "committed_nonzero_execution_fill_events_v1"
    }
    #[getter]
    fn command_definition(&self) -> &'static str {
        "submitted_execution_commands_including_rejected_v1"
    }
    #[getter]
    fn scored_bar_definition(&self) -> &'static str {
        "actually_executed_scoring_bars_v1"
    }
    #[getter]
    fn original_nonzero_fills(&self) -> Option<u64> {
        self.inner.original_nonzero_fills
    }
    #[getter]
    fn order_contract(&self) -> bool {
        self.inner.order_contract
    }
    #[getter]
    fn submitted_commands(&self) -> Option<u64> {
        self.inner
            .order_contract
            .then(|| self.inner.commands.total())
            .flatten()
    }
    #[getter]
    fn command_status(&self) -> &'static str {
        if !self.inner.order_contract {
            "NOT_APPLICABLE"
        } else if self.inner.commands.total().is_some() {
            "MEASURED"
        } else {
            "UNAVAILABLE"
        }
    }
    #[getter]
    fn static_external_submissions(&self) -> Option<u64> {
        self.inner.commands.static_external
    }
    #[getter]
    fn callback_submissions(&self) -> Option<u64> {
        self.inner.commands.callback
    }
    #[getter]
    fn typed_callback_submissions(&self) -> Option<u64> {
        self.typed_callback_submissions
    }
    #[getter]
    fn algorithm_submissions(&self) -> Option<u64> {
        self.inner.commands.algorithm
    }
    #[getter]
    fn package_submissions(&self) -> Option<u64> {
        self.inner.commands.package
    }
    #[getter]
    fn bar_controller_submissions(&self) -> Option<u64> {
        self.inner.commands.bar_controller
    }
    #[getter]
    fn atomic_package_submissions(&self) -> Option<u64> {
        self.inner.commands.atomic_package
    }
    #[getter]
    fn bar_controller_contract(&self) -> bool {
        self.inner.bar_controller_contract
    }
    #[getter]
    fn scored_bars(&self) -> Option<u64> {
        None
    }
    #[getter]
    fn scored_bars_status(&self) -> &'static str {
        if self.inner.bar_controller_contract {
            "UNAVAILABLE"
        } else {
            "NOT_APPLICABLE"
        }
    }
    #[getter]
    fn scored_bars_reason(&self) -> &'static str {
        if self.inner.bar_controller_contract {
            "BAR_CONTROLLER_SCORING_CALENDAR_NOT_QUALIFIED"
        } else {
            "EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1"
        }
    }
    #[getter]
    fn capture_complete(&self) -> bool {
        self.inner.original_nonzero_fills.is_some()
            && (!self.inner.order_contract || self.inner.commands.total().is_some())
            && !self.inner.bar_controller_contract
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use quantbt_engine::account::carry::SubmittedCommandWorkV1;

    fn snapshot() -> FinancialWorkSnapshotV1 {
        FinancialWorkSnapshotV1 {
            schema_version: 1,
            account_owner: 1,
            account_generation: 2,
            original_nonzero_fills: Some(3),
            order_contract: true,
            bar_controller_contract: false,
            commands: SubmittedCommandWorkV1::default(),
        }
    }

    #[test]
    fn callback_ingress_replaces_typed_subtotal_without_double_counting() {
        let mut value = snapshot();
        value.commands.callback = Some(2);
        value.commands.static_external = Some(1);
        let source = FinancialActualWorkCore::new(value);
        let changed = source.clone().replace_callback_ingress(Some(5));
        assert_eq!(source.submitted_commands(), Some(3));
        assert_eq!(changed.submitted_commands(), Some(6));
        assert_eq!(changed.typed_callback_submissions(), Some(2));
        assert_eq!(changed.callback_submissions(), Some(5));
        assert_eq!(changed.original_nonzero_fills(), Some(3));
        assert_eq!(changed.scored_bars(), None);
        assert_eq!(changed.scored_bars_status(), "NOT_APPLICABLE");
        assert!(
            !source
                .clone()
                .replace_callback_ingress(None)
                .capture_complete()
        );
        assert!(
            !source
                .clone()
                .replace_callback_ingress(Some(1))
                .capture_complete()
        );
    }

    #[test]
    fn applicability_is_explicit_and_missing_owner_is_not_a_measured_zero() {
        let mut value = snapshot();
        value.order_contract = false;
        let no_orders = FinancialActualWorkCore::new(value);
        assert_eq!(no_orders.submitted_commands(), None);
        assert_eq!(no_orders.command_status(), "NOT_APPLICABLE");
        value.bar_controller_contract = true;
        let controller = FinancialActualWorkCore::new(value);
        assert_eq!(controller.scored_bars_status(), "UNAVAILABLE");
        assert!(!controller.capture_complete());
        value.bar_controller_contract = false;
        value.original_nonzero_fills = None;
        assert!(!FinancialActualWorkCore::new(value).capture_complete());
    }

    #[test]
    fn exact_tuple_attempts_precede_decoding_capacity_and_element_rejection() {
        Python::initialize();
        Python::attach(|py| {
            let rows = pyo3::types::PyTuple::new(py, [py.None(), py.None()]).unwrap();
            assert_eq!(observe_callback_tuple(Some(4), rows.as_any()), Some(6));
            assert!(crate::order_request::callback_commands(rows.as_any(), 1).is_err());
            assert!(crate::order_request::callback_commands(rows.as_any(), 2).is_err());
            assert_eq!(observe_callback_tuple(Some(u64::MAX), rows.as_any()), None);
            assert_eq!(observe_callback_tuple(None, rows.as_any()), None);
            let list = pyo3::types::PyList::empty(py);
            assert_eq!(observe_callback_tuple(Some(0), list.as_any()), None);
        });
    }

    #[test]
    fn python_snapshot_is_frozen_detached_and_cannot_mutate_owner_evidence() {
        Python::initialize();
        Python::attach(|py| {
            let original = FinancialActualWorkCore::new(snapshot());
            let saved = Py::new(py, original.clone()).unwrap();
            assert!(
                saved
                    .bind(py)
                    .setattr("original_nonzero_fills", 999)
                    .is_err()
            );
            assert!(saved.bind(py).setattr("submitted_commands", 999).is_err());
            assert_eq!(
                saved
                    .bind(py)
                    .getattr("original_nonzero_fills")
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                3
            );
            assert_eq!(original.submitted_commands(), Some(0));
            assert_eq!(
                original
                    .replace_callback_ingress(Some(4))
                    .submitted_commands(),
                Some(4)
            );
            assert_eq!(
                saved
                    .bind(py)
                    .getattr("submitted_commands")
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                0
            );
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
        BarControllerWorkSnapshotV1, CONTROLLER_WORK_SCHEMA_V1, CONTROLLER_WORK_UNIT_V1,
        SubmittedCommandWorkV1,
    };

    #[test]
    fn financial_snapshot_clone_compatibility() {
        Python::initialize();
        Python::attach(|py| {
            let controller = BarControllerWorkSnapshotV1 {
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
            let snapshot = FinancialWorkSnapshotV1 {
                schema_version: 1,
                account_owner: 43,
                account_generation: 7,
                original_nonzero_fills: Some(13),
                order_contract: true,
                bar_controller_contract: true,
                commands: SubmittedCommandWorkV1 {
                    static_external: Some(2),
                    callback: Some(11),
                    algorithm: Some(3),
                    package: Some(7),
                    bar_controller: Some(4),
                    atomic_package: Some(6),
                },
            };
            let fixtures = [
                FinancialActualWorkCore {
                    inner: snapshot,
                    typed_callback_submissions: Some(5),
                    controller_work: Some(controller),
                },
                FinancialActualWorkCore {
                    inner: FinancialWorkSnapshotV1 {
                        account_generation: 8,
                        original_nonzero_fills: None,
                        bar_controller_contract: false,
                        commands: SubmittedCommandWorkV1 {
                            callback: None,
                            algorithm: None,
                            ..snapshot.commands
                        },
                        ..snapshot
                    },
                    typed_callback_submissions: None,
                    controller_work: None,
                },
            ];
            for fixture in fixtures {
                let expected = (
                    fixture.inner,
                    fixture.typed_callback_submissions,
                    fixture.controller_work,
                );
                let saved = Py::new(py, fixture).unwrap();
                let object = saved.bind(py).as_any();
                let shared = object
                    .extract::<PyRef<'_, FinancialActualWorkCore>>()
                    .unwrap();
                let guard = object
                    .extract::<PyClassGuard<'_, FinancialActualWorkCore>>()
                    .unwrap();
                let mut extracted = object.extract::<FinancialActualWorkCore>().unwrap();
                for value in [&extracted, &*shared, &*guard] {
                    assert_eq!(
                        (
                            value.inner,
                            value.typed_callback_submissions,
                            value.controller_work
                        ),
                        expected,
                    );
                }

                extracted.inner.account_owner = 999;
                extracted.inner.original_nonzero_fills = Some(997);
                extracted.inner.commands.callback = Some(991);
                extracted.typed_callback_submissions = Some(983);
                extracted.controller_work = Some(BarControllerWorkSnapshotV1 {
                    policy_id: Some(977),
                    completed_range_phases: Some(971),
                    ..controller
                });
                assert_ne!(
                    (
                        extracted.inner,
                        extracted.typed_callback_submissions,
                        extracted.controller_work
                    ),
                    expected,
                );
                for value in [&*shared, &*guard] {
                    assert_eq!(
                        (
                            value.inner,
                            value.typed_callback_submissions,
                            value.controller_work
                        ),
                        expected,
                    );
                }
                assert_eq!(
                    object
                        .getattr("account_owner")
                        .unwrap()
                        .extract::<u64>()
                        .unwrap(),
                    expected.0.account_owner
                );
                assert_eq!(
                    object
                        .getattr("account_generation")
                        .unwrap()
                        .extract::<u64>()
                        .unwrap(),
                    expected.0.account_generation
                );
                assert_eq!(
                    object
                        .getattr("original_nonzero_fills")
                        .unwrap()
                        .extract::<Option<u64>>()
                        .unwrap(),
                    expected.0.original_nonzero_fills
                );
                assert_eq!(
                    object
                        .getattr("callback_submissions")
                        .unwrap()
                        .extract::<Option<u64>>()
                        .unwrap(),
                    expected.0.commands.callback
                );
                assert_eq!(
                    object
                        .getattr("typed_callback_submissions")
                        .unwrap()
                        .extract::<Option<u64>>()
                        .unwrap(),
                    expected.1
                );
                let saved_controller = object.getattr("bar_controller_work").unwrap();
                if let Some(value) = expected.2 {
                    assert_eq!(
                        saved_controller
                            .getattr("policy_id")
                            .unwrap()
                            .extract::<Option<u64>>()
                            .unwrap(),
                        value.policy_id
                    );
                    assert_eq!(
                        saved_controller
                            .getattr("completed_range_phases")
                            .unwrap()
                            .extract::<Option<u64>>()
                            .unwrap(),
                        value.completed_range_phases
                    );
                } else {
                    assert!(saved_controller.is_none());
                }
            }

            let dictionary = PyDict::new(py);
            let other = Py::new(
                py,
                crate::financial_controller_work::FinancialBarControllerWorkCoreV1::new(controller),
            )
            .unwrap();
            for wrong in [dictionary.as_any(), other.bind(py).as_any()] {
                let error = wrong
                    .extract::<FinancialActualWorkCore>()
                    .map_err(PyErr::from)
                    .err()
                    .unwrap();
                assert!(error.is_instance_of::<PyTypeError>(py));
                let error = wrong
                    .extract::<PyRef<'_, FinancialActualWorkCore>>()
                    .map_err(PyErr::from)
                    .err()
                    .unwrap();
                assert!(error.is_instance_of::<PyTypeError>(py));
                let error = wrong
                    .extract::<PyClassGuard<'_, FinancialActualWorkCore>>()
                    .map_err(PyErr::from)
                    .err()
                    .unwrap();
                assert!(error.is_instance_of::<PyTypeError>(py));
            }
        });
    }
}
