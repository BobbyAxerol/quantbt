//! Original finite accounts for capacity-limited liquidation, no external replay.
use super::*;
use crate::session::CallerStateV1;
type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);
fn near(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-9, "actual={a}, expected={b}");
}
fn owner(
    bars: &[[f64; 4]],
    path: ModeledPathV1,
    close: bool,
    capacity: Vec<f64>,
    funding: Vec<f64>,
) -> FullSession {
    let mask = funding.iter().map(|r| *r != 0.0).collect();
    let market = Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64).map(|i| i * 10).collect(),
            bars.iter().map(|b| b[0]).collect(),
            bars.iter().map(|b| b[1]).collect(),
            bars.iter().map(|b| b[2]).collect(),
            bars.iter().map(|b| b[3]).collect(),
            vec![0.0; bars.len()],
            funding,
            mask,
            1,
        )
        .unwrap(),
    );
    eprintln!(
        "ORIGINAL_CAPACITY_ACCOUNT_INTENT close={close} path={path:?} bars={}",
        bars.len()
    );
    let mut s = FullSession::new(
        market,
        vec![1.0],
        vec![10.0],
        vec![0.0],
        30.0,
        0.1,
        0.0,
        true,
    )
    .unwrap();
    let p = ChronologicalOHLCV1::new((0..bars.len() as i64).map(|i| i * 10).collect(), path);
    s.set_chronological_ohlc(if close { p.with_close_ingress() } else { p }, vec![0.0])
        .unwrap();
    s.set_owned_execution_v1(vec![1.0], vec![1.0], Some(capacity), true, 100)
        .unwrap();
    s.set_capacity_closeout_v2(0.01).unwrap();
    s.set_chronological_order_views(true).unwrap();
    s.set_chronological_order_journal(true).unwrap();
    s.set_executed_outcome_capture(100).unwrap();
    s
}
fn place(id: i64, side: i64, qty: f64) -> Command {
    let mut c = [0; CODE_WIDTH];
    c[0] = ACTION_PLACE;
    c[2] = side;
    c[3] = ORDER_MARKET;
    c[4] = TIF_IOC;
    c[6] = id;
    c[7..11].fill(-1);
    c[12] = id;
    (c, [qty, 0.0, 0.0], -1)
}
fn step(s: &mut FullSession, bar: usize, commands: &[Command], mask: u8) -> FullStepResult {
    let result = s.step_with_mask(
        bar,
        &commands.iter().flat_map(|r| r.0).collect::<Vec<_>>(),
        &commands.iter().flat_map(|r| r.1).collect::<Vec<_>>(),
        &commands.iter().map(|r| r.2).collect::<Vec<_>>(),
        commands.len(),
        mask,
    );
    eprintln!(
        "ORIGINAL_CAPACITY_ACCOUNT_PREFIX bar={bar} equity={} positions={:?} witness={:?} result={:?} audit={:?}",
        s.equity,
        s.positions,
        s.capacity_closeout_witness_v2(),
        result
            .as_ref()
            .map(|r| (r.fill_count, r.fee, r.funding, r.rejected_count)),
        s.executed_outcome_snapshot()
    );
    let out = result.unwrap();
    s.validate_lifecycle_indexes().unwrap();
    out
}
fn long_inputs(close: bool) -> (Vec<[f64; 4]>, Vec<f64>, Vec<f64>) {
    let mut b = vec![
        [100.0; 4],
        [100.0, 100.0, 80.0, 80.0],
        [85.0, 85.0, 70.0, 75.0],
        [75.0, 80.0, 70.0, 75.0],
    ];
    let mut c = vec![0.0, 2.0, 1.0, 1.0];
    let mut f = vec![0.0, 0.0, 0.01, 0.0];
    if close {
        b.insert(1, [100.0; 4]);
        c.insert(2, 0.0);
        f.insert(1, 0.0);
    }
    (b, c, f)
}
#[test]
fn long_liquidation_continues_marks_and_funding_before_flat_only_writeoff() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for close in [false, true] {
            for mask in [0, OUTPUT_ALL] {
                let (b, c, f) = long_inputs(close);
                let mut s = owner(&b, path, close, c, f);
                step(&mut s, 0, &[], mask);
                for bar in 1..b.len() {
                    let commands = if bar == 1 {
                        vec![place(1, SIDE_BUY, 2.0)]
                    } else {
                        vec![]
                    };
                    let r = step(&mut s, bar, &commands, mask);
                    if bar == b.len() - 3 {
                        near(s.equity, -10.0);
                        assert_eq!(s.positions, vec![2.0]);
                        assert!(!s.liquidated);
                        assert_eq!(s.capacity_closeout_witness_v2().unwrap().orders.len(), 0);
                    }
                    if bar == b.len() - 2 {
                        near(s.equity, -11.6);
                        assert_eq!(s.positions, vec![1.0]);
                        near(r.fee, 0.85);
                        near(r.funding, 0.75);
                        assert!(!s.liquidated);
                    }
                }
                let w = s.capacity_closeout_witness_v2().unwrap();
                assert_eq!(w.completed_bar, Some(b.len() - 1));
                assert_eq!(w.trigger_fill_count, Some(1));
                assert_eq!(w.orders.len(), 2);
                near(w.orders[0].execution.price, 85.0);
                near(w.orders[1].execution.price, 75.0);
                near(w.insolvency_writeoff, 12.35);
                near(w.equity_after_final_fills.unwrap(), -12.35);
                near(s.equity, 0.0);
                let a = s.executed_outcome_snapshot().unwrap().unwrap();
                assert!(!a.invalid && !a.non_fill_liquidation);
                assert_eq!(a.fill_count, 3);
                near(a.total_realized, -40.0);
                near(a.total_fee, 1.6);
                near(a.total_funding, 0.75);
                near(a.total_account_adjustment, 12.35);
                assert_eq!(a.rows.iter().filter(|r| r.kind == 3).count(), 1);
                assert_eq!(
                    s.owned_execution_view_v1().unwrap().capacity_totals(),
                    &[4.0]
                );
            }
        }
    }
}
#[test]
fn horizon_completion_retains_unclosed_position_and_negative_equity() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let (mut b, mut c, mut f) = long_inputs(false);
        b.pop();
        c.pop();
        f.pop();
        let mut s = owner(&b, path, false, c, f);
        step(&mut s, 0, &[], OUTPUT_ALL);
        step(&mut s, 1, &[place(1, SIDE_BUY, 2.0)], OUTPUT_ALL);
        step(&mut s, 2, &[], OUTPUT_ALL);
        let w = s.capacity_closeout_witness_v2().unwrap();
        assert_eq!(w.completed_bar, None);
        near(w.insolvency_writeoff, 0.0);
        near(s.equity, -11.6);
        assert_eq!(s.positions, vec![1.0]);
        assert!(!s.liquidated);
        let a = s.executed_outcome_snapshot().unwrap().unwrap();
        assert!(a.complete && !a.invalid);
        assert_eq!(a.fill_count, 2);
        near(a.total_account_adjustment, 0.0);
    }
}
#[test]
fn ordinary_and_mandatory_fills_spend_one_shared_budget_and_preserve_positive_residual() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let b = [[100.0; 4], [100.0, 100.0, 80.0, 80.0], [85.0; 4]];
        let mut s = owner(&b, path, false, vec![0.0, 3.0, 1.0], vec![0.0; 3]);
        step(&mut s, 0, &[], OUTPUT_ALL);
        let r = step(&mut s, 1, &[place(1, SIDE_BUY, 2.0)], OUTPUT_ALL);
        assert_eq!(r.fill_count, 2);
        assert_eq!(s.positions, vec![1.0]);
        near(s.equity, 3.5);
        assert!(!s.liquidated);
        step(&mut s, 2, &[], OUTPUT_ALL);
        near(s.equity, 7.65);
        assert!(s.liquidated);
        near(
            s.capacity_closeout_witness_v2()
                .unwrap()
                .insolvency_writeoff,
            0.0,
        );
        assert_eq!(
            s.owned_execution_view_v1().unwrap().capacity_totals(),
            &[4.0]
        );
    }
}
#[test]
fn short_liquidation_retains_funding_credit_and_actual_buy_costs() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let b = [
            [100.0; 4],
            [100.0, 120.0, 100.0, 120.0],
            [115.0, 130.0, 115.0, 125.0],
            [125.0; 4],
        ];
        let mut s = owner(
            &b,
            path,
            false,
            vec![0.0, 2.0, 1.0, 1.0],
            vec![0.0, 0.0, 0.01, 0.0],
        );
        step(&mut s, 0, &[], OUTPUT_ALL);
        step(&mut s, 1, &[place(1, SIDE_SELL, 2.0)], OUTPUT_ALL);
        step(&mut s, 2, &[], OUTPUT_ALL);
        near(s.equity, -9.9);
        assert_eq!(s.positions, vec![-1.0]);
        step(&mut s, 3, &[], OUTPUT_ALL);
        let a = s.executed_outcome_snapshot().unwrap().unwrap();
        near(a.total_realized, -40.0);
        near(a.total_fee, 2.4);
        near(a.total_funding, -1.25);
        near(a.total_account_adjustment, 11.15);
        assert!(
            s.capacity_closeout_witness_v2()
                .unwrap()
                .orders
                .iter()
                .all(|r| r.execution.side == 1)
        );
        near(s.equity, 0.0);
    }
}
#[test]
fn zero_capacity_price_recovery_cannot_resume_ordinary_trading() {
    for close in [false, true] {
        let b = [
            [100.0; 4],
            [100.0; 4],
            [100.0, 100.0, 80.0, 80.0],
            [120.0; 4],
        ];
        let mut s = owner(
            &b,
            ModeledPathV1::OHLC,
            close,
            vec![0.0, 2.0, 0.0, 0.0],
            vec![0.0; 4],
        );
        step(&mut s, 0, &[], OUTPUT_ALL);
        step(&mut s, 1, &[place(1, SIDE_BUY, 2.0)], OUTPUT_ALL);
        step(&mut s, 2, &[], OUTPUT_ALL);
        let r = step(&mut s, 3, &[place(2, SIDE_BUY, 1.0)], OUTPUT_ALL);
        assert_eq!(r.fill_count, 0);
        assert_eq!(r.rejected_count, 1);
        assert_eq!(s.positions, vec![2.0]);
        near(s.equity, 70.0);
        assert!(!s.liquidated);
        assert_eq!(s.capacity_closeout_witness_v2().unwrap().orders.len(), 0);
        assert_eq!(
            r.events.iter().map(|e| e[5]).collect::<Vec<_>>(),
            vec![REJECT_LATCHED_LIQUIDATION_V2]
        );
    }
}
#[test]
fn durable_pending_capacity_inventory_and_paid_costs_resume_without_replay() {
    for cut in [1, 2] {
        let (b, c, f) = long_inputs(false);
        let mut s = owner(&b, ModeledPathV1::OLHC, false, c.clone(), f.clone());
        step(&mut s, 0, &[], OUTPUT_ALL);
        step(&mut s, 1, &[place(1, SIDE_BUY, 2.0)], OUTPUT_ALL);
        if cut == 2 {
            step(&mut s, 2, &[], OUTPUT_ALL);
        }
        let before = s.executed_outcome_snapshot().unwrap().unwrap();
        let original = s.capacity_closeout_witness_v2().cloned();
        let bytes = s
            .checkpoint_session(CallerStateV1::new("closeout.durable.v1".into(), vec![2]).unwrap())
            .unwrap()
            .durable_bytes()
            .unwrap();
        drop(s);
        let mut restored = owner(&b, ModeledPathV1::OLHC, false, c, f);
        restored
            .restore_durable_session(&bytes, "closeout.durable.v1")
            .unwrap();
        assert_eq!(
            restored.executed_outcome_snapshot().unwrap().unwrap(),
            before
        );
        assert_eq!(restored.capacity_closeout_witness_v2(), original.as_ref());
        let mut suffix = 0;
        for bar in cut + 1..b.len() {
            suffix += step(&mut restored, bar, &[], OUTPUT_ALL).fill_count;
        }
        assert_eq!(suffix, 3 - before.fill_count as i64);
        let a = restored.executed_outcome_snapshot().unwrap().unwrap();
        assert_eq!(a.fill_count, 3);
        near(a.total_fee, 1.6);
        near(a.total_funding, 0.75);
        near(a.total_account_adjustment, 12.35);
    }
}
#[test]
fn capacity_failure_precedes_cash_inventory_and_native_history_mutation() {
    let (b, c, f) = long_inputs(false);
    let mut s = owner(&b, ModeledPathV1::OHLC, false, c, f);
    step(&mut s, 0, &[], OUTPUT_ALL);
    step(&mut s, 1, &[place(1, SIDE_BUY, 2.0)], OUTPUT_ALL);
    let before = s.executed_outcome_snapshot().unwrap().unwrap();
    let positions = s.positions.clone();
    let equity = s.equity;
    let (mut code, value, _) = place(SYSTEM_ORDER_ID_BASE_V1, SIDE_SELL, 2.0);
    code[5] = 1;
    let order = FullSession::build_order(&code, &value, -1);
    let fill = s
        .execution_model
        .preview_fill(
            FillCostInputV1 {
                symbol: 0,
                side: -1,
                raw_price: 80.0,
                requested_qty: 2.0,
                bar_volume: 0.0,
                contract_multiplier: 1.0,
                one_way_fee_rate: 0.0,
                apply_price_cost: true,
            },
            &s.liquidity_ledger,
        )
        .unwrap()
        .unwrap();
    assert!(
        s.commit_actual_fill_v1(
            1,
            &order,
            fill,
            true,
            Some(owned_execution::ACCOUNT_OWNER_V1)
        )
        .is_err()
    );
    assert_eq!(s.positions, positions);
    assert_eq!(s.equity, equity);
    assert_eq!(s.executed_outcome_snapshot().unwrap().unwrap(), before);
}

#[test]
fn multiple_symbols_keep_separate_capacity_and_actual_remaining_risk() {
    let prices = [100.0, 100.0, 80.0, 90.0];
    let flat = prices.iter().flat_map(|p| [*p, *p]).collect::<Vec<_>>();
    let market = Arc::new(
        FullMarketData::new(
            vec![10, 20, 30, 40],
            flat.clone(),
            flat.clone(),
            flat.clone(),
            flat,
            vec![0.0; 8],
            vec![0.0; 8],
            vec![false; 4],
            2,
        )
        .unwrap(),
    );
    eprintln!("ORIGINAL_CAPACITY_ACCOUNT_INTENT two_symbols=true");
    let mut s = FullSession::new(
        market,
        vec![1.0; 2],
        vec![10.0; 2],
        vec![0.0; 2],
        30.0,
        0.1,
        0.0,
        false,
    )
    .unwrap();
    s.set_chronological_ohlc(
        ChronologicalOHLCV1::new(vec![0, 10, 20, 30], ModeledPathV1::OHLC),
        vec![0.0; 2],
    )
    .unwrap();
    s.set_owned_execution_v1(
        vec![1.0; 2],
        vec![1.0; 2],
        Some(vec![0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0, 1.0]),
        true,
        100,
    )
    .unwrap();
    s.set_capacity_closeout_v2(0.01).unwrap();
    s.set_chronological_order_views(true).unwrap();
    s.set_chronological_order_journal(true).unwrap();
    s.set_executed_outcome_capture(100).unwrap();
    let a = place(1, SIDE_BUY, 1.0);
    let mut b = place(2, SIDE_BUY, 1.0);
    b.0[1] = 1;
    step(&mut s, 0, &[], OUTPUT_ALL);
    step(&mut s, 1, &[a, b], OUTPUT_ALL);
    let partial = step(&mut s, 2, &[], OUTPUT_ALL);
    assert_eq!(partial.fill_count, 1);
    assert_eq!(s.positions, vec![1.0, 0.0]);
    near(s.equity, -10.8);
    assert_eq!(
        s.capacity_closeout_witness_v2().unwrap().orders[0]
            .execution
            .symbol,
        1
    );
    step(&mut s, 3, &[], OUTPUT_ALL);
    near(s.equity, 0.0);
    let a = s.executed_outcome_snapshot().unwrap().unwrap();
    assert_eq!(a.fill_count, 4);
    near(a.total_realized, -30.0);
    near(a.total_fee, 1.7);
    near(a.total_account_adjustment, 1.7);
    assert_eq!(
        s.owned_execution_view_v1().unwrap().capacity_totals(),
        &[2.0, 2.0]
    );
}
#[test]
fn actual_strategy_owner_lots_keep_their_own_reductions_costs_and_funding() {
    use crate::session::owned_execution::{OwnedCommandPolicyV1, OwnedOrderRoleV1};
    let (b, c, f) = long_inputs(false);
    let mut s = owner(&b, ModeledPathV1::OLHC, false, c, f);
    let metadata = (1..=2)
        .map(|id| OwnedCommandPolicyV1 {
            source_index: id,
            owner: id,
            role: OwnedOrderRoleV1::Plain,
            close_group_on_flat: false,
            exclusive_symbol: false,
            protection: None,
            target: None,
        })
        .collect();
    s.register_owned_commands_v1(3, metadata).unwrap();
    step(&mut s, 0, &[], OUTPUT_ALL);
    step(
        &mut s,
        1,
        &[place(1, SIDE_BUY, 1.0), place(2, SIDE_BUY, 1.0)],
        OUTPUT_ALL,
    );
    step(&mut s, 2, &[], OUTPUT_ALL);
    let book = &s.owned_execution_view_v1().unwrap().book;
    near(book.quantity(1, 0), 0.0);
    near(book.quantity(2, 0), 1.0);
    assert_eq!(
        s.capacity_closeout_witness_v2().unwrap().orders[0]
            .execution
            .owner,
        1
    );
    step(&mut s, 3, &[], OUTPUT_ALL);
    let w = s.capacity_closeout_witness_v2().unwrap();
    assert_eq!(w.orders[1].execution.owner, 2);
    let a = s.executed_outcome_snapshot().unwrap().unwrap();
    assert_eq!(a.fill_count, 4);
    near(a.total_realized, -40.0);
    near(a.total_fee, 1.6);
    near(a.total_funding, 0.75);
    near(a.total_account_adjustment, 12.35);
    near(
        s.owned_execution_mark_v1().unwrap().unwrap().total_net_pnl,
        -30.0,
    );
}
