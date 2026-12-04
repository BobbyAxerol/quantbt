//! Cold-boundary ownership and panic containment for the reactive adapter.

use std::panic::{AssertUnwindSafe, catch_unwind};

use numpy::{Element, PyArray1, PyArrayMethods};
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;

pub(super) fn owned_readonly_array<'py, T: Element>(
    py: Python<'py>,
    values: Vec<T>,
) -> Bound<'py, PyArray1<T>> {
    // from_vec transfers the allocation to a Python-owned slice container
    // (not OWNDATA). No session buffer is aliased, and Python cannot re-enable
    // WRITEABLE after the flag is cleared, including through a derived view.
    let array = PyArray1::from_vec(py, values);
    drop(array.readwrite().make_nonwriteable());
    array
}

pub(super) fn contain_panic<T>(execute: impl FnOnce() -> PyResult<T>) -> (PyResult<T>, bool) {
    match catch_unwind(AssertUnwindSafe(execute)) {
        Ok(result) => (result, false),
        Err(_) => (
            Err(PyRuntimeError::new_err(
                "reactive FFI panic contained; session poisoned, reset required",
            )),
            true,
        ),
    }
}
