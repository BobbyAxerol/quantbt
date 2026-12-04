"""Three literal parent requests; construction never imports an account engine."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = ("G01", "G02", "G03")
WHEEL = ".maturin/q121-16-5/attempt-001/native-wheel-packet-a-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
WHEEL_SHA256 = "d1ef6d3d5656f08d70b2e58174a97e973694793d516799c416cd8c4f496b2eb7"
EXTENSION_SHA256 = "7123f2dcd68dd6f8fe00f5f3b62f8386abc7ef154360da8d04bdb8a83922f34f"


def identity(request):
    from quantbt.contracts._shared import canonical_json
    return sha256(canonical_json(request).encode()).hexdigest()


def golden(case):
    if case not in CASES:
        raise ValueError("unregistered Packet A literal")
    path = ROOT / "docs/upgrades/q121-16-5/parent_package_expected_traces.json"
    rows = json.loads(path.read_bytes())["cases"]
    return next(row for row in rows if row["id"] == {"G01": "P04", "G02": "P05", "G03": "P06"}[case])


def build(case, *, variant="literal", retention="audit"):
    from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
    from quantbt.core.financial_observations import FinancialObservationPlan
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.order_algorithms import (AlgorithmBracket, ExecutionAlgorithmBundle,
        ExecutionAlgorithmObservation, ExecutionAlgorithmTask, ProfitTarget)
    from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
    from quantbt.core.order_execution import (OrderExecutionBundle, OrderExecutionCommand,
        OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile)
    if case not in CASES or variant not in {"literal", "future", "default"}:
        raise ValueError("unregistered Packet A request")
    if retention not in {"score", "compact", "audit"}:
        raise ValueError("unregistered Packet A retention")
    command = OrderExecutionCommand(command_id=10000, order_id=10000, task_id=77,
        revision_id=1, action="place", account=0, symbol=0, side=1, style="limit",
        price_ticks=100, tif="gtc", demand_unit="lots", demand_count=10,
        reduce_only=False, post_only=False)
    task = ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus="native",
        starts_at=0, submit_at=0, deadline_at=100, maximum_actions=16,
        command_id_base=10000, template=command,
        policy=AlgorithmBracket(activation="incremental", oco="fill", source="last",
            stop_ticks=95, stop_limit_ticks=94, stop_expires_at=5 if case == "G02" else None,
            take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=4),)))
    observations = tuple(ExecutionAlgorithmObservation(event_id=500002+i,
        source_id=502, source_sequence=i, economic_at=at, available_at=at,
        received_at=at, symbol=0, source="last", price_ticks=price)
        for i, (at, price) in enumerate(((2, 110), (4, 90))))
    trades = ((1, 1, 100, 10),)
    if case == "G03":
        trades += ((3, -1, 110, 2), (5, -1, 94, 3))
    opportunities = tuple(OrderExecutionOpportunity(event_id=510001+i,
        source_id=511, source_sequence=i, economic_at=at, available_at=at,
        received_at=at, liquidity_id=i+1, symbol=0, side=side, price_ticks=price,
        lots=lots, role="taker", maximum_age_ns=0)
        for i, (at, side, price, lots) in enumerate(trades))
    responses = ()
    if case == "G01":
        responses = (OrderBusinessResponse(event_id=520001, source_id=521,
            source_sequence=0, command_id=10002, order_id=10002, revision_id=1,
            economic_at=5, effective_at=5, available_at=5, received_at=5,
            outcome="place_rejected"),)
    if case == "G03":
        responses = tuple(OrderBusinessResponse(event_id=520001+i, source_id=521,
            source_sequence=i, command_id=10003+i, order_id=10001+i, revision_id=1,
            economic_at=at, effective_at=at, available_at=at, received_at=at,
            outcome=outcome) for i, (at, outcome) in enumerate(
                ((6, "cancel_rejected"), (8, "cancel_accepted"))))
    if variant == "future":
        # Only facts strictly after the registered frontier change.
        observations += (ExecutionAlgorithmObservation(event_id=530001, source_id=531,
            source_sequence=0, economic_at=20, available_at=20, received_at=20,
            symbol=0, source="last", price_ticks=120),)
        opportunities += (OrderExecutionOpportunity(event_id=530002, source_id=532,
            source_sequence=0, economic_at=21, available_at=21, received_at=21,
            liquidity_id=100, symbol=0, side=-1, price_ticks=120, lots=10,
            role="taker", maximum_age_ns=0),)
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,
        maximum_orders=32, maximum_reports_per_order=32, maximum_commands_per_callback=16,
        submit_latency_ns=0, cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot",
            base=1, quote=0, price_quantum="1", quantity_quantum="1", minimum_lots=1,
            maximum_lots=100, minimum_quote_notional_count=0,
            lower_price_ticks=1, upper_price_ticks=125),),
        opportunities=opportunities,
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,), observations=observations),
        business_response_plan=None if variant == "default" else OrderBusinessResponsePlan(
            responses=responses, maximum_frontiers=128))
    request = FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")), operations=(),
        opening_balances=((0, 0, (2000, 0, 0, 0, 0, 0, 0)),
                          (0, 1, (0, 0, 0, 0, 0, 0, 0))),
        fx=(FinancialPrice(1, 0, 0, maximum_age_ns=1000),
            FinancialPrice(100, 0, 0, maximum_age_ns=1000)),
        as_of=100, reporting_currency=0, retention=retention, admission="model_proposal",
        order_bundle=orders, observation_plan=FinancialObservationPlan(opening_at=0,
            grid_times=(1, 2, 3, 4, 5, 6, 8, 20, 21, 99), maximum_snapshots=512))
    envelope = FinancialExecutionRequestV1(financial=request)
    envelope.validate_components()
    return envelope


def manifest():
    return tuple(dict(case=case, variant=variant, retention=retention,
        request_sha256=identity(build(case, variant=variant, retention=retention)),
        expected_golden=golden(case)["id"], native_execution_authorized=False)
        for case in CASES for variant, retention in (
            ("literal", "audit"), ("future", "audit"), ("default", "audit"),
            ("literal", "score"), ("literal", "compact")))
