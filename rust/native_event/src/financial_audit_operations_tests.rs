use super::*;
use pyo3::types::PyInt;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::ExactDecimalV1,
};

fn amount(count: i64) -> ResourceAmountV1 {
    ResourceAmountV1 {
        currency: CurrencyId(2),
        count,
    }
}

fn operation(kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: u64::MAX,
        source_event_id: (1 << 53) + 1,
        causation_id: Some(0),
        correlation_id: u64::MAX - 1,
        economic_at: i64::MIN,
        available_at: i64::MAX,
        definition_revision: u64::MAX,
        revision: u32::MAX,
        kind,
        fees: vec![],
        reservation: None,
    }
}

fn field<'a>(row: &'a Row, key: &str) -> &'a Cell {
    &row.iter().find(|(name, _)| *name == key).unwrap().1
}

fn variants() -> Vec<(&'static str, FinancialOperationKindV1)> {
    use FinancialOperationKindV1 as K;
    let account = AccountId(1);
    let instrument = InstrumentId(3);
    let price: ExactDecimalV1 = "123.000000000000000001".parse().unwrap();
    vec![
        (
            "Borrow",
            K::Borrow {
                account,
                amount: amount(11),
            },
        ),
        (
            "Repay",
            K::Repay {
                account,
                amount: amount(12),
            },
        ),
        (
            "AccrueInterest",
            K::AccrueInterest {
                account,
                amount: amount(13),
            },
        ),
        (
            "CapitalizeInterest",
            K::CapitalizeInterest {
                account,
                amount: amount(14),
            },
        ),
        (
            "PayInterest",
            K::PayInterest {
                account,
                amount: amount(15),
            },
        ),
        (
            "AccrueReceivable",
            K::AccrueReceivable {
                account,
                amount: amount(16),
            },
        ),
        (
            "SettleReceivable",
            K::SettleReceivable {
                account,
                amount: amount(17),
            },
        ),
        (
            "AccruePayable",
            K::AccruePayable {
                account,
                amount: amount(18),
            },
        ),
        (
            "SettlePayable",
            K::SettlePayable {
                account,
                amount: amount(19),
            },
        ),
        (
            "Lock",
            K::Lock {
                account,
                amount: amount(20),
            },
        ),
        (
            "Unlock",
            K::Unlock {
                account,
                amount: amount(21),
            },
        ),
        (
            "InventoryTransform",
            K::InventoryTransform {
                account,
                currency: CurrencyId(2),
                available_delta: -22,
                locked_delta: 23,
            },
        ),
        (
            "AssetConversion",
            K::AssetConversion {
                account,
                input: amount(24),
                output: amount(25),
                from_locked: true,
                to_receivable: false,
            },
        ),
        (
            "Capital",
            K::Capital {
                from: None,
                to: Some(account),
                amount: amount(26),
            },
        ),
        (
            "TransferPending",
            K::TransferPending(FinancialTransferClaimV1 {
                claim_id: u64::MAX,
                from: account,
                to: AccountId(4),
                amount: amount(27),
            }),
        ),
        (
            "SettleTransfer",
            K::SettleTransfer {
                claim_id: u64::MAX - 2,
                count: 28,
            },
        ),
        (
            "ReturnTransfer",
            K::ReturnTransfer {
                claim_id: u64::MAX - 3,
                count: 29,
            },
        ),
        (
            "SpotFill",
            K::SpotFill {
                account,
                base: CurrencyId(2),
                quote: CurrencyId(0),
                base_count: -30,
                price,
            },
        ),
        (
            "PositionFill",
            K::PositionFill {
                account,
                instrument,
                lots: -31,
                price,
            },
        ),
        (
            "PositionSettlement",
            K::PositionSettlement {
                account,
                instrument,
                price,
                payout: amount(-32),
                close: true,
                pending: true,
            },
        ),
        ("Fee", K::Fee { account }),
        (
            "SettledCashflow",
            K::SettledCashflow {
                account,
                amount: amount(-33),
                channel: SettledCashflowChannelV1::Funding,
            },
        ),
        (
            "Reserve",
            K::Reserve(FinancialReservationV1 {
                id: 34,
                account,
                parent_id: 35,
                package_id: 36,
                remaining: vec![amount(37)],
            }),
        ),
        ("Release", K::Release { id: 38 }),
        (
            "Correction",
            K::Correction {
                target: 39,
                replacement: Box::new(operation(K::Fee { account })),
            },
        ),
    ]
}

#[test]
fn all_operation_kinds_and_metadata_have_unique_structured_fields() {
    for (tag, kind) in variants() {
        let pages = FinancialOperationPagesV1::capture(&[operation(kind)], 100).unwrap();
        let row = &pages.operations[0];
        assert_eq!(field(row, "kind"), &Cell::Tag(tag));
        assert_eq!(field(row, "operation_id"), &Cell::Unsigned(u64::MAX));
        assert_eq!(
            field(row, "source_event_id"),
            &Cell::Unsigned((1 << 53) + 1)
        );
        assert_eq!(field(row, "definition_revision"), &Cell::Unsigned(u64::MAX));
        assert_eq!(field(row, "revision"), &Cell::Unsigned(u64::from(u32::MAX)));
        assert_eq!(field(row, "economic_at"), &Cell::Signed(i64::MIN));
        assert_eq!(field(row, "available_at"), &Cell::Signed(i64::MAX));
        assert_eq!(field(row, "causation_id"), &Cell::Unsigned(0));
        let keys: std::collections::BTreeSet<_> = row.iter().map(|(key, _)| key).collect();
        assert_eq!(keys.len(), row.len());
        assert!(row.len() < 30);
    }
}

#[test]
fn exact_decimal_cashflow_channel_sign_and_settlement_survive_encoding() {
    let source: Vec<_> = variants().into_iter().map(|(_, v)| operation(v)).collect();
    let pages = FinancialOperationPagesV1::capture(&source, 100).unwrap();
    let fill = pages
        .operations
        .iter()
        .find(|r| field(r, "kind") == &Cell::Tag("PositionFill"))
        .unwrap();
    assert_eq!(
        field(fill, "price"),
        &Cell::Decimal("123.000000000000000001".into())
    );
    assert_eq!(field(fill, "lots"), &Cell::Signed(-31));
    let settlement = &pages.operations[19];
    assert_eq!(field(settlement, "payout_count"), &Cell::Signed(-32));
    assert_eq!(field(settlement, "pending"), &Cell::Bool(true));
    for (channel, tag) in [
        (SettledCashflowChannelV1::Funding, "Funding"),
        (SettledCashflowChannelV1::Income, "Income"),
        (SettledCashflowChannelV1::Settlement, "Settlement"),
    ] {
        let p = FinancialOperationPagesV1::capture(
            &[operation(FinancialOperationKindV1::SettledCashflow {
                account: AccountId(1),
                amount: amount(-7),
                channel,
            })],
            1,
        )
        .unwrap();
        assert_eq!(field(&p.operations[0], "channel"), &Cell::Tag(tag));
        assert_eq!(field(&p.operations[0], "count"), &Cell::Signed(-7));
    }
}

#[test]
fn every_variant_preserves_its_literal_economic_payload() {
    let source: Vec<_> = variants().into_iter().map(|(_, v)| operation(v)).collect();
    let pages = FinancialOperationPagesV1::capture(&source, 27).unwrap();
    for (index, count) in (11_i64..=21).enumerate() {
        let row = &pages.operations[index];
        assert_eq!(field(row, "account"), &Cell::Unsigned(1));
        assert_eq!(field(row, "currency"), &Cell::Unsigned(2));
        assert_eq!(field(row, "count"), &Cell::Signed(count));
    }
    let expected = [
        (
            11,
            vec![
                ("available_delta", Cell::Signed(-22)),
                ("locked_delta", Cell::Signed(23)),
            ],
        ),
        (
            12,
            vec![
                ("input_currency", Cell::Unsigned(2)),
                ("input_count", Cell::Signed(24)),
                ("output_currency", Cell::Unsigned(2)),
                ("output_count", Cell::Signed(25)),
                ("from_locked", Cell::Bool(true)),
                ("to_receivable", Cell::Bool(false)),
            ],
        ),
        (
            13,
            vec![
                ("from", Cell::Null),
                ("to", Cell::Unsigned(1)),
                ("count", Cell::Signed(26)),
            ],
        ),
        (
            14,
            vec![
                ("claim_id", Cell::Unsigned(u64::MAX)),
                ("from", Cell::Unsigned(1)),
                ("to", Cell::Unsigned(4)),
                ("count", Cell::Signed(27)),
            ],
        ),
        (
            15,
            vec![
                ("claim_id", Cell::Unsigned(u64::MAX - 2)),
                ("count", Cell::Signed(28)),
            ],
        ),
        (
            16,
            vec![
                ("claim_id", Cell::Unsigned(u64::MAX - 3)),
                ("count", Cell::Signed(29)),
            ],
        ),
        (
            17,
            vec![
                ("base", Cell::Unsigned(2)),
                ("quote", Cell::Unsigned(0)),
                ("base_count", Cell::Signed(-30)),
            ],
        ),
        (
            18,
            vec![
                ("instrument", Cell::Unsigned(3)),
                ("lots", Cell::Signed(-31)),
            ],
        ),
        (
            19,
            vec![
                ("instrument", Cell::Unsigned(3)),
                ("payout_currency", Cell::Unsigned(2)),
                ("payout_count", Cell::Signed(-32)),
                ("close", Cell::Bool(true)),
                ("pending", Cell::Bool(true)),
            ],
        ),
        (20, vec![("account", Cell::Unsigned(1))]),
        (
            21,
            vec![
                ("currency", Cell::Unsigned(2)),
                ("count", Cell::Signed(-33)),
                ("channel", Cell::Tag("Funding")),
            ],
        ),
        (
            22,
            vec![
                ("reservation_id", Cell::Unsigned(34)),
                ("parent_id", Cell::Unsigned(35)),
                ("package_id", Cell::Unsigned(36)),
            ],
        ),
        (23, vec![("reservation_id", Cell::Unsigned(38))]),
        (
            24,
            vec![
                ("target", Cell::Unsigned(39)),
                ("replacement_row", Cell::Index(25)),
            ],
        ),
    ];
    for (index, values) in expected {
        for (key, expected) in values {
            assert_eq!(field(&pages.operations[index], key), &expected);
        }
    }
}

#[test]
fn correction_replacements_fees_and_both_resource_roles_have_exact_parentage() {
    let mut leaf = operation(FinancialOperationKindV1::Reserve(FinancialReservationV1 {
        id: 88,
        account: AccountId(1),
        parent_id: 3,
        package_id: 4,
        remaining: vec![amount(17), amount(19)],
    }));
    leaf.operation_id = 55;
    leaf.fees = vec![FinancialFeeV1 {
        currency: CurrencyId(2),
        count: -3,
        source_id: u64::MAX,
    }];
    leaf.reservation = Some(ReservationUseV1 {
        id: 99,
        required_remainder: vec![amount(23)],
    });
    let mut parent = operation(FinancialOperationKindV1::Correction {
        target: 5,
        replacement: Box::new(leaf),
    });
    parent.fees.push(FinancialFeeV1 {
        currency: CurrencyId(0),
        count: 7,
        source_id: 1,
    });
    let mut source = vec![
        parent,
        operation(FinancialOperationKindV1::Fee {
            account: AccountId(1),
        }),
    ];
    let captured = FinancialOperationPagesV1::capture(&source, 8).unwrap();
    assert_eq!(
        (
            captured.roots,
            captured.operations.len(),
            captured.fees.len(),
            captured.resources.len()
        ),
        (2, 3, 2, 3)
    );
    assert_eq!(
        field(&captured.operations[0], "replacement_row"),
        &Cell::Index(1)
    );
    assert_eq!(
        field(&captured.operations[1], "parent_row"),
        &Cell::Index(0)
    );
    assert_eq!(field(&captured.operations[1], "root_row"), &Cell::Index(0));
    assert_eq!(field(&captured.operations[2], "root_row"), &Cell::Index(2));
    assert_eq!(field(&captured.operations[2], "parent_row"), &Cell::Null);
    assert_eq!(field(&captured.fees[1], "operation_row"), &Cell::Index(1));
    assert_eq!(
        field(&captured.fees[1], "source_id"),
        &Cell::Unsigned(u64::MAX)
    );
    assert_eq!(
        field(&captured.resources[0], "role"),
        &Cell::Tag("required_remainder")
    );
    assert_eq!(field(&captured.resources[0], "count"), &Cell::Signed(23));
    assert_eq!(
        field(&captured.resources[2], "role"),
        &Cell::Tag("reserve_remaining")
    );
    assert_eq!(field(&captured.resources[2], "ordinal"), &Cell::Index(1));
    source.clear();
    assert_eq!(
        field(&captured.operations[1], "operation_id"),
        &Cell::Unsigned(55)
    );
    assert_eq!(field(&captured.fees[1], "count"), &Cell::Signed(-3));
}

#[test]
fn budget_charges_nested_rows_before_copy_and_never_truncates() {
    let source: Vec<_> = variants().into_iter().map(|(_, v)| operation(v)).collect();
    assert_eq!(counts(&source, 27).unwrap(), [26, 0, 1]);
    assert_eq!(
        FinancialOperationPagesV1::capture(&source, 26),
        Err(FinancialErrorV1::Capacity)
    );
    assert!(FinancialOperationPagesV1::capture(&source, 0).is_err());
    let mut total = usize::MAX;
    assert_eq!(
        charge(&mut total, 1, usize::MAX),
        Err(FinancialErrorV1::Overflow)
    );
    assert!(
        FinancialOperationPagesV1::capture(&[], 1)
            .unwrap()
            .operations
            .is_empty()
    );
}

fn python(test: impl for<'py> FnOnce(Python<'py>)) {
    Python::initialize();
    Python::attach(test);
}

#[test]
fn pages_preserve_uint64_exact_decimal_cursor_and_detached_values() {
    let source = vec![
        operation(FinancialOperationKindV1::PositionFill {
            account: AccountId(1),
            instrument: InstrumentId(0),
            lots: -3,
            price: "123.000000000000000001".parse().unwrap(),
        }),
        operation(FinancialOperationKindV1::Fee {
            account: AccountId(1),
        }),
    ];
    let pages = FinancialOperationPagesV1::capture(&source, 2).unwrap();
    python(|py| {
        let first = pages.page(py, "operations", 0, 1, 64).unwrap();
        assert_eq!(
            first
                .get_item("next_start")
                .unwrap()
                .unwrap()
                .extract::<usize>()
                .unwrap(),
            1
        );
        assert!(
            !first
                .get_item("section_complete")
                .unwrap()
                .unwrap()
                .extract::<bool>()
                .unwrap()
        );
        let rows = first.get_item("rows").unwrap().unwrap();
        let row = rows.get_item(0).unwrap();
        let id = row.get_item("operation_id").unwrap();
        assert!(id.is_instance_of::<PyInt>());
        assert_eq!(id.extract::<u64>().unwrap(), u64::MAX);
        assert_eq!(
            row.get_item("price").unwrap().extract::<String>().unwrap(),
            "123.000000000000000001"
        );
        row.set_item("operation_id", 0).unwrap();
        let again = pages.page(py, "operations", 0, 1, 64).unwrap();
        assert_eq!(
            again
                .get_item("rows")
                .unwrap()
                .unwrap()
                .get_item(0)
                .unwrap()
                .get_item("operation_id")
                .unwrap()
                .extract::<u64>()
                .unwrap(),
            u64::MAX
        );
        let last = pages.page(py, "operations", 1, 1, 64).unwrap();
        assert!(last.get_item("next_start").unwrap().unwrap().is_none());
        assert!(
            last.get_item("section_complete")
                .unwrap()
                .unwrap()
                .extract::<bool>()
                .unwrap()
        );
    });
}

#[test]
fn page_limits_and_cursors_reject_without_partial_projection() {
    let pages = FinancialOperationPagesV1::capture(
        &[operation(FinancialOperationKindV1::Fee {
            account: AccountId(0),
        })],
        1,
    )
    .unwrap();
    python(|py| {
        for (section, start, limit, cells) in [
            ("unknown", 0, 1, 64),
            ("operations", 2, 1, 64),
            ("operations", 0, 0, 64),
            ("operations", 0, 65, 4096),
            ("operations", 0, 1, 4097),
            ("operations", 0, 1, 0),
            ("operations", 0, 1, 9),
            ("fees", 0, 1, 8),
            ("operations", 1, usize::MAX, 64),
        ] {
            assert!(pages.page(py, section, start, limit, cells).is_err());
        }
        let empty = pages.page(py, "fees", 0, 64, 9).unwrap();
        assert_eq!(empty.get_item("rows").unwrap().unwrap().len().unwrap(), 0);
        assert!(
            empty
                .get_item("section_complete")
                .unwrap()
                .unwrap()
                .extract::<bool>()
                .unwrap()
        );
        assert!(pages.page(py, "operations", 1, 1, 9).is_ok());
    });
}

#[test]
fn pagination_covers_each_section_once_in_original_order() {
    let source: Vec<_> = variants().into_iter().map(|(_, v)| operation(v)).collect();
    let pages = FinancialOperationPagesV1::capture(&source, 27).unwrap();
    python(|py| {
        for section in ["operations", "fees", "resources"] {
            let expected = pages.section(section).unwrap().len();
            let mut cursor = 0;
            let mut actual = 0;
            loop {
                let page = pages.page(py, section, cursor, 3, 256).unwrap();
                let rows = page.get_item("rows").unwrap().unwrap();
                actual += rows.len().unwrap();
                let next = page
                    .get_item("next_start")
                    .unwrap()
                    .unwrap()
                    .extract::<Option<usize>>()
                    .unwrap();
                if let Some(next) = next {
                    assert!(next > cursor);
                    cursor = next;
                } else {
                    break;
                }
            }
            assert_eq!(actual, expected);
        }
    });
}

fn nested_fixture() -> Vec<FinancialOperationV1> {
    let mut leaf = operation(FinancialOperationKindV1::Reserve(FinancialReservationV1 {
        id: 88,
        account: AccountId(1),
        parent_id: 3,
        package_id: 4,
        remaining: vec![amount(17)],
    }));
    leaf.operation_id = 3;
    leaf.fees = vec![FinancialFeeV1 {
        currency: CurrencyId(2),
        count: -3,
        source_id: u64::MAX,
    }];
    leaf.reservation = Some(ReservationUseV1 {
        id: 99,
        required_remainder: vec![amount(23)],
    });
    let mut middle = operation(FinancialOperationKindV1::Correction {
        target: 8,
        replacement: Box::new(leaf),
    });
    middle.operation_id = 2;
    let mut root = operation(FinancialOperationKindV1::Correction {
        target: 7,
        replacement: Box::new(middle),
    });
    root.operation_id = 1;
    root.fees = vec![FinancialFeeV1 {
        currency: CurrencyId(0),
        count: 7,
        source_id: 1,
    }];
    vec![root]
}

#[test]
fn nested_correction_parentage_survives_one_row_page_boundaries() {
    let pages = FinancialOperationPagesV1::capture(&nested_fixture(), 7).unwrap();
    python(|py| {
        for index in 0..3 {
            let page = pages.page(py, "operations", index, 1, 64).unwrap();
            let row = page.get_item("rows").unwrap().unwrap().get_item(0).unwrap();
            assert_eq!(
                row.get_item("row").unwrap().extract::<usize>().unwrap(),
                index
            );
            assert_eq!(
                row.get_item("root_row")
                    .unwrap()
                    .extract::<usize>()
                    .unwrap(),
                0
            );
            assert_eq!(
                row.get_item("parent_row")
                    .unwrap()
                    .extract::<Option<usize>>()
                    .unwrap(),
                index.checked_sub(1)
            );
            assert_eq!(
                row.get_item("operation_id")
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                (index + 1) as u64
            );
            assert_eq!(
                row.get_item("correlation_id")
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                u64::MAX - 1
            );
            if index < 2 {
                assert_eq!(
                    row.get_item("replacement_row")
                        .unwrap()
                        .extract::<usize>()
                        .unwrap(),
                    index + 1
                );
                assert_eq!(
                    row.get_item("target").unwrap().extract::<u64>().unwrap(),
                    7 + index as u64
                );
            } else {
                assert_eq!(
                    row.get_item("reservation_use_id")
                        .unwrap()
                        .extract::<u64>()
                        .unwrap(),
                    99
                );
            }
        }
    });
}

#[test]
fn nonempty_fee_and_resource_wire_rows_keep_exact_literal_payloads() {
    let pages = FinancialOperationPagesV1::capture(&nested_fixture(), 7).unwrap();
    python(|py| {
        for (section, index, operation_row, currency, count) in [
            ("fees", 0, 0, 0, 7),
            ("fees", 1, 2, 2, -3),
            ("resources", 0, 2, 2, 23),
            ("resources", 1, 2, 2, 17),
        ] {
            let page = pages.page(py, section, index, 1, 14).unwrap();
            let row = page.get_item("rows").unwrap().unwrap().get_item(0).unwrap();
            assert_eq!(row.len().unwrap(), 5);
            assert_eq!(
                row.get_item("operation_row")
                    .unwrap()
                    .extract::<usize>()
                    .unwrap(),
                operation_row
            );
            assert_eq!(
                row.get_item("ordinal").unwrap().extract::<usize>().unwrap(),
                0
            );
            assert_eq!(
                row.get_item("currency").unwrap().extract::<u64>().unwrap(),
                currency
            );
            assert_eq!(
                row.get_item("count").unwrap().extract::<i64>().unwrap(),
                count
            );
            if section == "fees" {
                let source_id = row.get_item("source_id").unwrap();
                assert!(source_id.is_instance_of::<PyInt>());
                assert_eq!(
                    source_id.extract::<u64>().unwrap(),
                    if index == 0 { 1 } else { u64::MAX }
                );
            } else {
                assert_eq!(
                    row.get_item("role").unwrap().extract::<String>().unwrap(),
                    if index == 0 {
                        "required_remainder"
                    } else {
                        "reserve_remaining"
                    }
                );
            }
        }
    });
}

#[test]
fn mixed_capture_and_nonempty_page_cell_budgets_have_exact_boundaries() {
    let source = nested_fixture();
    assert_eq!(counts(&source, 7).unwrap(), [3, 2, 2]);
    assert_eq!(
        FinancialOperationPagesV1::capture(&source, 6),
        Err(FinancialErrorV1::Capacity)
    );
    let pages = FinancialOperationPagesV1::capture(&source, 7).unwrap();
    python(|py| {
        for section in ["operations", "fees", "resources"] {
            let exact = 9 + pages.section(section).unwrap()[0].len();
            assert!(pages.page(py, section, 0, 1, exact).is_ok());
            assert!(pages.page(py, section, 0, 1, exact - 1).is_err());
        }
    });
}
