use super::*;
use quantbt_domain::{
    ids::CurrencyId,
    quantity_contract::{DecimalQuantumV1, PriceDomain},
};

fn decimal(text: &str) -> ExactDecimalV1 {
    text.parse().unwrap()
}

/// Cash counts after the given (lots, price) fills on one instrument.
fn cash(product: FinancialProductV1, unit: (&str, &str, &str), fills: &[(i64, &str)]) -> i64 {
    let quantum = |text| DecimalQuantumV1::new(decimal(text)).unwrap();
    let definition = FinancialInstrumentV1 {
        settlement: CurrencyId(0),
        quantity_quantum: quantum(unit.0),
        multiplier: decimal(unit.1),
        product,
        price_domain: PriceDomain::Positive,
    };
    let currency = NativeCurrencySpecV1 {
        quantum: quantum(unit.2),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    let (mut held, mut basis, mut total) = (0i64, None::<CostBasisV1>, 0);
    for &(lots, price) in fills {
        if let Some(basis) = basis.as_ref().filter(|_| held.signum() != lots.signum()) {
            let closed = lots.abs().min(held.abs()) * held.signum();
            let exit = Fraction::decimal(decimal(price));
            total += basis
                .realized_count(&definition, &currency, currency.rounding, closed, &exit)
                .unwrap();
        }
        basis =
            CostBasisV1::after_fill(basis.as_ref(), product, held, lots, decimal(price)).unwrap();
        held += lots;
    }
    total
}

#[test]
fn averaged_halves_go_to_even_on_both_sides() {
    use FinancialProductV1::Linear;
    let one = ("1", "1", "1");
    // 559/6 and 557/6: closing three lots leaves exactly a half count.
    for (last, exit, even) in [("94", "97", 12), ("92", "97", 12)] {
        let prices = [("93", 5), (last, 1)];
        for side in [1, -1] {
            let mut fills: Vec<_> = prices.iter().map(|&(p, n)| (side * n, p)).collect();
            fills.push((-3 * side, exit));
            let exact = if last == "94" { 23 } else { 25 }; // halves
            assert_eq!(exact / 2 + exact / 2 % 2, even);
            assert_eq!(cash(Linear, one, &fills), side * even);
        }
    }
}

#[test]
fn a_difference_of_one_last_decimal_is_not_a_half() {
    use FinancialProductV1::Linear;
    let one = ("1", "1", "1");
    let half = [(1, "1000000000000"), (-1, "1000000000000.5")];
    let above = [
        (1, "1000000000000"),
        (-1, "1000000000000.500000000000000001"),
    ];
    let below = [
        (1, "1000000000000"),
        (-1, "1000000000000.499999999999999999"),
    ];
    assert_eq!(
        [half, above, below].map(|f| cash(Linear, one, &f)),
        [0, 1, 0]
    );
    // Two-decimal prices and a lot of 0.3 at a quantum of one cent.
    assert_eq!(
        cash(
            Linear,
            ("0.3", "1", "0.01"),
            &[(1, "93.62"), (-1, "101.27")]
        ),
        230
    );
}

#[test]
fn inverse_halves_use_the_harmonic_average() {
    use FinancialProductV1::Inverse;
    // 3 lots at 1/2 and 1 lot at 1/4: reciprocal 7/16. Exit at 16: 3/8 a lot.
    let fills = [(3, "2"), (1, "4"), (-4, "16")];
    assert_eq!(cash(Inverse, ("1", "1", "1"), &fills), 2); // 1.5 -> 2
    let fills = [(-3, "2"), (-1, "4"), (4, "16")];
    assert_eq!(cash(Inverse, ("1", "1", "1"), &fills), -2);
}

#[test]
fn every_mode_rounds_the_exact_value_once() {
    use RoundingMode::*;
    let at = |text| Fraction::decimal(decimal(text));
    for (text, floor, ceiling, zero, even) in [
        ("2.5", 2, 3, 2, 2),
        ("3.5", 3, 4, 3, 4),
        ("-2.5", -3, -2, -2, -2),
        ("-0.000000000000000001", -1, 0, 0, 0),
        ("2.500000000000000001", 2, 3, 2, 3),
        ("7", 7, 7, 7, 7),
    ] {
        let value = at(text);
        assert_eq!(
            [Floor, Ceiling, TowardZero, HalfEven].map(|mode| value.count(mode).unwrap()),
            [floor, ceiling, zero, even]
        );
    }
    assert!(at("2.5").count(Exact).is_err());
    assert_eq!(
        at("9007199254740991").count(Exact),
        Ok(9_007_199_254_740_991)
    );
    assert_eq!(
        at("9007199254740992").count(HalfEven),
        Err(FinancialErrorV1::Overflow)
    );
}

#[test]
fn an_opening_average_is_the_decimal_it_was_written_as() {
    for (value, text) in [
        (100.1, "100.1"),
        (1e-7, "0.0000001"),
        (1e15, "1000000000000000"),
    ] {
        let difference =
            (Fraction::written(value).unwrap()).minus(&Fraction::decimal(decimal(text)));
        assert!(difference.top.is_zero());
    }
}

#[test]
fn long_quotients_match_repeated_subtraction() {
    // Limb borders, a many-limb denominator and quotients next to the limit.
    let big = Natural::new(u128::MAX).times(&Natural::new(u128::MAX - 12_345));
    for quotient in [1u64, 2, 3, 1 << 32, MAX_COUNT - 1, MAX_COUNT] {
        for rest in [Natural::new(0), Natural::new(1), big.less(&Natural::new(1))] {
            let value = big.times(&Natural::new(quotient.into())).plus(&rest);
            assert_eq!(value.quotient(&big), Some((quotient, rest)));
        }
    }
    let above = big.times(&Natural::new(u128::from(MAX_COUNT) + 1));
    assert_eq!(above.quotient(&big), None);
}

mod book {
    use super::*;
    use crate::account::native_currency::{
        BalanceKeyV1, FinancialCorrectionLineageV1, FinancialStateV1, ResourceAmountV1,
    };
    use crate::checkpoint_codec::{decode, encode};
    use quantbt_domain::ids::{AccountId, InstrumentId};
    use std::sync::Arc;

    const KEY: PositionKeyV1 = (AccountId(0), InstrumentId(0));

    fn owner() -> FinancialAccountV1 {
        owner_of(1)
    }

    fn owner_of(instruments: usize) -> FinancialAccountV1 {
        let unit = DecimalQuantumV1::new(decimal("1")).unwrap();
        let plan = FinancialPlanV1 {
            accounts: vec![KEY.0],
            currencies: vec![NativeCurrencySpecV1 {
                quantum: unit,
                rounding: RoundingMode::HalfEven,
                principal_limit: 0,
            }],
            instruments: vec![
                FinancialInstrumentV1 {
                    settlement: CurrencyId(0),
                    quantity_quantum: unit,
                    multiplier: decimal("1"),
                    product: FinancialProductV1::Linear,
                    price_domain: PriceDomain::Positive,
                };
                instruments
            ],
            maximum_operations: 64,
        };
        let cash = NativeBalanceV1 {
            available: 1_000,
            ..Default::default()
        };
        let opening = FinancialStateV1 {
            balances: BTreeMap::from([((KEY.0, CurrencyId(0)), cash)]),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        };
        FinancialAccountV1::new(Arc::new(plan), opening, FinancialRetentionV1::Audit).unwrap()
    }

    fn fill(id: u64, lots: i64, price: &str) -> FinancialOperationV1 {
        FinancialOperationV1 {
            operation_id: id,
            source_event_id: id,
            causation_id: None,
            correlation_id: id,
            economic_at: id as i64,
            available_at: id as i64,
            definition_revision: 1,
            revision: 0,
            kind: FinancialOperationKindV1::PositionFill {
                account: KEY.0,
                instrument: KEY.1,
                lots,
                price: decimal(price),
            },
            fees: vec![],
            reservation: None,
        }
    }

    fn correct(
        target: &FinancialOperationV1,
        id: u64,
        lots: i64,
        price: &str,
    ) -> FinancialOperationV1 {
        let mut replacement = fill(target.operation_id, lots, price);
        replacement.revision = 1;
        replacement.available_at = id as i64;
        FinancialOperationV1 {
            source_event_id: target.source_event_id,
            economic_at: target.economic_at,
            revision: 1,
            kind: FinancialOperationKindV1::Correction {
                target: target.operation_id,
                replacement: Box::new(replacement),
            },
            ..fill(id, 0, price)
        }
    }

    fn apply(account: &mut FinancialAccountV1, operation: FinancialOperationV1) {
        account
            .apply(
                &[operation],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
    }

    fn restored(account: &FinancialAccountV1) -> FinancialAccountV1 {
        let cold: FinancialAccountV1 = decode(&encode(account).unwrap()).unwrap();
        assert!(cold.bases.is_empty());
        cold.fork_checkpoint().unwrap()
    }

    fn realized(account: &FinancialAccountV1) -> i64 {
        account.state().positions[&KEY].realized_native_count
    }

    #[test]
    fn a_restored_book_rounds_like_the_uninterrupted_one() {
        // 559/6: three lots at 97 are 23/2, twice.
        let fills = [
            fill(1, 5, "93"),
            fill(2, 1, "94"),
            fill(3, -3, "97"),
            fill(4, -5, "97"),
        ];
        for cut in 0..=fills.len() {
            let mut account = owner();
            for (index, operation) in fills.iter().enumerate() {
                if index == cut {
                    account = restored(&account);
                }
                apply(&mut account, operation.clone());
            }
            assert_eq!(
                (account.state().positions[&KEY].lots, realized(&account)),
                (-2, 24)
            );
        }
    }

    #[test]
    fn a_corrected_fill_replaces_its_share_of_the_average() {
        for cold in [false, true] {
            let mut account = owner();
            let entry = fill(2, 1, "99");
            apply(&mut account, fill(1, 5, "93"));
            apply(&mut account, entry.clone());
            apply(&mut account, correct(&entry, 3, 1, "94"));
            if cold {
                account = restored(&account);
            }
            apply(&mut account, fill(4, -3, "97"));
            assert_eq!(realized(&account), 12);
            // The fill is a bust in the end: 5 lots at 93, three closed at 97.
            let mut bust = correct(&entry, 5, 0, "94");
            bust.revision = 2;
            let FinancialOperationKindV1::Correction { replacement, .. } = &mut bust.kind else {
                unreachable!()
            };
            replacement.revision = 2;
            apply(&mut account, bust);
            assert_eq!(realized(&account), 12);
            apply(&mut account, fill(6, -2, "97"));
            assert_eq!(realized(&account), 20);
        }
    }

    #[test]
    fn a_new_segment_needs_the_predecessor_history_for_the_exact_average() {
        let mut old = owner();
        apply(&mut old, fill(1, 5, "93"));
        apply(&mut old, fill(2, 1, "94"));
        let lineage = FinancialCorrectionLineageV1::capture(&old, None, 64).unwrap();
        let next = || {
            FinancialAccountV1::new(Arc::clone(&old.plan), old.state.clone(), old.retention)
                .unwrap()
        };
        let mut with = next();
        lineage.carry_bases(&mut with).unwrap();
        apply(&mut with, fill(3, -3, "97"));
        assert_eq!(realized(&with), 12);
        // A bare snapshot only states 93.16666666666667.
        let mut without = next();
        apply(&mut without, fill(3, -3, "97"));
        assert_eq!(realized(&without), 11);
    }

    enum Event {
        Fill(u64, i64, &'static str),
        Fix(u64, i64, &'static str),
        Settle(&'static str),
    }
    type Books = &'static [(i64, i64)];

    /// Expected values: P0/Claude/oracle_c5_crossing.py, sealed before this test.
    #[test]
    fn a_checkpoint_of_the_old_build_keeps_its_cash_until_a_correction() {
        use Event::*;
        let cases: &[(&str, i64, &[Event], Books, Books)] = &[
            (
                "low/close",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fill(4, -3, "97"),
                ],
                &[(3, 11), (0, 23)],
                &[(3, 12), (0, 24)],
            ),
            (
                "low/reverse",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fill(4, -5, "97"),
                ],
                &[(3, 11), (-2, 23)],
                &[(3, 12), (-2, 24)],
            ),
            (
                "low/add_then_close",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fill(4, 1, "95"),
                    Fill(5, -4, "97"),
                ],
                &[(3, 11), (4, 11), (0, 25)],
                &[(3, 12), (4, 12), (0, 26)],
            ),
            (
                "low/settle",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Settle("97"),
                ],
                &[(3, 11), (0, 23)],
                &[(3, 12), (0, 24)],
            ),
            (
                "low/same_value_correction",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fix(2, 1, "94"),
                ],
                &[(3, 11), (3, 12)],
                &[(3, 12), (3, 12)],
            ),
            (
                "low/price_correction_then_close",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fix(2, 1, "88"),
                    Fill(5, -3, "97"),
                ],
                &[(3, 11), (3, 14), (0, 28)],
                &[(3, 12), (3, 14), (0, 28)],
            ),
            (
                "low/correct_the_close",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fix(3, -2, "97"),
                    Fill(5, -4, "97"),
                ],
                &[(3, 11), (4, 8), (0, 23)],
                &[(3, 12), (4, 8), (0, 23)],
            ),
            (
                "low/bust_then_close",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fix(2, 0, "94"),
                    Fill(5, -2, "97"),
                ],
                &[(3, 11), (2, 12), (0, 20)],
                &[(3, 12), (2, 12), (0, 20)],
            ),
            (
                "low/correction_then_settle",
                11,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "94"),
                    Fill(3, -3, "97"),
                    Fix(1, 5, "92"),
                    Settle("98"),
                ],
                &[(3, 11), (3, 14), (0, 31)],
                &[(3, 12), (3, 14), (0, 31)],
            ),
            (
                "high/close",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fill(4, -3, "97"),
                ],
                &[(3, 13), (0, 25)],
                &[(3, 12), (0, 24)],
            ),
            (
                "high/reverse",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fill(4, -5, "97"),
                ],
                &[(3, 13), (-2, 25)],
                &[(3, 12), (-2, 24)],
            ),
            (
                "high/add_then_close",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fill(4, 1, "95"),
                    Fill(5, -4, "97"),
                ],
                &[(3, 13), (4, 13), (0, 27)],
                &[(3, 12), (4, 12), (0, 26)],
            ),
            (
                "high/settle",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Settle("97"),
                ],
                &[(3, 13), (0, 25)],
                &[(3, 12), (0, 24)],
            ),
            (
                "high/same_value_correction",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fix(2, 1, "92"),
                ],
                &[(3, 13), (3, 12)],
                &[(3, 12), (3, 12)],
            ),
            (
                "high/price_correction_then_close",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fix(2, 1, "88"),
                    Fill(5, -3, "97"),
                ],
                &[(3, 13), (3, 14), (0, 28)],
                &[(3, 12), (3, 14), (0, 28)],
            ),
            (
                "high/correct_the_close",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fix(3, -2, "97"),
                    Fill(5, -4, "97"),
                ],
                &[(3, 13), (4, 8), (0, 25)],
                &[(3, 12), (4, 8), (0, 25)],
            ),
            (
                "high/bust_then_close",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fix(2, 0, "92"),
                    Fill(5, -2, "97"),
                ],
                &[(3, 13), (2, 12), (0, 20)],
                &[(3, 12), (2, 12), (0, 20)],
            ),
            (
                "high/correction_then_settle",
                13,
                &[
                    Fill(1, 5, "93"),
                    Fill(2, 1, "92"),
                    Fill(3, -3, "97"),
                    Fix(1, 5, "92"),
                    Settle("98"),
                ],
                &[(3, 13), (3, 15), (0, 33)],
                &[(3, 12), (3, 15), (0, 33)],
            ),
        ];
        let cash = (KEY.0, CurrencyId(0));
        for &(name, legacy, events, old, fresh) in cases {
            for (is_old, expected) in [(true, old), (false, fresh)] {
                let mut account = owner();
                let mut fills = BTreeMap::new();
                let mut seen = Vec::new();
                for (index, event) in events.iter().enumerate() {
                    let id = index as u64 + 1;
                    let operation = match *event {
                        Fill(target, lots, price) => {
                            fills.insert(target, fill(target, lots, price));
                            fill(target, lots, price)
                        }
                        Fix(target, lots, price) => correct(&fills[&target], id, lots, price),
                        Settle(price) => {
                            let basis = account.cost_basis(KEY).unwrap().unwrap();
                            let count = basis.realized_count(
                                &account.plan.instruments[0],
                                &account.plan.currencies[0],
                                RoundingMode::HalfEven,
                                account.state().positions[&KEY].lots,
                                &Fraction::decimal(decimal(price)),
                            );
                            let mut operation = fill(id, 0, price);
                            operation.kind = FinancialOperationKindV1::PositionSettlement {
                                account: KEY.0,
                                instrument: KEY.1,
                                price: decimal(price),
                                payout: ResourceAmountV1 {
                                    currency: cash.1,
                                    count: count.unwrap(),
                                },
                                close: true,
                                pending: false,
                            };
                            operation
                        }
                    };
                    apply(&mut account, operation);
                    if index == 2 {
                        if is_old {
                            // What the binary64 build stored for this close.
                            let drift = legacy - realized(&account);
                            let row = account.state.positions.get_mut(&KEY).unwrap();
                            row.realized_native_count += drift;
                            account.state.balances.get_mut(&cash).unwrap().available += drift;
                        }
                        account = restored(&account);
                    }
                    if index >= 2 {
                        let state = account.state();
                        assert_eq!(
                            state.balances[&cash].available,
                            1_000 + realized(&account),
                            "{name}"
                        );
                        seen.push((state.positions[&KEY].lots, realized(&account)));
                    }
                }
                assert_eq!(seen, expected, "{name}, old checkpoint {is_old}");
            }
        }
    }

    /// Expected values: P0/Claude/oracle_c5_other_instrument.py. The restatement
    /// covers the account, so it also settles the old half unit of instrument 0.
    #[test]
    fn a_correction_elsewhere_settles_the_old_rounding_once() {
        const OTHER: PositionKeyV1 = (AccountId(0), InstrumentId(1));
        const CASH: BalanceKeyV1 = (AccountId(0), CurrencyId(0));
        let other = |mut operation: FinancialOperationV1| {
            let moved = match &mut operation.kind {
                FinancialOperationKindV1::Correction { replacement, .. } => &mut replacement.kind,
                kind => kind,
            };
            let FinancialOperationKindV1::PositionFill { instrument, .. } = moved else {
                unreachable!()
            };
            *instrument = OTHER.1;
            operation
        };
        let gains = |account: &FinancialAccountV1| {
            [KEY, OTHER].map(|key| account.state().positions[&key].realized_native_count)
        };
        let cash = |account: &FinancialAccountV1| account.state().balances[&CASH].available;
        for (second, legacy, before, after, delta, last, last_cash) in [
            ("94", 11, [11, 10], [12, 12], 3, [24, 24], 1048),
            ("92", 13, [13, 10], [12, 12], 1, [24, 24], 1048),
            ("94", 12, [12, 10], [12, 12], 2, [24, 24], 1048),
        ] {
            for segments in 0..3 {
                let mut account = owner_of(2);
                let wrong = other(fill(5, -1, "110"));
                for operation in [
                    fill(1, 5, "93"),
                    fill(2, 1, second),
                    fill(3, -3, "97"),
                    other(fill(4, 2, "100")),
                    wrong.clone(),
                ] {
                    apply(&mut account, operation);
                }
                // What the binary64 build stored for the close of instrument 0.
                let drift = legacy - realized(&account);
                (account.state.positions.get_mut(&KEY).unwrap()).realized_native_count += drift;
                account.state.balances.get_mut(&CASH).unwrap().available += drift;
                account = restored(&account);
                assert_eq!(gains(&account), before);
                let opened = cash(&account);

                let mut lineage: Option<FinancialCorrectionLineageV1> = None;
                for _ in 0..segments {
                    lineage = FinancialCorrectionLineageV1::capture(&account, lineage.as_ref(), 64);
                    let mut next = FinancialAccountV1::new(
                        Arc::clone(&account.plan),
                        account.state.clone(),
                        account.retention,
                    )
                    .unwrap();
                    (lineage.as_ref().unwrap().carry_bases(&mut next)).unwrap();
                    account = next;
                }
                let observed = account.position_postings().len();
                let operation = other(correct(&wrong, 6, -1, "112"));
                if let Some(lineage) = &lineage {
                    let view = lineage.correction_account(&account).unwrap();
                    let preview = view
                        .preview_batch(
                            &[operation],
                            FinancialAdmissionV1::RecordedFact,
                            FinancialFaultV1::None,
                        )
                        .unwrap();
                    let local = lineage.local_preview(&account, &view, preview).unwrap();
                    account.commit(local, FinancialFaultV1::None).unwrap();
                } else {
                    apply(&mut account, operation);
                }
                let name = (second, legacy, segments);
                assert_eq!(gains(&account), after, "{name:?}");
                assert_eq!(cash(&account) - opened, delta, "{name:?}");

                // The audit states both moves under the correction, once each.
                let rows: BTreeMap<_, _> = (account.position_postings()[observed..].iter())
                    .map(|row| {
                        assert_eq!(row.operation_id, 6);
                        let (from, to) = (row.before, row.after);
                        assert_eq!(from.lots, to.lots);
                        assert_eq!(from.average_entry.to_bits(), to.average_entry.to_bits());
                        let counts = (from.realized_native_count, to.realized_native_count);
                        (row.key, counts)
                    })
                    .collect();
                let expected: BTreeMap<_, _> = [(KEY, 0), (OTHER, 1)]
                    .into_iter()
                    .filter(|&(_, i)| before[i] != after[i])
                    .map(|(key, i)| (key, (before[i], after[i])))
                    .collect();
                assert_eq!(rows, expected, "{name:?}");
                assert_eq!(account.position_postings().len() - observed, rows.len());
                let posted: i64 = (account.postings().iter())
                    .filter(|row| row.operation_id == 6)
                    .map(|row| row.after_count - row.before_count)
                    .sum();
                assert_eq!(posted, delta, "{name:?}");

                apply(&mut account, fill(7, -3, "97"));
                apply(&mut account, other(fill(8, -1, "112")));
                assert_eq!(gains(&account), last, "{name:?}");
                assert_eq!(cash(&account), last_cash, "{name:?}");
            }
        }
    }
}

#[test]
fn linear_close_gain_uses_exact_basis_and_direction() {
    let basis = CostBasisV1(Fraction::decimal(decimal("100.1")));
    for side in [-1, 1] {
        assert!(!basis.improves_at(decimal("100.1"), side));
        assert_eq!(
            basis.improves_at(decimal("100.100000000000001"), side),
            side < 0
        );
        assert_eq!(
            basis.improves_at(decimal("100.099999999999999"), side),
            side > 0
        );
    }
}
