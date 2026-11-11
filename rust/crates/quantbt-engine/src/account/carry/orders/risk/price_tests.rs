//! Source regressions only; execution is a separately admitted gate.

use super::{test_support::*, *};
use crate::{
    account::carry::{CarryActionV1, CarryEventV1},
    orders::budget_v1::{
        OrderFeeBasisV1, OrderFeeRuleV1, OrderQuoteBudgetModeV1, OrderQuoteBudgetV1,
    },
};
use quantbt_domain::{
    ids::InstrumentId,
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::sync::Arc;

fn event() -> CarryEventV1 {
    CarryEventV1 {
        event_id: 77,
        source_id: 77,
        source_sequence: 0,
        economic_at: 100,
        available_at: 100,
        received_at: 100,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::Order(OrderActionV1::Decision { decision_id: 77 }),
    }
}

fn known_preview_cause(session: &mut CarrySessionV1) {
    // Direct-preview fixtures declare the already completed external decision;
    // command-path tests separately exercise real scheduler dispatch.
    let source = event();
    session.account.complete_external_cause(source.event_id);
    session.economic.insert(source.event_id, source);
}

fn price(session: &CarrySessionV1, order: &NativeOrderV1) -> FinancialResult<i64> {
    let binding = session.effective_order_binding(order)?;
    let cap = if order.place.reduce_only {
        session.reducible_order_lots(order)?
    } else {
        binding.maximum_lots
    };
    let lots = session.demand_lots(
        order,
        order.reserve_price_ticks,
        OrderLiquidityRoleV1::Taker,
        cap,
    )?;
    session
        .order_risk_completion_witness(order, &binding, OrderLiquidityRoleV1::Taker, lots)
        .map(|witness| witness.price_ticks)
}

fn premium(cash: i64) -> (CarrySessionV1, NativeOrderV1) {
    let (mut session, _) = fixture(cash, 0);
    known_preview_cause(&mut session);
    Arc::make_mut(&mut session.account.plan).instruments[0].product = FinancialProductV1::Premium;
    let state = session.order_execution.as_mut().unwrap();
    state.bindings.get_mut(&0).unwrap().upper_price_ticks = Some(1000);
    let risk = state.risk.as_mut().unwrap();
    risk.frame.instrument_marks[0].as_mut().unwrap().value = 10.0;
    risk.profiles[0].method = RiskMethodV1::Scenario;
    risk.profiles[0].margin.initial_rate = 1.0;
    risk.profiles[0].margin.maintenance_rate = 0.5;
    let mut stress = risk.frame.clone();
    stress.instrument_marks[0].as_mut().unwrap().value = 30.0;
    risk.scenarios.push(RiskScenarioV1 {
        scenario_id: 1,
        frame: stress,
        collateral_factors: vec![1.0; 2],
    });
    let mut order = working_order(100, -1, 1);
    order.place.style = OrderStyleV1::Limit { price_ticks: 10 };
    order.reserve_price_ticks = 1000;
    (session, order)
}

#[test]
fn premium_cash_19_rejects_and_20_admits_without_posting_or_changing_reserve_price() {
    for (cash, expected) in [
        (
            19,
            invalid("order risk initial deficit requires a nonreversing risk reduction"),
        ),
        (20, Ok(())),
    ] {
        let (session, order) = premium(cash);
        let original = session.account.state().clone();
        let operations = session.order_completion_proposal(&order, &event()).unwrap();
        assert!(matches!(operations[0].kind,
            FinancialOperationKindV1::PositionFill { lots: -1, price, .. }
            if price == "10".parse().unwrap()));
        assert_eq!(session.check_order_risk(&order, &operations, 100), expected);
        assert_eq!(order.reserve_price_ticks, 1000);
        assert_eq!(session.account.state(), &original);
        assert_eq!(session.account.operation_count(), 0);
        assert!(session.account.postings().is_empty());
    }
}

#[test]
fn joint_pending_sell_uses_the_same_adverse_price() {
    for (cash, expected) in [
        (
            39,
            invalid("order risk initial deficit requires a nonreversing risk reduction"),
        ),
        (40, Ok(())),
    ] {
        let (mut session, order) = premium(cash);
        let mut other = working_order(101, -1, 1);
        other.place.style = order.place.style;
        other.reserve_price_ticks = 1000;
        pending(&mut session, other);
        let original = session.account.state().clone();
        let operations = session.order_completion_proposal(&order, &event()).unwrap();
        assert_eq!(session.check_order_risk(&order, &operations, 100), expected);
        assert_eq!(session.account.state(), &original);
        assert_eq!(session.account.operation_count(), 0);
    }
}

#[test]
fn side_bounds_and_market_sell_lower_bound_are_explicit() {
    let (mut session, mut sell) = premium(100);
    assert_eq!(price(&session, &sell), Ok(10));
    session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap()
        .lower_price_ticks = Some(20);
    assert_eq!(price(&session, &sell), Ok(20));
    sell.place.style = OrderStyleV1::Market;
    assert_eq!(price(&session, &sell), Ok(20));
    session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap()
        .lower_price_ticks = None;
    assert_eq!(price(&session, &sell), invalid("UNBOUNDED_SELL_RISK_PRICE"));
    let buy = working_order(102, 1, 1);
    assert_eq!(price(&session, &buy), Ok(100));
}

#[test]
fn sell_lower_bound_is_rounded_up_to_the_declared_tick_grid() {
    let (mut session, mut sell) = premium(100);
    sell.place.style = OrderStyleV1::Market;
    let state = session.order_execution.as_mut().unwrap();
    state.bindings.get_mut(&0).unwrap().lower_price_ticks = Some(11);
    state.price_tick_multiples.insert(0, 5);
    assert_eq!(price(&session, &sell), Ok(15));
    set_upper(&mut session, 12);
    assert_eq!(
        price(&session, &sell),
        invalid("empty order risk execution price domain")
    );
}

fn set_upper(session: &mut CarrySessionV1, upper: i64) {
    session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap()
        .upper_price_ticks = Some(upper);
}

#[test]
fn reservation_fees_keep_upper_price_while_completion_posts_lower_price_fees() {
    let (mut session, order) = premium(100);
    // Finer cash quantum makes a 1% fee increment smaller than proceeds.
    Arc::make_mut(&mut session.account.plan).currencies[0].quantum =
        DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap();
    let fee = OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "0.01".parse().unwrap(),
        minimum_count: 0,
    };
    let binding = session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap();
    binding.maker_fees = vec![fee];
    binding.taker_fees = vec![fee];
    assert_eq!(price(&session, &order), Ok(10));
    let operations = session.order_completion_proposal(&order, &event()).unwrap();
    assert_eq!(operations[0].fees[0].count, 10); // 0.10 at actual witness10.
    let math = crate::orders::execution_v1::financial::fill_math(
        session.order_binding(&order).unwrap(),
        OrderLiquidityRoleV1::Taker,
        -1,
        &session.account.plan,
    )
    .unwrap();
    assert_eq!(
        math.split_fee_debit_bounds(1, "1000".parse().unwrap())
            .unwrap(),
        vec![(0, 1000)]
    );
    assert_eq!(order.reserve_price_ticks, 1000);
}

#[test]
fn unsupported_price_dependent_third_currency_fees_fail_before_preview() {
    let (mut session, order) = premium(100);
    let fee = OrderFeeRuleV1 {
        currency: 1,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "0.01".parse().unwrap(),
        minimum_count: 1,
    };
    let binding = session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap();
    binding.taker_fees = vec![fee];
    assert_eq!(
        price(&session, &order),
        invalid("SELL risk repricing with price-dependent third-currency fees unsupported")
    );
    assert_eq!(session.account.operation_count(), 0);
    binding_fee_base(&mut session);
    assert_eq!(price(&session, &order), Ok(10));
}

fn binding_fee_base(session: &mut CarrySessionV1) {
    session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap()
        .taker_fees[0]
        .basis = OrderFeeBasisV1::BaseQuantity;
}

#[test]
fn quote_budget_sell_is_not_repriced_as_a_constant_quantity_packet() {
    let (session, mut order) = premium(100);
    order.place.demand = OrderDemandV1::Quote {
        count: 10000,
        mode: OrderQuoteBudgetModeV1::TradeNotional,
    };
    order.quote_budget = Some(OrderQuoteBudgetV1 {
        target_count: 10000,
        spent_notional_count: 0,
        spent_quote_fee_debit_count: 0,
        mode: OrderQuoteBudgetModeV1::TradeNotional,
    });
    assert_eq!(
        price(&session, &order),
        invalid("SELL risk repricing requires fixed-lot demand")
    );
}

#[test]
fn scenario_fx_and_collateral_discontinuities_cannot_borrow_the_monotone_proof() {
    let (mut session, order) = premium(100);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .scenarios[0]
        .frame
        .fx_to_reporting[0]
        .as_mut()
        .unwrap()
        .value = 0.5;
    assert_eq!(
        price(&session, &order),
        invalid("SELL scenario risk repricing with cash FX/haircut shocks unsupported")
    );
    let (mut session, order) = premium(100);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .profiles[0]
        .collateral[0]
        .tiers[0]
        .factor = 0.9;
    assert_eq!(
        price(&session, &order),
        invalid("SELL scenario risk repricing requires linear unit collateral")
    );
}

#[test]
fn actual_fill_risk_still_uses_supplied_price_not_reservation_or_completion_bound() {
    let (session, order) = premium(19);
    let make = |ticks| {
        fill_operation(
            session.order_binding(&order).unwrap(),
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            -1,
            ticks,
            1 << 61,
            100,
        )
        .unwrap()
    };
    assert!(session.check_order_risk(&order, &[make(10)], 100).is_err());
    assert_eq!(session.check_order_risk(&order, &[make(11)], 100), Ok(()));
    assert_eq!(
        session.account.state().positions[&(A, InstrumentId(0))].lots,
        0
    );
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn linear_fee_bound_does_not_treat_notional_as_available_cash() {
    let (mut session, _) = fixture(100, 0);
    let mut order = working_order(100, -1, 1);
    order.place.style = OrderStyleV1::Limit { price_ticks: 10 };
    let binding = session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap();
    binding.taker_fees = vec![OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "0.01".parse().unwrap(),
        minimum_count: 0,
    }];
    known_preview_cause(&mut session);
    assert_eq!(price(&session, &order), Ok(10));
    let operations = session.order_completion_proposal(&order, &event()).unwrap();
    assert_eq!(operations[0].fees[0].count, 1); // Upper100, not lower10.
    let mut preview = session.account.fork_checkpoint().unwrap();
    preview
        .apply(
            &operations,
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(preview.state().balances[&(A, USD)].available, 99);
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn long_reduction_and_short_cover_keep_real_inventory_and_reserve_unchanged() {
    for (inventory, side) in [(10, -1), (-10, 1)] {
        let (mut session, _) = fixture(70, inventory);
        known_preview_cause(&mut session);
        let mut order = working_order(100, side, 2);
        order.place.reduce_only = true;
        let original = session.account.state().clone();
        let operations = session.order_completion_proposal(&order, &event()).unwrap();
        assert_eq!(session.check_order_risk(&order, &operations, 100), Ok(()));
        assert_eq!(session.account.state(), &original);
        assert_eq!(session.account.operation_count(), 0);
        assert_eq!(order.reserve_price_ticks, 100);
    }
}

#[test]
fn adverse_price_does_not_refresh_stale_or_future_risk_observations() {
    for (available, age) in [(100, 0), (102, 1000)] {
        let (mut session, order) = premium(20);
        let mark = session
            .order_execution
            .as_mut()
            .unwrap()
            .risk
            .as_mut()
            .unwrap()
            .frame
            .instrument_marks[0]
            .as_mut()
            .unwrap();
        mark.available_at = available;
        mark.maximum_age_ns = age;
        let mut at = event();
        at.economic_at = 101;
        at.available_at = 101;
        at.received_at = 101;
        let operations = session.order_completion_proposal(&order, &at).unwrap();
        assert_eq!(
            session.check_order_risk(&order, &operations, 101),
            invalid("order risk valuation/profile unavailable")
        );
        assert_eq!(session.account.operation_count(), 0);
    }
}

#[test]
fn fee_sum_above_tick_proceeds_does_not_use_the_monotone_price_shortcut() {
    let (mut session, order) = premium(100);
    let binding = session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap();
    binding.taker_fees = vec![OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "2".parse().unwrap(),
        minimum_count: 0,
    }];
    assert_eq!(
        price(&session, &order),
        invalid("SELL risk repricing cannot prove net-proceeds monotonicity")
    );
}

#[test]
fn buy_quote_dust_stays_a_frozen_price_noop_not_a_repriced_sell_packet() {
    let (session, _) = fixture(100, 0);
    let mut order = working_order(101, 1, 1000);
    order.place.symbol = 1;
    order.place.demand = OrderDemandV1::Quote {
        count: 1000,
        mode: OrderQuoteBudgetModeV1::TradeNotional,
    };
    order.quote_budget = Some(OrderQuoteBudgetV1 {
        target_count: 1000,
        spent_notional_count: 999,
        spent_quote_fee_debit_count: 0,
        mode: OrderQuoteBudgetModeV1::TradeNotional,
    });
    let binding = session.effective_order_binding(&order).unwrap();
    assert_eq!(price(&session, &order), Ok(100));
    assert_eq!(
        session.pending_completion(&order, &binding, OrderLiquidityRoleV1::Taker, 0),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn only_declared_price_contract_errors_become_business_rejections() {
    assert!(risk_price_rejection(&FinancialErrorV1::InvalidInput(
        "UNBOUNDED_SELL_RISK_PRICE"
    )));
    assert!(!risk_price_rejection(&FinancialErrorV1::InvalidInput(
        "missing fee execution frontier"
    )));
    assert!(!risk_price_rejection(&FinancialErrorV1::InvalidInput(
        "invalid order risk price grid"
    )));
    assert!(!risk_price_rejection(&FinancialErrorV1::Overflow));
    assert!(!risk_price_rejection(&FinancialErrorV1::Poisoned));
}

#[test]
fn rounded_endpoint_lots_do_not_hide_a_larger_interior_completion() {
    let (mut session, _) = premium(100);
    Arc::make_mut(&mut session.account.plan).currencies[0].quantum =
        DecimalQuantumV1::new("2".parse().unwrap()).unwrap();
    Arc::make_mut(&mut session.account.plan).currencies[0].rounding = RoundingMode::Exact;
    let mut order = working_order(100, -1, 3);
    order.place.style = OrderStyleV1::Limit { price_ticks: 1 };
    order.reserve_price_ticks = 3;
    assert_eq!(
        session.demand_lots(&order, 1, OrderLiquidityRoleV1::Taker, 10),
        Ok(2)
    );
    assert_eq!(
        session.demand_lots(&order, 2, OrderLiquidityRoleV1::Taker, 10),
        Ok(3)
    );
    assert_eq!(
        session.demand_lots(&order, 3, OrderLiquidityRoleV1::Taker, 10),
        Ok(2)
    );
    assert_eq!(
        price(&session, &order),
        invalid("SELL risk completion quantity changes with price")
    );
}

#[test]
fn pending_price_with_existing_currency_deficit_is_explicitly_unsupported() {
    let (mut session, _) = fixture(5, 0);
    known_preview_cause(&mut session);
    let plan = Arc::make_mut(&mut session.account.plan);
    // Existing base can be sold without inventing a credit line.
    assert_eq!(plan.currencies[1].principal_limit, 0);
    session.account.state.balances.insert(
        (A, ALT),
        NativeBalanceV1 {
            available: 1,
            ..Default::default()
        },
    );
    session.account.opening = session.account.state().clone();
    let risk = session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap();
    risk.obligations.push(RiskObligationV1 {
        obligation_id: 1,
        account: A,
        currency: USD,
        count: 10,
        due_at: 100,
        available_at: 100,
        kind: RiskObligationKindV1::ExternalOutflow,
    });
    let mut other = working_order(101, -1, 1);
    other.place.symbol = 1;
    other.place.style = OrderStyleV1::Limit { price_ticks: 1 };
    other.reserve_price_ticks = 7;
    pending(&mut session, other);
    let mut candidate = working_order(100, 1, 1);
    candidate.place.symbol = 1;
    candidate.place.style = OrderStyleV1::Limit { price_ticks: 5 };
    candidate.reserve_price_ticks = 5;
    let original = session.account.state().clone();
    let operations = session
        .order_completion_proposal(&candidate, &event())
        .unwrap();
    assert_eq!(
        session.check_order_risk(&candidate, &operations, 100),
        invalid("pending SELL risk repricing requires deficit-free baselines")
    );
    assert_eq!(session.account.state(), &original);
    assert_eq!(session.account.operation_count(), 0);
}
