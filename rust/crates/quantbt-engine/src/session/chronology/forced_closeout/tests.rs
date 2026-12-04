//! Literal native accounts, including cost, owner, halt and rollback witnesses.
use super::*;

type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);

fn owner(
    bars: &[[f64; 4]],
    path: ModeledPathV1,
    capital: f64,
    slip: f64,
    close: bool,
) -> FullSession {
    owner_funding(bars, path, capital, slip, close, vec![0.0; bars.len()])
}

fn owner_funding(
    bars: &[[f64; 4]],
    path: ModeledPathV1,
    capital: f64,
    slip: f64,
    close: bool,
    funding: Vec<f64>,
) -> FullSession {
    let funding_mask = funding.iter().map(|r| *r != 0.0).collect();
    let market = Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64).map(|n| n * 10).collect(),
            bars.iter().map(|b| b[0]).collect(),
            bars.iter().map(|b| b[1]).collect(),
            bars.iter().map(|b| b[2]).collect(),
            bars.iter().map(|b| b[3]).collect(),
            vec![0.0; bars.len()],
            funding,
            funding_mask,
            1,
        )
        .unwrap(),
    );
    let mut session = FullSession::new(
        market,
        vec![1.0],
        vec![10.0],
        vec![0.01],
        capital,
        0.1,
        slip,
        true,
    )
    .unwrap();
    let mut profile =
        ChronologicalOHLCV1::new((0..bars.len() as i64).map(|n| n * 10).collect(), path);
    if close {
        profile = profile.with_close_ingress();
    }
    session.set_chronological_ohlc(profile, vec![0.0]).unwrap();
    session.set_chronological_order_views(true).unwrap();
    session.set_chronological_order_journal(true).unwrap();
    session.set_forced_closeout_v1(0.01).unwrap();
    session.set_executed_outcome_capture(100).unwrap();
    session
}

fn place(id: i64, side: i64, quantity: f64) -> Command {
    let mut code = [0; CODE_WIDTH];
    code[1] = 0;
    code[2] = side;
    code[3] = ORDER_MARKET;
    code[4] = TIF_IOC;
    code[6] = id;
    code[7..11].fill(-1);
    code[12] = id;
    (code, [quantity, 0.0, 0.0], -1)
}

fn step(owner: &mut FullSession, bar: usize, commands: &[Command], mask: u8) -> FullStepResult {
    let codes: Vec<_> = commands.iter().flat_map(|r| r.0).collect();
    let values: Vec<_> = commands.iter().flat_map(|r| r.1).collect();
    let expiry: Vec<_> = commands.iter().map(|r| r.2).collect();
    owner
        .step_with_mask(bar, &codes, &values, &expiry, commands.len(), mask)
        .unwrap()
}

fn near(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() < 1e-9,
        "actual={actual}, expected={expected}"
    );
}

fn verify(owner: &FullSession, equity: f64, price: f64, fee: f64, writeoff: f64, fills: usize) {
    let witness = owner.forced_closeout_witness_v1().unwrap();
    println!("ORIGINAL_NATIVE_CLOSEOUT {witness:?}");
    assert!(witness.complete);
    assert_eq!(witness.orders.len(), fills);
    near(
        witness
            .orders
            .iter()
            .map(|o| o.ordinary_fee + o.additional_fee)
            .sum(),
        fee,
    );
    assert!(
        witness
            .orders
            .iter()
            .all(|o| (o.price - price).abs() < 1e-9)
    );
    near(owner.equity, equity);
    near(witness.residual_equity, equity);
    near(witness.insolvency_writeoff, writeoff);
    near(witness.equity_after_fills + writeoff, equity);
    assert!(owner.liquidated && owner.positions.iter().all(|q| *q == 0.0));
    let audit = owner.executed_outcome_snapshot().unwrap().unwrap();
    assert!(!audit.invalid && !audit.non_fill_liquidation);
    near(audit.total_account_adjustment, writeoff);
    near(
        audit.initial_equity + audit.total_realized - audit.total_fee - audit.total_funding
            + audit.total_account_adjustment,
        audit.terminal_equity,
    );
}

#[test]
fn forced_closeout_long_paths_and_count_retention_preserve_residual() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for mask in [0, OUTPUT_ALL] {
            let mut o = owner(
                &[
                    [100.0; 4],
                    [100.0; 4],
                    [100.0, 100.0, 80.0, 100.0],
                    [120.0; 4],
                ],
                path,
                200.0,
                0.0,
                false,
            );
            step(&mut o, 0, &[], mask);
            step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], mask);
            let row = step(&mut o, 2, &[], mask);
            verify(&o, 72.0, 90.0, 18.0, 0.0, 1);
            near(row.equity, 72.0);
            near(row.fee, 18.0);
            near(row.turnover, 900.0);
            assert_eq!(row.fill_count, 1);
            let next = step(&mut o, 3, &[], mask);
            near(next.equity, 72.0);
            assert_eq!(next.fill_count, 0);
            near(o.post_execution_account_snapshot(3).unwrap().equity, 72.0);
            near(
                o.recompute_post_execution_account_snapshot(3)
                    .unwrap()
                    .equity,
                72.0,
            );
        }
    }
}

#[test]
fn forced_closeout_short_uses_actual_buy_and_preserves_residual() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let mut o = owner(
            &[[100.0; 4], [100.0; 4], [100.0, 120.0, 100.0, 100.0]],
            path,
            220.0,
            0.0,
            false,
        );
        step(&mut o, 0, &[], OUTPUT_ALL);
        step(&mut o, 1, &[place(1, SIDE_SELL, 10.0)], OUTPUT_ALL);
        let row = step(&mut o, 2, &[], OUTPUT_ALL);
        verify(&o, 88.0, 110.0, 22.0, 0.0, 1);
        near(row.fee, 22.0);
        assert_eq!(o.forced_closeout_witness_v1().unwrap().orders[0].side, 1);
    }
}

#[test]
fn forced_closeout_gap_debt_credit_is_not_a_trade_or_nonfill_termination() {
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [40.0; 4], [200.0; 4]],
        ModeledPathV1::OHLC,
        200.0,
        0.0,
        false,
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], OUTPUT_ALL);
    near(o.project_pre_command_account_v1(2).unwrap().equity, 0.0);
    let row = step(&mut o, 2, &[], OUTPUT_ALL);
    verify(&o, 0.0, 40.0, 8.0, 418.0, 1);
    near(row.fee, 8.0);
    let facts = o.executed_outcome_snapshot().unwrap().unwrap();
    near(facts.total_realized - facts.total_fee, -618.0);
    assert_eq!(facts.rows.iter().filter(|r| r.kind == 3).count(), 1);
    assert!(!facts.rows.iter().any(|r| r.kind == 2));
}

#[test]
fn forced_closeout_current_quote_slippage_and_fee_components_are_once_only() {
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [100.0, 100.0, 80.0, 100.0]],
        ModeledPathV1::OHLC,
        210.1,
        0.01,
        false,
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], OUTPUT_ALL);
    step(&mut o, 2, &[], OUTPUT_ALL);
    verify(&o, 63.18, 89.1, 17.82, 0.0, 1);
    near(
        o.forced_closeout_witness_v1().unwrap().orders[0].ordinary_fee,
        8.91,
    );
    near(
        o.forced_closeout_witness_v1().unwrap().orders[0].additional_fee,
        8.91,
    );
}

#[test]
fn forced_closeout_pending_order_is_retired_before_system_execution() {
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [100.0, 100.0, 40.0, 100.0]],
        ModeledPathV1::OHLC,
        200.0,
        0.0,
        false,
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    let mut pending = place(2, SIDE_BUY, 1.0);
    pending.0[3] = ORDER_LIMIT;
    pending.0[4] = TIF_GTC;
    pending.1[1] = 60.0;
    step(&mut o, 1, &[place(1, SIDE_BUY, 10.0), pending], OUTPUT_ALL);
    let row = step(&mut o, 2, &[], OUTPUT_ALL);
    verify(&o, 72.0, 90.0, 18.0, 0.0, 1);
    assert_eq!(row.canceled_count, 1);
    assert_eq!(o.orders_len(), 0);
    let events = &row.events;
    assert!(
        events.iter().position(|e| e[0] == EVENT_CANCEL).unwrap()
            < events.iter().position(|e| e[0] == EVENT_FILL).unwrap()
    );
}

#[test]
fn forced_closeout_reset_preserves_policy_and_clears_witness_and_adjustment() {
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [40.0; 4]],
        ModeledPathV1::OHLC,
        200.0,
        0.0,
        false,
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], OUTPUT_ALL);
    step(&mut o, 2, &[], OUTPUT_ALL);
    o.reset();
    assert_eq!(o.forced_closeout_fee_v1(), Some(0.01));
    assert!(o.forced_closeout_witness_v1().is_none());
    near(o.equity, 200.0);
    assert!(!o.liquidated);
    let facts = o.executed_outcome_snapshot().unwrap().unwrap();
    assert_eq!(facts.fill_count, 0);
    near(facts.total_account_adjustment, 0.0);
}

#[test]
fn forced_closeout_funding_precedes_close_execution_both_ingress_profiles() {
    for close in [false, true] {
        let mut o = owner_funding(
            &[[100.0; 4]; 3],
            ModeledPathV1::OHLC,
            200.0,
            0.0,
            close,
            vec![0.0, 0.0, 0.11],
        );
        step(&mut o, 0, &[], OUTPUT_ALL);
        step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], OUTPUT_ALL);
        let row = step(&mut o, 2, &[], OUTPUT_ALL);
        verify(&o, 60.0, 100.0, 20.0, 0.0, 1);
        near(row.funding, 110.0);
        let audit = o.executed_outcome_snapshot().unwrap().unwrap();
        assert_eq!(
            audit.rows.iter().map(|r| r.kind).collect::<Vec<_>>(),
            vec![0, 1, 0]
        );
    }
}

#[test]
fn forced_closeout_actual_strategy_lots_close_with_their_own_fees() {
    use crate::session::owned_execution::{OwnedCommandPolicyV1, OwnedOrderRoleV1};
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [100.0, 100.0, 80.0, 100.0]],
        ModeledPathV1::OHLC,
        200.0,
        0.0,
        false,
    );
    o.set_owned_execution_v1(vec![0.0], vec![0.0], None, true, 100)
        .unwrap();
    o.register_owned_commands_v1(
        3,
        [1, 2]
            .into_iter()
            .map(|id| OwnedCommandPolicyV1 {
                source_index: id,
                owner: id,
                role: OwnedOrderRoleV1::Plain,
                close_group_on_flat: false,
                exclusive_symbol: false,
                protection: None,
                target: None,
            })
            .collect(),
    )
    .unwrap();
    step(&mut o, 0, &[], OUTPUT_ALL);
    step(
        &mut o,
        1,
        &[place(1, SIDE_BUY, 5.0), place(2, SIDE_BUY, 5.0)],
        OUTPUT_ALL,
    );
    step(&mut o, 2, &[], OUTPUT_ALL);
    verify(&o, 72.0, 90.0, 18.0, 0.0, 2);
    let book = &o.owned_execution_view_v1().unwrap().book;
    assert_eq!(book.fill_count, 4);
    for lot in &book.lots {
        if lot.owner != 0 {
            near(lot.realized, -50.0);
            near(lot.fees, 14.0);
            near(lot.quantity, 0.0);
        }
    }
    near(
        o.owned_execution_mark_v1().unwrap().unwrap().total_net_pnl,
        -128.0,
    );
}

#[test]
fn forced_closeout_tentative_abort_rolls_back_native_orders_facts_and_credit() {
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [40.0; 4]],
        ModeledPathV1::OHLC,
        200.0,
        0.0,
        false,
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], OUTPUT_ALL);
    o.begin_bar_transaction(2).unwrap();
    step(&mut o, 2, &[], OUTPUT_ALL);
    assert!(o.forced_closeout_witness_v1().unwrap().complete);
    near(o.equity, 0.0);
    near(
        o.forced_closeout_witness_v1().unwrap().insolvency_writeoff,
        418.0,
    );
    assert!(o.executed_outcome_snapshot().is_err()); // Tentative facts cannot be published.
    o.abort_bar_transaction().unwrap();
    assert!(!o.liquidated && o.forced_closeout_witness_v1().is_none());
    near(o.equity, 190.0);
    assert_eq!(o.positions.as_slice(), &[10.0]);
    let facts = o.executed_outcome_snapshot().unwrap().unwrap();
    assert_eq!(facts.fill_count, 1);
    near(facts.total_account_adjustment, 0.0);
    assert_eq!(o.forced_closeout_fee_v1(), Some(0.01));
}

#[test]
fn forced_closeout_positive_gap_projection_preserves_its_real_residual() {
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [85.0; 4]],
        ModeledPathV1::OLHC,
        200.0,
        0.0,
        false,
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], OUTPUT_ALL);
    near(o.project_pre_command_account_v1(2).unwrap().equity, 23.0);
    step(&mut o, 2, &[], OUTPUT_ALL);
    verify(&o, 23.0, 85.0, 17.0, 0.0, 1);
}

#[test]
fn forced_closeout_configuration_and_reserved_ids_refuse_before_account_mutation() {
    let mut o = owner(&[[100.0; 4]; 3], ModeledPathV1::OHLC, 200.0, 0.0, false);
    assert!(o.set_forced_closeout_v1(0.02).is_err());
    assert!(
        o.set_owned_execution_v1(vec![0.0], vec![0.0], Some(vec![1.0; 3]), true, 10)
            .is_err()
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    let command = place(SYSTEM_ORDER_ID_BASE_V1, SIDE_BUY, 10.0);
    assert!(
        o.step_with_mask(1, &command.0, &command.1, &[command.2], 1, OUTPUT_ALL)
            .is_err()
    );
    near(o.equity, 200.0);
    assert_eq!(o.positions.as_slice(), &[0.0]);
    assert!(o.executed_outcome_snapshot().is_err()); // Failed-step owner cannot publish success.
}

#[test]
fn forced_closeout_in_process_checkpoint_preserves_witness_and_policy_identity() {
    use crate::session::checkpoint::CallerStateV1;
    let mut o = owner(
        &[[100.0; 4], [100.0; 4], [85.0; 4]],
        ModeledPathV1::OHLC,
        200.0,
        0.0,
        false,
    );
    step(&mut o, 0, &[], OUTPUT_ALL);
    step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], OUTPUT_ALL);
    step(&mut o, 2, &[], OUTPUT_ALL);
    let checkpoint = o
        .checkpoint_session(CallerStateV1::new("closeout.test.v1".into(), vec![7]).unwrap())
        .unwrap();
    let fresh = || {
        let mut s = FullSession::new(
            Arc::clone(&o.market),
            vec![1.0],
            vec![10.0],
            vec![0.01],
            200.0,
            0.1,
            0.0,
            true,
        )
        .unwrap();
        s.set_chronological_ohlc(
            ChronologicalOHLCV1::new(vec![0, 10, 20], ModeledPathV1::OHLC),
            vec![0.0],
        )
        .unwrap();
        s.set_chronological_order_views(true).unwrap();
        s.set_chronological_order_journal(true).unwrap();
        s.set_executed_outcome_capture(100).unwrap();
        s
    };
    let mut wrong = fresh();
    wrong.set_forced_closeout_v1(0.02).unwrap();
    assert!(
        wrong
            .restore_session(&checkpoint, "closeout.test.v1")
            .is_err()
    );
    near(wrong.equity, 200.0);
    let mut same = fresh();
    same.set_forced_closeout_v1(0.01).unwrap();
    assert_eq!(
        same.restore_session(&checkpoint, "closeout.test.v1")
            .unwrap()
            .bytes(),
        &[7]
    );
    verify(&same, 23.0, 85.0, 17.0, 0.0, 1);
    assert_eq!(
        same.forced_closeout_witness_v1(),
        o.forced_closeout_witness_v1()
    );
    assert_eq!(
        same.command_ingress_witness_v1(),
        o.command_ingress_witness_v1()
    );
}

#[test]
fn durable_closeout_preserves_full_fill_cost_and_insolvency_history_v4_v5() {
    use crate::session::CallerStateV1;
    for close in [false, true] {
        for price in [85., 40.] {
            let mut o = owner(
                &[[100.; 4], [100.; 4], [price; 4], [120.; 4]],
                ModeledPathV1::OLHC,
                200.,
                0.,
                close,
            );
            step(&mut o, 0, &[], OUTPUT_ALL);
            step(&mut o, 1, &[place(1, SIDE_BUY, 10.)], OUTPUT_ALL);
            step(&mut o, 2, &[], OUTPUT_ALL);
            let expected = o.executed_outcome_snapshot().unwrap().unwrap();
            let witness = o.forced_closeout_witness_v1().cloned();
            let bytes = o
                .checkpoint_session(
                    CallerStateV1::new("closeout.durable.v1".into(), vec![2]).unwrap(),
                )
                .unwrap()
                .durable_bytes()
                .unwrap();
            println!("ORIGINAL_DURABLE_CLOSEOUT close={close} price={price} {expected:?}");
            let market = Arc::new((*o.market).clone());
            drop(o);
            let mut restored =
                FullSession::new(market, vec![1.], vec![10.], vec![0.01], 200., 0.1, 0., true)
                    .unwrap();
            let profile = ChronologicalOHLCV1::new(vec![0, 10, 20, 30], ModeledPathV1::OLHC);
            restored
                .set_chronological_ohlc(
                    if close {
                        profile.with_close_ingress()
                    } else {
                        profile
                    },
                    vec![0.],
                )
                .unwrap();
            restored.set_chronological_order_views(true).unwrap();
            restored.set_chronological_order_journal(true).unwrap();
            restored.set_forced_closeout_v1(0.01).unwrap();
            restored.set_executed_outcome_capture(100).unwrap();
            restored
                .restore_durable_session(&bytes, "closeout.durable.v1")
                .unwrap();
            assert_eq!(
                restored.executed_outcome_snapshot().unwrap().unwrap(),
                expected
            );
            assert_eq!(restored.forced_closeout_witness_v1(), witness.as_ref());
            assert_eq!(expected.fill_count, 2);
            let n = expected.rows.len();
            assert_eq!(n, if price == 40. { 3 } else { 2 });
            let tail = step(&mut restored, 3, &[], OUTPUT_ALL);
            assert_eq!(tail.fill_count, 0);
            near(restored.equity, if price == 40. { 0. } else { 23. });
            let after = restored.executed_outcome_snapshot().unwrap().unwrap();
            assert_eq!(after.rows.len(), n);
            near(
                after.total_account_adjustment,
                if price == 40. { 418. } else { 0. },
            );
        }
    }
}

#[test]
fn command_ingress_witness_distinguishes_actual_v4_and_v5_preemption() {
    for (close, gap, funding, completed) in [
        (false, true, false, false),
        (false, false, false, true),
        (true, false, false, false),
        (true, false, true, false),
    ] {
        let mut bars = vec![[100.0; 4]; 3];
        bars[2] = if gap {
            [40.0; 4]
        } else if funding {
            [100.0; 4]
        } else {
            [100.0, 100.0, 80.0, 100.0]
        };
        let mut o = owner_funding(
            &bars,
            ModeledPathV1::OHLC,
            200.0,
            0.0,
            close,
            vec![0.0, 0.0, if funding { 0.11 } else { 0.0 }],
        );
        step(&mut o, 0, &[], 0);
        step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], 0);
        let mut pending = place(2, SIDE_BUY, 1.0);
        pending.0[3] = ORDER_LIMIT;
        pending.0[4] = TIF_GTC;
        pending.1[1] = 50.0;
        step(&mut o, 2, &[pending], 0);
        println!(
            "ORIGINAL_NATIVE_INGRESS {:?}",
            o.command_ingress_witness_v1()
        );
        assert!(o.liquidated);
        assert_eq!(o.command_ingress_witness_v1().unwrap(), (2, 1, completed));
        assert_eq!(
            o.chronological_command_dispositions().unwrap().len(),
            usize::from(completed)
        );
    }
}

#[test]
fn command_ingress_witness_keeps_default_termination_and_reset_commit_authority() {
    for actual in [false, true] {
        let mut o = owner_funding(
            &[[100.0; 4]; 3],
            ModeledPathV1::OHLC,
            200.0,
            0.0,
            true,
            vec![0.0, 0.0, 0.11],
        );
        if !actual {
            o.chronology.as_mut().unwrap().identity.forced_closeout_fee = None;
        }
        assert!(o.command_ingress_witness_v1().is_err());
        step(&mut o, 0, &[], 0);
        assert_eq!(o.command_ingress_witness_v1().unwrap(), (0, 0, false));
        step(&mut o, 1, &[place(1, SIDE_BUY, 10.0)], 0);
        assert_eq!(o.command_ingress_witness_v1().unwrap(), (1, 1, true));
        let mut pending = place(2, SIDE_BUY, 1.0);
        pending.0[3] = ORDER_LIMIT;
        pending.0[4] = TIF_GTC;
        pending.1[1] = 50.0;
        o.begin_bar_transaction(2).unwrap();
        step(&mut o, 2, &[pending], 0);
        assert!(o.command_ingress_witness_v1().is_err());
        o.commit_bar_transaction().unwrap();
        assert_eq!(o.command_ingress_witness_v1().unwrap(), (2, 1, false));
        near(o.equity, if actual { 60.0 } else { 0.0 });
        o.reset();
        assert!(o.command_ingress_witness_v1().is_err());
    }
}
