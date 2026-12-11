//! Literal witnesses only; native execution requires separate admission.
use super::*;
use pyo3::types::{PyFloat, PyInt, PyString};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode},
};
use quantbt_engine::{
    account::native_currency::{PositionSideV1, position_key_v1},
    account::products::risk::{ProductFactorResultV1, ProductRiskOutputV1},
    orders::{
        algorithms_v1::AlgorithmLocusV1, execution_v1::package_output::PackageAdverseV1,
        packages_v1::*,
    },
};
use std::collections::BTreeMap;

const HIGH: u64 = (1_u64 << 53) + 1;
const A: AccountId = AccountId(u32::MAX);
const C: CurrencyId = CurrencyId(u16::MAX);
const INSTRUMENT: InstrumentId = InstrumentId(u32::MAX);
const FUNDING_INSTRUMENT: InstrumentId = InstrumentId((1_u32 << 30) - 1);

fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}

fn literal_state() -> CarryStateV1 {
    let mut state = CarryStateV1::default();
    state.borrow.insert(
        (A, C),
        BorrowStateV1 {
            terms: BorrowTermsV1 {
                rate: decimal("0.125"),
                law: RateLawV1::NominalApr,
                period_ns: 100,
                free_count: 2,
                capacity: i64::MAX,
                grace_until: -3,
                available_at: 900,
                maximum_age_ns: 50,
                minimum_accrual_count: 1,
            },
            accrued_through: 100,
            recalled: true,
        },
    );
    state.entitlements.insert(
        u64::MAX,
        FundingEntitlementV1 {
            account: A,
            instrument: position_key_v1(A, FUNDING_INSTRUMENT, PositionSideV1::Short)
                .unwrap()
                .1,
            lots: i64::MIN,
            requested_lots: 9,
            reference: decimal("9007199254740993.125"),
            paid: false,
        },
    );
    state.funding_payments.insert(
        HIGH,
        FundingPaymentStateV1 {
            entitlement: u64::MAX,
            amount: -7,
            revision: u32::MAX,
        },
    );
    state.claims.insert(
        HIGH + 1,
        IncomeClaimV1 {
            account: A,
            currency: C,
            remaining: 8,
        },
    );
    state.redemptions.insert(
        HIGH + 2,
        RedemptionV1 {
            account: A,
            asset: C,
            output: CurrencyId(1),
            ratio: decimal("1.25"),
            expires_at: i64::MAX,
            minimum: 2,
            requested: 10,
            locked: 4,
            pending: 3,
            paid: 1,
            capacity_remaining: 20,
            canceled: true,
        },
    );
    state.withdrawals.insert((A, C), false);
    state
        .estimates
        .insert((A, INSTRUMENT), (i64::MIN, decimal("-0.0125")));
    state
        .share_ratios
        .insert(C, (CurrencyId(0), decimal("1.125"), 900, u32::MAX));
    let products = &mut state.products;
    products.managed.insert(INSTRUMENT);
    // Preserve both map key and embedded instrument, without substituting one.
    products.profiles.insert(
        INSTRUMENT,
        ProductProfileV1 {
            instrument: InstrumentId(0),
            kind: ProductKindV1::InverseFuturesPut,
            quote: C,
            settlement: CurrencyId(1),
            strike: decimal("13.25"),
            last_trade: 80,
            fixing_start: 81,
            fixing_end: 82,
            expires_at: 83,
            earliest_payment: 84,
            allow_early_termination: false,
        },
    );
    products.fixings.insert(
        u64::MAX,
        ProductFixingV1 {
            instrument: INSTRUMENT,
            value: decimal("13.25"),
            final_fixing: true,
            economic_at: 100,
            available_at: 900,
        },
    );
    products.claims.insert(
        HIGH,
        ProductClaimV1 {
            account: A,
            instrument: INSTRUMENT,
            currency: C,
            remaining: 3,
            amount: 5,
            earliest_payment: 1000,
            revision: u32::MAX,
        },
    );
    products.closed.insert((A, INSTRUMENT));
    products.halted.insert(INSTRUMENT);
    products.trade_basis.insert((A, INSTRUMENT), -12.5);
    products
        .position_changed_at
        .insert((A, INSTRUMENT), i64::MIN);
    products.risk = Some(ProductRiskOutputV1 {
        base_nav: None,
        factors: vec![
            ProductFactorResultV1 {
                factor_id: u64::MAX,
                unit: 3,
                delta: None,
                gamma: Some(0.5),
                status: 1,
            },
            ProductFactorResultV1 {
                factor_id: 0,
                unit: 0,
                delta: Some(-0.0),
                gamma: None,
                status: 4,
            },
        ],
        scenarios: vec![(u64::MAX, None), (0, Some(-123.5))],
    });
    products.risk_event = Some((HIGH, i64::MIN));
    state
}

fn rows<'a>(sections: &'a [Section], name: &str) -> &'a [Row] {
    &sections.iter().find(|s| s.name == name).unwrap().rows
}

fn only(sections: &[Section], name: &str, expected: Row) {
    assert_eq!(rows(sections, name), &[expected], "{name}");
}

#[test]
fn every_carry_map_value_and_key_is_preserved_literally() {
    let mut sections = empty_sections();
    let state = literal_state();
    index_state(&mut sections, &state, &Default::default());
    only(
        &sections,
        "carry.borrow",
        vec![
            ("account", U(u32::MAX.into())),
            ("currency", U(u16::MAX.into())),
            ("rate", D("0.125".into())),
            ("law", T("NominalApr")),
            ("period_ns", S(100)),
            ("free_count", S(2)),
            ("capacity", S(i64::MAX)),
            ("grace_until", S(-3)),
            ("available_at", S(900)),
            ("maximum_age_ns", S(50)),
            ("minimum_accrual_count", S(1)),
            ("accrued_through", S(100)),
            ("recalled", B(true)),
        ],
    );
    only(
        &sections,
        "carry.entitlements",
        vec![
            ("entitlement_id", U(u64::MAX)),
            ("account", U(u32::MAX.into())),
            ("instrument", U(FUNDING_INSTRUMENT.0.into())),
            ("lots", S(i64::MIN)),
            ("requested_lots", S(9)),
            ("reference", D("9007199254740993.125".into())),
            ("paid", B(false)),
            ("position_side", T("short")),
        ],
    );
    only(
        &sections,
        "carry.funding_payments",
        vec![
            ("payment_id", U(HIGH)),
            ("entitlement", U(u64::MAX)),
            ("amount", S(-7)),
            ("revision", U(u32::MAX.into())),
        ],
    );
    only(
        &sections,
        "carry.claims",
        vec![
            ("claim_id", U(HIGH + 1)),
            ("account", U(u32::MAX.into())),
            ("currency", U(u16::MAX.into())),
            ("remaining", S(8)),
        ],
    );
    only(
        &sections,
        "carry.redemptions",
        vec![
            ("request_id", U(HIGH + 2)),
            ("account", U(u32::MAX.into())),
            ("asset", U(u16::MAX.into())),
            ("output", U(1)),
            ("ratio", D("1.25".into())),
            ("expires_at", S(i64::MAX)),
            ("minimum", S(2)),
            ("requested", S(10)),
            ("locked", S(4)),
            ("pending", S(3)),
            ("paid", S(1)),
            ("capacity_remaining", S(20)),
            ("canceled", B(true)),
        ],
    );
    only(
        &sections,
        "carry.withdrawals",
        vec![
            ("account", U(u32::MAX.into())),
            ("currency", U(u16::MAX.into())),
            ("enabled", B(false)),
        ],
    );
    only(
        &sections,
        "carry.estimates",
        vec![
            ("account", U(u32::MAX.into())),
            ("instrument", U(u32::MAX.into())),
            ("at", S(i64::MIN)),
            ("rate", D("-0.0125".into())),
        ],
    );
    only(
        &sections,
        "carry.share_ratios",
        vec![
            ("asset", U(u16::MAX.into())),
            ("underlying", U(0)),
            ("ratio", D("1.125".into())),
            ("at", S(900)),
            ("revision", U(u32::MAX.into())),
        ],
    );
    assert_eq!(sections.iter().map(|s| s.rows.len()).sum::<usize>(), 22);
}

#[test]
fn every_product_map_set_risk_result_and_risk_event_is_preserved_literally() {
    let mut sections = empty_sections();
    index_state(&mut sections, &literal_state(), &Default::default());
    only(
        &sections,
        "carry.products",
        vec![
            ("risk_present", B(true)),
            ("risk_event_id", U(HIGH)),
            ("risk_event_at", S(i64::MIN)),
        ],
    );
    only(
        &sections,
        "carry.products.managed",
        vec![("instrument", U(u32::MAX.into()))],
    );
    only(
        &sections,
        "carry.products.profiles",
        vec![
            ("key_instrument", U(u32::MAX.into())),
            ("instrument", U(0)),
            ("kind", T("InverseFuturesPut")),
            ("quote", U(u16::MAX.into())),
            ("settlement", U(1)),
            ("strike", D("13.25".into())),
            ("last_trade", S(80)),
            ("fixing_start", S(81)),
            ("fixing_end", S(82)),
            ("expires_at", S(83)),
            ("earliest_payment", S(84)),
            ("allow_early_termination", B(false)),
        ],
    );
    only(
        &sections,
        "carry.products.fixings",
        vec![
            ("fixing_id", U(u64::MAX)),
            ("instrument", U(u32::MAX.into())),
            ("value", D("13.25".into())),
            ("final_fixing", B(true)),
            ("economic_at", S(100)),
            ("available_at", S(900)),
        ],
    );
    only(
        &sections,
        "carry.products.claims",
        vec![
            ("claim_id", U(HIGH)),
            ("account", U(u32::MAX.into())),
            ("instrument", U(u32::MAX.into())),
            ("currency", U(u16::MAX.into())),
            ("remaining", S(3)),
            ("amount", S(5)),
            ("earliest_payment", S(1000)),
            ("revision", U(u32::MAX.into())),
        ],
    );
    only(
        &sections,
        "carry.products.closed",
        vec![
            ("account", U(u32::MAX.into())),
            ("instrument", U(u32::MAX.into())),
        ],
    );
    only(
        &sections,
        "carry.products.halted",
        vec![("instrument", U(u32::MAX.into()))],
    );
    only(
        &sections,
        "carry.products.trade_basis",
        vec![
            ("account", U(u32::MAX.into())),
            ("instrument", U(u32::MAX.into())),
            ("value", F(-12.5)),
        ],
    );
    only(
        &sections,
        "carry.products.position_changed_at",
        vec![
            ("account", U(u32::MAX.into())),
            ("instrument", U(u32::MAX.into())),
            ("at", S(i64::MIN)),
        ],
    );
    only(
        &sections,
        "carry.products.risk",
        vec![("base_nav", Cell::Null)],
    );
    assert_eq!(
        rows(&sections, "carry.products.risk_factors"),
        &[
            vec![
                ("ordinal", I(0)),
                ("factor_id", U(u64::MAX)),
                ("unit", U(3)),
                ("delta", Cell::Null),
                ("gamma", F(0.5)),
                ("status", U(1))
            ],
            vec![
                ("ordinal", I(1)),
                ("factor_id", U(0)),
                ("unit", U(0)),
                ("delta", F(-0.0)),
                ("gamma", Cell::Null),
                ("status", U(4))
            ],
        ]
    );
    assert_eq!(
        rows(&sections, "carry.products.risk_scenarios"),
        &[
            vec![
                ("ordinal", I(0)),
                ("scenario_id", U(u64::MAX)),
                ("nav", Cell::Null)
            ],
            vec![("ordinal", I(1)), ("scenario_id", U(0)), ("nav", F(-123.5))],
        ]
    );
}

#[test]
fn risk_event_is_not_lost_without_a_risk_output_and_absence_is_not_zero() {
    let mut state = CarryStateV1::default();
    state.products.risk_event = Some((0, 0));
    let mut sections = empty_sections();
    index_state(&mut sections, &state, &Default::default());
    only(
        &sections,
        "carry.products",
        vec![
            ("risk_present", B(false)),
            ("risk_event_id", U(0)),
            ("risk_event_at", S(0)),
        ],
    );
    assert!(rows(&sections, "carry.products.risk").is_empty());
    state.products.risk_event = None;
    let mut sections = empty_sections();
    index_state(&mut sections, &state, &Default::default());
    only(
        &sections,
        "carry.products",
        vec![
            ("risk_present", B(false)),
            ("risk_event_id", Cell::Null),
            ("risk_event_at", Cell::Null),
        ],
    );
}

#[test]
fn execution_links_keep_exact_keys_absent_values_and_correction_source_roots() {
    let links: ExecutionOperationLinksV1 = [
        ((u64::MAX, u64::MAX), Some((u64::MAX, HIGH))),
        ((HIGH, HIGH + 1), Some((HIGH, HIGH))),
        ((0, 0), None),
    ]
    .into_iter()
    .collect();
    let mut sections = empty_sections();
    index_links(&mut sections, &links);
    assert_eq!(
        rows(&sections, "carry.execution_links"),
        &[
            vec![
                ("order_id", U(0)),
                ("report_id", U(0)),
                ("operation_id", Cell::Null),
                ("source_id", Cell::Null)
            ],
            vec![
                ("order_id", U(HIGH)),
                ("report_id", U(HIGH + 1)),
                ("operation_id", U(HIGH)),
                ("source_id", U(HIGH))
            ],
            vec![
                ("order_id", U(u64::MAX)),
                ("report_id", U(u64::MAX)),
                ("operation_id", U(u64::MAX)),
                ("source_id", U(HIGH))
            ],
        ]
    );
}

fn packages() -> Vec<PackageExecutionOutputV1> {
    let mut state = PackageStateV1::new(PackageSpecV1 {
        package_id: u64::MAX,
        profile_revision: HIGH,
        account: A,
        starts_at: 0,
        deadline_at: 2000,
        policy: PackagePolicyV1::Concurrent,
        nodes: [u64::MAX, HIGH]
            .into_iter()
            .map(|node_id| PackageLegV1 {
                node_id,
                after: vec![],
                not_before: 0,
                resource: None,
                recovery: false,
                action: PackageLegActionV1::Financial {
                    action: Box::new(CarryActionV1::Borrow {
                        account: A,
                        currency: C,
                        count: 1,
                    }),
                    fees: vec![],
                    reference_node: None,
                },
            })
            .collect(),
        locus: AlgorithmLocusV1::Client,
        maximum_steps: 8,
        maximum_attempts: 2,
        retry_delay_ns: 1,
        recovery_policy: PackageRecoveryV1::Abandon,
        hedge: None,
        target_units: 1,
        net_limit_count: None,
        net_currency: None,
        fees_included: false,
        sweep_currency: None,
        risk_recovery: false,
    })
    .unwrap();
    state.actor_at = Some(900);
    state.physical_observed_at = Some(100);
    state.physical_valid_until = Some(1500);
    state.stopped = true;
    state.failed = true;
    state.pending_atomic = true;
    state.reason = Some("LATE_RECEIPT");
    let node = state.nodes.get_mut(&HIGH).unwrap();
    node.orders = vec![u64::MAX, HIGH, u64::MAX, 0];
    node.event_ids = vec![HIGH + 1, u64::MAX, 0, HIGH + 1];
    node.received_reports = [u64::MAX, HIGH, 0].into_iter().collect();
    node.received_account_reports = [u64::MAX, HIGH + 2, 1].into_iter().collect();
    node.disposition = "SUBMITTED";
    node.reason = Some("WAITING_RECEIPT");
    node.last_at = Some(900);
    node.physical_disposition = "APPLIED";
    node.physical_at = Some(100);
    let first = PackageExecutionOutputV1 {
        matches: vec![],
        adverse: PackageAdverseV1::unavailable("NOT_REQUESTED"),
        state,
        as_of: 1000,
        audit: true,
        legs: vec![],
        quantity_complete: false,
        lifecycle_complete: false,
        sweep_complete: None,
        balances: vec![],
    };
    let mut second = first.clone();
    second.state.spec.package_id = HIGH;
    second.state.nodes.clear();
    second.state.actor_at = None;
    second.state.physical_observed_at = Some(0);
    second.state.physical_valid_until = None;
    second.state.reason = None;
    vec![first, second]
}

#[test]
fn aggregate_budget_counts_headers_nodes_and_every_member_before_copy() {
    let mut packages = packages();
    // 21 carry rows + 2 package headers + 2 nodes + 4+4+3+3 members.
    assert_eq!(source_count(21, &packages, 39).unwrap(), 39);
    assert!(matches!(
        source_count(21, &packages, 38),
        Err(FinancialErrorV1::Capacity)
    ));
    assert_eq!(source_count(0, &[], 1).unwrap(), 0);
    assert!(source_count(0, &[], 0).is_err());
    assert!(matches!(
        source_count(usize::MAX, &packages, usize::MAX),
        Err(FinancialErrorV1::Overflow)
    ));
    // A later omitted package must reject, even with no node/member rows.
    packages[1].audit = false;
    assert!(matches!(
        source_count(0, &packages, 100),
        Err(FinancialErrorV1::InvalidInput(_))
    ));
    let mut count = usize::MAX;
    assert!(matches!(
        charge(&mut count, 1, usize::MAX),
        Err(FinancialErrorV1::Overflow)
    ));
}

#[test]
fn package_membership_retains_input_order_duplicates_sorted_sets_and_separate_clocks() {
    let mut sections = empty_sections();
    index_packages(&mut sections, &packages());
    assert_eq!(
        rows(&sections, "package.headers")[0],
        vec![
            ("package_row", I(0)),
            ("package_id", U(u64::MAX)),
            ("profile_revision", U(HIGH)),
            ("account", U(u32::MAX.into())),
            ("as_of", S(1000)),
            ("actor_at", S(900)),
            ("physical_observed_at", S(100)),
            ("physical_valid_until", S(1500)),
            ("stopped", B(true)),
            ("failed", B(true)),
            ("pending_atomic", B(true)),
            ("reason", T("LATE_RECEIPT")),
        ]
    );
    assert_eq!(
        rows(&sections, "package.nodes"),
        &[
            vec![
                ("package_row", I(0)),
                ("node_id", U(HIGH)),
                ("disposition", T("SUBMITTED")),
                ("reason", T("WAITING_RECEIPT")),
                ("last_at", S(900)),
                ("physical_disposition", T("APPLIED")),
                ("physical_at", S(100))
            ],
            vec![
                ("package_row", I(0)),
                ("node_id", U(u64::MAX)),
                ("disposition", T("WAITING")),
                ("reason", Cell::Null),
                ("last_at", Cell::Null),
                ("physical_disposition", T("WAITING")),
                ("physical_at", Cell::Null)
            ],
        ]
    );
    for (name, expected) in [
        ("package.orders", vec![u64::MAX, HIGH, u64::MAX, 0]),
        ("package.events", vec![HIGH + 1, u64::MAX, 0, HIGH + 1]),
        ("package.received_reports", vec![0, HIGH, u64::MAX]),
        (
            "package.received_account_reports",
            vec![1, HIGH + 2, u64::MAX],
        ),
    ] {
        let expected: Vec<Row> = expected
            .into_iter()
            .enumerate()
            .map(|(ordinal, id)| {
                vec![
                    ("package_row", I(0)),
                    ("node_id", U(HIGH)),
                    ("ordinal", I(ordinal)),
                    ("id", U(id)),
                ]
            })
            .collect();
        assert_eq!(rows(&sections, name), expected, "{name}");
    }
    assert_eq!(sections.iter().map(|s| s.rows.len()).sum::<usize>(), 18);
}

fn empty_snapshot() -> Arc<CarryAuditSnapshotV1> {
    let q = DecimalQuantumV1::new(decimal("1")).unwrap();
    let session = CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![AccountId(0)],
                currencies: vec![NativeCurrencySpecV1 {
                    quantum: q,
                    rounding: RoundingMode::HalfEven,
                    principal_limit: 1000,
                }],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: CurrencyId(0),
                    quantity_quantum: q,
                    multiplier: decimal("1"),
                    product: FinancialProductV1::Linear,
                    price_domain: PriceDomain::Positive,
                }],
                maximum_operations: 8,
            }),
            opening: FinancialStateV1 {
                balances: BTreeMap::new(),
                positions: BTreeMap::new(),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations: vec![],
            admission: FinancialAdmissionV1::RecordedFact,
            retention: FinancialRetentionV1::Audit,
            valuation: FinancialValuationFrameV1 {
                as_of: 0,
                reporting_currency: CurrencyId(0),
                fx_to_reporting: vec![],
                instrument_marks: vec![],
                collateral_haircuts: vec![],
                locked_collateral_eligible: vec![],
                profile_revision: 0,
            },
        },
        CarryBundleV1 {
            version: 1,
            events: vec![],
            maximum_events: 8,
            max_events_per_timestamp: 8,
            max_microstep: 8,
        },
    )
    .unwrap();
    match session.capture_audit_dependencies(0, 1).unwrap() {
        CarryAuditCaptureV1::Complete(snapshot) => Arc::new(snapshot),
        _ => panic!("explicit audit snapshot required"),
    }
}

#[test]
fn public_capture_keeps_arc_identity_stable_roster_and_aggregate_budget() {
    let snapshot = empty_snapshot();
    let packages = packages();
    assert_eq!(snapshot.rows(), 0);
    assert!(FinancialCarryPagesV1::capture(snapshot.clone(), &packages, 17).is_err());
    assert_eq!(Arc::strong_count(&snapshot), 1);
    let captured = FinancialCarryPagesV1::capture(snapshot.clone(), &packages, 18).unwrap();
    assert!(std::ptr::eq(captured.snapshot(), snapshot.as_ref()));
    assert_eq!(captured.source_rows, 18);
    let roster = captured.sections();
    assert_eq!(roster.len(), 29);
    assert_eq!(
        roster.iter().map(|v| v.0).collect::<Vec<_>>(),
        SECTION_NAMES
    );
    assert_eq!(roster.iter().map(|v| v.1).sum::<usize>(), 21);
    only(
        &captured.sections,
        "carry.execution",
        vec![
            ("configured", B(false)),
            ("owner", Cell::Null),
            ("generation", Cell::Null),
        ],
    );
}

fn field<'py>(value: &Bound<'py, PyAny>, name: &str) -> Bound<'py, PyAny> {
    value.get_item(name).unwrap()
}

#[test]
fn page_has_exact_nine_field_envelope_and_strict_row_cell_cursor_bounds() {
    Python::initialize();
    Python::attach(|py| {
        let captured = FinancialCarryPagesV1::capture(empty_snapshot(), &packages(), 18).unwrap();
        let first = captured.page(py, "package.headers", 0, 1, 21).unwrap();
        assert_eq!(first.len(), 9);
        assert_eq!(
            first.keys().extract::<Vec<String>>().unwrap(),
            [
                "schema",
                "version",
                "section",
                "start",
                "total_rows",
                "next_start",
                "section_complete",
                "rows",
                "source_rows",
            ]
        );
        assert_eq!(field(&first, "schema").extract::<String>().unwrap(), SCHEMA);
        assert_eq!(field(&first, "version").extract::<u32>().unwrap(), 1);
        assert_eq!(field(&first, "next_start").extract::<usize>().unwrap(), 1);
        assert!(!field(&first, "section_complete").extract::<bool>().unwrap());
        assert_eq!(field(&first, "source_rows").extract::<usize>().unwrap(), 18);
        assert!(captured.page(py, "package.headers", 0, 1, 20).is_err());
        assert!(captured.page(py, "package.headers", 0, 2, 32).is_err());
        let final_page = captured.page(py, "package.headers", 1, 64, 21).unwrap();
        assert!(field(&final_page, "next_start").is_none());
        assert!(
            field(&final_page, "section_complete")
                .extract::<bool>()
                .unwrap()
        );
        let empty = captured.page(py, "carry.borrow", 0, 64, 9).unwrap();
        assert_eq!(field(&empty, "rows").len().unwrap(), 0);
        assert!(field(&empty, "section_complete").extract::<bool>().unwrap());
        for (name, start, limit, cells) in [
            ("unknown", 0, 1, 4096),
            ("carry.borrow", 1, 1, 4096),
            ("package.headers", 3, 1, 4096),
            ("package.headers", usize::MAX, 1, 4096),
            ("package.headers", 0, 0, 4096),
            ("package.headers", 0, 65, 4096),
            ("package.headers", 0, 1, 0),
            ("package.headers", 0, 1, 8),
            ("package.headers", 0, 1, 4097),
        ] {
            assert!(captured.page(py, name, start, limit, cells).is_err());
        }
        let end = captured.page(py, "package.headers", 2, 1, 9).unwrap();
        assert_eq!(field(&end, "rows").len().unwrap(), 0);
    });
}

#[test]
fn python_values_preserve_integer_decimal_nullable_float_types_and_negative_zero() {
    Python::initialize();
    Python::attach(|py| {
        let mut sections = empty_sections();
        index_state(&mut sections, &literal_state(), &Default::default());
        let p = page(py, &sections, 21, "carry.entitlements", 0, 1, 4096).unwrap();
        let row = field(&p, "rows").get_item(0).unwrap();
        for (key, expected) in [("entitlement_id", u64::MAX), ("account", u32::MAX.into())] {
            let v = field(&row, key);
            assert!(v.is_instance_of::<PyInt>());
            assert_eq!(v.extract::<u64>().unwrap(), expected);
        }
        assert_eq!(field(&row, "lots").extract::<i64>().unwrap(), i64::MIN);
        let reference = field(&row, "reference");
        assert!(reference.is_instance_of::<PyString>());
        assert_eq!(
            reference.extract::<String>().unwrap(),
            "9007199254740993.125"
        );
        let p = page(py, &sections, 21, "carry.products.risk_factors", 0, 2, 4096).unwrap();
        let first = field(&p, "rows").get_item(0).unwrap();
        assert!(field(&first, "delta").is_none());
        let gamma = field(&first, "gamma");
        assert!(gamma.is_instance_of::<PyFloat>());
        assert_eq!(gamma.extract::<f64>().unwrap(), 0.5);
        let second = field(&p, "rows").get_item(1).unwrap();
        let zero = field(&second, "delta").extract::<f64>().unwrap();
        assert_eq!(zero.to_bits(), (-0.0_f64).to_bits());
        assert!(field(&second, "gamma").is_none());
    });
}

#[test]
fn package_clock_extremes_remain_optional_and_pages_are_detached_after_source_drop() {
    Python::initialize();
    Python::attach(|py| {
        let mut source = packages();
        source[0].state.actor_at = Some(i64::MAX);
        source[0].state.physical_observed_at = Some(i64::MIN);
        let node = source[0].state.nodes.get_mut(&HIGH).unwrap();
        node.last_at = Some(0);
        node.physical_at = None;
        let captured = FinancialCarryPagesV1::capture(empty_snapshot(), &source, 18).unwrap();
        source[0].state.nodes.clear();
        source[0].state.spec.package_id = 7;
        drop(source);
        let first = captured.page(py, "package.headers", 0, 2, 4096).unwrap();
        let second = captured.page(py, "package.headers", 0, 2, 4096).unwrap();
        assert!(!first.is(&second));
        assert!(!field(&first, "rows").is(field(&second, "rows")));
        let row = field(&first, "rows").get_item(0).unwrap();
        assert_eq!(field(&row, "actor_at").extract::<i64>().unwrap(), i64::MAX);
        assert_eq!(
            field(&row, "physical_observed_at")
                .extract::<i64>()
                .unwrap(),
            i64::MIN
        );
        row.set_item("package_id", 7).unwrap();
        field(&first, "rows").call_method0("clear").unwrap();
        let again = captured.page(py, "package.headers", 0, 2, 4096).unwrap();
        assert!(again.eq(&second).unwrap());
        let node = captured.page(py, "package.nodes", 0, 1, 4096).unwrap();
        let row = field(&node, "rows").get_item(0).unwrap();
        assert_eq!(field(&row, "last_at").extract::<i64>().unwrap(), 0);
        assert!(field(&row, "physical_at").is_none());
        let member = captured.page(py, "package.orders", 0, 1, 4096).unwrap();
        let row = field(&member, "rows").get_item(0).unwrap();
        assert!(field(&row, "id").is_instance_of::<PyInt>());
        assert_eq!(field(&row, "id").extract::<u64>().unwrap(), u64::MAX);
        drop(captured);
        assert_eq!(field(&second, "rows").len().unwrap(), 2);
    });
}

#[test]
fn all_rate_law_and_product_kind_tags_are_explicit_not_debug_payloads() {
    for (kind, expected) in [
        (ProductKindV1::LinearFuture, "LinearFuture"),
        (ProductKindV1::InverseFuture, "InverseFuture"),
        (ProductKindV1::PremiumCall, "PremiumCall"),
        (ProductKindV1::PremiumPut, "PremiumPut"),
        (ProductKindV1::FuturesCall, "FuturesCall"),
        (ProductKindV1::FuturesPut, "FuturesPut"),
        (ProductKindV1::InverseCall, "InverseCall"),
        (ProductKindV1::InversePut, "InversePut"),
        (ProductKindV1::InverseFuturesCall, "InverseFuturesCall"),
        (ProductKindV1::InverseFuturesPut, "InverseFuturesPut"),
    ] {
        assert_eq!(product_kind(kind), expected);
    }
    for (law, expected) in [
        (RateLawV1::PerPeriod, "PerPeriod"),
        (RateLawV1::NominalApr, "NominalApr"),
        (RateLawV1::EffectiveApy, "EffectiveApy"),
    ] {
        let mut state = literal_state();
        state.borrow.get_mut(&(A, C)).unwrap().terms.law = law;
        let mut sections = empty_sections();
        index_state(&mut sections, &state, &Default::default());
        assert_eq!(rows(&sections, "carry.borrow")[0][3], ("law", T(expected)));
    }
}

#[test]
fn sixty_four_row_pages_have_continuous_cursors_and_reserve_parent_identity_cells() {
    Python::initialize();
    Python::attach(|py| {
        let mut source = packages();
        source.truncate(1);
        source[0].state.nodes.retain(|&id, _| id == HIGH);
        let node = source[0].state.nodes.get_mut(&HIGH).unwrap();
        node.orders = (0..65).map(|v| HIGH + v).collect();
        node.event_ids.clear();
        node.received_reports.clear();
        node.received_account_reports.clear();
        // One package header, one node, and 65 membership rows.
        assert!(FinancialCarryPagesV1::capture(empty_snapshot(), &source, 66).is_err());
        let captured = FinancialCarryPagesV1::capture(empty_snapshot(), &source, 67).unwrap();
        // 9 envelope + 64 * 4 row cells + 3 parent identity cells = 268.
        let first = captured.page(py, "package.orders", 0, 64, 268 - 3).unwrap();
        assert_eq!(field(&first, "rows").len().unwrap(), 64);
        assert_eq!(field(&first, "total_rows").extract::<usize>().unwrap(), 65);
        assert_eq!(field(&first, "next_start").extract::<usize>().unwrap(), 64);
        assert!(!field(&first, "section_complete").extract::<bool>().unwrap());
        assert!(captured.page(py, "package.orders", 0, 64, 267 - 3).is_err());
        let last = captured.page(py, "package.orders", 64, 64, 13).unwrap();
        assert_eq!(field(&last, "rows").len().unwrap(), 1);
        assert!(field(&last, "next_start").is_none());
        assert!(field(&last, "section_complete").extract::<bool>().unwrap());
        let row = field(&last, "rows").get_item(0).unwrap();
        assert_eq!(field(&row, "ordinal").extract::<usize>().unwrap(), 64);
        assert_eq!(field(&row, "id").extract::<u64>().unwrap(), HIGH + 64);
        assert!(captured.page(py, "package.orders", 64, 64, 12).is_err());
        assert!(captured.page(py, "package.orders", 0, 65, 4096).is_err());
    });
}

#[test]
fn repeated_package_ids_use_encoding_joins_without_merging_or_completion_inference() {
    let mut source = packages();
    source[1] = source[0].clone();
    let captured = FinancialCarryPagesV1::capture(empty_snapshot(), &source, 34).unwrap();
    assert_eq!(captured.source_rows, 34);
    let headers = rows(&captured.sections, "package.headers");
    assert_eq!(headers[0][0], ("package_row", I(0)));
    assert_eq!(headers[1][0], ("package_row", I(1)));
    assert_eq!(headers[0][1], ("package_id", U(u64::MAX)));
    assert_eq!(headers[1][1], ("package_id", U(u64::MAX)));
    let orders = rows(&captured.sections, "package.orders");
    assert_eq!(orders.len(), 8);
    assert_eq!(orders[0][0], ("package_row", I(0)));
    assert_eq!(orders[4][0], ("package_row", I(1)));
    for section in &captured.sections {
        for row in &section.rows {
            for (field, _) in row {
                assert!(
                    ![
                        "economic_complete",
                        "action_complete",
                        "campaign_id",
                        "pnl",
                        "quantity_complete",
                        "lifecycle_complete",
                        "sweep_complete"
                    ]
                    .contains(field)
                );
            }
        }
    }
}

#[test]
fn frontier_exports_every_snapshot_clock_count_and_native_account_identity() {
    let snapshot = empty_snapshot();
    let captured = FinancialCarryPagesV1::capture(snapshot.clone(), &[], 1).unwrap();
    only(
        &captured.sections,
        "carry.frontier",
        vec![
            ("account_owner", U(snapshot.account_owner())),
            ("account_generation", U(snapshot.account_generation())),
            ("last_committed_operation", Cell::Null),
            ("last_available_at", Cell::Null),
            ("observed_at", S(0)),
            ("frontier", Cell::Null),
            ("pending_events", I(0)),
            ("dispatched_events", I(0)),
            ("retained_source_rows", I(0)),
            ("clock_frontier_at", Cell::Null),
            ("clock_frontier_microstep", Cell::Null),
            ("exchange_frontier_at", Cell::Null),
            ("exchange_frontier_microstep", Cell::Null),
            ("native_frontier_at", Cell::Null),
            ("native_frontier_microstep", Cell::Null),
            ("client_frontier_at", Cell::Null),
            ("client_frontier_microstep", Cell::Null),
            ("dispatch_economic_at", Cell::Null),
            ("dispatch_available_at", Cell::Null),
            ("dispatch_received_at_metadata", Cell::Null),
        ],
    );
    Python::initialize();
    Python::attach(|py| {
        // 20 frontier fields + 9 envelope fields, before the parent's 3 cells.
        assert!(captured.page(py, "carry.frontier", 0, 1, 28).is_err());
        let page = captured.page(py, "carry.frontier", 0, 1, 29).unwrap();
        assert_eq!(field(&page, "rows").get_item(0).unwrap().len().unwrap(), 20);
        assert_eq!(field(&page, "source_rows").extract::<usize>().unwrap(), 0);
    });
}

#[test]
fn frontier_instants_keep_microsteps_and_future_dispatch_receipts_are_metadata_only() {
    use quantbt_domain::ids::TimestampNs;
    let mut row = vec![];
    clock_fields(
        &mut row,
        "native_frontier_at",
        "native_frontier_microstep",
        Some(ClockInstantV1 {
            ts: TimestampNs(i64::MIN),
            microstep: u32::MAX,
        }),
    );
    clock_fields(
        &mut row,
        "client_frontier_at",
        "client_frontier_microstep",
        None,
    );
    dispatch_fields(
        &mut row,
        Some(EventTimesV1 {
            economic: TimestampNs(-100),
            available: TimestampNs(100),
            received: TimestampNs(i64::MAX),
        }),
    );
    assert_eq!(
        row,
        vec![
            ("native_frontier_at", S(i64::MIN)),
            ("native_frontier_microstep", U(u32::MAX.into())),
            ("client_frontier_at", Cell::Null),
            ("client_frontier_microstep", Cell::Null),
            ("dispatch_economic_at", S(-100)),
            ("dispatch_available_at", S(100)),
            ("dispatch_received_at_metadata", S(i64::MAX)),
        ]
    );
    let mut zero = vec![];
    clock_fields(
        &mut zero,
        "clock_frontier_at",
        "clock_frontier_microstep",
        Some(ClockInstantV1 {
            ts: TimestampNs(0),
            microstep: 0,
        }),
    );
    assert_eq!(
        zero,
        vec![
            ("clock_frontier_at", S(0)),
            ("clock_frontier_microstep", U(0))
        ]
    );
}
