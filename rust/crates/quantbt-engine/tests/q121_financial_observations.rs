use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use quantbt_engine::account::{carry::*, native_currency::*};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(1);
const USD: CurrencyId = CurrencyId(0);
const I: InstrumentId = InstrumentId(0);

fn price(value: f64, at: i64) -> FinancialPriceV1 {
    FinancialPriceV1 {
        value,
        economic_at: at,
        available_at: at,
        revision: 1,
        maximum_age_ns: 100,
    }
}
fn request(
    retention: FinancialRetentionV1,
    operations: Vec<FinancialOperationV1>,
) -> FinancialReplayRequestV1 {
    FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![A],
            currencies: vec![NativeCurrencySpecV1 {
                quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
                rounding: RoundingMode::HalfEven,
                principal_limit: 1000,
            }],
            instruments: vec![FinancialInstrumentV1 {
                settlement: USD,
                quantity_quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
                multiplier: "1".parse().unwrap(),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 100,
        }),
        opening: FinancialStateV1 {
            balances: BTreeMap::from([(
                (A, USD),
                NativeBalanceV1 {
                    available: 1000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots: 1,
                    average_entry: 100.,
                    realized_native_count: 0,
                },
            )]),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations,
        admission: FinancialAdmissionV1::RecordedFact,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 30,
            reporting_currency: USD,
            fx_to_reporting: vec![Some(price(1., 0))],
            instrument_marks: vec![Some(price(100., 0))],
            collateral_haircuts: vec![1.],
            locked_collateral_eligible: vec![false],
            profile_revision: 1,
        },
    }
}
fn op(id: u64, at: i64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 0,
        economic_at: at,
        available_at: at,
        definition_revision: 0,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}
fn plan(events: bool) -> FinancialObservationPlanV1 {
    FinancialObservationPlanV1 {
        opening_at: 0,
        grid_times: vec![0, 10, 15, 20, 30],
        capture_events: events,
        maximum_snapshots: 100,
    }
}
fn event(id: u64, at: i64, value: f64) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: 7,
        source_sequence: id,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::MarkObservation {
            instrument: I,
            value,
            maximum_age_ns: 100,
        },
    }
}
fn bundle(value: f64) -> CarryBundleV1 {
    CarryBundleV1 {
        version: 1,
        events: vec![event(100, 10, 110.), event(101, 20, value)],
        maximum_events: 100,
        max_events_per_timestamp: 32,
        max_microstep: 8,
    }
}

fn budgeted(plan: FinancialObservationPlanV1, maximum_cells: usize) -> FinancialObservationPlan {
    FinancialObservationPlan::V2(FinancialObservationPlanV2 {
        plan,
        maximum_cells,
    })
}

fn observation_operations() -> Vec<FinancialOperationV1> {
    vec![
        op(
            1,
            20,
            FinancialOperationKindV1::Capital {
                from: None,
                to: Some(A),
                amount: ResourceAmountV1 {
                    currency: USD,
                    count: 200,
                },
            },
        ),
        op(
            2,
            25,
            FinancialOperationKindV1::AccrueInterest {
                account: A,
                amount: ResourceAmountV1 {
                    currency: USD,
                    count: 3,
                },
            },
        ),
        op(
            3,
            28,
            FinancialOperationKindV1::AccrueReceivable {
                account: A,
                amount: ResourceAmountV1 {
                    currency: USD,
                    count: 5,
                },
            },
        ),
    ]
}

fn income_operations() -> Vec<FinancialOperationV1> {
    [(1, 10, 5), (2, 20, 7)]
        .into_iter()
        .map(|(id, at, count)| {
            op(
                id,
                at,
                FinancialOperationKindV1::SettledCashflow {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count,
                    },
                    channel: SettledCashflowChannelV1::Income,
                },
            )
        })
        .collect()
}

fn empty_bundle() -> CarryBundleV1 {
    let mut b = bundle(90.);
    b.events.clear();
    b
}

fn clock_fields(c: FinancialObservationClockV1) -> (i64, i64, i64, i64, u64, u64, u64, u8) {
    (
        c.sampled_at,
        c.economic_at,
        c.available_at,
        c.received_at,
        c.event_id,
        c.source_id,
        c.source_sequence,
        c.kind,
    )
}

fn assert_same_history(a: &FinancialObservationHistoryV1, b: &FinancialObservationHistoryV1) {
    assert_eq!(a.complete, b.complete);
    assert_eq!(a.len, b.len);
    assert_eq!(a.next_grid(), b.next_grid());
    let a = a.rows();
    let b = b.rows();
    assert_eq!(a.len(), b.len());
    for (a, b) in a.into_iter().zip(b) {
        assert_eq!(clock_fields(a.clock), clock_fields(b.clock));
        assert_eq!(a.valuation, b.valuation);
        assert_eq!(a.balances, b.balances);
        assert_eq!(a.positions, b.positions);
        assert_eq!(a.flow_count, b.flow_count);
        assert_eq!(a.prices, b.prices);
    }
}

fn assert_same_output(a: &FinancialReplayOutputV1, b: &FinancialReplayOutputV1) {
    assert_eq!(a.account.state(), b.account.state());
    assert_eq!(a.account.posting_count(), b.account.posting_count());
    assert_eq!(a.account.postings(), b.account.postings());
    assert_eq!(a.account.position_postings(), b.account.position_postings());
    assert_eq!(a.account.flows(), b.account.flows());
    assert_eq!(a.account.discrepancies(), b.account.discrepancies());
    assert_eq!(a.account.operation_count(), b.account.operation_count());
    assert_eq!(
        a.account.last_committed_operation(),
        b.account.last_committed_operation()
    );
    assert_eq!(a.account.poisoned(), b.account.poisoned());
    assert_eq!(a.valuation, b.valuation);
    assert_eq!(a.accepted_operations, b.accepted_operations);
    assert_eq!(a.duplicate_operations, b.duplicate_operations);
    match (&a.observations, &b.observations) {
        (Some(a), Some(b)) => assert_same_history(a, b),
        (None, None) => {}
        _ => panic!("observation presence differs"),
    }
}

#[test]
fn budget_v2_boundaries_preserve_v1_and_reject_before_account_creation() {
    for (snapshots, cells) in [(2, 1), (100_001, 1_000_001), (200_000, 2_000_000)] {
        let mut p = plan(false);
        p.grid_times.clear();
        p.maximum_snapshots = snapshots;
        assert!(budgeted(p.clone(), cells).validate(30).is_ok());
        assert_eq!(p.validate(30).is_ok(), snapshots <= 100_000);
    }
    for (snapshots, cells) in [(1, 1), (200_001, 1), (2, 0), (2, 2_000_001)] {
        let mut p = plan(false);
        p.grid_times.clear();
        p.maximum_snapshots = snapshots;
        let failure = run_budgeted_financial_replay_v1(
            request(FinancialRetentionV1::Score, income_operations()),
            Some(budgeted(p, cells)),
        )
        .unwrap_err();
        assert!(matches!(failure.error, FinancialErrorV1::InvalidInput(_)));
        assert!(failure.account.is_none() && failure.observations.is_none());
    }
}

#[test]
fn budget_v2_retention_clocks_facts_and_carry_match_v1() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let a = run_observed_financial_carry_v1(
            request(retention, observation_operations()),
            bundle(90.),
            Some(plan(true)),
        )
        .unwrap();
        let b = run_budgeted_financial_carry_v1(
            request(retention, observation_operations()),
            bundle(90.),
            Some(budgeted(plan(true), 2_000_000)),
        )
        .unwrap();
        assert_same_output(&a.0, &b.0);
        assert_eq!(a.0.valuation.nav, Some(1192.));
        let direct_a = run_observed_financial_replay_v1(
            request(retention, observation_operations()),
            Some(plan(true)),
        )
        .unwrap();
        let direct_b = run_budgeted_financial_replay_v1(
            request(retention, observation_operations()),
            Some(budgeted(plan(true), 2_000_000)),
        )
        .unwrap();
        assert_same_output(&direct_a, &direct_b);
    }
}

#[test]
fn budget_v2_exact_snapshot_maximum_captures_and_drops_nonrecursively() {
    let mut r = request(FinancialRetentionV1::Score, vec![]);
    r.valuation.as_of = 200_000;
    for price in r
        .valuation
        .fx_to_reporting
        .iter_mut()
        .chain(r.valuation.instrument_marks.iter_mut())
        .flatten()
    {
        price.maximum_age_ns = 200_000;
    }
    let p = FinancialObservationPlanV1 {
        opening_at: 0,
        grid_times: (1..199_999).collect(),
        capture_events: false,
        maximum_snapshots: 200_000,
    };
    assert!(p.validate(200_000).is_err());
    let out = run_budgeted_financial_replay_v1(r, Some(budgeted(p, 2_000_000))).unwrap();
    let h = out.observations.unwrap();
    assert!(h.complete);
    assert_eq!(h.len, 200_000);
    assert!(h.rows().iter().all(|row| row.valuation.nav == Some(1000.)));
    let fork = h.clone();
    drop(h);
    assert_eq!(fork.rows().last().unwrap().clock.sampled_at, 200_000);
    drop(fork);
}

#[test]
fn budget_v2_cell_boundary_rejection_is_atomic_for_history() {
    let r = request(FinancialRetentionV1::Score, vec![]);
    let frame = r.valuation.clone();
    let account = FinancialAccountV1::new(r.plan, r.opening, r.retention).unwrap();
    let mut p = plan(false);
    p.grid_times.clear();
    let mut h = FinancialObservationHistoryV1::new_budgeted(budgeted(p, 10), 30).unwrap();
    h.capture(
        &account,
        &frame,
        FinancialObservationClockV1::boundary(0, 0),
    )
    .unwrap();
    let mut fork = h.clone();
    for history in [&mut h, &mut fork] {
        history
            .capture(
                &account,
                &frame,
                FinancialObservationClockV1::boundary(10, 4),
            )
            .unwrap();
        assert_eq!(
            history.capture(
                &account,
                &frame,
                FinancialObservationClockV1::boundary(20, 4)
            ),
            Err(FinancialErrorV1::Capacity)
        );
        assert_eq!(history.len, 2);
        assert_eq!(history.rows().last().unwrap().clock.sampled_at, 10);
    }
    assert_same_history(&h, &fork);
    assert_eq!(account.state().balances[&(A, USD)].available, 1000);
}

#[test]
fn budget_v2_checkpoint_reset_and_postcommit_failure_are_isolated() {
    let mut p = plan(true);
    p.grid_times.clear();
    let mut s = CarrySessionV1::new(
        request(FinancialRetentionV1::Score, income_operations()),
        empty_bundle(),
    )
    .unwrap();
    s.enable_budgeted_observations(budgeted(p.clone(), 10))
        .unwrap();
    s.advance_through(10).unwrap();
    let mut fork = s.checkpoint().unwrap();
    for session in [&mut s, &mut fork] {
        assert_eq!(
            session.advance_through(30),
            Err(FinancialErrorV1::CommittedOutputIncomplete)
        );
        assert_eq!(
            session.account().state().balances[&(A, USD)].available,
            1012
        );
        assert_eq!(session.observation_history().unwrap().len, 2);
        assert!(matches!(
            session.checkpoint(),
            Err(FinancialErrorV1::Poisoned)
        ));
    }
    assert_same_history(
        s.observation_history().unwrap(),
        fork.observation_history().unwrap(),
    );
    let fresh = run_budgeted_financial_carry_v1(
        request(FinancialRetentionV1::Score, income_operations()),
        empty_bundle(),
        Some(budgeted(p, 100)),
    )
    .unwrap()
    .0;
    assert!(fresh.observations.as_ref().unwrap().complete);
    assert_eq!(fresh.account.state().balances[&(A, USD)].available, 1012);
}

#[test]
fn budget_v2_exhausted_closing_snapshot_preserves_facts_and_poison() {
    let mut p = plan(true);
    p.grid_times = vec![30];
    p.maximum_snapshots = 4;
    let mut s = CarrySessionV1::new(
        request(FinancialRetentionV1::Score, income_operations()),
        empty_bundle(),
    )
    .unwrap();
    s.enable_budgeted_observations(budgeted(p, 100)).unwrap();
    s.advance_through(30).unwrap();
    assert_eq!(
        s.finish_observations(30),
        Err(FinancialErrorV1::CommittedOutputIncomplete)
    );
    assert_eq!(s.account().state().balances[&(A, USD)].available, 1012);
    assert!(matches!(s.checkpoint(), Err(FinancialErrorV1::Poisoned)));
    assert!(!s.observation_history().unwrap().complete);
}

#[test]
fn no_fill_mtm_flow_debt_claim_and_retention_use_one_account() {
    let mut reference = None;
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let operations = vec![
            op(
                1,
                20,
                FinancialOperationKindV1::Capital {
                    from: None,
                    to: Some(A),
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count: 200,
                    },
                },
            ),
            op(
                2,
                25,
                FinancialOperationKindV1::AccrueInterest {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count: 3,
                    },
                },
            ),
            op(
                3,
                28,
                FinancialOperationKindV1::AccrueReceivable {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count: 5,
                    },
                },
            ),
        ];
        let legacy = run_financial_carry_v1(request(retention, operations.clone()), bundle(90.))
            .unwrap()
            .0;
        let output = run_observed_financial_carry_v1(
            request(retention, operations),
            bundle(90.),
            Some(plan(true)),
        )
        .unwrap()
        .0;
        assert_eq!(output.account.state(), legacy.account.state());
        assert_eq!(
            output.account.posting_count(),
            legacy.account.posting_count()
        );
        assert_eq!(output.valuation.nav, Some(1192.));
        let h = output.observations.unwrap();
        assert!(h.complete);
        let rows = h.rows();
        assert_eq!(rows[0].valuation.nav, Some(1000.));
        let grids: Vec<_> = rows
            .iter()
            .filter(|r| r.clock.kind == 4)
            .map(|r| r.valuation.nav)
            .collect();
        assert_eq!(
            grids,
            vec![
                Some(1000.),
                Some(1010.),
                Some(1010.),
                Some(1190.),
                Some(1192.)
            ]
        );
        let flows: Vec<_> = rows
            .iter()
            .filter(|r| [2, 3].contains(&r.clock.kind))
            .map(|r| (r.valuation.nav, r.flow_count))
            .collect();
        assert_eq!(flows, vec![(Some(990.), 0), (Some(1190.), 1)]);
        let last = rows.last().unwrap().balances[0].1;
        assert_eq!(last.fields(), [1200, 0, 0, 0, 3, 5, 0]);
        if let Some(ref expected) = reference {
            assert_eq!(&grids, expected);
        } else {
            reference = Some(grids);
        }
    }
}

#[test]
fn future_unavailable_stale_and_negative_are_not_filled_or_zeroed() {
    let mut r = request(FinancialRetentionV1::Score, vec![]);
    r.valuation.instrument_marks[0] = Some(price(110., 10));
    let h = run_observed_financial_replay_v1(r, Some(plan(false)))
        .unwrap()
        .observations
        .unwrap();
    assert!(h.rows()[0].valuation.nav.is_none());
    assert!(!h.rows()[0].valuation.issues.is_empty());
    assert_eq!(h.rows()[2].valuation.nav, Some(1010.));
    let mut r = request(FinancialRetentionV1::Score, vec![]);
    r.valuation.instrument_marks[0]
        .as_mut()
        .unwrap()
        .maximum_age_ns = 5;
    let h = run_observed_financial_replay_v1(r, Some(plan(false)))
        .unwrap()
        .observations
        .unwrap();
    assert!(h.rows().last().unwrap().valuation.nav.is_none());
    let mut r = request(FinancialRetentionV1::Score, vec![]);
    r.opening.balances.get_mut(&(A, USD)).unwrap().available = -200;
    let h = run_observed_financial_replay_v1(r, Some(plan(false)))
        .unwrap()
        .observations
        .unwrap();
    assert_eq!(h.rows()[0].valuation.nav, Some(-200.));
}

#[test]
fn checkpoint_prefix_mutation_and_new_owner_are_isolated() {
    let mut s =
        CarrySessionV1::new(request(FinancialRetentionV1::Score, vec![]), bundle(90.)).unwrap();
    s.enable_observations(plan(true)).unwrap();
    s.advance_through(15).unwrap();
    let mut fork = s.checkpoint().unwrap();
    s.advance_through(30).unwrap();
    s.finish_observations(30).unwrap();
    fork.advance_through(30).unwrap();
    fork.finish_observations(30).unwrap();
    let a: Vec<_> = s
        .observation_history()
        .unwrap()
        .rows()
        .iter()
        .map(|r| r.valuation.nav)
        .collect();
    let b: Vec<_> = fork
        .observation_history()
        .unwrap()
        .rows()
        .iter()
        .map(|r| r.valuation.nav)
        .collect();
    assert_eq!(a, b);
    let other = run_observed_financial_carry_v1(
        request(FinancialRetentionV1::Score, vec![]),
        bundle(130.),
        Some(plan(true)),
    )
    .unwrap()
    .0;
    let past: Vec<_> = other
        .observations
        .as_ref()
        .unwrap()
        .rows()
        .iter()
        .filter(|r| r.clock.sampled_at <= 15)
        .map(|r| r.valuation.nav)
        .collect();
    let original: Vec<_> = s
        .observation_history()
        .unwrap()
        .rows()
        .iter()
        .filter(|r| r.clock.sampled_at <= 15)
        .map(|r| r.valuation.nav)
        .collect();
    assert_eq!(past, original);
    assert!(
        run_financial_replay_v1(request(FinancialRetentionV1::Score, vec![]))
            .unwrap()
            .observations
            .is_none()
    );
}

#[test]
fn delayed_duplicate_flow_and_capacity_preserve_committed_facts() {
    let mut flow = op(
        1,
        10,
        FinancialOperationKindV1::Capital {
            from: None,
            to: Some(A),
            amount: ResourceAmountV1 {
                currency: USD,
                count: 200,
            },
        },
    );
    flow.available_at = 15;
    let h = run_observed_financial_replay_v1(
        request(FinancialRetentionV1::Score, vec![flow.clone(), flow]),
        Some(plan(false)),
    )
    .unwrap()
    .observations
    .unwrap();
    let pairs: Vec<_> = h
        .rows()
        .iter()
        .filter(|r| [2, 3].contains(&r.clock.kind))
        .map(|r| (r.clock.economic_at, r.clock.available_at, r.valuation.nav))
        .collect();
    assert_eq!(pairs, vec![(10, 15, Some(1000.)), (10, 15, Some(1200.))]);
    let mut small = plan(true);
    small.grid_times.clear();
    small.maximum_snapshots = 2;
    let r = request(
        FinancialRetentionV1::Score,
        vec![
            op(
                1,
                10,
                FinancialOperationKindV1::SettledCashflow {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count: 5,
                    },
                    channel: SettledCashflowChannelV1::Income,
                },
            ),
            op(
                2,
                20,
                FinancialOperationKindV1::SettledCashflow {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count: 7,
                    },
                    channel: SettledCashflowChannelV1::Income,
                },
            ),
        ],
    );
    let failure = run_observed_financial_replay_v1(r, Some(small)).unwrap_err();
    assert_eq!(failure.error, FinancialErrorV1::CommittedOutputIncomplete);
    assert_eq!(
        failure.account.unwrap().state().balances[&(A, USD)].available,
        1012
    );
    assert!(!failure.observations.unwrap().complete);
}

#[test]
fn exhausted_closing_snapshot_poison_preserves_last_commit_and_rejects_checkpoint() {
    let mut p = plan(true);
    p.grid_times = vec![30];
    p.maximum_snapshots = 3;
    let operation = op(
        1,
        10,
        FinancialOperationKindV1::SettledCashflow {
            account: A,
            amount: ResourceAmountV1 {
                currency: USD,
                count: 5,
            },
            channel: SettledCashflowChannelV1::Income,
        },
    );
    let b = CarryBundleV1 {
        version: 1,
        events: vec![],
        maximum_events: 10,
        max_events_per_timestamp: 4,
        max_microstep: 4,
    };
    let mut s = CarrySessionV1::new(
        request(FinancialRetentionV1::Score, vec![operation.clone()]),
        b,
    )
    .unwrap();
    s.enable_observations(p.clone()).unwrap();
    s.advance_through(30).unwrap();
    assert_eq!(
        s.finish_observations(30),
        Err(FinancialErrorV1::CommittedOutputIncomplete)
    );
    assert_eq!(s.account().state().balances[&(A, USD)].available, 1005);
    assert!(matches!(s.checkpoint(), Err(FinancialErrorV1::Poisoned)));
    assert!(!s.observation_history().unwrap().complete);
    let failure = run_observed_financial_replay_v1(
        request(FinancialRetentionV1::Score, vec![operation]),
        Some(p),
    )
    .unwrap_err();
    assert_eq!(failure.error, FinancialErrorV1::CommittedOutputIncomplete);
    assert_eq!(
        failure.account.unwrap().state().balances[&(A, USD)].available,
        1005
    );
}
