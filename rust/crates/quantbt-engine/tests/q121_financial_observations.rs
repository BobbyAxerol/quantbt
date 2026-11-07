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
