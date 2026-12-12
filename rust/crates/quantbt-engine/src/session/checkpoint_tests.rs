//! Committed history is an independent oracle, not just terminal cash parity.
use super::*;
use crate::session::owned_execution::{OwnedCommandPolicyV1, OwnedOrderRoleV1};
use crate::session::{CODE_WIDTH, ChronologicalOHLCV1, ModeledPathV1, OUTPUT_ALL, VALUE_WIDTH};

fn tape() -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            vec![10, 20, 30, 40],
            vec![100., 100., 110., 120.],
            vec![100., 100., 110., 120.],
            vec![100., 100., 110., 120.],
            vec![100., 100., 110., 120.],
            vec![100.; 4],
            vec![0., 0., 0.01, 0.],
            vec![false, false, true, false],
            1,
        )
        .unwrap(),
    )
}

fn owner(market: Arc<FullMarketData>, owned: bool, capture: usize, lot: f64) -> FullSession {
    let mut s = FullSession::new(
        market,
        vec![1.],
        vec![10.],
        vec![0.01],
        1000.,
        0.1,
        0.,
        true,
    )
    .unwrap();
    s.set_chronological_ohlc(
        ChronologicalOHLCV1::new(vec![0, 10, 20, 30], ModeledPathV1::OHLC),
        vec![0.],
    )
    .unwrap();
    s.set_chronological_order_views(true).unwrap();
    s.set_chronological_order_journal(true).unwrap();
    s.set_executed_outcome_capture(capture).unwrap();
    if owned {
        s.set_owned_execution_v1(vec![lot], vec![0.], None, true, 32)
            .unwrap();
    }
    s
}

fn metadata(source: i64) -> OwnedCommandPolicyV1 {
    OwnedCommandPolicyV1 {
        source_index: source,
        owner: 1,
        role: OwnedOrderRoleV1::Plain,
        close_group_on_flat: false,
        exclusive_symbol: false,
        protection: None,
        target: None,
    }
}

fn step(s: &mut FullSession, bar: usize, side: i64) {
    step_size(s, bar, side, 1.);
}

fn step_size(s: &mut FullSession, bar: usize, side: i64, size: f64) {
    let n = usize::from(side != 0);
    let mut codes = vec![0; CODE_WIDTH * n];
    let mut values = vec![0.; VALUE_WIDTH * n];
    if n != 0 {
        codes[2] = side;
        codes[4] = 1;
        codes[6] = bar as i64;
        codes[7..11].fill(-1);
        codes[12] = bar as i64;
        values[0] = size;
    }
    let result = s
        .step_with_mask(bar, &codes, &values, &vec![-1; n], n, OUTPUT_ALL)
        .unwrap();
    println!(
        "ORIGINAL_CHECKPOINT_STEP bar={bar} cash={} fee={} funding={} fills={}",
        result.equity, result.fee, result.funding, result.fill_count
    );
}

fn snap(s: &FullSession) -> SessionCheckpointV1 {
    s.checkpoint_session(CallerStateV1::new("history.fixture.v1".into(), vec![3, 7]).unwrap())
        .unwrap()
}

#[test]
fn committed_checkpoint_retains_every_event_row_not_only_aggregates() {
    let market = tape();
    let mut a = owner(Arc::clone(&market), false, 32, 0.);
    step(&mut a, 0, 0);
    step(&mut a, 1, 1);
    step(&mut a, 2, 0);
    let expected = a.executed_outcome_snapshot().unwrap().unwrap();
    println!("ORIGINAL_OUTCOME {expected:?}");
    assert_eq!(expected.rows.len(), 2);
    assert_eq!(expected.fill_count, 1);
    let checkpoint = snap(&a);
    let mut b = owner(market, false, 32, 0.);
    b.restore_session(&checkpoint, "history.fixture.v1")
        .unwrap();
    let restored = b.executed_outcome_snapshot().unwrap().unwrap();
    println!("RESTORED_OUTCOME {restored:?}");
    assert_eq!(restored, expected);
    step(&mut a, 3, -1);
    step(&mut b, 3, -1);
    assert!((a.equity - 1016.7).abs() < 1e-10);
    assert_eq!(
        b.executed_outcome_snapshot().unwrap(),
        a.executed_outcome_snapshot().unwrap()
    );
}

#[test]
fn committed_checkpoint_retains_owner_history_and_command_alias_state() {
    let market = tape();
    let mut a = owner(Arc::clone(&market), true, 32, 1.);
    a.register_owned_commands_v1(2, vec![metadata(1), metadata(3)])
        .unwrap();
    step(&mut a, 0, 0);
    step(&mut a, 1, 1);
    step(&mut a, 2, 0);
    let state = a.owned_execution_view_v1().unwrap();
    println!(
        "ORIGINAL_OWNER fills={:?} marks={:?} lots={:?}",
        state.book.fills, state.book.marks, state.book.lots
    );
    let checkpoint = snap(&a);
    let mut b = owner(market, true, 32, 1.);
    b.restore_session(&checkpoint, "history.fixture.v1")
        .unwrap();
    let restored = b.owned_execution_view_v1().unwrap();
    assert_eq!(restored.book.fills, state.book.fills);
    assert_eq!(restored.book.marks, state.book.marks);
    assert_eq!(restored.book.lots, state.book.lots);
    assert_eq!(restored.metadata(3), state.metadata(3));
    step(&mut a, 3, -1);
    step(&mut b, 3, -1);
    let x = a.owned_execution_view_v1().unwrap();
    let y = b.owned_execution_view_v1().unwrap();
    assert_eq!(x.book.fills, y.book.fills);
    assert_eq!(x.book.marks, y.book.marks);
    assert_eq!(x.book.lots, y.book.lots);
    assert!((b.equity - 1016.7).abs() < 1e-10);
    assert_eq!(y.book.fill_count, 2);
}

#[test]
fn committed_checkpoint_refuses_capture_limit_or_capture_owner_mismatch() {
    let market = tape();
    let mut a = owner(Arc::clone(&market), false, 32, 0.);
    step(&mut a, 0, 0);
    step(&mut a, 1, 1);
    let checkpoint = snap(&a);
    for limit in [0, 1, 16] {
        let mut b = owner(Arc::clone(&market), false, limit, 0.);
        assert!(
            b.restore_session(&checkpoint, "history.fixture.v1")
                .is_err(),
            "capture limit {limit}"
        );
        assert_eq!(b.equity, 1000.);
        assert_eq!(b.next_bar(), 0);
        assert_eq!(b.positions, &[0.]);
    }
}

#[test]
fn committed_checkpoint_refuses_owner_presence_and_lot_constraint_mismatch() {
    let market = tape();
    let mut a = owner(Arc::clone(&market), true, 32, 1.);
    step(&mut a, 0, 0);
    step(&mut a, 1, 1);
    let checkpoint = snap(&a);
    for (owned, lot) in [(false, 1.), (true, 0.), (true, 0.1)] {
        let mut b = owner(Arc::clone(&market), owned, 32, lot);
        assert!(
            b.restore_session(&checkpoint, "history.fixture.v1")
                .is_err(),
            "owner {owned}, lot {lot}"
        );
        assert_eq!(b.equity, 1000.);
        assert_eq!(b.next_bar(), 0);
        assert_eq!(b.positions, &[0.]);
    }
}

#[test]
fn durable_checkpoint_restores_full_history_after_original_market_is_dropped() {
    for owned in [false, true] {
        let mut a = owner(tape(), owned, 32, 1.);
        if owned {
            a.register_owned_commands_v1(2, vec![metadata(1), metadata(3)])
                .unwrap();
        }
        step(&mut a, 0, 0);
        step(&mut a, 1, 1);
        step(&mut a, 2, 0);
        let expected = a.executed_outcome_snapshot().unwrap();
        let fills = a.owned_execution_view_v1().map(|o| o.book.fills.clone());
        let bytes = snap(&a).durable_bytes().unwrap();
        println!("ORIGINAL_DURABLE bytes={}", bytes.len());
        drop(a);
        let mut b = owner(tape(), owned, 32, 1.);
        assert_eq!(
            b.restore_durable_session(&bytes, "history.fixture.v1")
                .unwrap()
                .bytes(),
            &[3, 7]
        );
        assert_eq!(b.executed_outcome_snapshot().unwrap(), expected);
        assert_eq!(
            b.owned_execution_view_v1().map(|o| o.book.fills.clone()),
            fills
        );
        assert_eq!(snap(&b).durable_bytes().unwrap(), bytes);
        step(&mut b, 3, -1);
        assert!((b.equity - 1016.7).abs() < 1e-10);
        let outcome = b.executed_outcome_snapshot().unwrap().unwrap();
        assert_eq!(outcome.rows.len(), 3);
        assert_eq!(outcome.fill_count, 2);
        assert!(!outcome.invalid);
    }
}

#[test]
fn durable_checkpoint_corruption_truncation_version_and_tail_refuse_without_mutation() {
    let mut a = owner(tape(), false, 32, 1.);
    step(&mut a, 0, 0);
    step(&mut a, 1, 1);
    let bytes = snap(&a).durable_bytes().unwrap();
    let mut b = owner(tape(), false, 32, 1.);
    for cut in 0..bytes.len() {
        assert!(
            b.restore_durable_session(&bytes[..cut], "history.fixture.v1")
                .is_err()
        );
    }
    for index in 0..bytes.len() {
        let mut bad = bytes.clone();
        bad[index] ^= 1;
        assert!(
            b.restore_durable_session(&bad, "history.fixture.v1")
                .is_err(),
            "mutated byte {index}"
        );
    }
    // Even a correctly hashed old financial ABI must refuse before mutation.
    for old_magic in [b"QBTSC001", b"QBTSC002"] {
        let mut old_abi = bytes.clone();
        old_abi[..8].copy_from_slice(old_magic);
        let end = old_abi.len() - 32;
        let hash = crate::checkpoint_codec::digest(&old_abi[..end]);
        old_abi[end..].copy_from_slice(&hash);
        assert!(
            b.restore_durable_session(&old_abi, "history.fixture.v1")
                .is_err()
        );
    }
    let mut tail = bytes;
    tail.push(0);
    assert!(
        b.restore_durable_session(&tail, "history.fixture.v1")
            .is_err()
    );
    assert_eq!(b.equity, 1000.);
    assert_eq!(b.next_bar(), 0);
    assert_eq!(b.positions, &[0.]);
}

#[test]
fn durable_checkpoint_rejects_different_market_bits_economics_codec_and_dirty_target() {
    let mut a = owner(tape(), false, 32, 1.);
    step(&mut a, 0, 0);
    step(&mut a, 1, 1);
    let bytes = snap(&a).durable_bytes().unwrap();
    let mut changed = (*tape()).clone();
    let price = f64::from_bits(120f64.to_bits() + 1);
    changed.opens[3] = price;
    changed.highs[3] = price;
    changed.lows[3] = price;
    changed.closes[3] = price;
    let mut market_mismatch = owner(Arc::new(changed), false, 32, 1.);
    assert!(
        market_mismatch
            .restore_durable_session(&bytes, "history.fixture.v1")
            .is_err()
    );
    let mut fee_mismatch = owner(tape(), false, 32, 1.);
    fee_mismatch.fee_rates[0] = f64::from_bits(0.01f64.to_bits() + 1);
    assert!(
        fee_mismatch
            .restore_durable_session(&bytes, "history.fixture.v1")
            .is_err()
    );
    let mut codec = owner(tape(), false, 32, 1.);
    assert!(
        codec
            .restore_durable_session(&bytes, "other.codec")
            .is_err()
    );
    step(&mut codec, 0, 0);
    assert!(
        codec
            .restore_durable_session(&bytes, "history.fixture.v1")
            .is_err()
    );
    assert_eq!(codec.next_bar(), 1);
    assert_eq!(codec.equity, 1000.);
}

#[test]
fn durable_checkpoint_continues_partial_pending_order_without_replaying_prefix_fill() {
    let mut a = owner(tape(), false, 32, 1.);
    a.set_owned_execution_v1(vec![1.], vec![0.], Some(vec![0., 1., 1., 1.]), true, 32)
        .unwrap();
    a.register_owned_commands_v1(2, vec![metadata(1)]).unwrap();
    step(&mut a, 0, 0);
    let mut codes = [0; CODE_WIDTH];
    codes[2] = 1;
    codes[6] = 1;
    codes[7..11].fill(-1);
    codes[12] = 1;
    let output = a
        .step_with_mask(1, &codes, &[3., 0., 0.], &[-1], 1, OUTPUT_ALL)
        .unwrap();
    println!(
        "ORIGINAL_PARTIAL prefix_cash={} fills={} positions={:?}",
        output.equity, output.fill_count, a.positions
    );
    assert_eq!(a.positions, &[1.]);
    assert_eq!(a.orders_len(), 1);
    let bytes = snap(&a).durable_bytes().unwrap();
    drop(a);
    let mut b = owner(tape(), false, 32, 1.);
    b.set_owned_execution_v1(vec![1.], vec![0.], Some(vec![0., 1., 1., 1.]), true, 32)
        .unwrap();
    b.restore_durable_session(&bytes, "history.fixture.v1")
        .unwrap();
    assert_eq!(b.orders_len(), 1);
    assert_eq!(b.owned_execution_view_v1().unwrap().book.fill_count, 1);
    step(&mut b, 2, 0);
    step(&mut b, 3, 0);
    assert_eq!(b.positions, &[3.]);
    assert_eq!(b.orders_len(), 0);
    assert!((b.equity - 1024.5).abs() < 1e-10);
    let state = b.owned_execution_view_v1().unwrap();
    assert_eq!(state.book.fill_count, 3);
    assert_eq!(
        state.book.fills.iter().map(|r| r.bar).collect::<Vec<_>>(),
        vec![1, 2, 3]
    );
    assert_eq!(state.capacity_totals(), &[3.]);
    assert_eq!(state.book.lots[0].owner, 1);
    let facts = b.executed_outcome_snapshot().unwrap().unwrap();
    assert_eq!(facts.fill_count, 3);
    assert_eq!(facts.rows.len(), 4);
    assert_eq!(facts.total_funding, 2.2);
    assert!(!facts.invalid);
}

#[test]
fn sub_ulp_fee_survives_durable_resume_and_reset() {
    let market = tape();
    let make = || {
        let mut s = owner(Arc::clone(&market), false, 32, 0.);
        s.fee_rates[0] = 2_f64.powi(-45) / 100.;
        s
    };
    let mut a = make();
    step(&mut a, 0, 0);
    assert_ne!(&snap(&a).durable_bytes().unwrap()[48..56], b"QBTEQ001");
    step(&mut a, 1, 1);
    assert_eq!(a.equity, 1000.);
    assert_eq!(a.equity_residual, -2_f64.powi(-45));
    let bytes = snap(&a).durable_bytes().unwrap();
    assert_eq!(&bytes[48..56], b"QBTEQ001");
    let mut cold = make();
    cold.restore_durable_session(&bytes, "history.fixture.v1")
        .unwrap();
    assert_eq!(cold.equity_residual, a.equity_residual);
    for bar in 2..=3 {
        step(&mut a, bar, -1);
        step(&mut cold, bar, -1);
        assert_eq!(cold.equity, a.equity);
        assert_eq!(cold.equity_residual, a.equity_residual);
    }
    cold.reset();
    assert_eq!(cold.equity_residual, 0.);
}

#[test]
fn restore_open_weighted_cost_before_flattening() {
    for owned in [false, true] {
        let mut live = owner(tape(), owned, 32, 1.);
        if owned {
            live.register_owned_commands_v1(2, vec![metadata(1), metadata(2), metadata(3)])
                .unwrap();
        }
        step(&mut live, 0, 0);
        step(&mut live, 1, 1);
        step_size(&mut live, 2, 1, 2.);
        let bytes = snap(&live).durable_bytes().unwrap();
        assert_eq!(&bytes[48..56], b"QBTAC001");
        let mut cold = owner(tape(), owned, 32, 1.);
        cold.restore_durable_session(&bytes, "history.fixture.v1")
            .unwrap();
        for session in [&mut live, &mut cold] {
            step_size(session, 3, -1, 3.);
            let audit = session.executed_outcome_snapshot().unwrap().unwrap();
            assert_eq!(audit.total_realized, 40.);
            assert_eq!(audit.terminal_positions, [0.]);
            if owned {
                let lot = &session.owned_execution_view_v1().unwrap().book.lots[0];
                assert_eq!((lot.realized, lot.cost_remainder), (40., 0.));
            }
            assert_ne!(&snap(session).durable_bytes().unwrap()[48..56], b"QBTAC001");
        }
        assert_eq!(live.equity, cold.equity);
    }
}
