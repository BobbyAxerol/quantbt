//! Literal financial witnesses on FullSession, distinct from observer tests.
use super::*;
use crate::session::chronology::{ChronologicalOHLCV1, ModeledPathV1};
use crate::session::*;
use std::sync::Arc;
type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);

fn engine(
    bars: &[[f64; 4]],
    path: ModeledPathV1,
    step: f64,
    capacity: Option<Vec<f64>>,
    fee: f64,
) -> FullSession {
    engine_profile(bars, path, step, capacity, fee, false, None)
}
#[allow(clippy::too_many_arguments)]
fn engine_profile(
    bars: &[[f64; 4]],
    path: ModeledPathV1,
    step: f64,
    capacity: Option<Vec<f64>>,
    fee: f64,
    close: bool,
    funding: Option<Vec<f64>>,
) -> FullSession {
    let funding = funding.unwrap_or_else(|| vec![0.; bars.len()]);
    let mask = funding.iter().map(|f| *f != 0.).collect();
    let data = Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64).map(|b| b * 10).collect(),
            bars.iter().map(|b| b[0]).collect(),
            bars.iter().map(|b| b[1]).collect(),
            bars.iter().map(|b| b[2]).collect(),
            bars.iter().map(|b| b[3]).collect(),
            vec![0.; bars.len()],
            funding,
            mask,
            1,
        )
        .unwrap(),
    );
    let mut s =
        FullSession::new(data, vec![1.], vec![10.], vec![fee], 1000., 0.005, 0., true).unwrap();
    let profile = ChronologicalOHLCV1::new((0..bars.len() as i64).map(|b| b * 10).collect(), path);
    s.set_chronological_ohlc(
        if close {
            profile.with_close_ingress()
        } else {
            profile
        },
        vec![0.],
    )
    .unwrap();
    s.set_chronological_order_views(true).unwrap();
    s.set_chronological_order_journal(true).unwrap();
    s.set_owned_execution_v1(vec![step], vec![step], capacity, true, 128)
        .unwrap();
    s.set_executed_outcome_capture(128).unwrap();
    s
}
fn command(id: i64, side: i64, qty: f64) -> Command {
    let mut c = [0; CODE_WIDTH];
    c[0] = ACTION_PLACE;
    c[2] = side;
    c[3] = ORDER_MARKET;
    c[4] = TIF_GTC;
    c[6] = id;
    c[7] = -1;
    c[8] = -1;
    c[9] = id;
    c[10] = -1;
    c[12] = id;
    (c, [qty, 0., 0.], -1)
}
fn policy() -> OwnedProtectionPolicyV1 {
    OwnedProtectionPolicyV1 {
        take_profit_pct: Some(0.03),
        stop_loss_pct: Some(0.05),
        adopt_inventory: true,
        allow_reversal: true,
        refill_after_partial_tp: false,
    }
}
fn meta(id: i64, owner: i64, role: OwnedOrderRoleV1) -> OwnedCommandPolicyV1 {
    OwnedCommandPolicyV1 {
        source_index: id,
        owner,
        role,
        close_group_on_flat: false,
        exclusive_symbol: false,
        protection: None,
        target: None,
    }
}
fn bracket(s: &mut FullSession, id: i64, qty: f64, target: Option<f64>) -> Vec<Command> {
    let p = policy();
    let mut rows = vec![command(id, SIDE_BUY, qty)];
    let mut root = meta(
        id,
        1,
        if target.is_some() {
            OwnedOrderRoleV1::Target
        } else {
            OwnedOrderRoleV1::Entry
        },
    );
    root.protection = Some(p.clone());
    root.target = target.map(|value| OwnedTargetV1 {
        value,
        basis: TargetBasisV1::Units,
        limit_offset_pct: None,
    });
    let mut metadata = vec![root];
    for (offset, role, kind) in [
        (1, OwnedOrderRoleV1::TakeProfit, ORDER_LIMIT),
        (2, OwnedOrderRoleV1::StopLoss, ORDER_STOP_MARKET),
    ] {
        let mut child = command(id + offset, SIDE_SELL, qty);
        child.0[3] = kind;
        child.0[5] = 1;
        child.0[8] = id;
        child.0[9] = id;
        child.0[10] = id;
        child.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
        if kind == ORDER_LIMIT {
            child.1[1] = 1.;
        } else {
            child.1[2] = 1.;
        }
        let mut m = meta(id + offset, 1, role);
        m.protection = Some(p.clone());
        m.close_group_on_flat = true;
        rows.push(child);
        metadata.push(m);
    }
    s.register_owned_commands_v1(3, metadata).unwrap();
    rows
}
fn run(s: &mut FullSession, bar: usize, rows: &[Command]) -> FullStepResult {
    let result = s.step_with_mask(
        bar,
        &rows.iter().flat_map(|r| r.0).collect::<Vec<_>>(),
        &rows.iter().flat_map(|r| r.1).collect::<Vec<_>>(),
        &rows.iter().map(|r| r.2).collect::<Vec<_>>(),
        rows.len(),
        OUTPUT_ALL,
    );
    eprintln!(
        "NATIVE_ACCOUNT_PREFIX bar={bar} equity={} positions={:?} actual_fills={:?} result={:?}",
        s.equity,
        s.positions,
        s.owned_execution_view_v1().unwrap().book.fills,
        result
            .as_ref()
            .map(|o| (o.fill_count, o.rejected_count, o.canceled_count))
    );
    let out = result.unwrap();
    s.validate_lifecycle_indexes().unwrap();
    out
}
fn near(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-9, "actual={a}, expected={b}");
}
fn reconciled(s: &FullSession, net: f64) {
    near(
        s.owned_execution_mark_v1().unwrap().unwrap().total_net_pnl,
        net,
    );
    let journal = s.executed_outcome_snapshot().unwrap().unwrap();
    assert!(!journal.invalid, "{journal:?}");
    near(journal.terminal_equity - 1000., net);
}

#[test]
fn actual_tp_prices_fees_and_closed_journal_both_paths() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let mut s = engine(
            &[[100.; 4], [100.; 4], [100., 104., 100., 100.]],
            path,
            1.,
            None,
            0.001,
        );
        let rows = bracket(&mut s, 1, 1., None);
        run(&mut s, 0, &[]);
        let entry = run(&mut s, 1, &rows);
        near(entry.equity, 999.9);
        assert_eq!(entry.fill_count, 1);
        let exit = run(&mut s, 2, &[]);
        near(exit.equity, 1002.797);
        assert_eq!(exit.fill_count, 1);
        assert_eq!(s.positions, vec![0.]);
        let book = &s.owned_execution_view_v1().unwrap().book;
        assert_eq!(
            book.fills
                .iter()
                .map(|f| (f.quantity, f.price))
                .collect::<Vec<_>>(),
            vec![(1., 100.), (-1., 103.)]
        );
        assert_eq!(s.orders_len(), 0);
        reconciled(&s, 2.797);
    }
}

#[test]
fn partial_tp_keeps_stop_and_closes_only_accepted_capacity() {
    let mut s = engine(
        &[
            [100.; 4],
            [100.; 4],
            [100., 104., 100., 100.],
            [100., 100., 94., 100.],
        ],
        ModeledPathV1::OHLC,
        1.,
        Some(vec![0., 2., 1., 1.]),
        0.001,
    );
    let rows = bracket(&mut s, 1, 2., None);
    run(&mut s, 0, &[]);
    run(&mut s, 1, &rows);
    let partial = run(&mut s, 2, &[]);
    near(partial.equity, 1002.697);
    assert_eq!(s.positions, vec![1.]);
    for row in s.chronological_active_orders().rows() {
        let latest = s
            .chronological_order_journal()
            .unwrap()
            .iter()
            .rev()
            .find(|r| r.order_id == row[0] as i64)
            .unwrap();
        assert_eq!(latest.qty, row[4]);
    }
    let state = s.owned_execution_view_v1().unwrap();
    assert!(state.cycles[0].closing);
    for (_, o) in s.orders.iter() {
        if s.owned_managed(o) {
            assert_eq!(o.qty, 1.);
        }
    }
    let exit = run(&mut s, 3, &[]);
    near(exit.equity, 997.602);
    assert_eq!(s.positions, vec![0.]);
    let state = s.owned_execution_view_v1().unwrap();
    assert_eq!(state.book.fills.len(), 3);
    assert_eq!(state.book.fills[2].price, 95.);
    assert_eq!(state.capacity_totals(), &[4.]);
    reconciled(&s, -2.398);
}

#[test]
fn durable_partial_tp_restores_remaining_stop_and_owner_cycle_without_extra_fill() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let bars = [
            [100.; 4],
            [100.; 4],
            [100., 104., 100., 100.],
            [100., 100., 94., 100.],
        ];
        let capacity = Some(vec![0., 2., 1., 1.]);
        let mut s = engine(&bars, path, 1., capacity.clone(), 0.001);
        let rows = bracket(&mut s, 1, 2., None);
        run(&mut s, 0, &[]);
        run(&mut s, 1, &rows);
        run(&mut s, 2, &[]);
        let expected = s.executed_outcome_snapshot().unwrap();
        let book = s.owned_execution_view_v1().unwrap();
        let fills = book.book.fills.clone();
        let marks = book.book.marks.clone();
        assert!(book.cycles[0].closing);
        assert_eq!(s.positions, vec![1.]);
        let bytes = s
            .checkpoint_session(
                CallerStateV1::new("partial.tp.durable.v1".into(), vec![2]).unwrap(),
            )
            .unwrap()
            .durable_bytes()
            .unwrap();
        drop(s);
        let mut restored = engine(&bars, path, 1., capacity, 0.001);
        restored
            .restore_durable_session(&bytes, "partial.tp.durable.v1")
            .unwrap();
        let book = restored.owned_execution_view_v1().unwrap();
        assert!(book.cycles[0].closing);
        assert_eq!(book.book.fills, fills);
        assert_eq!(book.book.marks, marks);
        assert_eq!(restored.executed_outcome_snapshot().unwrap(), expected);
        let exit = run(&mut restored, 3, &[]);
        assert_eq!(exit.fill_count, 1);
        near(exit.equity, 997.602);
        assert_eq!(restored.positions, vec![0.]);
        assert_eq!(restored.orders_len(), 0);
        let state = restored.owned_execution_view_v1().unwrap();
        assert_eq!(state.book.fill_count, 3);
        assert_eq!(state.book.fills[2].price, 95.);
        assert_eq!(state.capacity_totals(), &[4.]);
        reconciled(&restored, -2.398);
    }
}

#[test]
fn owner_only_reduce_cannot_borrow_another_strategy() {
    let mut s = engine(&[[100.; 4]; 4], ModeledPathV1::OHLC, 1., None, 0.001);
    s.register_owned_commands_v1(
        3,
        vec![
            meta(1, 1, OwnedOrderRoleV1::Plain),
            meta(2, 2, OwnedOrderRoleV1::Plain),
            meta(3, 1, OwnedOrderRoleV1::Plain),
        ],
    )
    .unwrap();
    run(&mut s, 0, &[]);
    run(
        &mut s,
        1,
        &[command(1, SIDE_BUY, 1.), command(2, SIDE_BUY, 2.)],
    );
    let mut reduce = command(3, SIDE_SELL, 5.);
    reduce.0[5] = 1;
    let out = run(&mut s, 2, &[reduce]);
    run(&mut s, 3, &[]);
    assert_eq!(out.fill_count, 1);
    assert_eq!(s.positions, vec![2.]);
    let state = s.owned_execution_view_v1().unwrap();
    assert_eq!(state.book.quantity(1, 0), 0.);
    assert_eq!(state.book.quantity(2, 0), 2.);
    assert_eq!(state.book.fills.last().unwrap().quantity, -1.);
    reconciled(&s, -0.4);
}

#[test]
fn fractional_lattice_and_equal_price_journal_close_without_false_win() {
    let mut s = engine(&[[100.6; 4]; 5], ModeledPathV1::OHLC, 0.001, None, 0.);
    s.register_owned_commands_v1(
        2,
        (1..=3)
            .map(|id| meta(id, 1, OwnedOrderRoleV1::Plain))
            .collect(),
    )
    .unwrap();
    run(&mut s, 0, &[]);
    run(&mut s, 1, &[command(1, SIDE_BUY, 0.1)]);
    run(&mut s, 2, &[command(2, SIDE_BUY, 0.2)]);
    let mut exit = command(3, SIDE_SELL, 0.3);
    exit.0[5] = 1;
    run(&mut s, 3, &[exit]);
    run(&mut s, 4, &[]);
    assert_eq!(s.positions, vec![0.]);
    let state = s.owned_execution_view_v1().unwrap();
    assert_eq!(state.book.lots[0].realized, 0.);
    assert_eq!(state.book.quantity(1, 0), 0.);
    reconciled(&s, 0.);
    assert_eq!(
        s.executed_outcome_snapshot()
            .unwrap()
            .unwrap()
            .total_realized,
        0.
    );
}

#[test]
fn rollback_restores_partial_policy_inventory_capacity_and_journal() {
    let mut s = engine(
        &[[100.; 4], [100.; 4], [100., 104., 100., 100.]],
        ModeledPathV1::OHLC,
        1.,
        Some(vec![0., 2., 1.]),
        0.001,
    );
    let rows = bracket(&mut s, 1, 2., None);
    run(&mut s, 0, &[]);
    run(&mut s, 1, &rows);
    s.begin_bar_transaction(2).unwrap();
    run(&mut s, 2, &[]);
    assert_eq!(s.positions, vec![1.]);
    assert!(s.executed_outcome_snapshot().is_err());
    s.abort_bar_transaction().unwrap();
    assert_eq!(s.positions, vec![2.]);
    let state = s.owned_execution_view_v1().unwrap();
    assert_eq!(state.book.fills.len(), 1);
    assert!(!state.cycles[0].closing);
    assert_eq!(state.capacity_totals(), &[2.]);
    run(&mut s, 2, &[]);
    assert_eq!(s.positions, vec![1.]);
    assert_eq!(s.owned_execution_view_v1().unwrap().book.fills.len(), 2);
    reconciled(&s, 2.697);
}

#[test]
fn reset_releases_previous_owner_policy_and_closed_group_state() {
    let mut s = engine(
        &[[100.; 4], [100.; 4], [100., 104., 100., 100.]],
        ModeledPathV1::OHLC,
        1.,
        None,
        0.001,
    );
    let rows = bracket(&mut s, 1, 1., None);
    run(&mut s, 0, &[]);
    run(&mut s, 1, &rows);
    run(&mut s, 2, &[]);
    s.reset();
    let state = s.owned_execution_view_v1().unwrap();
    assert!(
        state.book.fills.is_empty() && state.cycles.is_empty() && state.closed_groups().is_empty()
    );
    assert_eq!(state.owner_count(), 1);
    assert_eq!(s.positions, vec![0.]);
    near(s.equity, 1000.);
    let rows = bracket(&mut s, 10, 1., None);
    run(&mut s, 0, &[]);
    run(&mut s, 1, &rows);
    run(&mut s, 2, &[]);
    assert_eq!(s.owned_execution_view_v1().unwrap().book.fills.len(), 2);
    reconciled(&s, 2.797);
}

#[test]
fn explicit_zero_target_flattens_a_partially_closed_cycle() {
    let mut s = engine(
        &[[100.; 4], [100.; 4], [100., 104., 100., 100.], [100.; 4]],
        ModeledPathV1::OHLC,
        1.,
        Some(vec![0., 2., 1., 1.]),
        0.001,
    );
    let first = bracket(&mut s, 1, 2., Some(2.));
    let flatten = bracket(&mut s, 10, 1., Some(0.));
    run(&mut s, 0, &[]);
    run(&mut s, 1, &first);
    run(&mut s, 2, &[]);
    let out = run(&mut s, 3, &flatten);
    assert_eq!(out.fill_count, 1);
    assert_eq!(s.positions, vec![0.]);
    near(out.equity, 1002.597);
    let state = s.owned_execution_view_v1().unwrap();
    assert_eq!(state.book.fills.len(), 3);
    assert_eq!(state.book.fills[2].quantity, -1.);
    assert_eq!(state.book.fills[2].price, 100.);
    reconciled(&s, 2.597);
}

#[test]
fn satisfied_target_adopts_inventory_without_entry_execution() {
    let mut s = engine(
        &[[100.; 4], [100.; 4], [100.; 4], [100., 104., 100., 100.]],
        ModeledPathV1::OHLC,
        1.,
        None,
        0.001,
    );
    s.register_owned_commands_v1(2, vec![meta(1, 1, OwnedOrderRoleV1::Plain)])
        .unwrap();
    let adoption = bracket(&mut s, 10, 1., Some(1.));
    run(&mut s, 0, &[]);
    run(&mut s, 1, &[command(1, SIDE_BUY, 1.)]);
    let unchanged = run(&mut s, 2, &adoption);
    assert_eq!(unchanged.fill_count, 0);
    assert_eq!(s.positions, vec![1.]);
    let exit = run(&mut s, 3, &[]);
    assert_eq!(exit.fill_count, 1);
    assert_eq!(s.positions, vec![0.]);
    reconciled(&s, 2.797);
}

#[test]
fn ingress_v5_does_not_use_extrema_before_entry() {
    let mut s = engine_profile(
        &[[100.; 4], [100., 120., 80., 110.], [110., 114., 110., 110.]],
        ModeledPathV1::OHLC,
        1.,
        None,
        0.001,
        true,
        None,
    );
    let rows = bracket(&mut s, 1, 1., None);
    run(&mut s, 0, &[]);
    let entry = run(&mut s, 1, &rows);
    assert_eq!(s.event_contract_code, 5);
    assert_eq!(entry.fill_count, 1);
    assert_eq!(s.positions, vec![1.]);
    near(entry.equity, 999.89);
    assert_eq!(
        s.owned_execution_view_v1().unwrap().book.fills[0].price,
        110.
    );
    run(&mut s, 2, &[]);
    assert_eq!(s.positions, vec![0.]);
    near(
        s.owned_execution_view_v1().unwrap().book.fills[1].price,
        113.3,
    );
    reconciled(&s, 3.0767);
}

#[test]
fn ingress_v5_funding_precedes_new_close_exit() {
    let mut s = engine_profile(
        &[[100.; 4], [100.; 4], [100., 110., 100., 110.]],
        ModeledPathV1::OLHC,
        1.,
        None,
        0.001,
        true,
        Some(vec![0., 0., 0.01]),
    );
    s.register_owned_commands_v1(
        2,
        vec![
            meta(1, 1, OwnedOrderRoleV1::Plain),
            meta(2, 1, OwnedOrderRoleV1::Plain),
        ],
    )
    .unwrap();
    run(&mut s, 0, &[]);
    run(&mut s, 1, &[command(1, SIDE_BUY, 1.)]);
    let mut exit = command(2, SIDE_SELL, 1.);
    exit.0[5] = 1;
    let out = run(&mut s, 2, &[exit]);
    near(out.funding, 1.1);
    near(out.equity, 1008.69);
    assert_eq!(s.positions, vec![0.]);
    near(
        s.owned_execution_view_v1().unwrap().book.lots[0].funding,
        1.1,
    );
    reconciled(&s, 8.69);
}

#[test]
fn ingress_v4_standing_gap_tp_precedes_new_reverse_target() {
    let mut s = engine(
        &[[100.; 4], [100.; 4], [110.; 4]],
        ModeledPathV1::OHLC,
        1.,
        None,
        0.001,
    );
    let first = bracket(&mut s, 1, 1., Some(1.));
    let reverse = bracket(&mut s, 10, 1., Some(-1.));
    run(&mut s, 0, &[]);
    run(&mut s, 1, &first);
    let out = run(&mut s, 2, &reverse);
    assert_eq!(out.fill_count, 2);
    assert_eq!(s.positions, vec![-1.]);
    near(out.equity, 1009.68);
    let state = s.owned_execution_view_v1().unwrap();
    assert_eq!(state.book.fills.len(), 3);
    assert_eq!(state.book.fills[1].quantity, -1.);
    assert_eq!(state.book.fills[2].quantity, -1.);
    assert_eq!(state.book.fills[1].price, 110.);
    assert_eq!(state.book.fills[2].price, 110.);
    reconciled(&s, 9.68);
}
#[test]
fn repeated_closed_cycles_report_rejected_old_group_without_poisoning() {
    let mut s = engine(
        &[
            [100.; 4],
            [100., 104., 94., 100.],
            [100.; 4],
            [100.; 4],
            [100., 104., 100., 100.],
            [100.; 4],
        ],
        ModeledPathV1::OHLC,
        1.,
        None,
        0.001,
    );
    let mut first = bracket(&mut s, 1, 1., None);
    let mut safety = command(10, SIDE_BUY, 1.);
    safety.0[3] = ORDER_LIMIT;
    safety.0[9] = 1;
    safety.1[1] = 95.;
    first.push(safety);
    let mut old = command(20, SIDE_BUY, 1.);
    old.0[9] = 1;
    s.register_owned_commands_v1(
        3,
        vec![
            meta(10, 1, OwnedOrderRoleV1::Plain),
            meta(20, 1, OwnedOrderRoleV1::Plain),
        ],
    )
    .unwrap();
    let next = bracket(&mut s, 30, 1., None);
    run(&mut s, 0, &[]);
    run(&mut s, 1, &first);
    let refused = run(&mut s, 2, &[old]);
    assert_eq!(refused.rejected_count, 1);
    assert_eq!(
        s.chronological_command_dispositions().unwrap()[0].reject_code,
        9
    );
    run(&mut s, 3, &next);
    run(&mut s, 4, &[]);
    run(&mut s, 5, &[]);
    assert_eq!(s.positions, vec![0.]);
    assert_eq!(s.owned_execution_view_v1().unwrap().book.fills.len(), 4);
    near(s.equity, 1005.594);
    reconciled(&s, 5.594);
}
