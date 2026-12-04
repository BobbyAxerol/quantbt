//! Separate version-one parent snapshots; no V1 array shape is changed.
use super::{ArraySchema, readonly, schema};
use numpy::PyArray1;
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::orders::packages_v1::*;

#[derive(Clone)]
#[pyclass(frozen, skip_from_py_object, module = "_quantbt_native")]
pub struct PackageParentControlCore {
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub actions: Vec<&'static str>,
    #[pyo3(get)]
    pub reasons: Vec<Option<&'static str>>,
    parent_ids: Vec<u64>,
    parent_values: Vec<i64>,
    parent_flags: Vec<bool>,
    command_ids: Vec<u64>,
    command_values: Vec<i64>,
    command_flags: Vec<bool>,
    attempt_ids: Vec<u64>,
    attempt_values: Vec<i64>,
    attempt_flags: Vec<bool>,
}

#[cfg(test)]
mod tests {
    use super::*;
    use pyo3::types::PyDict;
    use std::ffi::CString;

    #[test]
    fn parent_snapshot_units_and_masks_are_versioned_readonly_owned() {
        let mut parent = PackageParentStateV1::new(10, PackagePolicyV1::ModeledRfq).unwrap();
        parent
            .register(&PackageParentCommandV1 {
                command_id: 600,
                package_id: 10,
                account: quantbt_domain::ids::AccountId(0),
                expected_revision: 0,
                new_revision: 1,
                action: PackageParentActionV1::Cancel,
            })
            .unwrap();
        let snapshot = PackageParentControlCore::adapt(&[(10, parent, 3, 1, false)]).unwrap();
        Python::initialize();
        Python::attach(|py| {
            let scope = PyDict::new(py);
            scope
                .set_item("value", Py::new(py, snapshot).unwrap())
                .unwrap();
            let source = CString::new(
                r#"
assert value.schema_version == 1
assert value.parent_values.tolist() == [10, 10, 10, 3, 1, 7, 0]
assert value.parent_flags.tolist() == [False, False, False, False]
assert value.command_flags.tolist() == [False] * 9
assert value.command_values.tolist() == [0] * 5
layout = {name: (dtype, width, columns) for name, dtype, width, columns in value.array_schema}
for name, (dtype, width, columns) in layout.items():
    array = getattr(value, name)
    assert str(array.dtype) == dtype and width == len(columns)
    assert array.size % width == 0
    assert array.flags.writeable is False
    if array.size:
        try:
            array[0] = 999
        except ValueError:
            pass
        else:
            raise AssertionError('getter is writable')
owned = value.parent_values.copy()
owned[3] = 999
assert value.parent_values.tolist() == [10, 10, 10, 3, 1, 7, 0]
try:
    value.schema_version = 2
except (AttributeError, TypeError):
    pass
else:
    raise AssertionError('snapshot header is mutable')
"#,
            )
            .unwrap();
            py.run(source.as_c_str(), Some(&scope), Some(&scope))
                .unwrap();
        });
    }

    #[test]
    fn parent_snapshot_rejects_invalid_conservation_without_account() {
        Python::initialize();
        Python::attach(|_| {
            let parent = PackageParentStateV1::new(10, PackagePolicyV1::ModeledRfq).unwrap();
            assert!(
                PackageParentControlCore::adapt(&[(10, parent.clone(), 11, 0, false)]).is_err()
            );
            assert!(
                PackageParentControlCore::adapt(&[(10, parent.clone(), -1, 0, false)]).is_err()
            );
            let stopped = PackageParentControlCore::adapt(&[(10, parent, 3, 1, true)]).unwrap();
            assert_eq!(stopped.parent_values, vec![10, 10, 10, 3, 1, 0, 7]);
            assert_eq!(stopped.parent_flags, vec![false, false, false, true]);
        });
    }
}

impl PackageParentControlCore {
    pub(super) fn adapt(rows: &[(u64, PackageParentStateV1, i64, i64, bool)]) -> PyResult<Self> {
        let mut out = Self {
            schema_version: 1,
            actions: vec![],
            reasons: vec![],
            parent_ids: vec![],
            parent_values: vec![],
            parent_flags: vec![],
            command_ids: vec![],
            command_values: vec![],
            command_flags: vec![],
            attempt_ids: vec![],
            attempt_values: vec![],
            attempt_flags: vec![],
        };
        for (id, parent, matched, known, terminal) in rows {
            let (eligible, terminal_units) = parent
                .quantities(*matched, *terminal)
                .map_err(|e| PyValueError::new_err(format!("parent output invariant: {e:?}")))?;
            out.parent_ids.extend([
                *id,
                parent.revision,
                parent.known_revision,
                parent.active_attempt.unwrap_or(0),
            ]);
            out.parent_values.extend([
                parent.original_target_units,
                parent.accepted_target_units,
                parent.known_target_units,
                *matched,
                *known,
                eligible,
                terminal_units,
            ]);
            out.parent_flags.extend([
                parent.canceled,
                parent.known_canceled,
                parent.active_attempt.is_some(),
                *terminal,
            ]);
            for (command_id, receipt) in &parent.commands {
                let (action, total) = match receipt.command.action {
                    PackageParentActionV1::Cancel => ("cancel", None),
                    PackageParentActionV1::ReplaceTotal { target_units } => {
                        ("replace_total", Some(target_units))
                    }
                };
                out.actions.push(action);
                out.reasons.push(receipt.reason);
                out.command_ids.extend([
                    *id,
                    *command_id,
                    receipt.command.expected_revision,
                    receipt.command.new_revision,
                    receipt.request_event_id.unwrap_or(0),
                ]);
                out.command_values.extend([
                    total.unwrap_or(0),
                    receipt.requested_at.unwrap_or(0),
                    receipt.effective_at.unwrap_or(0),
                    receipt.received_at.unwrap_or(0),
                    receipt.accepted_target_units.unwrap_or(0),
                ]);
                out.command_flags.extend([
                    total.is_some(),
                    receipt.requested_at.is_some(),
                    receipt.effective_at.is_some(),
                    receipt.received_at.is_some(),
                    receipt.accepted.is_some(),
                    receipt.accepted.unwrap_or(false),
                    receipt.delivered,
                    receipt.request_event_id.is_some(),
                    receipt.accepted_target_units.is_some(),
                ]);
            }
            for (token, attempt) in &parent.attempts {
                out.attempt_ids.extend([
                    *id,
                    *token,
                    attempt.revision,
                    attempt.quote_id.unwrap_or(0),
                    attempt.cause_event_id.unwrap_or(0),
                ]);
                out.attempt_values.push(attempt.units);
                out.attempt_flags.extend([
                    attempt.quote_id.is_some(),
                    attempt.cause_event_id.is_some(),
                    attempt.committed.is_some(),
                    attempt.committed.unwrap_or(false),
                    attempt.delivered,
                    parent.eligible_attempt(*token),
                ]);
            }
        }
        Ok(out)
    }
}

#[pymethods]
impl PackageParentControlCore {
    #[getter]
    fn array_schema(&self) -> Vec<ArraySchema> {
        vec![
            schema(
                "parent_ids",
                "uint64",
                &["package_id", "revision", "known_revision", "active_attempt"],
            ),
            schema(
                "parent_values",
                "int64",
                &[
                    "original_target_units",
                    "accepted_target_units",
                    "known_target_units",
                    "actual_matched_units",
                    "known_matched_units",
                    "eligible_units",
                    "terminal_unfilled_units",
                ],
            ),
            schema(
                "parent_flags",
                "bool",
                &[
                    "canceled",
                    "known_canceled",
                    "active_attempt_valid",
                    "terminal",
                ],
            ),
            schema(
                "command_ids",
                "uint64",
                &[
                    "package_id",
                    "command_id",
                    "expected_revision",
                    "new_revision",
                    "request_event_id",
                ],
            ),
            schema(
                "command_values",
                "int64",
                &[
                    "target_total_units",
                    "requested_at",
                    "effective_at",
                    "received_at",
                    "accepted_target_units",
                ],
            ),
            schema(
                "command_flags",
                "bool",
                &[
                    "target_valid",
                    "requested_valid",
                    "effective_valid",
                    "received_valid",
                    "accepted_valid",
                    "accepted",
                    "delivered",
                    "request_event_id_valid",
                    "accepted_target_valid",
                ],
            ),
            schema(
                "attempt_ids",
                "uint64",
                &[
                    "package_id",
                    "token",
                    "revision",
                    "quote_id",
                    "cause_event_id",
                ],
            ),
            schema("attempt_values", "int64", &["units"]),
            schema(
                "attempt_flags",
                "bool",
                &[
                    "quote_id_valid",
                    "cause_event_id_valid",
                    "outcome_valid",
                    "committed",
                    "delivered",
                    "eligible",
                ],
            ),
        ]
    }
    #[getter]
    fn parent_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.parent_ids.clone())
    }
    #[getter]
    fn parent_values<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.parent_values.clone())
    }
    #[getter]
    fn parent_flags<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<bool>> {
        readonly(py, self.parent_flags.clone())
    }
    #[getter]
    fn command_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.command_ids.clone())
    }
    #[getter]
    fn command_values<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.command_values.clone())
    }
    #[getter]
    fn command_flags<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<bool>> {
        readonly(py, self.command_flags.clone())
    }
    #[getter]
    fn attempt_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.attempt_ids.clone())
    }
    #[getter]
    fn attempt_values<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.attempt_values.clone())
    }
    #[getter]
    fn attempt_flags<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<bool>> {
        readonly(py, self.attempt_flags.clone())
    }
}
