"""U06 modeled flat-quota requests; preparation only, never financial execution.

Import under the owner's source-contract PURE boundary, which bypasses eager
package exports while loading the real immutable core contracts.
"""
from dataclasses import replace

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialPrice,
    FinancialReplayRequest,
)

from .cases import PreparedCase, expected


DAY = 86_400_000_000_000
TERMS_ID = 606_000
ACCRUAL_IDS = (606_001, 606_002, 606_003)
BORROW_ID = 606_004
CONTRACT_REFS = (
    "docs/upgrades/q121-16-4/U04_U07_PREPARATION_ADMISSION.md",
    "docs/upgrades/q121-16-4/SUPPLEMENT_CONTRACTS.md#u06---free-quota-absolute-grace-and-rate-availability",
    "docs/upgrades/q121-05/carry_contracts.md#rates-and-debt",
    "src/quantbt/core/carry.py",
    "src/quantbt/core/financial_replay.py",
    "rust/native_event/src/carry_request.rs",
    "rust/crates/quantbt-engine/src/account/carry/math.rs",
    "rust/crates/quantbt-engine/src/account/carry/borrowing.rs",
    "rust/crates/quantbt-engine/src/account/carry/runtime.rs",
    "rust/crates/quantbt-engine/src/account/carry/types.rs",
    "rust/native_event/src/financial_output.rs",
    "rust/native_event/src/financial_replay.rs",
)


def _request() -> FinancialReplayRequest:
    # Terms and accruals have separate source streams: removing/delaying terms
    # must exercise missing terms, not an unrelated missing source predecessor.
    terms = CarryEvent(
        event_id=TERMS_ID,
        kind="borrow_terms",
        payload=(0, 0, DAY, 2_000, 10_000, 2 * DAY, 4 * DAY, 1),
        economic_at=0,
        available_at=0,
        received_at=0,
        source_id=606,
        source_sequence=0,
        rate="0.01",
        law="per_period",
    )
    accruals = tuple(
        CarryEvent(
            event_id=event_id,
            kind="accrue",
            payload=(0, 0, 0),
            economic_at=day * DAY,
            available_at=day * DAY,
            received_at=day * DAY + 7,
            source_id=607,
            source_sequence=day - 1,
            rate="0",
        )
        for day, event_id in enumerate(ACCRUAL_IDS, start=1)
    )
    return FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01", "half_even", principal_limit=20_000),),
        operations=(),
        as_of=3 * DAY,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=4 * DAY),),
        opening_balances=((0, 0, (15_000, 0, 0, 10_000, 0, 0, 0)),),
        admission="model_proposal",
        retention="audit",
        maximum_operations=8,
        carry_bundle=CarryBundle(
            events=(terms, *accruals),
            maximum_events=8,
            max_events_per_timestamp=2,
            max_microstep=1,
        ),
    )


def _with_terms(request, **changes):
    terms, *accruals = request.carry_bundle.events
    return replace(request, carry_bundle=replace(
        request.carry_bundle, events=(replace(terms, **changes), *accruals)))


def _daily_rows(principal, last_count):
    # carry_trace's eligible_count is the FULL principal, not principal-free.
    # Dispositions are Applied=0, Observation=1, Shortfall=2, Rejected=3.
    return (
        (TERMS_ID, 0, 0, 0, 0, 0, 0, 0, 1),
        (ACCRUAL_IDS[0], DAY, DAY, 0, 0, principal, 0, 0, 0),
        (ACCRUAL_IDS[1], 2 * DAY, 2 * DAY, 0, 0, principal, 0, 0, 0),
        (ACCRUAL_IDS[2], 3 * DAY, 3 * DAY, 0, 0, principal, last_count, 0, 0),
    )


def _case(key, request, rows, *, principal=10_000, interest=0,
          pending=0, failed_event=None, error=None):
    # Missing/stale/future terms are planned NATIVE_ERRORs, NOT structural
    # validation failures. A typed envelope walk cannot certify these outcomes.
    failure = None if error is None else {
        "exception_type": "ValueError",
        "message": f'InvalidInput("{error}"); failed_operation=Some({failed_event})',
        "failed_operation": failed_event,
        "uncertain_operation": None,
        "partial_attribute": "quantbt_financial_partial",
    }
    return PreparedCase(
        key="U06-" + key,
        tuple_id="U06",
        request=request,
        contract_refs=CONTRACT_REFS,
        expected_outcome="COMPLETE" if failure is None else "NATIVE_ERROR",
        expected_json=expected({
            "schema": "quantbt.q121164.u06.expected.v1",
            "native_execution": "NOT_RUN",
            "scope": "MODELED_FLAT_QUOTA_ABSOLUTE_GRACE_ONLY",
            "source_rate": "EXPLICIT_MODELED_DECIMAL_NOT_PROVIDER_DATA",
            "blocked_capabilities": [
                "nonlinear_rate_tiers", "rolling_quotas", "relative_per_loan_grace",
            ],
            "units": {"currency_quantum": "0.01", "time": "ns", "period_ns": DAY},
            "as_of": request.as_of,
            "status": "COMPLETE" if failure is None else "INCOMPLETE",
            "lifecycle_status": (
                "OUTSTANDING_OR_CENSORED" if failure is None else "CARRY_INCOMPLETE"
            ),
            "error": failure,
            "carry_trace_columns": [
                "event_id", "economic_at", "available_at", "account", "currency",
                "eligible_count", "booked_count", "requested_count", "disposition",
            ],
            "carry_trace": rows,
            "carry_visited": len(rows),
            "carry_observations": sum(row[8] == 1 for row in rows),
            "carry_rejected": sum(row[8] == 3 for row in rows),
            "carry_shortfalls": 0,
            "carry_pending_events": pending,
            # For errors these are committed PARTIAL counts, not a terminal NAV.
            "balance_counts": [15_000, 0, 0, principal, interest, 0, 0],
            "carry_liquidity": [[0, 0, 15_000, 0, 0, 0, principal, interest, 0, 0]],
        }),
    )


def cases() -> tuple[PreparedCase, ...]:
    """Return twelve bounded typed requests and independent literal expectations."""
    base = _request()
    rows = _daily_rows(10_000, 80)
    base_events = base.carry_bundle.events
    borrow = CarryEvent(
        event_id=BORROW_ID,
        kind="borrow",
        payload=(0, 0, 1),
        economic_at=DAY + 1,
        available_at=DAY + 1,
        received_at=DAY + 8,
        source_id=608,
        source_sequence=0,
        rate="0",
    )
    capacity = replace(base, carry_bundle=replace(
        base.carry_bundle, events=(*base_events[:2], borrow, *base_events[2:])))
    capacity_rows = (*rows[:2], (BORROW_ID, DAY + 1, DAY + 1, 0, 0, 0, 0, 1, 3), *rows[2:])
    result = [
        _case("quota-grace-daily", base, rows, interest=80),
        _case("grace-prefix", replace(base, as_of=2 * DAY), rows[:3], pending=1),
        # Capacity rejection completes normally and commits no borrow, even
        # during grace. The static limit is deliberately larger than capacity.
        _case("capacity-one-count", capacity, capacity_rows, interest=80),
    ]
    for amount, count in ((19, 0), (20, 0), (21, 1)):
        principal = amount * 100
        request = replace(base, opening_balances=(
            (0, 0, (15_000, 0, 0, principal, 0, 0, 0)),))
        result.append(_case(
            f"principal-{amount}", request, _daily_rows(principal, count),
            principal=principal, interest=count))

    zero = _with_terms(base, rate="0")
    small = replace(base, opening_balances=((0, 0, (15_000, 0, 0, 2_100, 0, 0, 0)),))
    minimum = _with_terms(small, rate="0.0001")
    no_minimum = _with_terms(
        minimum, payload=(*minimum.carry_bundle.events[0].payload[:7], 0))
    stale_zero = _with_terms(
        zero, payload=(0, 0, DAY, 2_000, 10_000, 2 * DAY, 2 * DAY, 1))
    missing = replace(base, carry_bundle=replace(base.carry_bundle, events=base_events[1:]))
    # Future-effective AND future-known terms cannot authorize an earlier
    # accrual. This is not unsupported forward-announcement/backfill semantics.
    future = _with_terms(base, economic_at=4 * DAY, available_at=4 * DAY, received_at=4 * DAY)
    result.extend((
        _case("explicit-zero", zero, _daily_rows(10_000, 0)),
        _case("positive-minimum", minimum, _daily_rows(2_100, 1), principal=2_100, interest=1),
        _case("minimum-disabled", no_minimum, _daily_rows(2_100, 0), principal=2_100),
        _case("stale-zero", stale_zero, _daily_rows(10_000, 0)[:3],
              failed_event=ACCRUAL_IDS[2], error="stale borrow rate"),
        _case("missing-terms", missing, (), pending=2,
              failed_event=ACCRUAL_IDS[0], error="missing borrow terms"),
        _case("future-terms", future, (), pending=3,
              failed_event=ACCRUAL_IDS[0], error="missing borrow terms"),
    ))
    return tuple(result)
