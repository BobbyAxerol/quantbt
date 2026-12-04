//! Authored source-only witnesses: NOT_RUN in the source admission lane.

use super::*;
use LevelSpecV1::{AbsoluteTicks, DistanceTicks, Fraction};
use ProtectionActivationV1::{FullFill, ParentTerminalWithFill, PartialFill};
use RoundingMode::{Exact, Floor, HalfEven};

fn share(numerator: i64, denominator: i64) -> QuantitySpecV1 {
    QuantitySpecV1::Share {
        numerator,
        denominator,
    }
}

fn spec(activation: ProtectionActivationV1, anchor: FillBracketAnchorV1) -> FillBracketSpecV1 {
    FillBracketSpecV1 {
        activation,
        anchor,
        oco: OcoCancelV1::Fill,
        source: TriggerSourceV1::Last,
        stop: DistanceTicks(10),
        stop_limit: Some(DistanceTicks(11)),
        stop_rounding: Exact,
        stop_expires_at: Some(99),
        take_profits: vec![FillProfitTargetV1 {
            trigger: DistanceTicks(20),
            limit: DistanceTicks(21),
            quantity: share(1, 2),
            rounding: Exact,
        }],
    }
}

fn four_targets(
    activation: ProtectionActivationV1,
    anchor: FillBracketAnchorV1,
) -> FillBracketSpecV1 {
    let mut value = spec(activation, anchor);
    value.take_profits = (1..=4)
        .map(|index| FillProfitTargetV1 {
            trigger: DistanceTicks(index * 10),
            limit: DistanceTicks(index * 10),
            quantity: share(1, 5),
            rounding: Exact,
        })
        .collect();
    value
}

fn state(spec: FillBracketSpecV1, side: i8, requested: i64) -> FillBracketStateV1 {
    let mut value = FillBracketStateV1::new(spec, side, requested).unwrap();
    value.bind_grid(1).unwrap();
    value
}

fn detail(id: u64, delta: i64, cumulative: i64, price: i64, side: i8, at: i64) -> OrderReportV1 {
    let accepted = cumulative.max(10);
    OrderReportV1 {
        report_id: id,
        order_id: 11,
        task_id: Some(7),
        command_id: 31,
        revision_id: 0,
        kind: OrderReportKindV1::Filled,
        economic_at: at,
        available_at: at,
        received_at: at,
        symbol: Some(2),
        account: Some(AccountId(0)),
        side: Some(side),
        accepted_count: accepted,
        filled_count: cumulative,
        working_count: accepted - cumulative,
        terminal_unfilled_count: 0,
        actual_fill_lots: cumulative,
        fill_delta_lots: delta,
        execution_detail_watermark: Some(id),
        fill_price_ticks: Some(price),
        liquidity_role: None,
        fees: Vec::new(),
        reason: None,
    }
}

fn snapshot(id: u64, cumulative: i64, side: i8, at: i64) -> OrderReportV1 {
    let mut value = detail(id, 0, cumulative, 100, side, at);
    value.kind = OrderReportKindV1::Accepted;
    value.fill_price_ticks = None;
    value.execution_detail_watermark = None;
    value
}

fn apply(
    state: &mut FillBracketStateV1,
    report: &OrderReportV1,
    actual: i64,
    full: bool,
    terminal: bool,
    at: i64,
) {
    state.observe_entry_report(report).unwrap();
    state.reconcile(actual, full, terminal, at).unwrap();
}

fn lots(output: &FillBracketOutputV1) -> Vec<i64> {
    output
        .resolved
        .as_ref()
        .unwrap()
        .take_profits
        .iter()
        .map(|target| target.lots)
        .collect()
}

#[test]
fn four_at_100_six_at_110_first_100_versus_full_vwap_106_long_and_short() {
    for side in [1, -1] {
        for anchor in [
            FillBracketAnchorV1::FirstFill,
            FillBracketAnchorV1::ActivationVwap,
        ] {
            for activation in [PartialFill, FullFill, ParentTerminalWithFill] {
                let mut value = state(spec(activation, anchor), side, 10);
                apply(
                    &mut value,
                    &detail(1, 4, 4, 100, side, 1),
                    4,
                    false,
                    false,
                    1,
                );
                assert_eq!(value.resolved().is_some(), activation == PartialFill);
                apply(
                    &mut value,
                    &detail(2, 6, 10, 110, side, 2),
                    10,
                    true,
                    true,
                    2,
                );
                let output = value.output();
                let vwap =
                    anchor == FillBracketAnchorV1::ActivationVwap && activation != PartialFill;
                let (numerator, denominator, price) = if vwap {
                    (1060, 10, 106)
                } else if anchor == FillBracketAnchorV1::ActivationVwap {
                    (400, 4, 100)
                } else {
                    (100, 1, 100)
                };
                assert_eq!(output.anchor_numerator, Some(numerator));
                assert_eq!(output.anchor_denominator, Some(denominator));
                let expected = if side == 1 {
                    (price - 10, price - 11, price + 20, price + 21)
                } else {
                    (price + 10, price + 11, price - 20, price - 21)
                };
                let resolved = output.resolved.as_ref().unwrap();
                assert_eq!(resolved.stop_ticks, expected.0);
                assert_eq!(resolved.stop_limit_ticks, Some(expected.1));
                assert_eq!(
                    resolved.take_profits,
                    vec![ProfitTargetV1 {
                        trigger_ticks: expected.2,
                        limit_ticks: expected.3,
                        lots: 5,
                    }]
                );
                assert_eq!(output.known_entry_lots, 10);
                assert_eq!(output.detail_lots, 10);
                assert_eq!(output.price_lots_sum, 1060);
                assert_eq!(output.quota_basis_lots, 10);
                assert_eq!(output.runner_lots, Some(5));
                assert_eq!(
                    output.activation_lots,
                    if activation == PartialFill { 4 } else { 10 }
                );
                assert_eq!(
                    output.activated_at,
                    Some(if activation == PartialFill { 1 } else { 2 })
                );
                assert_eq!(output.first_fill.unwrap().report_id, 1);
                assert!(!output.waiting_for_details);
            }
        }
    }
}

#[test]
fn fractional_levels_use_exact_106_vwap_in_both_directions() {
    for (side, anchor, expected) in [
        (1, FillBracketAnchorV1::FirstFill, (90, 120, 125)),
        (-1, FillBracketAnchorV1::FirstFill, (110, 80, 75)),
        (1, FillBracketAnchorV1::ActivationVwap, (95, 127, 132)),
        (-1, FillBracketAnchorV1::ActivationVwap, (116, 84, 79)),
    ] {
        let mut specification = spec(FullFill, anchor);
        specification.stop = Fraction {
            numerator: 1,
            denominator: 10,
        };
        specification.stop_limit = None;
        specification.stop_rounding = Floor;
        specification.take_profits[0].trigger = Fraction {
            numerator: 1,
            denominator: 5,
        };
        specification.take_profits[0].limit = Fraction {
            numerator: 1,
            denominator: 4,
        };
        specification.take_profits[0].rounding = Floor;
        let mut value = state(specification, side, 10);
        apply(
            &mut value,
            &detail(1, 4, 4, 100, side, 1),
            4,
            false,
            false,
            1,
        );
        apply(
            &mut value,
            &detail(2, 6, 10, 110, side, 2),
            10,
            true,
            true,
            2,
        );
        let resolved = value.resolved().unwrap();
        assert_eq!(resolved.stop_ticks, expected.0);
        assert_eq!(resolved.take_profits[0].trigger_ticks, expected.1);
        assert_eq!(resolved.take_profits[0].limit_ticks, expected.2);
    }
}

#[test]
fn four_independent_fifths_resize_zero_to_two_with_frozen_prices_and_owned_output() {
    for side in [1, -1] {
        let mut value = state(
            four_targets(PartialFill, FillBracketAnchorV1::ActivationVwap),
            side,
            10,
        );
        apply(
            &mut value,
            &detail(1, 4, 4, 100, side, 1),
            4,
            false,
            false,
            1,
        );
        let before = value.output();
        assert_eq!(lots(&before), vec![0, 0, 0, 0]);
        assert_eq!(before.runner_lots, Some(4));
        assert_eq!(before.revision, 1);
        assert_eq!(before.anchor_numerator, Some(400));
        assert_eq!(before.anchor_denominator, Some(4));
        apply(
            &mut value,
            &detail(2, 6, 10, 110, side, 2),
            10,
            true,
            true,
            2,
        );
        let after = value.output();
        assert_eq!(lots(&after), vec![2, 2, 2, 2]);
        assert_eq!(after.runner_lots, Some(2));
        assert_eq!(after.activation_lots, 4);
        assert_eq!(after.quota_basis_lots, 10);
        assert_eq!(after.activated_at, Some(1));
        assert_eq!(after.activation_price_lots_sum, Some(400));
        assert_eq!(after.price_lots_sum, 1060);
        assert_eq!(after.anchor_numerator, Some(400));
        assert_eq!(after.anchor_denominator, Some(4));
        assert_eq!(after.activation_first_fill, before.first_fill);
        assert_eq!(after.revision, 2);
        assert_eq!(
            after.resolved.as_ref().unwrap().stop_ticks,
            before.resolved.as_ref().unwrap().stop_ticks
        );
        for (old, new) in before
            .resolved
            .as_ref()
            .unwrap()
            .take_profits
            .iter()
            .zip(&after.resolved.as_ref().unwrap().take_profits)
        {
            assert_eq!(
                (old.trigger_ticks, old.limit_ticks),
                (new.trigger_ticks, new.limit_ticks)
            );
        }
        value.reconcile(10, true, true, 3).unwrap();
        assert_eq!(value.output(), after);
        assert_eq!(lots(&before), vec![0, 0, 0, 0]);
        assert_eq!(before.spec.stop_expires_at, Some(99));
    }
}

#[test]
fn terminal_seven_is_actual_denominator_and_leaves_runner_three() {
    for side in [1, -1] {
        let mut value = state(
            four_targets(ParentTerminalWithFill, FillBracketAnchorV1::ActivationVwap),
            side,
            10,
        );
        apply(
            &mut value,
            &detail(1, 4, 4, 100, side, 1),
            4,
            false,
            false,
            1,
        );
        apply(
            &mut value,
            &detail(2, 3, 7, 114, side, 2),
            7,
            false,
            false,
            2,
        );
        assert!(value.resolved().is_none());
        let mut terminal = snapshot(3, 7, side, 3);
        terminal.kind = OrderReportKindV1::Canceled;
        terminal.working_count = 0;
        terminal.terminal_unfilled_count = 3;
        terminal.execution_detail_watermark = Some(2);
        apply(&mut value, &terminal, 7, false, true, 3);
        let output = value.output();
        assert_eq!(output.anchor_numerator, Some(742));
        assert_eq!(output.anchor_denominator, Some(7));
        assert_eq!(output.activation_lots, 7);
        assert_eq!(output.quota_basis_lots, 7);
        assert_eq!(lots(&output), vec![1, 1, 1, 1]);
        assert_eq!(output.runner_lots, Some(3));
        assert_eq!(
            output.resolved.unwrap().stop_ticks,
            if side == 1 { 96 } else { 116 }
        );
    }
}

#[test]
fn historical_details_complete_prefix_without_regressing_newer_snapshot() {
    for anchor in [
        FillBracketAnchorV1::FirstFill,
        FillBracketAnchorV1::ActivationVwap,
    ] {
        let mut value = state(spec(FullFill, anchor), 1, 10);
        apply(&mut value, &detail(20, 6, 10, 110, 1, 2), 10, true, true, 2);
        let incomplete = value.output();
        assert_eq!(incomplete.detail_lots, 6);
        assert_eq!(incomplete.price_lots_sum, 660);
        assert!(incomplete.waiting_for_details);
        assert!(incomplete.resolved.is_none());
        let mut earlier = detail(10, 4, 4, 100, 1, 1);
        earlier.received_at = 3;
        apply(&mut value, &earlier, 10, true, true, 3);
        let output = value.output();
        assert_eq!(output.first_fill.unwrap().report_id, 10);
        assert_eq!(output.detail_count, 2);
        assert_eq!(output.detail_lots, 10);
        assert_eq!(output.price_lots_sum, 1060);
        assert_eq!(
            output.anchor_numerator,
            Some(if anchor == FillBracketAnchorV1::FirstFill {
                100
            } else {
                1060
            })
        );
        assert_eq!(
            output.anchor_denominator,
            Some(if anchor == FillBracketAnchorV1::FirstFill {
                1
            } else {
                10
            })
        );
        assert_eq!(output.activated_at, Some(3));
    }
}

#[test]
fn first_execution_uses_economic_time_not_publication_or_delivery_order() {
    let mut value = state(spec(FullFill, FillBracketAnchorV1::FirstFill), 1, 10);
    let mut later_execution = detail(10, 4, 4, 100, 1, 5);
    later_execution.available_at = 10;
    later_execution.received_at = 10;
    apply(&mut value, &later_execution, 4, false, false, 10);
    let mut earlier_execution = detail(20, 6, 10, 110, 1, 1);
    earlier_execution.available_at = 20;
    earlier_execution.received_at = 20;
    apply(&mut value, &earlier_execution, 10, true, true, 20);
    let output = value.output();
    assert_eq!(output.first_fill.unwrap().report_id, 20);
    assert_eq!(output.anchor_numerator, Some(110));
    assert_eq!(output.resolved.unwrap().stop_ticks, 100);
}

#[test]
fn first_execution_equal_economic_time_uses_full_u64_report_id() {
    let mut value = state(spec(FullFill, FillBracketAnchorV1::FirstFill), 1, 10);
    let mut higher = detail(u64::MAX, 6, 10, 110, 1, 1);
    higher.available_at = 2;
    higher.received_at = 2;
    apply(&mut value, &higher, 10, true, true, 2);
    let mut lower = detail(u64::MAX - 1, 4, 4, 100, 1, 1);
    lower.received_at = 3;
    apply(&mut value, &lower, 10, true, true, 3);
    assert_eq!(value.output().first_fill.unwrap().report_id, u64::MAX - 1);
    assert_eq!(value.output().anchor_numerator, Some(100));
}

#[test]
fn exact_detail_retry_is_idempotent_but_conflicting_id_and_overlap_reject() {
    let mut value = state(spec(PartialFill, FillBracketAnchorV1::FirstFill), 1, 10);
    let first = detail(1, 4, 4, 100, 1, 1);
    apply(&mut value, &first, 4, false, false, 1);
    let before = value.clone();
    value.observe_entry_report(&first).unwrap();
    assert_eq!(value, before);
    let mut conflict = first.clone();
    conflict.fill_price_ticks = Some(101);
    assert_eq!(
        value.observe_entry_report(&conflict),
        Err(Error::DuplicateConflict)
    );
    assert_eq!(value, before);
    let overlap = detail(2, 4, 4, 100, 1, 2);
    assert_eq!(
        value.observe_entry_report(&overlap),
        Err(Error::DuplicateConflict)
    );
    assert_eq!(value, before);
}

#[test]
fn zero_delta_snapshots_are_never_price_executions() {
    let mut value = state(spec(FullFill, FillBracketAnchorV1::ActivationVwap), 1, 10);
    let mut row = snapshot(1, 4, 1, 1);
    row.fill_price_ticks = Some(999);
    row.execution_detail_watermark = Some(1);
    apply(&mut value, &row, 4, false, false, 1);
    let output = value.output();
    assert_eq!(output.detail_lots, 0);
    assert_eq!(output.detail_count, 0);
    assert_eq!(output.price_lots_sum, 0);
    assert_eq!(output.first_fill, None);
    assert!(output.waiting_for_details);
    assert_eq!(output.anchor_numerator, None);
    assert_eq!(output.runner_lots, None);
}

#[test]
fn missing_price_watermark_or_bound_identity_stays_visibly_unresolved() {
    for missing in 0..6 {
        let mut value = state(spec(PartialFill, FillBracketAnchorV1::FirstFill), 1, 10);
        let mut row = detail(1, 4, 4, 100, 1, 1);
        match missing {
            0 => row.fill_price_ticks = None,
            1 => row.execution_detail_watermark = None,
            2 => row.task_id = None,
            3 => row.symbol = None,
            4 => row.account = None,
            _ => row.side = None,
        }
        apply(&mut value, &row, 4, false, false, 1);
        let output = value.output();
        assert!(output.waiting_for_details);
        assert!(output.resolved.is_none());
        assert_eq!(output.known_entry_lots, 4);
        assert_eq!(output.detail_lots, 0);
        assert_eq!(output.activation_lots, 0);
        assert_eq!(output.quota_basis_lots, 0);
        assert_eq!(output.activated_at, None);
        assert_eq!(output.anchor_numerator, None);
        let before = value.clone();
        value.observe_entry_report(&row).unwrap();
        assert_eq!(value, before);
        assert_eq!(
            value.observe_entry_report(&detail(1, 4, 4, 100, 1, 1)),
            Err(Error::DuplicateConflict)
        );
        assert_eq!(value, before);
    }
}

#[test]
fn foreign_watermark_or_campaign_fields_and_non_execution_deltas_reject_atomically() {
    let mut value = state(spec(FullFill, FillBracketAnchorV1::FirstFill), 1, 10);
    apply(&mut value, &detail(1, 4, 4, 100, 1, 1), 4, false, false, 1);
    let before = value.clone();
    for foreign in 0..8 {
        let mut row = detail(2, 6, 10, 110, 1, 2);
        match foreign {
            0 => row.execution_detail_watermark = Some(1),
            1 => row.task_id = Some(8),
            2 => row.symbol = Some(3),
            3 => row.account = Some(AccountId(1)),
            4 => row.side = Some(-1),
            5 => row.fill_price_ticks = Some(0),
            6 => row.fill_price_ticks = Some(-1),
            _ => row.kind = OrderReportKindV1::Accepted,
        }
        assert!(value.observe_entry_report(&row).is_err());
        assert_eq!(value, before);
    }
}

#[test]
fn distinct_entry_children_share_one_exact_price_basis() {
    let mut value = state(spec(FullFill, FillBracketAnchorV1::ActivationVwap), 1, 10);
    apply(&mut value, &detail(1, 4, 4, 100, 1, 1), 4, false, false, 1);
    let mut second = detail(2, 6, 6, 110, 1, 2);
    second.order_id = 12;
    apply(&mut value, &second, 10, true, true, 2);
    assert_eq!(value.output().price_lots_sum, 1060);
    assert_eq!(value.output().anchor_denominator, Some(10));
    assert_eq!(value.resolved().unwrap().stop_ticks, 96);
}

#[test]
fn fixed_and_mixed_targets_require_true_full_not_terminal_partial() {
    let mut specification = spec(FullFill, FillBracketAnchorV1::ActivationVwap);
    specification.take_profits[0].quantity = QuantitySpecV1::FixedLots(4);
    specification.take_profits.push(FillProfitTargetV1 {
        trigger: DistanceTicks(30),
        limit: DistanceTicks(31),
        quantity: share(1, 2),
        rounding: Exact,
    });
    for activation in [PartialFill, ParentTerminalWithFill] {
        let mut invalid = specification.clone();
        invalid.activation = activation;
        assert!(FillBracketStateV1::new(invalid, 1, 10).is_err());
    }
    let mut value = state(specification, 1, 10);
    apply(&mut value, &detail(1, 4, 4, 100, 1, 1), 4, false, false, 1);
    assert!(value.resolved().is_none());
    let before = value.clone();
    assert_eq!(
        value.reconcile(4, true, true, 2),
        Err(Error::UnsupportedCorrection)
    );
    assert_eq!(value, before);
    value.reconcile(4, false, true, 2).unwrap();
    assert!(value.resolved().is_none());
    apply(&mut value, &detail(2, 6, 10, 110, 1, 3), 10, true, true, 3);
    let output = value.output();
    assert_eq!(output.activation_lots, 10);
    assert_eq!(lots(&output), vec![4, 5]);
    assert_eq!(output.runner_lots, Some(1));
    assert_eq!(output.anchor_numerator, Some(1060));
}

#[test]
fn new_rejects_empty_excessive_invalid_and_oversubscribed_targets() {
    let valid = spec(FullFill, FillBracketAnchorV1::FirstFill);
    let mut empty = valid.clone();
    empty.take_profits.clear();
    assert!(FillBracketStateV1::new(empty, 1, 10).is_err());
    let mut too_many = valid.clone();
    too_many.take_profits = vec![valid.take_profits[0]; 65];
    assert!(FillBracketStateV1::new(too_many, 1, 100).is_err());
    for quantity in [
        share(0, 1),
        share(1, 0),
        share(2, 1),
        QuantitySpecV1::FixedLots(0),
    ] {
        let mut invalid = valid.clone();
        invalid.take_profits[0].quantity = quantity;
        assert!(FillBracketStateV1::new(invalid, 1, 10).is_err());
    }
    let mut excess_shares = four_targets(PartialFill, FillBracketAnchorV1::FirstFill);
    for target in &mut excess_shares.take_profits {
        target.quantity = share(3, 10);
    }
    assert_eq!(
        FillBracketStateV1::new(excess_shares, 1, 1).unwrap_err(),
        Error::NumericContract("TARGET_OVERSUBSCRIPTION", "shares")
    );
    let mut mixed = valid.clone();
    mixed.take_profits[0].quantity = QuantitySpecV1::FixedLots(6);
    mixed.take_profits.push(FillProfitTargetV1 {
        quantity: share(1, 2),
        ..valid.take_profits[0]
    });
    assert!(FillBracketStateV1::new(mixed, 1, 10).is_err());
    for (side, requested) in [(0, 10), (2, 10), (1, 0), (1, -1)] {
        assert!(FillBracketStateV1::new(valid.clone(), side, requested).is_err());
    }
}

#[test]
fn maximum_64_shares_keep_runner_dust_instead_of_clipping_targets() {
    let mut specification = spec(PartialFill, FillBracketAnchorV1::FirstFill);
    specification.take_profits = (1..=64)
        .map(|distance| FillProfitTargetV1 {
            trigger: DistanceTicks(distance),
            limit: DistanceTicks(distance),
            quantity: share(1, 64),
            rounding: Exact,
        })
        .collect();
    let mut value = state(specification, 1, 64);
    apply(&mut value, &detail(1, 1, 1, 100, 1, 1), 1, false, false, 1);
    assert_eq!(lots(&value.output()), vec![0; 64]);
    assert_eq!(value.output().runner_lots, Some(1));
    apply(&mut value, &detail(2, 63, 64, 110, 1, 2), 64, true, true, 2);
    assert_eq!(lots(&value.output()), vec![1; 64]);
    assert_eq!(value.output().runner_lots, Some(0));
}

#[test]
fn grid_five_uses_exact_102_point_5_anchor_and_rounds_levels_only_once() {
    for (side, expected) in [(1, (100, 90, 110, 110)), (-1, (110, 110, 100, 90))] {
        let mut specification = spec(FullFill, FillBracketAnchorV1::ActivationVwap);
        specification.stop = DistanceTicks(1);
        specification.stop_limit = Some(DistanceTicks(2));
        specification.stop_rounding = HalfEven;
        specification.take_profits[0].trigger = DistanceTicks(1);
        specification.take_profits[0].limit = DistanceTicks(2);
        specification.take_profits[0].rounding = HalfEven;
        let mut value = FillBracketStateV1::new(specification, side, 2).unwrap();
        value.bind_grid(5).unwrap();
        apply(
            &mut value,
            &detail(1, 1, 1, 100, side, 1),
            1,
            false,
            false,
            1,
        );
        apply(&mut value, &detail(2, 1, 2, 105, side, 2), 2, true, true, 2);
        let output = value.output();
        assert_eq!(
            (output.anchor_numerator, output.anchor_denominator),
            (Some(205), Some(2))
        );
        assert_eq!(output.grid_multiple, Some(5));
        let resolved = output.resolved.unwrap();
        assert_eq!(resolved.stop_ticks, expected.0);
        assert_eq!(resolved.stop_limit_ticks, Some(expected.1));
        assert_eq!(resolved.take_profits[0].trigger_ticks, expected.2);
        assert_eq!(resolved.take_profits[0].limit_ticks, expected.3);
    }
}

#[test]
fn absolute_spec_values_are_grid_ticks_not_encoding_counts() {
    let mut specification = spec(FullFill, FillBracketAnchorV1::FirstFill);
    specification.stop = AbsoluteTicks(19);
    specification.stop_limit = Some(AbsoluteTicks(18));
    specification.take_profits[0].trigger = AbsoluteTicks(22);
    specification.take_profits[0].limit = AbsoluteTicks(23);
    let mut value = FillBracketStateV1::new(specification, 1, 10).unwrap();
    value.bind_grid(5).unwrap();
    apply(&mut value, &detail(1, 10, 10, 100, 1, 1), 10, true, true, 1);
    let resolved = value.resolved().unwrap();
    assert_eq!(resolved.stop_ticks, 95);
    assert_eq!(resolved.stop_limit_ticks, Some(90));
    assert_eq!(resolved.take_profits[0].trigger_ticks, 110);
    assert_eq!(resolved.take_profits[0].limit_ticks, 115);
}

#[test]
fn grid_binding_wait_is_visible_positive_and_immutable_even_before_activation() {
    let mut value =
        FillBracketStateV1::new(spec(PartialFill, FillBracketAnchorV1::FirstFill), 1, 10).unwrap();
    apply(&mut value, &detail(1, 4, 4, 100, 1, 1), 4, false, false, 1);
    assert!(value.output().waiting_for_grid);
    assert!(!value.output().waiting_for_details);
    assert!(value.resolved().is_none());
    let before = value.clone();
    for invalid in [0, -1, i64::MIN] {
        assert!(value.bind_grid(invalid).is_err());
        assert_eq!(value, before);
    }
    value.bind_grid(1).unwrap();
    value.bind_grid(1).unwrap();
    let bound = value.clone();
    assert_eq!(value.bind_grid(5), Err(Error::DuplicateConflict));
    assert_eq!(value, bound);
    value.reconcile(4, false, false, 2).unwrap();
    assert_eq!(value.output().activated_at, Some(2));
    assert!(!value.output().waiting_for_grid);
    let active = value.clone();
    assert_eq!(value.bind_grid(5), Err(Error::DuplicateConflict));
    assert_eq!(value, active);
}

#[test]
fn off_grid_exact_rounding_rejects_without_partially_activating() {
    let mut specification = spec(FullFill, FillBracketAnchorV1::ActivationVwap);
    specification.stop = DistanceTicks(1);
    let mut value = FillBracketStateV1::new(specification, 1, 2).unwrap();
    value.bind_grid(5).unwrap();
    apply(&mut value, &detail(1, 1, 1, 100, 1, 1), 1, false, false, 1);
    value
        .observe_entry_report(&detail(2, 1, 2, 105, 1, 2))
        .unwrap();
    let before = value.clone();
    assert_eq!(
        value.reconcile(2, true, true, 2),
        Err(Error::NumericContract("OFF_GRID", "value"))
    );
    assert_eq!(value, before);
    assert!(value.resolved().is_none());
}

#[test]
fn late_missing_price_resizes_known_lots_without_repricing_or_hiding_support_gap() {
    let mut value = state(
        four_targets(PartialFill, FillBracketAnchorV1::ActivationVwap),
        1,
        10,
    );
    apply(&mut value, &detail(1, 4, 4, 100, 1, 1), 4, false, false, 1);
    let before = value.output();
    apply(&mut value, &snapshot(3, 10, 1, 3), 10, true, true, 3);
    let waiting = value.output();
    assert!(waiting.waiting_for_details);
    assert_eq!(waiting.detail_lots, 4);
    assert_eq!(waiting.quota_basis_lots, 10);
    assert_eq!(waiting.activation_lots, 4);
    assert_eq!(waiting.anchor_numerator, Some(400));
    assert_eq!(waiting.anchor_denominator, Some(4));
    assert_eq!(lots(&waiting), vec![2; 4]);
    assert_eq!(waiting.runner_lots, Some(2));
    assert_eq!(waiting.revision, 2);
    assert_eq!(
        waiting.resolved.as_ref().unwrap().stop_ticks,
        before.resolved.as_ref().unwrap().stop_ticks
    );
    let mut late = detail(2, 6, 10, 110, 1, 2);
    late.received_at = 4;
    apply(&mut value, &late, 10, true, true, 4);
    let complete = value.output();
    assert!(!complete.waiting_for_details);
    assert_eq!(complete.resolved, waiting.resolved);
    assert_eq!(complete.revision, 2);
    assert_eq!(complete.price_lots_sum, 1060);
    assert_eq!(complete.activation_price_lots_sum, Some(400));
}

#[test]
fn correction_and_current_regression_reject_but_policy_candidate_can_roll_back() {
    let mut value = state(spec(PartialFill, FillBracketAnchorV1::FirstFill), 1, 10);
    apply(&mut value, &detail(1, 4, 4, 100, 1, 1), 4, false, false, 1);
    let before = value.clone();
    let mut correction = detail(2, 1, 5, 110, 1, 2);
    correction.kind = OrderReportKindV1::Corrected;
    assert_eq!(
        value.observe_entry_report(&correction),
        Err(Error::UnsupportedCorrection)
    );
    let negative = detail(2, -1, 3, 100, 1, 2);
    assert_eq!(
        value.observe_entry_report(&negative),
        Err(Error::UnsupportedCorrection)
    );
    assert_eq!(
        value.observe_entry_report(&snapshot(2, 3, 1, 2)),
        Err(Error::UnsupportedCorrection)
    );
    assert_eq!(value, before);
    assert_eq!(
        value.reconcile(3, false, false, 2),
        Err(Error::UnsupportedCorrection)
    );
    assert_eq!(value, before);
    let mut candidate = value.clone();
    candidate
        .observe_entry_report(&detail(2, 1, 5, 110, 1, 2))
        .unwrap();
    assert_eq!(
        candidate.reconcile(4, false, false, 2),
        Err(Error::UnsupportedCorrection)
    );
    assert_eq!(value, before);
}

#[test]
fn stale_snapshot_cannot_regress_an_intermediate_publisher_total() {
    let mut value = state(spec(FullFill, FillBracketAnchorV1::FirstFill), 1, 10);
    apply(&mut value, &detail(1, 4, 4, 100, 1, 1), 4, false, false, 1);
    apply(&mut value, &snapshot(3, 10, 1, 3), 10, true, true, 3);
    let before = value.clone();
    let mut stale = snapshot(2, 3, 1, 2);
    stale.received_at = 4;
    assert_eq!(
        value.observe_entry_report(&stale),
        Err(Error::UnsupportedCorrection)
    );
    assert_eq!(value, before);
}

#[test]
fn late_earlier_economic_fill_cannot_change_an_already_frozen_first_anchor() {
    let mut value = state(spec(PartialFill, FillBracketAnchorV1::FirstFill), 1, 10);
    apply(
        &mut value,
        &detail(1, 4, 4, 100, 1, 10),
        4,
        false,
        false,
        10,
    );
    let frozen = value.output();
    let mut late = detail(2, 6, 10, 110, 1, 5);
    late.available_at = 20;
    late.received_at = 20;
    apply(&mut value, &late, 10, true, true, 20);
    let output = value.output();
    assert_eq!(output.first_fill.unwrap().report_id, 2);
    assert_eq!(output.activation_first_fill.unwrap().report_id, 1);
    assert_eq!(output.anchor_numerator, Some(100));
    assert_eq!(output.anchor_denominator, Some(1));
    assert_eq!(
        output.resolved.as_ref().unwrap().stop_ticks,
        frozen.resolved.as_ref().unwrap().stop_ticks
    );
    assert_eq!(
        output.resolved.as_ref().unwrap().take_profits[0].trigger_ticks,
        120
    );
    assert_eq!(output.activation_lots, 4);
    assert_eq!(output.quota_basis_lots, 10);
}

#[test]
fn price_products_exceeding_i64_keep_exact_i128_and_unsigned_identity() {
    let price = i64::MAX / 2;
    let mut specification = spec(FullFill, FillBracketAnchorV1::ActivationVwap);
    specification.stop = DistanceTicks(1);
    specification.stop_limit = None;
    specification.take_profits[0].trigger = DistanceTicks(1);
    specification.take_profits[0].limit = DistanceTicks(1);
    let mut value = state(specification, 1, 3);
    apply(
        &mut value,
        &detail(u64::MAX, 3, 3, price, 1, 1),
        3,
        true,
        true,
        1,
    );
    let output = value.output();
    assert_eq!(output.price_lots_sum, i128::from(price) * 3);
    assert!(output.price_lots_sum > i128::from(i64::MAX));
    assert_eq!(output.anchor_numerator, Some(i128::from(price) * 3));
    assert_eq!(output.anchor_denominator, Some(3));
    assert_eq!(output.first_fill.unwrap().report_id, u64::MAX);
    assert_eq!(output.resolved.as_ref().unwrap().stop_ticks, price - 1);
    assert_eq!(
        output.resolved.unwrap().take_profits[0].trigger_ticks,
        price + 1
    );
}

#[test]
fn lot_sum_and_level_scaling_overflows_reject_without_partial_commit() {
    let mut value = state(spec(FullFill, FillBracketAnchorV1::FirstFill), 1, i64::MAX);
    value
        .observe_entry_report(&detail(1, i64::MAX, i64::MAX, i64::MAX, 1, 1))
        .unwrap();
    assert_eq!(
        value.output().price_lots_sum,
        i128::from(i64::MAX) * i128::from(i64::MAX)
    );
    let before = value.clone();
    let mut excess = detail(2, 1, 1, 100, 1, 2);
    excess.order_id = 12;
    assert_eq!(value.observe_entry_report(&excess), Err(Error::Overflow));
    assert_eq!(value, before);

    let mut specification = spec(FullFill, FillBracketAnchorV1::FirstFill);
    specification.stop = AbsoluteTicks(1);
    specification.stop_limit = None;
    specification.take_profits[0].trigger = AbsoluteTicks(i64::MAX);
    let mut scaling = FillBracketStateV1::new(specification, 1, 1).unwrap();
    scaling.bind_grid(5).unwrap();
    scaling
        .observe_entry_report(&detail(1, 1, 1, 100, 1, 1))
        .unwrap();
    let before = scaling.clone();
    assert_eq!(scaling.reconcile(1, true, true, 1), Err(Error::Overflow));
    assert_eq!(scaling, before);
}

#[test]
fn exact_share_accumulation_overflow_is_rejected_during_construction() {
    let mut specification = spec(PartialFill, FillBracketAnchorV1::FirstFill);
    specification.take_profits = (0..3)
        .map(|index| FillProfitTargetV1 {
            quantity: share(1, i64::MAX - index),
            ..specification.take_profits[0]
        })
        .collect();
    assert_eq!(
        FillBracketStateV1::new(specification, 1, 10).unwrap_err(),
        Error::Overflow
    );
}

#[test]
fn invalid_price_direction_stop_limit_order_and_target_order_never_clip() {
    let valid = spec(FullFill, FillBracketAnchorV1::FirstFill);
    for invalid in 0..4 {
        let mut specification = valid.clone();
        match invalid {
            0 => specification.stop = AbsoluteTicks(101),
            1 => specification.stop_limit = Some(DistanceTicks(9)),
            2 => specification.take_profits[0].limit = AbsoluteTicks(99),
            _ => specification.take_profits.push(FillProfitTargetV1 {
                trigger: DistanceTicks(10),
                ..valid.take_profits[0]
            }),
        }
        let mut value = state(specification, 1, 10);
        value
            .observe_entry_report(&detail(1, 10, 10, 100, 1, 1))
            .unwrap();
        let before = value.clone();
        assert!(value.reconcile(10, true, true, 1).is_err());
        assert_eq!(value, before);
    }
    for level in [
        DistanceTicks(0),
        AbsoluteTicks(-1),
        Fraction {
            numerator: 1,
            denominator: 0,
        },
        Fraction {
            numerator: 1,
            denominator: 1,
        },
    ] {
        let mut invalid = valid.clone();
        invalid.stop = level;
        assert!(FillBracketStateV1::new(invalid, 1, 10).is_err());
    }
}
