//! Literal native money/clock controls. Capture the original state before oracles.
use super::*;
use crate::orders::execution_v1::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode},
};
use std::{fmt::Write, sync::Arc};

const A: AccountId = AccountId(0);
const USD: CurrencyId = CurrencyId(0);
const I: InstrumentId = InstrumentId(0);
fn decimal(v: &str) -> ExactDecimalV1 {
    v.parse().unwrap()
}
fn price(v: f64) -> Option<FinancialPriceV1> {
    Some(FinancialPriceV1 {
        value: v,
        economic_at: 0,
        available_at: 0,
        revision: 1,
        maximum_age_ns: 1000,
    })
}
pub(in crate::account::carry) fn request(
    operations: Vec<FinancialOperationV1>,
    horizon: i64,
) -> FinancialReplayRequestV1 {
    let q = DecimalQuantumV1::new(decimal("1")).unwrap();
    FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![A],
            currencies: vec![NativeCurrencySpecV1 {
                quantum: q,
                rounding: RoundingMode::HalfEven,
                principal_limit: 1000,
            }],
            instruments: vec![FinancialInstrumentV1 {
                settlement: USD,
                quantity_quantum: q,
                multiplier: decimal("1"),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 256,
        }),
        opening: FinancialStateV1 {
            balances: BTreeMap::from([(
                (A, USD),
                NativeBalanceV1 {
                    available: 1000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations,
        admission: FinancialAdmissionV1::RecordedFact,
        retention: FinancialRetentionV1::Audit,
        valuation: FinancialValuationFrameV1 {
            as_of: horizon,
            reporting_currency: USD,
            fx_to_reporting: vec![price(1.)],
            instrument_marks: vec![price(100.)],
            collateral_haircuts: vec![1.],
            locked_collateral_eligible: vec![false],
            profile_revision: 1,
        },
    }
}
pub(in crate::account::carry) fn bundle(events: Vec<CarryEventV1>) -> CarryBundleV1 {
    CarryBundleV1 {
        version: 1,
        events,
        maximum_events: 512,
        max_events_per_timestamp: 128,
        max_microstep: 64,
    }
}
pub(in crate::account::carry) fn fill(
    id: u64,
    at: i64,
    lots: i64,
    px: &str,
) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: id,
        economic_at: at,
        available_at: at,
        definition_revision: 0,
        revision: 0,
        kind: FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots,
            price: decimal(px),
        },
        fees: vec![FinancialFeeV1 {
            currency: USD,
            count: 1,
            source_id: id,
        }],
        reservation: None,
    }
}
pub(in crate::account::carry) fn correction(
    id: u64,
    at: i64,
    original: FinancialOperationV1,
    lots: i64,
    px: &str,
) -> FinancialOperationV1 {
    let mut replacement = original;
    replacement.available_at = at;
    replacement.revision = 1;
    replacement.kind = FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: I,
        lots,
        price: decimal(px),
    };
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: id,
        economic_at: at,
        available_at: at,
        definition_revision: 0,
        revision: 1,
        kind: FinancialOperationKindV1::Correction {
            target: replacement.operation_id,
            replacement: Box::new(replacement),
        },
        fees: vec![],
        reservation: None,
    }
}
pub(in crate::account::carry) fn event(id: u64, at: i64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: id + 100,
        source_sequence: 0,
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
pub(in crate::account::carry) fn clock(id: u64, sequence: u64) -> FinancialInputClockV2 {
    FinancialInputClockV2 {
        operation_id: id,
        source_id: 400,
        source_sequence: sequence,
    }
}
pub(in crate::account::carry) fn start(
    events: Vec<CarryEventV1>,
    operations: Vec<FinancialOperationV1>,
) -> (CarrySessionV1, FinancialInputStreamV2) {
    let mut owner = CarrySessionV1::new(request(operations, 15), bundle(events)).unwrap();
    let stream = owner.begin_financial_input_stream_v2().unwrap();
    (owner, stream)
}
pub(in crate::account::carry) fn cash(owner: &CarrySessionV1) -> i64 {
    owner.account.state().balances[&(A, USD)].available
}
pub(in crate::account::carry) fn capture(
    name: &str,
    stage: &str,
    owner: &CarrySessionV1,
    stream: &FinancialInputStreamV2,
) {
    capture_optional(name, stage, owner, Some(stream));
}
fn capture_optional(
    name: &str,
    stage: &str,
    owner: &CarrySessionV1,
    stream: Option<&FinancialInputStreamV2>,
) {
    let Some(root) = std::env::var_os("Q121_STREAM_UNIT_PACKETS") else {
        return;
    };
    let root = std::path::PathBuf::from(root);
    std::fs::create_dir_all(&root).unwrap();
    static IO_SEQUENCE: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let io = IO_SEQUENCE.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let bytes = codec::encode(&(name.to_owned(), stage.to_owned(), owner, stream)).unwrap();
    let mut f = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(format!("{name}-{stage}-{io}.native.bin")))
        .unwrap();
    std::io::Write::write_all(&mut f, &bytes).unwrap();
    let text = money_json(name, stage, owner, stream);
    let mut f = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(format!("{name}-{stage}-{io}.money.json")))
        .unwrap();
    std::io::Write::write_all(&mut f, text.as_bytes()).unwrap();
}

pub(in crate::account::carry) fn money_json(
    name: &str,
    stage: &str,
    owner: &CarrySessionV1,
    stream: Option<&FinancialInputStreamV2>,
) -> String {
    let mut text = format!(
        "{{\"case\":{name:?},\"stage\":{stage:?},\"owner\":{},\"stream_generation\":{},\"horizon\":{},\"operations\":{},\"fills\":{},\"balances\":[",
        owner.account.owner,
        stream
            .map(|v| v.generation().to_string())
            .unwrap_or_else(|| "null".into()),
        stream
            .map(|v| v.horizon().to_string())
            .unwrap_or_else(|| "null".into()),
        owner.account.operation_count(),
        owner
            .account
            .original_nonzero_fill_count()
            .map(|v| v.to_string())
            .unwrap_or_else(|| "null".into())
    );
    for (i, ((a, c), b)) in owner.account.state().balances.iter().enumerate() {
        if i > 0 {
            text.push(',');
        }
        write!(
            &mut text,
            "[{},{},{},{},{},{},{},{},{}]",
            a.0,
            c.0,
            b.available,
            b.reserved,
            b.locked,
            b.principal,
            b.interest,
            b.receivable,
            b.payable
        )
        .unwrap();
    }
    text.push_str("],\"positions\":[");
    for (i, ((a, instrument), p)) in owner.account.state().positions.iter().enumerate() {
        if i > 0 {
            text.push(',');
        }
        write!(
            &mut text,
            "[{},{},{},{},{}]",
            a.0, instrument.0, p.lots, p.average_entry, p.realized_native_count
        )
        .unwrap();
    }
    text.push_str("]}\n");
    text
}

pub(in crate::account::carry) fn advance(s: &mut CarrySessionV1, cutoff: i64) {
    let result = s.advance_through(cutoff);
    let name = std::thread::current()
        .name()
        .unwrap_or("stream-unit")
        .replace(':', "_");
    capture_optional(
        &name,
        &format!("advance-{}", s.clock.dispatched_count()),
        s,
        None,
    );
    result.unwrap();
}
pub(in crate::account::carry) fn advance_order(
    s: &mut CarrySessionV1,
    cutoff: i64,
) -> Option<OrderDecisionViewV1> {
    let result = s.advance_to_order_decision(cutoff);
    let name = std::thread::current()
        .name()
        .unwrap_or("stream-unit")
        .replace(':', "_");
    capture_optional(
        &name,
        &format!("order-advance-{}", s.clock.dispatched_count()),
        s,
        None,
    );
    result.unwrap()
}

#[test]
fn append_preserves_money_until_actual_future_dispatch() {
    let (mut s, mut state) = start(vec![], vec![fill(1, 10, 2, "100")]);
    advance(&mut s, 15);
    capture("future-money", "prefix", &s, &state);
    assert_eq!(cash(&s), 999);
    let owner = s.account.owner;
    let r = s
        .append_financial_inputs_v2(
            &mut state,
            request(vec![fill(1, 10, 2, "100"), fill(2, 20, -2, "110")], 30),
            bundle(vec![]),
            &[clock(2, 0)],
            0,
        )
        .unwrap();
    capture("future-money", "admitted", &s, &state);
    assert_eq!(
        (
            cash(&s),
            s.account.owner,
            r.financial_events,
            r.sealed_through
        ),
        (999, owner, 1, Some(15))
    );
    advance(&mut s, 30);
    capture("future-money", "terminal", &s, &state);
    assert_eq!(cash(&s), 1018);
    assert_eq!(s.account.original_nonzero_fill_count(), Some(2));
    s.validate_financial_input_stream_v2(&state).unwrap();
}

#[test]
fn inclusive_seal_failure_keeps_owner_and_allows_a_valid_successor() {
    let (mut s, mut st) = start(vec![], vec![fill(1, 10, 2, "100")]);
    advance(&mut s, 15);
    assert!(
        s.append_financial_inputs_v2(
            &mut st,
            request(vec![fill(1, 10, 2, "100"), fill(2, 15, -2, "110")], 30),
            bundle(vec![]),
            &[clock(2, 0)],
            0
        )
        .is_err()
    );
    capture("sealed", "refused", &s, &st);
    assert_eq!((cash(&s), st.generation(), st.horizon()), (999, 0, 15));
    s.append_financial_inputs_v2(
        &mut st,
        request(vec![fill(1, 10, 2, "100"), fill(2, 20, -2, "110")], 30),
        bundle(vec![]),
        &[clock(2, 0)],
        0,
    )
    .unwrap();
    advance(&mut s, 30);
    capture("sealed", "terminal", &s, &st);
    assert_eq!(cash(&s), 1018);
}

#[test]
fn changed_prefix_or_initial_valuation_cannot_mutate_the_live_owner() {
    let (mut s, mut st) = start(vec![], vec![fill(1, 10, 2, "100")]);
    advance(&mut s, 15);
    assert!(
        s.append_financial_inputs_v2(
            &mut st,
            request(vec![fill(1, 10, 2, "101")], 30),
            bundle(vec![]),
            &[],
            0
        )
        .is_err()
    );
    let mut r = request(vec![fill(1, 10, 2, "100")], 30);
    r.valuation.instrument_marks[0] = price(101.);
    assert!(
        s.append_financial_inputs_v2(&mut st, r, bundle(vec![]), &[], 0)
            .is_err()
    );
    capture("changed-prefix", "refused", &s, &st);
    assert_eq!((cash(&s), st.generation()), (999, 0));
    s.validate_financial_input_stream_v2(&st).unwrap();
}

#[test]
fn missing_duplicate_or_conflicting_financial_sources_are_atomic() {
    let (mut s, mut st) = start(vec![], vec![fill(1, 10, 2, "100")]);
    advance(&mut s, 15);
    for clocks in [
        vec![],
        vec![clock(2, 0), clock(2, 1)],
        vec![FinancialInputClockV2 {
            operation_id: 2,
            source_id: 0,
            source_sequence: 0,
        }],
    ] {
        assert!(
            s.append_financial_inputs_v2(
                &mut st,
                request(vec![fill(1, 10, 2, "100"), fill(2, 20, -2, "110")], 30),
                bundle(vec![]),
                &clocks,
                0
            )
            .is_err()
        );
    }
    capture("source-clocks", "refused", &s, &st);
    assert_eq!((cash(&s), st.generation()), (999, 0));
}

#[test]
fn appended_correction_does_not_recalculate_observed_funding_rights() {
    let ent = event(
        101,
        12,
        CarryActionV1::FundingEntitlement {
            account: A,
            instrument: I,
            requested_lots: 99,
            reference: decimal("100"),
        },
    );
    let pay = event(
        102,
        13,
        CarryActionV1::FundingPayment {
            entitlement: 101,
            rate: decimal("0.1"),
        },
    );
    let (mut s, mut st) = start(vec![ent.clone(), pay.clone()], vec![fill(1, 10, 2, "100")]);
    advance(&mut s, 15);
    capture("funded-revision", "prefix", &s, &st);
    assert_eq!(cash(&s), 979);
    let mut revised = event(
        103,
        21,
        CarryActionV1::FundingCorrection {
            payment: 102,
            rate: decimal("0.2"),
        },
    );
    revised.revision = 1;
    s.append_financial_inputs_v2(
        &mut st,
        request(
            vec![
                fill(1, 10, 2, "100"),
                correction(2, 20, fill(1, 10, 2, "100"), 1, "90"),
                fill(3, 22, -1, "110"),
            ],
            30,
        ),
        bundle(vec![ent, pay, revised]),
        &[clock(2, 0), clock(3, 1)],
        0,
    )
    .unwrap();
    advance(&mut s, 30);
    capture("funded-revision", "terminal", &s, &st);
    assert_eq!(cash(&s), 978);
    assert_eq!(s.account.original_nonzero_fill_count(), Some(2));
    s.validate_financial_input_stream_v2(&st).unwrap();
}

#[test]
fn a_new_source_can_arrive_before_an_already_declared_future_fact() {
    let (mut s, mut st) = start(vec![], vec![fill(1, 10, 2, "100"), fill(2, 30, -2, "110")]);
    advance(&mut s, 15);
    s.append_financial_inputs_v2(
        &mut st,
        request(
            vec![
                fill(1, 10, 2, "100"),
                fill(2, 30, -2, "110"),
                correction(3, 20, fill(1, 10, 2, "100"), 2, "90"),
            ],
            40,
        ),
        bundle(vec![]),
        &[clock(3, 0)],
        0,
    )
    .unwrap();
    advance(&mut s, 40);
    capture("future-splice", "terminal", &s, &st);
    assert_eq!(cash(&s), 1038);
    assert_eq!(s.account.original_nonzero_fill_count(), Some(2));
}

pub(in crate::account::carry) fn pristine_request(
    s: &CarrySessionV1,
    horizon: i64,
) -> FinancialReplayRequestV1 {
    let mut frame = s.frame.clone();
    frame.as_of = horizon;
    FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::clone(&s.account.plan),
        opening: s.account.opening.clone(),
        operations: vec![],
        admission: s.mode,
        retention: s.retention,
        valuation: frame,
    }
}
pub(in crate::account::carry) fn original_bundle(s: &CarrySessionV1) -> CarryBundleV1 {
    let c = s.clock.config();
    CarryBundleV1 {
        version: 1,
        events: s.economic.values().cloned().collect(),
        maximum_events: c.max_events,
        max_events_per_timestamp: c.max_events_per_timestamp,
        max_microstep: c.max_microstep,
    }
}

#[test]
fn generated_reports_and_partial_cancel_preserve_resources_and_pending_knowledge() {
    let mut s = super::super::checkpoint_tests::order_fixture();
    let r = pristine_request(&s, 301);
    let mut b = original_bundle(&s);
    b.events.push(event(
        109,
        5,
        CarryActionV1::Order(OrderActionV1::Submit(OrderCommandV1 {
            command_id: 2,
            kind: OrderCommandKindV1::Cancel { order_id: 7 },
        })),
    ));
    let mut st = s.begin_financial_input_stream_v2().unwrap();
    assert_eq!(advance_order(&mut s, 3).unwrap().decision_id, 1);
    s.submit_order_commands(&[super::super::checkpoint_tests::place()])
        .unwrap();
    let before = advance_order(&mut s, 3).unwrap();
    capture("partial-cancel", "prefix", &s, &st);
    assert_eq!(s.account.original_nonzero_fill_count(), Some(1));
    s.append_financial_inputs_v2(&mut st, r, b, &[], 0).unwrap();
    let after = s.pending_order_decision_v1().unwrap().unwrap();
    capture("partial-cancel", "admitted", &s, &st);
    assert_eq!(
        (before.event_id, before.received_at, before.known_balances),
        (after.event_id, after.received_at, after.known_balances)
    );
    s.submit_order_commands(&[]).unwrap();
    while advance_order(&mut s, 301).is_some() {
        s.submit_order_commands(&[]).unwrap();
    }
    capture("partial-cancel", "terminal", &s, &st);
    assert_eq!(cash(&s), 989);
    assert_eq!(
        s.account.state().balances[&(A, CurrencyId(1))].available,
        51
    );
    assert_eq!(s.account.original_nonzero_fill_count(), Some(1));
    assert!(s.account.state().reservations.is_empty());
    s.validate_financial_input_stream_v2(&st).unwrap();
}

#[test]
fn stream_authority_cannot_move_to_an_identical_independent_owner() {
    let (s, mut st) = start(vec![], vec![]);
    let mut other = CarrySessionV1::new(request(vec![], 15), bundle(vec![])).unwrap();
    let own = other.begin_financial_input_stream_v2().unwrap();
    assert_eq!(own.root_identity(), st.root_identity());
    assert_eq!(own.current_input_identity(), st.current_input_identity());
    assert!(
        other
            .append_financial_inputs_v2(&mut st, request(vec![], 30), bundle(vec![]), &[], 0)
            .is_err()
    );
    capture("owner-token", "original", &s, &st);
    assert_eq!(cash(&s), 1000);
    assert_eq!(cash(&other), 1000);
}

#[test]
fn identical_retry_returns_the_original_receipt_and_conflicts_do_not_commit() {
    let (mut s, mut st) = start(vec![], vec![fill(1, 10, 2, "100")]);
    advance(&mut s, 15);
    let a = s
        .append_financial_inputs_v2(
            &mut st,
            request(vec![fill(1, 10, 2, "100"), fill(2, 20, -2, "110")], 30),
            bundle(vec![]),
            &[clock(2, 0)],
            0,
        )
        .unwrap();
    let b = s
        .append_financial_inputs_v2(
            &mut st,
            request(vec![fill(1, 10, 2, "100"), fill(2, 20, -2, "110")], 30),
            bundle(vec![]),
            &[clock(2, 0)],
            0,
        )
        .unwrap();
    capture("idempotent", "retried", &s, &st);
    assert_eq!(a, b);
    assert_eq!((st.generation(), cash(&s)), (1, 999));
    assert!(
        s.append_financial_inputs_v2(
            &mut st,
            request(vec![fill(1, 10, 2, "100"), fill(2, 20, -2, "111")], 30),
            bundle(vec![]),
            &[clock(2, 0)],
            0
        )
        .is_err()
    );
    advance(&mut s, 30);
    capture("idempotent", "terminal", &s, &st);
    assert_eq!(cash(&s), 1018);
}

#[test]
fn generated_order_ids_cannot_be_reintroduced_as_external_inputs() {
    let mut s = super::super::checkpoint_tests::order_fixture();
    let r = pristine_request(&s, 301);
    let mut b = original_bundle(&s);
    b.events.push(event(
        1 << 57,
        5,
        CarryActionV1::Order(OrderActionV1::Decision { decision_id: 900 }),
    ));
    let mut st = s.begin_financial_input_stream_v2().unwrap();
    assert!(s.append_financial_inputs_v2(&mut st, r, b, &[], 0).is_err());
    capture("generated-id", "refused", &s, &st);
    assert_eq!((cash(&s), st.generation()), (1000, 0));
}

#[test]
fn stream_arming_after_financial_dispatch_is_refused() {
    let mut s =
        CarrySessionV1::new(request(vec![fill(1, 10, 2, "100")], 15), bundle(vec![])).unwrap();
    advance(&mut s, 15);
    capture_optional("arm-after-dispatch", "unarmed", &s, None);
    assert!(s.begin_financial_input_stream_v2().is_err());
    assert_eq!(cash(&s), 999);
}

#[test]
fn retained_originals_read_cold_without_financial_dispatch() {
    let Some(root) = std::env::var_os("Q121_STREAM_COLD_ROOT") else {
        return;
    };
    let root = std::path::PathBuf::from(root);
    let output = std::path::PathBuf::from(std::env::var_os("Q121_STREAM_COLD_OUTPUT").unwrap());
    std::fs::create_dir_all(&output).unwrap();
    let mut paths: Vec<_> = std::fs::read_dir(&root)
        .unwrap()
        .map(|e| e.unwrap().path())
        .filter(|p| p.to_string_lossy().ends_with(".native.bin"))
        .collect();
    paths.sort();
    assert_eq!(paths.len(), 35);
    let mut partial_witness = false;
    for path in paths {
        // Deserialization and getters only: no account constructor, restore,
        // advance, submit, mutation or financial handler is invoked here.
        let bytes = std::fs::read(&path).unwrap();
        let (name, stage, owner, stream): (
            String,
            String,
            CarrySessionV1,
            Option<FinancialInputStreamV2>,
        ) = codec::decode(&bytes).unwrap();
        let original = path.with_file_name(
            path.file_name()
                .unwrap()
                .to_str()
                .unwrap()
                .replace(".native.bin", ".money.json"),
        );
        let text = money_json(&name, &stage, &owner, stream.as_ref());
        assert_eq!(text, std::fs::read_to_string(original).unwrap());
        if let Some(stream) = &stream {
            owner.validate_financial_input_stream_v2(stream).unwrap();
        }
        if name == "future-money" && stage == "terminal" {
            assert_eq!(cash(&owner), 1018);
        }
        if name == "funded-revision" && stage == "terminal" {
            assert_eq!(cash(&owner), 978);
        }
        if name == "future-splice" && stage == "terminal" {
            assert_eq!(cash(&owner), 1038);
        }
        if name.contains("generated_reports_and_partial_cancel") && stage == "order-advance-16" {
            assert_eq!(cash(&owner), 989);
            assert_eq!(
                owner.account.state().balances[&(A, CurrencyId(1))].available,
                51
            );
            assert!(owner.account.state().reservations.is_empty());
            assert_eq!(owner.account.original_nonzero_fill_count(), Some(1));
            assert_eq!(owner.frontier, Some(10));
            assert!(owner.order_execution.as_ref().unwrap().paused_for_callback);
            assert_eq!(owner.clock.pending_len(), 0);
            partial_witness = true;
        }
        let dest = output.join(
            path.file_name()
                .unwrap()
                .to_str()
                .unwrap()
                .replace(".native.bin", ".money.json"),
        );
        let mut f = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(dest)
            .unwrap();
        std::io::Write::write_all(&mut f, text.as_bytes()).unwrap();
    }
    assert!(partial_witness);
    let receipt = "{\"status\":\"PASS_ORIGINAL_NATIVE_MONEY_READBACK_WITH_TERMINAL_CAPTURE_GAP_RETAINED\",\"snapshots\":35,\"financial_dispatches\":0,\"account_constructors\":0,\"original_partial_cancel_terminal_snapshot_missing\":true,\"original_last_pending_decision_at\":10,\"partial_cancel_cash\":989,\"partial_cancel_base\":51,\"partial_cancel_fills\":1}\n";
    let mut f = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output.join("receipt.json"))
        .unwrap();
    std::io::Write::write_all(&mut f, receipt.as_bytes()).unwrap();
}

#[test]
fn receipt_retry_at_generation_limit_does_not_overflow_or_mutate_the_owner() {
    let (mut owner, mut stream) = start(vec![], vec![]);
    owner
        .append_financial_inputs_v2(&mut stream, request(vec![], 15), bundle(vec![]), &[], 0)
        .unwrap();
    // Counter fault injection exercises the otherwise unreachable u64 limit;
    // it is not fabricated financial history or an actual 2^64-generation run.
    stream.generation = u64::MAX;
    stream.last_receipt.as_mut().unwrap().generation = u64::MAX;
    let receipt = stream.last_receipt.clone().unwrap();
    let before = codec::encode(&owner).unwrap();
    assert!(
        owner
            .advance_financial_input_stream_v2(&stream, 16)
            .is_err()
    );
    assert_eq!(
        owner
            .append_financial_inputs_v2(
                &mut stream,
                request(vec![], 15),
                bundle(vec![]),
                &[],
                u64::MAX - 1
            )
            .unwrap(),
        receipt
    );
    assert_eq!(
        owner.append_financial_inputs_v2(
            &mut stream,
            request(vec![], 16),
            bundle(vec![]),
            &[],
            u64::MAX
        ),
        Err(FinancialErrorV1::Overflow)
    );
    capture("generation-limit-v2", "refused", &owner, &stream);
    assert_eq!(codec::encode(&owner).unwrap(), before);
    assert_eq!(cash(&owner), 1000);
}

#[test]
fn finalization_does_not_revoke_the_previous_read_only_admission_receipt() {
    let mut owner = CarrySessionV1::new(request(vec![], 15), bundle(vec![])).unwrap();
    owner
        .enable_observations(FinancialObservationPlanV1 {
            opening_at: 0,
            grid_times: vec![5, 15],
            capture_events: true,
            maximum_snapshots: 16,
        })
        .unwrap();
    let mut stream = owner.begin_financial_input_stream_v2().unwrap();
    let receipt = owner
        .append_financial_inputs_v2(&mut stream, request(vec![], 30), bundle(vec![]), &[], 0)
        .unwrap();
    assert!(
        owner
            .advance_financial_input_stream_v2(&stream, 30)
            .unwrap()
            .is_none()
    );
    owner.finish_observations(30).unwrap();
    let before = codec::encode(&owner).unwrap();
    assert_eq!(
        owner
            .append_financial_inputs_v2(&mut stream, request(vec![], 30), bundle(vec![]), &[], 0)
            .unwrap(),
        receipt
    );
    capture("finalization-retry-v2", "terminal", &owner, &stream);
    assert_eq!(codec::encode(&owner).unwrap(), before);
    assert_eq!(cash(&owner), 1000);
}
