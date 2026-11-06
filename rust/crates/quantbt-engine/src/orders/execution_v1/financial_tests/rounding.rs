use super::support::*;
use super::*;

#[test]
fn native_fee_rounding_and_minimum_apply_to_each_fill() {
    let plan = plan();
    let mut binding = binding();
    binding
        .taker_fees
        .push(fee(QUOTE, OrderFeeBasisV1::NativePerLot, "0.015"));
    let one = operation(&binding, &plan, 1, OrderLiquidityRoleV1::Taker);
    let two = operation(&binding, &plan, 2, OrderLiquidityRoleV1::Taker);
    assert_eq!(one.fees[0].count, 2);
    assert_eq!(two.fees[0].count, 3);
    binding.taker_fees[0].rate = decimal("0.001");
    binding.taker_fees[0].minimum_count = 5;
    let one = operation(&binding, &plan, 1, OrderLiquidityRoleV1::Taker);
    let two = operation(&binding, &plan, 2, OrderLiquidityRoleV1::Taker);
    assert_eq!(one.fees[0].count, 5);
    assert_eq!(two.fees[0].count, 5);
    assert_eq!(2 * one.fees[0].count, 10);
}

#[test]
fn cash_rounding_matches_actual_account_for_spot_and_premium_on_both_sides() {
    for premium in [false, true] {
        for (rounding, off_grid_buy, off_grid_sell) in [
            (RoundingMode::HalfEven, Some(2), Some(2)),
            (RoundingMode::Floor, Some(2), Some(1)),
            (RoundingMode::Ceiling, Some(1), Some(2)),
            (RoundingMode::TowardZero, Some(1), Some(1)),
            (RoundingMode::Exact, None, None),
        ] {
            let mut plan = plan();
            let mut binding = binding();
            plan.currencies[QUOTE.0 as usize].rounding = rounding;
            if premium {
                binding.kind = OrderInstrumentKindV1::Position {
                    instrument: InstrumentId(0),
                };
                binding.quantity_quantum = quantum("0.001");
                plan.instruments.push(FinancialInstrumentV1 {
                    settlement: QUOTE,
                    quantity_quantum: binding.quantity_quantum,
                    multiplier: decimal("10"),
                    product: FinancialProductV1::Premium,
                    price_domain: PriceDomain::Positive,
                });
            }
            validate_binding(&binding, &plan).unwrap();
            for side in [-1_i8, 1] {
                let math = fill_math(&binding, OrderLiquidityRoleV1::Taker, side, &plan).unwrap();
                assert_eq!(math.quote_principal_sign, -side);
                let off_grid_expected = if side == 1 {
                    off_grid_buy
                } else {
                    off_grid_sell
                };
                // One spot lot, or one premium lot with multiplier 10, is 0.01
                // base: price 1.50 gives 1.5 quote counts, price 2 gives 2.
                for (price_ticks, price, expected) in [
                    (150, decimal("1.50"), off_grid_expected),
                    (200, decimal("2"), Some(2)),
                ] {
                    let amounts = math.amounts(1, price);
                    let proposed = fill_operation(
                        &binding,
                        OrderLiquidityRoleV1::Taker,
                        &plan,
                        ACCOUNT,
                        i64::from(side),
                        price_ticks,
                        80,
                        10,
                    );
                    let mut account = account(&plan, &[(BASE, 10), (QUOTE, 100)]);
                    if let Some(expected) = expected {
                        assert_eq!(amounts.unwrap().notional_count, expected);
                        let proposed = proposed.unwrap();
                        let before = account.state().clone();
                        let preview = account
                            .preview_batch(
                                std::slice::from_ref(&proposed),
                                FinancialAdmissionV1::ModelProposal,
                                FinancialFaultV1::None,
                            )
                            .unwrap();
                        assert_eq!(account.state(), &before);
                        account.commit(preview, FinancialFaultV1::None).unwrap();
                        let actual_cash = available(&account, QUOTE) - 100;
                        assert_eq!(actual_cash, -i64::from(side) * expected);
                        if premium {
                            assert_eq!(
                                account.state().positions[&(ACCOUNT, InstrumentId(0))].lots,
                                i64::from(side),
                            );
                        } else {
                            assert_eq!(available(&account, BASE), 10 + i64::from(side) * 10);
                        }
                    } else {
                        assert!(matches!(
                            amounts,
                            Err(FinancialErrorV1::NumericContract("OFF_GRID", _))
                        ));
                        assert!(matches!(
                            proposed,
                            Err(FinancialErrorV1::NumericContract("OFF_GRID", _))
                        ));
                        // Exercise the native rejection independently of the
                        // adapter's earlier exact-rounding failure.
                        let mut native = fill_operation(
                            &binding,
                            OrderLiquidityRoleV1::Taker,
                            &plan,
                            ACCOUNT,
                            i64::from(side),
                            200,
                            80,
                            10,
                        )
                        .unwrap();
                        match &mut native.kind {
                            FinancialOperationKindV1::SpotFill {
                                price: native_price,
                                ..
                            }
                            | FinancialOperationKindV1::PositionFill {
                                price: native_price,
                                ..
                            } => {
                                *native_price = price;
                            }
                            _ => unreachable!(),
                        }
                        let before = account.state().clone();
                        assert!(matches!(
                            account.apply(
                                &[native],
                                FinancialAdmissionV1::ModelProposal,
                                FinancialFaultV1::None,
                            ),
                            Err(FinancialErrorV1::NumericContract("OFF_GRID", _))
                        ));
                        assert_eq!(account.state(), &before);
                    }
                }
            }
        }
    }
}
