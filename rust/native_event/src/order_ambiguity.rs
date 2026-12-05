//! Cold, detached transport of the existing owner's committed matcher archive.

use numpy::{PyArray2, ndarray::Array2};
use pyo3::exceptions::{PyOverflowError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyInt};
use quantbt_engine::session::order_ambiguity::{
    ORDER_AMBIGUITY_RECORD_LIMIT_V1, OrderAmbiguitySnapshotV1,
};

use super::FullReactiveSessionCore;

const INTEGER_WIDTH: usize = 6;

pub(super) fn window_bar(value: &Bound<'_, PyAny>) -> PyResult<usize> {
    if !value.is_exact_instance_of::<PyInt>() {
        return Err(PyValueError::new_err(
            "native order ambiguity window requires exact int coordinates",
        ));
    }
    value.extract::<usize>()
}

pub(super) fn capture_limit(value: &Bound<'_, PyAny>) -> PyResult<usize> {
    if !value.is_exact_instance_of::<PyInt>() {
        return Err(PyValueError::new_err(
            "native order ambiguity capture limit requires an exact int",
        ));
    }
    let limit = value.extract::<usize>()?;
    if !(1..=ORDER_AMBIGUITY_RECORD_LIMIT_V1).contains(&limit) {
        return Err(PyValueError::new_err(
            "native order ambiguity capture limit must be in 1..=65536",
        ));
    }
    Ok(limit)
}

pub(super) fn snapshot(
    owner: &FullReactiveSessionCore,
    py: Python<'_>,
) -> PyResult<Option<Py<PyDict>>> {
    owner
        .inner
        .order_ambiguity_snapshot()
        .map_err(PyValueError::new_err)?
        .map(|snapshot| emit(py, &snapshot))
        .transpose()
}

fn narrow(value: usize, field: &str) -> PyResult<i64> {
    i64::try_from(value)
        .map_err(|_| PyOverflowError::new_err(format!("native ambiguity {field} exceeds int64")))
}

pub(super) fn emit(py: Python<'_>, snapshot: &OrderAmbiguitySnapshotV1) -> PyResult<Py<PyDict>> {
    let rows = snapshot.records.len();
    if !(1..=ORDER_AMBIGUITY_RECORD_LIMIT_V1).contains(&snapshot.limit) || rows > snapshot.limit {
        return Err(PyValueError::new_err(
            "native ambiguity snapshot shape or capture limit mismatch",
        ));
    }
    let source_start_bar = narrow(snapshot.source_start_bar, "source start")?;
    let source_end_bar = narrow(snapshot.source_end_bar, "source end")?;
    let executed_end_bar = narrow(snapshot.executed_end_bar, "executed end")?;
    let capture_limit = narrow(snapshot.limit, "capture limit")?;
    let record_count = narrow(rows, "record count")?;
    let source_bars = snapshot
        .source_end_bar
        .checked_sub(snapshot.source_start_bar)
        .ok_or_else(|| PyValueError::new_err("native ambiguity source range is reversed"))?;
    if snapshot.executed_end_bar > source_bars
        || (snapshot.complete && snapshot.executed_end_bar != source_bars)
        || (rows != 0 && snapshot.executed_end_bar == 0)
    {
        return Err(PyValueError::new_err(
            "native ambiguity snapshot exceeds committed source support",
        ));
    }
    let cells = rows
        .checked_mul(INTEGER_WIDTH)
        .ok_or_else(|| PyOverflowError::new_err("native ambiguity matrix dimensions overflow"))?;
    let mut integers = Vec::with_capacity(cells);
    for (index, record) in snapshot.records.iter().enumerate() {
        let sequence = i64::try_from(record.sequence)
            .map_err(|_| PyOverflowError::new_err("native ambiguity sequence exceeds int64"))?;
        let first_bar = record
            .first_bar
            .map(|bar| narrow(bar, "first bar"))
            .transpose()?
            .unwrap_or(-1);
        if sequence != narrow(index, "record index")? || record.command_index < -1 {
            return Err(PyValueError::new_err(
                "native ambiguity creation sequence or command index is invalid",
            ));
        }
        if !matches!(record.first_code, 0..=2)
            || (!record.evaluated && (record.first_code != 0 || first_bar != -1))
            || (record.first_code == 0 && first_bar != -1)
            || (record.first_code != 0 && !(0..executed_end_bar).contains(&first_bar))
        {
            return Err(PyValueError::new_err(
                "native ambiguity observation code, sentinel or first bar is invalid",
            ));
        }
        integers.extend_from_slice(&[
            sequence,
            record.command_index,
            record.order_id,
            i64::from(record.evaluated),
            first_bar,
            record.first_code,
        ]);
    }
    let integers = Array2::from_shape_vec((rows, INTEGER_WIDTH), integers)
        .map_err(|error| PyValueError::new_err(error.to_string()))?;

    // No Python output exists until all native fields and dimensions are valid.
    let header = PyDict::new(py);
    header.set_item("schema", "quantbt.native_event.order_ambiguity.v1")?;
    header.set_item("version", 1_i64)?;
    header.set_item("population", "ACCEPTED_NATIVE_ORDER_CREATIONS")?;
    header.set_item("identity_kind", "native_creation_sequence")?;
    header.set_item("source_start_bar", source_start_bar)?;
    header.set_item("source_end_bar", source_end_bar)?;
    header.set_item("executed_end_bar", executed_end_bar)?;
    header.set_item("complete", snapshot.complete)?;
    header.set_item("capture_limit", capture_limit)?;
    header.set_item("record_count", record_count)?;
    let result = PyDict::new(py);
    result.set_item("header", header)?;
    result.set_item("integers", PyArray2::from_owned_array(py, integers))?;
    Ok(result.unbind())
}

#[cfg(test)]
mod tests {
    use super::*;
    use numpy::{PyReadonlyArray2, PyUntypedArrayMethods};
    use pyo3::types::{PyBool, PyInt};
    use quantbt_engine::session::order_ambiguity::OrderAmbiguityRecordV1;
    use quantbt_engine::{FullMarketData, FullSession};
    use std::sync::Arc;

    const EXACT_ID: i64 = (1_i64 << 53) + 1;

    fn unknown(sequence: u64) -> OrderAmbiguityRecordV1 {
        OrderAmbiguityRecordV1 {
            sequence,
            command_index: -1,
            order_id: -1,
            evaluated: false,
            first_bar: None,
            first_code: 0,
        }
    }

    fn sample() -> OrderAmbiguitySnapshotV1 {
        OrderAmbiguitySnapshotV1 {
            limit: 4,
            source_start_bar: 7,
            source_end_bar: 11,
            executed_end_bar: 3,
            complete: false,
            records: vec![
                unknown(0),
                OrderAmbiguityRecordV1 {
                    sequence: 1,
                    command_index: EXACT_ID,
                    order_id: EXACT_ID,
                    evaluated: true,
                    first_bar: None,
                    first_code: 0,
                },
                OrderAmbiguityRecordV1 {
                    sequence: 2,
                    command_index: i64::MAX,
                    order_id: i64::MAX,
                    evaluated: true,
                    first_bar: Some(1),
                    first_code: 2,
                },
            ],
        }
    }

    fn owner() -> FullReactiveSessionCore {
        let market = FullMarketData::new(
            vec![10, 20, 30, 40, 50],
            vec![100.0; 5],
            vec![100.0; 5],
            vec![100.0; 5],
            vec![100.0; 5],
            vec![0.0; 5],
            vec![0.0; 5],
            vec![false; 5],
            1,
        )
        .unwrap();
        FullReactiveSessionCore::wrap(
            FullSession::new_window(
                Arc::new(market),
                1,
                4,
                vec![1.0],
                vec![1.0],
                vec![0.0],
                1000.0,
                0.0,
                0.0,
                false,
            )
            .unwrap(),
        )
    }

    fn header<'py>(py: Python<'py>, payload: &Py<PyDict>) -> Bound<'py, PyDict> {
        payload
            .bind(py)
            .get_item("header")
            .unwrap()
            .unwrap()
            .cast_into::<PyDict>()
            .unwrap()
    }

    fn integers<'py>(py: Python<'py>, payload: &Py<PyDict>) -> PyReadonlyArray2<'py, i64> {
        payload
            .bind(py)
            .get_item("integers")
            .unwrap()
            .unwrap()
            .extract::<PyReadonlyArray2<'py, i64>>()
            .unwrap()
    }

    fn integer(header: &Bound<'_, PyDict>, key: &str) -> i64 {
        header
            .get_item(key)
            .unwrap()
            .unwrap()
            .extract::<i64>()
            .unwrap()
    }

    #[test]
    fn disabled_and_enabled_empty_are_distinct() {
        Python::initialize();
        Python::attach(|py| {
            let mut owner = owner();
            assert!(owner.order_ambiguity_snapshot_v1(py).unwrap().is_none());
            owner.set_order_ambiguity_capture_v1(4).unwrap();
            let payload = owner.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
            assert_eq!(integers(py, &payload).shape(), [0, 6]);
            let header = header(py, &payload);
            for (key, expected) in [
                ("capture_limit", 4),
                ("record_count", 0),
                ("source_start_bar", 1),
                ("source_end_bar", 4),
                ("executed_end_bar", 0),
            ] {
                assert_eq!(integer(&header, key), expected);
            }
            assert!(
                !header
                    .get_item("complete")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
        });
    }

    #[test]
    fn exact_schema_shape_int64_columns_and_local_bars() {
        Python::initialize();
        Python::attach(|py| {
            let payload = emit(py, &sample()).unwrap();
            assert_eq!(payload.bind(py).len(), 2);
            let header = header(py, &payload);
            assert_eq!(header.len(), 10);
            for (key, expected) in [
                ("schema", "quantbt.native_event.order_ambiguity.v1"),
                ("population", "ACCEPTED_NATIVE_ORDER_CREATIONS"),
                ("identity_kind", "native_creation_sequence"),
            ] {
                assert_eq!(
                    header
                        .get_item(key)
                        .unwrap()
                        .unwrap()
                        .extract::<String>()
                        .unwrap(),
                    expected,
                );
            }
            for (key, expected) in [
                ("version", 1),
                ("source_start_bar", 7),
                ("source_end_bar", 11),
                ("executed_end_bar", 3),
                ("capture_limit", 4),
                ("record_count", 3),
            ] {
                let value = header.get_item(key).unwrap().unwrap();
                assert!(value.is_exact_instance_of::<PyInt>());
                assert_eq!(value.extract::<i64>().unwrap(), expected);
            }
            let complete = header.get_item("complete").unwrap().unwrap();
            assert!(complete.is_exact_instance_of::<PyBool>());
            assert!(!complete.extract::<bool>().unwrap());
            let values = integers(py, &payload);
            assert_eq!(values.shape(), [3, 6]);
            assert!(values.is_c_contiguous());
            assert_eq!(
                values.as_slice().unwrap(),
                &[
                    0,
                    -1,
                    -1,
                    0,
                    -1,
                    0,
                    1,
                    EXACT_ID,
                    EXACT_ID,
                    1,
                    -1,
                    0,
                    2,
                    i64::MAX,
                    i64::MAX,
                    1,
                    1,
                    2,
                ],
            );
        });
    }

    #[test]
    fn all_signed_external_ids_and_reused_identities_remain_exact() {
        Python::initialize();
        Python::attach(|py| {
            for id in [i64::MIN, -2, -1, 0, EXACT_ID, i64::MAX] {
                let mut native = sample();
                for record in &mut native.records {
                    record.order_id = id;
                    record.command_index = -1;
                }
                let payload = emit(py, &native).unwrap();
                let values = integers(py, &payload);
                let (rows, _) = values.as_slice().unwrap().as_chunks::<6>();
                for (index, row) in rows.iter().enumerate() {
                    assert_eq!(row[0], i64::try_from(index).unwrap());
                    assert_eq!(row[1], -1);
                    assert_eq!(row[2], id);
                }
            }
        });
    }

    #[test]
    fn maximum_capacity_is_an_exact_c_int64_matrix() {
        Python::initialize();
        Python::attach(|py| {
            assert_eq!(ORDER_AMBIGUITY_RECORD_LIMIT_V1, 65_536);
            let mut native = sample();
            native.limit = ORDER_AMBIGUITY_RECORD_LIMIT_V1;
            native.records = (0..65_536_u64).map(unknown).collect();
            let payload = emit(py, &native).unwrap();
            let values = integers(py, &payload);
            assert_eq!(values.shape(), [65_536, 6]);
            assert!(values.is_c_contiguous());
            assert_eq!(values.as_slice().unwrap().len(), 65_536 * 6);
            assert_eq!(values.as_slice().unwrap()[65_535 * 6], 65_535);
            assert_eq!(integer(&header(py, &payload), "record_count"), 65_536);
        });
    }

    #[test]
    fn invalid_shape_and_capture_limits_are_rejected() {
        Python::initialize();
        Python::attach(|py| {
            for limit in [0, 2, 65_537, usize::MAX] {
                let mut native = sample();
                native.limit = limit;
                assert!(
                    emit(py, &native)
                        .unwrap_err()
                        .is_instance_of::<PyValueError>(py)
                );
            }
            let mut native = sample();
            native.limit = ORDER_AMBIGUITY_RECORD_LIMIT_V1;
            native.records = (0..65_537_u64).map(unknown).collect();
            assert!(emit(py, &native).is_err());
        });
    }

    #[test]
    fn invalid_ranges_completion_and_uncommitted_support_are_rejected() {
        Python::initialize();
        Python::attach(|py| {
            let mut native = sample();
            native.source_end_bar = 6;
            assert!(emit(py, &native).is_err());
            let mut native = sample();
            native.executed_end_bar = 5;
            assert!(emit(py, &native).is_err());
            let mut native = sample();
            native.executed_end_bar = 0;
            assert!(emit(py, &native).is_err());
            let mut native = sample();
            native.complete = true;
            assert!(emit(py, &native).is_err());
            let mut native = sample();
            native.records[2].first_bar = Some(3);
            assert!(emit(py, &native).is_err());
            native.records[2].first_bar = Some(7);
            assert!(emit(py, &native).is_err());
        });
    }

    #[test]
    fn invalid_observation_sentinels_and_codes_are_rejected() {
        Python::initialize();
        Python::attach(|py| {
            for (evaluated, bar, code) in [
                (false, None, 1),
                (false, Some(0), 0),
                (false, Some(0), 2),
                (true, Some(0), 0),
                (true, None, 1),
                (true, None, 2),
                (true, Some(0), -1),
                (true, Some(0), 3),
                (true, Some(0), i64::MAX),
            ] {
                let mut native = sample();
                native.records[2].evaluated = evaluated;
                native.records[2].first_bar = bar;
                native.records[2].first_code = code;
                assert!(emit(py, &native).is_err());
            }
            let mut native = sample();
            native.records[2].first_code = 1;
            native.records[2].first_bar = Some(0);
            let payload = emit(py, &native).unwrap();
            assert_eq!(&integers(py, &payload).as_slice().unwrap()[16..18], &[0, 1],);
        });
    }

    #[test]
    fn noncontiguous_sequences_and_invalid_command_indices_are_rejected() {
        Python::initialize();
        Python::attach(|py| {
            for (index, sequence) in [(0, 1), (1, 0), (1, 2), (2, 1), (2, 3)] {
                let mut native = sample();
                native.records[index].sequence = sequence;
                assert!(emit(py, &native).is_err());
            }
            for command_index in [i64::MIN, -2] {
                let mut native = sample();
                native.records[0].command_index = command_index;
                assert!(emit(py, &native).is_err());
            }
        });
    }

    #[test]
    fn checked_sequence_and_bar_overflow_are_rejected() {
        Python::initialize();
        Python::attach(|py| {
            let mut native = sample();
            native.records[0].sequence = u64::MAX;
            assert!(
                emit(py, &native)
                    .unwrap_err()
                    .is_instance_of::<PyOverflowError>(py)
            );
            if let Ok(overflow) = usize::try_from(1_u64 << 63) {
                for field in 0..4 {
                    let mut native = sample();
                    match field {
                        0 => native.source_start_bar = overflow,
                        1 => native.source_end_bar = overflow,
                        2 => native.executed_end_bar = overflow,
                        _ => native.records[2].first_bar = Some(overflow),
                    }
                    assert!(
                        emit(py, &native)
                            .unwrap_err()
                            .is_instance_of::<PyOverflowError>(py)
                    );
                }
            }
        });
    }

    #[test]
    fn completion_is_copied_without_inferring_it_from_the_cursor() {
        Python::initialize();
        Python::attach(|py| {
            for complete in [false, true] {
                let mut native = sample();
                native.executed_end_bar = 4;
                native.complete = complete;
                let payload = emit(py, &native).unwrap();
                assert_eq!(
                    header(py, &payload)
                        .get_item("complete")
                        .unwrap()
                        .unwrap()
                        .extract::<bool>()
                        .unwrap(),
                    complete,
                );
                assert_eq!(integer(&header(py, &payload), "executed_end_bar"), 4);
            }
        });
    }

    #[test]
    fn emitted_headers_and_integer_storage_are_detached() {
        Python::initialize();
        Python::attach(|py| {
            let native = sample();
            let first = emit(py, &native).unwrap();
            let second = emit(py, &native).unwrap();
            header(py, &first).set_item("capture_limit", 99).unwrap();
            let first_values = first.bind(py).get_item("integers").unwrap().unwrap();
            first_values.set_item((2, 2), -2_i64).unwrap();
            first_values.set_item((2, 4), 99_i64).unwrap();
            assert_eq!(native.records[2].order_id, i64::MAX);
            assert_eq!(native.records[2].first_bar, Some(1));
            let third = emit(py, &native).unwrap();
            for payload in [&second, &third] {
                assert_eq!(integer(&header(py, payload), "capture_limit"), 4);
                let values = integers(py, payload);
                assert_eq!(values.as_slice().unwrap()[14], i64::MAX);
                assert_eq!(values.as_slice().unwrap()[16], 1);
            }
        });
    }

    #[test]
    fn owner_getters_are_observational_detached_and_independent() {
        Python::initialize();
        Python::attach(|py| {
            let mut first = owner();
            let mut second = owner();
            first.set_order_ambiguity_capture_v1(2).unwrap();
            second.set_order_ambiguity_capture_v1(3).unwrap();
            let before = (
                first.inner.next_bar(),
                first.fill_cursor,
                first.event_cursor,
                first.order_delta_cursor,
                first.position_delta_cursor,
                first.chronology_semantic_cursor,
            );
            let payload = first.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
            header(py, &payload).set_item("capture_limit", 99).unwrap();
            payload
                .bind(py)
                .set_item("integers", "caller replacement")
                .unwrap();
            let again = first.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
            let independent = second.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
            assert_eq!(integer(&header(py, &again), "capture_limit"), 2);
            assert_eq!(integer(&header(py, &independent), "capture_limit"), 3);
            assert_eq!(integers(py, &again).shape(), [0, 6]);
            assert!(
                first
                    .inner
                    .order_ambiguity_snapshot()
                    .unwrap()
                    .unwrap()
                    .records
                    .is_empty()
            );
            assert_eq!(
                before,
                (
                    first.inner.next_bar(),
                    first.fill_cursor,
                    first.event_cursor,
                    first.order_delta_cursor,
                    first.position_delta_cursor,
                    first.chronology_semantic_cursor,
                ),
            );
        });
    }

    #[test]
    fn tentative_owner_errors_are_propagated_even_when_capture_is_disabled() {
        Python::initialize();
        Python::attach(|py| {
            for enabled in [false, true] {
                let mut owner = owner();
                if enabled {
                    owner.set_order_ambiguity_capture_v1(4).unwrap();
                }
                owner.inner.begin_bar_transaction(0).unwrap();
                let expected = owner.inner.order_ambiguity_snapshot().unwrap_err();
                let error = owner.order_ambiguity_snapshot_v1(py).unwrap_err();
                assert!(error.is_instance_of::<PyValueError>(py));
                assert!(error.to_string().contains(&expected));
                assert!(owner.set_order_ambiguity_capture_v1(4).is_err());
                owner.inner.abort_bar_transaction().unwrap();
                assert_eq!(
                    owner.order_ambiguity_snapshot_v1(py).unwrap().is_some(),
                    enabled,
                );
            }
        });
    }

    #[test]
    fn capture_limit_errors_are_delegated_to_the_existing_owner() {
        Python::initialize();
        Python::attach(|py| {
            for limit in [0, 65_537, usize::MAX] {
                let mut owner = owner();
                let expected = owner.inner.set_order_ambiguity_capture(limit).unwrap_err();
                let error = owner.set_order_ambiguity_capture_v1(limit).unwrap_err();
                assert!(error.is_instance_of::<PyValueError>(py));
                assert!(error.to_string().contains(&expected));
                assert!(owner.order_ambiguity_snapshot_v1(py).unwrap().is_none());
            }
        });
    }

    #[test]
    fn additive_capability_and_methods_use_the_existing_owner_and_frozen_versions() {
        Python::initialize();
        Python::attach(|py| {
            assert!(
                crate::capabilities(py)
                    .unwrap()
                    .get_item("native_event_order_ambiguity_history_v1")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
            assert_eq!(crate::api_version(), "0.4");
            assert_eq!(crate::core_abi_version(), "0.5");
            assert_eq!(crate::version(), env!("CARGO_PKG_VERSION"));
            let owner = Py::new(py, owner()).unwrap();
            for name in [
                "set_order_ambiguity_capture_v1",
                "order_ambiguity_snapshot_v1",
            ] {
                assert!(owner.bind(py).getattr(name).unwrap().is_callable());
            }
            assert!(
                owner
                    .bind(py)
                    .call_method0("order_ambiguity_snapshot_v1")
                    .unwrap()
                    .is_none()
            );
            owner
                .bind(py)
                .call_method1("set_order_ambiguity_capture_v1", (4_usize,))
                .unwrap();
            let payload = owner
                .bind(py)
                .call_method0("order_ambiguity_snapshot_v1")
                .unwrap();
            assert!(payload.is_exact_instance_of::<PyDict>());
        });
    }

    fn typed_request(
        profile: crate::execution::NativeOutputProfileV1,
    ) -> crate::NativeExecutionRequestCore {
        use quantbt_domain::commands::CommandTapeV5;
        use quantbt_domain::enums::{
            ActivationPolicy, CommandAction, OrderType, Side, TimeInForce,
        };
        use quantbt_domain::ids::{ExternalOrderId, SymbolId};
        let template = Arc::new(
            crate::execution::NativeExecutionTemplateV1::from_session(&owner().inner).unwrap(),
        );
        let commands = [i64::MIN, i64::MAX]
            .into_iter()
            .enumerate()
            .map(|(index, id)| quantbt_domain::OrderCommandV5 {
                action: CommandAction::Place,
                symbol: Some(SymbolId(0)),
                side: Some(Side::Buy),
                order_type: Some(OrderType::Market),
                tif: Some(TimeInForce::Gtc),
                reduce_only: false,
                external_id: ExternalOrderId(id),
                target_id: ExternalOrderId(-1),
                parent_id: ExternalOrderId(-1),
                group_id: -1,
                oco_id: -1,
                activation: Some(ActivationPolicy::Immediate),
                command_index: index as u32,
                qty: 1.0,
                limit_price: 0.0,
                stop_price: 0.0,
                expire_bar: None,
            })
            .collect();
        crate::NativeExecutionRequestCore {
            inner: Arc::new(
                crate::execution::NativeExecutionRequestV1::from_template(
                    template,
                    profile,
                    crate::execution::WorkloadPayloadV1::CommandTape(
                        CommandTapeV5::new(vec![0, 0, 2, 2], commands).unwrap(),
                    ),
                )
                .unwrap(),
            ),
        }
    }

    #[test]
    fn window_capability_and_setter_use_local_bounds_without_execution() {
        Python::initialize();
        Python::attach(|py| {
            let capabilities = crate::capabilities(py).unwrap();
            for capability in [
                "native_event_order_ambiguity_history_v1",
                "native_event_typed_order_ambiguity_v1",
                "native_event_order_ambiguity_window_v1",
            ] {
                assert!(
                    capabilities
                        .get_item(capability)
                        .unwrap()
                        .unwrap()
                        .extract::<bool>()
                        .unwrap()
                );
            }
            let owner = Py::new(py, owner()).unwrap();
            for value in [false, true] {
                assert!(
                    owner
                        .bind(py)
                        .call_method1(
                            "set_order_ambiguity_capture_window_v1",
                            (4_usize, value, 3_usize)
                        )
                        .is_err()
                );
                assert!(
                    owner
                        .bind(py)
                        .call_method1(
                            "set_order_ambiguity_capture_window_v1",
                            (4_usize, 1_usize, value)
                        )
                        .is_err()
                );
            }
            assert!(
                owner
                    .bind(py)
                    .call_method1(
                        "set_order_ambiguity_capture_window_v1",
                        (4_usize, 1.0_f64, 3_usize)
                    )
                    .is_err()
            );
            assert!(
                owner
                    .bind(py)
                    .call_method1(
                        "set_order_ambiguity_capture_window_v1",
                        (4_usize, 1_usize, 3.0_f64)
                    )
                    .is_err()
            );
            assert!(
                owner
                    .bind(py)
                    .call_method1(
                        "set_order_ambiguity_capture_window_v1",
                        (4_usize, -1_i64, 3_usize)
                    )
                    .is_err()
            );
            owner
                .bind(py)
                .call_method1(
                    "set_order_ambiguity_capture_window_v1",
                    (4_usize, 1_usize, 3_usize),
                )
                .unwrap();
            assert_eq!(owner.borrow(py).inner.next_bar(), 0);
            let before = owner
                .borrow(py)
                .order_ambiguity_snapshot_v1(py)
                .unwrap()
                .unwrap();
            assert_eq!(integer(&header(py, &before), "source_start_bar"), 2);
            assert_eq!(integer(&header(py, &before), "source_end_bar"), 4);
            assert_eq!(integer(&header(py, &before), "executed_end_bar"), 0);
            assert!(
                owner
                    .bind(py)
                    .call_method1(
                        "set_order_ambiguity_capture_window_v1",
                        (4_usize, 1_usize, 4_usize)
                    )
                    .is_err()
            );
            owner
                .bind(py)
                .call_method1("begin_fresh_at", (1_usize,))
                .unwrap();
            assert!(owner.borrow(py).order_ambiguity_snapshot_v1(py).is_err());
            let mut owner = owner.borrow_mut(py);
            owner.inner.step(1, &[], &[], &[], 0).unwrap();
            let partial = owner.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
            assert_eq!(integer(&header(py, &partial), "executed_end_bar"), 1);
            assert!(
                !header(py, &partial)
                    .get_item("complete")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
            owner.inner.step(2, &[], &[], &[], 0).unwrap();
            let complete = owner.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
            assert_eq!(integer(&header(py, &complete), "executed_end_bar"), 2);
            assert!(
                header(py, &complete)
                    .get_item("complete")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
        });
    }

    #[test]
    fn typed_builder_is_additive_immutable_exact_int_and_bounded() {
        Python::initialize();
        Python::attach(|py| {
            let request = Py::new(
                py,
                typed_request(crate::execution::NativeOutputProfileV1::Score),
            )
            .unwrap();
            let original = request.borrow(py).fingerprint();
            assert!(
                request
                    .bind(py)
                    .getattr("order_ambiguity_capture_limit")
                    .unwrap()
                    .is_none()
            );
            for value in [0_i64, -1, 65_537] {
                assert!(
                    request
                        .bind(py)
                        .call_method1("with_order_ambiguity_capture_v1", (value,))
                        .is_err()
                );
            }
            assert!(
                request
                    .bind(py)
                    .call_method1("with_order_ambiguity_capture_v1", (true,))
                    .is_err()
            );
            assert!(
                request
                    .bind(py)
                    .call_method1("with_order_ambiguity_capture_v1", (4.0_f64,))
                    .is_err()
            );
            let active = request
                .bind(py)
                .call_method1("with_order_ambiguity_capture_v1", (4_usize,))
                .unwrap();
            assert_eq!(
                active
                    .getattr("order_ambiguity_capture_limit")
                    .unwrap()
                    .extract::<usize>()
                    .unwrap(),
                4
            );
            assert_ne!(
                active
                    .getattr("fingerprint")
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                original
            );
            assert_eq!(request.borrow(py).fingerprint(), original);
            assert_eq!(request.borrow(py).order_ambiguity_capture_limit(), None);
            let runner = active.call_method0("new_runner").unwrap();
            assert!(
                runner
                    .getattr("order_ambiguity_snapshot_v1")
                    .unwrap()
                    .is_callable()
            );
            assert!(runner.call_method0("order_ambiguity_snapshot_v1").is_err());
        });
    }

    #[test]
    fn typed_runner_shared_emit_is_exact_owned_and_survives_reset_rebuild_close() {
        Python::initialize();
        Python::attach(|py| {
            for profile in [
                crate::execution::NativeOutputProfileV1::Score,
                crate::execution::NativeOutputProfileV1::Compact,
                crate::execution::NativeOutputProfileV1::Audit,
            ] {
                let plain = typed_request(profile);
                let active = crate::NativeExecutionRequestCore {
                    inner: Arc::new(
                        plain
                            .inner
                            .as_ref()
                            .clone()
                            .with_order_ambiguity_capture(4)
                            .unwrap(),
                    ),
                };
                let mut first = active.new_runner().unwrap();
                let mut independent = active.new_runner().unwrap();
                first.execute_result(py).unwrap();
                let native = first
                    .runner
                    .as_ref()
                    .unwrap()
                    .order_ambiguity_snapshot()
                    .unwrap()
                    .unwrap();
                let expected = emit(py, &native).unwrap();
                let retained = first.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
                assert_eq!(
                    integers(py, &retained).as_array(),
                    integers(py, &expected).as_array()
                );
                assert_eq!(integers(py, &retained).shape(), [2, 6]);
                assert_eq!(integers(py, &retained).as_array()[[0, 2]], i64::MIN);
                assert_eq!(integers(py, &retained).as_array()[[1, 2]], i64::MAX);
                assert_eq!(integer(&header(py, &retained), "source_start_bar"), 1);
                assert_eq!(integer(&header(py, &retained), "source_end_bar"), 4);
                assert!(independent.order_ambiguity_snapshot_v1(py).is_err());
                header(py, &retained).set_item("capture_limit", 99).unwrap();
                retained
                    .bind(py)
                    .set_item("integers", "caller replacement")
                    .unwrap();
                let detached = first.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
                assert_eq!(integer(&header(py, &detached), "capture_limit"), 4);
                first.reset("account_and_orders", 0).unwrap();
                assert!(first.order_ambiguity_snapshot_v1(py).is_err());
                first.execute_result(py).unwrap();
                first.reset("full_rebuild", 0).unwrap();
                assert!(first.order_ambiguity_snapshot_v1(py).is_err());
                first.execute_result(py).unwrap();
                let rebuilt = first.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
                assert_eq!(
                    integers(py, &rebuilt).as_array(),
                    integers(py, &detached).as_array()
                );
                independent.execute_result(py).unwrap();
                first.close();
                assert!(first.order_ambiguity_snapshot_v1(py).is_err());
                drop(first);
                assert_eq!(integers(py, &detached).shape(), [2, 6]);
                assert_eq!(integer(&header(py, &detached), "capture_limit"), 4);
                assert!(
                    independent
                        .order_ambiguity_snapshot_v1(py)
                        .unwrap()
                        .is_some()
                );
                let mut disabled = plain.new_runner().unwrap();
                disabled.execute_result(py).unwrap();
                assert!(disabled.order_ambiguity_snapshot_v1(py).unwrap().is_none());
            }
        });
    }

    #[test]
    fn typed_runner_unavailable_and_failed_owner_never_return_certified_zero() {
        Python::initialize();
        Python::attach(|py| {
            let plain = typed_request(crate::execution::NativeOutputProfileV1::Score);
            let active = crate::NativeExecutionRequestCore {
                inner: Arc::new(
                    plain
                        .inner
                        .as_ref()
                        .clone()
                        .with_order_ambiguity_capture(1)
                        .unwrap(),
                ),
            };
            let mut runner = active.new_runner().unwrap();
            assert!(runner.execute_result(py).is_err());
            assert!(runner.order_ambiguity_snapshot_v1(py).is_err());
            let owner = runner.runner.take().unwrap();
            assert!(runner.order_ambiguity_snapshot_v1(py).is_err());
            runner.runner = Some(owner);
            runner.reset("full_rebuild", 0).unwrap();
            assert!(runner.order_ambiguity_snapshot_v1(py).is_err());
            runner.close();
            assert!(runner.order_ambiguity_snapshot_v1(py).is_err());
        });
    }

    #[test]
    fn reused_work_capsule_preflight_invalidates_only_previous_snapshot() {
        Python::initialize();
        Python::attach(|py| {
            let plain = typed_request(crate::execution::NativeOutputProfileV1::Score);
            let active = crate::NativeExecutionRequestCore {
                inner: Arc::new(
                    plain
                        .inner
                        .as_ref()
                        .clone()
                        .with_order_ambiguity_capture(4)
                        .unwrap(),
                ),
            };
            let mut owner = active.new_runner().unwrap();
            let work = crate::execution_work_capture::NativeActualWorkCaptureCore::new(1).unwrap();
            crate::execution_runner_work::execute(&mut owner, py, Some(&work), |_| Ok(())).unwrap();
            let previous = owner.order_ambiguity_snapshot_v1(py).unwrap().unwrap();
            let generation = owner.runner.as_ref().unwrap().generation();
            assert!(
                crate::execution_runner_work::execute(&mut owner, py, Some(&work), |_| Ok(()))
                    .is_err()
            );
            assert!(owner.order_ambiguity_snapshot_v1(py).is_err());
            assert_eq!(owner.boundary_calls, 1);
            assert_eq!(owner.runner.as_ref().unwrap().generation(), generation);
            assert_eq!(integers(py, &previous).shape(), [2, 6]);
            owner.execute_result(py).unwrap();
            assert!(owner.order_ambiguity_snapshot_v1(py).unwrap().is_some());
        });
    }
}
