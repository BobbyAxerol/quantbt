use super::*;
use crate::{FullPreparedMarketCore, NativeIntrabarRequestCore, capabilities};
use numpy::{Element, IntoPyArray, PyArray3, PyArrayMethods, PyReadonlyArray1, ndarray::Array3};
use pyo3::types::PyAny;
use std::ffi::CString;
use std::sync::Arc;

const CELL: [i64; 7] = [1, 10, 1, 1, 1, 5, 1];
const POLICY: IntrabarEntryMarginPolicyV1 = IntrabarEntryMarginPolicyV1::PostEntryFeeV1;

#[test]
fn executed_outcomes_export_exact_shape_and_keep_compact_score_omitted() {
    Python::initialize();
    Python::attach(|py| {
        assert!(
            capabilities(py)
                .unwrap()
                .get_item("native_intrabar_executed_outcomes_v1")
                .unwrap()
                .unwrap()
                .extract::<bool>()
                .unwrap()
        );
        for profile in 0_u8..=2 {
            let kwargs = request_kwargs(py);
            kwargs.set_item("output_profile", profile).unwrap();
            kwargs.set_item("close_on_last_bar", true).unwrap();
            let request = decode_request(py, &kwargs).unwrap();
            let output = request.call_method0(py, "execute").unwrap();
            let payload = output.bind(py).cast::<PyDict>().unwrap();
            assert!(
                payload
                    .get_item("executed_action_membership_v1")
                    .unwrap()
                    .is_none()
            );
            assert!(
                payload
                    .get_item("executed_action_ids_u64")
                    .unwrap()
                    .is_none()
            );
            if profile != 2 {
                assert!(
                    payload
                        .get_item("executed_outcome_facts_v1")
                        .unwrap()
                        .is_none()
                );
                assert!(payload.get_item("executed_outcome_i64").unwrap().is_none());
                assert!(payload.get_item("executed_outcome_f64").unwrap().is_none());
                continue;
            }
            let header = item(payload, "executed_outcome_facts_v1");
            let header = header.cast::<PyDict>().unwrap();
            assert_eq!(
                item(header, "schema").extract::<String>().unwrap(),
                "quantbt.intrabar.executed_outcomes.v1"
            );
            assert_eq!(item(header, "event_count").extract::<u64>().unwrap(), 2);
            assert_eq!(
                item(header, "total_realized").extract::<f64>().unwrap(),
                0.0
            );
            assert!(!item(header, "invalid").extract::<bool>().unwrap());
            let integer = item(payload, "executed_outcome_i64");
            let integer = integer
                .extract::<numpy::PyReadonlyArray2<'_, i64>>()
                .unwrap();
            let financial = item(payload, "executed_outcome_f64");
            let financial = financial
                .extract::<numpy::PyReadonlyArray2<'_, f64>>()
                .unwrap();
            assert_eq!(integer.shape(), &[2, 4]);
            assert_eq!(financial.shape(), &[2, 6]);
            assert_eq!(integer.as_array().row(0).to_vec(), vec![0, 1, 0, 0]);
            assert_eq!(integer.as_array().row(1).to_vec(), vec![1, 1, 0, 1]);
            assert_eq!(financial.as_array()[(0, 3)], 0.4);
            assert_eq!(financial.as_array()[(1, 3)], 0.4);
        }
    });
}

#[test]
fn executed_outcomes_truncation_is_explicit_and_preserves_native_totals() {
    Python::initialize();
    Python::attach(|py| {
        let kwargs = request_kwargs(py);
        kwargs.set_item("output_profile", 2).unwrap();
        kwargs.set_item("audit_detail_limit", 1).unwrap();
        kwargs.set_item("close_on_last_bar", true).unwrap();
        let request = decode_request(py, &kwargs).unwrap();
        let output = request.call_method0(py, "execute").unwrap();
        let payload = output.bind(py).cast::<PyDict>().unwrap();
        let header = item(payload, "executed_outcome_facts_v1");
        let header = header.cast::<PyDict>().unwrap();
        assert_eq!(item(header, "retained_rows").extract::<u64>().unwrap(), 1);
        assert_eq!(item(header, "dropped_rows").extract::<u64>().unwrap(), 1);
        assert_eq!(item(payload, "fill_count").extract::<u64>().unwrap(), 2);
        assert_eq!(item(header, "total_fee").extract::<f64>().unwrap(), 0.8);
    });
}

#[test]
fn action_membership_capability_and_mtp_audit_retention_are_explicit() {
    Python::initialize();
    Python::attach(|py| {
        assert!(
            item(
                &capabilities(py).unwrap(),
                "native_intrabar_action_membership_v1"
            )
            .extract::<bool>()
            .unwrap()
        );
        for profile in 0_u8..=2 {
            for limit in [0_usize, 1, 100] {
                for empty in [false, true] {
                    let kwargs = request_kwargs(py);
                    kwargs.set_item("entry_margin_policy", 2).unwrap();
                    kwargs
                        .set_item("multi_tp_targets", tensor(py, (2, 1, 7)))
                        .unwrap();
                    kwargs.set_item("output_profile", profile).unwrap();
                    kwargs.set_item("audit_detail_limit", limit).unwrap();
                    kwargs.set_item("close_on_last_bar", true).unwrap();
                    if empty {
                        kwargs
                            .set_item("entry_side", PyArray1::from_vec(py, vec![0_i8; 2]))
                            .unwrap();
                    }
                    let request = decode_request(py, &kwargs).unwrap();
                    let output = request.call_method0(py, "execute").unwrap();
                    let payload = output.bind(py).cast::<PyDict>().unwrap();
                    if profile != 2 {
                        assert!(
                            payload
                                .get_item("executed_action_membership_v1")
                                .unwrap()
                                .is_none()
                        );
                        assert!(
                            payload
                                .get_item("executed_action_ids_u64")
                                .unwrap()
                                .is_none()
                        );
                        continue;
                    }
                    let header = item(payload, "executed_action_membership_v1");
                    let header = header.cast::<PyDict>().unwrap();
                    assert_eq!(header.len(), 7);
                    for (name, expected) in [
                        ("schema", "quantbt.intrabar.action_membership.v1"),
                        ("policy", "single_campaign_synchronous_v1"),
                        ("closure", "native_flat_fill_no_async_obligations_v1"),
                    ] {
                        assert_eq!(item(header, name).extract::<String>().unwrap(), expected);
                    }
                    let event_count = if empty { 0 } else { 2 };
                    let retained = limit.min(event_count);
                    assert_eq!(
                        item(header, "event_count").extract::<usize>().unwrap(),
                        event_count
                    );
                    assert_eq!(
                        item(header, "retained_rows").extract::<usize>().unwrap(),
                        retained
                    );
                    assert_eq!(
                        item(header, "dropped_rows").extract::<usize>().unwrap(),
                        event_count - retained
                    );
                    assert!(!item(header, "invalid").extract::<bool>().unwrap());
                    let ids = item(payload, "executed_action_ids_u64");
                    assert_eq!(
                        ids.getattr("dtype")
                            .unwrap()
                            .str()
                            .unwrap()
                            .to_str()
                            .unwrap(),
                        "uint64"
                    );
                    let ids = ids.extract::<PyReadonlyArray1<'_, u64>>().unwrap();
                    assert_eq!(ids.shape(), &[retained]);
                    assert_eq!(ids.as_slice().unwrap(), vec![1_u64; retained]);
                    assert_eq!(
                        array::<u64>(payload, "fill_campaign_id"),
                        vec![1_u64; retained]
                    );
                    let old = item(payload, "executed_outcome_facts_v1");
                    let old = old.cast::<PyDict>().unwrap();
                    for name in ["event_count", "retained_rows", "dropped_rows"] {
                        assert_eq!(
                            item(header, name).extract::<u64>().unwrap(),
                            item(old, name).extract::<u64>().unwrap()
                        );
                    }
                }
            }
        }
    });
}

#[test]
fn action_membership_export_preserves_huge_unsigned_ids_and_invalid_status() {
    Python::initialize();
    Python::attach(|py| {
        let kwargs = request_kwargs(py);
        kwargs.set_item("entry_margin_policy", 2).unwrap();
        kwargs
            .set_item("multi_tp_targets", tensor(py, (2, 1, 7)))
            .unwrap();
        kwargs.set_item("output_profile", 2).unwrap();
        kwargs.set_item("close_on_last_bar", true).unwrap();
        let request = decode_request(py, &kwargs).unwrap();
        let original = request.borrow(py).inner.execute_checked().unwrap();
        for ids in [[0, (1_u64 << 53) + 1], [(1_u64 << 63) + 1, u64::MAX]] {
            let mut result = original.clone();
            let facts = result.executed_outcomes.as_mut().unwrap();
            assert_eq!(facts.rows.len(), ids.len());
            for (row, action_id) in facts.rows.iter_mut().zip(ids) {
                row.action_id = action_id;
            }
            facts.invalid = true;
            let payload = PyDict::new(py);
            crate::intrabar_outcomes::append_payload(py, &payload, &result).unwrap();
            assert_eq!(array::<u64>(&payload, "executed_action_ids_u64"), ids);
            let header = item(&payload, "executed_action_membership_v1");
            assert!(
                item(header.cast::<PyDict>().unwrap(), "invalid")
                    .extract::<bool>()
                    .unwrap()
            );
            let integer = item(&payload, "executed_outcome_i64");
            let integer = integer
                .extract::<numpy::PyReadonlyArray2<'_, i64>>()
                .unwrap();
            assert_eq!(integer.shape(), &[2, 4]);
            assert_eq!(integer.as_array().row(0).to_vec(), vec![0, 1, 0, 0]);
            assert_eq!(integer.as_array().row(1).to_vec(), vec![1, 1, 0, 1]);
            let financial = item(&payload, "executed_outcome_f64");
            let financial = financial
                .extract::<numpy::PyReadonlyArray2<'_, f64>>()
                .unwrap();
            assert_eq!(financial.shape(), &[2, 6]);
            assert_eq!(financial.as_array()[(0, 3)], 0.4);
            assert_eq!(financial.as_array()[(1, 3)], 0.4);
        }
        for policy in [None, Some("foreign_policy_v1")] {
            let mut result = original.clone();
            result.multi_tp_policy_id = policy;
            let payload = PyDict::new(py);
            crate::intrabar_outcomes::append_payload(py, &payload, &result).unwrap();
            assert!(
                payload
                    .get_item("executed_action_membership_v1")
                    .unwrap()
                    .is_none()
            );
            assert!(
                payload
                    .get_item("executed_action_ids_u64")
                    .unwrap()
                    .is_none()
            );
        }
    });
}

#[test]
fn actual_entry_quota_errors_are_value_errors_with_and_without_work_capture() {
    Python::initialize();
    Python::attach(|py| {
        let kwargs = request_kwargs(py);
        kwargs
            .set_item("entry_size", PyArray1::from_vec(py, vec![9.9, 0.0]))
            .unwrap();
        kwargs.set_item("entry_margin_policy", 2).unwrap();
        let cell: [i64; 7] = [1, 10, 1, 0, 10, 1, 0];
        kwargs
            .set_item(
                "multi_tp_targets",
                Array3::from_shape_fn((2, 1, 7), |(_, _, field)| cell[field]).into_pyarray(py),
            )
            .unwrap();
        let request = decode_request(py, &kwargs).unwrap();
        let without = request.call_method0(py, "execute").unwrap_err();
        assert!(without.is_instance_of::<PyValueError>(py));
        assert!(without.to_string().contains("TARGET_OVERSUBSCRIPTION"));
        let captured = PyDict::new(py);
        captured
            .set_item(
                "work_capture",
                Py::new(
                    py,
                    crate::execution_work_capture::NativeActualWorkCaptureCore::new(1).unwrap(),
                )
                .unwrap(),
            )
            .unwrap();
        let with = request
            .call_method(py, "execute", (), Some(&captured))
            .unwrap_err();
        assert!(with.is_instance_of::<PyValueError>(py));
        assert_eq!(with.to_string(), without.to_string());
    });
}

fn tensor<'py>(py: Python<'py>, shape: (usize, usize, usize)) -> Bound<'py, PyArray3<i64>> {
    Array3::from_shape_fn(shape, |(_, _, field)| CELL[field % 7]).into_pyarray(py)
}

fn eval<'py>(py: Python<'py>, expression: &str) -> Bound<'py, PyAny> {
    let scope = PyDict::new(py);
    scope.set_item("np", py.import("numpy").unwrap()).unwrap();
    py.eval(&CString::new(expression).unwrap(), Some(&scope), None)
        .unwrap()
}

fn item<'py>(payload: &Bound<'py, PyDict>, name: &str) -> Bound<'py, PyAny> {
    payload.get_item(name).unwrap().unwrap()
}

fn array<T: Element + Copy>(payload: &Bound<'_, PyDict>, name: &str) -> Vec<T> {
    item(payload, name)
        .extract::<PyReadonlyArray1<'_, T>>()
        .unwrap()
        .as_slice()
        .unwrap()
        .to_vec()
}

// Preparation and decoding only: these fixtures never execute a financial session.
fn request_kwargs(py: Python<'_>) -> Bound<'_, PyDict> {
    let market = quantbt_engine::FullMarketData::new(
        vec![1, 2],
        vec![100.0; 2],
        vec![100.0; 2],
        vec![100.0; 2],
        vec![100.0; 2],
        vec![1.0; 2],
        vec![0.0; 2],
        vec![false; 2],
        1,
    )
    .unwrap();
    let kwargs = PyDict::new(py);
    kwargs
        .set_item(
            "prepared",
            Py::new(
                py,
                FullPreparedMarketCore {
                    inner: Arc::new(market),
                },
            )
            .unwrap(),
        )
        .unwrap();
    kwargs
        .set_item("entry_side", PyArray1::from_vec(py, vec![1_i8, 0]))
        .unwrap();
    kwargs
        .set_item("entry_size", PyArray1::from_vec(py, vec![10.0, 0.0]))
        .unwrap();
    kwargs
        .set_item("stop_value", PyArray1::from_vec(py, vec![90.0; 2]))
        .unwrap();
    for name in ["take_profit_value", "trailing_value"] {
        kwargs
            .set_item(name, PyArray1::from_vec(py, vec![f64::NAN; 2]))
            .unwrap();
    }
    for name in ["exit_long", "exit_short"] {
        kwargs
            .set_item(name, PyArray1::from_vec(py, vec![false; 2]))
            .unwrap();
    }
    for (name, value) in [
        ("initial_capital", 1000.0),
        ("leverage", 2.0),
        ("maintenance_ratio", 0.005),
        ("margin_buffer", 0.0),
        ("contract_size", 1.0),
        ("fee_rate", 0.0004),
        ("slippage_rate", 0.0),
        ("fixed_notional", 0.0),
        ("equity_fraction", 0.0),
        ("risk_fraction", 0.0),
        ("qty_step", 1.0),
        ("min_qty", 0.0),
        ("min_notional", 0.0),
        ("tick_size", 1.0),
    ] {
        kwargs.set_item(name, value).unwrap();
    }
    for (name, value) in [
        ("level_mode", 1_u8),
        ("sizing_mode", 1),
        ("bar_timestamp_semantics", 1),
        ("same_bar_policy", 4),
        ("take_profit_gap_policy", 1),
    ] {
        kwargs.set_item(name, value).unwrap();
    }
    kwargs.set_item("close_on_last_bar", false).unwrap();
    kwargs
}

fn decode_request<'py>(
    py: Python<'py>,
    kwargs: &Bound<'py, PyDict>,
) -> PyResult<Py<NativeIntrabarRequestCore>> {
    py.get_type::<NativeIntrabarRequestCore>()
        .call_method("from_prepared", (), Some(kwargs))?
        .extract()
        .map_err(Into::into)
}

fn terminal(active: bool) -> MultiTpTerminalV1 {
    MultiTpTerminalV1 {
        active,
        initial_lots: 10,
        remaining_lots: if active { 8 } else { 0 },
        runner_initial_lots: 2,
        unfilled_target_lots: vec![0, 2, 2, 2],
        active_target_lots: if active { vec![0, 2, 2, 2] } else { vec![0; 4] },
        target_prices: vec![110.0, 120.0, 130.0, 140.0],
    }
}

fn fill(campaign_id: u64, target_index: i16) -> IntrabarFillV1 {
    IntrabarFillV1 {
        bar: 1,
        sequence: 0,
        side: -1,
        qty: 2.0,
        price: 110.0,
        fee: 0.088,
        reason: 6,
        ambiguity: false,
        same_bar_policy: 4,
        campaign_id,
        target_index,
    }
}

#[test]
fn cell_decodes_existing_exact_level_quantity_and_rounding_types() {
    for (kind, numerator, denominator, expected) in [
        (0, i64::MAX, 1, LevelSpecV1::AbsoluteTicks(i64::MAX)),
        (1, 10, 1, LevelSpecV1::DistanceTicks(10)),
        (
            2,
            1,
            10,
            LevelSpecV1::Fraction {
                numerator: 1,
                denominator: 10,
            },
        ),
    ] {
        let target = decode_cell([kind, numerator, denominator, 0, 2, 1, 0]).unwrap();
        assert_eq!(target.level, expected);
        assert_eq!(target.quantity, QuantitySpecV1::FixedLots(2));
        assert_eq!(target.rounding, RoundingMode::Exact);
    }
    for (code, expected) in [
        (0, RoundingMode::Exact),
        (1, RoundingMode::Floor),
        (2, RoundingMode::Ceiling),
        (3, RoundingMode::TowardZero),
        (4, RoundingMode::HalfEven),
    ] {
        let target = decode_cell([2, 1, 10, 1, 1, 5, code]).unwrap();
        assert_eq!(
            target.quantity,
            QuantitySpecV1::Share {
                numerator: 1,
                denominator: 5
            }
        );
        assert_eq!(target.rounding, expected);
    }
}

#[test]
fn cell_rejects_unknown_tags_and_noncanonical_unused_denominators() {
    for (field, value) in [(0, -1), (0, 3), (3, -1), (3, 2), (6, -1), (6, 5)] {
        let mut cell = CELL;
        cell[field] = value;
        assert!(decode_cell(cell).is_err(), "field={field}, value={value}");
    }
    for kind in [0, 1] {
        assert!(decode_cell([kind, 10, 2, 1, 1, 5, 1]).is_err());
    }
    assert!(decode_cell([1, 10, 1, 0, 1, 2, 1]).is_err());
}

#[test]
fn tensor_requires_explicit_post_entry_fee_policy() {
    Python::initialize();
    Python::attach(|py| {
        let values = tensor(py, (2, 1, 7));
        let error = decode_targets(
            values.readonly(),
            2,
            IntrabarEntryMarginPolicyV1::LegacyPreFeeV1,
        )
        .unwrap_err();
        assert!(error.is_instance_of::<PyValueError>(py));
        assert!(error.to_string().contains("entry_margin_policy=2"));
        assert!(decode_targets(values.readonly(), 2, POLICY).is_ok());
    });
}

#[test]
fn tensor_rejects_mismatched_bars_width_fields_and_empty_rows() {
    Python::initialize();
    Python::attach(|py| {
        for (shape, bars) in [
            ((1, 1, 7), 2),
            ((2, 0, 7), 2),
            ((2, 65, 7), 2),
            ((2, 1, 6), 2),
            ((2, 1, 8), 2),
            ((0, 1, 7), 0),
        ] {
            assert!(decode_targets(tensor(py, shape).readonly(), bars, POLICY).is_err());
        }
    });
}

#[test]
fn tensor_accepts_one_through_64_targets_without_hypothetical_entry_quotas() {
    Python::initialize();
    Python::attach(|py| {
        for width in [1, 4, 64] {
            let cell = [1, 10, 1, 0, i64::MAX, 1, 1];
            let values =
                Array3::from_shape_fn((2, width, 7), |(_, _, field)| cell[field]).into_pyarray(py);
            assert!(decode_targets(values.readonly(), 2, POLICY).is_ok());
        }
    });
}

#[test]
fn tensor_delegates_count_and_share_domains_to_existing_core_plan() {
    Python::initialize();
    Python::attach(|py| {
        for cell in [
            [1, 0, 1, 1, 1, 5, 1],
            [1, -1, 1, 1, 1, 5, 1],
            [2, 1, 0, 1, 1, 5, 1],
            [2, 1, -1, 1, 1, 5, 1],
            [1, 10, 1, 0, 0, 1, 1],
            [1, 10, 1, 0, i64::MIN, 1, 1],
            [1, 10, 1, 1, 0, 5, 1],
            [1, 10, 1, 1, 1, 0, 1],
            [1, 10, 1, 1, -1, 5, 1],
            [1, 10, 1, 1, 1, -5, 1],
            [1, 10, 1, 1, 6, 5, 1],
        ] {
            let values =
                Array3::from_shape_fn((1, 1, 7), |(_, _, field)| cell[field]).into_pyarray(py);
            assert!(
                decode_targets(values.readonly(), 1, POLICY).is_err(),
                "{cell:?}"
            );
        }
        let cell = [1, 10, 1, 1, 3, 5, 1];
        let values = Array3::from_shape_fn((1, 2, 7), |(_, _, field)| cell[field]).into_pyarray(py);
        assert!(decode_targets(values.readonly(), 1, POLICY).is_err());
    });
}

#[test]
fn tensor_reports_exact_bar_and_target_for_bad_transport_cell() {
    Python::initialize();
    Python::attach(|py| {
        let values = Array3::from_shape_fn((2, 2, 7), |(bar, target, field)| {
            if (bar, target, field) == (1, 1, 6) {
                5
            } else {
                CELL[field]
            }
        })
        .into_pyarray(py);
        let error = decode_targets(values.readonly(), 2, POLICY).unwrap_err();
        assert!(
            error
                .to_string()
                .contains("multi_tp_targets[1, 1]: rounding")
        );
    });
}

#[test]
fn ndarray_extraction_refuses_dtype_rank_and_array_protocol_coercion() {
    Python::initialize();
    Python::attach(|py| {
        let kwargs = request_kwargs(py);
        kwargs.set_item("entry_margin_policy", 2).unwrap();
        for expression in [
            "[[[1, 10, 1, 1, 1, 5, 1]]]",
            "np.ones((1, 1, 7), dtype=np.float64)",
            "np.ones((1, 1, 7), dtype=np.bool_)",
            "np.ones((1, 1, 7), dtype=np.int32)",
            "np.ones((1, 1, 7), dtype=np.uint64)",
            "np.ones((1, 1, 7), dtype=object)",
            "np.ones((1, 1, 7), dtype=np.dtype('int64').newbyteorder('S'))",
            "np.ones((1, 7), dtype=np.int64)",
            "np.ones((1, 1, 1, 7), dtype=np.int64)",
            "type('ArrayLike', (), {'__array__': lambda self: np.ones((1, 1, 7), dtype=np.int64)})()",
        ] {
            let values = eval(py, expression);
            assert!(
                values.extract::<PyReadonlyArray3<'_, i64>>().is_err(),
                "{expression}"
            );
            kwargs.set_item("multi_tp_targets", &values).unwrap();
            assert!(decode_request(py, &kwargs).is_err(), "{expression}");
        }
    });
}

#[test]
fn tensor_handles_aligned_strides_fortran_order_and_readonly_views() {
    Python::initialize();
    Python::attach(|py| {
        for expression in [
            "np.asfortranarray(np.tile([1, 10, 1, 1, 1, 5, 1], (2, 2, 1)))",
            "np.tile([1, 10, 1, 1, 1, 5, 1], (4, 4, 1))[::2, ::2, :]",
            "np.tile([1, 10, 1, 1, 1, 5, 1], (2, 2, 1))[::-1, ::-1, :]",
            "np.tile([1, 5, 1, 1, 1, 10, 1], (2, 2, 1))[:, :, ::-1]",
            "np.broadcast_to(np.array([1, 10, 1, 1, 1, 5, 1], dtype=np.int64), (2, 2, 7))",
        ] {
            let values = eval(py, expression);
            assert!(
                decode_targets(values.extract().unwrap(), 2, POLICY).is_ok(),
                "{expression}"
            );
        }
    });
}

#[test]
fn tensor_rejects_unaligned_storage_before_creating_rust_view() {
    Python::initialize();
    Python::attach(|py| {
        let values = eval(
            py,
            "np.ndarray((1, 1, 7), dtype=np.int64, buffer=bytearray(57), offset=1)",
        );
        let values = values.extract::<PyReadonlyArray3<'_, i64>>().unwrap();
        assert!(!values.is_aligned());
        let error = decode_targets(values, 1, POLICY).unwrap_err();
        assert!(error.is_instance_of::<PyValueError>(py));
        assert!(error.to_string().contains("aligned int64 storage"));
    });
}

#[test]
fn ffi_advertises_schema_one_and_new_optional_keyword_last() {
    Python::initialize();
    Python::attach(|py| {
        assert_eq!(NativeIntrabarRequestCore::multi_tp_schema_version(), 1);
        assert!(
            item(&capabilities(py).unwrap(), "native_intrabar_multi_tp_v1")
                .extract::<bool>()
                .unwrap()
        );
        let signature = py
            .get_type::<NativeIntrabarRequestCore>()
            .getattr("from_prepared")
            .unwrap()
            .getattr("__text_signature__")
            .unwrap()
            .extract::<String>()
            .unwrap();
        assert!(
            signature.ends_with(", *, multi_tp_targets=None, risk_order_policy=1)"),
            "{signature}"
        );
    });
}

#[test]
fn ffi_risk_order_policy_is_optin_versioned_and_keeps_legacy_identity() {
    Python::initialize();
    Python::attach(|py| {
        assert_eq!(
            NativeIntrabarRequestCore::risk_order_policy_schema_version(),
            1
        );
        assert!(
            item(
                &capabilities(py).unwrap(),
                "native_intrabar_ordered_risk_v1"
            )
            .extract::<bool>()
            .unwrap()
        );
        let kwargs = request_kwargs(py);
        let legacy = decode_request(py, &kwargs).unwrap();
        kwargs.set_item("risk_order_policy", 1).unwrap();
        let explicit = decode_request(py, &kwargs).unwrap();
        assert_eq!(
            legacy.borrow(py).fingerprint(),
            explicit.borrow(py).fingerprint()
        );
        kwargs.set_item("risk_order_policy", 2).unwrap();
        assert!(decode_request(py, &kwargs).is_err());
        kwargs.set_item("entry_margin_policy", 2).unwrap();
        let ordered = decode_request(py, &kwargs).unwrap();
        assert_ne!(
            legacy.borrow(py).fingerprint(),
            ordered.borrow(py).fingerprint()
        );
        assert_eq!(
            ordered.borrow(py).risk_order_policy_id(),
            "chronological_path_v1"
        );
        let payload = ordered.borrow(py).execute(py, None).unwrap();
        let payload = payload.bind(py);
        assert_eq!(
            item(payload, "risk_order_policy")
                .extract::<String>()
                .unwrap(),
            "chronological_path_v1"
        );
        kwargs.set_item("same_bar_policy", 1).unwrap();
        assert!(decode_request(py, &kwargs).is_err());
        kwargs.set_item("risk_order_policy", 3).unwrap();
        assert!(decode_request(py, &kwargs).is_err());
    });
}

#[test]
fn ffi_none_preserves_legacy_and_explicit_margin_policy_identity() {
    Python::initialize();
    Python::attach(|py| {
        for policy in [1_u8, 2] {
            let kwargs = request_kwargs(py);
            let prepared = item(&kwargs, "prepared")
                .extract::<Py<FullPreparedMarketCore>>()
                .unwrap();
            use quantbt_execution::intrabar::*;
            let baseline = IntrabarRequestV1::new(
                Arc::clone(&prepared.borrow(py).inner),
                IntrabarIntentV1::new(
                    vec![1, 0],
                    vec![10.0, 0.0],
                    vec![90.0; 2],
                    vec![f64::NAN; 2],
                    vec![f64::NAN; 2],
                    vec![false; 2],
                    vec![false; 2],
                    INTRABAR_LEVEL_ABSOLUTE_PRICE,
                )
                .unwrap(),
                IntrabarAccountConfigV1::new(
                    1000.0,
                    2.0,
                    0.005,
                    0.0,
                    1.0,
                    0.0004,
                    0.0,
                    INTRABAR_SIZING_UNITS,
                    0.0,
                    0.0,
                    0.0,
                    1.0,
                    0.0,
                    0.0,
                    1.0,
                )
                .unwrap(),
                IntrabarContractConfigV1::new(1, 4, 1, false).unwrap(),
                None,
                IntrabarOutputProfileV1::Compact,
                250000,
            )
            .unwrap();
            let baseline = if policy == 2 {
                baseline.with_entry_margin_policy(POLICY).unwrap()
            } else {
                baseline
            };
            if policy == 2 {
                kwargs.set_item("entry_margin_policy", policy).unwrap();
            }
            let omitted = decode_request(py, &kwargs).unwrap();
            kwargs.set_item("multi_tp_targets", py.None()).unwrap();
            let disabled = decode_request(py, &kwargs).unwrap();
            assert_eq!(
                disabled.borrow(py).fingerprint(),
                baseline.fingerprint_hex()
            );
            assert_eq!(
                omitted.borrow(py).fingerprint(),
                disabled.borrow(py).fingerprint()
            );
            assert_eq!(
                disabled.borrow(py).entry_margin_policy_id(),
                if policy == 1 {
                    "legacy_pre_fee_v1"
                } else {
                    "post_entry_fee_v1"
                }
            );
        }
    });
}

#[test]
fn ffi_optin_requires_policy_two_and_freezes_target_identity() {
    Python::initialize();
    Python::attach(|py| {
        let kwargs = request_kwargs(py);
        let baseline = decode_request(py, &kwargs)
            .unwrap()
            .borrow(py)
            .fingerprint();
        let targets = tensor(py, (2, 1, 7));
        kwargs.set_item("multi_tp_targets", &targets).unwrap();
        let error = decode_request(py, &kwargs).unwrap_err();
        assert!(error.to_string().contains("entry_margin_policy=2"));
        kwargs.set_item("entry_margin_policy", 2).unwrap();
        let request = decode_request(py, &kwargs).unwrap();
        let before = request.borrow(py).fingerprint();
        assert_ne!(before, baseline);
        assert_eq!(
            request.borrow(py).entry_margin_policy_id(),
            "post_entry_fee_v1"
        );
        targets
            .call_method1("__setitem__", ((1, 0, 1), 20))
            .unwrap();
        assert_eq!(request.borrow(py).fingerprint(), before);
        let changed = decode_request(py, &kwargs).unwrap();
        assert_ne!(changed.borrow(py).fingerprint(), before);
        kwargs.set_item("multi_tp_targets", py.None()).unwrap();
        kwargs.set_item("entry_margin_policy", 1).unwrap();
        assert_eq!(
            decode_request(py, &kwargs)
                .unwrap()
                .borrow(py)
                .fingerprint(),
            baseline
        );
    });
}

#[test]
fn ffi_rejects_unsupported_profile_scalar_tp_and_missing_stop_during_decode() {
    Python::initialize();
    Python::attach(|py| {
        for (name, value) in [("qty_step", 0_u8), ("tick_size", 0), ("same_bar_policy", 1)] {
            let kwargs = request_kwargs(py);
            kwargs.set_item("entry_margin_policy", 2).unwrap();
            kwargs
                .set_item("multi_tp_targets", tensor(py, (2, 1, 7)))
                .unwrap();
            kwargs.set_item(name, value).unwrap();
            assert!(decode_request(py, &kwargs).is_err(), "{name}");
        }
        for (name, value) in [("take_profit_value", 110.0), ("stop_value", f64::NAN)] {
            let kwargs = request_kwargs(py);
            kwargs.set_item("entry_margin_policy", 2).unwrap();
            kwargs
                .set_item("multi_tp_targets", tensor(py, (2, 1, 7)))
                .unwrap();
            kwargs
                .set_item(name, PyArray1::from_vec(py, vec![value; 2]))
                .unwrap();
            assert!(decode_request(py, &kwargs).is_err(), "{name}");
        }
    });
}

#[test]
fn disabled_export_keeps_old_keys_values_and_object_identity() {
    Python::initialize();
    Python::attach(|py| {
        let payload = PyDict::new(py);
        let sentinel = PyArray1::from_vec(py, vec![7_i64, 9]);
        payload.set_item("fill_bar", &sentinel).unwrap();
        payload
            .set_item("request_fingerprint", "legacy-identity")
            .unwrap();
        append_payload(
            py,
            &payload,
            None,
            Some(&terminal(true)),
            None,
            &[fill(99, 0)],
        )
        .unwrap();
        assert_eq!(payload.len(), 2);
        assert!(item(&payload, "fill_bar").is(&sentinel));
        assert_eq!(
            item(&payload, "request_fingerprint")
                .extract::<String>()
                .unwrap(),
            "legacy-identity"
        );
    });
}

#[test]
fn export_preserves_exact_unsigned_campaign_ids_and_signed_target_indices() {
    Python::initialize();
    Python::attach(|py| {
        let payload = PyDict::new(py);
        let fills = [
            fill((1_u64 << 53) + 1, -1),
            fill(u64::MAX, 63),
            fill(42, 0),
            fill(42, -1),
        ];
        append_payload(
            py,
            &payload,
            Some("intrabar_multi_tp_v1"),
            None,
            None,
            &fills,
        )
        .unwrap();
        assert_eq!(payload.len(), 5);
        assert_eq!(
            item(&payload, "multi_tp_policy_id")
                .extract::<String>()
                .unwrap(),
            "intrabar_multi_tp_v1"
        );
        assert_eq!(
            array::<u64>(&payload, "fill_campaign_id"),
            vec![(1_u64 << 53) + 1, u64::MAX, 42, 42]
        );
        assert_eq!(
            array::<i16>(&payload, "fill_target_index"),
            vec![-1, 63, 0, -1]
        );
        assert!(item(&payload, "multi_tp_terminal").is_none());
        assert!(item(&payload, "multi_tp_liquidation").is_none());
        assert!(!payload.contains("fill_residual_lots").unwrap());
        assert!(!payload.contains("fill_remaining_lots").unwrap());
    });
}

#[test]
fn export_preserves_final_active_and_closed_residual_witnesses_without_fills() {
    Python::initialize();
    Python::attach(|py| {
        for active in [true, false] {
            let source = terminal(active);
            let payload = PyDict::new(py);
            append_payload(
                py,
                &payload,
                Some("intrabar_multi_tp_v1"),
                Some(&source),
                None,
                &[],
            )
            .unwrap();
            let witness = item(&payload, "multi_tp_terminal")
                .cast_into::<PyDict>()
                .unwrap();
            assert_eq!(witness.len(), 7);
            assert_eq!(item(&witness, "active").extract::<bool>().unwrap(), active);
            for (name, expected) in [
                ("initial_lots", 10),
                ("remaining_lots", if active { 8 } else { 0 }),
                ("runner_initial_lots", 2),
            ] {
                assert_eq!(item(&witness, name).extract::<i64>().unwrap(), expected);
            }
            assert_eq!(
                array::<i64>(&witness, "unfilled_target_lots"),
                source.unfilled_target_lots
            );
            assert_eq!(
                array::<i64>(&witness, "active_target_lots"),
                source.active_target_lots
            );
            assert_eq!(
                array::<f64>(&witness, "target_prices"),
                source.target_prices
            );
            assert!(array::<u64>(&payload, "fill_campaign_id").is_empty());
            assert!(array::<i16>(&payload, "fill_target_index").is_empty());
        }
    });
}

#[test]
fn export_copies_liquidation_witness_without_recalculating_accounting() {
    Python::initialize();
    Python::attach(|py| {
        let source = IntrabarMultiTpLiquidationV1 {
            bar: 7,
            reference_price: 99.72299168975,
            pre_fill_equity: 2.5,
            maintenance_margin: 9.5,
            post_fill_equity: 810.0,
            zero_equity_adjustment: -810.0,
        };
        let payload = PyDict::new(py);
        append_payload(
            py,
            &payload,
            Some("intrabar_multi_tp_v1"),
            None,
            Some(&source),
            &[],
        )
        .unwrap();
        let witness = item(&payload, "multi_tp_liquidation")
            .cast_into::<PyDict>()
            .unwrap();
        assert_eq!(witness.len(), 6);
        assert_eq!(item(&witness, "bar").extract::<i64>().unwrap(), source.bar);
        for (name, expected) in [
            ("reference_price", source.reference_price),
            ("pre_fill_equity", source.pre_fill_equity),
            ("maintenance_margin", source.maintenance_margin),
            ("post_fill_equity", source.post_fill_equity),
            ("zero_equity_adjustment", source.zero_equity_adjustment),
        ] {
            assert_eq!(item(&witness, name).extract::<f64>().unwrap(), expected);
        }
    });
}

#[test]
fn export_arrays_are_detached_from_native_witnesses_and_later_exports() {
    Python::initialize();
    Python::attach(|py| {
        let source = terminal(true);
        let fills = [fill(123, 2)];
        let first = PyDict::new(py);
        append_payload(
            py,
            &first,
            Some("intrabar_multi_tp_v1"),
            Some(&source),
            None,
            &fills,
        )
        .unwrap();
        let witness = item(&first, "multi_tp_terminal")
            .cast_into::<PyDict>()
            .unwrap();
        for name in [
            "unfilled_target_lots",
            "active_target_lots",
            "target_prices",
        ] {
            item(&witness, name)
                .call_method1("__setitem__", (0, 999))
                .unwrap();
        }
        item(&first, "fill_campaign_id")
            .call_method1("__setitem__", (0, 999))
            .unwrap();
        item(&first, "fill_target_index")
            .call_method1("__setitem__", (0, 9))
            .unwrap();
        let second = PyDict::new(py);
        append_payload(
            py,
            &second,
            Some("intrabar_multi_tp_v1"),
            Some(&source),
            None,
            &fills,
        )
        .unwrap();
        let witness = item(&second, "multi_tp_terminal")
            .cast_into::<PyDict>()
            .unwrap();
        assert_eq!(
            array::<i64>(&witness, "unfilled_target_lots"),
            source.unfilled_target_lots
        );
        assert_eq!(
            array::<i64>(&witness, "active_target_lots"),
            source.active_target_lots
        );
        assert_eq!(
            array::<f64>(&witness, "target_prices"),
            source.target_prices
        );
        assert_eq!(array::<u64>(&second, "fill_campaign_id"), vec![123]);
        assert_eq!(array::<i16>(&second, "fill_target_index"), vec![2]);
    });
}
