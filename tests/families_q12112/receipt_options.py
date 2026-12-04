"""W04/W05 supplied fixtures and generic policies; no alternate finance engine.

Amounts are literal native counts: QUOTE .0001, BASE/receipt .01, and
inverse settlement BASE .000000000001. Times are synthetic UTC nanoseconds.
Registry rows are proposals, not execution receipts or family promotion.
"""
from dataclasses import replace

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionFee, OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.package_events import PackageHedgeUpdate
from quantbt.core.package_execution import (
    PackageExecutionBundle, PackageFinancial, PackageHedge, PackagePlan, PackageTrade,
)
from quantbt.core.product_lifecycle import (
    ProductBundle, ProductEvent, ProductFactor, ProductProfile, ProductRiskRequest,
    ProductRiskScenario,
)
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile,
    RiskRequest, RiskScenario,
)

from .support import carry, command, opportunity, position, price, spot


PILOT_REGISTRY = tuple(
    {
        "id": "Q12112-W04-" + form.upper(),
        "family": "receipt_debt_hedge",
        "variant": form,
        "policy_type": "GENERIC_POLICY_PILOT",
        "policy": "native hedge_after_primary; actual financed receipt inventory",
        "builder": "receipt_request(pilot=True, form=" + form + ")",
        "packs": ("ADP-RECEIPT", "ADP-CARRY"),
        "required_behaviors": (
            "actual_borrow", "receipt_purchase", "growth", "actual_hedge_resize",
            "interest", "borrow_capacity_rejection", "recall", "redemption_lock",
            "partial_payment", "actual_repay",
        ),
        "expected_original_fill_count": 5,
        "expected_terminal_nav": 1045.846,
    }
    for form in ("distribution", "rebase", "share")
) + (
    {
        "id": "Q12112-W05-EUROPEAN",
        "family": "european_options_hedge",
        "policy_type": "GENERIC_POLICY_PILOT",
        "policy": "native sequential premium-call then linear-perp orders",
        "builder": "option_request(pilot=True)",
        "packs": ("ADP-DATED",),
        "required_behaviors": (
            "premium_fill", "perp_fill", "fees", "late_fixing", "expiry_claim",
            "partial_payment", "surviving_hedge", "local_delta", "finite_shock",
        ),
        "expected_original_fill_count": 2,
        "expected_terminal_nav": 999.8,
    },
    {
        "id": "Q12112-W05-JOINT",
        "family": "scenario_margin",
        "policy_type": "GENERIC_POLICY_PILOT",
        "policy": "actual option/perp fills, then declared hedge close",
        "builder": "joint_request(close_hedge=True, pilot=True)",
        "packs": ("ADP-DATED",),
        "required_behaviors": ("joint_scenarios", "actual_hedge_close", "risk_increase"),
        "expected_original_fill_count": 3,
        "expected_initial_margin_after_close": 5.0,
    },
    {
        "id": "Q12112-W05-INVERSE",
        "family": "spot_debt_inverse",
        "policy_type": "GENERIC_POLICY_PILOT",
        "policy": "supplied inverse opening state and variation settlement",
        "builder": "inverse_request(settle=True)",
        "packs": ("ADP-DATED",),
        "required_behaviors": ("wallet_fx", "inverse_upl", "basis_reset", "whole_value_delta"),
        "expected_terminal_nav": 100.0,
        "uncovered_behaviors": ("inverse_actual_order_execution",),
        "blocker": "inverse order arithmetic unsupported in modeled profile",
    },
)

PILOT_CONTRACT = {
    "status": "AUTHORED_NOT_RUN",
    "classification": "PUBLIC_SYNTHETIC_NOT_OBSERVED_MARKET_DATA",
    "code_path": "tests/families_q12112/receipt_options.py",
    "code_hash": None,
    "hash_status": "MAIN_MUST_PIN_AFTER_AUTHOR_LANES_FREEZE",
    "opening_state": "START_FLAT_BY_DESIGN_EXCEPT_EXPLICIT_INVERSE_RECORDED_STATE",
    "activation": 0,
    "warmup": "NONE_REQUIRED_BY_DECLARED_GENERIC_POLICIES",
    "route": "QuantBTEndpoint.event_driven/native_currency_v1",
    "inverse_route": "QuantBTEndpoint.fill_replay/native_currency_v1",
    "retention": ("score", "compact", "audit"),
    "family_facade_status": "MAIN_INTEGRATION_PENDING",
    "observed_data_integration": "NOT_RUN",
    "empirical_model_calibration": "NOT_RUN",
}


def product(identifier, kind, payload=(), at=0, **changes):
    values = dict(event_id=identifier, kind=kind, payload=tuple(payload),
        economic_at=at, available_at=at, received_at=at,
        source_id=identifier, source_sequence=0)
    values.update(changes)
    return ProductEvent(**values)


def factor(at, fx_d1, mark_d1):
    return ProductFactor(1, "price", at, at, 10_000, tuple(fx_d1),
        (0.0,) * len(fx_d1), tuple(mark_d1), (0.0,) * len(mark_d1))


def risk(fx, marks, *, at=0, scenarios=()):
    scenario_mode = bool(scenarios)
    profile = RiskProfile(0, 12112, 1, 0, 0, 10_000,
        "scenario" if scenario_mode else "gross",
        tuple(CollateralSchedule(i, (CollateralTier(None, 1.0),))
              for i in range(len(fx))),
        MarginParameters(1.0, 1.0) if scenario_mode else MarginParameters(0.1, 0.05))
    return RiskRequest(RiskFrame(at, 0, tuple(fx), tuple(marks)), (profile,),
        tuple(RiskScenario(i, RiskFrame(at, 0, tuple(fx), tuple(values)),
            (1.0,) * len(fx)) for i, values in scenarios))


def scheduled(value, at, identifier):
    return OrderExecutionScheduledCommand(command=value, event_id=identifier,
        source_id=identifier, source_sequence=0,
        economic_at=at, available_at=at, received_at=at)


def order_request(bindings, opportunities, *, as_of, retention, fx, marks,
                  instruments, carry_events=(), product_events=(), commands=(),
                  packages=None, final_risk=None):
    initial = risk(fx, marks)
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(
        revision=12112, maximum_orders=64, maximum_reports_per_order=64,
        maximum_commands_per_callback=64, submit_latency_ns=0,
        cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=tuple(bindings), opportunities=tuple(opportunities),
        scheduled_commands=tuple(commands), initial_risk=initial,
        package_bundle=packages)
    currencies = (FinancialCurrency("0.0001"),) + tuple(
        FinancialCurrency("0.01", principal_limit=1000) for _ in fx[1:])
    return FinancialReplayRequest(accounts=(0,), currencies=currencies,
        operations=(), as_of=as_of, reporting_currency=0, fx=tuple(fx),
        marks=tuple(marks), instruments=tuple(instruments),
        opening_balances=((0, 0, (10_000_000, 0, 0, 0, 0, 0, 0)),),
        retention=retention, admission="model_proposal", order_bundle=bundle,
        carry_bundle=CarryBundle(tuple(carry_events)),
        product_bundle=ProductBundle(tuple(product_events)), risk_request=final_risk)


def receipt_request(form="rebase", *, pilot=False, as_of=60, retention="audit",
                    symbol_offset=0):
    """1000 QUOTE finances 10 receipts with 2 purchased and 8 borrowed BASE.

    Growth adds 1 BASE once. Interest adds .08 BASE debt. Five actual fills
    leave -2.92 BASE hedge. Redemption and repayment leave +2.92 BASE custody.
    Hedge fees are .10 + .05 + .004 QUOTE; neither spot fill charges a fee.
    Capacity contracts from10 to4 BASE without erasing8 BASE existing debt.
    """
    if form not in ("distribution", "rebase", "share"):
        raise ValueError("unknown receipt fixture form")
    base_symbol, receipt_symbol, hedge_symbol = (
        symbol_offset, symbol_offset + 1, symbol_offset + 2)
    fee = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0.001", minimum_count=0),)
    bindings = (spot(base_symbol, 1, 0), spot(receipt_symbol, 2, 1),
        position(hedge_symbol, 0, quantity_quantum="0.01", fees=fee))
    buy_base = command(0, base_symbol, 1, 200, price=50)
    buy_receipt = command(1, receipt_symbol, 1, 1000, price=1)
    hedge = command(2, hedge_symbol, -1, 200, price=50)
    opportunities = (
        opportunity(0, base_symbol, 1, 5, 50, 200),
        opportunity(1, receipt_symbol, 1, 8, 1, 1000),
        opportunity(2, hedge_symbol, -1, 10, 50, 200),
        opportunity(3, hedge_symbol, -1, 22, 50, 100),
        opportunity(4, hedge_symbol, 1, 38, 50, 8),
    )
    borrow = carry(20_001, "borrow", (0, 1, 800), 2)
    repay = carry(20_014, "repay", (0, 1, 808, 1, 0), 56)
    events = [carry(20_000, "borrow_terms", (0, 1, 10, 0, 1000, 0, 10_000), 0)]
    if not pilot:
        events.append(borrow)
    if form == "distribution":
        events.extend((carry(20_003, "yield_accrual", (0, 2, 0, 1, 0, 0), 20, rate="0.1"),
            carry(20_007, "claim_payment", (20_003, 40), 24),
            carry(20_008, "claim_payment", (20_003, 60), 26)))
    elif form == "rebase":
        events.append(carry(20_003, "rebase", (0, 2, 0), 20, rate="1.1"))
    else:
        events.extend((carry(20_002, "share_ratio", (2, 1), 1, rate="1"),
            carry(20_003, "share_ratio", (2, 1), 20, rate="1.1")))
    receipt_count = 1100 if form == "rebase" else 1000
    events.extend((
        carry(20_004, "borrow_terms", (0, 1, 10, 0, 1000, 0, 10_000), 25, rate="0.01"),
        carry(20_005, "borrow_terms", (0, 1, 10, 0, 400, 0, 10_000), 35),
        carry(20_009, "borrow", (0, 1, 1), 36),
        carry(20_006, "recall", (0, 1), 40),
        carry(20_010, "redeem_request", (0, 2, 1, receipt_count, 100, receipt_count, 1),
              42, rate="1.1" if form == "share" else "1"),
        carry(20_011, "redeem_accept", (20_010, receipt_count), 45),
        carry(20_012, "redeem_payment", (20_010, 400), 48),
        carry(20_013, "redeem_payment", (20_010, 600 if form == "distribution" else 700), 55),
    ))
    if not pilot:
        events.append(repay)
    products = tuple(product(30_000 + at, "risk", at=at,
        risk=ProductRiskRequest((factor(at, (0.0, 1.0,
            1.1 if form == "share" and at >= 20 else 1.0), (1.0,)),)))
        for at in (18, 21, 36, 60))
    commands, packages = (), None
    if pilot:
        mandate = PackageHedge(node_id=4, factor=factor(0, (0.0, 1.0, 1.0), (1.0,)),
            risk_currency=0, target=0.0, tolerance=1e-9,
            exposure_per_lot=0.01, maximum_lots=1000)
        plan = PackagePlan(package_id=41, profile_revision=1, account=0,
            starts_at=1, deadline_at=70, policy="hedge_after_primary", locus="native",
            maximum_attempts=8, hedge=mandate, nodes=(
                PackageFinancial(node_id=1, event=borrow, not_before=2),
                PackageTrade(node_id=2, command=buy_base, after=(1,), not_before=4),
                PackageTrade(node_id=3, command=buy_receipt, after=(2,), not_before=7),
                PackageTrade(node_id=4, command=hedge),
                PackageFinancial(node_id=5, event=repay, after=(3,), not_before=56)))
        updates = ()
        if form == "share":
            updates = (PackageHedgeUpdate(event_id=21_000, source_id=21_000,
                source_sequence=0, economic_at=20, available_at=20, received_at=20,
                package_id=41, revision=2, causes=(20_003,),
                hedge=replace(mandate, factor=factor(20, (0.0, 1.0, 1.1), (1.0,)))),)
        packages = PackageExecutionBundle(plans=(plan,), hedge_updates=updates)
    else:
        commands = (
            scheduled(buy_base, 4, 22_000), scheduled(buy_receipt, 7, 22_001),
            scheduled(hedge, 9, 22_002),
            scheduled(command(3, hedge_symbol, -1, 100, price=50), 21, 22_003),
            scheduled(command(4, hedge_symbol, 1, 8, price=50), 37, 22_004),
        )
    final_fx = (price(1), price(50), price(55 if form == "share" and as_of >= 20 else 50))
    final_risk = risk(final_fx, (price(50),), at=as_of)
    return order_request(bindings, opportunities, as_of=as_of, retention=retention,
        fx=(price(1), price(50), price(50)), marks=(price(50),),
        instruments=(FinancialInstrument(0, "0.01"),), carry_events=events,
        product_events=products, commands=commands, packages=packages, final_risk=final_risk)


def option_request(*, pilot=False, as_of=30, retention="audit"):
    """One European cash call: premium10, short.5 perp at100, .10/fill.

    The supplied zero-rate two-state mark is10 with delta.5 at S100.
    A finite shock to125 gives call25 and hedge-12.5: +2.5, not zero.
    Fixing is published21 after expiry20; payment10+15 never adds income twice.
    """
    fee = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1000),)
    bindings = (position(0, 0, fees=fee),
        position(1, 1, quantity_quantum="0.01", fees=fee))
    call = command(10, 0, 1, 1, price=10)
    hedge = command(11, 1, -1, 50, price=100)
    opportunities = (opportunity(10, 0, 1, 3, 10, 1),
        opportunity(11, 1, -1, 8, 100, 50))
    profile = ProductProfile(0, "premium_call", 0, 0, 19, 20, 20, 20, 25, strike="100")
    scenarios = (
        ProductRiskScenario(125, 18, (price(1, 18),), (price(25, 18), price(125, 18))),
        ProductRiskScenario(80, 18, (price(1, 18),), (price(0, 18), price(80, 18))),
    )
    products = (
        product(31_000, "definition", profile=profile),
        product(31_018, "risk", at=18,
            risk=ProductRiskRequest((factor(18, (0.0,), (0.5, 1.0)),), scenarios)),
        product(31_020, "fixing", (0, 20, 20, 1), 20,
            available_at=21, received_at=21, value="125"),
        product(31_021, "expiry", (0, 0, 31_020, 1), 20,
            available_at=21, received_at=21, causes=(31_020,)),
        product(31_025, "payment", (31_021, 100_000), 25),
        product(31_027, "payment", (31_021, 150_000), 27),
        product(31_029, "risk", at=29,
            risk=ProductRiskRequest((factor(29, (0.0,), (0.0, 1.0)),))),
    )
    commands, packages = (), None
    if pilot:
        plan = PackagePlan(package_id=51, profile_revision=1, account=0,
            starts_at=1, deadline_at=18, policy="sequential", nodes=(
                PackageTrade(node_id=1, command=call),
                PackageTrade(node_id=2, command=hedge, after=(1,))))
        packages = PackageExecutionBundle(plans=(plan,))
    else:
        commands = (scheduled(call, 1, 23_000), scheduled(hedge, 6, 23_001))
    return order_request(bindings, opportunities, as_of=as_of, retention=retention,
        fx=(price(1),), marks=(price(10), price(100)),
        instruments=(FinancialInstrument(0, "1", product="premium", price_domain="nonnegative"),
            FinancialInstrument(0, "0.01")),
        carry_events=(carry(23_020, "mark", (1, 10_000), 20, reference="125"),
            carry(23_030, "mark", (1, 10_000), 30, reference="130")),
        product_events=products, commands=commands, packages=packages)


def joint_request(*, close_hedge=False, pilot=False, retention="audit"):
    base = option_request(pilot=pilot, as_of=18, retention=retention)
    close = command(12, 1, 1, 50, price=100, reduce_only=True)
    bundle = base.order_bundle
    if close_hedge:
        bundle = replace(bundle,
            scheduled_commands=bundle.scheduled_commands + (scheduled(close, 12, 23_012),),
            opportunities=bundle.opportunities + (opportunity(12, 1, 1, 14, 100, 50),))
    scenarios = ((90, (price(5), price(90))), (110, (price(15), price(110))))
    bundle = replace(bundle, initial_risk=risk(base.fx, base.marks, scenarios=scenarios))
    return replace(base, order_bundle=bundle,
        risk_request=risk(base.fx, base.marks, at=18, scenarios=scenarios))


def inverse_request(*, spot_value=100, settle=False, retention="audit"):
    """Explicit recorded state, not a fabricated inverse execution pilot.

    Wallet1 BASE plus signed quote face-100 at basis100 is worth100 QUOTE.
    Settlement at110 debits .090909090909 BASE and resets basis110.
    """
    profile = ProductProfile(0, "inverse_future", 0, 1, 99, 100, 100, 100, 100)
    events = [product(32_000, "definition", profile=profile)]
    if settle:
        events.extend((product(32_001, "fixing", (0, 10, 10, 0), 10, value="110"),
            product(32_002, "variation", (0, 0, 32_001, 0), 10, causes=(32_001,))))
    events.append(product(32_020, "risk", at=20,
        risk=ProductRiskRequest((factor(20, (0.0, 1.0), (1.0,)),))))
    return FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("0.0001"), FinancialCurrency("0.000000000001")),
        operations=(), as_of=20, reporting_currency=0,
        fx=(price(1), price(spot_value)), marks=(price(spot_value),),
        instruments=(FinancialInstrument(1, "1", multiplier="100", product="inverse"),),
        opening_balances=((0, 1, (1_000_000_000_000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, -1, 100.0, 0),),
        retention=retention, product_bundle=ProductBundle(tuple(events)))
