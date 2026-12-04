//! Existing driver projection state, independent from the explicit caller budget.
use crate::{FullReactiveSessionCore, session_checkpoint::DriverState};
use pyo3::{exceptions::PyValueError, prelude::*, types::PyBytes};
use quantbt_engine::{
    CallerStateV1,
    account::carry::{
        decode_financial_owner_metadata_v2 as decode, encode_financial_owner_metadata_v2 as encode,
    },
};
pub(crate) const DRIVER_SCHEMA: &str = "quantbt.bar_reactive_driver_checkpoint.v1";
pub(crate) const EMPTY_CALLER: &str = "quantbt.bar_driver_projection.v1";

pub(crate) fn export<'py>(
    owner: &FullReactiveSessionCore,
    py: Python<'py>,
    schema: String,
    bytes: &[u8],
) -> PyResult<Bound<'py, PyBytes>> {
    let input = owner
        .bar_input
        .as_ref()
        .ok_or_else(|| PyValueError::new_err("bar input owner is not armed"))?;
    let user = CallerStateV1::new(schema, bytes.to_vec()).map_err(PyValueError::new_err)?;
    let projection = DriverState::capture(
        owner,
        CallerStateV1::new(EMPTY_CALLER.into(), vec![]).map_err(PyValueError::new_err)?,
    );
    projection
        .validate_driver_scalars()
        .map_err(PyValueError::new_err)?;
    let metadata = encode(&projection).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let checkpoint = owner
        .inner
        .checkpoint_bar_input_stream_v1(input, DRIVER_SCHEMA, &metadata, user)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    Ok(PyBytes::new(py, &checkpoint))
}

pub(crate) fn scalar_metadata_valid(bytes: &[u8]) -> bool {
    decode::<DriverState>(bytes).is_ok_and(|driver| driver.validate_driver_scalars().is_ok())
}
pub(crate) fn restore<'py>(
    owner: &mut FullReactiveSessionCore,
    py: Python<'py>,
    bytes: &[u8],
    expected: &[u8],
    caller_schema: &str,
) -> PyResult<Bound<'py, PyBytes>> {
    let expected: [u8; 32] = expected
        .try_into()
        .map_err(|_| PyValueError::new_err("bar checkpoint requires full32byte SHA256"))?;
    let root = owner
        .bar_input
        .as_ref()
        .ok_or_else(|| PyValueError::new_err("bar input owner is not armed"))?;
    let checkpoint = owner
        .inner
        .decode_bar_input_stream_checkpoint_v1(root, bytes, expected, DRIVER_SCHEMA, caller_schema)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let driver: DriverState =
        decode(checkpoint.owner_metadata()).map_err(|e| PyValueError::new_err(e.to_string()))?;
    driver
        .validate_bar_projection(owner, &checkpoint)
        .map_err(PyValueError::new_err)?;
    let (caller, input) = owner
        .inner
        .restore_bar_input_stream_checkpoint_v1(root, checkpoint, DRIVER_SCHEMA, caller_schema)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    driver.install(owner);
    owner.bar_input = Some(input);
    Ok(PyBytes::new(py, caller.bytes()))
}
