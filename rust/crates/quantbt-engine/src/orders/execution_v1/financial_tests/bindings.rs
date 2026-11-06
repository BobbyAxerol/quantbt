use super::support::*;
use super::*;

#[test]
fn spot_quantity_conversion_must_be_exact_not_currency_rounded() {
    let mut plan = plan();
    let binding = binding();
    plan.currencies[BASE.0 as usize].quantum = quantum("0.03");
    assert!(matches!(
        validate_binding(&binding, &plan),
        Err(FinancialErrorV1::NumericContract("OFF_GRID", _))
    ));
}

#[test]
fn inverse_unsupported_domains_and_mismatched_contract_quantum_are_explicit_errors() {
    let mut plan = plan();
    let mut binding = binding();
    binding.kind = OrderInstrumentKindV1::Position {
        instrument: InstrumentId(0),
    };
    plan.instruments.push(FinancialInstrumentV1 {
        settlement: QUOTE,
        quantity_quantum: binding.quantity_quantum,
        multiplier: decimal("10"),
        product: FinancialProductV1::Inverse,
        price_domain: PriceDomain::Positive,
    });
    assert_eq!(
        validate_binding(&binding, &plan),
        Err(FinancialErrorV1::InvalidInput(
            "inverse order arithmetic unsupported in modeled profile"
        ))
    );
    plan.instruments[0].product = FinancialProductV1::Linear;
    plan.instruments[0].price_domain = PriceDomain::Nonnegative;
    validate_binding(&binding, &plan).unwrap();
    for domain in [PriceDomain::Signed, PriceDomain::Bounded] {
        plan.instruments[0].price_domain = domain;
        assert!(validate_binding(&binding, &plan).is_err());
    }
    plan.instruments[0].price_domain = PriceDomain::Positive;
    plan.instruments[0].quantity_quantum = quantum("1");
    assert_eq!(
        validate_binding(&binding, &plan),
        Err(FinancialErrorV1::InvalidInput(
            "order/instrument quantity quantum mismatch"
        ))
    );
}

#[test]
fn nonnegative_premium_definition_accepts_positive_fill_but_rejects_zero() {
    let mut plan = plan();
    let mut binding = binding();
    binding.kind = OrderInstrumentKindV1::Position {
        instrument: InstrumentId(0),
    };
    plan.instruments.push(FinancialInstrumentV1 {
        settlement: QUOTE,
        quantity_quantum: binding.quantity_quantum,
        multiplier: decimal("10"),
        product: FinancialProductV1::Premium,
        price_domain: PriceDomain::Nonnegative,
    });
    validate_binding(&binding, &plan).unwrap();
    let math = fill_math(&binding, OrderLiquidityRoleV1::Taker, 1, &plan).unwrap();
    assert_eq!(math.amounts(1, decimal("2")).unwrap().notional_count, 20);
    let positive = fill_operation(
        &binding,
        OrderLiquidityRoleV1::Taker,
        &plan,
        ACCOUNT,
        1,
        200,
        80,
        10,
    )
    .unwrap();
    let mut account = account(&plan, &[(QUOTE, 20)]);
    account
        .apply(
            &[positive],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(available(&account, QUOTE), 0);
    assert_eq!(
        account.state().positions[&(ACCOUNT, InstrumentId(0))].lots,
        1
    );
    assert_eq!(
        fill_operation(
            &binding,
            OrderLiquidityRoleV1::Taker,
            &plan,
            ACCOUNT,
            1,
            0,
            81,
            11,
        ),
        Err(FinancialErrorV1::InvalidInput(
            "positive fill quantity/price required"
        ))
    );
    assert!(matches!(
        math.amounts(1, decimal("0")),
        Err(FinancialErrorV1::InvalidInput(_))
    ));
}

#[test]
fn both_roles_and_compiled_currency_ids_are_validated() {
    let plan = plan();
    let mut binding = binding();
    binding
        .maker_fees
        .push(fee(CurrencyId(3), OrderFeeBasisV1::BaseQuantity, "0.01"));
    for invalid_currency in [3, 65_537, u32::MAX] {
        binding.maker_fees[0].currency = invalid_currency;
        assert_eq!(
            fill_math(&binding, OrderLiquidityRoleV1::Taker, 1, &plan),
            Err(FinancialErrorV1::UnknownCurrency)
        );
    }
    binding.maker_fees.clear();
    binding.kind = OrderInstrumentKindV1::Spot {
        base: BASE,
        quote: CurrencyId(3),
    };
    assert_eq!(
        validate_binding(&binding, &plan),
        Err(FinancialErrorV1::UnknownCurrency)
    );
    binding.kind = OrderInstrumentKindV1::Position {
        instrument: InstrumentId(0),
    };
    assert_eq!(
        validate_binding(&binding, &plan),
        Err(FinancialErrorV1::UnknownInstrument)
    );
}

#[test]
fn fill_math_requires_an_explicit_buy_or_sell_side() {
    let plan = plan();
    let binding = binding();
    for side in [i8::MIN, -2, 0, 2, i8::MAX] {
        assert_eq!(
            fill_math(&binding, OrderLiquidityRoleV1::Taker, side, &plan),
            Err(FinancialErrorV1::InvalidInput(
                "order side must be -1 or +1"
            ))
        );
    }
}

#[test]
fn zero_negative_price_and_signed_count_overflow_do_not_construct_fills() {
    let plan = plan();
    let binding = binding();
    for (lots, ticks) in [
        (0, 1000),
        (1, 0),
        (1, -1),
        (i64::MIN, 1000),
        (i64::MAX, 1000),
    ] {
        assert!(
            fill_operation(
                &binding,
                OrderLiquidityRoleV1::Taker,
                &plan,
                ACCOUNT,
                lots,
                ticks,
                1,
                0,
            )
            .is_err()
        );
    }
    assert_eq!(
        fill_operation(
            &binding,
            OrderLiquidityRoleV1::Taker,
            &plan,
            AccountId(99),
            1,
            1000,
            1,
            0,
        ),
        Err(FinancialErrorV1::UnknownAccount)
    );
}
