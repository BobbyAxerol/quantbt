"""PURE U06 preparation checks, run only by the owner's guarded serial worker."""
from dataclasses import FrozenInstanceError, fields, replace
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tools.q121_runtime.cold164 import oracles
from tools.q121_runtime.request164.boundary import RequestBoundary
from tools.q121_runtime.request164.cases import PreparedCase, expected
from tools.q121_runtime.request164.u06 import (
    ACCRUAL_IDS, BORROW_ID, CONTRACT_REFS, DAY, TERMS_ID, cases,
)


def _index():
    return {case.key.removeprefix("U06-"): case for case in cases()}


def _changed(left, right):
    return {field.name for field in fields(left)
            if getattr(left, field.name) != getattr(right, field.name)}


def _replace_event(request, index, **changes):
    events = request.carry_bundle.events
    return replace(request, carry_bundle=replace(
        request.carry_bundle,
        events=(*events[:index], replace(events[index], **changes), *events[index + 1:]),
    ))


def test_twelve_deterministic_immutable_source_cases():
    prepared = cases()
    assert type(prepared) is tuple and len(prepared) == 12
    assert prepared == cases()
    assert len({case.key for case in prepared}) == 12
    assert {case.key for case in prepared} == {
        "U06-" + name for name in (
            "quota-grace-daily", "grace-prefix", "capacity-one-count",
            "principal-19", "principal-20", "principal-21", "explicit-zero",
            "positive-minimum", "minimum-disabled", "stale-zero", "missing-terms",
            "future-terms",
        )
    }
    for case in prepared:
        assert type(case) is PreparedCase and case.tuple_id == "U06"
        assert case.contract_refs == CONTRACT_REFS
        assert case.expected_json == expected(json.loads(case.expected_json))
        assert type(case.request) is FinancialReplayRequest
        assert type(case.request.carry_bundle) is CarryBundle
        assert all(type(event) is CarryEvent for event in case.request.carry_bundle.events)
        FinancialExecutionRequestV1(financial=case.request).validate_components()
        with pytest.raises(FrozenInstanceError):
            case.request.as_of = 0
        with pytest.raises(FrozenInstanceError):
            case.request.carry_bundle.events[0].rate = "999"
        value = case.expected
        value["carry_trace"].append(["not shared"])
        assert case.expected == json.loads(case.expected_json)


def test_exact_payload_units_limits_and_no_other_execution_components():
    request = _index()["quota-grace-daily"].request
    assert request.accounts == (0,) and request.reporting_currency == 0
    assert request.currencies == (FinancialCurrency("0.01", "half_even", 20_000),)
    assert request.opening_balances == ((0, 0, (15_000, 0, 0, 10_000, 0, 0, 0)),)
    assert request.carry_bundle.events[0].payload == (
        0, 0, DAY, 2_000, 10_000, 2 * DAY, 4 * DAY, 1,
    )
    assert request.carry_bundle.events[0].rate == "0.01"
    for case in cases():
        request = case.request
        assert request.schema_version == request.carry_bundle.schema_version == 1
        assert request.retention == "audit" and request.admission == "model_proposal"
        assert request.maximum_operations == request.carry_bundle.maximum_events == 8
        assert request.carry_bundle.max_events_per_timestamp == 2
        assert request.carry_bundle.max_microstep == 1
        assert request.carry_bundle.correction_policy == "retain_observed_entitlement_v1"
        assert request.as_of in (2 * DAY, 3 * DAY)
        assert request.operations == request.instruments == request.opening_positions == ()
        assert request.opening_reservations == request.opening_transfer_claims == ()
        assert request.marks == request.haircuts == request.locked_collateral == ()
        assert request.product_bundle is request.risk_request is request.order_bundle is None
        assert request.observation_plan is None and request.profile_revision == 0
        assert request.fx[0].value == 1.0
        assert request.fx[0].economic_at == request.fx[0].available_at == 0
        assert request.fx[0].maximum_age_ns == 4 * DAY
        assert request.fx[0].revision == 0
        envelope = FinancialExecutionRequestV1(financial=request)
        assert set(envelope.handshake.required_capabilities) == {
            "financial_envelope_v1", "financial_account_v1", "financial_carry_v1",
        }


def test_exact_ids_source_streams_and_all_three_clocks():
    for case in cases():
        seen, streams = set(), set()
        for event in case.request.carry_bundle.events:
            assert 0 < event.event_id < 2**58 and event.event_id not in seen
            seen.add(event.event_id)
            assert (event.source_id, event.source_sequence) not in streams
            streams.add((event.source_id, event.source_sequence))
            assert event.microstep == event.revision == 0
            assert event.causes == event.fees == ()
            assert event.reference == "0" and event.law == "per_period"
            assert event.economic_at == event.available_at <= event.received_at
            if event.kind == "borrow_terms":
                assert (event.event_id, event.source_id, event.source_sequence) == (TERMS_ID, 606, 0)
                time = 4 * DAY if case.key == "U06-future-terms" else 0
                assert event.economic_at == event.available_at == event.received_at == time
            elif event.kind == "accrue":
                day = ACCRUAL_IDS.index(event.event_id) + 1
                assert event.payload == (0, 0, 0) and event.rate == "0"
                assert event.source_id == 607 and event.source_sequence == day - 1
                assert event.economic_at == day * DAY
                assert event.received_at == day * DAY + 7
            else:
                assert event.kind == "borrow" and event.event_id == BORROW_ID
                assert event.payload == (0, 0, 1) and event.rate == "0"
                assert (event.source_id, event.source_sequence) == (608, 0)
                assert event.economic_at == DAY + 1 and event.received_at == DAY + 8


@pytest.mark.parametrize("name,principal,increments", [
    ("quota-grace-daily", 10_000, (0, 0, 80)),
    ("principal-19", 1_900, (0, 0, 0)),
    ("principal-20", 2_000, (0, 0, 0)),
    ("principal-21", 2_100, (0, 0, 1)),
    ("explicit-zero", 10_000, (0, 0, 0)),
    ("positive-minimum", 2_100, (0, 0, 1)),
    ("minimum-disabled", 2_100, (0, 0, 0)),
])
def test_literal_expected_counts_match_independent_exact_law(name, principal, increments):
    case = _index()[name]
    terms = case.request.carry_bundle.events[0]
    _, _, period, free, capacity, grace, age, minimum = terms.payload
    actual = tuple(oracles.per_period_interest_counts(
        principal=principal, free=free, rate=terms.rate,
        start=day * DAY, end=(day + 1) * DAY, period=period,
        grace_until=grace, terms_available=terms.available_at,
        maximum_age=age, minimum=minimum, rounding="nearest_even",
    ) for day in range(3))
    assert actual == increments
    assert capacity == 10_000
    assert case.expected["carry_trace"] == [
        [TERMS_ID, 0, 0, 0, 0, 0, 0, 0, 1],
        *[[event_id, day * DAY, day * DAY, 0, 0, principal, count, 0, 0]
          for day, (event_id, count) in enumerate(zip(ACCRUAL_IDS, increments), start=1)],
    ]
    assert case.expected["balance_counts"] == [15_000, 0, 0, principal, sum(increments), 0, 0]
    assert case.expected["carry_liquidity"] == [
        [0, 0, 15_000, 0, 0, 0, principal, sum(increments), 0, 0],
    ]
    assert case.expected_outcome == case.expected["status"] == "COMPLETE"
    assert case.expected["error"] is None
    assert case.expected["carry_visited"] == 4
    assert case.expected["carry_observations"] == 1
    assert case.expected["carry_rejected"] == case.expected["carry_pending_events"] == 0


def test_minimum_only_raises_positive_eligible_interest():
    # (21-20)*0.0001 = 0.0001 currency = 0.01 counts, below half a cent.
    assert Fraction(2_100 - 2_000) * Fraction("0.0001") == Fraction(1, 100)
    assert oracles.book_count("0.0001", "0.01", rounding="nearest_even") == 0
    index = _index()
    enabled, disabled = index["positive-minimum"], index["minimum-disabled"]
    assert _changed(enabled.request, disabled.request) == {"carry_bundle"}
    assert _changed(enabled.request.carry_bundle.events[0], disabled.request.carry_bundle.events[0]) == {"payload"}
    assert enabled.request.carry_bundle.events[0].payload[:-1] == disabled.request.carry_bundle.events[0].payload[:-1]
    assert enabled.request.carry_bundle.events[1:] == disabled.request.carry_bundle.events[1:]
    assert enabled.expected["carry_trace"][:3] == disabled.expected["carry_trace"][:3]
    assert enabled.expected["carry_trace"][3][6] == 1
    assert disabled.expected["carry_trace"][3][6] == 0
    for name in ("principal-19", "principal-20", "explicit-zero"):
        assert index[name].request.carry_bundle.events[0].payload[-1] == 1
        assert all(row[6] == 0 for row in index[name].expected["carry_trace"])


def test_prefix_and_capacity_rejection_are_consumed_during_absolute_grace():
    index = _index()
    base, prefix, capacity = (index[name] for name in (
        "quota-grace-daily", "grace-prefix", "capacity-one-count"))
    assert _changed(base.request, prefix.request) == {"as_of"}
    assert prefix.expected["carry_trace"] == base.expected["carry_trace"][:3]
    assert prefix.expected["balance_counts"] == [15_000, 0, 0, 10_000, 0, 0, 0]
    assert prefix.expected["carry_pending_events"] == 1
    assert base.expected["carry_trace"][3][6] == 80
    assert _changed(base.request, capacity.request) == {"carry_bundle"}
    events = capacity.request.carry_bundle.events
    assert (*events[:2], *events[3:]) == base.request.carry_bundle.events
    assert events[2].available_at < 2 * DAY
    assert capacity.request.currencies[0].principal_limit > 10_001
    assert not oracles.within_borrow_capacity(10_000, 1, 10_000)
    assert oracles.within_borrow_capacity(9_999, 1, 10_000)
    trace = capacity.expected["carry_trace"]
    assert trace[:2] == base.expected["carry_trace"][:2]
    assert trace[2] == [BORROW_ID, DAY + 1, DAY + 1, 0, 0, 0, 0, 1, 3]
    assert trace[3:] == base.expected["carry_trace"][2:]
    assert capacity.expected_outcome == "COMPLETE"
    assert capacity.expected["carry_rejected"] == 1
    assert capacity.expected["carry_visited"] == 5
    assert capacity.expected["balance_counts"] == base.expected["balance_counts"]
    assert capacity.expected["carry_liquidity"] == base.expected["carry_liquidity"]


def test_principal_and_rate_mutations_have_narrow_request_scope():
    index = _index()
    base = index["quota-grace-daily"].request
    for amount in (19, 20, 21):
        changed = index[f"principal-{amount}"].request
        assert _changed(base, changed) == {"opening_balances"}
        assert changed.opening_balances[0][2] == (15_000, 0, 0, amount * 100, 0, 0, 0)
    zero = index["explicit-zero"].request
    assert _changed(base, zero) == {"carry_bundle"}
    assert _changed(base.carry_bundle.events[0], zero.carry_bundle.events[0]) == {"rate"}
    assert base.carry_bundle.events[1:] == zero.carry_bundle.events[1:]
    assert index["quota-grace-daily"].expected["carry_trace"][:3] == index["explicit-zero"].expected["carry_trace"][:3]
    assert index["quota-grace-daily"].expected["carry_trace"][3][6] == 80
    assert index["explicit-zero"].expected["carry_trace"][3][6] == 0


@pytest.mark.parametrize("name,failed_id,reason,pending", [
    ("stale-zero", ACCRUAL_IDS[2], "stale borrow rate", 0),
    ("missing-terms", ACCRUAL_IDS[0], "missing borrow terms", 2),
    ("future-terms", ACCRUAL_IDS[0], "missing borrow terms", 3),
])
def test_planned_errors_are_structurally_valid_not_observed_rejections(name, failed_id, reason, pending):
    case = _index()[name]
    # Structural admission checks types, not carry freshness or authorization.
    FinancialExecutionRequestV1(financial=case.request).validate_components()
    value = case.expected
    assert case.expected_outcome == "NATIVE_ERROR" and value["native_execution"] == "NOT_RUN"
    assert value["status"] == "INCOMPLETE" and value["lifecycle_status"] == "CARRY_INCOMPLETE"
    assert value["error"] == {
        "exception_type": "ValueError",
        "message": f'InvalidInput("{reason}"); failed_operation=Some({failed_id})',
        "failed_operation": failed_id,
        "uncertain_operation": None,
        "partial_attribute": "quantbt_financial_partial",
    }
    assert value["carry_pending_events"] == pending
    assert failed_id not in [row[0] for row in value["carry_trace"]]
    assert value["carry_rejected"] == 0
    assert value["balance_counts"] == [15_000, 0, 0, 10_000, 0, 0, 0]
    assert value["carry_liquidity"] == [[0, 0, 15_000, 0, 0, 0, 10_000, 0, 0, 0]]


def test_stale_zero_has_fresh_unchanged_prefix_and_exact_freshness_boundary():
    index = _index()
    zero, stale = index["explicit-zero"], index["stale-zero"]
    assert _changed(zero.request, stale.request) == {"carry_bundle"}
    fresh_terms, stale_terms = (case.request.carry_bundle.events[0] for case in (zero, stale))
    assert _changed(fresh_terms, stale_terms) == {"payload"}
    assert stale_terms.payload == (*fresh_terms.payload[:6], 2 * DAY, 1)
    assert zero.request.carry_bundle.events[1:] == stale.request.carry_bundle.events[1:]
    assert stale.expected["carry_trace"] == zero.expected["carry_trace"][:3]
    arguments = dict(principal=10_000, free=2_000, rate="0", period=DAY,
                     grace_until=2 * DAY, terms_available=0, maximum_age=2 * DAY,
                     minimum=1, rounding="nearest_even")
    assert oracles.per_period_interest_counts(start=DAY, end=2 * DAY, **arguments) == 0
    with pytest.raises(ValueError, match="missing/future/stale"):
        oracles.per_period_interest_counts(start=2 * DAY, end=3 * DAY, **arguments)


def test_missing_and_future_terms_do_not_acquire_implicit_zero_permission():
    index = _index()
    base, missing, future = (index[name].request for name in (
        "quota-grace-daily", "missing-terms", "future-terms"))
    assert _changed(base, missing) == _changed(base, future) == {"carry_bundle"}
    assert missing.carry_bundle.events == base.carry_bundle.events[1:]
    assert future.carry_bundle.events[1:] == base.carry_bundle.events[1:]
    assert _changed(base.carry_bundle.events[0], future.carry_bundle.events[0]) == {
        "economic_at", "available_at", "received_at",
    }
    assert future.carry_bundle.events[0].available_at > future.as_of
    assert future.carry_bundle.events[0].source_id != future.carry_bundle.events[1].source_id
    for name in ("missing-terms", "future-terms"):
        assert index[name].expected["carry_trace"] == []
        assert index[name].expected["carry_visited"] == 0
    # The API default is a typed explicit zero, never evidence of provider data.
    assert CarryEvent.__dataclass_fields__["rate"].default == "0"
    assert oracles.provider_rate("0") == 0
    with pytest.raises(ValueError, match="provider rate unavailable"):
        oracles.provider_rate(None)
    with pytest.raises(ValueError, match="missing/future/stale"):
        oracles.per_period_interest_counts(
            principal=10_000, free=2_000, rate="0.01", start=0, end=DAY,
            period=DAY, grace_until=2 * DAY, terms_available=4 * DAY,
            maximum_age=4 * DAY, minimum=1, rounding="nearest_even",
        )


@pytest.mark.parametrize("field,value", [
    ("payload", (0, 0, True)), ("payload", [0, 0, 0]),
    ("rate", None), ("rate", 0.0), ("received_at", "0"),
    ("economic_at", True), ("source_sequence", False),
    ("causes", []), ("fees", []),
])
def test_structural_mutations_fail_the_real_typed_envelope(field, value):
    request = _replace_event(_index()["quota-grace-daily"].request, 1, **{field: value})
    with pytest.raises(ContractError, match="INVALID_FINANCIAL_COMPONENT"):
        FinancialExecutionRequestV1(financial=request).validate_components()


def test_mutable_bundle_and_opening_width_are_structural_errors():
    request = _index()["quota-grace-daily"].request
    mutations = (
        replace(request, carry_bundle=replace(request.carry_bundle, events=list(request.carry_bundle.events))),
        replace(request, opening_balances=((0, 0),)),
    )
    for changed in mutations:
        with pytest.raises(ContractError, match="INVALID_FINANCIAL_COMPONENT"):
            FinancialExecutionRequestV1(financial=changed).validate_components()


def test_schema_validation_does_not_claim_economic_or_tier_support():
    request = _replace_event(_index()["quota-grace-daily"].request, 0, law="tiered")
    # A string-typed law can pass structural validation; no such native case
    # is admitted here, and the independent registered flat-law oracle refuses it.
    FinancialExecutionRequestV1(financial=request).validate_components()
    with pytest.raises(ValueError, match="unsupported borrowing law"):
        oracles.per_period_interest_counts(
            principal=10_000, free=2_000, rate="0.01", start=2 * DAY, end=3 * DAY,
            period=DAY, grace_until=2 * DAY, terms_available=0,
            maximum_age=4 * DAY, minimum=1, rounding="nearest_even", law="tiered",
        )
    for case in cases():
        value = case.expected
        assert value["native_execution"] == "NOT_RUN"
        assert value["blocked_capabilities"] == [
            "nonlinear_rate_tiers", "rolling_quotas", "relative_per_loan_grace",
        ]
        assert value["scope"] == "MODELED_FLAT_QUOTA_ABSOLUTE_GRACE_ONLY"
        assert value["source_rate"] == "EXPLICIT_MODELED_DECIMAL_NOT_PROVIDER_DATA"
        assert value["units"] == {"currency_quantum": "0.01", "time": "ns", "period_ns": DAY}
        assert value["as_of"] == case.request.as_of
        assert value["carry_trace_columns"] == [
            "event_id", "economic_at", "available_at", "account", "currency",
            "eligible_count", "booked_count", "requested_count", "disposition",
        ]


def test_preparation_does_not_load_endpoint_backend_or_native():
    root = Path(__file__).resolve().parents[2]
    boundary = next((finder for finder in sys.meta_path if isinstance(finder, RequestBoundary)), None)
    if boundary is None:
        probe = """
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from tools.q121_runtime.request164.boundary import RequestBoundary

boundary = RequestBoundary(root)
boundary.install()
from tools.q121_runtime.request164.u06 import cases

count = len(cases())
print(json.dumps((list(sys.modules), cases.__code__.co_filename, count, boundary.report())))
"""
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", probe, str(root)],
            cwd=root, capture_output=True, text=True, timeout=15,
        )
        assert result.returncode == 0, result.stderr
        modules, origin, count, report = json.loads(result.stdout)
    else:
        # The owner's qualification worker is already cold and forbids subprocesses.
        count = len(cases())
        modules, origin, report = sys.modules, cases.__code__.co_filename, boundary.report()

    roots = ("_quantbt_native", "quantbt_native", "quantbt.endpoint", "quantbt.backends", "quantbt.engines")
    assert not [name for name in modules
                if any(name == root or name.startswith(root + ".") for root in roots)]
    assert Path(origin) == root / "tools/q121_runtime/request164/u06.py"
    assert count == 12
    assert report["status"] == "PASS_CONTRACT_ONLY_BOUNDARY"
    assert report["violations"] == []
    assert report["native_execution_authorized"] is False
    assert report["package_startup"] == "NAMESPACE_ONLY_NO_INIT"
    assert {
        "quantbt.core.carry", "quantbt.core.financial_replay",
        "quantbt.core.financial_observations", "quantbt.core.product_lifecycle",
    } <= report["loaded_source_modules"].keys()
