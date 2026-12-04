"""Exact synthetic request trees for G conformance; no native/account execution.

The design JSON is a pinned research register, not an arbitrary financial JSON
decoder. All requests use the existing public typed component boundary.
"""
from dataclasses import replace
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs/upgrades/q121-16-5/g_request_designs.json"
DESIGN_SHA256 = "9e113b6abb4040e7a734ee59463880087dc8d8ff324a40e763ee124e57a2bd10"
CASES = ("D01N", "D04", "D05", "D06", "D07", "D08", "D09")


def design():
    raw = DESIGN.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DESIGN_SHA256:
        raise ValueError("COMBINED_DESIGN_CHANGED")
    return json.loads(raw)


def _price(value):
    from quantbt.core.financial_replay import FinancialPrice
    return FinancialPrice(float(value), 0, 0, maximum_age_ns=1000)


def _spot(symbol, base, *, quantum="0.0001", lower=1):
    from quantbt.core.order_execution import OrderExecutionInstrument
    return OrderExecutionInstrument(symbol=symbol, definition_revision=1,
        kind="spot", base=base, quote=0, price_quantum="1", quantity_quantum=quantum,
        minimum_lots=1, maximum_lots=10_000_000, minimum_quote_notional_count=0,
        lower_price_ticks=lower, upper_price_ticks=1000)


def _command(command_id, task_id, symbol, side, lots, price, *, tif="gtc"):
    from quantbt.core.order_execution import OrderExecutionCommand
    return OrderExecutionCommand(command_id=command_id, order_id=command_id,
        task_id=task_id, revision_id=1, action="place", account=0, symbol=symbol,
        side=side, style="limit", price_ticks=price, tif=tif, demand_unit="lots",
        demand_count=lots, post_only=False, reduce_only=False)


def _opportunity(event, source, liquidity, symbol, side, at, price, lots, age):
    from quantbt.core.order_execution import OrderExecutionOpportunity
    return OrderExecutionOpportunity(event_id=event, source_id=source, source_sequence=0,
        economic_at=at, available_at=at, received_at=at, liquidity_id=liquidity,
        symbol=symbol, side=side, price_ticks=price, lots=lots, role="taker",
        maximum_age_ns=age)


def _slicing(symbol, lots, price, starts):
    from quantbt.core.order_algorithms import AlgorithmSlicing, ExecutionAlgorithmBundle, ExecutionAlgorithmTask
    task = ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus="client",
        starts_at=starts, submit_at=starts, deadline_at=90, maximum_actions=32,
        command_id_base=10000, template=_command(10000, 77, symbol, 1, lots, price),
        policy=AlgorithmSlicing(child_count=lots, minimum_child_count=1, cadence_ns=10,
                                twap=False))
    return ExecutionAlgorithmBundle(tasks=(task,))


def _base(*, quote, fx, bindings, opportunities, algorithm, packages=None,
          as_of=40, quantum="0.0001", balances=(), feedback=0, cancel=2,
          instruments=(), marks=(), risk=None, commands=(), grid=()):
    from quantbt.core.financial_replay import FinancialCurrency, FinancialReplayRequest
    from quantbt.core.financial_observations import FinancialObservationPlan
    from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionProfile
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,
        maximum_orders=64, maximum_reports_per_order=64, maximum_commands_per_callback=64,
        submit_latency_ns=0, cancel_latency_ns=cancel, amend_latency_ns=0,
        feedback_latency_ns=feedback), instruments=bindings, opportunities=opportunities,
        algorithm_bundle=algorithm, package_bundle=packages, initial_risk=risk,
        scheduled_commands=commands)
    return FinancialReplayRequest(accounts=(0,),
        currencies=tuple(FinancialCurrency(quantum) for _ in fx), operations=(),
        as_of=as_of, reporting_currency=0, fx=tuple(map(_price, fx)),
        opening_balances=((0, 0, (quote, 0, 0, 0, 0, 0, 0)),) + balances,
        retention="audit", admission="model_proposal", order_bundle=orders,
        instruments=instruments, marks=marks,
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=grid,
                                                 maximum_snapshots=1024))


def _shared(case):
    from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
    cash = case == "D05"
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=5,
        deadline_at=90, policy="concurrent", nodes=(PackageTrade(node_id=1,
            command=_command(100000, 1, 0, 1, 6000, 2)),))
    opportunity = (_opportunity(520001, 521, 52, 0, 1, 10, 2, 6000, 0) if cash else
                   _opportunity(510001, 511, 51, 0, 1, 3, 2, 10000, 100))
    return _base(quote=20000 if cash else 1000000, fx=(1, 2, 1), bindings=(_spot(0, 1),),
        opportunities=(opportunity,), algorithm=_slicing(0, 6000, 2, 2),
        packages=PackageExecutionBundle(plans=(plan,)), as_of=100,
        grid=(3, 6, 11, 93) if cash else (3, 6, 89, 93))


def _atomic(case):
    from quantbt.core.package_events import PackageQuote
    from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
    spread = case == "D07"
    nodes = (PackageTrade(node_id=1, command=_command(100000, 1, 0, 1, 2, 10, tif="fok")),
             PackageTrade(node_id=2, command=_command(200000, 2, 1, -1, 3, 8, tif="fok")))
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=10,
        deadline_at=90, policy="modeled_native_spread" if spread else "sim_account_atomic",
        locus="native", nodes=nodes, target_units=5 if spread else 1,
        net_limit_count=-4, net_currency=0, fees_included=True)
    quotes = () if not spread else (PackageQuote(event_id=80001, source_id=80001,
        source_sequence=0, economic_at=5, available_at=5, received_at=5, quote_id=77,
        profile_revision=1, account=0, package_id=1, firm=True, revoked=False,
        valid_until=80, minimum_units=1, maximum_units=2, net_currency=0,
        net_price_count=-4, fees_included=True, ratios=(2, -3), prices=(10, 8), parent_fok=False),)
    opportunities = ((_opportunity(540001, 541, 54, 0, 1, 4, 10, 1, 0),) if spread else
        (_opportunity(10000, 100, 1, 0, 1, 5, 10, 3, 100),
         _opportunity(10001, 101, 2, 1, -1, 5, 8, 2, 100)))
    return _base(quote=1000000, fx=(1, 10, 8), bindings=(_spot(0, 1), _spot(1, 2)),
        opportunities=opportunities, algorithm=_slicing(0, 1, 10, 2),
        packages=PackageExecutionBundle(plans=(plan,), quotes=quotes),
        balances=((0, 2, (100, 0, 0, 0, 0, 0, 0)),),
        grid=(4, 11, 39) if spread else (6, 11, 39))


def _hedge(case):
    from quantbt.core.financial_replay import FinancialInstrument
    from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionInstrument, OrderExecutionScheduledCommand
    from quantbt.core.package_execution import PackageExecutionBundle, PackageHedge, PackagePlan, PackageTrade
    from quantbt.core.package_events import PackageHedgeUpdate
    from quantbt.core.product_lifecycle import ProductFactor
    from quantbt.core.risk import (CollateralSchedule, CollateralTier, MarginParameters,
                                  RiskFrame, RiskProfile, RiskRequest)
    fx, marks = tuple(map(_price, (1, 10, 1))), (_price(10),)
    risk = RiskRequest(frame=RiskFrame(0, 0, fx, marks), profiles=(RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0,
        maximum_age_ns=1000, method="gross", collateral=tuple(CollateralSchedule(
            i, (CollateralTier(None, 1),)) for i in range(3)), margin=MarginParameters(.1, .05)),))
    factor = ProductFactor(factor_id=1, unit="price", economic_at=0, available_at=0,
        maximum_age_ns=1000, fx_d1=(0, 1, 0), fx_d2=(0, 0, 0), mark_d1=(1,), mark_d2=(0,))
    hedge = PackageHedge(node_id=2, factor=factor, risk_currency=0, target=0,
                        tolerance=.00001, exposure_per_lot=.0001, maximum_lots=100000)
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="hedge_after_primary", locus="client", maximum_attempts=8,
        nodes=(PackageTrade(node_id=1, command=_command(100000, 1, 0, 1, 100000, 10)),
               PackageTrade(node_id=2, command=_command(200000, 2, 1, -1, 100000, 10))), hedge=hedge)
    position = OrderExecutionInstrument(symbol=1, definition_revision=1, kind="position",
        instrument=0, price_quantum="1", quantity_quantum="0.0001", minimum_lots=1,
        maximum_lots=1000000, minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000)
    opportunities = tuple(_opportunity(10000+i, 100+i, i+1, symbol, side, at, 10, lots, 100)
        for i, (symbol, side, at, lots) in enumerate(((0, 1, 10, 30000), (1, -1, 16, 20000),
                                                    (1, -1, 22, 5000), (1, -1, 28, 5000))))
    opportunities += (_opportunity(550001, 551, 55, 2, 1, 4, 1, 10000, 0),)
    updates = ()
    grid = (3, 6, 11, 17, 21, 23, 25, 27, 29, 31, 39)
    if case == "D09":
        updates = (PackageHedgeUpdate(event_id=950000, source_id=950000, source_sequence=0,
            economic_at=19, available_at=19, received_at=23, package_id=1, revision=2,
            hedge=replace(hedge, target=4)),)
        opportunities += (_opportunity(560001, 561, 56, 1, 1, 30, 10, 50000, 0),)
        grid = (3, 6, 11, 17, 20, 21, 23, 24, 25, 26, 27, 29, 30, 31, 32, 39)
    cancel = OrderExecutionScheduledCommand(command=OrderExecutionCommand(command_id=900000,
        action="cancel", order_id=200000), event_id=900, source_id=900, source_sequence=0,
        economic_at=20, available_at=20, received_at=20)
    return _base(quote=1010000, fx=(1, 10, 1), bindings=(_spot(0, 1), position, _spot(2, 2)),
        opportunities=opportunities, algorithm=_slicing(2, 10000, 1, 3),
        packages=PackageExecutionBundle(plans=(plan,), hedge_updates=updates),
        feedback=2, cancel=4, instruments=(FinancialInstrument(0, "0.0001"),),
        marks=marks, risk=risk, commands=(cancel,), grid=grid)


def _rejection():
    from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ExecutionAlgorithmObservation, ExecutionAlgorithmTask, ProfitTarget
    task = ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus="native",
        starts_at=0, submit_at=0, deadline_at=100, maximum_actions=6, command_id_base=10000,
        template=_command(10000, 77, 0, 1, 10, 100), policy=AlgorithmBracket(
            activation="incremental", oco="fill", source="last", stop_ticks=95,
            stop_limit_ticks=94, take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=4),)))
    observations = tuple(ExecutionAlgorithmObservation(event_id=500002+i, source_id=502,
        source_sequence=i, economic_at=at, available_at=at, received_at=at, symbol=0,
        source="last", price_ticks=p) for i, (at, p) in enumerate(((2, 110), (4, 90))))
    return _base(quote=2000, fx=(1, 100), bindings=(_spot(0, 1, quantum="1", lower=100),),
        opportunities=(_opportunity(500001, 501, 1, 0, 1, 1, 100, 10, 0),),
        algorithm=ExecutionAlgorithmBundle(tasks=(task,), observations=observations),
        as_of=100, quantum="1", grid=(1, 2, 4, 5, 99),
        balances=((0, 1, (0, 0, 0, 0, 0, 0, 0)),))


def build(case_id):
    """Fresh immutable inputs only; does not negotiate or invoke the wheel."""
    if type(case_id) is not str or case_id not in CASES:
        raise ValueError("COMBINED_CASE_NOT_SUPPORTED")
    design()
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    if case_id == "D01N":
        request = _rejection()
    elif case_id in ("D04", "D05"):
        request = _shared(case_id)
    elif case_id in ("D06", "D07"):
        request = _atomic(case_id)
    else:
        request = _hedge(case_id)
    envelope = FinancialExecutionRequestV1(financial=request)
    envelope.validate_components()
    return envelope


def identity(request):
    from quantbt.contracts._shared import canonical_json
    return hashlib.sha256(canonical_json(request).encode()).hexdigest()


def qualify_input(case_id, request):
    """Fail closed on every economic/clock/tree change, even unchanged counts."""
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    if type(request) is not FinancialExecutionRequestV1:
        raise ValueError("COMBINED_EXACT_ENVELOPE_REQUIRED")
    request.validate_components()
    wanted = build(case_id)
    if identity(request) != identity(wanted):
        raise ValueError("COMBINED_REQUEST_IDENTITY_CHANGED")
    return dict(case_id=case_id, design_sha256=DESIGN_SHA256,
                request_sha256=identity(request), native_execution_authorized=False)
