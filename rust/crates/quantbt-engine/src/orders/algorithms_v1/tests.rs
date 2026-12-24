//! Pure, hand-sized quantity/command oracles. These do not create an account.
use super::*;
use crate::account::native_currency::FinancialErrorV1;
use crate::orders::{budget_v1::OrderQuoteBudgetModeV1, execution_v1::*, liquidity_v1::*};
use quantbt_domain::ids::AccountId;

fn reference(resolve: ReferenceResolveV1) -> BboReferenceV1 {
    BboReferenceV1 {
        same_side: true,
        level: 1,
        offset_ticks: 0,
        maximum_age_ns: 1_000,
        resolve,
    }
}

fn spec(policy: AlgorithmPolicyV1) -> AlgorithmSpecV1 {
    AlgorithmSpecV1 {
        policy_id: 7,
        profile_revision: 3,
        locus: AlgorithmLocusV1::Native,
        starts_at: 0,
        submit_at: 0,
        deadline_at: 100,
        maximum_actions: 32,
        command_id_base: 1_000,
        template: OrderPlaceV1 {
            order_id: 100,
            task_id: 9,
            revision_id: 1,
            account: AccountId(0),
            symbol: 2,
            side: 1,
            style: OrderStyleV1::Limit { price_ticks: 100 },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(10),
            reduce_only: false,
            post_only: false,
        },
        policy,
    }
}

fn bbo() -> AlgorithmSpecV1 {
    spec(AlgorithmPolicyV1::Bbo {
        reference: reference(ReferenceResolveV1::Refresh),
    })
}

fn state(spec: AlgorithmSpecV1) -> AlgorithmStateV1 {
    let mut state = AlgorithmStateV1::new(spec).unwrap();
    state.initialize_submit_latency(0).unwrap();
    state
}

fn row(side: i8, price: i64, at: i64) -> LiquidityLevelViewV1 {
    LiquidityLevelViewV1 {
        symbol: 2,
        side,
        price_ticks: price,
        displayed_lots: 10,
        consumed_lots: 10,
        available_lots: 0,
        epoch: 1,
        sequence: 1,
        valid: true,
        known_at: at,
    }
}

fn decide(state: &mut AlgorithmStateV1, at: i64, bid: i64) -> AlgorithmDecisionV1 {
    state
        .decide(at, &[row(1, bid, at), row(-1, bid + 2, at)], 1)
        .unwrap()
}

fn placed(decision: &AlgorithmDecisionV1, index: usize) -> &OrderPlaceV1 {
    match &decision.commands[index].kind {
        OrderCommandKindV1::Place(place) => place,
        other => panic!("expected Place, got {other:?}"),
    }
}

fn notice(
    state: &AlgorithmStateV1,
    child: usize,
    id: u64,
    kind: OrderReportKindV1,
    [filled, lots, working, terminal]: [i64; 4],
    at: i64,
) -> OrderReportV1 {
    let child = &state.children[child];
    let command = state
        .commands
        .iter()
        .rev()
        .find(|command| match &command.kind {
            OrderCommandKindV1::Place(place) => place.order_id == child.place.order_id,
            OrderCommandKindV1::Cancel { order_id }
            | OrderCommandKindV1::Amend { order_id, .. } => *order_id == child.place.order_id,
        })
        .unwrap();
    let revision_id = if kind == OrderReportKindV1::Amended {
        child.pending.as_ref().unwrap().revision
    } else {
        child.place.revision_id
    };
    OrderReportV1 {
        report_id: id,
        order_id: child.place.order_id,
        task_id: Some(child.place.task_id),
        command_id: command.command_id,
        revision_id,
        kind,
        economic_at: at,
        available_at: at,
        received_at: at,
        symbol: Some(2),
        account: Some(AccountId(0)),
        side: Some(child.place.side),
        accepted_count: super::validation::count(child.place.demand),
        filled_count: filled,
        working_count: working,
        terminal_unfilled_count: terminal,
        actual_fill_lots: lots,
        fill_delta_lots: 0,
        execution_detail_watermark: None,
        fill_price_ticks: None,
        liquidity_role: None,
        fees: Vec::new(),
        reason: None,
    }
}

fn report(
    state: &mut AlgorithmStateV1,
    child: usize,
    id: u64,
    kind: OrderReportKindV1,
    counts: [i64; 4],
    at: i64,
) {
    let report = notice(state, child, id, kind, counts, at);
    state.on_report(&report).unwrap();
}

fn bracket(oco: OcoCancelV1, activation: ProtectionActivationV1) -> AlgorithmSpecV1 {
    spec(AlgorithmPolicyV1::Bracket {
        activation,
        oco,
        source: TriggerSourceV1::Last,
        stop_ticks: 95,
        stop_limit_ticks: Some(94),
        stop_expires_at: None,
        take_profits: vec![
            ProfitTargetV1 {
                trigger_ticks: 110,
                limit_ticks: 109,
                lots: 4,
            },
            ProfitTargetV1 {
                trigger_ticks: 120,
                limit_ticks: 119,
                lots: 6,
            },
        ],
    })
}

fn bracket_expiring_at(expiry: Option<i64>) -> AlgorithmSpecV1 {
    let mut value = bracket(OcoCancelV1::Fill, ProtectionActivationV1::PartialFill);
    if let AlgorithmPolicyV1::Bracket {
        stop_expires_at, ..
    } = &mut value.policy
    {
        *stop_expires_at = expiry;
    }
    value
}

#[test]
fn stop_expiry_requires_strict_submit_and_inclusive_parent_deadline() {
    for expiry in [i64::MIN, -1, 0, 101, i64::MAX] {
        assert_eq!(
            AlgorithmStateV1::new(bracket_expiring_at(Some(expiry))).unwrap_err(),
            FinancialErrorV1::InvalidInput("algorithm stop expiry outside submit/deadline")
        );
    }
    for expiry in [1, 5, 100] {
        assert!(AlgorithmStateV1::new(bracket_expiring_at(Some(expiry))).is_ok());
    }
    let mut negative = bracket_expiring_at(Some(-10));
    negative.starts_at = -20;
    negative.submit_at = -19;
    negative.deadline_at = -1;
    assert!(AlgorithmStateV1::new(negative).is_ok());
}

#[test]
fn explicit_stop_expiry_is_bounded_by_entry_gtd_without_changing_defaults() {
    let mut value = bracket_expiring_at(Some(6));
    value.template.tif = OrderTimeInForceV1::Gtd { expires_at: 5 };
    assert_eq!(
        AlgorithmStateV1::new(value.clone()).unwrap_err(),
        FinancialErrorV1::InvalidInput("algorithm stop expiry exceeds template GTD")
    );
    value.template.tif = OrderTimeInForceV1::Gtd { expires_at: 6 };
    assert!(AlgorithmStateV1::new(value).is_ok());
    let mut default = bracket_expiring_at(None);
    default.template.tif = OrderTimeInForceV1::Gtd { expires_at: 3 };
    assert!(AlgorithmStateV1::new(default).is_ok());
}

#[test]
fn default_protection_gtd_is_parent_deadline_for_every_entry_tif() {
    for tif in [
        OrderTimeInForceV1::Gtc,
        OrderTimeInForceV1::Ioc,
        OrderTimeInForceV1::Fok,
        OrderTimeInForceV1::Gtd { expires_at: 3 },
    ] {
        let mut value = bracket_expiring_at(None);
        value.template.tif = tif;
        let mut state = state(value);
        assert_eq!(placed(&decide(&mut state, 0, 100), 0).tif, tif);
        report(
            &mut state,
            0,
            1,
            OrderReportKindV1::Filled,
            [10, 10, 0, 0],
            1,
        );
        state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
        let tp = decide(&mut state, 2, 100);
        assert_eq!(
            placed(&tp, 0).tif,
            OrderTimeInForceV1::Gtd { expires_at: 100 }
        );
        state.on_observation(TriggerSourceV1::Last, 90, 4).unwrap();
        let stop = decide(&mut state, 4, 100);
        assert_eq!(
            placed(&stop, 0).tif,
            OrderTimeInForceV1::Gtd { expires_at: 100 }
        );
    }
}

fn accepted_then_expired_stop(locus: AlgorithmLocusV1, maximum_actions: usize) -> AlgorithmStateV1 {
    let mut value = bracket_expiring_at(Some(5));
    value.locus = locus;
    value.maximum_actions = maximum_actions;
    let mut state = state(value);
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Filled,
        [10, 10, 0, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    let tp = decide(&mut state, 2, 100);
    assert_eq!(
        placed(&tp, 0).tif,
        OrderTimeInForceV1::Gtd { expires_at: 100 }
    );
    report(
        &mut state,
        1,
        2,
        OrderReportKindV1::Accepted,
        [0, 0, 4, 0],
        2,
    );
    state.on_observation(TriggerSourceV1::Last, 90, 4).unwrap();
    let stop = decide(&mut state, 4, 100);
    assert_eq!(placed(&stop, 0).demand, OrderDemandV1::Lots(6));
    assert_eq!(
        placed(&stop, 0).tif,
        OrderTimeInForceV1::Gtd { expires_at: 5 }
    );
    report(
        &mut state,
        2,
        3,
        OrderReportKindV1::Accepted,
        [0, 0, 6, 0],
        4,
    );
    report(
        &mut state,
        2,
        4,
        OrderReportKindV1::Expired,
        [0, 0, 0, 6],
        5,
    );
    state
}

#[test]
fn expired_stop_report_preserves_working_tp_and_unfilled_protection_obligation() {
    let state = accepted_then_expired_stop(AlgorithmLocusV1::Native, 32);
    let out = state.output();
    assert_eq!(out.spec.deadline_at, 100);
    assert_eq!(out.status, AlgorithmStatusV1::Running);
    assert_eq!(out.reason, None);
    assert_eq!((out.actual_fill_lots, out.exit_fill_lots), (10, 0));
    assert_eq!((out.open_protection_lots, out.exit_committed_lots), (10, 4));
    assert_eq!(out.pending_protection_lots, 10);
    assert_eq!(out.open_protection_lots - out.exit_committed_lots, 6);
    assert_eq!(
        (
            out.children[1].working_count,
            out.children[1].committed_count
        ),
        (4, 4)
    );
    assert!(!out.children[1].terminal);
    assert!(out.children[2].terminal);
    assert_eq!(out.children[2].filled_count, 0);
    assert!(
        out.children
            .iter()
            .all(|child| child.cancel_cause.is_none())
    );
}

#[test]
fn expired_stop_retries_keep_absolute_gtd_and_same_clock_cycle_is_action_bounded() {
    for locus in [AlgorithmLocusV1::Native, AlgorithmLocusV1::Client] {
        let mut state = accepted_then_expired_stop(locus, 8);
        let mut retries = 0;
        let mut cancel_requested = false;
        // Canonical arrival rejection is supplied as a report, not inferred by
        // this policy-only test. Every attempt still consumes the old budget.
        for id in 5..=12 {
            let before = state.output().actions;
            let decision = decide(&mut state, 5, 100);
            assert_eq!(decision.commands.len(), 1);
            assert_eq!(state.output().actions, before + 1);
            assert_eq!(
                decision.next_wake_at,
                if state.stopped.is_some() {
                    None
                } else {
                    Some(100)
                }
            );
            match &decision.commands[0].kind {
                OrderCommandKindV1::Place(place) => {
                    retries += 1;
                    assert_eq!(place.tif, OrderTimeInForceV1::Gtd { expires_at: 5 });
                    assert_eq!(place.demand, OrderDemandV1::Lots(6));
                    assert_eq!(place.style, OrderStyleV1::Limit { price_ticks: 94 });
                    assert!(place.reduce_only);
                    assert!(decide(&mut state, 5, 100).commands.is_empty());
                    assert_eq!(state.output().actions, before + 1);
                    let child = state.children.len() - 1;
                    let mut rejected = notice(
                        &state,
                        child,
                        id,
                        OrderReportKindV1::Rejected,
                        [0, 0, 0, 6],
                        5,
                    );
                    rejected.accepted_count = 0;
                    rejected.reason = Some("EXPIRED_ON_ARRIVAL");
                    state.on_report(&rejected).unwrap();
                    let known = state.output();
                    state.on_report(&rejected).unwrap();
                    assert_eq!(state.output(), known);
                }
                OrderCommandKindV1::Cancel { order_id: 101 } => {
                    cancel_requested = true;
                    break;
                }
                other => panic!("unexpected expiry recovery command: {other:?}"),
            }
        }
        assert!(cancel_requested);
        assert_eq!(retries, 3);
        let out = state.output();
        assert_eq!(
            (out.actions, out.status, out.reason),
            (7, AlgorithmStatusV1::Incomplete, Some("MAXIMUM_ACTIONS"))
        );
        assert_eq!(
            out.children[1].cancel_cause,
            Some(AlgorithmCancelCauseV1::MaximumActions)
        );
        assert_eq!(out.children[1].committed_count, 4);
        assert!(decide(&mut state, 5, 100).commands.is_empty());
        assert!(state.output().actions <= state.spec.maximum_actions);
        report(
            &mut state,
            1,
            20,
            OrderReportKindV1::Canceled,
            [0, 0, 0, 4],
            6,
        );
        assert_eq!(state.output().exit_committed_lots, 0);
        assert_eq!(state.output().open_protection_lots, 10);
    }
}

#[test]
fn pre_expiry_stop_rejection_still_retries_with_the_same_child_expiry() {
    let mut state = state(bracket_expiring_at(Some(5)));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Filled,
        [10, 10, 0, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 90, 2).unwrap();
    decide(&mut state, 2, 100);
    let mut rejected = notice(&state, 1, 2, OrderReportKindV1::Rejected, [0, 0, 0, 10], 3);
    rejected.accepted_count = 0;
    state.on_report(&rejected).unwrap();
    let retry = decide(&mut state, 3, 100);
    assert_eq!(
        placed(&retry, 0).tif,
        OrderTimeInForceV1::Gtd { expires_at: 5 }
    );
    assert_eq!(placed(&retry, 0).demand, OrderDemandV1::Lots(10));
    assert_eq!(state.output().reason, None);
}

#[test]
fn general_rank_side_mapping_and_source_not_consumption_overlay() {
    for (side, same_side, expected) in [
        (1, true, 98),
        (1, false, 104),
        (-1, true, 104),
        (-1, false, 98),
    ] {
        let mut spec = bbo();
        spec.template.side = side;
        spec.policy = AlgorithmPolicyV1::Bbo {
            reference: BboReferenceV1 {
                same_side,
                level: 2,
                ..reference(ReferenceResolveV1::Refresh)
            },
        };
        let mut state = state(spec);
        let decision = state
            .decide(
                0,
                &[
                    row(-1, 104, 0),
                    row(1, 98, 0),
                    row(-1, 102, 0),
                    row(1, 100, 0),
                ],
                1,
            )
            .unwrap();
        assert_eq!(
            placed(&decision, 0).style,
            OrderStyleV1::Limit {
                price_ticks: expected
            }
        );
    }
}

#[test]
fn tombstones_are_not_ranks_but_invalid_positive_levels_are_not_skipped() {
    let mut tombstone = row(1, 101, 0);
    tombstone.displayed_lots = 0;
    let mut state = state(bbo());
    let decision = state.decide(0, &[tombstone, row(1, 100, 0)], 1).unwrap();
    assert_eq!(
        placed(&decision, 0).style,
        OrderStyleV1::Limit { price_ticks: 100 }
    );
    let mut invalid = row(1, 101, 0);
    invalid.valid = false;
    let mut state = self::state(bbo());
    assert!(
        state
            .decide(0, &[invalid, row(1, 100, 0)], 1)
            .unwrap()
            .commands
            .is_empty()
    );
    assert_eq!(
        state.output().reason,
        Some("REFERENCE_STALE_OR_UNAVAILABLE")
    );
}

#[test]
fn decision_refresh_and_arrival_have_distinct_frontiers() {
    for (resolve, expected, emission_at) in [
        (ReferenceResolveV1::Decision, 100, 5),
        (ReferenceResolveV1::Refresh, 110, 5),
        (ReferenceResolveV1::Arrival, 120, 8),
    ] {
        let mut spec = spec(AlgorithmPolicyV1::Bbo {
            reference: reference(resolve),
        });
        spec.submit_at = 5;
        let mut state = AlgorithmStateV1::new(spec).unwrap();
        state.initialize_submit_latency(3).unwrap();
        assert!(decide(&mut state, 0, 100).commands.is_empty());
        let at_submit = decide(&mut state, 5, 110);
        let decision = if resolve == ReferenceResolveV1::Arrival {
            assert!(at_submit.commands.is_empty());
            assert_eq!(at_submit.next_wake_at, Some(8));
            decide(&mut state, 8, 120)
        } else {
            at_submit
        };
        assert_eq!(
            placed(&decision, 0).style,
            OrderStyleV1::Limit {
                price_ticks: expected
            }
        );
        assert_eq!(
            decision.arrival_resolved,
            resolve == ReferenceResolveV1::Arrival
        );
        assert_eq!(state.output().known_at, Some(emission_at));
    }
}

#[test]
fn deadline_before_arrival_refuses_without_submission() {
    let mut spec = spec(AlgorithmPolicyV1::Bbo {
        reference: reference(ReferenceResolveV1::Arrival),
    });
    spec.submit_at = 5;
    spec.deadline_at = 7;
    let mut state = AlgorithmStateV1::new(spec).unwrap();
    state.initialize_submit_latency(3).unwrap();
    assert!(decide(&mut state, 7, 100).commands.is_empty());
    assert_eq!(state.output().terminal_unfilled_count, 10);
    assert_eq!(state.output().reason, Some("DEADLINE_INCOMPLETE"));
}

#[test]
fn chase_and_slicing_first_arrival_never_skip_client_transport_delay() {
    for policy in [
        AlgorithmPolicyV1::Chase {
            reference: reference(ReferenceResolveV1::Arrival),
            cadence_ns: 10,
            max_attempts: 3,
            max_distance_ticks: 20,
        },
        AlgorithmPolicyV1::Slicing {
            reference: Some(reference(ReferenceResolveV1::Arrival)),
            child_count: 2,
            minimum_child_count: 1,
            cadence_ns: 10,
            random_seed: None,
            twap: false,
        },
    ] {
        let mut value = spec(policy);
        value.submit_at = 5;
        let mut state = AlgorithmStateV1::new(value).unwrap();
        state.initialize_submit_latency(3).unwrap();
        assert!(decide(&mut state, 0, 100).commands.is_empty());
        assert!(decide(&mut state, 5, 110).commands.is_empty());
        let decision = decide(&mut state, 8, 120);
        assert_eq!(
            placed(&decision, 0).style,
            OrderStyleV1::Limit { price_ticks: 120 }
        );
        assert!(decision.arrival_resolved);
    }
}

#[test]
fn failed_decision_is_atomic_and_quote_missing_is_a_policy_refusal() {
    let mut spec = bbo();
    spec.policy = AlgorithmPolicyV1::Bbo {
        reference: BboReferenceV1 {
            offset_ticks: i64::MAX,
            ..reference(ReferenceResolveV1::Refresh)
        },
    };
    let mut state = state(spec);
    let before = state.clone();
    assert_eq!(
        state.decide(0, &[row(1, 100, 0)], 1),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(state, before);
    let mut missing = self::state(bbo());
    assert!(missing.decide(0, &[], 1).unwrap().commands.is_empty());
    assert_eq!(missing.output().reason, Some("REFERENCE_DEPTH_UNAVAILABLE"));
}

#[test]
fn exact_report_retries_conflict_and_catchup_never_regress_quantities() {
    let mut value = bbo();
    value.locus = AlgorithmLocusV1::Client;
    let mut state = state(value);
    decide(&mut state, 0, 100);
    let accepted = notice(&state, 0, 1, OrderReportKindV1::Accepted, [0, 0, 10, 0], 1);
    state.on_report(&accepted).unwrap();
    report(&mut state, 0, 3, OrderReportKindV1::Filled, [3, 3, 7, 0], 3);
    let before = state.clone();
    state.on_report(&accepted).unwrap();
    assert_eq!(state, before);
    let mut conflict = accepted.clone();
    conflict.reason = Some("CHANGED");
    assert_eq!(
        state.on_report(&conflict),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(state, before);
    let mut catchup = accepted;
    catchup.report_id = 2;
    catchup.available_at = 2;
    catchup.received_at = 4;
    state.on_report(&catchup).unwrap();
    assert_eq!(state.output().filled_count, 3);
    assert_eq!(state.output().known_at, Some(4));
}

#[test]
fn business_place_rejection_keeps_original_terminal_demand() {
    let mut state = state(bbo());
    decide(&mut state, 0, 100);
    let mut rejected = notice(&state, 0, 1, OrderReportKindV1::Rejected, [0, 0, 0, 10], 1);
    rejected.accepted_count = 0;
    state.on_report(&rejected).unwrap();
    assert_eq!(state.output().terminal_unfilled_count, 10);
    assert_eq!(state.output().status, AlgorithmStatusV1::Incomplete);
}

#[test]
fn external_cancel_after_place_rejection_preserves_terminal_demand() {
    let mut state = state(bbo());
    decide(&mut state, 0, 100);
    let mut rejected = notice(&state, 0, 1, OrderReportKindV1::Rejected, [0, 0, 0, 10], 1);
    rejected.accepted_count = 0;
    state.on_report(&rejected).unwrap();
    let cancel = OrderCommandV1 {
        command_id: 9000,
        kind: OrderCommandKindV1::Cancel { order_id: 100 },
    };
    state.observe_external_cancel(&cancel).unwrap();
    let mut snapshot = rejected;
    snapshot.report_id = 2;
    snapshot.command_id = 9000;
    snapshot.economic_at = 2;
    snapshot.available_at = 2;
    snapshot.received_at = 2;
    snapshot.reason = Some("ORDER_NOT_WORKING");
    state.on_report(&snapshot).unwrap();
    assert_eq!(state.output().terminal_unfilled_count, 10);
    assert_eq!(state.output().filled_count, 0);
    assert!(state.output().children[0].terminal);
    let mut invalid = snapshot;
    invalid.report_id = 3;
    invalid.terminal_unfilled_count = 9;
    assert!(state.on_report(&invalid).is_err());
}

#[test]
fn chase_waits_for_effective_ack_and_rejection_keeps_old_price() {
    let mut state = state(spec(AlgorithmPolicyV1::Chase {
        reference: reference(ReferenceResolveV1::Refresh),
        cadence_ns: 10,
        max_attempts: 3,
        max_distance_ticks: 5,
    }));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 10, 0],
        1,
    );
    assert!(matches!(
        decide(&mut state, 10, 102).commands[0].kind,
        OrderCommandKindV1::Amend {
            price_ticks: Some(102),
            ..
        }
    ));
    assert_eq!(state.output().children[0].accepted_price_ticks, Some(100));
    assert!(decide(&mut state, 11, 103).commands.is_empty());
    report(
        &mut state,
        0,
        2,
        OrderReportKindV1::Rejected,
        [0, 0, 10, 0],
        12,
    );
    assert_eq!(state.output().children[0].accepted_price_ticks, Some(100));
    decide(&mut state, 20, 103);
    report(
        &mut state,
        0,
        3,
        OrderReportKindV1::Amended,
        [0, 0, 10, 0],
        21,
    );
    assert_eq!(state.output().children[0].accepted_price_ticks, Some(103));
    let stopped = decide(&mut state, 30, 104);
    assert!(matches!(
        stopped.commands[0].kind,
        OrderCommandKindV1::Cancel { .. }
    ));
    assert_eq!(state.output().reason, Some("MAXIMUM_ATTEMPTS"));
    assert!(decide(&mut state, 31, 110).commands.is_empty());
}

#[test]
fn chase_distance_never_escalates_to_market() {
    let mut state = state(spec(AlgorithmPolicyV1::Chase {
        reference: reference(ReferenceResolveV1::Refresh),
        cadence_ns: 10,
        max_attempts: 3,
        max_distance_ticks: 2,
    }));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 10, 0],
        1,
    );
    let decision = decide(&mut state, 10, 103);
    assert_eq!(decision.commands.len(), 1);
    assert!(matches!(
        decision.commands[0].kind,
        OrderCommandKindV1::Cancel { order_id: 100 }
    ));
    assert_eq!(state.output().reason, Some("MAXIMUM_DISTANCE"));
}

fn slicing(quote: bool, seed: Option<u64>) -> AlgorithmSpecV1 {
    let mut spec = spec(AlgorithmPolicyV1::Slicing {
        reference: None,
        child_count: if quote { 40 } else { 4 },
        minimum_child_count: 1,
        cadence_ns: 10,
        random_seed: seed,
        twap: true,
    });
    if quote {
        spec.template.demand = OrderDemandV1::Quote {
            count: 100,
            mode: OrderQuoteBudgetModeV1::FeeInclusive,
        };
    }
    spec
}

#[test]
fn cancel_pending_and_late_fill_do_not_reuse_slice_budget() {
    let mut state = state(slicing(false, None));
    assert_eq!(
        placed(&decide(&mut state, 0, 100), 0).demand,
        OrderDemandV1::Lots(4)
    );
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 4, 0],
        1,
    );
    assert!(matches!(
        decide(&mut state, 10, 100).commands[0].kind,
        OrderCommandKindV1::Cancel { .. }
    ));
    // MAIN attributes the late execution to the original place,
    // even though cancel is the last command on the child.
    let mut fill = notice(&state, 0, 2, OrderReportKindV1::Filled, [2, 2, 2, 0], 11);
    let before = state.clone();
    assert!(state.on_report(&fill).is_err());
    assert_eq!(state, before);
    fill.command_id = 1000;
    state.on_report(&fill).unwrap();
    assert!(decide(&mut state, 11, 100).commands.is_empty());
    assert_eq!(
        (
            state.output().filled_count,
            state.output().pending_count,
            state.output().unreleased_count
        ),
        (2, 2, 6)
    );
    report(
        &mut state,
        0,
        3,
        OrderReportKindV1::Canceled,
        [3, 3, 0, 1],
        12,
    );
    let replacement = decide(&mut state, 12, 100);
    assert_eq!(placed(&replacement, 0).order_id, 101);
    assert_eq!(placed(&replacement, 0).demand, OrderDemandV1::Lots(4));
    assert_eq!(
        (
            state.output().filled_count,
            state.output().pending_count,
            state.output().unreleased_count
        ),
        (3, 4, 3)
    );
    assert_eq!(replacement.next_wake_at, Some(100));
}

#[test]
fn quote_slices_keep_original_budget_unit_and_actual_lots_separate() {
    let mut state = state(slicing(true, None));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 40, 0],
        1,
    );
    decide(&mut state, 10, 100);
    report(
        &mut state,
        0,
        2,
        OrderReportKindV1::Canceled,
        [35, 3, 0, 5],
        12,
    );
    let decision = decide(&mut state, 12, 100);
    assert_eq!(
        placed(&decision, 0).demand,
        OrderDemandV1::Quote {
            count: 40,
            mode: OrderQuoteBudgetModeV1::FeeInclusive
        }
    );
    let out = state.output();
    assert_eq!(
        (
            out.filled_count,
            out.actual_fill_lots,
            out.pending_count,
            out.unreleased_count
        ),
        (35, 3, 40, 25)
    );
    assert_eq!(out.original_target_count, 100);
    assert_eq!(
        out.unit,
        AlgorithmQuantityUnitV1::QuoteCount {
            mode: OrderQuoteBudgetModeV1::FeeInclusive
        }
    );
}

#[test]
fn random_size_is_opt_in_seeded_and_bounded() {
    for (seed, expected) in [(None, 5), (Some(0), 5), (Some(1), 2)] {
        let mut spec = spec(AlgorithmPolicyV1::Slicing {
            reference: None,
            child_count: 5,
            minimum_child_count: 2,
            cadence_ns: 10,
            random_seed: seed,
            twap: false,
        });
        spec.template.demand = OrderDemandV1::Lots(20);
        let mut state = state(spec);
        assert_eq!(
            placed(&decide(&mut state, 0, 100), 0).demand,
            OrderDemandV1::Lots(expected)
        );
    }
}

#[test]
fn client_deadline_is_known_incomplete_until_late_terminal_feedback() {
    let mut spec = bbo();
    spec.locus = AlgorithmLocusV1::Client;
    spec.deadline_at = 5;
    let mut state = state(spec);
    decide(&mut state, 0, 100);
    report(&mut state, 0, 1, OrderReportKindV1::Filled, [2, 2, 8, 0], 1);
    let cancel = decide(&mut state, 5, 100);
    assert_eq!(cancel.commands.len(), 1);
    assert_eq!(
        (
            state.output().pending_count,
            state.output().terminal_unfilled_count
        ),
        (8, 0)
    );
    assert_eq!(state.output().knowledge, AlgorithmKnowledgeV1::ActorKnown);
    assert!(decide(&mut state, 6, 100).commands.is_empty());
    report(
        &mut state,
        0,
        2,
        OrderReportKindV1::Canceled,
        [3, 3, 0, 7],
        8,
    );
    assert_eq!(
        (
            state.output().filled_count,
            state.output().terminal_unfilled_count
        ),
        (3, 7)
    );
    assert_eq!(state.output().status, AlgorithmStatusV1::Incomplete);
}

#[test]
fn fill_oco_partial_tp_then_stop_never_cancels_or_borrows_before_fill() {
    let mut state = state(bracket(
        OcoCancelV1::Fill,
        ProtectionActivationV1::PartialFill,
    ));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Filled,
        [10, 10, 0, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    let tp = decide(&mut state, 2, 100);
    assert_eq!(placed(&tp, 0).demand, OrderDemandV1::Lots(4));
    assert!(placed(&tp, 0).reduce_only);
    report(&mut state, 1, 2, OrderReportKindV1::Filled, [2, 2, 2, 0], 3);
    state.on_observation(TriggerSourceV1::Last, 90, 4).unwrap();
    let stop = decide(&mut state, 4, 100);
    assert_eq!(stop.commands.len(), 1);
    assert_eq!(placed(&stop, 0).demand, OrderDemandV1::Lots(6));
    assert_eq!(
        placed(&stop, 0).style,
        OrderStyleV1::Limit { price_ticks: 94 }
    );
    assert_eq!(state.output().pending_protection_lots, 2);
    report(&mut state, 2, 3, OrderReportKindV1::Filled, [3, 3, 3, 0], 5);
    let oco = decide(&mut state, 5, 100);
    assert_eq!(oco.commands.len(), 1);
    assert!(matches!(
        oco.commands[0].kind,
        OrderCommandKindV1::Cancel { order_id: 101 }
    ));
    assert_eq!(
        state.output().children[1].cancel_cause,
        Some(AlgorithmCancelCauseV1::OcoFill)
    );
    report(
        &mut state,
        1,
        4,
        OrderReportKindV1::Canceled,
        [3, 3, 0, 1],
        6,
    );
    let replacement = decide(&mut state, 6, 100);
    assert_eq!(placed(&replacement, 0).demand, OrderDemandV1::Lots(1));
    let out = state.output();
    assert_eq!(
        (
            out.exit_fill_lots,
            out.exit_committed_lots,
            out.open_protection_lots
        ),
        (6, 4, 4)
    );
}

#[test]
fn fully_committed_tp_leaves_stop_waiting_not_fabricated_protection() {
    let mut state = state(bracket(
        OcoCancelV1::Fill,
        ProtectionActivationV1::PartialFill,
    ));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Filled,
        [10, 10, 0, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 120, 2).unwrap();
    assert_eq!(decide(&mut state, 2, 100).commands.len(), 2);
    state.on_observation(TriggerSourceV1::Last, 90, 3).unwrap();
    assert!(decide(&mut state, 3, 100).commands.is_empty());
    assert_eq!(
        (
            state.output().pending_protection_lots,
            state.output().exit_fill_lots
        ),
        (10, 0)
    );
    assert!(
        state
            .output()
            .children
            .iter()
            .all(|child| child.cancel_cause.is_none())
    );
}

#[test]
fn trigger_oco_rearms_remaining_stop_after_partial_tp_actual_knowledge() {
    let mut state = state(bracket(
        OcoCancelV1::Trigger,
        ProtectionActivationV1::PartialFill,
    ));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Filled,
        [10, 10, 0, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    decide(&mut state, 2, 100);
    report(&mut state, 1, 2, OrderReportKindV1::Filled, [2, 2, 2, 0], 3);
    assert_eq!(state.output().protection_revision, 1);
    state.on_observation(TriggerSourceV1::Last, 90, 4).unwrap();
    let stop = decide(&mut state, 4, 100);
    assert_eq!(placed(&stop, 0).demand, OrderDemandV1::Lots(6));
    assert!(state.output().stop_triggered);
    assert_eq!(
        state.output().children[1].cancel_cause,
        Some(AlgorithmCancelCauseV1::OcoTrigger)
    );
}

#[test]
fn prior_known_price_triggers_only_when_partial_entry_becomes_known() {
    let mut state = state(bracket(
        OcoCancelV1::Fill,
        ProtectionActivationV1::PartialFill,
    ));
    decide(&mut state, 0, 100);
    state.on_observation(TriggerSourceV1::Last, 90, 1).unwrap();
    assert!(!state.output().stop_triggered);
    report(&mut state, 0, 1, OrderReportKindV1::Filled, [3, 3, 7, 0], 5);
    assert!(state.output().stop_triggered);
    let decision = decide(&mut state, 5, 100);
    assert_eq!(placed(&decision, 0).demand, OrderDemandV1::Lots(3));
    assert!(state.output().trace.iter().any(|row| row.at == 5
        && matches!(
            row.kind,
            AlgorithmTraceKindV1::ProtectionEvaluation {
                observed_at: 1,
                price_ticks: 90,
                ..
            }
        )));
}

#[test]
fn newly_unmasked_quantity_snapshot_uses_gap_closure_not_old_receipt_time() {
    let mut value = bracket(OcoCancelV1::Fill, ProtectionActivationV1::PartialFill);
    value.locus = AlgorithmLocusV1::Client;
    let mut state = state(value);
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 10, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 90, 13).unwrap();
    let mut now_usable = notice(&state, 0, 2, OrderReportKindV1::Filled, [3, 3, 7, 0], 10);
    now_usable.received_at = 12;
    state.establish_frontier(30).unwrap();
    state.on_report(&now_usable).unwrap();
    assert!(state.output().stop_triggered);
    assert!(
        state
            .output()
            .trace
            .iter()
            .filter(|row| matches!(
                row.kind,
                AlgorithmTraceKindV1::ProtectionActivated | AlgorithmTraceKindV1::Trigger { .. }
            ))
            .all(|row| row.at == 30)
    );
    assert!(state.output().trace.iter().any(|row| matches!(
        row.kind,
        AlgorithmTraceKindV1::ProtectionEvaluation {
            observed_at: 13,
            ..
        }
    ) && row.at == 30));
}

#[test]
fn activation_variants_never_protect_unfilled_entry_quantity() {
    for activation in [
        ProtectionActivationV1::FullFill,
        ProtectionActivationV1::ParentTerminalWithFill,
    ] {
        let mut state = state(bracket(OcoCancelV1::Fill, activation));
        decide(&mut state, 0, 100);
        report(&mut state, 0, 1, OrderReportKindV1::Filled, [3, 3, 7, 0], 1);
        state.on_observation(TriggerSourceV1::Last, 90, 2).unwrap();
        assert!(!state.output().protection_activated);
        report(
            &mut state,
            0,
            2,
            OrderReportKindV1::Canceled,
            [3, 3, 0, 7],
            3,
        );
        assert_eq!(
            state.output().protection_activated,
            activation == ProtectionActivationV1::ParentTerminalWithFill
        );
        let decision = decide(&mut state, 3, 100);
        if activation == ProtectionActivationV1::ParentTerminalWithFill {
            assert_eq!(placed(&decision, 0).demand, OrderDemandV1::Lots(3));
        } else {
            assert!(decision.commands.is_empty());
        }
    }
}

#[test]
fn ordered_trailing_selected_source_and_gap_trigger_do_not_invent_a_fill() {
    let mut state = state(spec(AlgorithmPolicyV1::Trailing {
        source: TriggerSourceV1::Last,
        activation_ticks: Some(105),
        distance: TrailingDistanceV1::Ticks(5),
        stop_limit_offset_ticks: Some(2),
    }));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Filled,
        [10, 10, 0, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    state
        .on_observation(TriggerSourceV1::Index, 200, 3)
        .unwrap();
    assert_eq!(
        (
            state.output().trailing_extreme_ticks,
            state.output().trailing_stop_ticks
        ),
        (Some(110), Some(105))
    );
    state.on_observation(TriggerSourceV1::Last, 90, 4).unwrap();
    let child = decide(&mut state, 4, 100);
    assert_eq!(
        placed(&child, 0).style,
        OrderStyleV1::Limit { price_ticks: 103 }
    );
    assert_eq!(
        (
            state.output().exit_fill_lots,
            state.output().open_protection_lots
        ),
        (0, 10)
    );
    let before = state.clone();
    assert!(state.on_observation(TriggerSourceV1::Last, 120, 3).is_err());
    assert_eq!(state, before);
}

#[test]
fn trailing_can_activate_from_a_price_known_before_fill_receipt() {
    let mut state = state(spec(AlgorithmPolicyV1::Trailing {
        source: TriggerSourceV1::Mark,
        activation_ticks: None,
        distance: TrailingDistanceV1::Ppm(100_000),
        stop_limit_offset_ticks: None,
    }));
    decide(&mut state, 0, 100);
    state.on_observation(TriggerSourceV1::Mark, 111, 1).unwrap();
    report(&mut state, 0, 1, OrderReportKindV1::Filled, [3, 3, 7, 0], 5);
    assert_eq!(
        (
            state.output().trailing_extreme_ticks,
            state.output().trailing_stop_ticks
        ),
        (Some(111), Some(99))
    );
    assert!(!state.output().stop_triggered);
}

#[test]
fn audit_suppression_and_bounded_trace_do_not_change_report_identity() {
    let mut state = state(bbo());
    state.set_audit(false);
    decide(&mut state, 0, 100);
    let report = notice(&state, 0, 1, OrderReportKindV1::Accepted, [0, 0, 10, 0], 1);
    state.on_report(&report).unwrap();
    let before = state.clone();
    state.on_report(&report).unwrap();
    assert_eq!(state, before);
    assert!(state.output().trace.is_empty());
    assert!(!state.output().audit_enabled);
    let mut spec = bbo();
    spec.maximum_actions = 2;
    let mut bounded = self::state(spec);
    for at in 0..100 {
        bounded
            .on_observation(TriggerSourceV1::Last, 100, at)
            .unwrap();
    }
    assert_eq!(
        (bounded.output().trace.len(), bounded.output().trace_dropped),
        (48, 52)
    );
}

#[test]
fn preflight_signed_time_id_ranges_and_unsupported_quote_protection() {
    let mut signed = bbo();
    signed.starts_at = -20;
    signed.submit_at = -10;
    signed.deadline_at = -1;
    let mut signed = state(signed);
    assert_eq!(placed(&decide(&mut signed, -10, 100), 0).order_id, 100);
    assert_eq!(signed.output().known_at, Some(-10));
    for base in [i64::MAX as u64, u64::MAX] {
        let mut invalid = bbo();
        invalid.command_id_base = base;
        assert!(AlgorithmStateV1::new(invalid).is_err());
    }
    let mut invalid = bbo();
    invalid.maximum_actions = 1;
    assert!(AlgorithmStateV1::new(invalid).is_err());
    let mut invalid = bracket(OcoCancelV1::Fill, ProtectionActivationV1::PartialFill);
    invalid.template.demand = OrderDemandV1::Quote {
        count: 100,
        mode: OrderQuoteBudgetModeV1::TradeNotional,
    };
    assert!(AlgorithmStateV1::new(invalid).is_err());
}

#[path = "handoff_tests.rs"]
mod handoff_tests;

#[test]
fn elapsed_age_beyond_signed_range_is_a_stale_reference() {
    let mut policy = state(bbo());
    let action = policy.decide(1, &[row(1, 100, i64::MIN)], 1).unwrap();
    assert!(action.commands.is_empty());
    assert_eq!(
        policy.output().reason,
        Some("REFERENCE_STALE_OR_UNAVAILABLE")
    );
}

#[test]
fn single_clock_reference_cannot_be_selected_before_availability() {
    for at in [4, 5, 6] {
        let mut spec = bbo();
        spec.policy = AlgorithmPolicyV1::Bbo {
            reference: BboReferenceV1 {
                maximum_age_ns: 0,
                ..reference(ReferenceResolveV1::Refresh)
            },
        };
        let mut policy = state(spec);
        let action = policy.decide(at, &[row(1, 100, 5)], 1).unwrap();
        assert_eq!(!action.commands.is_empty(), at == 5);
    }
}

#[test]
fn late_chase_ack_validates_revision_without_rolling_back_the_fill() {
    let mut value = spec(AlgorithmPolicyV1::Chase {
        reference: reference(ReferenceResolveV1::Refresh),
        cadence_ns: 10,
        max_attempts: 3,
        max_distance_ticks: 5,
    });
    value.locus = AlgorithmLocusV1::Client;
    let mut state = state(value);
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 10, 0],
        1,
    );
    decide(&mut state, 10, 102);
    let mut ack = notice(&state, 0, 2, OrderReportKindV1::Amended, [0, 0, 10, 0], 11);
    ack.received_at = 16;
    let mut fill = notice(&state, 0, 3, OrderReportKindV1::Filled, [3, 3, 7, 0], 12);
    fill.revision_id = ack.revision_id;
    state.on_report(&fill).unwrap();
    let before = state.output();
    let mut bad = ack.clone();
    bad.revision_id += 1;
    assert!(state.on_report(&bad).is_err());
    assert_eq!(state.output(), before);
    state.on_report(&ack).unwrap();
    let after = state.output();
    state.on_report(&ack).unwrap();
    assert_eq!(state.output(), after);
    let child = &state.children[0];
    assert_eq!(child.last_report_key, Some((12, 3)));
    assert_eq!((child.filled, child.working), (3, 7));
    assert!(child.pending.is_none());
    assert_eq!(child.place.revision_id, ack.revision_id);
    assert_eq!(after.children[0].accepted_price_ticks, Some(102));
    assert!(decide(&mut state, 20, 102).commands.is_empty());
}

#[test]
fn delayed_cancel_rejection_only_settles_its_own_command() {
    let mut value = slicing(false, None);
    value.locus = AlgorithmLocusV1::Client;
    let mut state = state(value);
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 4, 0],
        1,
    );
    decide(&mut state, 10, 100);
    let mut reject = notice(&state, 0, 2, OrderReportKindV1::Rejected, [0, 0, 4, 0], 11);
    reject.received_at = 17;
    let mut fill = notice(&state, 0, 4, OrderReportKindV1::Filled, [2, 2, 2, 0], 12);
    fill.command_id = 1000;
    state.on_report(&fill).unwrap();
    let mut other = reject.clone();
    other.command_id = 1000;
    other.report_id = 3;
    other.received_at = 16;
    // The accepted place cannot later be rejected. A separate owner
    // cancel may be rejected without clearing the controller's request.
    let before = state.clone();
    assert!(state.on_report(&other).is_err());
    assert_eq!(state, before);
    state.observe_external_cancel(&owner_cancel(902)).unwrap();
    other.command_id = 902;
    state.on_report(&other).unwrap();
    assert!(state.children[0].pending.is_some());
    assert!(state.stopped.is_none());
    state.on_report(&reject).unwrap();
    assert_eq!(state.stopped, Some("KNOWN_CANCEL_REJECTED"));
    let child = &state.children[0];
    assert!(child.pending.is_none());
    assert_eq!((child.filled, child.working), (2, 2));
    assert_eq!(child.last_report_key, Some((12, 4)));
    assert!(decide(&mut state, 20, 100).commands.is_empty());
}

fn reopened_chase(side: i8) -> (AlgorithmStateV1, OrderReportV1, OrderReportV1) {
    let mut value = spec(AlgorithmPolicyV1::Chase {
        reference: reference(ReferenceResolveV1::Refresh),
        cadence_ns: 10,
        max_attempts: 3,
        max_distance_ticks: 5,
    });
    value.locus = AlgorithmLocusV1::Client;
    value.template.side = side;
    value.template.post_only = true;
    let mut state = state(value);
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Accepted,
        [0, 0, 10, 0],
        1,
    );
    report(&mut state, 0, 2, OrderReportKindV1::Filled, [2, 2, 8, 0], 3);
    let mut level = row(side, 100 + i64::from(side) + 1, 9);
    level.epoch = 2;
    state.decide(10, &[level], 1).unwrap();
    let mut ack = notice(&state, 0, 3, OrderReportKindV1::Amended, [2, 2, 8, 0], 11);
    ack.received_at = 16;
    let mut fill = notice(&state, 0, 4, OrderReportKindV1::Filled, [10, 10, 0, 0], 12);
    fill.revision_id = ack.revision_id;
    fill.fill_delta_lots = 8;
    fill.fill_price_ticks = Some(101);
    (state, ack, fill)
}

#[test]
fn reopened_chase_terminal_fill_and_ack_commute() {
    for side in [1, -1] {
        let (mut late, ack, fill) = reopened_chase(side);
        let mut ordered = late.clone();
        let mut early = ack.clone();
        early.received_at = 11;
        ordered.on_report(&early).unwrap();
        ordered.on_report(&fill).unwrap();
        late.on_report(&fill).unwrap();
        assert!(late.output().children[0].terminal);
        assert_eq!(late.output().children, ordered.output().children);
        late.on_report(&ack).unwrap();
        let out = late.output();
        assert_eq!(out.children[0].revision_id, ack.revision_id);
        assert_eq!(
            out.children[0].accepted_price_ticks,
            Some(101 + i64::from(side))
        );
        assert_eq!(out.children, ordered.output().children);
        late.on_report(&ack).unwrap();
        assert_eq!(late.output(), out);
        assert!(decide(&mut late, 20, 103).commands.is_empty());
    }
}

#[test]
fn reopened_chase_terminal_fill_does_not_hide_a_bad_ack() {
    for side in [1, -1] {
        let (mut state, mut ack, fill) = reopened_chase(side);
        state.on_report(&fill).unwrap();
        let before = state.output();
        ack.revision_id += 1;
        assert!(state.on_report(&ack).is_err());
        assert_eq!(state.output(), before);
    }
}

#[test]
fn reopened_chase_old_fill_before_rejection_receipt_keeps_original_limit() {
    for side in [1, -1] {
        let (mut state, mut ack, mut fill) = reopened_chase(side);
        let old = state.output().children[0].clone();
        fill.command_id = state.commands[0].command_id;
        fill.revision_id = old.revision_id;
        fill.fill_price_ticks = old.accepted_price_ticks;
        ack.kind = OrderReportKindV1::Rejected;
        ack.revision_id = old.revision_id;
        state.on_report(&fill).unwrap();
        state.on_report(&ack).unwrap();
        let out = state.output();
        let child = &out.children[0];
        assert!(child.terminal);
        assert_eq!(child.revision_id, old.revision_id);
        assert_eq!(child.accepted_price_ticks, old.accepted_price_ticks);
        assert!(decide(&mut state, 20, 103).commands.is_empty());
    }
}

fn revision_race_second_amend(side: i8) -> (AlgorithmStateV1, OrderReportV1, OrderReportV1) {
    let (mut state, first, _) = reopened_chase(side);
    state.on_report(&first).unwrap();
    assert_eq!(decide(&mut state, 20, 101).commands.len(), 1);
    let second = notice(&state, 0, 4, OrderReportKindV1::Amended, [2, 2, 8, 0], 21);
    assert_ne!(first.revision_id, second.revision_id);
    (state, first, second)
}

#[test]
fn revision_race_wrong_rejection_cannot_release_an_amend() {
    for side in [1, -1] {
        let (mut state, first, mut reply) = revision_race_second_amend(side);
        let before = state.output();
        reply.kind = OrderReportKindV1::Rejected;
        reply.revision_id = 1; // superseded by the first amend
        assert!(state.on_report(&reply).is_err());
        assert_eq!(state.output(), before);
        reply.revision_id = first.revision_id;
        state.on_report(&reply).unwrap();
        assert!(state.children[0].pending.is_none());
        assert_eq!(state.output().children[0].revision_id, first.revision_id);
    }
}

#[test]
fn revision_race_place_ack_cannot_settle_amend() {
    for side in [1, -1] {
        let (mut state, first, mut reply) = revision_race_second_amend(side);
        let before = state.output();
        reply.kind = OrderReportKindV1::Accepted;
        reply.revision_id = first.revision_id;
        assert!(state.on_report(&reply).is_err());
        assert_eq!(state.output(), before);
        assert!(decide(&mut state, 30, 103).commands.is_empty());
    }
}

#[test]
fn revision_race_conflicting_decisions_cannot_mutate_a_later_child_snapshot() {
    for side in [1, -1] {
        let (mut state, first, second) = revision_race_second_amend(side);
        state.on_report(&second).unwrap();
        let before = state.output();
        state.on_report(&first).unwrap();
        assert_eq!(state.output(), before);
        let mut conflict = second.clone();
        conflict.kind = OrderReportKindV1::Rejected;
        conflict.revision_id = first.revision_id;
        conflict.report_id = 5;
        conflict.received_at = 26;
        assert!(state.on_report(&conflict).is_err());
        assert_eq!(state.output(), before);
    }
}

#[test]
fn revision_race_terminal_fill_cannot_use_a_superseded_command_with_new_revision() {
    for side in [1, -1] {
        let (mut state, first, second) = revision_race_second_amend(side);
        let mut fill = notice(&state, 0, 5, OrderReportKindV1::Filled, [10, 10, 0, 0], 22);
        fill.revision_id = second.revision_id;
        fill.command_id = first.command_id;
        fill.fill_delta_lots = 8;
        let before = state.output();
        assert!(state.on_report(&fill).is_err());
        assert_eq!(state.output(), before);
        fill.command_id = second.command_id;
        state.on_report(&fill).unwrap();
        state.on_report(&second).unwrap();
        assert_eq!(state.output().children[0].revision_id, second.revision_id);
    }
}

#[test]
fn revision_race_rejected_amend_cannot_later_fill_or_be_accepted() {
    for side in [1, -1] {
        let (mut state, first, second) = revision_race_second_amend(side);
        let mut rejection = second.clone();
        rejection.kind = OrderReportKindV1::Rejected;
        rejection.revision_id = first.revision_id;
        state.on_report(&rejection).unwrap();
        let before = state.output();
        let mut late = second.clone();
        late.report_id = 5;
        late.received_at = 24;
        assert_eq!(
            state.on_report(&late),
            Err(FinancialErrorV1::DuplicateConflict)
        );
        let mut fill = notice(&state, 0, 6, OrderReportKindV1::Filled, [3, 3, 7, 0], 25);
        fill.fill_delta_lots = 1;
        fill.revision_id = second.revision_id;
        assert_eq!(
            state.on_report(&fill),
            Err(FinancialErrorV1::DuplicateConflict)
        );
        assert_eq!(state.output(), before);
        fill.command_id = first.command_id;
        fill.revision_id = first.revision_id;
        state.on_report(&fill).unwrap();
        assert_eq!(state.children[0].filled, 3);
        assert_eq!(state.children[0].working, 7);
    }
}

#[test]
fn revision_race_reordered_old_fill_cannot_roll_back_accepted_price() {
    for side in [1, -1] {
        let (mut state, first, mut second) = revision_race_second_amend(side);
        let mut old = notice(&state, 0, 5, OrderReportKindV1::Filled, [3, 3, 7, 0], 20);
        old.fill_delta_lots = 1;
        old.command_id = first.command_id;
        old.received_at = 28;
        second.filled_count = 3;
        second.actual_fill_lots = 3;
        second.working_count = 7;
        state.on_report(&second).unwrap();
        let expected = state.output().children;
        state.on_report(&old).unwrap();
        state.on_report(&first).unwrap();
        assert_eq!(state.output().children, expected);
        assert!(matches!(
            decide(&mut state, 30, 103).commands[0].kind,
            OrderCommandKindV1::Cancel { .. }
        ));
        let mut rejected = notice(&state, 0, 6, OrderReportKindV1::Rejected, [3, 3, 7, 0], 31);
        rejected.revision_id = first.revision_id;
        let pending = state.output();
        assert!(state.on_report(&rejected).is_err());
        assert_eq!(state.output(), pending);
        rejected.revision_id = second.revision_id;
        state.on_report(&rejected).unwrap();
        assert_eq!(state.stopped, Some("MAXIMUM_ATTEMPTS"));
        assert!(state.children[0].pending.is_none());
        assert_eq!(state.children[0].commitment(), 7);
    }
}

#[test]
fn revision_race_cancel_ack_must_bind_current_terms() {
    let (mut state, first, second) = revision_race_second_amend(1);
    state.on_report(&second).unwrap();
    decide(&mut state, 30, 103);
    let mut ack = notice(&state, 0, 5, OrderReportKindV1::Canceled, [2, 2, 0, 8], 31);
    let before = state.output();
    ack.revision_id = first.revision_id;
    assert!(state.on_report(&ack).is_err());
    assert_eq!(state.output(), before);
    ack.revision_id = second.revision_id;
    state.on_report(&ack).unwrap();
    assert!(state.children[0].terminal);
    let closed = state.output();
    ack.kind = OrderReportKindV1::Rejected;
    ack.report_id += 1;
    assert_eq!(
        state.on_report(&ack),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(state.output(), closed);
}

#[test]
fn revision_race_delayed_external_cancel_rejection_can_precede_the_latest_amend() {
    let (mut state, first, second) = revision_race_second_amend(1);
    state.on_report(&second).unwrap();
    let mut old = notice(&state, 0, 5, OrderReportKindV1::Rejected, [2, 2, 8, 0], 18);
    old.command_id = 902;
    old.revision_id = first.revision_id;
    old.received_at = 27;
    state
        .observe_external_cancel(&OrderCommandV1 {
            command_id: old.command_id,
            kind: OrderCommandKindV1::Cancel {
                order_id: old.order_id,
            },
        })
        .unwrap();
    let before = state.output().children;
    state.on_report(&old).unwrap();
    assert_eq!(state.output().children, before);
}

fn owner_cancel(id: u64) -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: id,
        kind: OrderCommandKindV1::Cancel { order_id: 100 },
    }
}

#[test]
fn cancel_authority_reserved_ids_include_issued_and_future_requests() {
    for id in [1000, 1001, 1002, 1032] {
        let (mut state, _, _) = reopened_chase(1);
        let before = state.clone();
        assert!(
            state.observe_external_cancel(&owner_cancel(id)).is_err(),
            "{id}"
        );
        assert_eq!(state, before);
    }
}

#[test]
fn cancel_authority_external_ack_overtakes_amend_without_losing_terms() {
    for side in [1, -1] {
        let (mut late, ack, _) = reopened_chase(side);
        let mut ordered = late.clone();
        let mut early = ack.clone();
        early.received_at = 11;
        ordered.on_report(&early).unwrap();
        let mut cancel = notice(
            &ordered,
            0,
            4,
            OrderReportKindV1::Canceled,
            [2, 2, 0, 8],
            13,
        );
        cancel.command_id = 902;
        for state in [&mut ordered, &mut late] {
            state.observe_external_cancel(&owner_cancel(902)).unwrap();
            state.on_report(&cancel).unwrap();
        }
        late.on_report(&ack).unwrap();
        assert_eq!(late.output().children, ordered.output().children);
        assert_eq!(late.children[0].commitment(), 0);
        assert!(decide(&mut late, 20, 101).commands.is_empty());
    }
}

#[test]
fn cancel_authority_unknown_revision_cannot_release_or_resize_a_child() {
    for kind in [OrderReportKindV1::Canceled, OrderReportKindV1::Rejected] {
        let (mut state, ack, _) = reopened_chase(1);
        state.on_report(&ack).unwrap();
        state.observe_external_cancel(&owner_cancel(902)).unwrap();
        let mut receipt = notice(&state, 0, 4, kind, [2, 2, 0, 8], 18);
        receipt.command_id = 902;
        receipt.revision_id = 42;
        let before = state.clone();
        assert!(state.on_report(&receipt).is_err());
        assert_eq!(state, before);
    }
}

#[test]
fn cancel_authority_superseded_revision_cannot_close_the_current_book() {
    let (mut state, ack, _) = reopened_chase(1);
    state.on_report(&ack).unwrap();
    state.observe_external_cancel(&owner_cancel(902)).unwrap();
    let mut cancel = notice(&state, 0, 4, OrderReportKindV1::Canceled, [2, 2, 0, 8], 18);
    cancel.command_id = 902;
    cancel.revision_id = 1;
    let before = state.clone();
    assert!(state.on_report(&cancel).is_err());
    assert_eq!(state, before);
}

#[test]
fn cancel_authority_ack_cannot_leave_working_quantity() {
    let (mut state, ack, _) = reopened_chase(1);
    state.on_report(&ack).unwrap();
    state.observe_external_cancel(&owner_cancel(902)).unwrap();
    let mut cancel = notice(&state, 0, 4, OrderReportKindV1::Canceled, [2, 2, 8, 0], 18);
    cancel.command_id = 902;
    let before = state.clone();
    assert!(state.on_report(&cancel).is_err());
    assert_eq!(state, before);
}

#[test]
fn cancel_authority_rejection_observes_revision_but_does_not_ack_our_amend() {
    let (mut state, ack, _) = reopened_chase(1);
    state.observe_external_cancel(&owner_cancel(902)).unwrap();
    let mut rejected = notice(&state, 0, 4, OrderReportKindV1::Rejected, [2, 2, 8, 0], 13);
    rejected.command_id = 902;
    rejected.revision_id = ack.revision_id;
    state.on_report(&rejected).unwrap();
    assert_eq!(state.children[0].place.revision_id, ack.revision_id);
    assert!(state.children[0].pending.is_some());
    assert_eq!(state.children[0].commitment(), 8);
    state.on_report(&ack).unwrap();
    assert!(state.children[0].pending.is_none());
    assert_eq!(state.children[0].commitment(), 8);
}

fn twap_boundary_pending() -> AlgorithmStateV1 {
    let mut s = state(slicing(false, None));
    decide(&mut s, 0, 100);
    report(&mut s, 0, 1, OrderReportKindV1::Accepted, [0, 0, 4, 0], 1);
    report(&mut s, 0, 2, OrderReportKindV1::Filled, [1, 1, 3, 0], 5);
    decide(&mut s, 10, 100);
    s
}

#[test]
fn twap_boundary_wrong_revision_cannot_free_the_next_slice() {
    let mut s = twap_boundary_pending();
    let mut ack = notice(&s, 0, 3, OrderReportKindV1::Canceled, [1, 1, 0, 3], 11);
    ack.revision_id += 1;
    let before = s.clone();
    assert!(s.on_report(&ack).is_err());
    assert_eq!(s, before);
}

#[test]
fn twap_boundary_cancel_must_not_leave_working_lots() {
    let mut s = twap_boundary_pending();
    let ack = notice(&s, 0, 3, OrderReportKindV1::Canceled, [1, 1, 3, 0], 11);
    let before = s.clone();
    assert!(s.on_report(&ack).is_err());
    assert_eq!(s, before);
}

#[test]
fn twap_boundary_contradictory_cancel_decision_after_replacement() {
    let mut s = twap_boundary_pending();
    let ack = notice(&s, 0, 3, OrderReportKindV1::Canceled, [1, 1, 0, 3], 11);
    s.on_report(&ack).unwrap();
    let next = decide(&mut s, 11, 100);
    assert_eq!(placed(&next, 0).order_id, 101);
    let before = s.clone();
    s.on_report(&ack).unwrap();
    assert_eq!(s, before);
    let mut conflict = ack.clone();
    conflict.kind = OrderReportKindV1::Rejected;
    conflict.report_id += 1;
    assert!(s.on_report(&conflict).is_err());
    assert_eq!(s, before);
}

#[test]
fn twap_boundary_place_ack_cannot_masquerade_as_cancel_response() {
    let mut s = twap_boundary_pending();
    let fake = notice(&s, 0, 3, OrderReportKindV1::Accepted, [1, 1, 3, 0], 11);
    let before = s.clone();
    assert!(s.on_report(&fake).is_err());
    assert_eq!(s, before);
}

#[test]
fn twap_boundary_old_cancel_cannot_close_new_slice_even_with_same_revision() {
    let mut s = twap_boundary_pending();
    let ack = notice(&s, 0, 3, OrderReportKindV1::Canceled, [1, 1, 0, 3], 11);
    s.on_report(&ack).unwrap();
    decide(&mut s, 11, 100);
    report(&mut s, 1, 4, OrderReportKindV1::Accepted, [0, 0, 4, 0], 12);
    let mut forged = ack.clone();
    forged.report_id = 5;
    forged.order_id = 101;
    let before = s.clone();
    assert!(s.on_report(&forged).is_err());
    assert_eq!(s, before);
    s.on_report(&ack).unwrap();
    assert_eq!(s, before);
}

#[test]
fn twap_boundary_full_fill_preempts_cancel_without_new_budget() {
    let mut s = twap_boundary_pending();
    let mut fill = notice(&s, 0, 3, OrderReportKindV1::Filled, [4, 4, 0, 0], 11);
    fill.command_id = 1000;
    s.on_report(&fill).unwrap();
    let mut ack = notice(&s, 0, 4, OrderReportKindV1::Canceled, [4, 4, 0, 0], 12);
    let next = decide(&mut s, 11, 100);
    assert_eq!(placed(&next, 0).order_id, 101);
    s.on_report(&ack).unwrap();
    s.on_report(&fill).unwrap();
    assert_eq!(s.output().filled_count, 4);
    assert_eq!(s.output().pending_count, 4);
    assert_eq!(s.output().unreleased_count, 2);
    let before = s.clone();
    ack.revision_id += 1;
    assert!(s.on_report(&ack).is_err());
    assert_eq!(s, before);
}

#[test]
fn twap_boundary_late_snapshot_must_not_rewrite_a_closed_slice() {
    let mut s = twap_boundary_pending();
    let mut ack = notice(&s, 0, 3, OrderReportKindV1::Canceled, [1, 1, 0, 3], 11);
    s.on_report(&ack).unwrap();
    decide(&mut s, 11, 100);
    let before = s.clone();
    ack.report_id += 1;
    ack.filled_count += 1;
    ack.actual_fill_lots += 1;
    ack.terminal_unfilled_count -= 1;
    assert!(s.on_report(&ack).is_err());
    assert_eq!(s, before);
    // A real correction under the original terms is a distinct event.
    ack.kind = OrderReportKindV1::Corrected;
    ack.command_id = 1000;
    s.on_report(&ack).unwrap();
    assert_eq!(s.output().filled_count, 2);
    assert_eq!(s.output().unreleased_count, 4);
}

fn slice_correction_state() -> AlgorithmStateV1 {
    let mut s = twap_boundary_pending();
    report(&mut s, 0, 3, OrderReportKindV1::Canceled, [1, 1, 0, 3], 11);
    decide(&mut s, 11, 100);
    report(&mut s, 1, 4, OrderReportKindV1::Accepted, [0, 0, 4, 0], 12);
    report(&mut s, 1, 5, OrderReportKindV1::Filled, [2, 2, 2, 0], 13);
    s
}

#[test]
fn slice_correction_cannot_use_cancel_as_execution_authority() {
    for kind in [OrderReportKindV1::Corrected, OrderReportKindV1::Reconciled] {
        let mut s = slice_correction_state();
        s.observe_external_cancel(&owner_cancel(902)).unwrap();
        for id in [1001, 902, 1002] {
            let mut row = notice(&s, 0, 6, kind, [2, 2, 0, 2], 14);
            row.command_id = id;
            let before = s.clone();
            assert!(s.on_report(&row).is_err(), "{kind:?} {id}");
            assert_eq!(s, before);
        }
    }
}

#[test]
fn slice_correction_cannot_reopen_closed_leaves() {
    for kind in [OrderReportKindV1::Corrected, OrderReportKindV1::Reconciled] {
        let mut s = slice_correction_state();
        let mut row = notice(&s, 0, 6, kind, [2, 2, 2, 0], 14);
        row.command_id = 1000;
        let before = s.clone();
        assert!(s.on_report(&row).is_err());
        assert_eq!(s, before);
    }
}

#[test]
fn slice_correction_cannot_shrink_accepted_quantity() {
    for kind in [OrderReportKindV1::Corrected, OrderReportKindV1::Reconciled] {
        let mut s = slice_correction_state();
        let mut row = notice(&s, 1, 6, kind, [2, 2, 0, 0], 14);
        row.accepted_count = 2;
        let before = s.clone();
        assert!(s.on_report(&row).is_err());
        assert_eq!(s, before);
    }
}

fn slice_correction_after_cancel(target: i64, next_fill: i64) -> AlgorithmStateV1 {
    let mut value = slicing(false, None);
    value.template.demand = OrderDemandV1::Lots(target);
    value.locus = AlgorithmLocusV1::Client;
    let mut s = state(value);
    decide(&mut s, 0, 100);
    report(&mut s, 0, 1, OrderReportKindV1::Accepted, [0, 0, 4, 0], 1);
    report(&mut s, 0, 2, OrderReportKindV1::Filled, [1, 1, 3, 0], 5);
    decide(&mut s, 10, 100);
    report(&mut s, 0, 3, OrderReportKindV1::Canceled, [1, 1, 0, 3], 11);
    decide(&mut s, 11, 100);
    report(&mut s, 1, 4, OrderReportKindV1::Accepted, [0, 0, 4, 0], 12);
    if next_fill > 0 {
        report(
            &mut s,
            1,
            5,
            OrderReportKindV1::Filled,
            [next_fill, next_fill, 4 - next_fill, 0],
            13,
        );
    }
    s
}

#[test]
fn slice_correction_overrun_cancels_only_live_successor_once() {
    for kind in [OrderReportKindV1::Corrected, OrderReportKindV1::Reconciled] {
        for next in [0, 1, 3, 4] {
            for revised in 0..=4 {
                let mut s = slice_correction_after_cancel(6, next);
                let mut row = notice(&s, 0, 6, kind, [revised, revised, 0, 4 - revised], 14);
                row.command_id = 1000;
                row.received_at = 16;
                s.on_report(&row).unwrap();
                let before = s.clone();
                s.on_report(&row).unwrap();
                assert_eq!(s, before);
                let over = revised + 4 > 6;
                let d = decide(&mut s, 16, 100);
                assert_eq!(s.output().filled_count, revised + next);
                assert_eq!(s.output().reason == Some("KNOWN_TARGET_OVERRUN"), over);
                if over && next < 4 {
                    assert_eq!(d.commands.len(), 1);
                    assert_eq!(
                        d.commands[0].kind,
                        OrderCommandKindV1::Cancel { order_id: 101 }
                    );
                    assert_eq!(s.output().pending_count, 4 - next);
                    assert!(decide(&mut s, 17, 100).commands.is_empty());
                    report(
                        &mut s,
                        1,
                        7,
                        OrderReportKindV1::Canceled,
                        [next, next, 0, 4 - next],
                        18,
                    );
                    assert_eq!(s.output().pending_count, 0);
                    assert_eq!(s.output().filled_count, revised + next);
                    assert!(decide(&mut s, 20, 100).commands.is_empty());
                } else {
                    assert!(d.commands.is_empty());
                    assert_eq!(s.output().working_count, 4 - next);
                    if !over && next == 4 && revised < 2 {
                        assert_eq!(
                            placed(&decide(&mut s, 20, 100), 0).demand,
                            OrderDemandV1::Lots(2 - revised)
                        );
                    }
                }
            }
        }
    }
}

#[test]
fn slice_correction_catchup_is_ordered_by_publication() {
    let mut s = slice_correction_after_cancel(6, 2);
    let mut later = notice(&s, 0, 7, OrderReportKindV1::Corrected, [0, 0, 0, 4], 15);
    later.command_id = 1000;
    let mut older = notice(&s, 0, 6, OrderReportKindV1::Reconciled, [3, 3, 1, 0], 9);
    older.command_id = 1000;
    older.received_at = 17;
    s.on_report(&later).unwrap();
    let current = s.output().children;
    s.on_report(&older).unwrap();
    assert_eq!(s.output().children, current);
    assert_eq!(s.output().unreleased_count, 2);
    assert!(decide(&mut s, 17, 100).commands.is_empty());
    older.filled_count = 0;
    let before = s.clone();
    assert_eq!(
        s.on_report(&older),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(s, before);
}

#[test]
fn slice_correction_rejected_placement_has_no_execution_to_revise() {
    let mut s = state(slicing(false, None));
    decide(&mut s, 0, 100);
    let mut rejected = notice(&s, 0, 1, OrderReportKindV1::Rejected, [0, 0, 0, 4], 1);
    rejected.accepted_count = 0;
    s.on_report(&rejected).unwrap();
    let before = s.clone();
    for kind in [OrderReportKindV1::Corrected, OrderReportKindV1::Reconciled] {
        let row = notice(&s, 0, 2, kind, [2, 2, 0, 2], 2);
        assert!(s.on_report(&row).is_err());
        assert_eq!(s, before);
    }
}

#[test]
fn inverted_correction_must_prove_terms_before_ack() {
    for side in [1, -1] {
        for kind in [OrderReportKindV1::Corrected, OrderReportKindV1::Reconciled] {
            let (mut state, ack, mut fill) = reopened_chase(side);
            let mut update = fill.clone();
            update.kind = kind;
            update.report_id = 5;
            update.available_at = 13;
            update.received_at = 14;
            update.fill_delta_lots = 0;
            fill.received_at = 15;
            state.on_report(&update).unwrap();
            assert_eq!(state.output().children[0].revision_id, ack.revision_id);
            assert_eq!(
                state.output().children[0].accepted_price_ticks,
                Some(101 + i64::from(side))
            );
            let closed = state.output().children;
            state.on_report(&fill).unwrap();
            state.on_report(&ack).unwrap();
            assert_eq!(state.output().children, closed);
        }
    }
}

#[test]
fn inverted_correction_cannot_cross_chase_revisions() {
    for kind in [OrderReportKindV1::Corrected, OrderReportKindV1::Reconciled] {
        let (mut s, first, second) = revision_race_second_amend(1);
        s.on_report(&second).unwrap();
        s.observe_external_cancel(&owner_cancel(902)).unwrap();
        for (command, revision) in [
            (first.command_id, second.revision_id),
            (second.command_id, first.revision_id),
            (902, second.revision_id),
        ] {
            let mut bad = notice(&s, 0, 5, kind, [3, 3, 7, 0], 22);
            bad.command_id = command;
            bad.revision_id = revision;
            let before = s.clone();
            assert!(s.on_report(&bad).is_err(), "{kind:?} {command} {revision}");
            assert_eq!(s, before);
        }
    }
}

#[test]
fn inverted_correction_cannot_use_rejected_amendment() {
    let (mut s, mut denied, mut update) = reopened_chase(1);
    denied.kind = OrderReportKindV1::Rejected;
    denied.revision_id = s.children[0].place.revision_id;
    s.on_report(&denied).unwrap();
    update.report_id = 5;
    update.kind = OrderReportKindV1::Corrected;
    update.received_at = 17;
    let before = s.clone();
    assert!(s.on_report(&update).is_err());
    assert_eq!(s, before);
}

#[test]
fn inverted_correction_cannot_reopen_or_resize_closed_chase() {
    for counts in [[2, 2, 8, 0], [2, 2, 0, 1]] {
        let (mut s, ack, fill) = reopened_chase(1);
        s.on_report(&fill).unwrap();
        s.on_report(&ack).unwrap();
        let mut bad = notice(&s, 0, 5, OrderReportKindV1::Corrected, counts, 17);
        bad.accepted_count = counts[0] + counts[2] + counts[3];
        let before = s.clone();
        assert!(s.on_report(&bad).is_err());
        assert_eq!(s, before);
    }
}

#[test]
fn inverted_correction_partial_before_amend_ack_keeps_pending_and_deduplicates() {
    for side in [1, -1] {
        let (mut s, ack, mut fill) = reopened_chase(side);
        fill.filled_count = 5;
        fill.actual_fill_lots = 5;
        fill.working_count = 5;
        fill.fill_delta_lots = 3;
        fill.received_at = 15;
        let mut change = fill.clone();
        change.report_id = 5;
        change.kind = OrderReportKindV1::Corrected;
        change.filled_count = 3;
        change.actual_fill_lots = 3;
        change.working_count = 7;
        change.fill_delta_lots = -2;
        change.available_at = 13;
        change.received_at = 14;
        s.on_report(&change).unwrap();
        assert!(s.children[0].pending.is_some());
        assert_eq!(s.output().children[0].revision_id, ack.revision_id);
        let before = s.clone();
        s.on_report(&change).unwrap();
        assert_eq!(s, before);
        change.fill_price_ticks = Some(99);
        assert_eq!(
            s.on_report(&change),
            Err(FinancialErrorV1::DuplicateConflict)
        );
        assert_eq!(s, before);
        s.on_report(&fill).unwrap();
        assert!(s.children[0].pending.is_some());
        s.on_report(&ack).unwrap();
        assert!(s.children[0].pending.is_none());
        assert_eq!((s.children[0].filled, s.children[0].working), (3, 7));
        assert_eq!(
            s.output().children[0].accepted_price_ticks,
            Some(101 + i64::from(side))
        );
    }
}

#[test]
fn inverted_correction_of_prior_execution_preserves_live_chase_limit() {
    for side in [1, -1] {
        let (mut s, first, second) = revision_race_second_amend(side);
        s.on_report(&second).unwrap();
        let live_price = s.output().children[0].accepted_price_ticks;
        let mut update = notice(&s, 0, 5, OrderReportKindV1::Corrected, [1, 1, 9, 0], 22);
        update.economic_at = 3;
        update.received_at = 24;
        update.command_id = 1000;
        update.revision_id = 1;
        update.fill_delta_lots = -1;
        update.fill_price_ticks = Some(100);
        s.on_report(&update).unwrap();
        assert_ne!(first.revision_id, second.revision_id);
        assert_eq!(s.output().children[0].revision_id, second.revision_id);
        assert_eq!(s.output().children[0].accepted_price_ticks, live_price);
        assert_eq!((s.children[0].filled, s.children[0].working), (1, 9));
    }
}

#[test]
fn a_static_refusal_closes_task_on_the_wake_of_its_receipt() {
    for (reason, remainder) in [
        ("QUANTITY_MINIMUM", "MINIMUM_CHILD_REMAINDER"),
        ("NOTIONAL_MINIMUM", "MINIMUM_CHILD_REMAINDER"),
        ("QUANTITY_MAXIMUM", "REFUSED_CHILD_REMAINDER"),
        ("PRICE_BAND", "REFUSED_CHILD_REMAINDER"),
        ("UNBOUNDED_ORDER_PRICE", "REFUSED_CHILD_REMAINDER"),
        ("NO_TRADABLE_PRICE_IN_BAND", "REFUSED_CHILD_REMAINDER"),
        (
            "INVERSE_REQUIRES_VENUE_FIXED_LOT_IMMEDIATE",
            "REFUSED_CHILD_REMAINDER",
        ),
        ("PROTECTED_LOTS_CLOSED", "PROTECTED_LOTS_CLOSED"),
    ] {
        let mut state = state(bracket_expiring_at(None));
        decide(&mut state, 0, 100);
        report(
            &mut state,
            0,
            1,
            OrderReportKindV1::Filled,
            [10, 10, 0, 0],
            1,
        );
        state.on_observation(TriggerSourceV1::Last, 90, 2).unwrap();
        decide(&mut state, 2, 100);
        let mut rejected = notice(&state, 1, 2, OrderReportKindV1::Rejected, [0, 0, 0, 10], 3);
        rejected.accepted_count = 0;
        rejected.reason = Some(reason);
        state.on_report(&rejected).unwrap();
        assert_eq!(state.output().reason, None);
        assert!(decide(&mut state, 3, 100).commands.is_empty());
        let out = state.output();
        assert_eq!(out.reason, Some(remainder));
        assert_eq!(out.status, AlgorithmStatusV1::Incomplete);
        assert_eq!((out.open_protection_lots, out.exit_committed_lots), (10, 0));
        state.on_report(&rejected).unwrap();
        assert_eq!(out, state.output());
        assert!(decide(&mut state, 3, 100).commands.is_empty());
    }
}

#[test]
fn lots_bought_later_in_the_refusal_nanosecond_are_a_new_right() {
    for bought_after in [false, true] {
        let mut state = state(bracket(
            OcoCancelV1::Fill,
            ProtectionActivationV1::PartialFill,
        ));
        decide(&mut state, 0, 100);
        let kind = OrderReportKindV1::Filled;
        report(&mut state, 0, 1, kind, [4, 4, 6, 0], 1);
        state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
        assert_eq!(
            placed(&decide(&mut state, 2, 100), 0).demand,
            OrderDemandV1::Lots(4)
        );
        let mut rejected = notice(&state, 1, 5, OrderReportKindV1::Rejected, [0, 0, 0, 4], 3);
        rejected.accepted_count = 0;
        rejected.reason = Some("PROTECTED_LOTS_CLOSED");
        state.on_report(&rejected).unwrap();
        let id = if bought_after { 6 } else { 4 };
        let mut fill = notice(&state, 0, id, kind, [8, 8, 2, 0], 3);
        fill.fill_delta_lots = 4;
        state.on_report(&fill).unwrap();
        let sent = decide(&mut state, 3, 100).commands.len();
        assert_eq!(sent, usize::from(bought_after));
    }
}

#[test]
fn minimum_refusal_does_not_block_next_target_or_stop() {
    let mut state = state(bracket_expiring_at(None));
    decide(&mut state, 0, 100);
    report(
        &mut state,
        0,
        1,
        OrderReportKindV1::Filled,
        [10, 10, 0, 0],
        1,
    );
    state.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    let tp = decide(&mut state, 2, 100);
    assert_eq!(placed(&tp, 0).demand, OrderDemandV1::Lots(4));
    let mut rejected = notice(&state, 1, 2, OrderReportKindV1::Rejected, [0, 0, 0, 4], 3);
    rejected.accepted_count = 0;
    rejected.reason = Some("QUANTITY_MINIMUM");
    state.on_report(&rejected).unwrap();
    assert!(decide(&mut state, 3, 100).commands.is_empty());
    state.on_observation(TriggerSourceV1::Last, 120, 4).unwrap();
    let next = decide(&mut state, 4, 100);
    assert_eq!(next.commands.len(), 1);
    assert_eq!(placed(&next, 0).demand, OrderDemandV1::Lots(6));
    assert_eq!(
        placed(&next, 0).style,
        OrderStyleV1::Limit { price_ticks: 119 }
    );
}
