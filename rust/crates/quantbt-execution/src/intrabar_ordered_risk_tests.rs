use super::*;
use quantbt_domain::contingent_contract::{LevelSpecV1, QuantitySpecV1};
use quantbt_domain::quantity_contract::RoundingMode;

const FLAT: [f64; 4] = [100.0; 4];

fn fixture(rows: &[[f64; 4]], side: i8, qty: f64) -> IntrabarRequestV1 {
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
            vec![qty; n],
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
            20.0,
            0.05,
            0.0,
            1.0,
            0.0,
            0.0,
            INTRABAR_SIZING_UNITS,
            0.0,
            1.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        )
        .unwrap(),
        IntrabarContractConfigV1::new(
            INTRABAR_BAR_TIMESTAMP_CLOSE,
            if side > 0 {
                INTRABAR_SAME_BAR_OLHC_PATH
            } else {
                INTRABAR_SAME_BAR_OHLC_PATH
            },
            INTRABAR_TP_LIMIT_CONSERVATIVE,
            false,
        )
        .unwrap(),
        None,
        IntrabarOutputProfileV1::Audit,
        100,
    )
    .unwrap()
}

fn ordered(request: IntrabarRequestV1) -> IntrabarRequestV1 {
    request
        .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::PostEntryFeeV1)
        .unwrap()
        .with_risk_order_policy(IntrabarRiskOrderPolicyV1::ChronologicalPathV1)
        .unwrap()
}

fn funding(request: &mut IntrabarRequestV1, bar: usize, rate: f64) {
    let market = Arc::get_mut(&mut request.market).unwrap();
    market.funding[bar] = rate;
    market.funding_mask[bar] = true;
}

fn near(actual: f64, expected: f64) {
    assert!((actual - expected).abs() < 1e-8, "{actual} != {expected}");
}

fn reconcile(result: &IntrabarExecutionResultV1) {
    let facts = result.executed_outcomes.as_ref().unwrap();
    assert!(!facts.invalid);
    near(
        facts.initial_equity + facts.total_realized - result.total_fee - result.total_funding
            + facts.total_account_adjustment
            + facts.terminal_unrealized,
        result.final_equity,
    );
    assert_eq!(
        facts.event_count,
        facts.rows.len() as u64 + facts.dropped_rows
    );
}

fn plan(side: i8, lots: i64, n: usize) -> IntrabarMultiTpPlanV1 {
    IntrabarMultiTpPlanV1::new(vec![
        vec![MultiTpTargetV1 {
            level: LevelSpecV1::AbsoluteTicks(if side > 0 { 110 } else { 90 }),
            quantity: QuantitySpecV1::FixedLots(lots),
            rounding: RoundingMode::Exact,
        }];
        n
    ])
    .unwrap()
}

#[test]
fn policy_requires_explicit_path_and_post_fee_and_keeps_canonical_identity() {
    let raw = fixture(&[FLAT, FLAT], 1, 19.0);
    assert_eq!(
        raw.risk_order_policy(),
        IntrabarRiskOrderPolicyV1::LegacyProtectionFirstV1
    );
    assert_eq!(
        IntrabarRiskOrderPolicyV1::try_from(1).unwrap().name(),
        "legacy_protection_first_v1"
    );
    assert_eq!(
        IntrabarRiskOrderPolicyV1::try_from(2).unwrap().name(),
        "chronological_path_v1"
    );
    for code in [0, 3, 255] {
        assert!(IntrabarRiskOrderPolicyV1::try_from(code).is_err());
    }
    assert!(
        raw.clone()
            .with_risk_order_policy(IntrabarRiskOrderPolicyV1::ChronologicalPathV1)
            .is_err()
    );
    for path in [
        INTRABAR_SAME_BAR_CONSERVATIVE,
        INTRABAR_SAME_BAR_STOP_FIRST,
        INTRABAR_SAME_BAR_TP_FIRST,
    ] {
        let mut request = raw.clone();
        request.contract.same_bar_policy = path;
        assert!(
            request
                .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::PostEntryFeeV1)
                .unwrap()
                .with_risk_order_policy(IntrabarRiskOrderPolicyV1::ChronologicalPathV1)
                .is_err()
        );
    }
    let new = ordered(raw.clone());
    assert!(
        new.clone()
            .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::LegacyPreFeeV1)
            .is_err()
    );
    let restored = new
        .with_risk_order_policy(IntrabarRiskOrderPolicyV1::LegacyProtectionFirstV1)
        .unwrap()
        .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::LegacyPreFeeV1)
        .unwrap();
    assert_eq!(restored.fingerprint, raw.fingerprint);
    let default = raw
        .clone()
        .with_risk_order_policy(IntrabarRiskOrderPolicyV1::LegacyProtectionFirstV1)
        .unwrap();
    assert_eq!(default.fingerprint, raw.fingerprint);
    assert_eq!(
        default.execute_checked().unwrap().terminal_fingerprint,
        raw.execute_checked().unwrap().terminal_fingerprint
    );

    let mut raw = raw;
    raw.account.qty_step = 1.0;
    raw.account.tick_size = 1.0;
    let first = ordered(raw.clone()).with_multi_tp(plan(1, 1, 2)).unwrap();
    let second = raw
        .with_multi_tp(plan(1, 1, 2))
        .unwrap()
        .with_risk_order_policy(IntrabarRiskOrderPolicyV1::ChronologicalPathV1)
        .unwrap();
    assert_eq!(first.fingerprint, second.fingerprint);
    assert!(
        second
            .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::LegacyPreFeeV1)
            .is_err()
    );
}

#[test]
fn risk_before_stop_long_short_preserves_legacy_counterexample_and_retention_identity() {
    for (side, row, crossing) in [
        (1, [100.0, 100.0, 80.0, 100.0], 18_000.0 / 180.5),
        (-1, [100.0, 120.0, 100.0, 100.0], 20_000.0 / 199.5),
    ] {
        let raw = fixture(&[FLAT, row], side, 190.0);
        // Legacy protection-first reaches negative equity; its metric guard
        // panics instead of returning a completed account. Preserve that fact.
        assert!(std::panic::catch_unwind(|| raw.execute_checked()).is_err());
        let mut identity = None;
        for output in [
            IntrabarOutputProfileV1::Score,
            IntrabarOutputProfileV1::Compact,
            IntrabarOutputProfileV1::Audit,
        ] {
            let mut request = raw.clone();
            request.output = output;
            let result = ordered(request).execute_checked().unwrap();
            assert_eq!(result.risk_order_policy_id, "chronological_path_v1");
            assert!(result.liquidated);
            assert_eq!(result.final_equity, 0.0);
            assert_eq!(result.final_position, 0.0);
            assert_eq!(result.fill_count, 2);
            assert_eq!(result.liquidation_bar, 1);
            near(
                result.multi_tp_liquidation.unwrap().reference_price,
                crossing,
            );
            if let Some(previous) = identity {
                assert_eq!(result.terminal_fingerprint, previous);
            }
            identity = Some(result.terminal_fingerprint);
            if output == IntrabarOutputProfileV1::Audit {
                assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_LIQUIDATION);
                near(result.audit.fills[1].price, crossing);
                let facts = result.executed_outcomes.as_ref().unwrap();
                assert_eq!(
                    facts.rows.iter().map(|row| row.kind).collect::<Vec<_>>(),
                    vec![0, 0, 2]
                );
                reconcile(&result);
            } else {
                assert!(result.executed_outcomes.is_none());
            }
        }
    }
}

#[test]
fn stop_before_risk_exits_solvent_without_retrospective_wick_liquidation() {
    for (side, row) in [
        (1, [100.0, 130.0, 1.0, 100.0]),
        (-1, [100.0, 200.0, 70.0, 100.0]),
    ] {
        let result = ordered(fixture(&[FLAT, row], side, 19.0))
            .execute_checked()
            .unwrap();
        assert_eq!(result.final_equity, 810.0);
        assert!(!result.liquidated);
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_STOP_LOSS);
        reconcile(&result);
    }
}

#[test]
fn risk_stop_and_target_ties_have_declared_priority() {
    for (side, qty, stop, row) in [
        (1, 16.0, 75.0, [100.0, 100.0, 50.0, 100.0]),
        (-1, 8.0, 150.0, [100.0, 200.0, 100.0, 100.0]),
    ] {
        let mut request = fixture(&[FLAT, row], side, qty);
        request.account.maintenance_ratio = 0.5;
        request.intent.stop_value[0] = stop;
        let result = ordered(request).execute_checked().unwrap();
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_LIQUIDATION);
        near(result.audit.fills[1].price, stop);
        reconcile(&result);
    }
    for side in [-1, 1] {
        for qty in [19.0, 200.0] {
            let mut request = fixture(&[FLAT, FLAT], side, qty);
            request.intent.stop_value[0] = 100.0;
            request.intent.take_profit_value[0] = 100.0;
            let result = ordered(request).execute_checked().unwrap();
            if qty == 200.0 {
                // Equity equals maintenance before any protective order exists.
                assert_eq!(result.rejected_count, 1);
                assert!(result.audit.fills.is_empty());
                assert_eq!(result.ambiguity_count, 0);
                assert!(!result.liquidated);
                near(result.final_equity, 1000.0);
            } else {
                assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_STOP_LOSS);
                assert_eq!(result.ambiguity_count, 1);
            }
            reconcile(&result);
        }
    }
}

#[test]
fn opening_funding_risk_precedes_commands_and_zero_cost_still_records_settlement() {
    for side in [-1, 1] {
        for rate in [0.0, 0.01] {
            let mut request = fixture(&[FLAT, FLAT, FLAT], side, 190.0);
            request.contract.bar_timestamp_semantics = INTRABAR_BAR_TIMESTAMP_OPEN;
            request.intent.exit_long[1] = true;
            request.intent.exit_short[1] = true;
            funding(&mut request, 1, 0.01 * f64::from(side));
            funding(&mut request, 2, rate * f64::from(side));
            let result = ordered(request).execute_checked().unwrap();
            near(result.total_funding, rate * 19_000.0);
            assert_eq!(
                result.paths.as_ref().unwrap().event_flags[1] & INTRABAR_FLAG_FUNDING,
                0
            );
            assert_ne!(
                result.paths.as_ref().unwrap().event_flags[2] & INTRABAR_FLAG_FUNDING,
                0
            );
            assert_eq!(
                result.audit.fills[1].reason,
                if rate == 0.0 {
                    INTRABAR_FILL_TECHNICAL_EXIT
                } else {
                    INTRABAR_FILL_LIQUIDATION
                }
            );
            let facts = result.executed_outcomes.as_ref().unwrap();
            assert_eq!(facts.rows[1].kind, 1);
            near(facts.rows[1].funding_cost, rate * 19_000.0);
            reconcile(&result);
        }
    }
}

#[test]
fn true_opening_failure_beats_credit_and_exit_but_initial_margin_deficit_does_not() {
    for (side, insolvent, solvent) in [
        (1, [40.0; 4], [80.0, 100.0, 1.0, 80.0]),
        (-1, [160.0; 4], [120.0, 200.0, 100.0, 120.0]),
    ] {
        for (row, liquidated, equity) in [(insolvent, true, 0.0), (solvent, false, 620.0)] {
            let mut request = fixture(&[FLAT, FLAT, row], side, 19.0);
            request.account.leverage = 2.0;
            request.contract.bar_timestamp_semantics = INTRABAR_BAR_TIMESTAMP_OPEN;
            request.intent.exit_long[1] = true;
            request.intent.exit_short[1] = true;
            funding(&mut request, 2, -f64::from(side));
            if !liquidated {
                Arc::get_mut(&mut request.market).unwrap().funding_mask[2] = false;
            }
            let result = ordered(request).execute_checked().unwrap();
            assert_eq!(result.liquidated, liquidated);
            assert_eq!(result.final_equity, equity);
            assert_eq!(result.total_funding, 0.0);
            assert_eq!(
                result.audit.fills[1].reason,
                if liquidated {
                    INTRABAR_FILL_LIQUIDATION
                } else {
                    INTRABAR_FILL_TECHNICAL_EXIT
                }
            );
            reconcile(&result);
        }
    }
}

#[test]
fn closing_price_breach_is_not_rescued_by_credit_and_close_funding_can_liquidate() {
    for side in [-1, 1] {
        for price_breach in [false, true] {
            let row = if price_breach {
                if side > 0 {
                    [100.0, 100.0, 90.0, 90.0]
                } else {
                    [100.0, 110.0, 100.0, 110.0]
                }
            } else {
                FLAT
            };
            let mut request = fixture(&[FLAT, row], side, 190.0);
            request.intent.stop_value.fill(f64::NAN);
            funding(
                &mut request,
                1,
                if price_breach {
                    -0.1 * f64::from(side)
                } else {
                    0.01 * f64::from(side)
                },
            );
            let result = ordered(request).execute_checked().unwrap();
            assert!(result.liquidated);
            near(result.total_funding, if price_breach { 0.0 } else { 190.0 });
            let kinds = result
                .executed_outcomes
                .as_ref()
                .unwrap()
                .rows
                .iter()
                .map(|row| row.kind)
                .collect::<Vec<_>>();
            assert_eq!(
                kinds,
                if price_breach {
                    vec![0, 0, 2]
                } else {
                    vec![0, 1, 0, 2]
                }
            );
            reconcile(&result);
        }
    }
}

#[test]
fn multi_tp_close_arrival_risk_precedes_credit_only_under_new_policy() {
    for (side, row, lots, remaining, maintenance) in [
        (1, [100.0, 110.0, 99.0, 100.0], 5, 7.0, 175.0),
        (-1, [100.0, 101.0, 90.0, 100.0], 10, 2.0, 50.0),
    ] {
        let mut request = fixture(&[FLAT, row], side, 12.0);
        request.account.qty_step = 1.0;
        request.account.tick_size = 1.0;
        request.account.fee_rate = 0.5;
        request.account.maintenance_ratio = 0.25;
        funding(&mut request, 1, -0.1 * f64::from(side));
        let legacy = request.with_multi_tp(plan(side, lots, 2)).unwrap();
        let old = legacy.execute_checked().unwrap();
        let new = legacy
            .with_risk_order_policy(IntrabarRiskOrderPolicyV1::ChronologicalPathV1)
            .unwrap()
            .execute_checked()
            .unwrap();
        assert!(!old.liquidated);
        near(old.final_position, f64::from(side) * remaining);
        near(old.total_funding, -remaining * 10.0);
        near(old.final_equity, maintenance + remaining * 10.0);
        assert!(new.liquidated);
        assert_eq!(new.total_funding, 0.0);
        assert_eq!(new.audit.fills[1].reason, INTRABAR_FILL_TAKE_PROFIT);
        assert_eq!(new.audit.fills[2].reason, INTRABAR_FILL_LIQUIDATION);
        let witness = new.multi_tp_liquidation.unwrap();
        assert_eq!(witness.reference_price, 100.0);
        assert_eq!(witness.pre_fill_equity, maintenance);
        assert_eq!(witness.maintenance_margin, maintenance);
        reconcile(&old);
        reconcile(&new);
    }
}

#[test]
fn actual_entry_slippage_is_marked_to_open_before_risk() {
    for side in [-1, 1] {
        let mut request = fixture(&[FLAT, FLAT], side, 180.0);
        request.account.slippage_rate = 0.01;
        request.execution_model = ExecutionModelPlanV1::legacy(0.01).unwrap();
        // The proposed fill alone leaves 820 against maintenance of 900.
        let rejected = ordered(request.clone()).execute_checked().unwrap();
        assert_eq!(rejected.rejected_count, 1);
        assert!(rejected.audit.fills.is_empty());
        assert!(!rejected.liquidated);
        assert_eq!(rejected.total_fee, 0.0);
        near(rejected.final_equity, 1_000.0);
        reconcile(&rejected);

        // An admitted entry may still cross the identical boundary at funding.
        request.account.initial_capital = 1_180.0;
        funding(&mut request, 1, f64::from(side) * 0.01);
        let result = ordered(request).execute_checked().unwrap();
        let witness = result.multi_tp_liquidation.unwrap();
        assert!(result.liquidated);
        assert_eq!(witness.reference_price, 100.0);
        near(witness.pre_fill_equity, 820.0);
        near(witness.maintenance_margin, 900.0);
        near(witness.post_fill_equity, 640.0);
        near(result.audit.fills[0].price, 100.0 + f64::from(side));
        near(result.audit.fills[1].price, 100.0 - f64::from(side));
        reconcile(&result);
    }
}

#[test]
fn absent_protection_fractional_quantity_fees_and_final_close_use_actual_fills() {
    for (side, row, expected) in [
        (1, [100.0, 110.0, 100.0, 110.0], 1_019.225_25),
        (-1, [100.0, 100.0, 90.0, 90.0], 1_019.775_25),
    ] {
        let mut request = fixture(&[FLAT, row], side, 1.25);
        request.intent.stop_value.fill(f64::NAN);
        request.account.contract_size = 2.0;
        request.account.fee_rate = 0.001;
        request.account.slippage_rate = 0.01;
        request.execution_model = ExecutionModelPlanV1::legacy(0.01).unwrap();
        request.contract.close_on_last_bar = true;
        let result = ordered(request).execute_checked().unwrap();
        assert!(!result.liquidated);
        near(result.final_equity, expected);
        assert_eq!(result.audit.fills[0].qty, 1.25);
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_FINAL_CLOSE);
        reconcile(&result);
    }
}

#[test]
fn target_only_opening_gap_uses_declared_improvement_without_a_quantity_grid() {
    for (side, row, improved_price) in [
        (1, [120.0, 125.0, 115.0, 120.0], 120.0),
        (-1, [80.0, 85.0, 75.0, 80.0], 80.0),
    ] {
        for improve in [false, true] {
            let mut request = fixture(&[FLAT, FLAT, row], side, 1.25);
            request.intent.stop_value.fill(f64::NAN);
            request.intent.take_profit_value[0] = if side > 0 { 110.0 } else { 90.0 };
            request.contract.take_profit_gap_policy = if improve {
                INTRABAR_TP_OPEN_PRICE_IMPROVEMENT
            } else {
                INTRABAR_TP_LIMIT_CONSERVATIVE
            };
            let result = ordered(request).execute_checked().unwrap();
            assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_TAKE_PROFIT);
            near(
                result.audit.fills[1].price,
                if improve {
                    improved_price
                } else if side > 0 {
                    110.0
                } else {
                    90.0
                },
            );
            near(result.final_equity, if improve { 1_025.0 } else { 1_012.5 });
            reconcile(&result);
        }
    }
}

#[test]
fn trailing_updates_apply_only_after_path_and_do_not_revisit_earlier_wicks() {
    for (side, first, second) in [
        (1, [100.0, 110.0, 90.0, 105.0], [105.0, 106.0, 99.0, 100.0]),
        (-1, [100.0, 110.0, 90.0, 95.0], [95.0, 101.0, 94.0, 100.0]),
    ] {
        let mut request = fixture(&[FLAT, first, second], side, 1.25);
        request.intent.level_mode = INTRABAR_LEVEL_PRICE_DISTANCE;
        request.intent.stop_value.fill(f64::NAN);
        request.intent.trailing_value[1] = 5.0;
        let result = ordered(request).execute_checked().unwrap();
        let paths = result.paths.as_ref().unwrap();
        assert_eq!(paths.position[1], f64::from(side) * 1.25);
        assert_eq!(paths.active_stop[1], 100.0);
        assert_eq!(result.audit.fills[1].bar, 2);
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_STOP_LOSS);
        assert_eq!(result.final_equity, 1_000.0);
        reconcile(&result);
    }
}

#[test]
fn chronological_rejects_resolved_nonpositive_levels_without_changing_legacy() {
    for (mode, distance) in [
        (INTRABAR_LEVEL_PRICE_DISTANCE, 150.0),
        (INTRABAR_LEVEL_PERCENT_DISTANCE, 1.5),
    ] {
        for side in [-1, 1] {
            let mut request = fixture(&[FLAT, FLAT], side, 1.25);
            request.intent.level_mode = mode;
            request.intent.stop_value.fill(f64::NAN);
            if side > 0 {
                request.intent.stop_value[0] = distance;
            } else {
                request.intent.take_profit_value[0] = distance;
            }
            let legacy = request.execute_checked().unwrap();
            let error = ordered(request).execute_checked().unwrap_err();
            assert!(error.contains("resolved protection must be positive"));
            assert_eq!(legacy.final_position, f64::from(side) * 1.25);
            assert_eq!(legacy.fill_count, 1);
        }
    }
}

#[test]
fn zero_close_funding_is_applied_once_and_retention_never_changes_economics() {
    let mut request = fixture(&[FLAT, FLAT, FLAT], 1, 1.25);
    request.intent.stop_value.fill(f64::NAN);
    funding(&mut request, 1, 0.0);
    funding(&mut request, 2, 0.01);
    let full = ordered(request.clone()).execute_checked().unwrap();
    assert_eq!(
        full.paths.as_ref().unwrap().event_flags[1] & INTRABAR_FLAG_FUNDING,
        INTRABAR_FLAG_FUNDING
    );
    near(full.final_equity, 998.75);
    near(full.total_funding, 1.25);
    assert_eq!(
        full.executed_outcomes
            .as_ref()
            .unwrap()
            .rows
            .iter()
            .map(|row| row.kind)
            .collect::<Vec<_>>(),
        vec![0, 1, 1]
    );
    for output in [
        IntrabarOutputProfileV1::Score,
        IntrabarOutputProfileV1::Compact,
        IntrabarOutputProfileV1::Audit,
    ] {
        let mut shortened = request.clone();
        shortened.output = output;
        shortened.audit_detail_limit = 1;
        let result = ordered(shortened).execute_checked().unwrap();
        assert_eq!(result.terminal_fingerprint, full.terminal_fingerprint);
        near(result.final_equity, full.final_equity);
        near(result.total_funding, full.total_funding);
        if output == IntrabarOutputProfileV1::Audit {
            reconcile(&result);
            assert_eq!(result.executed_outcomes.as_ref().unwrap().dropped_rows, 2);
        }
    }
    reconcile(&full);
}
