//! Literal account witnesses for the passive, chronological V4 outcome journal.
//! V4 has no synthetic partial-liquidity model; partial exits below are real
//! full-quantity orders. Closed/stale FFI handles belong to the bridge tests.
use super::*;

type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);

fn market(bars: &[[f64; 4]]) -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64).map(|i| i * 10).collect(),
            bars.iter().map(|b| b[0]).collect(),
            bars.iter().map(|b| b[1]).collect(),
            bars.iter().map(|b| b[2]).collect(),
            bars.iter().map(|b| b[3]).collect(),
            vec![0.0; bars.len()],
            vec![0.0; bars.len()],
            vec![false; bars.len()],
            1,
        )
        .unwrap(),
    )
}

fn unconfigured(data: Arc<FullMarketData>, multipliers: Vec<f64>, fee: f64) -> FullSession {
    let symbols = data.n_symbols;
    FullSession::new(
        data,
        multipliers,
        vec![2.0; symbols],
        vec![fee; symbols],
        1000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap()
}

fn engine(data: Arc<FullMarketData>, multipliers: Vec<f64>, fee: f64) -> FullSession {
    let count = data.n_bars;
    let symbols = data.n_symbols;
    let mut owner = unconfigured(data, multipliers, fee);
    owner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new(
                (0..count as i64).map(|i| i * 10).collect(),
                ModeledPathV1::OLHC,
            ),
            vec![0.0; symbols],
        )
        .unwrap();
    owner
}

fn captured(bars: &[[f64; 4]], limit: usize) -> FullSession {
    let mut owner = engine(market(bars), vec![1.0], 0.001);
    owner.set_executed_outcome_capture(limit).unwrap();
    owner
}

fn place(id: i64, side: i64, quantity: f64) -> Command {
    let mut code = [0; CODE_WIDTH];
    code[0] = ACTION_PLACE;
    code[2] = side;
    code[3] = ORDER_MARKET;
    code[4] = TIF_GTC;
    code[6] = id;
    code[7] = -1;
    code[8] = -1;
    code[9] = -1;
    code[10] = -1;
    (code, [quantity, 0.0, 0.0], -1)
}

fn reduce(mut command: Command) -> Command {
    command.0[5] = 1;
    command
}

fn run(owner: &mut FullSession, bar: usize, commands: &[Command]) -> FullStepResult {
    let codes: Vec<_> = commands.iter().flat_map(|row| row.0).collect();
    let values: Vec<_> = commands.iter().flat_map(|row| row.1).collect();
    let expiry: Vec<_> = commands.iter().map(|row| row.2).collect();
    owner
        .step_with_mask(bar, &codes, &values, &expiry, commands.len(), OUTPUT_ALL)
        .unwrap()
}

fn snapshot(owner: &FullSession) -> EventOutcomeSnapshotV1 {
    owner.executed_outcome_snapshot().unwrap().unwrap()
}

fn close(actual: f64, expected: f64) {
    assert!(actual.is_finite(), "nonfinite actual={actual}");
    assert!(
        (actual - expected).abs() < 1e-9,
        "actual={actual}, expected={expected}"
    );
}

fn identity(row: &EventOutcomeFactV1) -> (u64, usize, u8, i64, i64) {
    (row.sequence, row.bar, row.kind, row.symbol, row.fill_index)
}

fn financial(row: &EventOutcomeFactV1) -> [f64; 8] {
    [
        row.position_before,
        row.position_after,
        row.signed_quantity,
        row.price,
        row.realized_delta,
        row.fee,
        row.funding_cost,
        row.account_adjustment,
    ]
}

fn fact(row: &EventOutcomeFactV1, integers: (u64, usize, u8, i64, i64), amounts: [f64; 8]) {
    assert_eq!(identity(row), integers);
    for (actual, expected) in financial(row).into_iter().zip(amounts) {
        close(actual, expected);
    }
}

// Expected amounts are initial, terminal, realized, fee, funding, adjustment,
// terminated unrealized. No expected PnL is computed by the production reducer.
fn money(s: &EventOutcomeSnapshotV1, positions: &[f64], unrealized: &[f64], amounts: [f64; 7]) {
    assert_eq!(s.terminal_positions.len(), positions.len());
    assert_eq!(s.terminal_unrealized.len(), unrealized.len());
    for (&actual, &expected) in s.terminal_positions.iter().zip(positions) {
        close(actual, expected);
    }
    for (&actual, &expected) in s.terminal_unrealized.iter().zip(unrealized) {
        close(actual, expected);
    }
    for (actual, expected) in [
        s.initial_equity,
        s.terminal_equity,
        s.total_realized,
        s.total_fee,
        s.total_funding,
        s.total_account_adjustment,
        s.total_terminated_unrealized,
    ]
    .into_iter()
    .zip(amounts)
    {
        close(actual, expected);
    }
    close(
        s.initial_equity + s.total_realized - s.total_fee - s.total_funding
            + s.terminal_unrealized.iter().sum::<f64>()
            + s.total_terminated_unrealized
            + s.total_account_adjustment,
        s.terminal_equity,
    );
}

fn population(s: &EventOutcomeSnapshotV1, fills: u64, events: u64, retained: usize, dropped: u64) {
    assert_eq!(s.fill_count, fills);
    assert_eq!(s.event_count, events);
    assert_eq!(s.retained_rows, retained);
    assert_eq!(s.rows.len(), retained);
    assert_eq!(s.dropped_rows, dropped);
    assert_eq!(s.event_count, s.retained_rows as u64 + s.dropped_rows);
    assert!(!s.invalid);
    for (sequence, row) in s.rows.iter().enumerate() {
        assert_eq!(row.sequence, sequence as u64);
    }
}

fn same_snapshot(a: &EventOutcomeSnapshotV1, b: &EventOutcomeSnapshotV1) {
    assert_eq!(a.capture_limit, b.capture_limit);
    assert_eq!(a.bar_count, b.bar_count);
    assert_eq!(a.processed_bar, b.processed_bar);
    assert_eq!(a.complete, b.complete);
    assert_eq!(a.fill_count, b.fill_count);
    assert_eq!(a.event_count, b.event_count);
    assert_eq!(a.retained_rows, b.retained_rows);
    assert_eq!(a.dropped_rows, b.dropped_rows);
    assert_eq!(a.invalid, b.invalid);
    assert_eq!(a.non_fill_liquidation, b.non_fill_liquidation);
    money(
        a,
        &b.terminal_positions,
        &b.terminal_unrealized,
        [
            b.initial_equity,
            b.terminal_equity,
            b.total_realized,
            b.total_fee,
            b.total_funding,
            b.total_account_adjustment,
            b.total_terminated_unrealized,
        ],
    );
    assert_eq!(a.rows.len(), b.rows.len());
    for (actual, expected) in a.rows.iter().zip(&b.rows) {
        fact(actual, identity(expected), financial(expected));
    }
}

fn round_trip(side: i64, exit_price: f64, realized: f64, fee: f64, equity: f64) {
    let mut owner = captured(&[[100.0; 4], [100.0; 4], [exit_price; 4]], 16);
    run(&mut owner, 0, &[]);
    let entry = run(&mut owner, 1, &[place(1, side, 2.0)]);
    let exit = run(&mut owner, 2, &[reduce(place(2, -side, 2.0))]);
    close(entry.equity, 999.8);
    close(exit.equity, equity);
    assert_eq!(
        entry.fills,
        vec![vec![1.0, 0.0, side as f64, 2.0, 100.0, 0.2]]
    );
    assert_eq!(exit.fills.len(), 1);
    close(exit.fills[0][3], 2.0);
    close(exit.fills[0][4], exit_price);
    close(exit.fills[0][5], fee - 0.2);
    let s = snapshot(&owner);
    assert_eq!((s.capture_limit, s.bar_count, s.processed_bar), (16, 3, 2));
    assert!(s.complete);
    assert!(!s.non_fill_liquidation);
    population(&s, 2, 2, 2, 0);
    money(
        &s,
        &[0.0],
        &[0.0],
        [1000.0, equity, realized, fee, 0.0, 0.0, 0.0],
    );
    let quantity = side as f64 * 2.0;
    fact(
        &s.rows[0],
        (0, 1, 0, 0, 0),
        [0.0, quantity, quantity, 100.0, 0.0, 0.2, 0.0, 0.0],
    );
    fact(
        &s.rows[1],
        (1, 2, 0, 0, 1),
        [
            quantity,
            0.0,
            -quantity,
            exit_price,
            realized,
            fee - 0.2,
            0.0,
            0.0,
        ],
    );
}

#[test]
fn executed_outcomes_long_win() {
    round_trip(SIDE_BUY, 110.0, 20.0, 0.42, 1019.58);
}

#[test]
fn executed_outcomes_long_loss() {
    round_trip(SIDE_BUY, 90.0, -20.0, 0.38, 979.62);
}

#[test]
fn executed_outcomes_short_win() {
    round_trip(SIDE_SELL, 90.0, 20.0, 0.38, 1019.62);
}

#[test]
fn executed_outcomes_short_loss() {
    round_trip(SIDE_SELL, 110.0, -20.0, 0.42, 979.58);
}

#[test]
fn executed_outcomes_break_even_keeps_actual_fees() {
    for side in [SIDE_BUY, SIDE_SELL] {
        round_trip(side, 100.0, 0.0, 0.4, 999.6);
    }
}

#[test]
fn executed_outcomes_scale_in_and_partial_exit_preserve_average_basis() {
    let mut owner = captured(
        &[[100.0; 4], [100.0; 4], [120.0; 4], [130.0; 4], [90.0; 4]],
        16,
    );
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0)]);
    run(&mut owner, 2, &[place(2, SIDE_BUY, 2.0)]);
    let partial = run(&mut owner, 3, &[reduce(place(3, SIDE_SELL, 1.0))]);
    close(partial.equity, 1079.43);
    let s = snapshot(&owner);
    assert!(!s.complete);
    assert_eq!(s.processed_bar, 3);
    population(&s, 3, 3, 3, 0);
    money(
        &s,
        &[3.0],
        &[60.0],
        [1000.0, 1079.43, 20.0, 0.57, 0.0, 0.0, 0.0],
    );
    fact(
        &s.rows[0],
        (0, 1, 0, 0, 0),
        [0.0, 2.0, 2.0, 100.0, 0.0, 0.2, 0.0, 0.0],
    );
    fact(
        &s.rows[1],
        (1, 2, 0, 0, 1),
        [2.0, 4.0, 2.0, 120.0, 0.0, 0.24, 0.0, 0.0],
    );
    fact(
        &s.rows[2],
        (2, 3, 0, 0, 2),
        [4.0, 3.0, -1.0, 130.0, 20.0, 0.13, 0.0, 0.0],
    );
    let exit = run(&mut owner, 4, &[reduce(place(4, SIDE_SELL, 3.0))]);
    close(exit.equity, 959.16);
    let terminal = snapshot(&owner);
    assert!(terminal.complete);
    population(&terminal, 4, 4, 4, 0);
    money(
        &terminal,
        &[0.0],
        &[0.0],
        [1000.0, 959.16, -40.0, 0.84, 0.0, 0.0, 0.0],
    );
    fact(
        &terminal.rows[3],
        (3, 4, 0, 0, 3),
        [3.0, 0.0, -3.0, 90.0, -60.0, 0.27, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_reversal_is_one_fill_and_rebases_only_new_inventory() {
    let mut owner = captured(&[[100.0; 4], [100.0; 4], [110.0; 4], [90.0; 4]], 16);
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0)]);
    let reverse = run(&mut owner, 2, &[place(2, SIDE_SELL, 3.0)]);
    assert_eq!(reverse.fills, vec![vec![2.0, 0.0, -1.0, 3.0, 110.0, 0.33]]);
    let s = snapshot(&owner);
    population(&s, 2, 2, 2, 0);
    money(
        &s,
        &[-1.0],
        &[0.0],
        [1000.0, 1019.47, 20.0, 0.53, 0.0, 0.0, 0.0],
    );
    // The actual 0.33 fee stays on one row: 2 closing units and 1 new unit.
    fact(
        &s.rows[1],
        (1, 2, 0, 0, 1),
        [2.0, -1.0, -3.0, 110.0, 20.0, 0.33, 0.0, 0.0],
    );
    run(&mut owner, 3, &[reduce(place(3, SIDE_BUY, 1.0))]);
    let terminal = snapshot(&owner);
    population(&terminal, 3, 3, 3, 0);
    money(
        &terminal,
        &[0.0],
        &[0.0],
        [1000.0, 1039.38, 40.0, 0.62, 0.0, 0.0, 0.0],
    );
    fact(
        &terminal.rows[2],
        (2, 3, 0, 0, 2),
        [-1.0, 0.0, 1.0, 90.0, 20.0, 0.09, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_contract_multiplier_scales_pnl_and_fee_not_quantity() {
    let mut owner = engine(
        market(&[[100.0; 4], [100.0; 4], [110.0; 4]]),
        vec![5.0],
        0.001,
    );
    owner.set_executed_outcome_capture(16).unwrap();
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0)]);
    let exit = run(&mut owner, 2, &[reduce(place(2, SIDE_SELL, 2.0))]);
    close(exit.equity, 1097.9);
    let s = snapshot(&owner);
    population(&s, 2, 2, 2, 0);
    money(
        &s,
        &[0.0],
        &[0.0],
        [1000.0, 1097.9, 100.0, 2.1, 0.0, 0.0, 0.0],
    );
    fact(
        &s.rows[0],
        (0, 1, 0, 0, 0),
        [0.0, 2.0, 2.0, 100.0, 0.0, 1.0, 0.0, 0.0],
    );
    fact(
        &s.rows[1],
        (1, 2, 0, 0, 1),
        [2.0, 0.0, -2.0, 110.0, 100.0, 1.1, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_multiple_symbols_keep_open_residuals_separate() {
    let prices = vec![100.0, 50.0, 100.0, 50.0, 110.0, 40.0];
    let data = Arc::new(
        FullMarketData::new(
            vec![10, 20, 30],
            prices.clone(),
            prices.clone(),
            prices.clone(),
            prices,
            vec![0.0; 6],
            vec![0.0; 6],
            vec![false; 3],
            2,
        )
        .unwrap(),
    );
    let mut owner = engine(data, vec![1.0, 1.0], 0.001);
    owner.set_executed_outcome_capture(16).unwrap();
    let mut short = place(2, SIDE_SELL, 3.0);
    short.0[1] = 1;
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0), short]);
    let exit = run(&mut owner, 2, &[reduce(place(3, SIDE_SELL, 1.0))]);
    close(exit.equity, 1049.54);
    let s = snapshot(&owner);
    assert!(s.complete);
    population(&s, 3, 3, 3, 0);
    money(
        &s,
        &[1.0, -3.0],
        &[10.0, 30.0],
        [1000.0, 1049.54, 10.0, 0.46, 0.0, 0.0, 0.0],
    );
    fact(
        &s.rows[0],
        (0, 1, 0, 0, 0),
        [0.0, 2.0, 2.0, 100.0, 0.0, 0.2, 0.0, 0.0],
    );
    fact(
        &s.rows[1],
        (1, 1, 0, 1, 1),
        [0.0, -3.0, -3.0, 50.0, 0.0, 0.15, 0.0, 0.0],
    );
    fact(
        &s.rows[2],
        (2, 2, 0, 0, 2),
        [2.0, 1.0, -1.0, 110.0, 10.0, 0.11, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_funding_sign_and_entitlement_precede_close_fill() {
    for (side, rate, cost, equity, terminal) in [
        (SIDE_BUY, 0.1, 10.0, 989.8, 2.0),
        (SIDE_BUY, -0.1, -10.0, 1009.8, 2.0),
        (SIDE_SELL, 0.1, -10.0, 1009.8, 0.0),
        (SIDE_SELL, -0.1, 10.0, 989.8, 0.0),
    ] {
        let mut data = (*market(&[[100.0; 4], [100.0; 4], [100.0, 120.0, 90.0, 100.0]])).clone();
        data.funding[2] = rate;
        data.funding_mask[2] = true;
        let mut owner = engine(Arc::new(data), vec![1.0], 0.001);
        owner.set_executed_outcome_capture(16).unwrap();
        run(&mut owner, 0, &[]);
        run(&mut owner, 1, &[place(1, side, 1.0)]);
        let mut close_fill = place(2, SIDE_BUY, 1.0);
        close_fill.0[3] = ORDER_STOP_LIMIT;
        close_fill.1 = [1.0, 100.0, 115.0];
        let result = run(&mut owner, 2, &[close_fill]);
        close(result.funding, cost);
        close(result.equity, equity);
        assert_eq!(result.positions, vec![terminal]);
        assert_eq!(result.fills, vec![vec![2.0, 0.0, 1.0, 1.0, 100.0, 0.1]]);
        let s = snapshot(&owner);
        population(&s, 2, 3, 3, 0);
        money(
            &s,
            &[terminal],
            &[0.0],
            [1000.0, equity, 0.0, 0.2, cost, 0.0, 0.0],
        );
        let entitled = side as f64;
        fact(
            &s.rows[0],
            (0, 1, 0, 0, 0),
            [0.0, entitled, entitled, 100.0, 0.0, 0.1, 0.0, 0.0],
        );
        fact(
            &s.rows[1],
            (1, 2, 1, 0, -1),
            [entitled, entitled, 0.0, 0.0, 0.0, 0.0, cost, 0.0],
        );
        fact(
            &s.rows[2],
            (2, 2, 0, 0, 1),
            [entitled, terminal, 1.0, 100.0, 0.0, 0.1, 0.0, 0.0],
        );
    }
}

#[test]
fn executed_outcomes_empty_and_pure_reject_have_no_trade_economics() {
    for reject in [false, true] {
        let mut data = (*market(&[[100.0; 4]; 2])).clone();
        data.funding[1] = 0.1;
        data.funding_mask[1] = true;
        let mut owner = engine(Arc::new(data), vec![1.0], 0.001);
        owner.set_executed_outcome_capture(16).unwrap();
        run(&mut owner, 0, &[]);
        let commands = if reject {
            vec![place(1, SIDE_BUY, 0.0)]
        } else {
            vec![]
        };
        let result = run(&mut owner, 1, &commands);
        assert_eq!(result.rejected_count, if reject { 1 } else { 0 });
        if reject {
            assert_eq!(result.events[0][0], EVENT_REJECT);
        }
        assert!(result.fills.is_empty());
        close(result.equity, 1000.0);
        close(result.fee, 0.0);
        close(result.funding, 0.0);
        let s = snapshot(&owner);
        assert!(s.complete);
        assert!(!s.non_fill_liquidation);
        population(&s, 0, 0, 0, 0);
        money(
            &s,
            &[0.0],
            &[0.0],
            [1000.0, 1000.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        );
    }
}

#[test]
fn executed_outcomes_capture_off_on_preserves_money_fills_and_policy() {
    let mut data = (*market(&[[100.0; 4], [100.0; 4], [120.0; 4], [130.0; 4], [90.0; 4]])).clone();
    data.funding[3] = 0.01;
    data.funding_mask[3] = true;
    let data = Arc::new(data);
    let mut off = engine(Arc::clone(&data), vec![1.0], 0.001);
    let mut on = engine(data, vec![1.0], 0.001);
    on.set_executed_outcome_capture(16).unwrap();
    let commands = [
        vec![],
        vec![place(1, SIDE_BUY, 2.0)],
        vec![place(2, SIDE_BUY, 2.0), place(99, SIDE_BUY, 0.0)],
        vec![reduce(place(3, SIDE_SELL, 1.0))],
        vec![reduce(place(4, SIDE_SELL, 3.0))],
    ];
    for (bar, commands) in commands.iter().enumerate() {
        let a = run(&mut off, bar, commands);
        let b = run(&mut on, bar, commands);
        close(a.equity, [1000.0, 999.8, 1039.56, 1075.53, 955.26][bar]);
        close(a.fee, [0.0, 0.2, 0.24, 0.13, 0.27][bar]);
        close(a.funding, [0.0, 0.0, 0.0, 3.9, 0.0][bar]);
        close(a.turnover, [0.0, 200.0, 240.0, 130.0, 270.0][bar]);
        assert_eq!(a.positions, vec![[0.0, 2.0, 4.0, 3.0, 0.0][bar]]);
        for (left, right) in [
            (a.equity, b.equity),
            (a.fee, b.fee),
            (a.funding, b.funding),
            (a.turnover, b.turnover),
            (a.initial_margin, b.initial_margin),
            (a.maintenance_margin, b.maintenance_margin),
        ] {
            assert_eq!(left.to_bits(), right.to_bits());
        }
        assert_eq!(a.positions, b.positions);
        assert_eq!(a.fills, b.fills);
        assert_eq!(a.events, b.events);
        assert_eq!(a.active_orders, b.active_orders);
        assert_eq!(a.fill_count, b.fill_count);
        assert_eq!(a.event_count, b.event_count);
        assert_eq!(a.rejected_count, b.rejected_count);
        assert_eq!(a.canceled_count, b.canceled_count);
        assert_eq!(a.canceled_event_count, b.canceled_event_count);
        assert_eq!(a.replace_count, b.replace_count);
        assert_eq!(a.liquidated, b.liquidated);
        assert_eq!(a.liquidation_bar, b.liquidation_bar);
        assert_eq!(a.liquidation_reason, b.liquidation_reason);
        assert_eq!(off.chronological_records(), on.chronological_records());
        assert!(off.executed_outcome_snapshot().unwrap().is_none());
    }
    let s = snapshot(&on);
    population(&s, 4, 5, 5, 0);
    money(
        &s,
        &[0.0],
        &[0.0],
        [1000.0, 955.26, -40.0, 0.84, 3.9, 0.0, 0.0],
    );
    fact(
        &s.rows[3],
        (3, 3, 1, 0, -1),
        [3.0, 3.0, 0.0, 0.0, 0.0, 0.0, 3.9, 0.0],
    );
}

#[test]
fn executed_outcomes_row_cap_retains_prefix_but_not_partial_totals() {
    for limit in [1, 2] {
        let mut owner = captured(&[[100.0; 4], [100.0; 4], [110.0; 4]], limit);
        run(&mut owner, 0, &[]);
        run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0)]);
        run(&mut owner, 2, &[reduce(place(2, SIDE_SELL, 2.0))]);
        let s = snapshot(&owner);
        assert_eq!(s.capture_limit, limit);
        assert_eq!(s.processed_bar, 2);
        // Calendar completion does not hide independently reported truncation.
        assert!(s.complete);
        assert!(!s.non_fill_liquidation);
        population(&s, 2, 2, limit, (2 - limit) as u64);
        money(
            &s,
            &[0.0],
            &[0.0],
            [1000.0, 1019.58, 20.0, 0.42, 0.0, 0.0, 0.0],
        );
        fact(
            &s.rows[0],
            (0, 1, 0, 0, 0),
            [0.0, 2.0, 2.0, 100.0, 0.0, 0.2, 0.0, 0.0],
        );
        if limit == 2 {
            fact(
                &s.rows[1],
                (1, 2, 0, 0, 1),
                [2.0, 0.0, -2.0, 110.0, 20.0, 0.22, 0.0, 0.0],
            );
        }
    }
}

#[test]
fn executed_outcomes_reset_retains_limit_and_clears_basis_totals_and_drops() {
    let mut owner = captured(&[[100.0; 4], [100.0; 4], [110.0; 4]], 1);
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0)]);
    run(&mut owner, 2, &[reduce(place(2, SIDE_SELL, 2.0))]);
    let saved = snapshot(&owner);
    owner.reset();
    let empty = snapshot(&owner);
    assert_eq!(
        (empty.capture_limit, empty.bar_count, empty.processed_bar),
        (1, 3, -1)
    );
    assert!(!empty.complete);
    assert!(!empty.non_fill_liquidation);
    population(&empty, 0, 0, 0, 0);
    money(
        &empty,
        &[0.0],
        &[0.0],
        [1000.0, 1000.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    );
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_SELL, 1.0)]);
    run(&mut owner, 2, &[reduce(place(2, SIDE_BUY, 1.0))]);
    let again = snapshot(&owner);
    population(&again, 2, 2, 1, 1);
    money(
        &again,
        &[0.0],
        &[0.0],
        [1000.0, 989.79, -10.0, 0.21, 0.0, 0.0, 0.0],
    );
    fact(
        &again.rows[0],
        (0, 1, 0, 0, 0),
        [0.0, -1.0, -1.0, 100.0, 0.0, 0.1, 0.0, 0.0],
    );
    population(&saved, 2, 2, 1, 1);
    money(
        &saved,
        &[0.0],
        &[0.0],
        [1000.0, 1019.58, 20.0, 0.42, 0.0, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_snapshot_is_passive_detached_and_not_a_finalizer() {
    let mut owner = captured(&[[100.0; 4], [100.0; 4], [110.0; 4]], 16);
    let before = owner.runtime_status();
    let pristine = snapshot(&owner);
    assert_eq!(owner.runtime_status(), before);
    assert_eq!(pristine.processed_bar, -1);
    assert!(!pristine.complete);
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0)]);
    let saved = snapshot(&owner);
    let status = owner.runtime_status();
    same_snapshot(&saved, &snapshot(&owner));
    assert_eq!(owner.runtime_status(), status);
    let mut detached = snapshot(&owner);
    detached.rows[0].fee = 999.0;
    detached.terminal_positions[0] = 999.0;
    detached.terminal_unrealized[0] = 999.0;
    detached.total_realized = 999.0;
    detached.capture_limit = 1;
    same_snapshot(&saved, &snapshot(&owner));
    let terminal = run(&mut owner, 2, &[reduce(place(2, SIDE_SELL, 2.0))]);
    close(terminal.equity, 1019.58);
    assert_eq!(saved.processed_bar, 1);
    assert!(!saved.complete);
    money(
        &saved,
        &[2.0],
        &[0.0],
        [1000.0, 999.8, 0.0, 0.2, 0.0, 0.0, 0.0],
    );
    fact(
        &saved.rows[0],
        (0, 1, 0, 0, 0),
        [0.0, 2.0, 2.0, 100.0, 0.0, 0.2, 0.0, 0.0],
    );
    let complete = snapshot(&owner);
    let final_status = owner.runtime_status();
    same_snapshot(&complete, &snapshot(&owner));
    assert_eq!(owner.runtime_status(), final_status);
    owner.reset();
    money(
        &complete,
        &[0.0],
        &[0.0],
        [1000.0, 1019.58, 20.0, 0.42, 0.0, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_retry_abort_restore_basis_funding_rows_and_counters() {
    let mut data = (*market(&[[100.0; 4], [100.0; 4], [110.0; 4], [90.0; 4]])).clone();
    data.funding[2] = 0.1;
    data.funding_mask[2] = true;
    let mut owner = engine(Arc::new(data), vec![1.0], 0.001);
    owner.set_executed_outcome_capture(3).unwrap();
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 2.0)]);
    let committed = snapshot(&owner);
    owner.begin_bar_transaction(2).unwrap();
    assert!(owner.executed_outcome_snapshot().is_err());
    let tentative = [place(2, SIDE_SELL, 3.0), place(20, SIDE_SELL, 1.0)];
    let first = run(&mut owner, 2, &tentative);
    close(first.equity, 1041.36);
    close(first.funding, -22.0);
    assert!(owner.executed_outcome_snapshot().is_err());
    owner.retry_bar_transaction().unwrap();
    assert!(owner.executed_outcome_snapshot().is_err());
    let retry = run(&mut owner, 2, &tentative);
    close(retry.equity, 1041.36);
    assert_eq!(first.fills, retry.fills);
    assert!(owner.executed_outcome_snapshot().is_err());
    owner.abort_bar_transaction().unwrap();
    same_snapshot(&committed, &snapshot(&owner));
    assert_eq!(owner.next_bar(), 2);
    owner.begin_bar_transaction(2).unwrap();
    let accepted = run(&mut owner, 2, &[reduce(place(3, SIDE_SELL, 1.0))]);
    close(accepted.equity, 1008.69);
    close(accepted.funding, 11.0);
    owner.commit_bar_transaction().unwrap();
    let middle = snapshot(&owner);
    population(&middle, 2, 3, 3, 0);
    money(
        &middle,
        &[1.0],
        &[10.0],
        [1000.0, 1008.69, 10.0, 0.31, 11.0, 0.0, 0.0],
    );
    fact(
        &middle.rows[1],
        (1, 2, 0, 0, 1),
        [2.0, 1.0, -1.0, 110.0, 10.0, 0.11, 0.0, 0.0],
    );
    fact(
        &middle.rows[2],
        (2, 2, 1, 0, -1),
        [1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 11.0, 0.0],
    );
    run(&mut owner, 3, &[reduce(place(4, SIDE_SELL, 1.0))]);
    let terminal = snapshot(&owner);
    population(&terminal, 3, 4, 3, 1);
    money(
        &terminal,
        &[0.0],
        &[0.0],
        [1000.0, 988.6, 0.0, 0.4, 11.0, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_capture_requires_valid_limit_and_pristine_configured_v4() {
    let data = market(&[[100.0; 4]; 2]);
    let mut legacy = unconfigured(Arc::clone(&data), vec![1.0], 0.001);
    assert!(legacy.set_executed_outcome_capture(16).is_err());
    legacy
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
        .unwrap();
    assert!(legacy.set_executed_outcome_capture(16).is_err());
    assert!(legacy.executed_outcome_snapshot().unwrap().is_none());
    let mut owner = engine(data, vec![1.0], 0.001);
    assert!(owner.set_executed_outcome_capture(16_385).is_err());
    assert!(owner.set_executed_outcome_capture(usize::MAX).is_err());
    assert!(owner.executed_outcome_snapshot().unwrap().is_none());
    owner.set_executed_outcome_capture(16_384).unwrap();
    assert_eq!(snapshot(&owner).capture_limit, 16_384);
    let before = snapshot(&owner);
    assert!(owner.set_executed_outcome_capture(16_385).is_err());
    same_snapshot(&before, &snapshot(&owner));
    owner.set_executed_outcome_capture(0).unwrap();
    assert!(owner.executed_outcome_snapshot().unwrap().is_none());
    owner.set_executed_outcome_capture(1).unwrap();
    let enabled = snapshot(&owner);
    owner.begin_bar_transaction(0).unwrap();
    assert!(owner.set_executed_outcome_capture(16).is_err());
    assert!(owner.set_executed_outcome_capture(0).is_err());
    owner.abort_bar_transaction().unwrap();
    same_snapshot(&enabled, &snapshot(&owner));
    run(&mut owner, 0, &[]);
    let after_opening = snapshot(&owner);
    assert!(owner.set_executed_outcome_capture(16).is_err());
    assert!(owner.set_executed_outcome_capture(0).is_err());
    same_snapshot(&after_opening, &snapshot(&owner));
    run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)]);
    let s = snapshot(&owner);
    population(&s, 1, 1, 1, 0);
    money(&s, &[1.0], &[0.0], [1000.0, 999.9, 0.0, 0.1, 0.0, 0.0, 0.0]);
    fact(
        &s.rows[0],
        (0, 1, 0, 0, 0),
        [0.0, 1.0, 1.0, 100.0, 0.0, 0.1, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_poisoned_owner_rejects_snapshot_until_reset() {
    let mut owner = captured(&[[100.0; 4]; 2], 16);
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)]);
    let saved = snapshot(&owner);
    let failure = owner.mark_output_incomplete("required output sink failed".into());
    assert_eq!(failure.code, RuntimeErrorCodeV1::OutputIncomplete);
    let status = owner.runtime_status();
    assert!(owner.executed_outcome_snapshot().is_err());
    assert_eq!(owner.runtime_status(), status);
    assert!(owner.set_executed_outcome_capture(0).is_err());
    money(
        &saved,
        &[1.0],
        &[0.0],
        [1000.0, 999.9, 0.0, 0.1, 0.0, 0.0, 0.0],
    );
    owner.reset();
    let reset = snapshot(&owner);
    population(&reset, 0, 0, 0, 0);
    money(
        &reset,
        &[0.0],
        &[0.0],
        [1000.0, 1000.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    );
}

#[test]
fn executed_outcomes_opening_liquidation_has_no_invented_fill_or_realized_exit() {
    for (opening, terminated, adjustment) in [(40.0, -1140.0, 140.76), (47.6, -995.6, -3.64)] {
        let mut owner = engine(
            market(&[[100.0; 4], [100.0; 4], [opening; 4]]),
            vec![1.0],
            0.0004,
        );
        owner.set_executed_outcome_capture(16).unwrap();
        run(&mut owner, 0, &[]);
        let entry = run(&mut owner, 1, &[place(1, SIDE_BUY, 19.0)]);
        close(entry.fee, 0.76);
        let result = run(&mut owner, 2, &[reduce(place(2, SIDE_SELL, 19.0))]);
        assert!(result.liquidated);
        assert_eq!(result.liquidation_reason, LIQ_INTRABAR);
        assert!(result.fills.is_empty());
        assert_eq!(result.fill_count, 0);
        assert_eq!(result.positions, vec![0.0]);
        close(result.equity, 0.0);
        close(result.fee, 0.0);
        close(result.funding, 0.0);
        let s = snapshot(&owner);
        assert!(s.complete);
        assert!(s.non_fill_liquidation);
        population(&s, 1, 3, 3, 0);
        money(
            &s,
            &[0.0],
            &[0.0],
            [1000.0, 0.0, 0.0, 0.76, 0.0, adjustment, terminated],
        );
        fact(
            &s.rows[0],
            (0, 1, 0, 0, 0),
            [0.0, 19.0, 19.0, 100.0, 0.0, 0.76, 0.0, 0.0],
        );
        fact(
            &s.rows[1],
            (1, 2, 2, 0, -1),
            [19.0, 0.0, 0.0, opening, 0.0, 0.0, 0.0, 0.0],
        );
        fact(
            &s.rows[2],
            (2, 2, 3, -1, -1),
            [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, adjustment],
        );
    }
}

#[test]
fn executed_outcomes_funding_liquidation_separates_termination_and_zeroing() {
    let mut data = (*market(&[[100.0; 4], [100.0; 4], [100.0, 105.0, 100.0, 105.0]])).clone();
    data.funding[2] = 0.6;
    data.funding_mask[2] = true;
    let mut owner = engine(Arc::new(data), vec![1.0], 0.0004);
    owner.set_executed_outcome_capture(16).unwrap();
    run(&mut owner, 0, &[]);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 19.0)]);
    let result = run(&mut owner, 2, &[]);
    assert!(result.liquidated);
    assert_eq!(result.liquidation_reason, LIQ_AFTER_FUNDING);
    assert!(result.fills.is_empty());
    close(result.funding, 1197.0);
    close(result.fee, 0.0);
    close(result.equity, 0.0);
    let s = snapshot(&owner);
    assert!(s.complete);
    assert!(s.non_fill_liquidation);
    population(&s, 1, 4, 4, 0);
    money(
        &s,
        &[0.0],
        &[0.0],
        [1000.0, 0.0, 0.0, 0.76, 1197.0, 102.76, 95.0],
    );
    fact(
        &s.rows[1],
        (1, 2, 1, 0, -1),
        [19.0, 19.0, 0.0, 0.0, 0.0, 0.0, 1197.0, 0.0],
    );
    fact(
        &s.rows[2],
        (2, 2, 2, 0, -1),
        [19.0, 0.0, 0.0, 105.0, 0.0, 0.0, 0.0, 0.0],
    );
    fact(
        &s.rows[3],
        (3, 2, 3, -1, -1),
        [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 102.76],
    );
    owner.reset();
    let reset = snapshot(&owner);
    assert_eq!(reset.capture_limit, 16);
    assert!(!reset.complete);
    assert!(!reset.non_fill_liquidation);
    population(&reset, 0, 0, 0, 0);
    money(
        &reset,
        &[0.0],
        &[0.0],
        [1000.0, 1000.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    );
}
