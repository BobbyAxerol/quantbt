mod q121_order_session;
use q121_order_session::*;
use quantbt_engine::{
    account::{carry::*, native_currency::*},
    orders::{algorithms_v1::*, execution_v1::*},
};

#[test]
fn policy_wake_and_report_capacity_is_preflighted_before_actual_fill_commit() {
    let OrderCommandKindV1::Place(template) = place(100, 5, OrderTimeInForceV1::Gtc).kind else {
        unreachable!()
    };
    let task = AlgorithmSpecV1 {
        policy_id: 1,
        profile_revision: 1,
        locus: AlgorithmLocusV1::Native,
        starts_at: 0,
        submit_at: 0,
        deadline_at: 100,
        maximum_actions: 32,
        command_id_base: 1000,
        template,
        policy: AlgorithmPolicyV1::Slicing {
            reference: None,
            child_count: 5,
            minimum_child_count: 1,
            cadence_ns: 100,
            random_seed: None,
            twap: false,
        },
    };
    let mut configured = event(2, 0, OrderActionV1::ConfigureAlgorithms(vec![task]));
    configured.causes = vec![1];
    let events = vec![
        event(
            1,
            0,
            OrderActionV1::Configure {
                profile: profile(),
                instruments: vec![binding()],
                risk: None,
            },
        ),
        configured,
        event(
            3,
            10,
            OrderActionV1::Opportunity(OrderOpportunityV1 {
                liquidity_id: 1,
                symbol: 0,
                side: 1,
                price_ticks: 1000,
                lots: 5,
                role: OrderLiquidityRoleV1::Taker,
                maximum_age_ns: 0,
            }),
        ),
    ];
    let mut session = CarrySessionV1::new(
        request(100000, FinancialRetentionV1::Audit),
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 10,
            max_events_per_timestamp: 100,
            max_microstep: 32,
        },
    )
    .unwrap();
    session.advance_through(9).unwrap();
    assert_eq!(session.actual_work_snapshot().commands.algorithm, Some(1));
    let before = session.account().state().clone();
    let operations = session.account().operation_count();
    assert!(session.advance_through(10).is_err());
    assert_eq!(
        session.account().state(),
        &before,
        "no principal/fees/positions commit when the mandatory policy wake cannot be admitted"
    );
    assert_eq!(session.account().operation_count(), operations);
    assert_eq!(session.actual_work_snapshot().commands.algorithm, Some(1));
    assert_eq!(
        session.actual_work_snapshot().original_nonzero_fills,
        Some(0)
    );
    assert_eq!(
        session
            .order_execution()
            .unwrap()
            .output(session.account(), FinancialRetentionV1::Audit, 10)
            .unwrap()
            .original_fill_count,
        0
    );
}

#[test]
fn synthetic_opportunity_match_capacity_precedes_reservation_commit() {
    let OrderCommandKindV1::Place(template) = place(100, 5, OrderTimeInForceV1::Gtc).kind else {
        unreachable!()
    };
    let task = AlgorithmSpecV1 {
        policy_id: 1,
        profile_revision: 1,
        locus: AlgorithmLocusV1::Native,
        starts_at: 2,
        submit_at: 2,
        deadline_at: 100,
        maximum_actions: 32,
        command_id_base: 1000,
        template,
        policy: AlgorithmPolicyV1::Slicing {
            reference: None,
            child_count: 5,
            minimum_child_count: 1,
            cadence_ns: 100,
            random_seed: None,
            twap: false,
        },
    };
    let mut configured = event(2, 0, OrderActionV1::ConfigureAlgorithms(vec![task]));
    configured.causes = vec![1];
    let events = vec![
        event(
            1,
            0,
            OrderActionV1::Configure {
                profile: profile(),
                instruments: vec![binding()],
                risk: None,
            },
        ),
        configured,
        opportunity(3, 1, 5),
    ];
    let mut session = CarrySessionV1::new(
        request(100000, FinancialRetentionV1::Audit),
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 9,
            max_events_per_timestamp: 100,
            max_microstep: 32,
        },
    )
    .unwrap();
    session.advance_through(1).unwrap();
    let before = session.account().state().clone();
    let operations = session.account().operation_count();
    assert!(session.advance_through(2).is_err());
    assert_eq!(
        session.account().state(),
        &before,
        "no reservation before required synthetic match/wake admission"
    );
    assert_eq!(session.account().operation_count(), operations);
}
