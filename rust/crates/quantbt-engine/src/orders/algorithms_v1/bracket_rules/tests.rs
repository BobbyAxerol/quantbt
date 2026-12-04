//! Composition with the existing command/commitment owner, no financial account.
use super::*;
use crate::orders::algorithms_v1::*;
use crate::orders::execution_v1::*;
use quantbt_domain::{
    contingent_contract::{LevelSpecV1, QuantitySpecV1},
    ids::AccountId,
    quantity_contract::RoundingMode,
};

fn state(side: i8, activation: ProtectionActivationV1) -> AlgorithmStateV1 {
    let policy = FillBracketSpecV1 {
        activation,
        anchor: FillBracketAnchorV1::ActivationVwap,
        oco: OcoCancelV1::Fill,
        source: TriggerSourceV1::Last,
        stop: LevelSpecV1::DistanceTicks(10),
        stop_limit: None,
        stop_rounding: RoundingMode::Floor,
        stop_expires_at: Some(30),
        take_profits: (1..=4)
            .map(|i| FillProfitTargetV1 {
                trigger: LevelSpecV1::DistanceTicks(i * 10),
                limit: LevelSpecV1::DistanceTicks(i * 10),
                quantity: QuantitySpecV1::Share {
                    numerator: 1,
                    denominator: 5,
                },
                rounding: RoundingMode::Floor,
            })
            .collect(),
    };
    let mut state = AlgorithmStateV1::new(AlgorithmSpecV1 {
        policy_id: 7,
        profile_revision: 1,
        locus: AlgorithmLocusV1::Native,
        starts_at: 0,
        submit_at: 0,
        deadline_at: 100,
        maximum_actions: 32,
        command_id_base: 1000,
        template: OrderPlaceV1 {
            order_id: 100,
            task_id: 9,
            revision_id: 1,
            account: AccountId(0),
            symbol: 2,
            side,
            style: OrderStyleV1::Market,
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(10),
            reduce_only: false,
            post_only: false,
        },
        policy: AlgorithmPolicyV1::FillBracket { spec: policy },
    })
    .unwrap();
    state.initialize_submit_latency(0).unwrap();
    state.decide(0, &[], 1).unwrap();
    state
}

fn notice(
    state: &AlgorithmStateV1,
    child: usize,
    id: u64,
    [filled, working, terminal, delta]: [i64; 4],
    price: Option<i64>,
    at: i64,
    kind: OrderReportKindV1,
) -> OrderReportV1 {
    let child = &state.children[child];
    let command = state
        .commands
        .iter()
        .rev()
        .find(|row| match &row.kind {
            OrderCommandKindV1::Place(place) => place.order_id == child.place.order_id,
            OrderCommandKindV1::Amend { order_id, .. }
            | OrderCommandKindV1::Cancel { order_id } => *order_id == child.place.order_id,
        })
        .unwrap();
    OrderReportV1 {
        report_id: id,
        order_id: child.place.order_id,
        task_id: Some(9),
        command_id: command.command_id,
        revision_id: child.place.revision_id,
        kind,
        economic_at: at,
        available_at: at,
        received_at: at,
        symbol: Some(2),
        account: Some(AccountId(0)),
        side: Some(child.place.side),
        accepted_count: match child.place.demand {
            OrderDemandV1::Lots(lots) => lots,
            _ => panic!("lot fixture"),
        },
        filled_count: filled,
        working_count: working,
        terminal_unfilled_count: terminal,
        actual_fill_lots: filled,
        fill_delta_lots: delta,
        execution_detail_watermark: (delta > 0).then_some(id),
        fill_price_ticks: price,
        liquidity_role: None,
        fees: Vec::new(),
        reason: None,
    }
}

#[test]
fn modeled_bracket_uses_only_a_later_visit_even_at_the_same_price_and_close() {
    let mut bracket = state(1, ProtectionActivationV1::FullFill);
    let close = 10;
    bracket
        .on_observation(TriggerSourceV1::Last, 105, close)
        .unwrap();
    bracket.on_modeled_path_price(105, close).unwrap();
    let partial = notice(
        &bracket,
        0,
        1,
        [5, 5, 0, 5],
        Some(95),
        close,
        OrderReportKindV1::Filled,
    );
    bracket.on_modeled_path_report(&partial).unwrap();
    assert!(!bracket.output().protection_activated);
    assert!(
        bracket
            .modeled_path_trigger_levels(close)
            .unwrap()
            .is_empty()
    );
    assert!(bracket.decide(close, &[], 1).unwrap().commands.is_empty());

    let complete = notice(
        &bracket,
        0,
        2,
        [10, 0, 0, 5],
        Some(95),
        close,
        OrderReportKindV1::Filled,
    );
    bracket.on_modeled_path_report(&complete).unwrap();
    assert!(bracket.output().protection_activated);
    assert!(!bracket.output().profit_triggered[0]);
    assert!(bracket.decide(close, &[], 1).unwrap().commands.is_empty());
    let first_target = AlgorithmChildRoleV1::TakeProfit { target: 0 };
    let levels = bracket.modeled_path_trigger_levels(close).unwrap();
    assert!(levels.contains(&(AlgorithmChildRoleV1::Stop, 85)));
    assert!(levels.contains(&(first_target, 105)));

    bracket.on_modeled_path_price(105, close).unwrap();
    assert!(bracket.output().profit_triggered[0]);
    assert!(
        !bracket
            .modeled_path_trigger_levels(close)
            .unwrap()
            .contains(&(first_target, 105))
    );
    let decision = bracket.decide(close, &[], 1).unwrap();
    let [command] = decision.commands.as_slice() else {
        panic!("expected one eligible reduce-only child");
    };
    let OrderCommandKindV1::Place(place) = &command.kind else {
        panic!("expected protective place");
    };
    assert_eq!(place.side, -1);
    assert!(place.reduce_only);
    assert_eq!(place.demand, OrderDemandV1::Lots(2));
    assert_eq!(place.style, OrderStyleV1::Limit { price_ticks: 105 });
}

fn fill(
    state: &mut AlgorithmStateV1,
    child: usize,
    id: u64,
    [filled, working, delta]: [i64; 3],
    price: i64,
    at: i64,
) {
    let report = notice(
        state,
        child,
        id,
        [filled, working, 0, delta],
        Some(price),
        at,
        OrderReportKindV1::Filled,
    );
    state.on_report(&report).unwrap();
}

fn place(decision: &AlgorithmDecisionV1, index: usize) -> &OrderPlaceV1 {
    match &decision.commands[index].kind {
        OrderCommandKindV1::Place(place) => place,
        _ => panic!("expected place"),
    }
}

#[test]
fn first_and_full_activation_use_actual_prefix_and_frozen_cumulative_quota_basis() {
    for side in [-1, 1] {
        let mut first = state(side, ProtectionActivationV1::PartialFill);
        let mut full = state(side, ProtectionActivationV1::FullFill);
        for value in [&mut first, &mut full] {
            fill(value, 0, 1, [4, 6, 4], 100, 1);
        }
        assert!(first.output().protection_activated);
        assert!(!full.output().protection_activated);
        let earlier = first.output().fill_bracket.unwrap();
        assert_eq!(earlier.activation_lots, 4);
        assert_eq!(earlier.runner_lots, Some(4));
        assert!(
            earlier
                .resolved
                .as_ref()
                .unwrap()
                .take_profits
                .iter()
                .all(|t| t.lots == 0)
        );
        for value in [&mut first, &mut full] {
            fill(value, 0, 2, [10, 0, 6], 110, 2);
        }
        let fixed = first.output().fill_bracket.unwrap();
        let weighted = full.output().fill_bracket.unwrap();
        assert_eq!((fixed.activation_lots, fixed.quota_basis_lots), (4, 10));
        assert_eq!(
            (weighted.activation_lots, weighted.quota_basis_lots),
            (10, 10)
        );
        assert_eq!(
            fixed.resolved.unwrap().stop_ticks,
            100 - i64::from(side) * 10
        );
        assert_eq!(
            weighted.resolved.unwrap().stop_ticks,
            106 - i64::from(side) * 10
        );
        assert_eq!(fixed.runner_lots, Some(2));
        assert_eq!(earlier.quota_basis_lots, 4);
    }
}

#[test]
fn late_parent_fill_extends_only_unfilled_target_quota_and_preserves_prior_commands() {
    let mut value = state(1, ProtectionActivationV1::PartialFill);
    fill(&mut value, 0, 1, [6, 4, 6], 100, 1);
    value.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    let first = value.decide(2, &[], 1).unwrap();
    assert_eq!(place(&first, 0).demand, OrderDemandV1::Lots(1));
    fill(&mut value, 1, 2, [1, 0, 1], 110, 3);
    let prior = value.commands.clone();
    fill(&mut value, 0, 3, [10, 0, 4], 110, 4);
    let next = value.decide(4, &[], 1).unwrap();
    assert_eq!(place(&next, 0).demand, OrderDemandV1::Lots(1));
    assert_eq!(value.commands[..prior.len()], prior);
    let out = value.output();
    assert_eq!(out.exit_fill_lots, 1);
    assert_eq!(out.exit_committed_lots, 1);
    assert_eq!(
        out.fill_bracket.unwrap().resolved.unwrap().take_profits[0].lots,
        2
    );
}

#[test]
fn pending_target_is_not_released_to_stop_or_reissued_as_full_new_quota() {
    let mut value = state(1, ProtectionActivationV1::PartialFill);
    fill(&mut value, 0, 1, [6, 4, 6], 100, 1);
    value.on_observation(TriggerSourceV1::Last, 110, 2).unwrap();
    value.decide(2, &[], 1).unwrap();
    assert!(value.decide(3, &[], 1).unwrap().commands.is_empty());
    fill(&mut value, 0, 2, [10, 0, 4], 110, 4);
    let more = value.decide(4, &[], 1).unwrap();
    assert_eq!(place(&more, 0).demand, OrderDemandV1::Lots(1));
    value.on_observation(TriggerSourceV1::Last, 90, 5).unwrap();
    let stop = value.decide(5, &[], 1).unwrap();
    assert_eq!(place(&stop, 0).demand, OrderDemandV1::Lots(8));
    assert_eq!(
        place(&stop, 0).tif,
        OrderTimeInForceV1::Gtd { expires_at: 30 }
    );
    let out = value.output();
    assert_eq!(out.exit_committed_lots, 10);
    assert_eq!(out.pending_protection_lots, 2);
    assert!(
        out.children
            .iter()
            .filter(|c| matches!(c.role, AlgorithmChildRoleV1::TakeProfit { .. }))
            .all(|c| c.cancel_cause.is_none())
    );
}

#[test]
fn terminal_partial_activation_and_late_fill_do_not_become_strict_full_or_reprice() {
    let mut terminal = state(1, ProtectionActivationV1::ParentTerminalWithFill);
    let mut full = state(1, ProtectionActivationV1::FullFill);
    for value in [&mut terminal, &mut full] {
        fill(value, 0, 1, [4, 6, 4], 100, 1);
        let report = notice(
            value,
            0,
            2,
            [4, 0, 6, 0],
            None,
            2,
            OrderReportKindV1::Canceled,
        );
        value.on_report(&report).unwrap();
    }
    assert!(terminal.output().protection_activated);
    assert!(!full.output().protection_activated);
    let frozen = terminal.output().fill_bracket.unwrap();
    let late = notice(
        &terminal,
        0,
        3,
        [7, 0, 3, 3],
        Some(110),
        3,
        OrderReportKindV1::Filled,
    );
    terminal.on_report(&late).unwrap();
    let later = terminal.output().fill_bracket.unwrap();
    assert_eq!((later.activation_lots, later.quota_basis_lots), (4, 7));
    assert_eq!(
        later.resolved.as_ref().unwrap().stop_ticks,
        frozen.resolved.as_ref().unwrap().stop_ticks
    );
    assert!(
        later
            .resolved
            .unwrap()
            .take_profits
            .iter()
            .all(|t| t.lots == 1)
    );
    assert_eq!(later.runner_lots, Some(3));
}

#[test]
fn missing_detail_price_never_activates_from_requested_price_and_retry_conflict_is_atomic() {
    let mut value = state(1, ProtectionActivationV1::PartialFill);
    let mut report = notice(
        &value,
        0,
        1,
        [4, 6, 0, 4],
        None,
        1,
        OrderReportKindV1::Filled,
    );
    value.on_report(&report).unwrap();
    let before = value.clone();
    assert!(!before.output().protection_activated);
    assert!(before.output().fill_bracket.unwrap().waiting_for_details);
    report.fill_price_ticks = Some(100);
    assert!(value.on_report(&report).is_err());
    assert_eq!(value, before);
}

#[test]
fn incompatible_later_grid_rejects_without_changing_frozen_state_or_commands() {
    let mut value = state(1, ProtectionActivationV1::PartialFill);
    fill(&mut value, 0, 1, [4, 6, 4], 100, 1);
    let before = value.clone();
    assert!(value.decide(2, &[], 5).is_err());
    assert_eq!(value, before);
}
