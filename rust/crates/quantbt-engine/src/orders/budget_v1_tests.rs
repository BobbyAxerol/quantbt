use super::*;

#[test]
fn principal_reservation_bounds_all_small_valid_partitions_for_each_rounding_policy() {
    for rounding in [
        RoundingMode::HalfEven,
        RoundingMode::Floor,
        RoundingMode::Ceiling,
        RoundingMode::TowardZero,
        RoundingMode::Exact,
    ] {
        for price in [decimal("1.5"), decimal("2.5")] {
            let mut m = math(0, OrderFeeBasisV1::QuoteNotional, "0");
            m.quantity_quantum = DecimalQuantumV1::new(decimal("1")).unwrap();
            m.quote = currency("1");
            m.quote.rounding = rounding;
            m.currencies[0] = m.quote.clone();
            m.fees.clear();
            m.quote_principal_sign = -1;
            let step = m.exact_lot_multiple(price).unwrap();
            for total in 1..=12 {
                let bound = m
                    .split_quote_principal_debit_bound(total * step, price)
                    .unwrap();
                let mut worst = vec![0; total as usize + 1];
                for n in 1..=total {
                    worst[n as usize] = (1..=n)
                        .map(|blocks| {
                            worst[(n - blocks) as usize]
                                + m.amounts(blocks * step, price).unwrap().notional_count
                        })
                        .max()
                        .unwrap();
                }
                assert!(
                    bound >= worst[total as usize],
                    "{rounding:?}/{price:?}/{total}"
                );
            }
            for sign in [0, 1] {
                m.quote_principal_sign = sign;
                assert_eq!(m.split_quote_principal_debit_bound(step, price).unwrap(), 0);
            }
        }
    }
}

fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}
fn currency(step: &str) -> NativeCurrencySpecV1 {
    NativeCurrencySpecV1 {
        quantum: DecimalQuantumV1::new(decimal(step)).unwrap(),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    }
}
fn math(fee_currency: u32, basis: OrderFeeBasisV1, rate: &str) -> OrderFillMathV1 {
    OrderFillMathV1 {
        inverse_notional: false,
        quantity_quantum: DecimalQuantumV1::new(decimal("0.01")).unwrap(),
        multiplier: decimal("1"),
        quote_currency: 0,
        quote: currency("0.01"),
        quote_principal_sign: 0,
        currencies: vec![currency("0.01"), currency("0.01"), currency("0.001")],
        fees: vec![OrderFeeRuleV1 {
            currency: fee_currency,
            basis,
            rate: decimal(rate),
            minimum_count: 0,
        }],
    }
}
fn budget(mode: OrderQuoteBudgetModeV1) -> OrderQuoteBudgetV1 {
    OrderQuoteBudgetV1 {
        target_count: 10000,
        spent_notional_count: 0,
        spent_quote_fee_debit_count: 0,
        mode,
    }
}

#[test]
fn split_reservation_bounds_all_small_partitions_without_changing_actual_fee_rounding() {
    for basis in [
        OrderFeeBasisV1::QuoteNotional,
        OrderFeeBasisV1::BaseQuantity,
        OrderFeeBasisV1::NativePerLot,
    ] {
        for rate in ["0", "0.002", "0.01", "0.4", "-0.002"] {
            let mut m = math(0, basis, rate);
            for minimum in [0, 1, 3] {
                m.fees[0].minimum_count = minimum;
                for total in 1..=20 {
                    let bound = m.split_fee_debit_bounds(total, decimal("100")).unwrap()[0].1;
                    let mut worst = vec![0; total as usize + 1];
                    for n in 1..=total {
                        worst[n as usize] = (1..=n)
                            .map(|fill| {
                                worst[(n - fill) as usize]
                                    + m.amounts(fill, decimal("100")).unwrap().fees[0].1.max(0)
                            })
                            .max()
                            .unwrap();
                    }
                    assert!(
                        bound >= worst[total as usize],
                        "{basis:?}/{rate}/{minimum}/{total}"
                    );
                }
            }
        }
    }
}

#[test]
fn trade_notional_is_not_fee_inclusive() {
    let m = math(0, OrderFeeBasisV1::QuoteNotional, "0.01");
    let lots = m
        .affordable_lots(
            budget(OrderQuoteBudgetModeV1::TradeNotional),
            100000,
            decimal("10"),
        )
        .unwrap();
    assert_eq!(lots, 1000);
    let f = m.amounts(lots, decimal("10")).unwrap();
    assert_eq!((f.notional_count, f.quote_fee_debit_count), (10000, 100));
    let lots = m
        .affordable_lots(
            budget(OrderQuoteBudgetModeV1::FeeInclusive),
            100000,
            decimal("10"),
        )
        .unwrap();
    assert_eq!(lots, 990);
    let f = m.amounts(lots, decimal("10")).unwrap();
    assert_eq!((f.notional_count, f.quote_fee_debit_count), (9900, 99));
    let mut b = budget(OrderQuoteBudgetModeV1::FeeInclusive);
    b.commit(&f).unwrap();
    assert_eq!(b.remaining().unwrap(), 1);
    assert_eq!(m.affordable_lots(b, 1000, decimal("10")).unwrap(), 0);
}

#[test]
fn output_and_third_currency_fees_are_native_amounts_not_quote_spend() {
    let output = math(1, OrderFeeBasisV1::BaseQuantity, "0.01");
    let f = output.amounts(1000, decimal("10")).unwrap();
    assert_eq!(f.fees, vec![(1, 10)]);
    assert_eq!(f.quote_fee_debit_count, 0);
    assert_eq!(1000 - f.fees[0].1, 990);
    let third = math(2, OrderFeeBasisV1::NativePerLot, "0.001");
    let f = third.amounts(1000, decimal("10")).unwrap();
    assert_eq!(f.fees, vec![(2, 1000)]);
    assert_eq!(f.quote_fee_debit_count, 0);
}

#[test]
fn contract_multiplier_and_per_fill_minimum_are_applied_once() {
    let mut m = math(0, OrderFeeBasisV1::QuoteNotional, "0.001");
    m.multiplier = decimal("10");
    m.fees[0].minimum_count = 50;
    let one = m.amounts(1, decimal("100")).unwrap();
    assert_eq!((one.notional_count, one.quote_fee_debit_count), (1000, 50));
    let two = m.amounts(2, decimal("100")).unwrap();
    assert_eq!((two.notional_count, two.quote_fee_debit_count), (2000, 50));
    assert_eq!(2 * one.quote_fee_debit_count, 100);
}

#[test]
fn signed_rebate_posts_but_does_not_finance_extra_size() {
    let m = math(0, OrderFeeBasisV1::QuoteNotional, "-0.01");
    let lots = m
        .affordable_lots(
            budget(OrderQuoteBudgetModeV1::FeeInclusive),
            i64::MAX,
            decimal("10"),
        )
        .unwrap();
    assert_eq!(lots, 1000);
    let f = m.amounts(lots, decimal("10")).unwrap();
    assert_eq!(f.fees, vec![(0, -100)]);
    assert_eq!(f.quote_fee_debit_count, 0);
}

#[test]
fn budget_commit_failure_is_atomic() {
    let m = math(0, OrderFeeBasisV1::QuoteNotional, "0.01");
    let mut b = budget(OrderQuoteBudgetModeV1::FeeInclusive);
    let before = b;
    assert!(b.commit(&m.amounts(1000, decimal("10")).unwrap()).is_err());
    assert_eq!(b, before);
}

#[test]
fn bounded_binary_search_matches_exhaustive_integer_oracle() {
    let mut m = math(0, OrderFeeBasisV1::QuoteNotional, "0.017");
    m.fees[0].minimum_count = 3;
    for total in 0..400 {
        let mut b = budget(OrderQuoteBudgetModeV1::FeeInclusive);
        b.target_count = total;
        let expected = (1..=100)
            .rfind(|lots| {
                m.amounts(*lots, decimal("0.37"))
                    .is_ok_and(|fill| b.consumed_by(&fill).unwrap() <= total)
            })
            .unwrap_or(0);
        assert_eq!(
            m.affordable_lots(b, 100, decimal("0.37")).unwrap(),
            expected
        );
    }
}

#[test]
fn invalid_bindings_and_negative_budget_fail() {
    let mut m = math(0, OrderFeeBasisV1::QuoteNotional, "0.01");
    m.quote_currency = 3;
    assert!(m.amounts(1, decimal("10")).is_err());
    let mut b = budget(OrderQuoteBudgetModeV1::FeeInclusive);
    b.spent_notional_count = -1;
    assert!(b.remaining().is_err());
    assert!(m.affordable_lots(b, 0, decimal("10")).is_err());
}

#[test]
fn exact_cash_policy_searches_the_valid_lot_lattice() {
    let mut m = math(0, OrderFeeBasisV1::QuoteNotional, "0");
    m.quote.rounding = RoundingMode::Exact;
    m.currencies[0].rounding = RoundingMode::Exact;
    m.quantity_quantum = DecimalQuantumV1::new(decimal("1")).unwrap();
    assert_eq!(m.exact_lot_multiple(decimal("0.015")).unwrap(), 2);
    let b = OrderQuoteBudgetV1 {
        target_count: 3,
        spent_notional_count: 0,
        spent_quote_fee_debit_count: 0,
        mode: OrderQuoteBudgetModeV1::TradeNotional,
    };
    assert_eq!(m.affordable_lots(b, 5, decimal("0.015")).unwrap(), 2);
    assert_eq!(m.amounts(2, decimal("0.015")).unwrap().notional_count, 3);
    assert!(m.amounts(1, decimal("0.015")).is_err());
}

#[test]
fn directed_cash_rounding_respects_the_actual_signed_principal() {
    let mut m = math(0, OrderFeeBasisV1::QuoteNotional, "0");
    m.quantity_quantum = DecimalQuantumV1::new(decimal("1")).unwrap();
    m.quote.rounding = RoundingMode::Floor;
    m.currencies[0].rounding = RoundingMode::Floor;
    m.quote_principal_sign = -1;
    assert_eq!(m.amounts(1, decimal("0.015")).unwrap().notional_count, 2);
    m.quote_principal_sign = 1;
    assert_eq!(m.amounts(1, decimal("0.015")).unwrap().notional_count, 1);
}
