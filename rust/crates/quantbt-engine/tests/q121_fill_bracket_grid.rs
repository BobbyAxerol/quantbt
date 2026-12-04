#[path = "q121_order_session/mod.rs"]
mod fixtures;
use fixtures::*;
use quantbt_domain::{
    contingent_contract::{LevelSpecV1, QuantitySpecV1},
    quantity_contract::RoundingMode,
};
use quantbt_engine::{
    account::{carry::*, native_currency::*},
    orders::{
        algorithms_v1::*,
        execution_v1::{effective_rules::*, *},
    },
};
use std::sync::Arc;

const LOCI: [AlgorithmLocusV1; 2] = [AlgorithmLocusV1::Native, AlgorithmLocusV1::Client];

fn fill_policy() -> AlgorithmPolicyV1 {
    AlgorithmPolicyV1::FillBracket {
        spec: FillBracketSpecV1 {
            activation: ProtectionActivationV1::FullFill,
            anchor: FillBracketAnchorV1::ActivationVwap,
            oco: OcoCancelV1::Fill,
            source: TriggerSourceV1::Last,
            stop: LevelSpecV1::Fraction {
                numerator: 1,
                denominator: 10,
            },
            stop_limit: None,
            stop_rounding: RoundingMode::Floor,
            stop_expires_at: None,
            take_profits: [2, 4, 6, 8]
                .into_iter()
                .map(|distance| FillProfitTargetV1 {
                    trigger: LevelSpecV1::DistanceTicks(distance),
                    limit: LevelSpecV1::DistanceTicks(distance),
                    quantity: QuantitySpecV1::Share {
                        numerator: 1,
                        denominator: 5,
                    },
                    rounding: RoundingMode::Floor,
                })
                .collect(),
        },
    }
}

fn configured_session(
    locus: AlgorithmLocusV1,
    definition_at: i64,
    grid: i64,
    policy: AlgorithmPolicyV1,
) -> CarrySessionV1 {
    let mut execution_profile = profile();
    execution_profile.feedback_latency_ns = 0;
    execution_profile.cancel_latency_ns = 0;
    let mut instrument = binding();
    instrument.price_quantum = quantum("1");
    instrument.quantity_quantum = quantum("1");
    let mut replay = request(20000, FinancialRetentionV1::Audit);
    let currency = NativeCurrencySpecV1 {
        quantum: quantum("1"),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    replay.plan = Arc::new(FinancialPlanV1 {
        accounts: vec![A],
        currencies: vec![currency.clone(), currency],
        instruments: vec![],
        maximum_operations: 1000,
    });
    replay.valuation.fx_to_reporting[QUOTE.0 as usize]
        .as_mut()
        .unwrap()
        .value = 1.0;
    replay.valuation.fx_to_reporting[BASE.0 as usize]
        .as_mut()
        .unwrap()
        .value = 100.0;
    replay.valuation.instrument_marks.clear();
    let task = AlgorithmSpecV1 {
        policy_id: 1,
        profile_revision: 1,
        locus,
        starts_at: 2,
        submit_at: 2,
        deadline_at: 90,
        maximum_actions: 32,
        command_id_base: 1000,
        template: OrderPlaceV1 {
            order_id: 100,
            task_id: 7,
            revision_id: 1,
            account: A,
            symbol: 0,
            side: 1,
            style: OrderStyleV1::Limit { price_ticks: 120 },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(10),
            reduce_only: false,
            post_only: false,
        },
        policy,
    };
    let mut metadata = event(2, 0, OrderActionV1::ConfigureAlgorithms(vec![task]));
    metadata.causes = vec![1];
    let mut revised = instrument.clone();
    revised.definition_revision = 2;
    let mut definition = event(
        3,
        definition_at,
        OrderActionV1::Definition {
            definition: EffectiveOrderDefinitionV1 {
                stamp: EffectiveRuleStampV1 {
                    revision: 2,
                    effective_at: definition_at,
                    available_at: definition_at,
                },
                display_alias: "BASE/QUOTE".into(),
                binding: revised,
            },
            price_tick_multiple: grid,
        },
    );
    definition.causes = vec![2];
    let fill = |id, at, price_ticks, lots| {
        event(
            id,
            at,
            OrderActionV1::Opportunity(OrderOpportunityV1 {
                liquidity_id: id,
                symbol: 0,
                side: 1,
                price_ticks,
                lots,
                role: OrderLiquidityRoleV1::Taker,
                maximum_age_ns: 0,
            }),
        )
    };
    CarrySessionV1::new(
        replay,
        CarryBundleV1 {
            version: 1,
            events: vec![
                event(
                    1,
                    0,
                    OrderActionV1::Configure {
                        profile: execution_profile,
                        instruments: vec![instrument],
                        risk: None,
                    },
                ),
                metadata,
                definition,
                fill(4, 3, 100, 4),
                fill(5, 4, 110, 6),
            ],
            maximum_events: 2000,
            max_events_per_timestamp: 100,
            max_microstep: 32,
        },
    )
    .unwrap()
}

fn output(session: &CarrySessionV1, at: i64) -> OrderExecutionOutputV1 {
    session
        .order_execution()
        .unwrap()
        .output(session.account(), FinancialRetentionV1::Audit, at)
        .unwrap()
}

fn assert_account(session: &CarrySessionV1) {
    assert_eq!(
        session.account().state().balances[&(A, QUOTE)].available,
        18940
    );
    assert_eq!(session.account().state().balances[&(A, BASE)].available, 10);
    assert!(session.account().state().positions.is_empty());
    assert_eq!(session.valuation().unwrap().nav, Some(19940.0));
}

#[test]
fn effective_definition_before_first_policy_action_does_not_lock_bootstrap_grid() {
    for locus in LOCI {
        let mut session = configured_session(locus, 1, 5, fill_policy());
        session.advance_through(1).unwrap();
        let before = output(&session, 1);
        let prefix = &before.algorithms[0];
        assert_eq!(
            prefix.known.fill_bracket.as_ref().unwrap().grid_multiple,
            None,
            "metadata setup must not choose bootstrap grid"
        );
        assert!(before.commands.is_empty());
        assert_eq!(before.definition_history.last().unwrap().1, 5);
        session
            .advance_through(2)
            .expect("first policy action must bind effective grid5");
        let after = output(&session, 2);
        assert_eq!(
            after.algorithms[0]
                .known
                .fill_bracket
                .as_ref()
                .unwrap()
                .grid_multiple,
            Some(5)
        );
        assert_eq!(after.commands.len(), 1);
        assert_eq!(after.commands[0].requested_at, 2);
    }
}

#[test]
fn actual_fills_resolve_full_activation_vwap_on_effective_grid() {
    for locus in LOCI {
        let mut session = configured_session(locus, 1, 5, fill_policy());
        session.advance_through(3).unwrap();
        let partial = output(&session, 3);
        let partial = partial.algorithms[0].known.fill_bracket.as_ref().unwrap();
        assert_eq!(partial.known_entry_lots, 4);
        assert_eq!(partial.activated_at, None);
        assert_eq!(partial.resolved, None);
        session.advance_through(4).unwrap();
        let filled = output(&session, 4);
        let known = &filled.algorithms[0].known;
        let bracket = known.fill_bracket.as_ref().unwrap();
        assert!(known.protection_activated);
        assert_eq!((known.actual_fill_lots, known.exit_fill_lots), (10, 0));
        assert_eq!(bracket.grid_multiple, Some(5));
        assert_eq!(bracket.activated_at, Some(4));
        assert_eq!(
            (bracket.anchor_numerator, bracket.anchor_denominator),
            (Some(1060), Some(10))
        );
        assert_eq!(
            (
                bracket.detail_lots,
                bracket.activation_lots,
                bracket.quota_basis_lots
            ),
            (10, 10, 10)
        );
        assert_eq!(bracket.runner_lots, Some(2));
        let resolved = bracket.resolved.as_ref().unwrap();
        assert_eq!(resolved.stop_ticks, 95);
        assert_eq!(resolved.stop_limit_ticks, None);
        assert_eq!(
            resolved
                .take_profits
                .iter()
                .map(|t| (t.trigger_ticks, t.limit_ticks, t.lots))
                .collect::<Vec<_>>(),
            vec![(115, 115, 2), (125, 125, 2), (135, 135, 2), (145, 145, 2)]
        );
        assert_eq!(
            filled
                .reports
                .as_ref()
                .unwrap()
                .iter()
                .filter(|r| r.kind == OrderReportKindV1::Filled)
                .map(|r| (
                    r.fill_delta_lots,
                    r.fill_price_ticks,
                    r.economic_at,
                    r.available_at,
                    r.received_at
                ))
                .collect::<Vec<_>>(),
            vec![(4, Some(100), 3, 3, 3), (6, Some(110), 4, 4, 4)]
        );
        assert_eq!(filled.original_fill_count, 2);
        assert_account(&session);
    }
}

#[test]
fn future_definition_grid_cannot_change_account_command_or_policy_prefix() {
    for locus in LOCI {
        let mut five = configured_session(locus, 3, 5, fill_policy());
        let mut ten = configured_session(locus, 3, 10, fill_policy());
        for cutoff in [0, 1, 2] {
            five.advance_through(cutoff).unwrap();
            ten.advance_through(cutoff).unwrap();
            assert_eq!(five.account().state(), ten.account().state());
            assert_eq!(five.valuation().unwrap(), ten.valuation().unwrap());
            let left = output(&five, cutoff);
            let right = output(&ten, cutoff);
            assert_eq!(left.commands, right.commands);
            assert_eq!(left.algorithms, right.algorithms);
            assert_eq!(left.reports, right.reports);
            assert_eq!(left.definition_history.len(), 1);
            if cutoff == 2 {
                assert_eq!(left.commands.len(), 1);
                assert_eq!(left.commands[0].requested_at, 2);
                assert_eq!(
                    left.algorithms[0]
                        .known
                        .fill_bracket
                        .as_ref()
                        .unwrap()
                        .grid_multiple,
                    Some(1)
                );
            }
        }
    }
}

#[test]
fn legacy_absolute_bracket_keeps_same_fills_without_fill_bracket_state() {
    for locus in LOCI {
        let policy = AlgorithmPolicyV1::Bracket {
            activation: ProtectionActivationV1::FullFill,
            oco: OcoCancelV1::Fill,
            source: TriggerSourceV1::Last,
            stop_ticks: 95,
            stop_limit_ticks: None,
            stop_expires_at: None,
            take_profits: [115, 125, 135, 145]
                .into_iter()
                .map(|price| ProfitTargetV1 {
                    trigger_ticks: price,
                    limit_ticks: price,
                    lots: 2,
                })
                .collect(),
        };
        let mut session = configured_session(locus, 1, 5, policy.clone());
        session.advance_through(1).unwrap();
        assert!(
            output(&session, 1).algorithms[0]
                .known
                .fill_bracket
                .is_none()
        );
        session.advance_through(4).unwrap();
        let filled = output(&session, 4);
        let known = &filled.algorithms[0].known;
        assert_eq!(known.spec.policy, policy);
        assert!(known.fill_bracket.is_none());
        assert!(known.protection_activated);
        assert_eq!((known.actual_fill_lots, known.exit_fill_lots), (10, 0));
        assert_eq!(filled.original_fill_count, 2);
        assert_eq!(
            filled
                .reports
                .as_ref()
                .unwrap()
                .iter()
                .filter(|r| r.kind == OrderReportKindV1::Filled)
                .map(|r| (r.fill_delta_lots, r.fill_price_ticks))
                .collect::<Vec<_>>(),
            vec![(4, Some(100)), (6, Some(110))]
        );
        assert_account(&session);
    }
}
