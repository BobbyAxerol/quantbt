//! Detached interactive physical-work payload; no metric or ledger inference.

use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_engine::session::{INTERACTIVE_WORK_SCHEMA_V1, InteractiveWorkSnapshotV1};

pub(crate) fn fingerprint(value: &str) -> PyResult<[u8; 32]> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "interactive physical work requires exact lowercase SHA256 request identity",
        ));
    }
    let mut result = [0; 32];
    for (index, item) in result.iter_mut().enumerate() {
        *item = u8::from_str_radix(&value[index * 2..index * 2 + 2], 16)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
    }
    Ok(result)
}

pub(crate) fn payload<'py>(
    py: Python<'py>,
    value: &InteractiveWorkSnapshotV1,
) -> PyResult<Bound<'py, PyDict>> {
    let result = PyDict::new(py);
    result.set_item("schema", value.schema)?;
    result.set_item(
        "request_fingerprint",
        value
            .request_fingerprint
            .iter()
            .map(|item| format!("{item:02x}"))
            .collect::<String>(),
    )?;
    result.set_item("status", value.status)?;
    result.set_item("account_starts", value.account_starts)?;
    result.set_item("execution_attempts", value.execution_attempts)?;
    result.set_item("successful_attempts", value.successful_attempts)?;
    result.set_item("committed_steps", value.committed_steps)?;
    result.set_item("commands", value.commands)?;
    result.set_item("committed_fills", value.committed_fills)?;
    result.set_item("pending_fills", value.pending_fills)?;
    result.set_item("last_committed_bar", value.last_committed_bar)?;
    result.set_item("transaction_active", value.transaction_active)?;
    result.set_item("uncertain_step", value.uncertain_step)?;
    result.set_item("physical_capture_complete", value.physical_capture_complete)?;
    result.set_item("scored_bars", py.None())?;
    result.set_item(
        "scoring_status",
        "UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED",
    )?;
    result.set_item("six_counter_complete", false)?;
    Ok(result)
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add(
        "INTERACTIVE_PHYSICAL_WORK_SCHEMA_V1",
        INTERACTIVE_WORK_SCHEMA_V1,
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn request_identity_is_exact_and_never_lossily_normalized() {
        assert_eq!(fingerprint(&"61".repeat(32)).unwrap(), [0x61; 32]);
        for value in [
            "".to_owned(),
            "A1".repeat(32),
            "g1".repeat(32),
            "a".repeat(63),
            "\u{e9}".repeat(32),
        ] {
            assert!(fingerprint(&value).is_err());
        }
    }

    #[test]
    fn payload_is_detached_exact_and_never_invents_metric_observations() {
        Python::initialize();
        Python::attach(|py| {
            let original = InteractiveWorkSnapshotV1 {
                schema: INTERACTIVE_WORK_SCHEMA_V1,
                request_fingerprint: [0x61; 32],
                status: "COMPLETE",
                account_starts: Some(1),
                execution_attempts: Some(u64::MAX),
                successful_attempts: Some(2),
                committed_steps: Some(1),
                commands: Some(2),
                committed_fills: Some(1),
                pending_fills: Some(0),
                last_committed_bar: Some(5),
                transaction_active: false,
                uncertain_step: false,
                physical_capture_complete: true,
            };
            let result = payload(py, &original).unwrap();
            assert_eq!(result.len(), 17);
            assert_eq!(
                result
                    .get_item("execution_attempts")
                    .unwrap()
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                u64::MAX
            );
            assert!(result.get_item("scored_bars").unwrap().unwrap().is_none());
            assert!(
                !result
                    .get_item("six_counter_complete")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
            result.set_item("committed_fills", 999).unwrap();
            let later = payload(py, &original).unwrap();
            assert_eq!(
                later
                    .get_item("committed_fills")
                    .unwrap()
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                1
            );
            assert_eq!(original.committed_fills, Some(1));
        });
    }
}
