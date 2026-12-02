use super::*;
use quantbt_domain::ids::{AccountId, InstrumentId};
use quantbt_engine::orders::bar_controller_v1::{
    BarControllerAuditBudgetV2, BarControllerConfigV1, BarOpenV1, BarRangeV1,
};

fn sources() -> Vec<CarryActionV1> {
    vec![
        CarryActionV1::Order(OrderActionV1::ConfigureBarController(
            BarControllerConfigV1 {
                policy_id: 1,
                account: AccountId(0),
                symbol: 2,
                instrument: InstrumentId(1),
                budget_count: 10_000_000_000,
                command_id_base: 2_000_000,
            },
        )),
        CarryActionV1::Order(OrderActionV1::ConfigureBarControllerV2 {
            config: BarControllerConfigV1 {
                policy_id: 1,
                account: AccountId(0),
                symbol: 2,
                instrument: InstrumentId(1),
                budget_count: 10_000_000_000,
                command_id_base: 2_000_000,
            },
            audit_budget: BarControllerAuditBudgetV2 {
                maximum_rows: 131_072,
            },
        }),
        CarryActionV1::Order(OrderActionV1::BarControllerOpen(BarOpenV1 {
            policy_id: 1,
            bar_id: 3_600_000_000_000,
            open_ticks: 10_000,
            side: 1,
            distance_numerator: 1,
            distance_denominator: 10,
            capacity_lots: 1000,
        })),
        CarryActionV1::Order(OrderActionV1::BarControllerRange(BarRangeV1 {
            policy_id: 1,
            bar_id: 3_600_000_000_000,
            open_ticks: 10_000,
            high_ticks: 12_500,
            low_ticks: 8500,
            close_ticks: 10_000,
            capacity_lots: 1000,
        })),
        CarryActionV1::Order(OrderActionV1::MaintenanceCheck(
            quantbt_engine::orders::execution_v1::OrderMaintenanceCheckV1 {
                account: AccountId(0),
                symbol: 2,
                order_id: 1,
                task_id: 1,
                command_id: 1,
                maximum_lots: 2,
                limit_ticks: 8500,
            },
        )),
    ]
}

fn event(action: CarryActionV1, id: u64) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: 7,
        source_sequence: id,
        economic_at: 0,
        available_at: 1,
        received_at: 2,
        microstep: 0,
        revision: 0,
        causes: vec![id - 1],
        fees: vec![],
        action,
    }
}

#[test]
fn only_typed_controller_and_maintenance_sources_are_admitted_as_external_orders() {
    for source in sources() {
        assert!(external_order_source(&source));
        assert!(permitted_source_action(&source));
    }
    for internal in [
        OrderActionV1::Decision { decision_id: 1 },
        OrderActionV1::Match { liquidity_id: 1 },
        OrderActionV1::Feedback { report_id: 1 },
    ] {
        assert!(!permitted_source_action(&CarryActionV1::Order(internal)));
    }
    let mark = CarryActionV1::MarkObservation {
        instrument: InstrumentId(1),
        value: 100.0,
        maximum_age_ns: 1000,
    };
    assert!(permitted_source_action(&mark));
    assert!(!external_order_source(&mark));
}

#[test]
fn controller_setup_dependencies_are_idempotent_and_preserve_source_facts() {
    let mut events: Vec<_> = sources()
        .into_iter()
        .enumerate()
        .map(|(i, action)| event(action, i as u64 + 10))
        .collect();
    let original = events.clone();
    let dependencies = [SETUP_ID, SETUP_ID + (1 << 52)];
    bind_external_order_setup(&mut events, &dependencies);
    bind_external_order_setup(&mut events, &dependencies);
    for (before, after) in original.iter().zip(&events) {
        let mut expected = before.clone();
        expected.causes.extend(dependencies);
        assert_eq!(*after, expected);
    }
}

#[test]
fn ordinary_carry_facts_and_internal_actions_are_never_rewritten_by_binding() {
    let mut events = vec![
        event(
            CarryActionV1::MarkObservation {
                instrument: InstrumentId(1),
                value: 100.0,
                maximum_age_ns: 1000,
            },
            10,
        ),
        event(
            CarryActionV1::Order(OrderActionV1::Match { liquidity_id: 1 }),
            11,
        ),
    ];
    let before = events.clone();
    bind_external_order_setup(&mut events, &[SETUP_ID]);
    assert_eq!(events, before);
}
