//! Exact cold readers; IDs must never pass through signed or floating storage.
use pyo3::{
    exceptions::{PyAttributeError, PyTypeError, PyValueError},
    prelude::*,
    types::{PyBool, PyInt, PyString, PyTuple},
};

pub(super) fn error(message: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(format!("order bundle: {message}"))
}

fn actual_int(value: &Bound<'_, PyAny>, name: &str) -> PyResult<()> {
    if !value.is_exact_instance_of::<PyInt>() {
        return Err(PyTypeError::new_err(format!(
            "order bundle: {name} must be an actual Python int, not bool/float/index coercion"
        )));
    }
    Ok(())
}

pub(super) fn integer(value: &Bound<'_, PyAny>, name: &str) -> PyResult<i64> {
    actual_int(value, name)?;
    // The shared reader is exact after the stricter actual-int check above.
    crate::financial_request::integer(value)
}

pub(super) fn signed(row: &Bound<'_, PyAny>, name: &str) -> PyResult<i64> {
    integer(&row.getattr(name)?, name)
}

pub(super) fn count(row: &Bound<'_, PyAny>, name: &str, minimum: i64) -> PyResult<i64> {
    let value = signed(row, name)?;
    if value < minimum {
        return Err(error(format!("{name} must be >= {minimum}")));
    }
    Ok(value)
}

pub(super) fn unsigned(row: &Bound<'_, PyAny>, name: &str) -> PyResult<u64> {
    let value = row.getattr(name)?;
    actual_int(&value, name)?;
    value.extract::<u64>()
}

pub(super) fn bounded(
    row: &Bound<'_, PyAny>,
    name: &str,
    minimum: u64,
    maximum: u64,
) -> PyResult<u64> {
    let value = unsigned(row, name)?;
    if !(minimum..=maximum).contains(&value) {
        return Err(error(format!("{name} must be in [{minimum}, {maximum}]")));
    }
    Ok(value)
}

pub(super) fn small(row: &Bound<'_, PyAny>, name: &str) -> PyResult<u32> {
    u32::try_from(unsigned(row, name)?).map_err(error)
}

pub(super) fn side(row: &Bound<'_, PyAny>) -> PyResult<i8> {
    match signed(row, "side")? {
        -1 => Ok(-1),
        1 => Ok(1),
        _ => Err(error("side must be -1 or +1")),
    }
}

pub(super) fn text(row: &Bound<'_, PyAny>, name: &str) -> PyResult<String> {
    let value = row.getattr(name)?;
    if !value.is_exact_instance_of::<PyString>() {
        return Err(PyTypeError::new_err(format!(
            "order bundle: {name} must be a string"
        )));
    }
    value.extract()
}

pub(super) fn flag(row: &Bound<'_, PyAny>, name: &str) -> PyResult<bool> {
    let value = row.getattr(name)?;
    if !value.is_exact_instance_of::<PyBool>() {
        return Err(PyTypeError::new_err(format!(
            "order bundle: {name} must be bool"
        )));
    }
    value.extract()
}

pub(super) fn rows<'py>(
    row: &Bound<'py, PyAny>,
    name: &str,
    maximum: usize,
) -> PyResult<Bound<'py, PyTuple>> {
    let value = row.getattr(name)?;
    if !value.is_exact_instance_of::<PyTuple>() {
        return Err(PyTypeError::new_err(format!(
            "order bundle: {name} must be an immutable tuple"
        )));
    }
    let value = value.cast_into::<PyTuple>()?;
    if value.len() > maximum {
        return Err(error(format!("{name} exceeds capacity {maximum}")));
    }
    Ok(value)
}

pub(super) fn absent(row: &Bound<'_, PyAny>, names: &[&str]) -> PyResult<()> {
    for name in names {
        if !row.getattr(*name)?.is_none() {
            return Err(error(format!("unused {name} for this action/kind")));
        }
    }
    Ok(())
}

pub(super) fn optional_count(
    row: &Bound<'_, PyAny>,
    name: &str,
    minimum: i64,
) -> PyResult<Option<i64>> {
    let value = row.getattr(name)?;
    if value.is_none() {
        return Ok(None);
    }
    let value = integer(&value, name)?;
    if value < minimum {
        return Err(error(format!("{name} must be >= {minimum}")));
    }
    Ok(Some(value))
}

pub(super) fn optional_attr<'py>(
    row: &Bound<'py, PyAny>,
    name: &str,
) -> PyResult<Option<Bound<'py, PyAny>>> {
    match row.getattr(name) {
        Ok(value) => Ok(Some(value)),
        Err(err) if err.is_instance_of::<PyAttributeError>(row.py()) => Ok(None),
        Err(err) => Err(err),
    }
}
