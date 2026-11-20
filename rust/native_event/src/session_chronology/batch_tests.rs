//! Source-only witnesses for bounded stepping on the existing financial owner.
use super::batch::{OwnedChunk, run_owned, run_with_limit, validate_input};
use super::*;
use pyo3::types::{PyAny, PyInt};

const EXACT_ID: i64 = (1_i64 << 53) + 1;
const BASE_FIELDS: &[&str] = &[
    "equity",
    "fee",
    "turnover",
    "funding",
    "initial_margin",
    "maintenance_margin",
    "total_fee",
    "total_turnover",
    "total_funding",
    "total_rejected",
    "total_canceled",
    "fill_count",
    "event_count",
    "rejected_count",
    "canceled_count",
    "liquidated",
    "liquidation_bar",
    "liquidation_reason",
    "positions",
    "fills",
    "events",
    "active_orders",
    "fill_begin",
    "fill_end",
    "event_begin",
    "event_end",
    "order_delta_begin",
    "order_delta_end",
    "position_delta_begin",
    "position_delta_end",
];
type Command = ([i64; full::CODE_WIDTH], [f64; full::VALUE_WIDTH], i64);

fn owner(
    bars: &[[f64; 4]],
    path: ModeledPathV1,
    fee: f64,
    funding: bool,
) -> FullReactiveSessionCore {
    let n = bars.len();
    let mut rates = vec![0.0; n];
    let mut funding_mask = vec![false; n];
    if funding {
        rates[n - 1] = 0.001;
        funding_mask[n - 1] = true;
    }
    let market = full::FullMarketData::new(
        (1..=n as i64).map(|bar| bar * 10).collect(),
        bars.iter().map(|bar| bar[0]).collect(),
        bars.iter().map(|bar| bar[1]).collect(),
        bars.iter().map(|bar| bar[2]).collect(),
        bars.iter().map(|bar| bar[3]).collect(),
        vec![0.0; n],
        rates,
        funding_mask,
        1,
    )
    .unwrap();
    let mut inner = full::FullSession::new(
        std::sync::Arc::new(market),
        vec![1.0],
        vec![2.0],
        vec![fee],
        1000.0,
        0.005,
        0.0,
        funding,
    )
    .unwrap();
    inner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new((0..n as i64).map(|bar| bar * 10).collect(), path),
            vec![0.0],
        )
        .unwrap();
    inner.output_mask = 7;
    let mut owner = FullReactiveSessionCore::wrap(inner);
    configure_order_views(&mut owner, true).unwrap();
    configure_order_journal(&mut owner, true).unwrap();
    owner
}

fn flat_owner(n: usize) -> FullReactiveSessionCore {
    owner(&vec![[100.0; 4]; n], ModeledPathV1::OHLC, 0.0, false)
}

fn market_order(id: i64, side: i64, qty: f64) -> Command {
    let mut code = [0; full::CODE_WIDTH];
    code[2] = side;
    code[6] = id;
    code[7..11].fill(-1);
    code[12] = id + 100;
    (code, [qty, 0.0, 0.0], -1)
}

fn limit_order(id: i64, side: i64, qty: f64, price: f64) -> Command {
    let mut row = market_order(id, side, qty);
    row.0[3] = 1;
    row.1[1] = price;
    row
}

#[derive(Clone)]
struct Input {
    first: usize,
    ptr: Vec<i64>,
    codes: Vec<i64>,
    code_shape: Vec<usize>,
    values: Vec<f64>,
    value_shape: Vec<usize>,
    expiry: Vec<i64>,
}

impl Input {
    fn new(first: usize, commands: &[Vec<Command>]) -> Self {
        let mut input = Self {
            first,
            ptr: vec![0],
            codes: Vec::new(),
            code_shape: Vec::new(),
            values: Vec::new(),
            value_shape: Vec::new(),
            expiry: Vec::new(),
        };
        for bar in commands {
            for row in bar {
                input.codes.extend_from_slice(&row.0);
                input.values.extend_from_slice(&row.1);
                input.expiry.push(row.2);
            }
            input.ptr.push(input.expiry.len() as i64);
        }
        input.code_shape = vec![input.expiry.len(), full::CODE_WIDTH];
        input.value_shape = vec![input.expiry.len(), full::VALUE_WIDTH];
        input
    }

    fn empty(first: usize, steps: usize) -> Self {
        Self::new(first, &vec![Vec::new(); steps])
    }

    fn validate(&self, owner: &FullReactiveSessionCore) -> Result<OwnedChunk, String> {
        validate_input(
            owner,
            self.first,
            &self.ptr,
            &self.codes,
            &self.code_shape,
            &self.values,
            &self.value_shape,
            &self.expiry,
        )
    }

    fn run(&self, owner: &mut FullReactiveSessionCore) {
        let input = self.validate(owner).unwrap();
        assert_eq!(run_owned(owner, &input).unwrap(), None);
    }
}

#[derive(Debug, PartialEq)]
struct State {
    runtime: String,
    money: Vec<u64>,
    positions: Vec<u64>,
    cursors: [u64; 6],
    totals: [i64; 2],
    scans: (u64, u64, u64),
    identity: Option<(usize, u8, u64, u64)>,
    records: Vec<ChronologyRecordV1>,
    dispositions: Option<Vec<ChronologicalCommandDispositionV1>>,
    journal: Option<Vec<ChronologicalOrderTransitionV1>>,
    fill_ids: Vec<i64>,
    event_ids: Vec<i64>,
}

fn state(owner: &FullReactiveSessionCore) -> State {
    State {
        runtime: format!("{:?}", owner.inner.runtime_status()),
        money: [
            owner.inner.equity,
            owner.total_fee,
            owner.total_turnover,
            owner.total_funding,
        ]
        .iter()
        .map(|value| value.to_bits())
        .collect(),
        positions: owner
            .inner
            .positions
            .iter()
            .map(|value| value.to_bits())
            .collect(),
        cursors: [
            owner.fill_cursor,
            owner.event_cursor,
            owner.order_delta_cursor,
            owner.position_delta_cursor,
            owner.chronology_semantic_cursor,
            owner.inner.next_bar() as u64,
        ],
        totals: [owner.total_rejected, owner.total_canceled],
        scans: owner.inner.engine_scan_counters(),
        identity: owner
            .chronology_last_step
            .map(|id| (id.bar, id.output_mask, id.semantic_begin, id.semantic_end)),
        records: owner.chronology_last_records.clone(),
        dispositions: owner
            .inner
            .chronological_command_dispositions()
            .map(|rows| rows.to_vec()),
        journal: owner
            .inner
            .chronological_order_journal()
            .map(|rows| rows.to_vec()),
        fill_ids: owner.chronology_buffers.fills.order_id.clone(),
        event_ids: owner.chronology_buffers.events.order_id.clone(),
    }
}

fn item<'py>(mapping: &Bound<'py, PyDict>, name: &str) -> Bound<'py, PyAny> {
    mapping.get_item(name).unwrap().unwrap()
}

fn integer(mapping: &Bound<'_, PyDict>, name: &str) -> i64 {
    item(mapping, name).extract().unwrap()
}

fn batch_rows(py: Python<'_>, payload: &Py<PyDict>) -> Vec<Py<PyDict>> {
    item(payload.bind(py), "steps")
        .cast_into::<PyTuple>()
        .unwrap()
        .iter()
        .map(|row| row.cast_into::<PyDict>().unwrap().unbind())
        .collect()
}

fn normalized_row(py: Python<'_>, row: &Py<PyDict>) -> Py<PyDict> {
    let result = row.bind(py).copy().unwrap();
    let step = item(&result, "step")
        .cast_into::<PyDict>()
        .unwrap()
        .copy()
        .unwrap();
    let base = item(&step, "base");
    let fields = PyDict::new(py);
    for &field in BASE_FIELDS {
        fields
            .set_item(field, base.getattr(field).unwrap())
            .unwrap();
    }
    step.set_item("base", fields).unwrap();
    result.set_item("step", step).unwrap();
    result.unbind()
}

fn assert_rows_equal(py: Python<'_>, actual: &[Py<PyDict>], expected: &[Py<PyDict>]) {
    assert_eq!(actual.len(), expected.len());
    for (left, right) in actual.iter().zip(expected) {
        let left = normalized_row(py, left);
        let right = normalized_row(py, right);
        assert!(left.bind(py).eq(right.bind(py)).unwrap());
    }
}

fn encoded_row_cells(mapping: &Bound<'_, PyDict>, key: &str) -> usize {
    item(mapping, key)
        .cast_into::<PyTuple>()
        .unwrap()
        .iter()
        .map(|row| 1 + row.cast::<PyTuple>().unwrap().len())
        .sum()
}

fn row_cells(row: &Bound<'_, PyDict>) -> usize {
    let step = item(row, "step").cast_into::<PyDict>().unwrap();
    let base = item(&step, "base");
    let chronology = item(&step, "chronology").cast_into::<PyDict>().unwrap();
    let records = item(&chronology, "records").cast_into::<PyTuple>().unwrap();
    let record_cells: usize = records
        .iter()
        .map(|record| {
            let record = record.cast_into::<PyTuple>().unwrap();
            1 + record.len()
                + record
                    .iter()
                    .filter_map(|cell| cell.cast::<PyTuple>().ok().map(|row| row.len()))
                    .sum::<usize>()
        })
        .sum();
    let orders = item(row, "orders").cast_into::<PyDict>().unwrap();
    let journal = item(row, "journal").cast_into::<PyDict>().unwrap();
    3 + 43
        + base
            .getattr("positions")
            .unwrap()
            .extract::<Vec<f64>>()
            .unwrap()
            .len()
        + encoded_row_cells(&chronology, "fills")
        + encoded_row_cells(&chronology, "events")
        + record_cells
        + 5
        + encoded_row_cells(&orders, "active_orders")
        + encoded_row_cells(&orders, "command_dispositions")
        + 4
        + encoded_row_cells(&journal, "records")
}

fn single_step(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
    bar: usize,
    commands: &[Command],
) -> Py<PyDict> {
    let input = Input::new(bar, &[commands.to_vec()]);
    assert_eq!(
        complete_native_step(
            owner,
            bar,
            &input.codes,
            &input.values,
            &input.expiry,
            commands.len()
        )
        .unwrap(),
        None
    );
    let row = PyDict::new(py);
    row.set_item("step", snapshot(owner, py).unwrap()).unwrap();
    row.set_item("orders", order_views(owner, py, true).unwrap())
        .unwrap();
    row.set_item("journal", order_journal(owner, py).unwrap())
        .unwrap();
    row.unbind()
}

fn assert_batch_shape(py: Python<'_>, payload: &Py<PyDict>, first: usize, next: usize) {
    let mapping = payload.bind(py);
    let keys: HashSet<String> = mapping
        .keys()
        .iter()
        .map(|key| key.extract().unwrap())
        .collect();
    assert_eq!(
        keys,
        [
            "schema",
            "bundle_fingerprint",
            "first_bar",
            "next_bar",
            "tuple_cells",
            "steps"
        ]
        .map(str::to_owned)
        .into_iter()
        .collect::<HashSet<_>>()
    );
    assert_eq!(
        item(mapping, "schema").extract::<String>().unwrap(),
        "quantbt.native_event.chronology_batch.v1"
    );
    assert_eq!(
        item(mapping, "bundle_fingerprint")
            .extract::<String>()
            .unwrap(),
        CHRONOLOGY_BUNDLE_FINGERPRINT
    );
    assert_eq!(integer(mapping, "first_bar"), first as i64);
    assert_eq!(integer(mapping, "next_bar"), next as i64);
    assert!((6..=MAX_TUPLE_CELLS as i64).contains(&integer(mapping, "tuple_cells")));
    let rows = batch_rows(py, payload);
    assert_eq!(rows.len(), next - first);
    assert_eq!(
        integer(mapping, "tuple_cells") as usize,
        6 + rows
            .iter()
            .map(|row| row_cells(row.bind(py)))
            .sum::<usize>()
    );
    for (offset, row) in rows.iter().enumerate() {
        assert_eq!(row.bind(py).len(), 3);
        let step = item(row.bind(py), "step").cast_into::<PyDict>().unwrap();
        let chronology = item(&step, "chronology").cast_into::<PyDict>().unwrap();
        assert_eq!(integer(&chronology, "bar_index"), (first + offset) as i64);
        for (key, schema) in [
            ("orders", ORDER_VIEWS_SCHEMA),
            ("journal", ORDER_JOURNAL_SCHEMA),
        ] {
            let output = item(row.bind(py), key).cast_into::<PyDict>().unwrap();
            assert_eq!(item(&output, "schema").extract::<String>().unwrap(), schema);
            assert_eq!(integer(&output, "bar_index"), (first + offset) as i64);
        }
    }
}

#[test]
fn scoped_batch_checks_row_budget_before_source_identity_map_without_mutation() {
    use numpy::{IntoPyArray, PyArray2, PyArrayMethods};
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(2);
        let before = state(&owner);
        let rows = super::batch::MAX_ROWS + 1;
        let ptr = vec![0_i64, 0, rows as i64].into_pyarray(py);
        let codes = PyArray2::from_vec2(py, &vec![vec![-1_i64; full::CODE_WIDTH]; rows]).unwrap();
        let values = PyArray2::from_vec2(py, &vec![vec![0.0; full::VALUE_WIDTH]; rows]).unwrap();
        let expiry = vec![-1_i64; rows].into_pyarray(py);
        let scope = CancelCreatorScopeV1::new(vec![9], vec![0, 0], vec![]).unwrap();
        let error = super::batch::advance_with_cancel_scopes(
            &mut owner,
            py,
            0,
            ptr.readonly(),
            codes.readonly(),
            values.readonly(),
            expiry.readonly(),
            Some(scope),
        )
        .err()
        .unwrap();
        assert!(error.to_string().contains("row budget"));
        assert_eq!(state(&owner), before);
        assert!(owner.chronology_last_batch.is_none());
    });
}

#[test]
fn batch_getters_before_execution_and_failed_preflight_do_not_poison_owner() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(3);
        let before = state(&owner);
        assert!(batch_snapshot(&mut owner, py).is_err());
        assert!(snapshot(&mut owner, py).is_err());
        assert!(order_views(&owner, py, true).is_err());
        assert!(order_journal(&owner, py).is_err());
        assert_eq!(state(&owner), before);
        let mut invalid = Input::empty(0, 3);
        invalid.ptr[0] = -1;
        assert!(invalid.validate(&owner).is_err());
        assert!(owner.chronology_last_batch.is_none());
        assert_eq!(state(&owner), before);
        Input::empty(0, 3).run(&mut owner);
        assert_batch_shape(py, &batch_snapshot(&mut owner, py).unwrap(), 0, 3);
        assert!(owner.inner.runtime_status().ready);
    });
}

#[test]
fn batch_preflight_rejects_malformed_shapes_pointers_finite_values_and_rows_without_mutation() {
    let owner = flat_owner(18);
    let valid = Input::new(0, &[vec![], vec![market_order(EXACT_ID, 1, 1.0)], vec![]]);
    let mut cases = Vec::new();
    for ptr in [
        vec![],
        vec![0],
        vec![0; 18],
        vec![-1, 0, 1],
        vec![1, 1, 1],
        vec![0, -1, 1],
        vec![0, 0, 2, 1],
        vec![0, 0, 0],
        vec![0, 1, 1],
    ] {
        let mut input = valid.clone();
        input.ptr = ptr;
        cases.push(input);
    }
    for first in [1, 18, usize::MAX] {
        let mut input = valid.clone();
        input.first = first;
        cases.push(input);
    }
    for shape in [
        vec![],
        vec![full::CODE_WIDTH],
        vec![1, full::CODE_WIDTH, 1],
        vec![2, full::CODE_WIDTH],
        vec![1, full::CODE_WIDTH - 1],
    ] {
        let mut input = valid.clone();
        input.code_shape = shape;
        cases.push(input);
    }
    for shape in [
        vec![],
        vec![full::VALUE_WIDTH],
        vec![1, full::VALUE_WIDTH, 1],
        vec![2, full::VALUE_WIDTH],
        vec![1, full::VALUE_WIDTH - 1],
    ] {
        let mut input = valid.clone();
        input.value_shape = shape;
        cases.push(input);
    }
    let mut input = valid.clone();
    input.codes.pop();
    cases.push(input);
    let mut input = valid.clone();
    input.codes.push(0);
    cases.push(input);
    let mut input = valid.clone();
    input.values.pop();
    cases.push(input);
    let mut input = valid.clone();
    input.values.push(0.0);
    cases.push(input);
    let mut input = valid.clone();
    input.expiry.clear();
    cases.push(input);
    for bad in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut input = valid.clone();
        input.values[2] = bad;
        cases.push(input);
    }
    cases.push(Input::new(
        0,
        &[vec![], vec![market_order(EXACT_ID, 1, 1.0); 4097]],
    ));
    let before = state(&owner);
    for (index, input) in cases.iter().enumerate() {
        assert!(
            input.validate(&owner).is_err(),
            "malformed case {index} was admitted"
        );
        assert_eq!(
            state(&owner),
            before,
            "malformed case {index} mutated the owner"
        );
        assert!(owner.chronology_last_batch.is_none());
    }
    assert!(valid.validate(&owner).is_ok());
    let maximum_rows = Input::new(0, &[vec![], vec![market_order(EXACT_ID, 1, 1.0); 4096]]);
    assert!(maximum_rows.validate(&owner).is_ok());
    assert_eq!(state(&owner), before);
}

#[test]
fn batch_preflight_requires_profile_exact_mask_and_all_opt_in_captures() {
    let mut owner = flat_owner(3);
    let input = Input::empty(0, 2);
    for mask in 0..=u8::MAX {
        owner.inner.output_mask = mask;
        let before = state(&owner);
        assert_eq!(input.validate(&owner).is_ok(), mask == 7);
        assert_eq!(state(&owner), before);
    }
    owner.inner.output_mask = 7;
    for code in [2, 3] {
        owner.inner.event_contract_code = code;
        let before = state(&owner);
        assert!(input.validate(&owner).is_err());
        assert_eq!(state(&owner), before);
    }
    owner.inner.event_contract_code = CONTRACT_CODE;
    owner.chronology_order_views_enabled = false;
    assert!(input.validate(&owner).is_err());
    owner.chronology_order_views_enabled = true;
    configure_order_views(&mut owner, false).unwrap();
    assert!(input.validate(&owner).is_err());
    configure_order_views(&mut owner, true).unwrap();
    configure_order_journal(&mut owner, false).unwrap();
    assert!(input.validate(&owner).is_err());
    configure_order_journal(&mut owner, true).unwrap();
    assert!(input.validate(&owner).is_ok());
    let market = std::sync::Arc::clone(&owner.inner.market);
    let legacy = full::FullSession::new(
        market,
        vec![1.0],
        vec![2.0],
        vec![0.0],
        1000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    let mut legacy = FullReactiveSessionCore::wrap(legacy);
    legacy.inner.output_mask = 7;
    legacy.inner.event_contract_code = CONTRACT_CODE;
    let before = state(&legacy);
    assert!(input.validate(&legacy).is_err());
    assert_eq!(state(&legacy), before);
}

#[test]
fn batch_maximum_sixteen_steps_includes_command_free_opening_observation() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(17);
        let mut invalid = Input::empty(0, 16);
        invalid.ptr[1] = 1;
        let before = state(&owner);
        assert!(invalid.validate(&owner).is_err());
        assert_eq!(state(&owner), before);
        Input::empty(0, 16).run(&mut owner);
        assert_batch_shape(py, &batch_snapshot(&mut owner, py).unwrap(), 0, 16);
        Input::empty(16, 1).run(&mut owner);
        assert_eq!(owner.inner.next_bar(), 17);
        assert!(Input::empty(17, 1).validate(&owner).is_err());
    });
}

#[test]
fn batch_owned_input_survives_all_caller_buffer_mutation_with_exact_ids() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(3);
        let mut order = limit_order(EXACT_ID, 1, 2.0, 50.0);
        order.0[4] = 3;
        order.2 = 30;
        let mut caller = Input::new(0, &[vec![], vec![order], vec![]]);
        let owned = caller.validate(&owner).unwrap();
        caller.ptr.fill(-1);
        caller.codes.fill(-999);
        caller.values.fill(f64::NAN);
        caller.expiry.fill(15);
        caller.code_shape.clear();
        caller.value_shape.clear();
        assert_eq!(run_owned(&mut owner, &owned).unwrap(), None);
        let payload = batch_snapshot(&mut owner, py).unwrap();
        let rows = batch_rows(py, &payload);
        let orders = item(rows[1].bind(py), "orders")
            .cast_into::<PyDict>()
            .unwrap();
        let active = item(&orders, "active_orders")
            .cast_into::<PyTuple>()
            .unwrap();
        let active = active.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
        assert!(active.get_item(0).unwrap().is_instance_of::<PyInt>());
        assert_eq!(
            active.get_item(0).unwrap().extract::<i64>().unwrap(),
            EXACT_ID
        );
        assert_eq!(active.get_item(4).unwrap().extract::<f64>().unwrap(), 2.0);
        assert_eq!(active.get_item(5).unwrap().extract::<f64>().unwrap(), 50.0);
        let commands = item(&orders, "command_dispositions")
            .cast_into::<PyTuple>()
            .unwrap();
        let command = commands
            .get_item(0)
            .unwrap()
            .cast_into::<PyTuple>()
            .unwrap();
        assert_eq!(
            command.get_item(1).unwrap().extract::<i64>().unwrap(),
            EXACT_ID + 100
        );
        let final_orders = item(rows[2].bind(py), "orders")
            .cast_into::<PyDict>()
            .unwrap();
        assert_eq!(
            item(&final_orders, "active_orders")
                .cast_into::<PyTuple>()
                .unwrap()
                .len(),
            0
        );
        assert_eq!(owner.total_canceled, 1);
        assert_eq!(owner.inner.equity, 1000.0);
        assert_eq!(owner.fill_cursor, 0);
    });
}

#[test]
fn batch_whole_three_bars_matches_one_plus_two_and_typed_single_steps_exactly() {
    Python::initialize();
    Python::attach(|py| {
        for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
            let bars = [
                [100.0; 4],
                [100.0, 110.0, 90.0, 105.0],
                [105.0, 115.0, 95.0, 110.0],
            ];
            let mut stop = market_order(EXACT_ID + 1, 1, 1.0);
            stop.0[3] = 2;
            stop.1[2] = 108.0;
            let mut exit = market_order(EXACT_ID + 3, -1, 3.0);
            exit.0[5] = 1;
            let mut cancel = market_order(-1, 1, 1.0);
            cancel.0[0] = 1;
            cancel.0[7] = EXACT_ID + 999;
            cancel.0[12] = EXACT_ID + 104;
            let commands = [
                vec![],
                vec![
                    market_order(EXACT_ID, 1, 2.0),
                    stop,
                    limit_order(EXACT_ID + 2, -1, 1.0, 114.0),
                ],
                vec![exit, cancel],
            ];
            let mut whole = owner(&bars, path, 0.0004, true);
            let mut split = owner(&bars, path, 0.0004, true);
            let mut singles = owner(&bars, path, 0.0004, true);
            Input::new(0, &commands).run(&mut whole);
            let payload = batch_snapshot(&mut whole, py).unwrap();
            assert_batch_shape(py, &payload, 0, 3);
            let whole_rows = batch_rows(py, &payload);
            let filled_step = item(whole_rows[1].bind(py), "step")
                .cast_into::<PyDict>()
                .unwrap();
            let filled_chronology = item(&filled_step, "chronology")
                .cast_into::<PyDict>()
                .unwrap();
            let fills = item(&filled_chronology, "fills")
                .cast_into::<PyTuple>()
                .unwrap();
            let fill = fills.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(fill.len(), 9);
            assert!(fill.get_item(0).unwrap().is_instance_of::<PyInt>());
            assert_eq!(
                fill.get_item(0).unwrap().extract::<i64>().unwrap(),
                EXACT_ID
            );
            Input::new(0, &commands[..1]).run(&mut split);
            let mut split_rows = batch_rows(py, &batch_snapshot(&mut split, py).unwrap());
            Input::new(1, &commands[1..]).run(&mut split);
            split_rows.extend(batch_rows(py, &batch_snapshot(&mut split, py).unwrap()));
            let single_rows: Vec<_> = commands
                .iter()
                .enumerate()
                .map(|(bar, rows)| single_step(&mut singles, py, bar, rows))
                .collect();
            assert_rows_equal(py, &whole_rows, &split_rows);
            assert_rows_equal(py, &whole_rows, &single_rows);
            assert_eq!(state(&whole), state(&split));
            assert_eq!(state(&whole), state(&singles));
            assert!(whole.chronology_semantic_cursor > whole.event_cursor);
            let mut semantic = 0_u64;
            let mut fills = 0_u64;
            let mut events = 0_u64;
            for row in &split_rows {
                let step = item(row.bind(py), "step").cast_into::<PyDict>().unwrap();
                let base = item(&step, "base");
                let chronology = item(&step, "chronology").cast_into::<PyDict>().unwrap();
                assert_eq!(
                    item(&chronology, "semantic_event_begin")
                        .extract::<u64>()
                        .unwrap(),
                    semantic
                );
                semantic = item(&chronology, "semantic_event_end").extract().unwrap();
                assert_eq!(
                    base.getattr("fill_begin")
                        .unwrap()
                        .extract::<u64>()
                        .unwrap(),
                    fills
                );
                assert_eq!(
                    base.getattr("event_begin")
                        .unwrap()
                        .extract::<u64>()
                        .unwrap(),
                    events
                );
                fills = base.getattr("fill_end").unwrap().extract().unwrap();
                events = base.getattr("event_end").unwrap().extract().unwrap();
                for key in ["fills", "events", "active_orders"] {
                    assert!(base.getattr(key).unwrap().is_none());
                }
            }
            assert_eq!(
                (semantic, fills, events),
                (
                    whole.chronology_semantic_cursor,
                    whole.fill_cursor,
                    whole.event_cursor
                )
            );
        }
    });
}

#[test]
fn batch_open_hundred_exit_precedes_later_adverse_wick_on_both_paths_and_sides() {
    Python::initialize();
    Python::attach(|py| {
        for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
            for side in [-1, 1] {
                let mut owner = owner(
                    &[[100.0; 4], [100.0; 4], [100.0, 160.0, 40.0, 100.0]],
                    path,
                    0.0004,
                    false,
                );
                let mut exit = market_order(EXACT_ID + 1, -side, 19.0);
                exit.0[5] = 1;
                Input::new(
                    0,
                    &[vec![], vec![market_order(EXACT_ID, side, 19.0)], vec![exit]],
                )
                .run(&mut owner);
                assert!(!owner.inner.liquidated);
                assert!((owner.inner.equity - 998.48).abs() < 1e-9);
                assert_eq!(owner.inner.positions, vec![0.0]);
                assert_eq!(owner.fill_cursor, 2);
                assert_eq!(owner.chronology_buffers.fills.price, vec![100.0]);
                assert_batch_shape(py, &batch_snapshot(&mut owner, py).unwrap(), 0, 3);
            }
        }
    });
}

#[test]
fn batch_opening_maintenance_and_insolvency_retain_pre_zero_witness_and_unprocessed_commands() {
    Python::initialize();
    Python::attach(|py| {
        for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
            for (side, opening, equity) in [
                (1, 47.6, 3.64),
                (-1, 151.9, 13.14),
                (1, 40.0, -140.76),
                (-1, 160.0, -140.76),
            ] {
                let mut owner = owner(
                    &[[100.0; 4], [100.0; 4], [opening; 4], [opening; 4]],
                    path,
                    0.0004,
                    false,
                );
                let mut exit = market_order(EXACT_ID + 1, -side, 19.0);
                exit.0[5] = 1;
                Input::new(
                    0,
                    &[
                        vec![],
                        vec![market_order(EXACT_ID, side, 19.0)],
                        vec![exit],
                        vec![],
                    ],
                )
                .run(&mut owner);
                assert!(owner.inner.liquidated);
                assert_eq!(owner.inner.equity, 0.0);
                assert_eq!(owner.inner.positions, vec![0.0]);
                assert_eq!(owner.fill_cursor, 1);
                let payload = batch_snapshot(&mut owner, py).unwrap();
                assert_batch_shape(py, &payload, 0, 4);
                let rows = batch_rows(py, &payload);
                let orders = item(rows[2].bind(py), "orders")
                    .cast_into::<PyDict>()
                    .unwrap();
                assert_eq!(
                    item(&orders, "command_dispositions")
                        .cast_into::<PyTuple>()
                        .unwrap()
                        .len(),
                    0
                );
                let step = item(rows[2].bind(py), "step")
                    .cast_into::<PyDict>()
                    .unwrap();
                let chronology = item(&step, "chronology").cast_into::<PyDict>().unwrap();
                let records = item(&chronology, "records").cast_into::<PyTuple>().unwrap();
                let witness = records
                    .iter()
                    .find(|row| {
                        row.cast::<PyTuple>()
                            .unwrap()
                            .get_item(0)
                            .unwrap()
                            .extract::<i64>()
                            .unwrap()
                            == 3
                    })
                    .unwrap();
                let witness = witness.cast_into::<PyTuple>().unwrap();
                assert_eq!(witness.get_item(1).unwrap().extract::<i64>().unwrap(), 0);
                assert!(
                    (witness.get_item(8).unwrap().extract::<f64>().unwrap() - equity).abs() < 1e-9
                );
                assert_eq!(
                    witness.get_item(11).unwrap().extract::<Vec<f64>>().unwrap(),
                    vec![side as f64 * 19.0]
                );
                assert!(owner.inner.runtime_status().ready);
            }
        }
    });
}

#[test]
fn batch_snapshots_are_detached_from_caller_mutation_later_commit_and_reset() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(3);
        Input::new(0, &[vec![], vec![limit_order(EXACT_ID, 1, 2.0, 50.0)]]).run(&mut owner);
        let first = batch_snapshot(&mut owner, py).unwrap();
        let clean = batch_snapshot(&mut owner, py).unwrap();
        let clean_rows = batch_rows(py, &clean);
        let first_rows = batch_rows(py, &first);
        first
            .bind(py)
            .set_item("schema", "caller mutation")
            .unwrap();
        let orders = item(first_rows[1].bind(py), "orders")
            .cast_into::<PyDict>()
            .unwrap();
        orders.set_item("active_orders", py.None()).unwrap();
        let step = item(first_rows[1].bind(py), "step")
            .cast_into::<PyDict>()
            .unwrap();
        let chronology = item(&step, "chronology").cast_into::<PyDict>().unwrap();
        chronology.set_item("records", py.None()).unwrap();
        assert_rows_equal(
            py,
            &batch_rows(py, &batch_snapshot(&mut owner, py).unwrap()),
            &clean_rows,
        );
        Input::empty(2, 1).run(&mut owner);
        assert_batch_shape(py, &batch_snapshot(&mut owner, py).unwrap(), 2, 3);
        owner.reset();
        let before = state(&owner);
        assert!(batch_snapshot(&mut owner, py).is_err());
        assert!(order_views(&owner, py, true).is_err());
        assert!(order_journal(&owner, py).is_err());
        assert_eq!(state(&owner), before);
        assert_batch_shape(py, &clean, 0, 2);
        assert_eq!(owner.chronology_semantic_cursor, 0);
        assert!(owner.chronology_order_views_enabled);
        assert!(
            owner
                .inner
                .chronological_command_dispositions()
                .unwrap()
                .is_empty()
        );
        assert!(
            owner
                .inner
                .chronological_order_journal()
                .unwrap()
                .is_empty()
        );
        Input::empty(0, 1).run(&mut owner);
        assert_batch_shape(py, &batch_snapshot(&mut owner, py).unwrap(), 0, 1);
    });
}

#[test]
fn batch_failed_preflight_and_tentative_getter_preserve_prior_committed_cache() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(3);
        Input::new(0, &[vec![], vec![limit_order(EXACT_ID, 1, 1.0, 50.0)]]).run(&mut owner);
        let saved = batch_snapshot(&mut owner, py).unwrap();
        let rows = batch_rows(py, &saved);
        let before = state(&owner);
        assert!(Input::empty(1, 1).validate(&owner).is_err());
        let mut invalid = Input::empty(2, 1);
        invalid.code_shape = vec![0, 999];
        assert!(invalid.validate(&owner).is_err());
        assert_eq!(state(&owner), before);
        assert_rows_equal(
            py,
            &batch_rows(py, &batch_snapshot(&mut owner, py).unwrap()),
            &rows,
        );
        owner.inner.begin_bar_transaction(2).unwrap();
        let tentative = state(&owner);
        assert!(Input::empty(2, 1).validate(&owner).is_err());
        assert!(batch_snapshot(&mut owner, py).is_err());
        assert_eq!(state(&owner), tentative);
        owner.inner.abort_bar_transaction().unwrap();
        assert_rows_equal(
            py,
            &batch_rows(py, &batch_snapshot(&mut owner, py).unwrap()),
            &rows,
        );
        owner.inner.event_contract_code = 2;
        let mismatch = state(&owner);
        assert!(batch_snapshot(&mut owner, py).is_err());
        assert_eq!(state(&owner), mismatch);
        owner.inner.event_contract_code = CONTRACT_CODE;
        assert_rows_equal(
            py,
            &batch_rows(py, &batch_snapshot(&mut owner, py).unwrap()),
            &rows,
        );
    });
}

#[test]
fn batch_lower_cell_ceiling_retains_committed_overflow_step_and_stops_before_next_bar() {
    Python::initialize();
    Python::attach(|py| {
        let mut reference = flat_owner(3);
        Input::empty(0, 1).run(&mut reference);
        let first = batch_snapshot(&mut reference, py).unwrap();
        let limit = integer(first.bind(py), "tuple_cells") as usize;
        let mut owner = flat_owner(3);
        let input = Input::empty(0, 3).validate(&owner).unwrap();
        let error = run_with_limit(&mut owner, &input, limit).unwrap_err();
        assert!(error.contains("tuple-cell ceiling"));
        assert_eq!(owner.inner.runtime_status().committed_bar, Some(1));
        assert_eq!(owner.inner.next_bar(), 2);
        assert_eq!(owner.chronology_last_step.unwrap().bar, 1);
        assert!(owner.chronology_last_batch.is_some());
        assert_eq!(owner.inner.equity, 1000.0);
        let status = owner.inner.runtime_status();
        assert!(status.uncertain_bar.is_none());
        assert_eq!(
            format!("{:?}", status.failure.unwrap().code),
            "OutputIncomplete"
        );
        assert!(snapshot(&mut owner, py).is_ok());
        assert!(order_views(&owner, py, true).is_ok());
        assert!(order_journal(&owner, py).is_ok());
        let before = state(&owner);
        assert!(batch_snapshot(&mut owner, py).is_err());
        assert_eq!(state(&owner), before);
        assert!(
            Input::empty(2, 1).validate(&owner).is_err(),
            "a stopped output owner must not admit a successor that can replace its retained prefix"
        );
        assert_eq!(state(&owner), before);
    });
}

#[test]
fn batch_test_limit_cannot_raise_the_canonical_cell_cap_or_truncate_committed_rows() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(2);
        let pending: Vec<_> = (0..2600)
            .map(|index| limit_order(EXACT_ID + index, 1, 1.0, 50.0))
            .collect();
        let input = Input::new(0, &[vec![], pending]).validate(&owner).unwrap();
        let error = run_with_limit(&mut owner, &input, usize::MAX).unwrap_err();
        assert!(error.contains("tuple-cell ceiling"));
        assert_eq!(owner.inner.next_bar(), 2);
        assert_eq!(owner.inner.runtime_status().committed_bar, Some(1));
        assert_eq!(owner.total_rejected, 0);
        assert_eq!(owner.event_cursor, 2600);
        assert_eq!(owner.fill_cursor, 0);
        assert_eq!(owner.inner.equity, 1000.0);
        assert!(owner.chronology_last_batch.is_some());
        let step = snapshot(&mut owner, py).unwrap();
        let chronology = item(step.bind(py), "chronology")
            .cast_into::<PyDict>()
            .unwrap();
        assert_eq!(
            item(&chronology, "events")
                .cast_into::<PyTuple>()
                .unwrap()
                .len(),
            2600
        );
        let orders = order_views(&owner, py, true).unwrap();
        let commands = item(orders.bind(py), "command_dispositions")
            .cast_into::<PyTuple>()
            .unwrap();
        assert_eq!(commands.len(), 2600);
        for row in commands.iter() {
            let row = row.cast_into::<PyTuple>().unwrap();
            assert_eq!(row.get_item(2).unwrap().extract::<i64>().unwrap(), 0);
            assert!(row.get_item(5).unwrap().extract::<bool>().unwrap());
            assert_eq!(row.get_item(6).unwrap().extract::<i64>().unwrap(), 0);
        }
        let journal = order_journal(&owner, py).unwrap();
        assert_eq!(
            item(journal.bind(py), "records")
                .cast_into::<PyTuple>()
                .unwrap()
                .len(),
            2600
        );
        assert!(batch_snapshot(&mut owner, py).is_err());
    });
}

#[test]
fn batch_cancellation_before_first_step_keeps_previous_cache_and_reset_invalidates_old_token() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(3);
        Input::empty(0, 1).run(&mut owner);
        let saved = batch_snapshot(&mut owner, py).unwrap();
        let rows = batch_rows(py, &saved);
        let token = owner.inner.cancellation_handle();
        token.cancel();
        let before = state(&owner);
        assert!(
            Input::empty(1, 2).validate(&owner).is_err(),
            "canceled owner must reject before replacing its committed batch"
        );
        assert_eq!(state(&owner), before);
        assert_rows_equal(
            py,
            &batch_rows(py, &batch_snapshot(&mut owner, py).unwrap()),
            &rows,
        );
        owner.reset();
        token.cancel();
        assert!(owner.inner.runtime_status().ready);
        Input::empty(0, 3).run(&mut owner);
        assert_batch_shape(py, &batch_snapshot(&mut owner, py).unwrap(), 0, 3);
    });
}

#[test]
fn batch_cancel_between_validation_and_run_preserves_previous_committed_cache() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(3);
        Input::empty(0, 1).run(&mut owner);
        let saved = batch_snapshot(&mut owner, py).unwrap();
        let rows = batch_rows(py, &saved);
        let input = Input::empty(1, 2).validate(&owner).unwrap();
        let before = state(&owner);
        owner.inner.cancellation_handle().cancel();
        let error = run_owned(&mut owner, &input).unwrap_err();
        assert!(error.contains("Canceled"));
        let after = state(&owner);
        assert_eq!(after.money, before.money);
        assert_eq!(after.positions, before.positions);
        assert_eq!(after.cursors, before.cursors);
        assert_eq!(after.identity, before.identity);
        assert_eq!(after.records, before.records);
        let status = owner.inner.runtime_status();
        assert_eq!(status.committed_bar, Some(0));
        assert_eq!(status.next_bar, 1);
        assert!(status.uncertain_bar.is_none());
        assert_eq!(format!("{:?}", status.failure.unwrap().code), "Canceled");
        let stopped = state(&owner);
        let retained = batch_snapshot(&mut owner, py).expect(
            "a failure before any new commit must not replace the previous committed batch",
        );
        assert_rows_equal(py, &batch_rows(py, &retained), &rows);
        assert_eq!(state(&owner), stopped);
    });
}

#[test]
fn batch_uncertain_failure_preserves_last_committed_step_without_replay() {
    Python::initialize();
    Python::attach(|py| {
        let mut owner = flat_owner(3);
        Input::empty(0, 1).run(&mut owner);
        let saved = batch_snapshot(&mut owner, py).unwrap();
        let cursor = owner.chronology_semantic_cursor;
        let before = owner.inner.equity;
        let input = Input::empty(1, 1).validate(&owner).unwrap();
        // The engine's own runtime test uses this broken invariant to contain a panic.
        owner.inner.positions.clear();
        assert!(run_owned(&mut owner, &input).is_err());
        let status = owner.inner.runtime_status();
        assert_eq!(status.committed_bar, Some(0));
        assert_eq!(status.uncertain_bar, Some(1));
        assert_eq!(owner.chronology_last_step.unwrap().bar, 0);
        assert_eq!(owner.chronology_semantic_cursor, cursor);
        assert_eq!(owner.inner.equity, before);
        let stopped = state(&owner);
        assert!(Input::empty(1, 1).validate(&owner).is_err());
        assert!(batch_snapshot(&mut owner, py).is_err());
        assert!(order_views(&owner, py, true).is_err());
        assert!(order_journal(&owner, py).is_err());
        assert_eq!(state(&owner), stopped);
        assert_batch_shape(py, &saved, 0, 1);
    });
}
