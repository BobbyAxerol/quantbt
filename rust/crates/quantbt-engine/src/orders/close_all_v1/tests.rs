//! Independent literal controls; authored only, NOT_RUN in the source grant.
use super::*;
use crate::{
    account::native_currency::FinancialErrorV1,
    orders::{algorithms_v1::TriggerSourceV1, execution_v1::*},
};
use quantbt_domain::ids::{AccountId, InstrumentId};

pub(crate) fn spec() -> CloseAllSpecV1 {
    CloseAllSpecV1 {
        policy_id: 7,
        profile_revision: 1,
        task_id: 70,
        order_id: 700,
        command_id_base: 7000,
        account: AccountId(7),
        symbol: 0,
        instrument: InstrumentId(0),
        side: -1,
        source: TriggerSourceV1::Last,
        trigger_kind: CloseAllTriggerKindV1::StopMarket,
        trigger_ticks: 100,
        starts_at: 1,
        submit_at: 10,
        deadline_at: 30,
        mandate: CloseAllMandateV1 {
            mandate_id: 9,
            revision: 1,
            account: AccountId(7),
            symbol: 0,
            instrument: InstrumentId(0),
            profile_revision: 1,
            definition_revision: 1,
            known_at: 0,
            effective_from: 0,
            effective_to: 30,
            profile_fingerprint: "a".repeat(64),
            definition_fingerprint: "b".repeat(64),
            whole_position_authorized: true,
        },
    }
}

fn observation(at: i64, source: TriggerSourceV1, price_ticks: i64) -> CloseAllTriggerObservationV1 {
    CloseAllTriggerObservationV1 {
        event_id: 10,
        source_id: 110,
        source_sequence: 0,
        revision: 1,
        economic_at: at,
        available_at: at,
        received_at: at + 50,
        source,
        price_ticks,
    }
}

#[test]
fn exact_quantity_free_contract_constructs_one_close_only_market_ioc_child() {
    let mut state = CloseAllStateV1::new(spec(), 0).unwrap();
    state
        .latch(observation(10, TriggerSourceV1::Last, 99), 5, false)
        .unwrap();
    let command = state.place_command().unwrap();
    assert_eq!(command.command_id, 7000);
    let OrderCommandKindV1::Place(child) = command.kind else {
        panic!("place required")
    };
    assert_eq!(
        (child.order_id, child.task_id, child.revision_id, child.side),
        (700, 70, 1, -1)
    );
    assert_eq!(
        (child.style, child.tif, child.demand),
        (
            OrderStyleV1::Market,
            OrderTimeInForceV1::Ioc,
            OrderDemandV1::Lots(5)
        )
    );
    assert!(child.reduce_only && !child.post_only);
    assert_eq!(CLOSE_ALL_MAXIMUM_ACTIONS_V1, 2);
    assert_eq!(
        state.cancel_command(),
        OrderCommandV1 {
            command_id: 7001,
            kind: OrderCommandKindV1::Cancel { order_id: 700 }
        }
    );
}

#[test]
fn absent_whole_position_authority_mismatched_revisions_and_expired_windows_reject() {
    let changes: &[fn(&mut CloseAllSpecV1)] = &[
        |s| s.mandate.whole_position_authorized = false,
        |s| s.mandate.account = AccountId(8),
        |s| s.mandate.symbol = 1,
        |s| s.mandate.instrument = InstrumentId(1),
        |s| s.mandate.profile_revision = 2,
        |s| s.mandate.known_at = 2,
        |s| s.mandate.effective_from = 2,
        |s| s.mandate.effective_to = 29,
        |s| s.mandate.profile_fingerprint.clear(),
        |s| s.mandate.definition_fingerprint = " ".into(),
    ];
    for change in changes {
        let mut candidate = spec();
        change(&mut candidate);
        assert!(candidate.validate().is_err(), "{candidate:?}");
    }
}

#[test]
fn pure_validation_rejects_source_side_time_and_reserved_identity_errors() {
    let changes: &[fn(&mut CloseAllSpecV1)] = &[
        |s| s.source = TriggerSourceV1::Index,
        |s| s.side = 0,
        |s| s.trigger_ticks = 0,
        |s| s.order_id = i64::MAX as u64 + 1,
        |s| s.command_id_base = i64::MAX as u64,
        |s| s.command_id_base = u64::MAX,
        |s| s.symbol = 256,
        |s| s.starts_at = 11,
        |s| s.deadline_at = 10,
    ];
    for change in changes {
        let mut s = spec();
        change(&mut s);
        assert!(s.validate().is_err());
    }
    assert!(CloseAllStateV1::new(spec(), 20).is_err());
    let mut s = spec();
    s.submit_at = i64::MAX;
    assert_eq!(
        CloseAllStateV1::new(s, 1).unwrap_err(),
        FinancialErrorV1::Overflow
    );
}

#[test]
fn zero_ids_signed_timestamps_and_exact_lifetime_and_namespace_boundaries_are_valid() {
    let mut s = spec();
    s.policy_id = 0;
    s.task_id = 0;
    s.order_id = 0;
    s.command_id_base = 0;
    s.profile_revision = 0;
    s.mandate.profile_revision = 0;
    s.mandate.definition_revision = 0;
    s.mandate.mandate_id = 0;
    s.mandate.revision = 0;
    s.starts_at = -1_000_000_000_000_000_000;
    s.submit_at = -1;
    s.deadline_at = 0;
    s.mandate.known_at = i64::MIN;
    s.mandate.effective_from = i64::MIN;
    s.mandate.effective_to = 0;
    assert!(s.validate().is_ok());
    s.order_id = i64::MAX as u64;
    s.command_id_base = i64::MAX as u64 - 1;
    s.symbol = 255;
    s.mandate.symbol = 255;
    assert!(s.validate().is_ok());
    s.starts_at -= 1;
    assert!(s.validate().is_err());
    s.starts_at = i64::MIN;
    s.submit_at = 0;
    s.deadline_at = i64::MAX;
    s.mandate.effective_to = i64::MAX;
    assert!(
        s.validate().is_err(),
        "duration subtraction must not wrap in i64"
    );
}

#[test]
fn fingerprints_are_exactly_sha256_lowercase_hex_without_whitespace() {
    for text in [
        "a".repeat(63),
        "a".repeat(65),
        "A".repeat(64),
        "g".repeat(64),
        format!(" {}", "a".repeat(63)),
        format!("{}\n", "a".repeat(63)),
    ] {
        let mut s = spec();
        s.mandate.profile_fingerprint = text.clone();
        assert!(s.validate().is_err());
        let mut s = spec();
        s.mandate.definition_fingerprint = text;
        assert!(s.validate().is_err());
    }
    let mut s = spec();
    s.mandate.profile_fingerprint = "0123456789abcdef".repeat(4);
    assert!(s.validate().is_ok());
}

#[test]
fn stop_take_profit_directions_and_last_mark_sources_are_literal() {
    for (kind, side, crossed, uncrossed) in [
        (CloseAllTriggerKindV1::StopMarket, -1, 99, 101),
        (CloseAllTriggerKindV1::StopMarket, 1, 101, 99),
        (CloseAllTriggerKindV1::TakeProfitMarket, -1, 101, 99),
        (CloseAllTriggerKindV1::TakeProfitMarket, 1, 99, 101),
    ] {
        for source in [TriggerSourceV1::Last, TriggerSourceV1::Mark] {
            let mut s = spec();
            s.trigger_kind = kind;
            s.side = side;
            s.source = source;
            let state = CloseAllStateV1::new(s, 0).unwrap();
            assert!(state.eligible(source, crossed, 10));
            assert!(state.eligible(source, 100, 10));
            assert!(!state.eligible(source, uncrossed, 10));
            assert!(!state.eligible(TriggerSourceV1::Index, crossed, 10));
        }
    }
}

#[test]
fn pre_arm_observations_are_not_cached_and_deadline_is_exclusive() {
    let mut state = CloseAllStateV1::new(spec(), 3).unwrap();
    state
        .latch(observation(12, TriggerSourceV1::Last, 90), 5, false)
        .unwrap();
    assert_eq!(state.output().latched_lots, None);
    assert!(!state.eligible(TriggerSourceV1::Last, 110, 13));
    assert!(state.eligible(TriggerSourceV1::Last, 100, 13));
    assert!(!state.eligible(TriggerSourceV1::Last, 90, 30));
    assert!(!state.eligible(TriggerSourceV1::Mark, 90, 13));
}

#[test]
fn latch_is_once_only_before_wake_even_with_late_growth_or_duplicate_observation() {
    let mut state = CloseAllStateV1::new(spec(), 0).unwrap();
    state
        .latch(observation(10, TriggerSourceV1::Last, 100), 5, false)
        .unwrap();
    let before = state.clone();
    state
        .latch(observation(10, TriggerSourceV1::Last, 100), 8, false)
        .unwrap();
    state
        .latch(observation(20, TriggerSourceV1::Last, 90), 13, false)
        .unwrap();
    assert_eq!(state, before);
    assert_eq!(
        (
            state.output().position_snapshot_lots,
            state.output().latched_lots
        ),
        (Some(5), Some(5))
    );
    let mut reduced = CloseAllStateV1::new(spec(), 0).unwrap();
    reduced
        .latch(observation(10, TriggerSourceV1::Last, 100), 3, false)
        .unwrap();
    assert_eq!(reduced.output().latched_lots, Some(3));
}

#[test]
fn flat_wrong_side_and_competing_exit_are_terminal_without_child() {
    for position in [0, -5] {
        let mut state = CloseAllStateV1::new(spec(), 0).unwrap();
        state
            .latch(observation(10, TriggerSourceV1::Last, 100), position, false)
            .unwrap();
        assert_eq!(state.output().status, CloseAllStatusV1::NoOppositePosition);
        assert_eq!(state.output().reason, Some("NO_OPPOSITE_POSITION"));
        assert!(state.place_command().is_none());
    }
    let mut state = CloseAllStateV1::new(spec(), 0).unwrap();
    state
        .latch(observation(10, TriggerSourceV1::Last, 100), 5, true)
        .unwrap();
    assert_eq!(state.output().status, CloseAllStatusV1::Rejected);
    assert_eq!(state.output().reason, Some("COMPETING_REDUCING_COMMITMENT"));
    assert!(state.place_command().is_none());
}

#[test]
fn absolute_position_overflow_is_transactional_before_any_child_or_latch() {
    let mut s = spec();
    s.side = 1;
    let mut state = CloseAllStateV1::new(s, 0).unwrap();
    let before = state.clone();
    assert_eq!(
        state.latch(observation(10, TriggerSourceV1::Last, 101), i64::MIN, false),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(state, before);
    assert!(state.place_command().is_none());
}
