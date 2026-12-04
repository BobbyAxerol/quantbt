use super::super::*;
use quantbt_domain::contingent_contract::{LevelSpecV1, QuantitySpecV1};
use quantbt_domain::quantity_contract::RoundingMode;

const FLAT: [f64; 4] = [100.0; 4];

fn fixture(rows: &[[f64; 4]], sides: &[i8]) -> IntrabarRequestV1 {
    let n = rows.len();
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
            sides.to_vec(),
            vec![10.0; n],
            vec![f64::NAN; n],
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
            INTRABAR_SAME_BAR_OHLC_PATH,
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

fn ladder(mut request: IntrabarRequestV1, side: i8) -> IntrabarRequestV1 {
    request
        .intent
        .stop_value
        .fill(if side > 0 { 90.0 } else { 110.0 });
    request.contract.same_bar_policy = if side > 0 {
        INTRABAR_SAME_BAR_OHLC_PATH
    } else {
        INTRABAR_SAME_BAR_OLHC_PATH
    };
    let targets = (1..=4)
        .map(|level| MultiTpTargetV1 {
            level: LevelSpecV1::AbsoluteTicks(100 + i64::from(side) * level * 10),
            quantity: QuantitySpecV1::Share {
                numerator: 1,
                denominator: 5,
            },
            rounding: RoundingMode::Exact,
        })
        .collect::<Vec<_>>();
    let n = request.bar_count();
    request
        .with_multi_tp(IntrabarMultiTpPlanV1::new(vec![targets; n]).unwrap())
        .unwrap()
}

fn funding(request: &mut IntrabarRequestV1, bar: usize, rate: f64) {
    let market = Arc::get_mut(&mut request.market).unwrap();
    market.funding[bar] = rate;
    market.funding_mask[bar] = true;
}

fn journal(result: &IntrabarExecutionResultV1) -> &IntrabarOutcomeJournalV1 {
    result.executed_outcomes.as_ref().unwrap()
}

fn near(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 1e-8,
        "actual={actual:.14}, expected={expected:.14}"
    );
}

fn reconcile(result: &IntrabarExecutionResultV1) {
    let facts = journal(result);
    assert!(!facts.invalid);
    near(
        facts.initial_equity + facts.total_realized - result.total_fee - result.total_funding
            + facts.terminal_unrealized
            + facts.total_account_adjustment,
        result.final_equity,
    );
}

fn assert_complete(result: &IntrabarExecutionResultV1) {
    let facts = journal(result);
    assert_eq!(facts.event_count, facts.rows.len() as u64);
    assert_eq!(facts.dropped_rows, 0);
    let mut campaign_id = 0;
    for (sequence, row) in facts.rows.iter().enumerate() {
        assert_eq!(row.sequence, sequence as u64);
        if row.kind == 0 {
            let fill = &result.audit.fills[row.fill_index as usize];
            assert_eq!(row.bar, fill.bar as usize);
            assert_eq!(row.action_id, fill.campaign_id);
            campaign_id = fill.campaign_id;
            assert_eq!(row.fee.to_bits(), fill.fee.to_bits());
            assert_eq!(row.funding_cost, 0.0);
            assert_eq!(row.account_adjustment, 0.0);
        } else {
            assert_eq!(row.fill_index, -1);
            assert_eq!(row.fee, 0.0);
            assert_eq!(row.realized_delta, 0.0);
            assert_eq!(
                row.action_id,
                if row.kind == 1 && row.position_before != 0.0 {
                    campaign_id
                } else {
                    0
                }
            );
        }
    }
    reconcile(result);
}

#[test]
fn fees_and_terminal_close_use_actual_native_fill_basis() {
    for (side, close, entry, exit, realized) in [
        (1, 110.0, 100.1, 109.89, 58.74),
        (-1, 90.0, 99.9, 90.09, 58.86),
    ] {
        let mut request = fixture(&[FLAT, [100.0, 110.0, 90.0, close]], &[side, 0]);
        request.intent.entry_size[0] = 3.0;
        request.account.contract_size = 2.0;
        request.account.fee_rate = 0.001;
        request.account.slippage_rate = 0.001;
        request.account.tick_size = 0.0;
        request.execution_model = ExecutionModelPlanV1::legacy(0.001).unwrap();
        request.contract.close_on_last_bar = true;
        let result = request.execute_checked().unwrap();
        let facts = journal(&result);
        near(result.audit.fills[0].price, entry);
        near(result.audit.fills[1].price, exit);
        assert_eq!(facts.initial_equity, 1_000.0);
        assert_eq!(facts.rows[0].position_before, 0.0);
        assert_eq!(facts.rows[0].position_after, 3.0 * f64::from(side));
        assert_eq!(facts.rows[0].realized_delta, 0.0);
        assert_eq!(facts.rows[1].position_before, 3.0 * f64::from(side));
        assert_eq!(facts.rows[1].position_after, 0.0);
        near(facts.rows[1].realized_delta, realized);
        near(facts.total_realized, realized);
        assert_eq!(facts.terminal_unrealized, 0.0);
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_FINAL_CLOSE);
        assert_complete(&result);
    }
}

#[test]
fn partial_targets_report_actual_residual_realized_and_unrealized() {
    for (side, row, cost) in [
        (1, [100.0, 115.0, 95.0, 105.0], 8.4),
        (-1, [100.0, 105.0, 85.0, 95.0], -7.6),
    ] {
        let mut request = fixture(&[FLAT, row], &[side, 0]);
        request.account.fee_rate = 0.001;
        funding(&mut request, 1, 0.01);
        let result = ladder(request, side).execute_checked().unwrap();
        let facts = journal(&result);
        assert_eq!(facts.rows.len(), 3);
        assert_eq!(facts.rows[1].position_before, 10.0 * f64::from(side));
        assert_eq!(facts.rows[1].position_after, 8.0 * f64::from(side));
        near(facts.rows[1].realized_delta, 20.0);
        assert_eq!(facts.rows[2].kind, 1);
        assert_eq!(facts.rows[2].position_before, result.final_position);
        assert_eq!(facts.rows[2].position_after, result.final_position);
        near(facts.rows[2].funding_cost, cost);
        assert!(facts.rows.iter().all(|row| row.action_id == 1));
        near(facts.total_realized, 20.0);
        near(facts.terminal_unrealized, 40.0);
        assert_complete(&result);
    }
}

#[test]
fn opening_funding_precedes_exit_and_never_charges_new_entry() {
    for side in [-1, 1] {
        for multi_tp in [false, true] {
            let mut request = fixture(&[FLAT; 3], &[side, 0, 0]);
            request.contract.bar_timestamp_semantics = INTRABAR_BAR_TIMESTAMP_OPEN;
            request.intent.exit_long[1] = side > 0;
            request.intent.exit_short[1] = side < 0;
            funding(&mut request, 1, 0.01);
            funding(&mut request, 2, 0.01);
            let request = if multi_tp {
                ladder(request, side)
            } else {
                request
            };
            let result = request.execute_checked().unwrap();
            let facts = journal(&result);
            assert_eq!(
                facts.rows.iter().map(|row| row.kind).collect::<Vec<_>>(),
                vec![0, 1, 0]
            );
            assert_eq!(
                facts.rows.iter().map(|row| row.bar).collect::<Vec<_>>(),
                vec![1, 2, 2]
            );
            assert_eq!(facts.rows[1].position_before, 10.0 * f64::from(side));
            near(facts.rows[1].funding_cost, 10.0 * f64::from(side));
            assert_eq!(facts.rows[1].action_id, u64::from(multi_tp));
            assert_eq!(facts.rows[2].fill_index, 1);
            assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_TECHNICAL_EXIT);
            assert_complete(&result);
        }
    }
}

#[test]
fn close_funding_precedes_terminal_close() {
    for side in [-1, 1] {
        for multi_tp in [false, true] {
            let mut request = fixture(&[FLAT; 2], &[side, 0]);
            request.contract.close_on_last_bar = true;
            funding(&mut request, 1, -0.01);
            let request = if multi_tp {
                ladder(request, side)
            } else {
                request
            };
            let result = request.execute_checked().unwrap();
            let facts = journal(&result);
            assert_eq!(
                facts.rows.iter().map(|row| row.kind).collect::<Vec<_>>(),
                vec![0, 1, 0]
            );
            near(facts.rows[1].funding_cost, -10.0 * f64::from(side));
            assert_eq!(facts.rows[1].action_id, u64::from(multi_tp));
            assert_eq!(facts.rows[2].position_after, 0.0);
            assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_FINAL_CLOSE);
            assert_complete(&result);
        }
    }
}

#[test]
fn legacy_protective_exit_does_not_invent_close_funding() {
    for (side, row, target, reason) in [
        (
            1,
            [100.0, 115.0, 100.0, 100.0],
            110.0,
            INTRABAR_FILL_TAKE_PROFIT,
        ),
        (
            -1,
            [100.0, 100.0, 85.0, 100.0],
            90.0,
            INTRABAR_FILL_TAKE_PROFIT,
        ),
        (
            1,
            [100.0, 100.0, 85.0, 100.0],
            90.0,
            INTRABAR_FILL_STOP_LOSS,
        ),
        (
            -1,
            [100.0, 115.0, 100.0, 100.0],
            110.0,
            INTRABAR_FILL_STOP_LOSS,
        ),
    ] {
        let mut request = fixture(&[FLAT, row], &[side, 0]);
        if reason == INTRABAR_FILL_TAKE_PROFIT {
            request.intent.take_profit_value[0] = target;
        } else {
            request.intent.stop_value[0] = target;
        }
        funding(&mut request, 1, 0.01);
        let result = request.execute_checked().unwrap();
        assert_eq!(journal(&result).event_count, 2);
        near(
            journal(&result).total_realized,
            if reason == INTRABAR_FILL_TAKE_PROFIT {
                100.0
            } else {
                -100.0
            },
        );
        assert_eq!(result.total_funding, 0.0);
        assert_eq!(result.audit.fills[1].reason, reason);
        assert_complete(&result);
    }
}

#[test]
fn reversal_close_and_entry_are_distinct_actual_facts() {
    let mut request = fixture(&[FLAT, FLAT, [110.0; 4]], &[1, -1, 0]);
    request.account.fee_rate = 0.001;
    let result = request.execute_checked().unwrap();
    let facts = journal(&result);
    assert_eq!(facts.rows.len(), 3);
    assert_eq!(facts.rows[1].position_before, 10.0);
    assert_eq!(facts.rows[1].position_after, 0.0);
    near(facts.rows[1].realized_delta, 100.0);
    assert_eq!(facts.rows[2].position_before, 0.0);
    assert_eq!(facts.rows[2].position_after, -10.0);
    assert_eq!(facts.rows[2].realized_delta, 0.0);
    assert_eq!(facts.rows[1].fill_index, 1);
    assert_eq!(facts.rows[2].fill_index, 2);
    assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_REVERSAL_EXIT);
    assert_eq!(result.audit.fills[2].reason, INTRABAR_FILL_REVERSAL_ENTRY);
    assert_complete(&result);
}

#[test]
fn session_forced_exit_uses_owner_basis() {
    let mut request = fixture(&[FLAT, FLAT, [110.0; 4]], &[1, 0, 0]);
    request.session = Some(
        IntrabarSessionConfigV1::new(
            vec![1; 3],
            vec![true; 3],
            vec![false, false, true],
            INTRABAR_SESSION_ENTRY_CURRENT,
            INTRABAR_SESSION_COUNTER_FILLED,
            INTRABAR_SESSION_REENTRY_ALLOW,
            -1,
            -1,
            false,
            true,
        )
        .unwrap(),
    );
    let result = request.execute_checked().unwrap();
    let facts = journal(&result);
    assert_eq!(facts.rows[1].position_before, 10.0);
    assert_eq!(facts.rows[1].position_after, 0.0);
    near(facts.rows[1].realized_delta, 100.0);
    assert_eq!(
        result.audit.fills[1].reason,
        INTRABAR_FILL_SESSION_FORCED_EXIT
    );
    assert_complete(&result);
}

#[test]
fn legacy_liquidations_keep_gross_loss_separate_from_zero_reset() {
    for gap in [false, true] {
        let rows = if gap {
            [FLAT, FLAT, [49.0; 4], FLAT]
        } else {
            [FLAT, [100.0, 100.0, 49.0, 100.0], FLAT, FLAT]
        };
        let mut request = fixture(&rows, &[1, 0, 0, 0]);
        request.intent.entry_size[0] = 20.0;
        request.account.fee_rate = 0.001;
        let result = request.execute_checked().unwrap();
        let facts = journal(&result);
        assert!(result.liquidated);
        assert_eq!(facts.rows.len(), 3);
        assert_eq!(facts.rows[1].kind, 0);
        assert_eq!(facts.rows[1].fill_index, 1);
        assert_eq!(facts.rows[1].position_before, 20.0);
        assert_eq!(facts.rows[1].position_after, 0.0);
        near(facts.rows[1].realized_delta, -1_020.0);
        near(facts.rows[1].fee, 0.98);
        let adjustment = &facts.rows[2];
        assert_eq!(adjustment.kind, 2);
        assert_eq!(adjustment.bar, if gap { 2 } else { 1 });
        assert_eq!(adjustment.position_before, 0.0);
        assert_eq!(adjustment.position_after, 0.0);
        assert_eq!(adjustment.funding_cost, 0.0);
        near(adjustment.account_adjustment, 22.98);
        near(facts.total_realized, -1_020.0);
        near(facts.total_account_adjustment, 22.98);
        assert_eq!(result.fill_count, 2);
        assert_complete(&result);
    }
}

#[test]
fn multi_tp_liquidation_orders_fill_then_account_adjustment() {
    let mut request = fixture(&[FLAT, [100.0, 145.0, 85.0, 100.0]], &[1, 0]);
    request.intent.entry_size[0] = 190.0;
    request.account.leverage = 20.0;
    request.account.maintenance_ratio = 0.05;
    let mut request = ladder(request, 1);
    request.contract.same_bar_policy = INTRABAR_SAME_BAR_OLHC_PATH;
    let result = request.execute_checked().unwrap();
    let facts = journal(&result);
    assert!(result.liquidated);
    assert_eq!(facts.rows.len(), 3);
    assert_eq!(facts.rows[1].kind, 0);
    near(facts.rows[1].realized_delta, -190.0);
    assert_eq!(facts.rows[2].kind, 2);
    near(facts.rows[2].account_adjustment, -810.0);
    near(facts.total_realized, -190.0);
    near(facts.total_account_adjustment, -810.0);
    assert_complete(&result);
}

#[test]
fn multi_tp_funding_liquidation_orders_funding_fill_then_adjustment() {
    let mut request = fixture(&[FLAT; 3], &[1, 0, 0]);
    request.intent.entry_size[0] = 19.0;
    request.intent.exit_long[1] = true;
    request.contract.bar_timestamp_semantics = INTRABAR_BAR_TIMESTAMP_OPEN;
    funding(&mut request, 2, 0.525);
    let result = ladder(request, 1).execute_checked().unwrap();
    let facts = journal(&result);
    assert!(result.liquidated);
    assert_eq!(
        facts.rows.iter().map(|row| row.kind).collect::<Vec<_>>(),
        vec![0, 1, 0, 2]
    );
    assert_eq!(facts.rows[1].position_before, 19.0);
    near(facts.rows[1].funding_cost, 997.5);
    assert_eq!(facts.rows[2].fill_index, 1);
    assert_eq!(facts.rows[2].position_after, 0.0);
    assert_eq!(facts.rows[2].realized_delta, 0.0);
    near(facts.rows[3].account_adjustment, -2.5);
    assert_complete(&result);
}

#[test]
fn truncated_journals_keep_totals_and_do_not_displace_legacy_audit() {
    let mut liquidation = fixture(&[FLAT, [100.0, 100.0, 49.0, 100.0]], &[1, 0]);
    liquidation.intent.entry_size[0] = 20.0;
    liquidation.account.fee_rate = 0.001;
    let mut partial = fixture(&[FLAT, [100.0, 115.0, 95.0, 105.0]], &[1, 0]);
    funding(&mut partial, 1, 0.01);
    let ambiguous = ladder(fixture(&[FLAT, [100.0, 145.0, 85.0, 100.0]], &[1, 0]), 1);
    for request in [liquidation, ladder(partial, 1), ambiguous] {
        let complete = request.execute_checked().unwrap();
        let full = journal(&complete);
        let old_rows = complete.audit.fills.len() + complete.audit.ambiguity_bar.len();
        for limit in [0, 1, 2] {
            let mut capped_request = request.clone();
            capped_request.audit_detail_limit = limit;
            let capped = capped_request.execute_checked().unwrap();
            let facts = journal(&capped);
            assert_eq!(
                facts.rows.as_slice(),
                &full.rows[..limit.min(full.rows.len())]
            );
            assert_eq!(facts.event_count, full.event_count);
            assert_eq!(
                facts.dropped_rows,
                full.event_count - facts.rows.len() as u64
            );
            assert_eq!(
                facts.total_realized.to_bits(),
                full.total_realized.to_bits()
            );
            assert_eq!(
                facts.total_account_adjustment.to_bits(),
                full.total_account_adjustment.to_bits()
            );
            assert_eq!(
                facts.terminal_unrealized.to_bits(),
                full.terminal_unrealized.to_bits()
            );
            assert_eq!(
                capped.final_equity.to_bits(),
                complete.final_equity.to_bits()
            );
            assert_eq!(capped.terminal_fingerprint, complete.terminal_fingerprint);
            assert_eq!(capped.fill_count, complete.fill_count);
            assert_eq!(capped.total_fee.to_bits(), complete.total_fee.to_bits());
            assert_eq!(
                capped.total_funding.to_bits(),
                complete.total_funding.to_bits()
            );
            assert_eq!(
                capped.audit.fills.len() + capped.audit.ambiguity_bar.len(),
                limit.min(old_rows)
            );
            if complete.ambiguity_count == 1 && limit == 2 {
                assert_eq!(capped.audit.fills.len(), 1);
                assert_eq!(capped.audit.ambiguity_bar.len(), 1);
                assert_eq!(facts.rows[1].kind, 0);
            }
            reconcile(&capped);
        }
    }
}

#[test]
fn score_compact_and_empty_audit_have_distinct_journal_presence() {
    let request = fixture(&[FLAT, [100.0, 105.0, 100.0, 105.0]], &[1, 0]);
    let audit = request.execute_checked().unwrap();
    for profile in [
        IntrabarOutputProfileV1::Score,
        IntrabarOutputProfileV1::Compact,
    ] {
        let mut request = request.clone();
        request.output = profile;
        let result = request.execute_checked().unwrap();
        assert!(result.executed_outcomes.is_none());
        assert_eq!(result.final_equity.to_bits(), audit.final_equity.to_bits());
        assert_eq!(
            result.final_position.to_bits(),
            audit.final_position.to_bits()
        );
        assert_eq!(result.terminal_fingerprint, audit.terminal_fingerprint);
        assert_eq!(result.fill_count, audit.fill_count);
    }
    let mut empty = fixture(&[FLAT], &[0]);
    empty.account.initial_capital = 1_234.5;
    empty.audit_detail_limit = 0;
    let result = empty.execute_checked().unwrap();
    let facts = journal(&result);
    assert_eq!(facts.initial_equity, 1_234.5);
    assert_eq!(facts.event_count, 0);
    assert_eq!(facts.dropped_rows, 0);
    assert_eq!(facts.rows.len(), 0);
    assert_eq!(facts.total_realized, 0.0);
    assert_eq!(facts.total_account_adjustment, 0.0);
    assert_eq!(facts.terminal_unrealized, 0.0);
    assert!(!facts.invalid);
    assert_complete(&result);
}

#[test]
fn nonfinite_observations_are_diagnostic_even_after_truncation() {
    let mut facts = IntrabarOutcomeJournalV1::with_limit(0, 1_000.0);
    let fill = IntrabarFillV1::new(
        2,
        0,
        -1,
        1.0,
        f64::MAX,
        0.0,
        INTRABAR_FILL_TECHNICAL_EXIT,
        false,
        INTRABAR_SAME_BAR_OHLC_PATH,
    );
    facts.record_fill(0, &fill, 1.0, 0.0, -f64::MAX, 1.0);
    facts.record_funding(3, 1.0, f64::NEG_INFINITY);
    facts.record_zero_equity_adjustment(3, f64::INFINITY);
    let mut state = IntrabarStateV1::new(1_000.0);
    state.position = 1.0;
    state.average_entry = -f64::MAX;
    facts.finish(&state, f64::MAX, 1.0);
    assert!(facts.invalid);
    assert!(facts.total_realized.is_infinite());
    assert!(facts.total_account_adjustment.is_infinite());
    assert!(facts.terminal_unrealized.is_infinite());
    assert_eq!(facts.event_count, 3);
    assert_eq!(facts.dropped_rows, 3);
    assert!(facts.rows.is_empty());
    assert!(IntrabarOutcomeJournalV1::with_limit(0, f64::NAN).invalid);
    let mut flat = IntrabarOutcomeJournalV1::with_limit(0, 7.0);
    flat.finish(&IntrabarStateV1::new(7.0), f64::MAX, f64::MAX);
    assert_eq!(flat.terminal_unrealized, 0.0);
    assert!(!flat.invalid);
}

#[test]
fn action_membership_reversal_closes_old_campaign_and_keeps_new_residual_open() {
    for side in [-1, 1] {
        let mut request = fixture(&[FLAT; 3], &[side, -side, 0]);
        request.intent.stop_value = vec![
            100.0 - 10.0 * f64::from(side),
            100.0 + 10.0 * f64::from(side),
            90.0,
        ]
        .into_boxed_slice();
        let targets = [side, -side, 1]
            .iter()
            .map(|direction| {
                vec![MultiTpTargetV1 {
                    level: LevelSpecV1::AbsoluteTicks(100 + 10 * i64::from(*direction)),
                    quantity: QuantitySpecV1::Share {
                        numerator: 1,
                        denominator: 5,
                    },
                    rounding: RoundingMode::Exact,
                }]
            })
            .collect();
        funding(&mut request, 1, 0.01);
        funding(&mut request, 2, -0.01);
        let result = request
            .with_multi_tp(IntrabarMultiTpPlanV1::new(targets).unwrap())
            .unwrap()
            .execute_checked()
            .unwrap();
        let facts = journal(&result);
        assert_eq!(
            facts
                .rows
                .iter()
                .map(|row| row.action_id)
                .collect::<Vec<_>>(),
            vec![1, 1, 1, 2, 2]
        );
        assert_eq!(facts.rows[2].position_after, 0.0);
        assert_eq!(facts.rows[3].position_before, 0.0);
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_REVERSAL_EXIT);
        assert_eq!(result.audit.fills[2].reason, INTRABAR_FILL_REVERSAL_ENTRY);
        assert_eq!(result.final_position, -10.0 * f64::from(side));
        assert!(result.multi_tp_terminal.as_ref().unwrap().active);
        near(facts.rows[1].funding_cost, 10.0 * f64::from(side));
        near(facts.rows[4].funding_cost, 10.0 * f64::from(side));
        assert_complete(&result);
    }
}

#[test]
fn action_membership_partial_target_then_stop_does_not_fund_flat_inventory() {
    for side in [-1, 1] {
        let mut request = fixture(&[FLAT, [100.0, 115.0, 85.0, 100.0], FLAT], &[side, 0, 0]);
        funding(&mut request, 1, 0.01);
        funding(&mut request, 2, -0.01);
        let result = ladder(request, side).execute_checked().unwrap();
        let facts = journal(&result);
        assert_eq!(facts.rows.len(), 3);
        assert!(
            facts
                .rows
                .iter()
                .all(|row| row.kind == 0 && row.action_id == 1)
        );
        assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_TAKE_PROFIT);
        assert_eq!(result.audit.fills[2].reason, INTRABAR_FILL_STOP_LOSS);
        assert_eq!(facts.rows[1].position_after, 8.0 * f64::from(side));
        assert_eq!(facts.rows[2].position_after, 0.0);
        assert_eq!(result.total_funding, 0.0);
        assert_complete(&result);
    }
}

#[test]
fn passive_action_ids_preserve_uint64_and_legacy_funding_defaults() {
    let mut facts = IntrabarOutcomeJournalV1::with_limit(8, 1_000.0);
    for campaign_id in [0, (1_u64 << 53) + 1, u64::MAX] {
        let mut fill = IntrabarFillV1::new(
            1,
            0,
            1,
            1.0,
            100.0,
            0.0,
            INTRABAR_FILL_ENTRY,
            false,
            INTRABAR_SAME_BAR_OHLC_PATH,
        );
        fill.campaign_id = campaign_id;
        facts.record_fill(0, &fill, 0.0, 1.0, 0.0, 1.0);
        facts.record_funding_with_action(1, 1.0, -2.0, campaign_id);
    }
    facts.record_funding(2, 0.0, 0.0);
    facts.record_zero_equity_adjustment(2, -3.0);
    assert_eq!(
        facts
            .rows
            .iter()
            .map(|row| row.action_id)
            .collect::<Vec<_>>(),
        vec![
            0,
            0,
            (1_u64 << 53) + 1,
            (1_u64 << 53) + 1,
            u64::MAX,
            u64::MAX,
            0,
            0
        ]
    );
    assert!(!facts.invalid);
}

#[test]
fn sixty_four_targets_keep_actual_fill_indices_and_global_sequence() {
    let mut request = fixture(&[FLAT, [100.0, 165.0, 100.0, 100.0]], &[1, 0]);
    request.intent.entry_size[0] = 128.0;
    request.intent.stop_value.fill(90.0);
    request.account.leverage = 20.0;
    funding(&mut request, 1, 0.01);
    let targets = (101..=164)
        .map(|price| MultiTpTargetV1 {
            level: LevelSpecV1::AbsoluteTicks(price),
            quantity: QuantitySpecV1::FixedLots(1),
            rounding: RoundingMode::Exact,
        })
        .collect::<Vec<_>>();
    let result = request
        .with_multi_tp(IntrabarMultiTpPlanV1::new(vec![targets; 2]).unwrap())
        .unwrap()
        .execute_checked()
        .unwrap();
    let facts = journal(&result);
    assert_eq!(result.fill_count, 65);
    assert_eq!(facts.event_count, 66);
    for (index, row) in facts.rows[..65].iter().enumerate() {
        assert_eq!(row.fill_index, index as i64);
        if index > 0 {
            assert_eq!(row.position_before, (129 - index) as f64);
            assert_eq!(row.position_after, (128 - index) as f64);
            near(row.realized_delta, index as f64);
        }
    }
    assert_eq!(facts.rows[65].kind, 1);
    assert_eq!(facts.rows[65].fill_index, -1);
    near(facts.rows[65].funding_cost, 64.0);
    near(facts.total_realized, 2_080.0);
    assert_eq!(result.final_position, 64.0);
    assert_complete(&result);
}
