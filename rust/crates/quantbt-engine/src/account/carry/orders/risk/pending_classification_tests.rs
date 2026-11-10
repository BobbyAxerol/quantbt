use super::test_support::*;
use super::*;
use crate::orders::budget_v1::{
    OrderFeeBasisV1, OrderFeeRuleV1, OrderQuoteBudgetModeV1, OrderQuoteBudgetV1,
};
use quantbt_domain::quantity_contract::{DecimalQuantumV1, RoundingMode};
use std::sync::Arc;

fn dust() -> (CarrySessionV1, NativeOrderV1, OrderInstrumentBindingV1) {
    let (session, _) = fixture(20000, 0);
    let mut order = working_order(41, 1, 1000);
    order.place.symbol = 1;
    order.place.demand = OrderDemandV1::Quote {
        count: 1000,
        mode: OrderQuoteBudgetModeV1::FeeInclusive,
    };
    order.quote_budget = Some(OrderQuoteBudgetV1 {
        target_count: 1000,
        spent_notional_count: 999,
        spent_quote_fee_debit_count: 0,
        mode: OrderQuoteBudgetModeV1::FeeInclusive,
    });
    let binding = session.effective_order_binding(&order).unwrap();
    (session, order, binding)
}

fn classify(
    session: &CarrySessionV1,
    order: &NativeOrderV1,
    binding: &OrderInstrumentBindingV1,
) -> FinancialResult<PendingCompletion> {
    session.pending_completion(order, binding, OrderLiquidityRoleV1::Taker, 0)
}

#[test]
fn positive_packets_keep_the_existing_validation_path() {
    let (session, mut order, mut binding) = dust();
    order.place.reduce_only = true;
    binding.maker_fees.push(OrderFeeRuleV1 {
        currency: 1,
        basis: OrderFeeBasisV1::NativePerLot,
        rate: "-1".parse().unwrap(),
        minimum_count: 0,
    });
    assert_eq!(
        session.pending_completion(&order, &binding, OrderLiquidityRoleV1::Taker, 2),
        Ok(PendingCompletion::ExecutablePacket { lots: 2 })
    );
}

#[test]
fn only_buy_quote_nonreducing_spot_zero_is_eligible() {
    let (session, order, binding) = dust();
    let mut reduce = order.clone();
    reduce.place.reduce_only = true;
    let mut sell = order.clone();
    sell.place.side = -1;
    let mut lots = order.clone();
    lots.place.demand = OrderDemandV1::Lots(1);
    let mut no_budget = order.clone();
    no_budget.quote_budget = None;
    for excluded in [reduce, sell, lots, no_budget] {
        assert_eq!(
            classify(&session, &excluded, &binding),
            invalid("pending order risk completion is untradable dust")
        );
    }
    let position = session.order_execution.as_ref().unwrap().bindings[&0].clone();
    assert!(classify(&session, &order, &position).is_err());
    assert!(
        session
            .pending_completion(&order, &binding, OrderLiquidityRoleV1::Taker, -1)
            .is_err()
    );
}

#[test]
fn demand_target_and_budget_mode_must_match() {
    let (session, order, binding) = dust();
    for (count, mode) in [
        (0, OrderQuoteBudgetModeV1::FeeInclusive),
        (999, OrderQuoteBudgetModeV1::FeeInclusive),
        (1000, OrderQuoteBudgetModeV1::TradeNotional),
    ] {
        let mut changed = order.clone();
        changed.place.demand = OrderDemandV1::Quote { count, mode };
        assert_eq!(
            classify(&session, &changed, &binding),
            invalid("pending zero completion quote budget mismatch")
        );
    }
}

#[test]
fn malformed_or_overrun_budget_never_becomes_noop() {
    let (session, order, binding) = dust();
    for (spent_notional, spent_fee) in [(-1, 0), (999, -1), (1001, 0), (999, 2)] {
        let mut changed = order.clone();
        let budget = changed.quote_budget.as_mut().unwrap();
        budget.spent_notional_count = spent_notional;
        budget.spent_quote_fee_debit_count = spent_fee;
        assert!(classify(&session, &changed, &binding).is_err());
    }
}

#[test]
fn affordable_first_block_disproves_zero_even_at_exact_boundary() {
    let (session, mut order, binding) = dust();
    for spent in [900, 899] {
        order.quote_budget.as_mut().unwrap().spent_notional_count = spent;
        assert_eq!(
            classify(&session, &order, &binding),
            invalid("pending zero completion is not budget constrained")
        );
    }
    order.quote_budget.as_mut().unwrap().spent_notional_count = 901;
    assert_eq!(
        classify(&session, &order, &binding),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
}

#[test]
fn actual_partial_lattice_is_not_the_original_order_minimum() {
    let (session, order, mut binding) = dust();
    binding.minimum_lots = 10;
    assert_eq!(
        classify(&session, &order, &binding),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
    let mut enough_for_one = order;
    enough_for_one
        .quote_budget
        .as_mut()
        .unwrap()
        .spent_notional_count = 900;
    assert!(classify(&session, &enough_for_one, &binding).is_err());
}

#[test]
fn first_exact_fee_lattice_must_fit_the_cap() {
    let (mut session, mut order, mut binding) = dust();
    Arc::make_mut(&mut session.account.plan).currencies[0].rounding = RoundingMode::Exact;
    order.reserve_price_ticks = 1;
    let fee = OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "0.03".parse().unwrap(),
        minimum_count: 0,
    };
    binding.maker_fees = vec![fee];
    binding.taker_fees = vec![fee];
    binding.maximum_lots = 99;
    assert_eq!(
        classify(&session, &order, &binding),
        invalid("pending zero completion has no valid positive lattice block")
    );
    binding.maximum_lots = 100;
    assert_eq!(
        classify(&session, &order, &binding),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
}

#[test]
fn subquantum_rounding_zero_is_not_affordability_zero() {
    let (mut session, order, mut binding) = dust();
    let quantum = DecimalQuantumV1::new("0.0001".parse().unwrap()).unwrap();
    Arc::make_mut(&mut session.account.plan).currencies[1].quantum = quantum;
    binding.quantity_quantum = quantum;
    binding.maximum_lots = 1;
    assert_eq!(
        classify(&session, &order, &binding),
        invalid("zero quote after rounding")
    );
}

#[test]
fn first_block_overflow_is_not_a_noop() {
    let (session, order, mut binding) = dust();
    binding.price_quantum = DecimalQuantumV1::new("1000000000000000000".parse().unwrap()).unwrap();
    assert_eq!(
        classify(&session, &order, &binding),
        Err(FinancialErrorV1::Overflow)
    );
}

#[test]
fn fee_inclusive_consumption_overflow_is_not_a_noop() {
    let (session, mut order, mut binding) = dust();
    order.reserve_price_ticks = 1;
    binding.price_quantum = DecimalQuantumV1::new("6000000000000000000".parse().unwrap()).unwrap();
    let fee = OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "1".parse().unwrap(),
        minimum_count: 0,
    };
    binding.maker_fees = vec![fee];
    binding.taker_fees = vec![fee];
    assert_eq!(
        classify(&session, &order, &binding),
        Err(FinancialErrorV1::Overflow)
    );
}

#[test]
fn first_block_base_currency_count_overflow_is_not_a_noop() {
    let (mut session, mut order, mut binding) = dust();
    let plan = Arc::make_mut(&mut session.account.plan);
    plan.currencies[0].rounding = RoundingMode::Exact;
    plan.currencies[1].quantum = DecimalQuantumV1::new("0.00000001".parse().unwrap()).unwrap();
    binding.price_quantum = DecimalQuantumV1::new("0.000000000001".parse().unwrap()).unwrap();
    binding.maximum_lots = 1_000_000_000_000;
    order.reserve_price_ticks = 1;
    order.quote_budget.as_mut().unwrap().spent_notional_count = 1000;
    session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .insert(1, binding.clone());
    // Quote exactness needs1e12lots for one quote count, but the base leg
    // would require1e20native counts. A finite quote cost is not enough.
    assert_eq!(
        session.demand_lots(&order, 1, OrderLiquidityRoleV1::Taker, binding.maximum_lots),
        Ok(0)
    );
    assert_eq!(
        classify(&session, &order, &binding),
        Err(FinancialErrorV1::Overflow)
    );
}

#[test]
fn unqualified_fee_shapes_remain_fail_closed() {
    let (session, order, binding) = dust();
    for (currency, basis, rate, minimum_count) in [
        (1, OrderFeeBasisV1::QuoteNotional, "0.01", 0),
        (0, OrderFeeBasisV1::BaseQuantity, "0.01", 0),
        (0, OrderFeeBasisV1::NativePerLot, "0.01", 0),
        (0, OrderFeeBasisV1::QuoteNotional, "-0.01", 0),
        (0, OrderFeeBasisV1::QuoteNotional, "0.01", 1),
    ] {
        let mut changed = binding.clone();
        let fee = OrderFeeRuleV1 {
            currency,
            basis,
            rate: rate.parse().unwrap(),
            minimum_count,
        };
        changed.maker_fees = vec![fee];
        changed.taker_fees = vec![fee];
        assert_eq!(
            classify(&session, &order, &changed),
            invalid("pending zero completion fee profile unsupported")
        );
    }
}

#[test]
fn unresolved_role_and_inconsistent_resolved_role_remain_errors() {
    let (session, mut order, mut binding) = dust();
    binding.maker_fees.push(OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "0.01".parse().unwrap(),
        minimum_count: 0,
    });
    assert_eq!(
        classify(&session, &order, &binding),
        invalid("pending order risk completion has ambiguous fee role")
    );
    order.place.post_only = true;
    assert_eq!(
        classify(&session, &order, &binding),
        invalid("pending zero completion fee role mismatch")
    );
    assert_eq!(
        session.pending_completion(&order, &binding, OrderLiquidityRoleV1::Maker, 0),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
}

#[test]
fn invalid_binding_price_and_currency_do_not_become_noops() {
    let (session, order, binding) = dust();
    let mut unknown_owner = order.clone();
    unknown_owner.place.account = quantbt_domain::ids::AccountId(99);
    assert_eq!(
        classify(&session, &unknown_owner, &binding),
        Err(FinancialErrorV1::UnknownAccount)
    );
    let mut wrong_symbol = binding.clone();
    wrong_symbol.symbol = 2;
    let mut wrong_currency = binding.clone();
    wrong_currency.kind = OrderInstrumentKindV1::Spot {
        base: ALT,
        quote: quantbt_domain::ids::CurrencyId(99),
    };
    for invalid_binding in [wrong_symbol, wrong_currency] {
        assert!(classify(&session, &order, &invalid_binding).is_err());
    }
    for ticks in [0, -1, 101] {
        let mut changed = order.clone();
        changed.reserve_price_ticks = ticks;
        assert!(classify(&session, &changed, &binding).is_err());
    }
}
