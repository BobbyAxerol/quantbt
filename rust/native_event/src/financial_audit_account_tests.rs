use super::*;
use pyo3::types::{PyFloat, PyInt, PyString};
use quantbt_domain::ids::AccountId;
use std::collections::BTreeMap;

#[path = "financial_audit_account_test_fixture.rs"]
mod fixtures;
use fixtures::*;

fn python(test: impl for<'py> FnOnce(Python<'py>)) {
    Python::initialize();
    Python::attach(test);
}

fn row<'py>(
    pages: &FinancialAccountPagesV1,
    py: Python<'py>,
    section: &str,
    index: usize,
) -> Bound<'py, PyDict> {
    pages
        .page(py, section, index, 1, 4093)
        .unwrap()
        .get_item("rows")
        .unwrap()
        .unwrap()
        .get_item(0)
        .unwrap()
        .cast_into::<PyDict>()
        .unwrap()
}

macro_rules! literal {
    ($row:expr; $($key:literal => $value:expr),* $(,)?) => {{
        let row = &$row;
        let mut count = 0;
        $(assert!(row.get_item($key).unwrap().unwrap().eq($value).unwrap(), "{}", $key); count += 1;)*
        assert_eq!(row.len(), count, "no omitted or unexpected fields");
    }};
}

#[test]
fn literal_plan_fields_and_native_order_are_lossless() {
    let (_, snapshot) = fixture();
    let plan = Arc::clone(snapshot.plan());
    let pages = FinancialAccountPagesV1::capture(snapshot).unwrap();
    assert!(Arc::ptr_eq(&plan, pages.snapshot().plan()));
    python(|py| {
        literal!(row(&pages, py, "account.plan_accounts", 0); "row" => 0, "account" => 7, "maximum_operations" => 128);
        literal!(row(&pages, py, "account.plan_accounts", 1); "row" => 1, "account" => 1, "maximum_operations" => 128);
        literal!(row(&pages, py, "account.plan_currencies", 1); "row" => 1, "currency" => 1,
            "quantum" => "0.000000000000000001", "rounding" => "Floor", "principal_limit" => 97);
        let instrument = row(&pages, py, "account.plan_instruments", 1);
        literal!(instrument; "row" => 1, "instrument" => 1, "settlement" => 1,
            "quantity_quantum" => "0.000000000000000001", "multiplier" => "123.000000000000000001",
            "product" => "Premium", "price_domain" => "Signed");
        for key in ["quantity_quantum", "multiplier"] {
            assert!(
                instrument
                    .get_item(key)
                    .unwrap()
                    .unwrap()
                    .is_instance_of::<PyString>()
            );
        }
    });
}

#[test]
fn literal_opening_terminal_balances_positions_reservations_resources_and_claims() {
    let (_, snapshot) = fixture();
    let pages = FinancialAccountPagesV1::capture(snapshot).unwrap();
    python(|py| {
        for (prefix, available, lots, realized) in
            [("opening", 100_000, 5, 37), ("terminal", 102_040, 3, 2037)]
        {
            literal!(row(&pages, py, &format!("account.{prefix}_balances"), 0);
                "row" => 0, "account" => 7, "currency" => 0, "available" => available,
                "reserved" => 13, "locked" => 17, "principal" => 19, "interest" => 23, "receivable" => 29, "payable" => 31);
            let position = row(&pages, py, &format!("account.{prefix}_positions"), 0);
            literal!(position; "row" => 0, "account" => 7, "instrument" => 0,
                "lots" => lots, "average_entry" => 100.0, "realized_native_count" => realized);
            assert!(
                position
                    .get_item("average_entry")
                    .unwrap()
                    .unwrap()
                    .is_instance_of::<PyFloat>()
            );
            literal!(row(&pages, py, &format!("account.{prefix}_reservations"), 0);
                "row" => 0, "reservation_key" => u64::MAX, "reservation_id" => u64::MAX,
                "account" => 7, "parent_id" => (1_u64 << 53) + 1, "package_id" => u64::MAX - 1, "remaining_count" => 2);
            for (ordinal, currency, count) in [(0, 0, 13), (1, 1, 7)] {
                literal!(row(&pages, py, &format!("account.{prefix}_reservation_resources"), ordinal);
                    "row" => ordinal, "reservation_key" => u64::MAX, "reservation_id" => u64::MAX,
                    "ordinal" => ordinal, "currency" => currency, "count" => count);
            }
            literal!(row(&pages, py, &format!("account.{prefix}_transfer_claims"), 0);
                "row" => 0, "claim_key" => u64::MAX - 2, "claim_id" => u64::MAX - 2,
                "from" => 7, "to" => 1, "currency" => 0, "count" => 11);
        }
    });
}

#[test]
fn literal_full_cash_position_postings_and_capital_flows() {
    let (_, snapshot) = fixture();
    let pages = FinancialAccountPagesV1::capture(snapshot).unwrap();
    python(|py| {
        literal!(row(&pages, py, "account.cash_postings", 0);
            "row" => 0, "operation_id" => u64::MAX, "source_event_id" => (1_u64 << 53) + 1,
            "economic_at" => 10, "available_at" => 10, "definition_revision" => u64::MAX,
            "account" => 7, "currency" => 0, "bucket" => "Available", "before_count" => 100_000, "after_count" => 102_000);
        literal!(row(&pages, py, "account.position_postings", 0);
            "row" => 0, "operation_id" => u64::MAX, "source_event_id" => (1_u64 << 53) + 1,
            "economic_at" => 10, "available_at" => 10, "account" => 7, "instrument" => 0,
            "before_lots" => 5, "before_average_entry" => 100.0, "before_realized_native_count" => 37,
            "after_lots" => 3, "after_average_entry" => 100.0, "after_realized_native_count" => 2037);
        literal!(row(&pages, py, "account.capital_flows", 0);
            "row" => 0, "operation_id" => 2, "economic_at" => 20,
            "from" => None::<u32>, "to" => 7, "currency" => 0, "count" => 43);
        for (section, keys) in [
            (
                "account.cash_postings",
                vec![
                    "operation_id",
                    "source_event_id",
                    "definition_revision",
                    "before_count",
                    "after_count",
                ],
            ),
            (
                "account.opening_reservations",
                vec![
                    "reservation_key",
                    "reservation_id",
                    "parent_id",
                    "package_id",
                    "remaining_count",
                ],
            ),
        ] {
            let value = row(&pages, py, section, 0);
            for key in keys {
                assert!(
                    value
                        .get_item(key)
                        .unwrap()
                        .unwrap()
                        .is_instance_of::<PyInt>()
                );
            }
        }
    });
}

#[test]
fn every_discrepancy_variant_has_literal_structured_payload() {
    let mut owner = account();
    let mut fee = operation(3, 30, FinancialOperationKindV1::Fee { account: A });
    fee.fees.push(FinancialFeeV1 {
        currency: Q,
        count: 1,
        source_id: 3,
    });
    fee.reservation = Some(ReservationUseV1 {
        id: u64::MAX - 3,
        required_remainder: vec![amount(Q, 9)],
    });
    apply(
        &mut owner,
        &[
            operation(
                1,
                10,
                FinancialOperationKindV1::Borrow {
                    account: A,
                    amount: amount(Q, 1),
                },
            ),
            operation(
                2,
                20,
                FinancialOperationKindV1::InventoryTransform {
                    account: A,
                    currency: Q,
                    available_delta: -200_000,
                    locked_delta: 0,
                },
            ),
            fee,
        ],
    );
    let pages = FinancialAccountPagesV1::capture(capture(&owner)).unwrap();
    python(|py| {
        literal!(row(&pages, py, "account.discrepancies", 0); "row" => 0, "kind" => "BorrowLimit", "account" => 7, "currency" => 0);
        literal!(row(&pages, py, "account.discrepancies", 1); "row" => 1, "kind" => "CurrencyShortfall", "account" => 7, "currency" => 0);
        literal!(row(&pages, py, "account.discrepancies", 2); "row" => 2, "kind" => "ReservationOverrun", "reservation_id" => u64::MAX - 3);
        let last = pages.sizes[19] - 1;
        literal!(row(&pages, py, "account.discrepancies", last); "row" => last,
            "kind" => "UnfundedRemainder", "reservation_id" => u64::MAX - 3, "currency" => 0, "required" => 9, "funded" => 0);
    });
}

#[test]
fn every_page_width_is_exact_and_rejects_one_cell_short_before_projection() {
    let (_, snapshot) = fixture();
    let pages = FinancialAccountPagesV1::capture(snapshot).unwrap();
    python(|py| {
        for (index, (section, total)) in pages.sections().into_iter().enumerate().skip(3) {
            for start in 0..total {
                let width = pages.cells(index, start);
                let page = pages.page(py, section, start, 1, 9 + width).unwrap();
                assert_eq!(page.len(), 9);
                assert_eq!(row(&pages, py, section, start).len(), width);
                assert!(pages.page(py, section, start, 1, 8 + width).is_err());
            }
            assert!(pages.page(py, section, total, 64, 9).is_ok());
            assert!(pages.page(py, section, total, 64, 8).is_err());
        }
    });
}

#[test]
fn bounded_pages_have_fixed_header_continuous_cursors_and_no_clipping() {
    let owner = account();
    let snapshot = capture(&owner);
    let mut plan = snapshot.plan().as_ref().clone();
    plan.accounts = (0..130).map(AccountId).collect();
    let owner = FinancialAccountV1::new(
        Arc::new(plan),
        snapshot.opening_state().clone(),
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    let pages = FinancialAccountPagesV1::capture(capture(&owner)).unwrap();
    python(|py| {
        let first = pages.page(py, "account.plan_accounts", 0, 64, 201).unwrap();
        literal!(first; "schema" => "quantbt.financial-audit-account.v1", "schema_version" => 1,
            "section" => "account.plan_accounts", "start" => 0, "total_rows" => 130,
            "next_start" => 64, "section_complete" => false, "root_operations" => 0,
            "rows" => first.get_item("rows").unwrap().unwrap());
        assert_eq!(first.get_item("rows").unwrap().unwrap().len().unwrap(), 64);
        assert!(pages.page(py, "account.plan_accounts", 0, 64, 200).is_err());
        for (start, length, next) in [(0, 64, Some(64)), (64, 64, Some(128)), (128, 2, None)] {
            let page = pages
                .page(py, "account.plan_accounts", start, 64, 4093)
                .unwrap();
            assert_eq!(
                page.get_item("rows").unwrap().unwrap().len().unwrap(),
                length
            );
            assert_eq!(
                page.get_item("next_start")
                    .unwrap()
                    .unwrap()
                    .extract::<Option<usize>>()
                    .unwrap(),
                next
            );
            assert_eq!(
                page.get_item("section_complete")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap(),
                next.is_none()
            );
        }
        for (section, start, limit, cells) in [
            ("plan_accounts", 0, 1, 4093),
            ("account.unknown", 0, 1, 4093),
            ("account.plan_accounts", 131, 1, 4093),
            ("account.plan_accounts", usize::MAX, 1, 4093),
            ("account.plan_accounts", 0, 0, 4093),
            ("account.plan_accounts", 0, 65, 4093),
            ("account.plan_accounts", 0, usize::MAX, 4093),
            ("account.plan_accounts", 0, 1, 0),
            ("account.plan_accounts", 0, 1, 4097),
        ] {
            assert!(pages.page(py, section, start, limit, cells).is_err());
        }
        assert!(pages.page(py, "account.plan_accounts", 0, 64, 4096).is_ok());
    });
}

#[test]
fn complete_empty_sections_are_explicit_and_never_capture_failed_owners() {
    let owner = account();
    let snapshot = capture(&owner);
    let empty = FinancialStateV1 {
        balances: BTreeMap::new(),
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    };
    let mut owner = FinancialAccountV1::new(
        Arc::clone(snapshot.plan()),
        empty,
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    let pages = FinancialAccountPagesV1::capture(capture(&owner)).unwrap();
    assert_eq!(pages.snapshot().counts().operation_rows(), 0);
    assert_eq!(pages.snapshot().counts().state_cells(), 0);
    python(|py| {
        for (section, total) in pages.sections() {
            if total != 0 {
                continue;
            }
            let page = pages.page(py, section, 0, 64, 9).unwrap();
            assert_eq!(page.len(), 9);
            assert_eq!(
                page.get_item("section")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                section
            );
            assert_eq!(page.get_item("rows").unwrap().unwrap().len().unwrap(), 0);
            assert!(page.get_item("next_start").unwrap().unwrap().is_none());
            assert!(
                page.get_item("section_complete")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
            assert!(pages.page(py, section, 1, 1, 9).is_err());
            assert!(pages.page(py, section, 0, 1, 8).is_err());
        }
    });
    let op = operation(
        1,
        1,
        FinancialOperationKindV1::Capital {
            from: None,
            to: Some(A),
            amount: amount(Q, 1),
        },
    );
    assert_eq!(
        owner.apply(
            &[op],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::AfterCommit
        ),
        Err(FinancialErrorV1::CommittedOutputIncomplete)
    );
    assert_eq!(
        owner.capture_audit_snapshot(100, FinancialAuditBudgetV1::new(1, 1, 1, 10).unwrap()),
        Err(FinancialErrorV1::Poisoned)
    );
}

#[test]
fn native_owner_and_python_mutations_cannot_change_captured_pages() {
    let (mut owner, snapshot) = fixture();
    let pages = FinancialAccountPagesV1::capture(Arc::clone(&snapshot)).unwrap();
    assert!(std::ptr::eq(pages.snapshot(), snapshot.as_ref()));
    let keys = pages.opening.resources.clone();
    apply(
        &mut owner,
        &[operation(
            3,
            30,
            FinancialOperationKindV1::Release { id: u64::MAX },
        )],
    );
    python(|py| {
        let first = row(&pages, py, "account.terminal_balances", 0);
        first.set_item("available", -1).unwrap();
        first.set_item("invented", "payload").unwrap();
        let second = row(&pages, py, "account.terminal_balances", 0);
        assert_eq!(
            second
                .get_item("available")
                .unwrap()
                .unwrap()
                .extract::<i64>()
                .unwrap(),
            102_040
        );
        assert!(!second.contains("invented").unwrap());
        let resource = row(&pages, py, "account.terminal_reservation_resources", 1);
        resource.set_item("count", 0).unwrap();
        assert_eq!(
            row(&pages, py, "account.terminal_reservation_resources", 1)
                .get_item("count")
                .unwrap()
                .unwrap()
                .extract::<i64>()
                .unwrap(),
            7
        );
    });
    assert_eq!(pages.opening.resources, keys);
    assert_eq!(pages.snapshot().generation(), snapshot.generation());
    assert_eq!(pages.snapshot().terminal_state().reservations.len(), 1);
}

#[test]
fn operation_delegation_uses_actual_capture_counts_and_namespaces_only_section() {
    let owner = account();
    let snapshot = capture(&owner);
    let mut plan = snapshot.plan().as_ref().clone();
    plan.maximum_operations = 1;
    let mut owner = FinancialAccountV1::new(
        Arc::new(plan),
        snapshot.opening_state().clone(),
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    let mut op = operation(u64::MAX, 10, FinancialOperationKindV1::Fee { account: A });
    op.fees = (0..8)
        .map(|source_id| FinancialFeeV1 {
            currency: Q,
            count: -1,
            source_id,
        })
        .collect();
    op.reservation = Some(ReservationUseV1 {
        id: u64::MAX,
        required_remainder: vec![amount(Q, 13), amount(O, 7)],
    });
    apply(&mut owner, &[op]);
    let snapshot = capture(&owner);
    let counts = snapshot.counts();
    let reference = FinancialOperationPagesV1::capture(
        snapshot.operations(),
        counts
            .operation_rows()
            .checked_add(counts.state_cells())
            .unwrap(),
    )
    .unwrap();
    let pages = FinancialAccountPagesV1::capture(snapshot).unwrap();
    assert_eq!(&pages.sizes[..3], &[1, 8, 2]);
    python(|py| {
        for short in ["operations", "fees", "resources"] {
            let section = format!("account.{short}");
            let actual = pages.page(py, &section, 0, 64, 4093).unwrap();
            let expected = reference.page(py, short, 0, 64, 4093).unwrap();
            expected.set_item("section", &section).unwrap();
            assert!(actual.eq(&expected).unwrap());
        }
        assert_eq!(
            row(&pages, py, "account.operations", 0)
                .get_item("operation_id")
                .unwrap()
                .unwrap()
                .extract::<u64>()
                .unwrap(),
            u64::MAX
        );
    });
}

#[test]
fn index_budget_and_checked_add_fail_explicitly_without_truncating() {
    let owner = account();
    let snapshot = capture(&owner);
    let state = snapshot.opening_state();
    let mut used = 0;
    let index = StateIndex::capture(state, &mut used, 7).unwrap();
    assert_eq!(used, 7);
    assert_eq!(index.resources, vec![(u64::MAX, 0), (u64::MAX, 1)]);
    assert!(matches!(
        StateIndex::capture(state, &mut 0, 6),
        Err(FinancialErrorV1::Capacity)
    ));
    assert!(matches!(
        StateIndex::capture(state, &mut 0, 0),
        Err(FinancialErrorV1::Capacity)
    ));
    let mut maximum = usize::MAX;
    assert_eq!(
        charge(&mut maximum, 1, usize::MAX),
        Err(FinancialErrorV1::Overflow)
    );
}

#[test]
fn closed_native_enum_tags_have_explicit_non_debug_spellings() {
    macro_rules! tags {
        ($encode:ident, $type:ident; $($variant:ident => $tag:literal),* $(,)?) => {
            $(assert_eq!($encode($type::$variant), $tag);)*
        };
    }
    tags!(rounding, RoundingMode; Exact => "Exact", Floor => "Floor", Ceiling => "Ceiling",
        TowardZero => "TowardZero", HalfEven => "HalfEven");
    tags!(product, FinancialProductV1; Linear => "Linear", Premium => "Premium", Inverse => "Inverse");
    tags!(price_domain, PriceDomain; Positive => "Positive", Nonnegative => "Nonnegative",
        Signed => "Signed", Bounded => "Bounded");
    tags!(bucket, BalanceBucketV1; Available => "Available", Reserved => "Reserved", Locked => "Locked",
        Principal => "Principal", Interest => "Interest", Receivable => "Receivable", Payable => "Payable");
}
