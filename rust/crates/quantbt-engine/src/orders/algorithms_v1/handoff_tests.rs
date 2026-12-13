//! Independent command-state controls: no account/matcher/ledger execution.
use super::*;

fn handoff(side: i8, entry: OrderStyleV1) -> AlgorithmSpecV1 {
    let mut value = spec(AlgorithmPolicyV1::BracketHandoffV2 {
        activation: ProtectionActivationV1::PartialFill,
        oco: OcoCancelV1::Fill,
        source: TriggerSourceV1::Last,
        stop_ticks: if side == 1 { 90 } else { 110 },
        stop_limit_ticks: None,
        stop_expires_at: Some(80),
        take_profits: vec![ProfitTargetV1 {
            trigger_ticks: if side == 1 { 110 } else { 90 },
            limit_ticks: if side == 1 { 110 } else { 90 },
            lots: 10,
        }],
    });
    value.template.side = side;
    value.template.style = entry;
    value
}

fn partial(spec: AlgorithmSpecV1) -> AlgorithmStateV1 {
    let mut state = state(spec);
    assert_eq!(decide(&mut state, 0, 100).commands.len(), 1);
    report(&mut state, 0, 1, OrderReportKindV1::Filled, [3, 3, 7, 0], 1);
    state
}

#[test]
fn both_sides_wait_for_cancel_ack_and_include_late_entry_fill() {
    for side in [1, -1] {
        let mut state = partial(handoff(side, OrderStyleV1::Market));
        state
            .on_observation(TriggerSourceV1::Last, if side == 1 { 110 } else { 90 }, 2)
            .unwrap();
        let cancel = decide(&mut state, 2, 100);
        assert_eq!(cancel.commands.len(), 1);
        assert!(matches!(
            cancel.commands[0].kind,
            OrderCommandKindV1::Cancel { order_id: 100 }
        ));
        assert!(decide(&mut state, 3, 100).commands.is_empty());
        report(&mut state, 0, 2, OrderReportKindV1::Filled, [4, 4, 6, 0], 4);
        assert!(decide(&mut state, 4, 100).commands.is_empty());
        report(
            &mut state,
            0,
            3,
            OrderReportKindV1::Canceled,
            [4, 4, 0, 6],
            5,
        );
        let exit = decide(&mut state, 5, 100);
        assert_eq!(exit.commands.len(), 1);
        assert_eq!(placed(&exit, 0).side, -side);
        assert_eq!(placed(&exit, 0).demand, OrderDemandV1::Lots(4));
        assert!(placed(&exit, 0).reduce_only);
    }
}

#[test]
fn noncrossing_limit_entry_keeps_incremental_protection() {
    for side in [1, -1] {
        let mut state = partial(handoff(side, OrderStyleV1::Limit { price_ticks: 100 }));
        state
            .on_observation(TriggerSourceV1::Last, if side == 1 { 110 } else { 90 }, 2)
            .unwrap();
        let exit = decide(&mut state, 2, 100);
        assert_eq!(exit.commands.len(), 1);
        assert_eq!(placed(&exit, 0).demand, OrderDemandV1::Lots(3));
        assert!(!state.children[0].terminal);
        assert!(state.children[0].cancel.is_none());
    }
}

#[test]
fn crossing_and_equal_limit_entries_require_handoff() {
    for (side, limit) in [(1, 110), (1, 120), (-1, 90), (-1, 80)] {
        let mut state = partial(handoff(side, OrderStyleV1::Limit { price_ticks: limit }));
        state
            .on_observation(TriggerSourceV1::Last, if side == 1 { 110 } else { 90 }, 2)
            .unwrap();
        let decision = decide(&mut state, 2, 100);
        assert_eq!(decision.commands.len(), 1);
        assert!(matches!(
            decision.commands[0].kind,
            OrderCommandKindV1::Cancel { .. }
        ));
    }
}

#[test]
fn pending_crossing_amendment_and_pending_submit_are_not_terminal() {
    let mut state = partial(handoff(1, OrderStyleV1::Limit { price_ticks: 100 }));
    state.children[0].pending = Some(super::super::state::Pending {
        kind: AlgorithmPendingV1::Amend,
        command_id: 1111,
        price: Some(120),
        revision: 2,
    });
    state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    assert!(decide(&mut state, 2, 100).commands.is_empty());
    assert!(state.children[0].cancel.is_some());
    assert_eq!(state.children.len(), 1);
    // Submit is also a live commitment; the helper must wait for its report.
    state.children[0].place.style = OrderStyleV1::Market;
    state.children[0].pending.as_mut().unwrap().kind = AlgorithmPendingV1::Submit;
    assert!(decide(&mut state, 3, 100).commands.is_empty());
    assert_eq!(state.children.len(), 1);
}

#[test]
fn stop_also_waits_and_preserves_absolute_expiry() {
    let mut state = partial(handoff(1, OrderStyleV1::Market));
    state.on_observation(TriggerSourceV1::Last, 80, 2).unwrap();
    let cancel = decide(&mut state, 2, 100);
    assert_eq!(cancel.commands.len(), 1);
    assert!(matches!(
        cancel.commands[0].kind,
        OrderCommandKindV1::Cancel { .. }
    ));
    report(
        &mut state,
        0,
        2,
        OrderReportKindV1::Canceled,
        [3, 3, 0, 7],
        3,
    );
    let stop = decide(&mut state, 3, 100);
    assert_eq!(placed(&stop, 0).demand, OrderDemandV1::Lots(3));
    assert_eq!(
        placed(&stop, 0).tif,
        OrderTimeInForceV1::Gtd { expires_at: 80 }
    );
}

#[test]
fn legacy_parallel_market_entry_behavior_is_preserved() {
    let mut old = bracket(OcoCancelV1::Fill, ProtectionActivationV1::PartialFill);
    old.template.style = OrderStyleV1::Market;
    let mut state = partial(old);
    state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    let exit = decide(&mut state, 2, 100);
    assert_eq!(placed(&exit, 0).demand, OrderDemandV1::Lots(3));
    assert!(state.children[0].cancel.is_none());
}

#[test]
fn stop_denied_by_stp_waits_for_entry_cancel_and_uses_updated_lots() {
    for oco in [OcoCancelV1::Fill, OcoCancelV1::Trigger] {
        let mut value = bracket(oco, ProtectionActivationV1::PartialFill);
        value.locus = AlgorithmLocusV1::Client;
        let mut state = partial(value);
        state.on_observation(TriggerSourceV1::Last, 90, 2).unwrap();
        let stop = decide(&mut state, 2, 100);
        assert_eq!(placed(&stop, 0).demand, OrderDemandV1::Lots(3));
        let mut stp = notice(&state, 1, 2, OrderReportKindV1::Canceled, [0, 0, 0, 3], 3);
        stp.reason = Some("STP_CANCEL_TAKER");
        state.on_report(&stp).unwrap();
        for _ in 0..40 {
            assert!(decide(&mut state, 3, 100).commands.is_empty());
        }
        report(&mut state, 0, 3, OrderReportKindV1::Filled, [5, 5, 5, 0], 4);
        assert!(decide(&mut state, 4, 100).commands.is_empty());
        report(
            &mut state,
            0,
            4,
            OrderReportKindV1::Canceled,
            [5, 5, 0, 5],
            5,
        );
        let retry = decide(&mut state, 5, 100);
        assert_eq!(retry.commands.len(), 1);
        assert_eq!(placed(&retry, 0).demand, OrderDemandV1::Lots(5));
        assert!(placed(&retry, 0).reduce_only);
    }
}
