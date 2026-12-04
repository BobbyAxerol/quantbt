use super::*;
use quantbt_domain::contingent_contract::{LevelSpecV1, QuantitySpecV1};
use quantbt_domain::quantity_contract::RoundingMode;

const FLAT: [f64; 4] = [100.0; 4];

fn fixture(rows: &[[f64; 4]], side: i8, path: u8) -> IntrabarRequestV1 {
    let n = rows.len();
    let mut sides = vec![0; n];
    sides[0] = side;
    IntrabarRequestV1::new(
        Arc::new(
            FullMarketData::new(
                (0..n).map(|bar| bar as i64).collect(),
                rows.iter().map(|row| row[0]).collect(),
                rows.iter().map(|row| row[1]).collect(),
                rows.iter().map(|row| row[2]).collect(),
                rows.iter().map(|row| row[3]).collect(),
                vec![1_000.0; n],
                vec![0.0; n],
                vec![false; n],
                1,
            )
            .unwrap(),
        ),
        IntrabarIntentV1::new(
            sides,
            vec![10.0; n],
            vec![if side > 0 { 90.0 } else { 110.0 }; n],
            vec![f64::NAN; n],
            vec![f64::NAN; n],
            vec![false; n],
            vec![false; n],
            INTRABAR_LEVEL_ABSOLUTE_PRICE,
        )
        .unwrap(),
        IntrabarAccountConfigV1::new(
            1_000.0,
            2.0,
            0.005,
            0.0,
            1.0,
            0.0,
            0.0,
            INTRABAR_SIZING_UNITS,
            0.0,
            1.0,
            0.0,
            1.0,
            0.0,
            0.0,
            1.0,
        )
        .unwrap(),
        IntrabarContractConfigV1::new(
            INTRABAR_BAR_TIMESTAMP_CLOSE,
            path,
            INTRABAR_TP_LIMIT_CONSERVATIVE,
            false,
        )
        .unwrap(),
        None,
        IntrabarOutputProfileV1::Audit,
        1_000,
    )
    .unwrap()
}

fn targets(side: i8, tick: f64) -> Vec<MultiTpTargetV1> {
    (1..=4)
        .map(|level| MultiTpTargetV1 {
            level: LevelSpecV1::AbsoluteTicks(
                ((100.0 + f64::from(side * level) * 10.0) / tick) as i64,
            ),
            quantity: QuantitySpecV1::Share {
                numerator: 1,
                denominator: 5,
            },
            rounding: RoundingMode::Exact,
        })
        .collect()
}

fn configure(mut request: IntrabarRequestV1, rows: Vec<Vec<MultiTpTargetV1>>) -> IntrabarRequestV1 {
    request.fingerprint = intrabar_fingerprint(
        &request.market,
        &request.intent,
        request.account,
        request.contract,
        request.session.as_ref(),
        request.output,
        request.audit_detail_limit,
    );
    request
        .with_multi_tp(IntrabarMultiTpPlanV1::new(rows).unwrap())
        .unwrap()
}

fn ladder(request: IntrabarRequestV1, side: i8) -> IntrabarRequestV1 {
    let rows = vec![targets(side, request.account.tick_size); request.market.n_bars];
    configure(request, rows)
}

fn near(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 1e-8,
        "actual={actual:.14}, independent expected={expected:.14}"
    );
}

fn accounting(result: &IntrabarExecutionResultV1, initial: f64, multiplier: f64) {
    let mut position = 0.0;
    let mut cash_effect = 0.0;
    let mut fees = 0.0;
    let mut turnover = 0.0;
    for fill in &result.audit.fills {
        let signed = f64::from(fill.side) * fill.qty;
        position += signed;
        cash_effect -= signed * fill.price * multiplier;
        fees += fill.fee;
        turnover += fill.qty * fill.price * multiplier;
        assert!(fill.qty > 0.0 && fill.price > 0.0);
    }
    near(position, result.final_position);
    near(fees, result.total_fee);
    near(turnover, result.total_turnover);
    if position == 0.0 {
        let adjustment = result
            .multi_tp_liquidation
            .map_or(0.0, |row| row.zero_equity_adjustment);
        near(
            initial + cash_effect - fees - result.total_funding + adjustment,
            result.final_equity,
        );
    }
}

#[test]
fn four_targets_then_runner_stop_have_independent_long_short_accounting() {
    for (side, path, row, turnover, net) in [
        (
            1,
            INTRABAR_SAME_BAR_OHLC_PATH,
            [100.0, 145.0, 85.0, 100.0],
            2_180.0,
            1_179.128,
        ),
        (
            -1,
            INTRABAR_SAME_BAR_OLHC_PATH,
            [100.0, 115.0, 55.0, 100.0],
            1_820.0,
            1_179.272,
        ),
    ] {
        for fee in [0.0, 0.0004] {
            let mut request = fixture(&[FLAT, row], side, path);
            request.account.fee_rate = fee;
            let result = ladder(request, side).execute_checked().unwrap();
            near(result.final_equity, if fee == 0.0 { 1_180.0 } else { net });
            near(result.total_turnover, turnover);
            assert_eq!(result.fill_count, 6);
            assert_eq!(result.ambiguity_count, 1);
            assert!(!result.liquidated);
            assert_eq!(
                result
                    .audit
                    .fills
                    .iter()
                    .map(|fill| fill.target_index)
                    .collect::<Vec<_>>(),
                vec![-1, 0, 1, 2, 3, -1]
            );
            assert!(result.audit.fills.iter().all(|fill| fill.campaign_id == 1));
            assert_eq!(
                result.audit.fills.last().unwrap().reason,
                INTRABAR_FILL_STOP_LOSS
            );
            let terminal = result.multi_tp_terminal.as_ref().unwrap();
            assert!(!terminal.active);
            assert_eq!(terminal.runner_initial_lots, 2);
            assert_eq!(terminal.unfilled_target_lots, vec![0; 4]);
            accounting(&result, 1_000.0, 1.0);
        }
    }
}

#[test]
fn reverse_path_stops_all_actual_quantity_without_consuming_later_targets() {
    for (side, path, row) in [
        (1, INTRABAR_SAME_BAR_OLHC_PATH, [100.0, 145.0, 85.0, 100.0]),
        (-1, INTRABAR_SAME_BAR_OHLC_PATH, [100.0, 115.0, 55.0, 100.0]),
    ] {
        let result = ladder(fixture(&[FLAT, row], side, path), side)
            .execute_checked()
            .unwrap();
        near(result.final_equity, 900.0);
        assert_eq!(result.fill_count, 2);
        assert_eq!(result.audit.fills[1].qty, 10.0);
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_STOP_LOSS);
        let terminal = result.multi_tp_terminal.unwrap();
        assert_eq!(terminal.unfilled_target_lots, vec![2; 4]);
        assert_eq!(terminal.active_target_lots, vec![0; 4]);
        assert_eq!(terminal.remaining_lots, 0);
    }
}

#[test]
fn quotas_use_actual_quantized_entry_and_keep_zero_floor_runner() {
    for (requested, actual, quota, runner, expected) in
        [(7.9, 7.0, 1, 3, 1_070.0), (1.9, 1.0, 0, 1, 990.0)]
    {
        let mut request = fixture(
            &[FLAT, [100.0, 145.0, 85.0, 100.0]],
            1,
            INTRABAR_SAME_BAR_OHLC_PATH,
        );
        request.intent.entry_size[0] = requested;
        let result = ladder(request, 1).execute_checked().unwrap();
        assert_eq!(result.audit.fills[0].qty, actual);
        assert_eq!(
            result
                .multi_tp_terminal
                .as_ref()
                .unwrap()
                .runner_initial_lots,
            runner
        );
        for fill in result
            .audit
            .fills
            .iter()
            .filter(|fill| fill.target_index >= 0)
        {
            assert_eq!(fill.qty, quota as f64);
        }
        assert_eq!(result.fill_count, if quota == 0 { 2 } else { 6 });
        near(result.final_equity, expected);
        accounting(&result, 1_000.0, 1.0);
    }
}

#[test]
fn nonunit_lot_tick_and_contract_multiplier_do_not_rescale_price_or_pnl_wrongly() {
    let row = [100.0, 145.0, 85.0, 100.0];
    let mut fractional = fixture(&[FLAT, row], 1, INTRABAR_SAME_BAR_OHLC_PATH);
    fractional.intent.entry_size[0] = 7.9;
    fractional.account.qty_step = 0.5;
    fractional.account.tick_size = 0.5;
    let result = ladder(fractional, 1).execute_checked().unwrap();
    assert_eq!(result.audit.fills[0].qty, 7.5);
    assert_eq!(result.multi_tp_terminal.as_ref().unwrap().initial_lots, 15);
    near(result.final_equity, 1_135.0);
    accounting(&result, 1_000.0, 1.0);
    let mut multiplied = fixture(&[FLAT, row], 1, INTRABAR_SAME_BAR_OHLC_PATH);
    multiplied.account.contract_size = 10.0;
    multiplied.account.leverage = 20.0;
    multiplied.account.fee_rate = 0.0004;
    let result = ladder(multiplied, 1).execute_checked().unwrap();
    near(result.final_equity, 2_791.28);
    near(result.total_fee, 8.72);
    near(result.total_turnover, 21_800.0);
    accounting(&result, 1_000.0, 10.0);
}

#[test]
fn targets_survive_across_bars_and_future_plan_cannot_retune_open_campaign() {
    let rows = [
        FLAT,
        [100.0, 115.0, 95.0, 110.0],
        [110.0, 125.0, 105.0, 120.0],
        [120.0, 135.0, 115.0, 130.0],
        [130.0, 145.0, 85.0, 100.0],
    ];
    let request = fixture(&rows, 1, INTRABAR_SAME_BAR_OHLC_PATH);
    let baseline = ladder(request.clone(), 1).execute_checked().unwrap();
    let mut plans = vec![targets(1, 1.0); rows.len()];
    for row in &mut plans[1..] {
        for target in row {
            target.level = LevelSpecV1::AbsoluteTicks(999);
        }
    }
    let changed = configure(request, plans).execute_checked().unwrap();
    near(baseline.final_equity, 1_180.0);
    assert_eq!(
        baseline.final_equity.to_bits(),
        changed.final_equity.to_bits()
    );
    assert_ne!(baseline.request_fingerprint, changed.request_fingerprint);
    assert_eq!(
        baseline
            .audit
            .fills
            .iter()
            .map(|fill| (fill.bar, fill.price, fill.qty))
            .collect::<Vec<_>>(),
        changed
            .audit
            .fills
            .iter()
            .map(|fill| (fill.bar, fill.price, fill.qty))
            .collect::<Vec<_>>()
    );
    assert_eq!(
        baseline
            .audit
            .fills
            .iter()
            .filter(|fill| fill.target_index >= 0)
            .map(|fill| fill.bar)
            .collect::<Vec<_>>(),
        vec![1, 2, 3, 4]
    );
}

#[test]
fn nearest_price_then_stable_target_index_handles_unsorted_and_equal_limits() {
    let request = fixture(
        &[FLAT, [100.0, 145.0, 95.0, 100.0]],
        1,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    let prices = [130, 110, 110, 140];
    let row = prices
        .into_iter()
        .map(|price| MultiTpTargetV1 {
            level: LevelSpecV1::AbsoluteTicks(price),
            quantity: QuantitySpecV1::FixedLots(2),
            rounding: RoundingMode::Exact,
        })
        .collect::<Vec<_>>();
    let result = configure(request, vec![row; 2]).execute_checked().unwrap();
    assert_eq!(
        result
            .audit
            .fills
            .iter()
            .filter(|fill| fill.target_index >= 0)
            .map(|fill| fill.target_index)
            .collect::<Vec<_>>(),
        vec![1, 2, 0, 3]
    );
    assert_eq!(result.final_position, 2.0);
    near(result.final_equity, 1_180.0);
}

#[test]
fn carried_target_gap_policy_is_explicit_and_never_double_counts_mark() {
    for (policy, expected, price) in [
        (INTRABAR_TP_LIMIT_CONSERVATIVE, 1_100.0, 110.0),
        (INTRABAR_TP_OPEN_PRICE_IMPROVEMENT, 1_250.0, 125.0),
    ] {
        let mut request = fixture(&[FLAT, FLAT, [125.0; 4]], 1, INTRABAR_SAME_BAR_OHLC_PATH);
        request.contract.take_profit_gap_policy = policy;
        let row = vec![MultiTpTargetV1 {
            level: LevelSpecV1::AbsoluteTicks(110),
            quantity: QuantitySpecV1::Share {
                numerator: 1,
                denominator: 1,
            },
            rounding: RoundingMode::Exact,
        }];
        let result = configure(request, vec![row; 3]).execute_checked().unwrap();
        near(result.final_equity, expected);
        assert_eq!(result.audit.fills[1].price, price);
        accounting(&result, 1_000.0, 1.0);
    }
}

#[test]
fn actual_slipped_entry_is_the_anchor_for_relative_targets() {
    let mut request = fixture(
        &[FLAT, [100.0, 150.0, 100.0, 100.0]],
        1,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    request.account.slippage_rate = 0.01;
    request.intent.stop_value[0] = 80.0;
    let row = (1..=4)
        .map(|index| MultiTpTargetV1 {
            level: LevelSpecV1::DistanceTicks(index * 10),
            quantity: QuantitySpecV1::Share {
                numerator: 1,
                denominator: 5,
            },
            rounding: RoundingMode::Exact,
        })
        .collect::<Vec<_>>();
    let result = configure(request, vec![row; 2]).execute_checked().unwrap();
    assert_eq!(result.audit.fills[0].price, 101.0);
    assert_eq!(
        result.multi_tp_terminal.as_ref().unwrap().target_prices,
        vec![111.0, 121.0, 131.0, 141.0]
    );
    near(result.final_equity, 1_198.0);
    assert_eq!(result.final_position, 2.0);
}

#[test]
fn close_funding_uses_only_actual_post_target_residual() {
    let mut request = fixture(
        &[FLAT, [100.0, 115.0, 95.0, 100.0]],
        1,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    let market = Arc::get_mut(&mut request.market).unwrap();
    market.funding[1] = 0.01;
    market.funding_mask[1] = true;
    let result = ladder(request, 1).execute_checked().unwrap();
    near(result.total_funding, 8.0);
    near(result.final_equity, 1_012.0);
    assert_eq!(result.final_position, 8.0);
    assert_eq!(result.multi_tp_terminal.unwrap().remaining_lots, 8);
}

#[test]
fn opening_funding_precedes_exit_but_does_not_charge_new_entry() {
    let mut request = fixture(&[FLAT, FLAT, FLAT], 1, INTRABAR_SAME_BAR_OHLC_PATH);
    request.contract.bar_timestamp_semantics = INTRABAR_BAR_TIMESTAMP_OPEN;
    request.intent.exit_long[1] = true;
    let market = Arc::get_mut(&mut request.market).unwrap();
    market.funding[1] = 0.01;
    market.funding[2] = 0.01;
    market.funding_mask[1] = true;
    market.funding_mask[2] = true;
    let result = ladder(request, 1).execute_checked().unwrap();
    near(result.total_funding, 10.0);
    near(result.final_equity, 990.0);
    assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_TECHNICAL_EXIT);
    accounting(&result, 1_000.0, 1.0);
}

#[test]
fn funding_driven_maintenance_failure_beats_pending_ordinary_exit() {
    let mut request = fixture(&[FLAT, FLAT, FLAT], 1, INTRABAR_SAME_BAR_OHLC_PATH);
    request.contract.bar_timestamp_semantics = INTRABAR_BAR_TIMESTAMP_OPEN;
    request.intent.entry_size[0] = 19.0;
    request.intent.exit_long[1] = true;
    let market = Arc::get_mut(&mut request.market).unwrap();
    market.funding[2] = 0.525;
    market.funding_mask[2] = true;
    let result = ladder(request, 1).execute_checked().unwrap();
    assert!(result.liquidated);
    assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_LIQUIDATION);
    near(result.total_funding, 997.5);
    let witness = result.multi_tp_liquidation.unwrap();
    near(witness.pre_fill_equity, 2.5);
    near(witness.maintenance_margin, 9.5);
    near(witness.zero_equity_adjustment, -2.5);
    accounting(&result, 1_000.0, 1.0);
}

#[test]
fn first_maintenance_crossing_not_later_stop_or_whole_bar_wick_controls_liquidation() {
    for (path, liquidated) in [
        (INTRABAR_SAME_BAR_OLHC_PATH, true),
        (INTRABAR_SAME_BAR_OHLC_PATH, false),
    ] {
        let mut request = fixture(&[FLAT, [100.0, 145.0, 85.0, 100.0]], 1, path);
        request.intent.entry_size[0] = 190.0;
        request.account.leverage = 20.0;
        request.account.maintenance_ratio = 0.05;
        let result = ladder(request, 1).execute_checked().unwrap();
        assert_eq!(result.liquidated, liquidated);
        if liquidated {
            let witness = result.multi_tp_liquidation.unwrap();
            near(witness.reference_price, 99.7229916897507);
            near(witness.post_fill_equity, 810.0);
            near(witness.zero_equity_adjustment, -810.0);
            assert_eq!(result.audit.fills[1].price, 99.0);
            assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_LIQUIDATION);
        } else {
            near(result.final_equity, 4_420.0);
            assert_eq!(
                result.audit.fills.last().unwrap().reason,
                INTRABAR_FILL_STOP_LOSS
            );
        }
        accounting(&result, 1_000.0, 1.0);
    }
}

#[test]
fn solvent_open_exit_is_not_liquidated_by_later_wick() {
    let mut request = fixture(
        &[FLAT, FLAT, [80.0, 100.0, 40.0, 100.0]],
        1,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    request.intent.entry_size[0] = 19.0;
    request.intent.exit_long[1] = true;
    request.account.fee_rate = 0.0004;
    let result = ladder(request, 1).execute_checked().unwrap();
    near(result.final_equity, 618.632);
    assert!(!result.liquidated);
    assert_eq!(result.audit.fills[1].price, 80.0);
    assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_TECHNICAL_EXIT);
    accounting(&result, 1_000.0, 1.0);
}

#[test]
fn genuine_open_insolvency_precedes_exit_even_with_zero_maintenance_ratio() {
    for (open, maintenance) in [(47.6, 0.005), (40.0, 0.005), (40.0, 0.0)] {
        let mut request = fixture(
            &[FLAT, FLAT, [open, 100.0, open, 100.0]],
            1,
            INTRABAR_SAME_BAR_OHLC_PATH,
        );
        request.intent.entry_size[0] = 19.0;
        request.intent.exit_long[1] = true;
        request.account.fee_rate = 0.0004;
        request.account.maintenance_ratio = maintenance;
        let result = ladder(request, 1).execute_checked().unwrap();
        assert!(result.liquidated);
        assert_eq!(result.liquidation_bar, 2);
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_LIQUIDATION);
        assert_eq!(result.audit.fills[1].price, open.floor());
        assert!(result.multi_tp_liquidation.is_some());
        accounting(&result, 1_000.0, 1.0);
    }
}

#[test]
fn entry_fee_is_part_of_new_profile_initial_margin_admission() {
    let mut request = fixture(&[FLAT, FLAT], 1, INTRABAR_SAME_BAR_OHLC_PATH);
    request.account.leverage = 1.0;
    request.account.fee_rate = 0.0004;
    let legacy = request.execute();
    assert_eq!(legacy.final_position, 10.0);
    near(legacy.final_equity, 999.6);
    let corrected = ladder(request.clone(), 1).execute_checked().unwrap();
    assert_eq!(corrected.rejected_count, 1);
    assert_eq!(corrected.fill_count, 0);
    assert_eq!(corrected.final_equity, 1_000.0);
    request.intent.entry_size[0] = 9.0;
    let admitted = ladder(request, 1).execute_checked().unwrap();
    assert_eq!(admitted.final_position, 9.0);
    near(admitted.final_equity, 999.64);
}

#[test]
fn technical_reversal_and_final_close_only_exit_actual_residual_and_keep_campaign_ids() {
    let rows = [FLAT, [100.0, 115.0, 95.0, 100.0], FLAT];
    for reversal in [false, true] {
        let mut request = fixture(&rows, 1, INTRABAR_SAME_BAR_OHLC_PATH);
        let mut plans = vec![targets(1, 1.0); 3];
        if reversal {
            request.intent.entry_side[1] = -1;
            request.intent.stop_value[1] = 110.0;
            plans[1] = targets(-1, 1.0);
            request.contract.close_on_last_bar = true;
        } else {
            request.intent.exit_long[1] = true;
        }
        let result = configure(request, plans).execute_checked().unwrap();
        assert_eq!(result.audit.fills[2].qty, 8.0);
        assert_eq!(result.audit.fills[2].campaign_id, 1);
        assert_eq!(
            result.audit.fills[2].reason,
            if reversal {
                INTRABAR_FILL_REVERSAL_EXIT
            } else {
                INTRABAR_FILL_TECHNICAL_EXIT
            }
        );
        if reversal {
            assert_eq!(result.audit.fills[3].reason, INTRABAR_FILL_REVERSAL_ENTRY);
            assert_eq!(result.audit.fills[3].campaign_id, 2);
            assert_eq!(result.audit.fills[4].reason, INTRABAR_FILL_FINAL_CLOSE);
            assert_eq!(result.audit.fills[4].campaign_id, 2);
        }
        near(result.final_equity, 1_020.0);
        accounting(&result, 1_000.0, 1.0);
    }
}

#[test]
fn share_minima_do_not_strand_whole_residual_risk_exits() {
    let mut request = fixture(
        &[FLAT, [100.0, 145.0, 85.0, 100.0]],
        1,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    request.intent.entry_size[0] = 9.0;
    request.account.min_qty = 2.0;
    request.account.min_notional = 200.0;
    let row = targets(1, 1.0)
        .into_iter()
        .map(|mut target| {
            target.quantity = QuantitySpecV1::FixedLots(2);
            target
        })
        .collect::<Vec<_>>();
    let result = configure(request, vec![row; 2]).execute_checked().unwrap();
    assert_eq!(result.audit.fills.last().unwrap().qty, 1.0);
    assert_eq!(
        result.audit.fills.last().unwrap().reason,
        INTRABAR_FILL_STOP_LOSS
    );
    assert_eq!(result.final_position, 0.0);
    accounting(&result, 1_000.0, 1.0);
}

#[test]
fn unsupported_shapes_and_infeasible_quotas_fail_closed_before_execution() {
    assert!(IntrabarMultiTpPlanV1::new(vec![]).is_err());
    assert!(IntrabarMultiTpPlanV1::new(vec![vec![]]).is_err());
    assert!(IntrabarMultiTpPlanV1::new(vec![targets(1, 1.0), vec![]]).is_err());
    let mut over = targets(1, 1.0);
    over[0].quantity = QuantitySpecV1::Share {
        numerator: 1,
        denominator: 1,
    };
    assert!(IntrabarMultiTpPlanV1::new(vec![over]).is_err());
    let base = fixture(&[FLAT, FLAT], 1, INTRABAR_SAME_BAR_OHLC_PATH);
    for kind in 0..4 {
        let mut request = base.clone();
        match kind {
            0 => request.contract.same_bar_policy = INTRABAR_SAME_BAR_TP_FIRST,
            1 => request.account.qty_step = 0.0,
            2 => request.account.tick_size = 0.0,
            _ => request.intent.take_profit_value[0] = 110.0,
        }
        assert!(
            request
                .with_multi_tp(IntrabarMultiTpPlanV1::new(vec![targets(1, 1.0); 2]).unwrap())
                .is_err()
        );
    }
    assert!(
        base.clone()
            .with_multi_tp(IntrabarMultiTpPlanV1::new(vec![targets(1, 1.0)]).unwrap())
            .is_err()
    );
    let configured = ladder(base.clone(), 1);
    assert!(
        configured
            .with_multi_tp(IntrabarMultiTpPlanV1::new(vec![targets(1, 1.0); 2]).unwrap())
            .is_err()
    );
    for kind in 0..4 {
        let mut request = base.clone();
        let mut row = targets(1, 1.0);
        match kind {
            0 => request.account.min_qty = 3.0,
            1 => request.intent.stop_value[0] = 101.0,
            2 => row[0].level = LevelSpecV1::AbsoluteTicks(99),
            _ => row[0].quantity = QuantitySpecV1::FixedLots(10),
        }
        assert!(configure(request, vec![row; 2]).execute_checked().is_err());
    }
}

#[test]
fn float_grid_bridge_checks_exact_forward_roundtrip_without_epsilon_repair() {
    assert_eq!(multi_tp::grid_value(3, 0.1).unwrap(), 3.0 * 0.1);
    assert!(multi_tp::grid_value(1_i64 << 54, 1.0).is_err());
    assert!(multi_tp::grid_value(3, 0.0).is_err());
    let request = fixture(&[FLAT, FLAT], 1, INTRABAR_SAME_BAR_OHLC_PATH);
    let configured = ladder(request, 1);
    assert!(
        configured
            .resolve_multi_tp_entry(0, 1, 1.25, 100.0, 90.0)
            .is_err()
    );
    assert!(
        configured
            .resolve_multi_tp_entry(0, 1, 10.0, 100.25, 90.0)
            .is_err()
    );
    assert!(
        configured
            .resolve_multi_tp_entry(99, 1, 10.0, 100.0, 90.0)
            .is_err()
    );
}

#[test]
fn retention_repeat_and_work_capture_preserve_financial_owner_results() {
    let base = fixture(
        &[FLAT, [100.0, 145.0, 85.0, 100.0]],
        1,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    let reference = ladder(base.clone(), 1).execute_checked().unwrap();
    for (profile, limit) in [
        (IntrabarOutputProfileV1::Score, 0),
        (IntrabarOutputProfileV1::Compact, 0),
        (IntrabarOutputProfileV1::Audit, 0),
        (IntrabarOutputProfileV1::Audit, 1),
        (IntrabarOutputProfileV1::Audit, 1_000),
    ] {
        let mut raw = base.clone();
        raw.output = profile;
        raw.audit_detail_limit = limit;
        let request = ladder(raw, 1);
        let first = request.execute_checked().unwrap();
        let repeated = request.execute_checked().unwrap();
        let mut work = ExecutionWorkProbeV1::new();
        let observed = request.execute_observed(&mut work).unwrap();
        for result in [&first, &repeated, &observed] {
            assert_eq!(
                result.final_equity.to_bits(),
                reference.final_equity.to_bits()
            );
            assert_eq!(
                result.total_turnover.to_bits(),
                reference.total_turnover.to_bits()
            );
            assert_eq!(result.fill_count, 6);
            assert_eq!(result.multi_tp_terminal, reference.multi_tp_terminal);
            assert_eq!(result.terminal_fingerprint, terminal_fingerprint(result));
        }
        assert_eq!(first.terminal_fingerprint, repeated.terminal_fingerprint);
        let snapshot = work.snapshot();
        assert_eq!(snapshot.commands, Some(6));
        assert_eq!(snapshot.fills, Some(6));
        assert_eq!(snapshot.account_starts, Some(1));
        if profile != IntrabarOutputProfileV1::Audit {
            assert!(first.audit.fills.is_empty());
        } else {
            assert!(first.audit.fills.len() <= limit);
        }
    }
}

#[test]
fn disabled_profile_keeps_legacy_fingerprint_metadata_and_fills() {
    let mut request = fixture(
        &[FLAT, [100.0, 115.0, 85.0, 100.0]],
        1,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    request.intent.take_profit_value[0] = 110.0;
    let first = request.execute();
    let checked = request.execute_checked().unwrap();
    assert_eq!(first.terminal_fingerprint, checked.terminal_fingerprint);
    assert_eq!(first.request_fingerprint, checked.request_fingerprint);
    assert!(first.multi_tp_policy_id.is_none());
    assert!(first.multi_tp_terminal.is_none());
    assert!(first.multi_tp_liquidation.is_none());
    assert!(
        first
            .audit
            .fills
            .iter()
            .all(|fill| fill.campaign_id == 0 && fill.target_index == -1)
    );
    assert_eq!(first.fill_count, 2);
    near(first.final_equity, 1_100.0);
}
