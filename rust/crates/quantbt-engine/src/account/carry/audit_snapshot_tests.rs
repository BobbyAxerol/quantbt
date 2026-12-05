//! Authored native witnesses; execution requires a separate native admission.
use super::*;
use crate::{
    account::{carry::*, products::risk::*, products::*},
    orders::{execution_v1::*, lifecycle_v1::ReportModeV1},
};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId, TimestampNs},
    quantity_contract::{DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const C: CurrencyId = CurrencyId(0);
const I: InstrumentId = InstrumentId(0);

fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}

fn session(retention: FinancialRetentionV1, events: Vec<CarryEventV1>) -> CarrySessionV1 {
    let quantum = DecimalQuantumV1::new(decimal("1")).unwrap();
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![A],
                currencies: vec![NativeCurrencySpecV1 {
                    quantum,
                    rounding: RoundingMode::HalfEven,
                    principal_limit: 1000,
                }],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: C,
                    quantity_quantum: quantum,
                    multiplier: decimal("1"),
                    product: FinancialProductV1::Linear,
                    price_domain: PriceDomain::Positive,
                }],
                maximum_operations: 64,
            }),
            opening: FinancialStateV1 {
                balances: [(
                    (A, C),
                    NativeBalanceV1 {
                        available: 1000,
                        ..Default::default()
                    },
                )]
                .into_iter()
                .collect(),
                positions: [(
                    (A, I),
                    FinancialPositionV1 {
                        lots: 2,
                        average_entry: 10.0,
                        realized_native_count: 0,
                    },
                )]
                .into_iter()
                .collect(),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations: vec![],
            admission: FinancialAdmissionV1::RecordedFact,
            retention,
            valuation: FinancialValuationFrameV1 {
                as_of: 0,
                reporting_currency: C,
                fx_to_reporting: vec![],
                instrument_marks: vec![],
                collateral_haircuts: vec![],
                locked_collateral_eligible: vec![],
                profile_revision: 0,
            },
        },
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 64,
            max_events_per_timestamp: 64,
            max_microstep: 64,
        },
    )
    .unwrap()
}

fn event(id: u64, at: i64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: 1,
        source_sequence: id,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action,
    }
}

fn capture(s: &CarrySessionV1, at: i64, rows: usize) -> CarryAuditSnapshotV1 {
    match s.capture_audit_dependencies(at, rows).unwrap() {
        CarryAuditCaptureV1::Complete(snapshot) => snapshot,
        CarryAuditCaptureV1::Omitted { .. } => panic!("expected retained dependencies"),
    }
}

fn orders(s: &CarrySessionV1) -> OrderExecutionStateV1 {
    let quantum = DecimalQuantumV1::new(decimal("1")).unwrap();
    OrderExecutionStateV1::new(
        OrderExecutionProfileV1 {
            report_mode: ReportModeV1::Incremental,
            revision: 1,
            maximum_orders: 4,
            maximum_reports_per_order: 8,
            maximum_commands_per_callback: 4,
            submit_latency_ns: 0,
            cancel_latency_ns: 0,
            amend_latency_ns: 0,
            feedback_latency_ns: 0,
        },
        vec![OrderInstrumentBindingV1 {
            symbol: 0,
            definition_revision: 0,
            kind: OrderInstrumentKindV1::Position { instrument: I },
            price_quantum: quantum,
            quantity_quantum: quantum,
            minimum_lots: 1,
            maximum_lots: 1000,
            minimum_quote_notional_count: 0,
            lower_price_ticks: None,
            upper_price_ticks: None,
            maker_fees: vec![],
            taker_fees: vec![],
        }],
        None,
        &s.account,
        0,
    )
    .unwrap()
}

fn literal_state() -> CarryStateV1 {
    let mut s = CarryStateV1::default();
    s.borrow.insert(
        (A, C),
        BorrowStateV1 {
            terms: BorrowTermsV1 {
                rate: decimal("0.125"),
                law: RateLawV1::NominalApr,
                period_ns: 100,
                free_count: 2,
                capacity: 90,
                grace_until: 3,
                available_at: 4,
                maximum_age_ns: 50,
                minimum_accrual_count: 1,
            },
            accrued_through: 5,
            recalled: true,
        },
    );
    s.entitlements.insert(
        11,
        FundingEntitlementV1 {
            account: A,
            instrument: I,
            lots: -3,
            requested_lots: 9,
            reference: decimal("12.5"),
            paid: false,
        },
    );
    s.funding_payments.insert(
        12,
        FundingPaymentStateV1 {
            entitlement: 11,
            amount: -7,
            revision: 2,
        },
    );
    s.claims.insert(
        13,
        IncomeClaimV1 {
            account: A,
            currency: C,
            remaining: 8,
        },
    );
    s.redemptions.insert(
        14,
        RedemptionV1 {
            account: A,
            asset: C,
            output: CurrencyId(1),
            ratio: decimal("1.25"),
            expires_at: 90,
            minimum: 2,
            requested: 10,
            locked: 4,
            pending: 3,
            paid: 1,
            capacity_remaining: 20,
            canceled: true,
        },
    );
    s.withdrawals.insert((A, C), false);
    s.estimates.insert((A, I), (6, decimal("-0.0125")));
    s.share_ratios
        .insert(CurrencyId(2), (C, decimal("1.125"), 7, 3));
    let p = &mut s.products;
    p.managed.insert(I);
    p.profiles.insert(
        I,
        ProductProfileV1 {
            instrument: I,
            kind: ProductKindV1::LinearFuture,
            quote: C,
            settlement: C,
            strike: decimal("0"),
            last_trade: 80,
            fixing_start: 81,
            fixing_end: 82,
            expires_at: 83,
            earliest_payment: 84,
            allow_early_termination: false,
        },
    );
    p.fixings.insert(
        21,
        ProductFixingV1 {
            instrument: I,
            value: decimal("13.25"),
            final_fixing: true,
            economic_at: 8,
            available_at: 9,
        },
    );
    p.claims.insert(
        22,
        ProductClaimV1 {
            account: A,
            instrument: I,
            currency: C,
            remaining: 3,
            amount: 5,
            earliest_payment: 84,
            revision: 4,
        },
    );
    p.closed.insert((A, I));
    p.halted.insert(I);
    p.trade_basis.insert((A, I), 12.5);
    p.position_changed_at.insert((A, I), 10);
    p.risk = Some(ProductRiskOutputV1 {
        base_nav: None,
        factors: vec![ProductFactorResultV1 {
            factor_id: u64::MAX,
            unit: 0,
            delta: None,
            gamma: Some(0.5),
            status: 1,
        }],
        scenarios: vec![(u64::MAX - 1, None)],
    });
    p.risk_event = Some((23, 11));
    s
}

fn fact(id: u64, at: i64, lots: i64) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: u64::MAX - 10,
        causation_id: None,
        correlation_id: u64::MAX,
        economic_at: 10,
        available_at: at,
        definition_revision: 0,
        revision: 0,
        kind: FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots,
            price: decimal("10"),
        },
        fees: vec![],
        reservation: None,
    }
}

fn linked_session() -> CarrySessionV1 {
    let mut s = session(FinancialRetentionV1::Audit, vec![]);
    s.order_execution = Some(orders(&s));
    let root = u64::MAX - 2;
    s.account
        .apply(&[fact(root, 10, 3)], s.mode, FinancialFaultV1::None)
        .unwrap();
    let mut replacement = fact(root, 20, 2);
    replacement.revision = 1;
    let mut correction = fact(u64::MAX, 20, 0);
    correction.revision = 1;
    correction.kind = FinancialOperationKindV1::Correction {
        target: root,
        replacement: Box::new(replacement),
    };
    s.account
        .apply(&[correction], s.mode, FinancialFaultV1::None)
        .unwrap();
    let o = s.order_execution.as_mut().unwrap();
    o.generation = 7;
    o.execution_operations
        .insert((u64::MAX, u64::MAX - 1), Some((root, root)));
    o.execution_operations
        .insert((u64::MAX, u64::MAX), Some((u64::MAX, root)));
    o.execution_operations.insert((0, 0), None);
    s
}

#[test]
fn audit_empty_population_and_unconfigured_owner_are_complete() {
    let mut s = session(FinancialRetentionV1::Audit, vec![]);
    let empty = capture(&s, 0, 1);
    assert_eq!(empty.state(), &CarryStateV1::default());
    assert_eq!(
        (
            empty.rows(),
            empty.pending_events(),
            empty.dispatched_events()
        ),
        (0, 0, 0)
    );
    assert_eq!(
        (
            empty.frontier(),
            empty.clock_frontier(),
            empty.dispatch_times()
        ),
        (None, None, None)
    );
    assert!(empty.execution_links().is_none());
    s.order_execution = Some(orders(&s));
    let configured = capture(&s, 0, 1);
    assert!(configured.execution_links().unwrap().links().is_empty());
}

#[test]
fn literal_all_carry_and_product_dependencies_are_detached_and_read_only() {
    let mut s = session(FinancialRetentionV1::Audit, vec![]);
    s.state = literal_state();
    let account = s.account.state().clone();
    let report = s.report.clone();
    let snapshot = capture(&s, 20, 19);
    assert_eq!(snapshot.state(), &literal_state());
    assert_eq!(snapshot.rows(), 19);
    assert_eq!(
        snapshot.state().borrow[&(A, C)].terms.rate,
        decimal("0.125")
    );
    assert_eq!(snapshot.state().funding_payments[&12].revision, 2);
    assert_eq!(s.account.state(), &account);
    assert_eq!(s.report, report);
    assert_eq!(s.account.operation_count(), 0);
    s.state = CarryStateV1::default();
    drop(s);
    assert_eq!(snapshot.state(), &literal_state());
}

#[test]
fn every_variable_collection_and_product_risk_header_charges_before_copy() {
    let full = literal_state();
    assert_eq!(state_rows(&full, 19), Ok(19));
    assert_eq!(state_rows(&full, 18), Err(FinancialErrorV1::Capacity));
    let mut reduced = Vec::new();
    macro_rules! clear {
        ($($field:ident).+) => {{
            let mut state = full.clone();
            state.$($field).+.clear();
            reduced.push(state);
        }};
    }
    clear!(borrow);
    clear!(entitlements);
    clear!(funding_payments);
    clear!(claims);
    clear!(redemptions);
    clear!(withdrawals);
    clear!(estimates);
    clear!(share_ratios);
    clear!(products.managed);
    clear!(products.profiles);
    clear!(products.fixings);
    clear!(products.claims);
    clear!(products.closed);
    clear!(products.halted);
    clear!(products.trade_basis);
    clear!(products.position_changed_at);
    for state in reduced {
        assert_eq!(state_rows(&state, 18), Ok(18));
        assert_eq!(state_rows(&state, 17), Err(FinancialErrorV1::Capacity));
    }
    for factors in [true, false] {
        let mut s = session(FinancialRetentionV1::Audit, vec![]);
        let mut risk = full.products.risk.clone().unwrap();
        if factors {
            risk.factors.clear();
        } else {
            risk.scenarios.clear();
        }
        s.state.products.risk = Some(risk);
        assert_eq!(capture(&s, 0, 2).rows(), 2);
        assert_eq!(
            s.capture_audit_dependencies(0, 1),
            Err(FinancialErrorV1::Capacity)
        );
    }
    let mut overflowing_rows = usize::MAX;
    assert_eq!(
        charge(&mut overflowing_rows, 1, usize::MAX),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn score_and_compact_omit_even_empty_populations_and_validate_budget() {
    for retention in [FinancialRetentionV1::Score, FinancialRetentionV1::Compact] {
        let mut s = session(retention, vec![]);
        for populated in [false, true] {
            if populated {
                s.state = literal_state();
            }
            assert_eq!(
                s.capture_audit_dependencies(0, 1),
                Ok(CarryAuditCaptureV1::Omitted { retention })
            );
            assert_eq!(
                s.capture_audit_dependencies(0, 0),
                Err(FinancialErrorV1::InvalidInput(
                    "carry audit budget must be positive"
                ))
            );
        }
    }
    let s = session(FinancialRetentionV1::Audit, vec![]);
    assert!(s.capture_audit_dependencies(0, 0).is_err());
}

#[test]
fn native_frontier_and_original_dispatch_clocks_are_not_historical_filtering() {
    let mut first = event(
        1,
        10,
        CarryActionV1::WithdrawalPermission {
            account: A,
            currency: C,
            enabled: false,
        },
    );
    first.economic_at = 5;
    first.received_at = 30;
    let second = event(
        2,
        20,
        CarryActionV1::WithdrawalPermission {
            account: A,
            currency: C,
            enabled: true,
        },
    );
    let mut s = session(FinancialRetentionV1::Audit, vec![first, second]);
    s.advance_through(10).unwrap();
    let before = capture(&s, 10, 1);
    assert_eq!(
        (before.frontier(), before.clock_frontier().unwrap().ts.0),
        (Some(10), 10)
    );
    assert_eq!(
        (before.pending_events(), before.dispatched_events()),
        (1, 1)
    );
    assert_eq!(
        before.actor_frontier(ActorV1::Exchange),
        before.clock_frontier()
    );
    assert_eq!(before.actor_frontier(ActorV1::Client), None);
    assert_eq!(
        before.dispatch_times(),
        Some(EventTimesV1 {
            economic: TimestampNs(5),
            available: TimestampNs(10),
            received: TimestampNs(30),
        })
    );
    assert!(s.capture_audit_dependencies(9, 1).is_err());
    s.advance_through(20).unwrap();
    assert!(s.capture_audit_dependencies(10, 1).is_err());
    assert!(!before.state().withdrawals[&(A, C)]);
    assert!(capture(&s, 25, 1).state().withdrawals[&(A, C)]);
    assert_eq!(s.frontier, Some(20));
}

#[test]
fn poison_owner_retention_and_independent_account_frontiers_fail_closed() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut s = session(retention, vec![]);
        s.poisoned = true;
        assert_eq!(
            s.capture_audit_dependencies(0, 1),
            Err(FinancialErrorV1::Poisoned)
        );
        s.poisoned = false;
        s.account.poisoned = true;
        assert_eq!(
            s.capture_audit_dependencies(0, 1),
            Err(FinancialErrorV1::Poisoned)
        );
    }
    let mut s = linked_session();
    assert!(s.capture_audit_dependencies(19, 3).is_err());
    s.retention = FinancialRetentionV1::Score;
    assert!(s.capture_audit_dependencies(20, 3).is_err());
    s.retention = FinancialRetentionV1::Audit;
    s.order_execution.as_mut().unwrap().owner += 1;
    assert_eq!(
        s.capture_audit_dependencies(20, 3),
        Err(FinancialErrorV1::StalePreview)
    );
    let mut s = session(FinancialRetentionV1::Audit, vec![]);
    s.frame.as_of = 5;
    assert!(s.capture_audit_dependencies(4, 1).is_err());
}

#[test]
fn funding_correction_keeps_prior_snapshot_and_records_actual_native_revision() {
    let entitlement = event(
        1,
        1,
        CarryActionV1::FundingEntitlement {
            account: A,
            instrument: I,
            requested_lots: 99,
            reference: decimal("10"),
        },
    );
    let payment = event(
        2,
        2,
        CarryActionV1::FundingPayment {
            entitlement: 1,
            rate: decimal("0.1"),
        },
    );
    let mut correction = event(
        3,
        3,
        CarryActionV1::FundingCorrection {
            payment: 2,
            rate: decimal("0.2"),
        },
    );
    correction.revision = 1;
    let mut s = session(
        FinancialRetentionV1::Audit,
        vec![entitlement, payment, correction],
    );
    s.advance_through(2).unwrap();
    let before = capture(&s, 2, 2);
    s.advance_through(3).unwrap();
    let after = capture(&s, 3, 2);
    assert_eq!(
        (
            before.state().funding_payments[&2].amount,
            before.state().funding_payments[&2].revision
        ),
        (-2, 0)
    );
    assert_eq!(
        (
            after.state().funding_payments[&2].amount,
            after.state().funding_payments[&2].revision
        ),
        (-4, 1)
    );
    assert_eq!(after.state().entitlements[&1].requested_lots, 99);
    assert_eq!(s.account.state().balances[&(A, C)].available, 996);
    assert_eq!(after.account_generation(), s.account.generation);
}

#[test]
fn hedge_funding_keeps_both_side_fixings_and_posts_each_to_the_same_cash_balance() {
    use PositionSideV1::{Long, Short};

    for short_lots in [6, 10] {
        let baseline = session(FinancialRetentionV1::Audit, vec![]);
        let mut opening = baseline.account.state().clone();
        opening.positions.clear();
        let fill = |id, at, position_side, lots| FinancialOperationV1 {
            operation_id: id,
            source_event_id: id,
            causation_id: None,
            correlation_id: id,
            economic_at: at,
            available_at: at,
            definition_revision: 0,
            revision: 0,
            kind: FinancialOperationKindV1::PositionFillBySide {
                account: A,
                instrument: I,
                position_side,
                lots,
                price: decimal("100"),
            },
            fees: vec![],
            reservation: None,
        };
        let fixing = |id, position_side| {
            let mut row = event(
                id,
                12,
                CarryActionV1::FundingEntitlementBySide {
                    account: A,
                    instrument: I,
                    position_side,
                    requested_lots: 97,
                    reference: decimal("100"),
                },
            );
            row.economic_at = 10;
            row.received_at = 15;
            row
        };
        let payment = |id, entitlement| {
            let mut row = event(
                id,
                13,
                CarryActionV1::FundingPayment {
                    entitlement,
                    rate: decimal("0.01"),
                },
            );
            row.causes.push(entitlement);
            row.received_at = 16;
            row
        };
        let mut owner = CarrySessionV1::new(
            FinancialReplayRequestV1 {
                version: 1,
                plan: baseline.account.plan.clone(),
                opening,
                operations: vec![
                    fill(1, 1, Long, 10),
                    fill(2, 2, Short, -short_lots),
                    fill(3, 11, Long, -2),
                ],
                admission: FinancialAdmissionV1::RecordedFact,
                retention: FinancialRetentionV1::Audit,
                valuation: baseline.frame.clone(),
            },
            CarryBundleV1 {
                version: 1,
                events: vec![
                    fixing(11, Long),
                    fixing(12, Short),
                    payment(21, 11),
                    payment(22, 12),
                ],
                maximum_events: 64,
                max_events_per_timestamp: 64,
                max_microstep: 64,
            },
        )
        .unwrap();
        owner.advance_through(12).unwrap();
        assert_eq!(owner.state.entitlements[&11].lots, 10);
        assert_eq!(owner.state.entitlements[&12].lots, -short_lots);
        assert_eq!(owner.account.position(A, I, Long).unwrap().lots, 8);
        assert_eq!(owner.account.state().balances[&(A, C)].available, 1000);
        let mut restored = owner.checkpoint().unwrap();
        for session in [&mut owner, &mut restored] {
            session.advance_through(16).unwrap();
            assert_eq!(session.state.funding_payments[&21].amount, -10);
            assert_eq!(session.state.funding_payments[&22].amount, short_lots);
            assert_eq!(
                session.account.state().balances[&(A, C)].available,
                990 + short_lots
            );
        }
    }
}

#[test]
fn exact_u64_execution_links_preserve_none_roots_and_detach_from_owner() {
    let mut s = linked_session();
    let snapshot = capture(&s, 20, 3);
    let expected = BTreeMap::from([
        ((0, 0), None),
        ((u64::MAX, u64::MAX - 1), Some((u64::MAX - 2, u64::MAX - 2))),
        ((u64::MAX, u64::MAX), Some((u64::MAX, u64::MAX - 2))),
    ]);
    let links = snapshot.execution_links().unwrap();
    assert_eq!(links.links(), &expected);
    assert_eq!(links.links().get(&(0, 0)), Some(&None));
    assert_eq!(links.links().get(&(0, 1)), None);
    assert_eq!((links.owner(), links.generation()), (s.account.owner, 7));
    assert_eq!(
        (snapshot.account_owner(), snapshot.account_generation()),
        (s.account.owner, 2)
    );
    assert_eq!(
        (
            snapshot.last_committed_operation(),
            snapshot.last_available_at()
        ),
        (Some(u64::MAX), Some(20))
    );
    s.order_execution
        .as_mut()
        .unwrap()
        .execution_operations
        .clear();
    drop(s);
    assert_eq!(snapshot.execution_links().unwrap().links(), &expected);
}

#[test]
fn execution_link_capacity_is_aggregate_and_never_truncates() {
    let mut s = linked_session();
    let o = s.order_execution.as_ref().unwrap();
    assert!(o.capture_audit_links(&s.account, 0, None).is_err());
    assert_eq!(
        o.capture_audit_links(&s.account, 2, None),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(
        o.capture_audit_links(&s.account, 3, None)
            .unwrap()
            .links()
            .len(),
        3
    );
    s.state.withdrawals.insert((A, C), false);
    assert_eq!(
        s.capture_audit_dependencies(20, 3),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(capture(&s, 20, 4).rows(), 4);
}

#[test]
fn corrupt_execution_operation_or_source_links_are_rejected_not_repaired() {
    for bad in [
        Some((999, u64::MAX - 2)),
        Some((u64::MAX, 999)),
        Some((u64::MAX - 2, u64::MAX)),
        Some((u64::MAX, u64::MAX)),
    ] {
        let mut s = linked_session();
        s.order_execution
            .as_mut()
            .unwrap()
            .execution_operations
            .insert((0, 0), bad);
        let before = s.account.state().clone();
        assert_eq!(
            s.capture_audit_dependencies(20, 3),
            Err(FinancialErrorV1::InvalidInput(
                "incomplete canonical execution operation link"
            ))
        );
        assert_eq!(s.account.state(), &before);
        assert_eq!(
            s.order_execution.as_ref().unwrap().execution_operations[&(0, 0)],
            bad
        );
    }
}

#[test]
fn corrupt_correction_target_or_replacement_identity_is_rejected() {
    for replacement in [false, true] {
        let mut s = linked_session();
        let FinancialOperationKindV1::Correction {
            target,
            replacement: fact,
        } = &mut s.account.applied.get_mut(&u64::MAX).unwrap().kind
        else {
            panic!("correction fixture")
        };
        if replacement {
            fact.operation_id = 999;
        } else {
            *target = 999;
        }
        assert!(s.capture_audit_dependencies(20, 3).is_err());
    }
}

#[test]
fn default_output_and_execution_paths_do_not_invoke_dependency_capture() {
    for source in [
        include_str!("runtime.rs"),
        include_str!("types.rs"),
        include_str!("../native_currency/replay.rs"),
        include_str!("../../orders/execution_v1/output.rs"),
    ] {
        assert!(!source.contains("capture_audit_dependencies"));
        assert!(!source.contains("capture_audit_links"));
        assert!(!source.contains("CarryAuditSnapshotV1"));
        assert!(!source.contains("OrderExecutionAuditLinksV1"));
    }
}
