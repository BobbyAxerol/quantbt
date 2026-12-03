//! Exact, bounded optional scope ingress before any financial owner mutation.

use numpy::{PyReadonlyArray1, PyUntypedArrayMethods};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use quantbt_domain::cancel_creator_scope::{
    CANCEL_CREATOR_SCOPE_MAX_RELATIONS_V1, CancelCreatorScopeV1,
};
use std::collections::BTreeMap;

pub(crate) fn decode(
    command_indices: Option<PyReadonlyArray1<'_, i64>>,
    offsets: Option<PyReadonlyArray1<'_, i64>>,
    creator_indices: Option<PyReadonlyArray1<'_, i64>>,
) -> PyResult<Option<CancelCreatorScopeV1>> {
    match (command_indices, offsets, creator_indices) {
        (None, None, None) => Ok(None),
        (Some(commands), Some(offsets), Some(creators)) => {
            if commands.len() == 0
                || commands.len() > CANCEL_CREATOR_SCOPE_MAX_RELATIONS_V1
                || creators.len() > CANCEL_CREATOR_SCOPE_MAX_RELATIONS_V1
                || offsets.len() != commands.len() + 1
            {
                return Err(PyValueError::new_err(
                    "cancel creator scope input budget/shape exceeded",
                ));
            }
            CancelCreatorScopeV1::new(
                commands.as_slice()?.to_vec(),
                offsets.as_slice()?.to_vec(),
                creators.as_slice()?.to_vec(),
            )
            .map(Some)
            .map_err(|error| PyValueError::new_err(error.to_string()))
        }
        _ => Err(PyValueError::new_err(
            "cancel creator scope requires all three CSR arrays or none",
        )),
    }
}

pub(crate) fn validate_rows(scopes: &CancelCreatorScopeV1, codes: &[i64]) -> PyResult<()> {
    let (rows, remainder) = codes.as_chunks::<16>();
    if !remainder.is_empty() {
        return Err(PyValueError::new_err(
            "cancel creator scope requires exact command rows",
        ));
    }
    let mut actions = BTreeMap::new();
    for row in rows {
        if u32::try_from(row[12]).is_err() || actions.insert(row[12], row[0]).is_some() {
            return Err(PyValueError::new_err(
                "scoped command source indices must be unique and exact",
            ));
        }
    }
    if scopes
        .command_indices()
        .iter()
        .any(|index| actions.get(index) != Some(&4))
    {
        return Err(PyValueError::new_err(
            "scope rows must identify CANCEL_ALL commands in this call",
        ));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use numpy::{IntoPyArray, PyArrayMethods};

    #[test]
    fn optional_csr_is_all_or_none_and_owns_copies_before_detach() {
        Python::initialize();
        Python::attach(|py| {
            assert!(decode(None, None, None).unwrap().is_none());
            let commands = vec![9_i64].into_pyarray(py);
            let offsets = vec![0_i64, 1].into_pyarray(py);
            let creators = vec![1_i64].into_pyarray(py);
            assert!(decode(Some(commands.readonly()), None, None).is_err());
            let scope = decode(
                Some(commands.readonly()),
                Some(offsets.readonly()),
                Some(creators.readonly()),
            )
            .unwrap()
            .unwrap();
            commands.readwrite().as_slice_mut().unwrap()[0] = 10;
            creators.readwrite().as_slice_mut().unwrap()[0] = 2;
            assert_eq!(scope.command_indices(), &[9]);
            assert_eq!(scope.creator_indices(), &[1]);
        });
    }

    #[test]
    fn source_rows_must_be_exact_unique_cancel_commands_before_mutation() {
        Python::initialize();
        Python::attach(|_| {
            let scope = CancelCreatorScopeV1::new(vec![9], vec![0, 0], vec![]).unwrap();
            let mut code = [0_i64; 16];
            code[0] = 4;
            code[12] = 9;
            validate_rows(&scope, &code).unwrap();
            let mut wrong = code;
            wrong[0] = 0;
            assert!(validate_rows(&scope, &wrong).is_err());
            let mut wrong = code;
            wrong[12] = -1;
            assert!(validate_rows(&scope, &wrong).is_err());
            assert!(validate_rows(&scope, &[code, code].concat()).is_err());
            assert!(validate_rows(&scope, &code[..15]).is_err());
        });
    }

    #[test]
    fn malformed_csr_and_boolean_arrays_do_not_coerce_to_source_ids() {
        Python::initialize();
        Python::attach(|py| {
            let commands = vec![9_i64].into_pyarray(py);
            let offsets = vec![0_i64, 2].into_pyarray(py);
            let creators = vec![1_i64].into_pyarray(py);
            assert!(
                decode(
                    Some(commands.readonly()),
                    Some(offsets.readonly()),
                    Some(creators.readonly())
                )
                .is_err()
            );
            let boolean = vec![true].into_pyarray(py);
            assert!(
                boolean
                    .as_any()
                    .extract::<PyReadonlyArray1<'_, i64>>()
                    .is_err()
            );
        });
    }
}
