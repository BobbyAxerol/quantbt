"""SOURCE-ONLY preparation for one existing FinancialReplayRequest TWAP policy.

This is not a simulator, constructor adapter, admission grant, or runtime proof.
The immutable canonical JSON below owns the fixed fixture; callers get detached
JSON-domain copies. A separately authorized future owner must construct the core
records bottom-up and use the existing transport, never execute this oracle.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
_ENGINE = "rust/crates/quantbt-engine/src/"
_PINS = (
    ("tools/q121_runtime/algorithm_measure.py", "4b09a6c114ecca9197bd34bd2acb7bb8b44a021bd00f4102ae05e6c209b5402d"),
    ("src/quantbt/core/financial_replay.py", "2c2b04d96829eeffc91954839a448e6f63633dbbd0390caa8bb3bc1ae2872614"),
    ("src/quantbt/core/order_execution.py", "f14127c871b3e971ed7a3c790b3740c052d7173ce9e6e7cec684ed3f68968ce2"),
    ("src/quantbt/core/order_algorithms.py", "17abb779dfe909141fcc2d9248d5e9ec982338e1742d53aef7b3f68112a20af3"),
    ("src/quantbt/core/liquidity_execution.py", "397802b6f40335cab6880f14224542a8e2e134a3e39dec9f1fd72741b494ee6e"),
    (_ENGINE + "orders/algorithms_v1/execution.rs", "4c424dedd5581397251882fc174fde394bbf801b495c4d19b41cc9b7c9f028b2"),
    (_ENGINE + "orders/algorithms_v1/state.rs", "04e77e3977ced485d2adf40404e81ce1fc9ce4f4f1bce5f4b3c5bbe8277a23a8"),
    (_ENGINE + "account/carry/orders/algorithms.rs", "4a54f1cae297789a9509ac3e1663d75fdc3a3cb223a379f4427b7c0579b14bee"),
    (_ENGINE + "account/carry/orders/scheduling.rs", "e6ce48ec91106b9b967980f17ad15ce460545b31fa9443f07d85904dfa05d60b"),
    (_ENGINE + "account/carry/orders/admission.rs", "85aed048f393ce0f561db17a12ad9f68907ef2cb55def3619ee8f81f2bfb7437"),
    (_ENGINE + "account/carry/orders/liquidity.rs", "44821e8d547dfaec658644acb6b80025ea3a5b1b6898a56598f613fa9b337991"),
    (_ENGINE + "account/carry/orders/emission.rs", "8fb82fca079ee93c77b5cee87e6012e727ccbacab7fd55805d207413ca2b08ae"),
    (_ENGINE + "orders/liquidity_v1/book.rs", "fa67050967c010973b4eaacde9f765190afe394ac827e945ed49751ebe322e53"),
    (_ENGINE + "account/carry/orders/financial.rs", "6e9e3dffc99bb94a40086a2349b8c40276fcd8c7b244f4e6107ee6ce3d1c7766"),
    (_ENGINE + "account/carry/orders/depth_fills.rs", "85e5ff6680c41b577accc1a5ab79df121f682263b86052cf4f89ec308e6e03be"),
    (_ENGINE + "orders/execution_v1/financial.rs", "8e5a86593789774a8a443cb4423fcfe4a3c5388b3b905b7053375e8281c90f35"),
    ("rust/native_event/src/order_output/algorithms.rs", "281ea6f0d0574d4cd776de88bcaf8d8430509ffd534fce445e11dbfaa02dc82b"),
    ("tests/algorithms_q12110/test_q12110_public.py", "c01a6ecae3d9be4bf49800f945848fded533119326a56bd8c75fefc6df4eeeef"),
)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _fixture():
    template = dict(command_id=100, action="place", order_id=100, task_id=77,
                    revision_id=1, account=0, symbol=0, side=1, style="market",
                    price_ticks=None, tif="gtc", expires_at=None,
                    demand_unit="lots", demand_count=5, reduce_only=False, post_only=False)
    task = dict(policy_id=1, profile_revision=1, locus="client", starts_at=2,
                submit_at=2, deadline_at=90, maximum_actions=32,
                command_id_base=1000, template=template,
                policy=dict(child_count=2, minimum_child_count=1, cadence_ns=5,
                            twap=True, reference=None, random_seed=None))
    events = []
    for index, at, bid, ask in ((1, 1, 99, 100), (2, 10, 110, 111), (3, 20, 104, 105)):
        events.append(dict(event_id=index, source_id=71, source_sequence=index,
                           economic_at=at, available_at=at, received_at=at,
                           symbol=0, epoch=1, sequence=index, kind="snapshot",
                           microstep=0, previous_sequence=None, reset=False,
                           trade_id=None, aggressor_side=None, price_ticks=None,
                           lots=None, bar_open_at=None,
                           levels=[dict(side=1, price_ticks=bid, lots=100),
                                   dict(side=-1, price_ticks=ask, lots=100)]))
    observations = [dict(event_id=100+i, source_id=72, source_sequence=i,
                         economic_at=at, available_at=at, received_at=at,
                         symbol=0, source="last", price_ticks=price, microstep=0)
                    for i, at, price in ((1, 10, 110), (2, 20, 104))]
    orders = dict(
        profile=dict(revision=1, maximum_orders=32, maximum_reports_per_order=64,
                     maximum_commands_per_callback=8, submit_latency_ns=0,
                     cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0,
                     report_mode="incremental"),
        instruments=[dict(symbol=0, definition_revision=1, kind="spot", base=1,
                          quote=0, instrument=None, price_quantum="1", quantity_quantum="1",
                          minimum_lots=1, maximum_lots=1000, minimum_quote_notional_count=0,
                          lower_price_ticks=1, upper_price_ticks=1000,
                          maker_fees=[], taker_fees=[])],
        scheduled_commands=[], opportunities=[], decision_times=[], started_at=0,
        maximum_events=65536, max_events_per_timestamp=4096, max_microstep=1024,
        initial_risk=None, risk_observation_plan=None, fee_profiles=[], definition_events=[],
        package_bundle=None, recorded_reports=[],
        liquidity_bundle=dict(profile=dict(revision=1, model_id=1, fidelity="synthetic",
                                           maximum_levels=10, maximum_age_ns=1000,
                                           participation_ppm=None), events=events),
        algorithm_bundle=dict(tasks=[task], observations=observations))
    request = dict(
        accounts=[0], currencies=[dict(quantum="1", rounding="half_even", principal_limit=0)
                                  for _ in range(2)],
        operations=[], as_of=100, reporting_currency=0,
        fx=[dict(value=value, economic_at=0, available_at=0, revision=0, maximum_age_ns=1000)
            for value in (1.0, 100.0)],
        instruments=[], opening_balances=[[0, 0, [20000, 0, 0, 0, 0, 0, 0]],
                                         [0, 1, [0, 0, 0, 0, 0, 0, 0]]],
        opening_positions=[], opening_reservations=[], opening_transfer_claims=[],
        marks=[], haircuts=[], locked_collateral=[], profile_revision=0,
        admission="model_proposal", retention="audit", maximum_operations=100000,
        carry_bundle=None, product_bundle=None, risk_request=None, observation_plan=None,
        order_bundle=orders)
    bindings = {
        "request": "financial_replay.FinancialReplayRequest",
        "request.currencies[]": "financial_replay.FinancialCurrency",
        "request.fx[]": "financial_replay.FinancialPrice",
        "request.order_bundle": "order_execution.OrderExecutionBundle",
        "request.order_bundle.profile": "order_execution.OrderExecutionProfile",
        "request.order_bundle.instruments[]": "order_execution.OrderExecutionInstrument",
        "request.order_bundle.liquidity_bundle": "liquidity_execution.LiquidityExecutionBundle",
        "request.order_bundle.liquidity_bundle.profile": "liquidity_execution.LiquidityExecutionProfile",
        "request.order_bundle.liquidity_bundle.events[]": "liquidity_execution.LiquidityExecutionEvent",
        "request.order_bundle.liquidity_bundle.events[].levels[]": "liquidity_execution.LiquidityExecutionLevel",
        "request.order_bundle.algorithm_bundle": "order_algorithms.ExecutionAlgorithmBundle",
        "request.order_bundle.algorithm_bundle.tasks[]": "order_algorithms.ExecutionAlgorithmTask",
        "request.order_bundle.algorithm_bundle.tasks[].template": "order_execution.OrderExecutionCommand",
        "request.order_bundle.algorithm_bundle.tasks[].policy": "order_algorithms.AlgorithmSlicing",
        "request.order_bundle.algorithm_bundle.observations[]": "order_algorithms.ExecutionAlgorithmObservation",
    }
    return dict(
        schema="quantbt.sourceprep.pexec.v1", status="PREPARED_SOURCE_ONLY",
        native_admission="NOT_AUTHORIZED", runtime_status="NOT_RUN", test_status="NOT_RUN",
        constructor_binding_version="quantbt.core.FinancialReplayRequest/order-algorithms-v1",
        constructor_bindings={path: "quantbt.core." + name for path, name in bindings.items()},
        schema_bindings=dict(financial_replay=1, order_execution=1, liquidity_execution=1,
                             order_algorithms=1),
        future_transport=dict(
            status="REQUIRES_SEPARATE_NATIVE_ADMISSION",
            collection_conversion="JSON arrays to immutable tuples, recursively; no coercion of scalars",
            init_false_fields="schema_version=1 on bundles/request; AlgorithmSlicing.kind=slicing; not kwargs",
            endpoint="quantbt.QuantBTEndpoint.event_driven",
            endpoint_kwargs=dict(input_mode="orders", backend="rust",
                                 accounting_backend="native_currency_v1", profile="audit"),
            call="endpoint.simulate(financial_request=constructed_request)",
            native_boundary="quantbt.core.financial_replay.native_financial_module; existing capability checks only"),
        units=dict(clock="signed UTC nanoseconds, synthetic 0..100 fixture",
                   quote_currency=0, base_currency=1, money_quantum="1", price_quantum="1",
                   quantity_quantum="1", fee_count=0, fees="explicit empty maker/taker fee rules",
                   nav="quote + base * declared FX(100), not the final ask or last observation"),
        requested_outputs=["fills", "commands", "orders", "balances", "nav", "parent_completion"],
        output_bindings=dict(
            fills="native.order_execution.report_* joined by array_schema; report_kind=3",
            commands="native.order_execution.command_* joined by array_schema",
            orders="native.order_execution.order_* joined by array_schema",
            balances="native.balance_keys + native.balance_counts (seven native buckets)",
            nav="result.nav",
            parent_completion="native.order_execution.algorithms: task_ids/task_values via array_schema; known_status/actual_status/reasons"),
        request=request,
        source_proof=dict(
            status="SOURCE_DERIVED_NOT_RUNTIME_CERTIFIED", sha256=dict(_PINS),
            facts=[
                "configure_algorithms starts a non-arrival-reference client task at starts_at=2",
                "slicing next_release starts at submit_at=2; fixed children are min(2, remaining)",
                "TWAP next slot is submit_at + (elapsed // cadence + 1) * cadence",
                "stage_actor_order_step adds submit latency=0; same-time generated actions use frontier.microstep+1",
                "accepted working commands schedule LiquidityMatch at their arrival timestamp",
                "market buy reads fresh opposite-side asks from the physical book; no bar inputs exist",
                "100 displayed ask lots exceed both first children; known snapshots change ask only at 10 and 20",
                "feedback receipt adds zero delay; filled terminal children release commitment before the next slot",
                "observation/book wakes at 10 cannot release before next_release=12",
                "five filled lots and zero committed lots yield Complete / KNOWN_TARGET_FILLED",
            ],
            release_fill_facts=[[2, 2, 100, 1], [7, 2, 100, 1], [12, 1, 111, 2]],
            timing_limit="Economic/available/received nanoseconds only; exact microstep and report/event IDs are not asserted"))


_FIXED_JSON = _canonical(_fixture())


def build_spec() -> dict:
    """Return a detached JSON-domain description, never a core/native object."""
    return json.loads(_FIXED_JSON)


def _json_domain(value, depth=0):
    if depth > 32:
        raise ValueError("spec exceeds JSON depth bound")
    if value is None or type(value) in (str, int, bool):
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list and len(value) <= 1024:
        for item in value:
            _json_domain(item, depth + 1)
        return
    if type(value) is dict and len(value) <= 1024 and all(type(key) is str for key in value):
        for item in value.values():
            _json_domain(item, depth + 1)
        return
    raise ValueError("spec must contain only bounded JSON-domain values")


def validate_spec(spec) -> None:
    """Fail closed on every deviation: this grant prepares exactly one request.

    Equality uses canonical JSON, so bool/int and float/int substitutions cannot
    pass Python's otherwise permissive numeric equality. No native validation is
    claimed; acceptance remains the future native owner's responsibility.
    """
    if type(spec) is not dict:
        raise ValueError("spec must be a JSON-domain dict")
    _json_domain(spec)
    encoded = _canonical(spec)
    if len(encoded) > 131072 or encoded != _FIXED_JSON:
        raise ValueError("unsupported mutation of the single fixed P-EXEC request/output/route contract")


def expected_trace(spec) -> dict:
    """Independent fixed-fact arithmetic, not a policy/matching/account engine.

    Source drift or unavailable proof produces HOLD with no guessed economics.
    This does not authorize future construction, simulation, or optimization.
    """
    validate_spec(spec)
    for relative, expected in _PINS:
        try:
            actual = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
        except OSError:
            return dict(status="HOLD", reason="SCHEDULING_SOURCE_UNAVAILABLE", source=relative,
                        runtime_status="NOT_RUN", native_admission="NOT_AUTHORIZED")
        if actual != expected:
            return dict(status="HOLD", reason="SOURCE_PROOF_CHANGED_REVIEW_REQUIRED", source=relative,
                        runtime_status="NOT_RUN", native_admission="NOT_AUTHORIZED")
    # These three facts are established above, not selected by a shadow engine.
    facts = spec["source_proof"]["release_fill_facts"]
    spent = sum(lots * price for _, lots, price, _ in facts)
    base = sum(lots for _, lots, _, _ in facts)
    cash = 20000 - spent
    fills = [dict(order_id=100+i, command_id=1000+i, task_id=77,
                  economic_at=at, available_at=at, received_at=at,
                  lots=lots, price_ticks=price, quote_count=lots*price,
                  fee_count=0, book_event_id=book)
             for i, (at, lots, price, book) in enumerate(facts)]
    return dict(
        status="EXPECTED_SOURCE_ONLY", runtime_status="NOT_RUN", test_status="NOT_RUN",
        native_admission="NOT_AUTHORIZED", oracle_basis="fixed source facts plus integer arithmetic; no native output",
        fills=fills,
        commands=[dict(command_id=row["command_id"], order_id=row["order_id"],
                       requested_at=row["economic_at"], arrival_at=row["economic_at"],
                       action="place", demand_unit="lots", demand_count=row["lots"])
                  for row in fills],
        command_count=3, fill_count=3, rejected_count=0, cancel_count=0,
        quote_spent_count=spent, fee_count=0, cash_count=cash, base_count=base,
        balance_rows=[[0, 0, [cash, 0, 0, 0, 0, 0, 0]], [0, 1, [base, 0, 0, 0, 0, 0, 0]]],
        nav_count=cash + 100*base, opening_nav_count=20000,
        parent_completion=dict(policy_id=1, task_id=77, status="Complete", reason="KNOWN_TARGET_FILLED",
                               knowledge="ActorKnown, not a native financial certificate",
                               completed_at_ns=12, target_count=5, filled_count=base,
                               actual_fill_lots=base, working_count=0, pending_count=0,
                               unreleased_count=0, terminal_unfilled_count=0),
        timing_limit=spec["source_proof"]["timing_limit"])
