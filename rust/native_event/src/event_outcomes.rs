//! Detached snapshot only; attribution and financial mutation stay engine-owned.
use numpy::{PyArray2, ndarray::Array2};
use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_engine::session::EventOutcomeSnapshotV1;
use quantbt_execution::chronological::NativeChronologicalTemplateV2;
use quantbt_execution::{AccountModelV1, InstrumentTableV1};

use super::FullReactiveSessionCore;

pub(super) fn snapshot(
    owner: &FullReactiveSessionCore,
    py: Python<'_>,
) -> PyResult<Option<Py<PyDict>>> {
    owner
        .inner
        .executed_outcome_snapshot()
        .map_err(pyo3::exceptions::PyValueError::new_err)?
        .map(|snapshot| {
            let (scope, calendar) =
                binding(owner).map_err(pyo3::exceptions::PyValueError::new_err)?;
            let payload = emit(py, snapshot, &scope, &calendar)?;
            if owner.inner.owned_execution_view_v1().is_some() {
                let bound = payload
                    .bind(py)
                    .get_item("header")?
                    .unwrap()
                    .cast_into::<PyDict>()?;
                let binding = crate::owned_execution::binding(owner, py)?;
                bound.update(binding.as_mapping())?;
            }
            if let Some(rate) = owner.inner.forced_closeout_fee_v1() {
                let bound = payload
                    .bind(py)
                    .get_item("header")?
                    .unwrap()
                    .cast_into::<PyDict>()?;
                bound.set_item("schema", crate::forced_closeout::OUTCOME_SCHEMA)?;
                bound.set_item("closeout_fee_rate", rate)?;
                if let Some(w) = owner.inner.forced_closeout_witness_v1() {
                    crate::forced_closeout::validate(w, owner.inner.market.n_symbols)?;
                    bound.set_item("closeout", crate::forced_closeout::encode(py, w)?)?;
                } else {
                    bound.set_item("closeout", py.None())?;
                }
            } else if let Some(rate) = owner.inner.capacity_closeout_fee_v2() {
                let bound = payload
                    .bind(py)
                    .get_item("header")?
                    .unwrap()
                    .cast_into::<PyDict>()?;
                bound.set_item("schema", crate::capacity_closeout::OUTCOME_SCHEMA)?;
                bound.set_item("capacity_closeout_fee_rate", rate)?;
                if let Some(progress) = owner
                    .inner
                    .capacity_closeout_progress_v2()
                    .map_err(pyo3::exceptions::PyValueError::new_err)?
                {
                    bound.set_item(
                        "capacity_closeout",
                        crate::capacity_closeout::encode(py, &progress)?,
                    )?;
                } else {
                    bound.set_item("capacity_closeout", py.None())?;
                }
            }
            Ok(payload)
        })
        .transpose()
}

pub(super) fn binding(owner: &FullReactiveSessionCore) -> Result<(String, String), String> {
    let session = &owner.inner;
    let (start, end) = session.market_range();
    let profile = session
        .chronological_profile()
        .ok_or("native outcomes require V4 clocks")?;
    let instruments = InstrumentTableV1::sequential(
        session.contract_sizes.to_vec(),
        session.leverages.to_vec(),
        session.fee_rates.to_vec(),
    )?;
    let account = AccountModelV1::new(
        session.initial_capital,
        session.maintenance_ratio,
        session.slippage,
        session.use_funding,
    )?;
    let template = NativeChronologicalTemplateV2::new_window(
        std::sync::Arc::clone(&session.market),
        start,
        end,
        instruments,
        account,
        profile.clone(),
        session
            .chronological_minimum_notionals()
            .ok_or("native outcome minima missing")?
            .to_vec(),
    )?;
    let calendar = quantbt_domain::trace_v2::clock_identity_hash_v2(
        b"QBT-EVENT-OUTCOME-CALENDAR-V1\0",
        &session.market.timestamps_ns[start..end],
    )
    .hex();
    let scope = session.owned_execution_view_v1().map_or_else(
        || template.fingerprint_hex(),
        |state| quantbt_execution::chronological::owned_outcome_scope_v2(&template, state),
    );
    let scope = session
        .forced_closeout_fee_v1()
        .map_or(scope.clone(), |rate| {
            quantbt_execution::chronological::forced_closeout_outcome_scope_v1(&scope, rate)
        });
    let scope = session
        .capacity_closeout_fee_v2()
        .map_or(scope.clone(), |rate| {
            quantbt_execution::chronological::capacity_closeout_outcome_scope_v2(&scope, rate)
        });
    Ok((scope, calendar))
}

fn emit(
    py: Python<'_>,
    snapshot: EventOutcomeSnapshotV1,
    scope: &str,
    calendar: &str,
) -> PyResult<Py<PyDict>> {
    if snapshot.rows.len() != snapshot.retained_rows
        || snapshot.retained_rows > snapshot.capture_limit
        || snapshot.capture_limit > quantbt_engine::session::EVENT_OUTCOME_ROW_LIMIT_V1
        || snapshot.terminal_positions.len() != snapshot.terminal_unrealized.len()
        || snapshot
            .dropped_rows
            .checked_add(snapshot.retained_rows as u64)
            != Some(snapshot.event_count)
    {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "native outcome snapshot shape or coverage mismatch",
        ));
    }
    let header = PyDict::new(py);
    header.set_item("schema", "quantbt.native_event.executed_outcomes.v1")?;
    header.set_item("native_scope_identity", scope)?;
    header.set_item("native_calendar_identity", calendar)?;
    header.set_item("capture_limit", snapshot.capture_limit)?;
    header.set_item("bar_count", snapshot.bar_count)?;
    header.set_item("processed_bar", snapshot.processed_bar)?;
    header.set_item("complete", snapshot.complete)?;
    header.set_item("initial_equity", snapshot.initial_equity)?;
    header.set_item("terminal_equity", snapshot.terminal_equity)?;
    header.set_item("terminal_positions", snapshot.terminal_positions)?;
    header.set_item("terminal_unrealized", snapshot.terminal_unrealized)?;
    header.set_item("total_realized", snapshot.total_realized)?;
    header.set_item("total_fee", snapshot.total_fee)?;
    header.set_item("total_funding", snapshot.total_funding)?;
    header.set_item(
        "total_account_adjustment",
        snapshot.total_account_adjustment,
    )?;
    header.set_item(
        "total_terminated_unrealized",
        snapshot.total_terminated_unrealized,
    )?;
    header.set_item("fill_count", snapshot.fill_count)?;
    header.set_item("event_count", snapshot.event_count)?;
    header.set_item("retained_rows", snapshot.retained_rows)?;
    header.set_item("dropped_rows", snapshot.dropped_rows)?;
    header.set_item("invalid", snapshot.invalid)?;
    header.set_item("non_fill_liquidation", snapshot.non_fill_liquidation)?;
    let mut integer = Vec::with_capacity(snapshot.rows.len() * 5);
    let mut financial = Vec::with_capacity(snapshot.rows.len() * 8);
    for fact in &snapshot.rows {
        let sequence = i64::try_from(fact.sequence).map_err(|_| {
            pyo3::exceptions::PyOverflowError::new_err("native outcome sequence exceeds int64")
        })?;
        let bar = i64::try_from(fact.bar).map_err(|_| {
            pyo3::exceptions::PyOverflowError::new_err("native outcome bar exceeds int64")
        })?;
        integer.extend_from_slice(&[
            sequence,
            bar,
            i64::from(fact.kind),
            fact.symbol,
            fact.fill_index,
        ]);
        financial.extend_from_slice(&[
            fact.position_before,
            fact.position_after,
            fact.signed_quantity,
            fact.price,
            fact.realized_delta,
            fact.fee,
            fact.funding_cost,
            fact.account_adjustment,
        ]);
    }
    let rows = snapshot.rows.len();
    let integer = Array2::from_shape_vec((rows, 5), integer)
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
    let financial = Array2::from_shape_vec((rows, 8), financial)
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
    let result = PyDict::new(py);
    result.set_item("header", header)?;
    result.set_item("integers", PyArray2::from_owned_array(py, integer))?;
    result.set_item("financial", PyArray2::from_owned_array(py, financial))?;
    Ok(result.unbind())
}

#[cfg(test)]
mod tests {
    use super::*;
    use numpy::{PyReadonlyArray2, PyUntypedArrayMethods};
    use quantbt_engine::session::chronology::{ChronologicalOHLCV1, ModeledPathV1};
    use quantbt_engine::session::{EventOutcomeFactV1, FullMarketData, FullSession};
    use std::sync::Arc;

    fn sample() -> EventOutcomeSnapshotV1 {
        EventOutcomeSnapshotV1 {
            capture_limit: 4,
            bar_count: 3,
            processed_bar: 2,
            complete: true,
            initial_equity: 1000.0,
            terminal_equity: 1009.916,
            terminal_positions: vec![0.0],
            terminal_unrealized: vec![0.0],
            total_realized: 10.0,
            total_fee: 0.084,
            total_funding: 0.0,
            total_account_adjustment: 0.0,
            total_terminated_unrealized: 0.0,
            fill_count: 1,
            event_count: 1,
            retained_rows: 1,
            dropped_rows: 0,
            invalid: false,
            non_fill_liquidation: false,
            rows: vec![EventOutcomeFactV1 {
                sequence: (1_u64 << 53) + 1,
                bar: 2,
                kind: 0,
                symbol: 0,
                fill_index: 0,
                position_before: 1.0,
                position_after: 0.0,
                signed_quantity: -1.0,
                price: 110.0,
                realized_delta: 10.0,
                fee: 0.044,
                funding_cost: 0.0,
                account_adjustment: 0.0,
            }],
        }
    }

    fn owner_with_clock(offset: i64) -> FullReactiveSessionCore {
        let market = FullMarketData::new(
            vec![10 + offset, 20 + offset],
            vec![100.0; 2],
            vec![100.0; 2],
            vec![100.0; 2],
            vec![100.0; 2],
            vec![0.0; 2],
            vec![0.0; 2],
            vec![false; 2],
            1,
        )
        .unwrap();
        let mut inner = FullSession::new(
            Arc::new(market),
            vec![1.0],
            vec![1.0],
            vec![0.0],
            1000.0,
            0.005,
            0.0,
            false,
        )
        .unwrap();
        inner
            .set_chronological_ohlc(
                ChronologicalOHLCV1::new(vec![offset, 10 + offset], ModeledPathV1::OLHC),
                vec![0.0],
            )
            .unwrap();
        FullReactiveSessionCore::wrap(inner)
    }

    fn owner() -> FullReactiveSessionCore {
        owner_with_clock(0)
    }

    #[test]
    fn event_outcome_binding_is_from_actual_native_calendar_and_economics() {
        let original = binding(&owner()).unwrap();
        assert_eq!(original.1, "974d2513539f310d81c84e13fab30312");
        let same = binding(&owner()).unwrap();
        assert_eq!(original, same);
        let shifted = binding(&owner_with_clock(100)).unwrap();
        assert_ne!(original.0, shifted.0);
        assert_ne!(original.1, shifted.1);
        for kind in 0..4 {
            let mut changed = owner();
            match kind {
                0 => changed.inner.contract_sizes[0] = 10.0,
                1 => changed.inner.leverages[0] = 2.0,
                2 => changed.inner.fee_rates[0] = 0.0004,
                _ => changed.inner.initial_capital = 2000.0,
            }
            let actual = binding(&changed).unwrap();
            assert_ne!(original.0, actual.0);
            assert_eq!(original.1, actual.1);
        }
    }

    fn sample_payload(py: Python<'_>, data: EventOutcomeSnapshotV1) -> PyResult<Py<PyDict>> {
        emit(py, data, &"a".repeat(64), &"b".repeat(32))
    }

    #[test]
    fn event_outcome_ffi_has_exact_header_keys_and_numeric_shapes() {
        Python::attach(|py| {
            let payload = sample_payload(py, sample()).unwrap();
            let result = payload.bind(py);
            let header = result.get_item("header").unwrap().unwrap();
            assert_eq!(header.len().unwrap(), 22);
            assert_eq!(
                header
                    .get_item("schema")
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                "quantbt.native_event.executed_outcomes.v1"
            );
            let integers = result
                .get_item("integers")
                .unwrap()
                .unwrap()
                .extract::<PyReadonlyArray2<'_, i64>>()
                .unwrap();
            let financial = result
                .get_item("financial")
                .unwrap()
                .unwrap()
                .extract::<PyReadonlyArray2<'_, f64>>()
                .unwrap();
            assert_eq!(integers.shape(), [1, 5]);
            assert_eq!(financial.shape(), [1, 8]);
            assert_eq!(
                integers.as_slice().unwrap(),
                &[(1_i64 << 53) + 1, 2, 0, 0, 0]
            );
            assert_eq!(
                financial.as_slice().unwrap(),
                &[1.0, 0.0, -1.0, 110.0, 10.0, 0.044, 0.0, 0.0]
            );
        });
    }

    #[test]
    fn event_outcome_ffi_empty_arrays_keep_two_dimensional_schema() {
        Python::attach(|py| {
            let mut data = sample();
            data.rows.clear();
            data.event_count = 0;
            data.retained_rows = 0;
            let payload = sample_payload(py, data).unwrap();
            assert_eq!(
                payload
                    .bind(py)
                    .get_item("integers")
                    .unwrap()
                    .unwrap()
                    .extract::<PyReadonlyArray2<'_, i64>>()
                    .unwrap()
                    .shape(),
                [0, 5]
            );
            assert_eq!(
                payload
                    .bind(py)
                    .get_item("financial")
                    .unwrap()
                    .unwrap()
                    .extract::<PyReadonlyArray2<'_, f64>>()
                    .unwrap()
                    .shape(),
                [0, 8]
            );
        });
    }

    #[test]
    fn event_outcome_ffi_buffers_and_headers_are_detached_between_getters() {
        Python::attach(|py| {
            let one = sample_payload(py, sample()).unwrap();
            let two = sample_payload(py, sample()).unwrap();
            one.bind(py)
                .get_item("header")
                .unwrap()
                .unwrap()
                .set_item("total_fee", 999.0)
                .unwrap();
            one.bind(py)
                .get_item("financial")
                .unwrap()
                .unwrap()
                .set_item((0, 0), 999.0)
                .unwrap();
            let second = two
                .bind(py)
                .get_item("financial")
                .unwrap()
                .unwrap()
                .extract::<PyReadonlyArray2<'_, f64>>()
                .unwrap();
            assert_eq!(second.as_slice().unwrap()[0], 1.0);
            assert_eq!(
                two.bind(py)
                    .get_item("header")
                    .unwrap()
                    .unwrap()
                    .get_item("total_fee")
                    .unwrap()
                    .extract::<f64>()
                    .unwrap(),
                0.084
            );
        });
    }

    #[test]
    fn event_outcome_ffi_refuses_bad_shape_and_checked_integer_overflow() {
        Python::attach(|py| {
            let mut wrong = sample();
            wrong.retained_rows = 2;
            assert!(sample_payload(py, wrong).is_err());
            let mut wrong = sample();
            wrong.terminal_positions.push(0.0);
            assert!(sample_payload(py, wrong).is_err());
            let mut wrong = sample();
            wrong.rows[0].sequence = u64::MAX;
            assert!(sample_payload(py, wrong).is_err());
            let mut wrong = sample();
            wrong.capture_limit = 16_385;
            assert!(sample_payload(py, wrong).is_err());
        });
    }

    #[test]
    fn event_outcome_ffi_off_empty_ready_and_tentative_are_distinct() {
        Python::attach(|py| {
            let mut owner = owner();
            assert!(snapshot(&owner, py).unwrap().is_none());
            owner.inner.set_executed_outcome_capture(4).unwrap();
            let empty = snapshot(&owner, py).unwrap().unwrap();
            assert!(
                !empty
                    .bind(py)
                    .get_item("header")
                    .unwrap()
                    .unwrap()
                    .get_item("complete")
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
            owner.inner.begin_bar_transaction(0).unwrap();
            assert!(snapshot(&owner, py).is_err());
            owner.inner.abort_bar_transaction().unwrap();
            assert!(snapshot(&owner, py).unwrap().is_some());
        });
    }

    #[test]
    fn event_outcome_ffi_capability_is_explicit_and_does_not_change_legacy_abi() {
        Python::attach(|py| {
            assert!(
                super::super::capabilities(py)
                    .unwrap()
                    .get_item("native_event_executed_outcomes_v1")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
            assert_eq!(super::super::core_abi_version(), "0.5");
        });
    }
}
