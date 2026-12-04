use super::support::*;
use super::*;

#[test]
fn notional_100_posts_101_quote_with_one_percent_quote_fee() {
    let plan = plan();
    let mut binding = binding();
    binding
        .taker_fees
        .push(fee(QUOTE, OrderFeeBasisV1::QuoteNotional, "0.01"));
    let math = fill_math(&binding, OrderLiquidityRoleV1::Taker, 1, &plan).unwrap();
    let amounts = math.amounts(1000, decimal("10")).unwrap();
    assert_eq!(amounts.notional_count, 10_000);
    assert_eq!(amounts.fees, vec![(u32::from(QUOTE.0), 100)]);
    let op = operation(&binding, &plan, 1000, OrderLiquidityRoleV1::Taker);
    assert_eq!(
        op.kind,
        FinancialOperationKindV1::SpotFill {
            account: ACCOUNT,
            base: BASE,
            quote: QUOTE,
            base_count: 10_000,
            price: decimal("10"),
        }
    );
    assert_eq!(
        (op.operation_id, op.definition_revision, op.economic_at),
        (80, 9, 10)
    );
    assert_eq!(
        (op.source_event_id, op.correlation_id, op.available_at),
        (80, 80, 10)
    );
    assert_eq!(op.reservation, None);
    let mut account = account(&plan, &[(QUOTE, 10_100)]);
    let before = account.state().clone();
    let preview = account
        .preview_batch(
            std::slice::from_ref(&op),
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(account.state(), &before);
    account.commit(preview, FinancialFaultV1::None).unwrap();
    assert_eq!(
        (available(&account, BASE), available(&account, QUOTE)),
        (10_000, 0)
    );
    let duplicate = account
        .apply(
            &[op],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(duplicate.applied_operations, 0);
    assert_eq!(available(&account, BASE), 10_000);
}

#[test]
fn base_fee_leaves_9_90_actual_output_not_10() {
    let plan = plan();
    let mut binding = binding();
    binding
        .taker_fees
        .push(fee(BASE, OrderFeeBasisV1::BaseQuantity, "0.01"));
    let op = operation(&binding, &plan, 1000, OrderLiquidityRoleV1::Taker);
    assert_eq!(
        op.fees,
        vec![FinancialFeeV1 {
            currency: BASE,
            count: 100,
            source_id: 0
        }]
    );
    let mut account = account(&plan, &[(QUOTE, 10_000)]);
    account
        .apply(
            &[op],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        (available(&account, BASE), available(&account, QUOTE)),
        (9900, 0)
    );
    let sale = fill_operation(
        &binding,
        OrderLiquidityRoleV1::Maker,
        &plan,
        ACCOUNT,
        -1000,
        1000,
        81,
        11,
    )
    .unwrap();
    let before = account.state().clone();
    assert!(matches!(
        account.preview_batch(
            &[sale],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InsufficientSpendable)
    ));
    assert_eq!(account.state(), &before);
}

#[test]
fn multiplier_10_is_used_once_and_position_lots_stay_unmultiplied() {
    for product in [FinancialProductV1::Linear, FinancialProductV1::Premium] {
        let mut plan = plan();
        let mut binding = binding();
        binding.kind = OrderInstrumentKindV1::Position {
            instrument: InstrumentId(0),
        };
        binding.quantity_quantum = quantum("0.1");
        binding
            .taker_fees
            .push(fee(QUOTE, OrderFeeBasisV1::QuoteNotional, "0.01"));
        plan.instruments.push(FinancialInstrumentV1 {
            settlement: QUOTE,
            quantity_quantum: quantum("0.1"),
            multiplier: decimal("10"),
            product,
            price_domain: PriceDomain::Positive,
        });
        for side in [-1_i8, 1] {
            let math = fill_math(&binding, OrderLiquidityRoleV1::Taker, side, &plan).unwrap();
            assert_eq!(
                math.quote_principal_sign,
                if product == FinancialProductV1::Premium {
                    -side
                } else {
                    0
                },
            );
            let amounts = math.amounts(10, decimal("10")).unwrap();
            assert_eq!(
                (amounts.notional_count, amounts.quote_fee_debit_count),
                (10_000, 100)
            );
        }
        let op = operation(&binding, &plan, 10, OrderLiquidityRoleV1::Taker);
        assert_eq!(
            op.kind,
            FinancialOperationKindV1::PositionFill {
                account: ACCOUNT,
                instrument: InstrumentId(0),
                lots: 10,
                price: decimal("10"),
            }
        );
        let mut account = account(&plan, &[(QUOTE, 10_100)]);
        account
            .apply(
                &[op],
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            )
            .unwrap();
        assert_eq!(
            account.state().positions[&(ACCOUNT, InstrumentId(0))].lots,
            10
        );
        assert_eq!(
            available(&account, QUOTE),
            if product == FinancialProductV1::Premium {
                0
            } else {
                10_000
            }
        );
    }
}

#[test]
fn maker_rebate_and_third_currency_fee_keep_sign_units_and_sources() {
    let plan = plan();
    let mut binding = binding();
    binding.maker_fees = vec![
        fee(QUOTE, OrderFeeBasisV1::QuoteNotional, "-0.01"),
        fee(THIRD, OrderFeeBasisV1::NativePerLot, "0.001"),
        fee(QUOTE, OrderFeeBasisV1::NativePerLot, "0.0001"),
    ];
    let op = operation(&binding, &plan, -1000, OrderLiquidityRoleV1::Maker);
    assert_eq!(
        op.fees,
        vec![
            FinancialFeeV1 {
                currency: QUOTE,
                count: -100,
                source_id: 0
            },
            FinancialFeeV1 {
                currency: THIRD,
                count: 1000,
                source_id: 1
            },
            FinancialFeeV1 {
                currency: QUOTE,
                count: 10,
                source_id: 2
            },
        ]
    );
    let mut account = account(&plan, &[(BASE, 10_000), (THIRD, 1000)]);
    account
        .apply(
            &[op],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(available(&account, BASE), 0);
    assert_eq!(available(&account, QUOTE), 10_090);
    assert_eq!(available(&account, THIRD), 0);
    assert!(
        operation(&binding, &plan, 1000, OrderLiquidityRoleV1::Taker)
            .fees
            .is_empty()
    );
}

#[test]
fn third_currency_shortfall_is_rejected_by_account_without_posting() {
    let plan = plan();
    let mut binding = binding();
    binding
        .taker_fees
        .push(fee(THIRD, OrderFeeBasisV1::NativePerLot, "0.001"));
    let op = operation(&binding, &plan, 1000, OrderLiquidityRoleV1::Taker);
    let mut account = account(&plan, &[(QUOTE, 10_000)]);
    let before = account.state().clone();
    assert_eq!(
        account.apply(
            &[op],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
    assert_eq!(account.state(), &before);
}
