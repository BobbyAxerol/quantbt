"""Frozen tiny FX controls; constructing inputs never imports the extension.

Quote quantum is 0.01, base quantum is 1. Buying one base at 100 costs
10,000 quote counts; the recorded 0.0004 fee is four quote counts.
These are synthetic recorded facts, not a liquidity or fee-calibration claim.
"""
from dataclasses import asdict, replace

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile,
)


FX_SOURCE = (1 << 53) + 17
FX_SEQUENCE = (1 << 53) + 31
REVOKE_ID = (1 << 53) + 101
RESTORE_ID = (1 << 53) + 102
EMPTY = (0, 0, 0, 0, 0, 0, 0)
GOLDEN_BALANCES = {(0, 0): (89996, 0, 0, 0, 0, 0, 0), (0, 1): (1, 0, 0, 0, 0, 0, 0)}

# Each row is one attempted compiled call, including rejected ingress.
MALFORMED_CASES = (
    ("bool_reason", "bare", "payload", (1, True)),
    ("float_asset", "envelope", "payload", (1.0, 5)),
    ("mutable_payload", "mapping", "payload", [1, 5]),
    ("reason_zero", "bare", "payload", (1, 0)),
    ("reason_six", "envelope", "payload", (1, 6)),
    ("unknown_asset", "mapping", "payload", (2, 5)),
    ("reporting_asset", "bare", "payload", (0, 5)),
    ("unused_rate", "envelope", "rate", "0.0"),
    ("unused_reference", "mapping", "reference", "0.0"),
    ("nonempty_fees", "bare", "fees", ((0, 1, 700),)),
    ("mutable_fees", "envelope", "fees", []),
)
PROVENANCE_CASES = ("old_quote", "source_changed", "sequence_reused", "revision_regressed", "event_conflict")
GOLDEN_CASES = (("score", "bare"), ("compact", "envelope"), ("audit", "mapping"))
COMPILED_OWNER_CASES = ("mutable_payload", "reason_zero", "nonempty_fees")
PUBLIC_CALL_LIMIT = 24


def revoked(**changes):
    return replace(CarryEvent(
        event_id=REVOKE_ID, kind="fx_invalidate", payload=(1, 5),
        economic_at=20, available_at=30, received_at=35,
        source_id=FX_SOURCE, source_sequence=FX_SEQUENCE, revision=2,
    ), **changes)


def restored(**changes):
    return replace(CarryEvent(
        event_id=RESTORE_ID, kind="fx", payload=(1, 1000), reference="101",
        economic_at=40, available_at=45, received_at=48,
        source_id=FX_SOURCE, source_sequence=FX_SEQUENCE + 1, revision=3,
    ), **changes)


def observation_plan():
    return FinancialObservationPlan(
        opening_at=0, grid_times=(4, 5, 29, 30, 44, 45, 50),
        capture_events=True, maximum_snapshots=32,
    )


def request(*, retention="audit", events=None, as_of=50, observations=True, **changes):
    fill = FinancialOperation(
        operation_id=1, source_event_id=1, kind="spot_fill", payload=(0, 1, 0, 1),
        economic_at=5, available_at=5, price="100", fees=((0, 4, 700),),
    )
    value = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("0.01"), FinancialCurrency("1", principal_limit=100)),
        operations=(fill,), as_of=as_of, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),
            FinancialPrice(100.0, 0, 0, maximum_age_ns=1000)),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle(
            events=(revoked(), restored()) if events is None else tuple(events),
            maximum_events=128, max_events_per_timestamp=32, max_microstep=16,
        ),
        retention=retention, maximum_operations=16,
        observation_plan=observation_plan() if observations else None,
    )
    return replace(value, **changes)


def transport(component, kind):
    if kind == "bare":
        return component
    envelope = FinancialExecutionRequestV1(financial=component)
    if kind == "envelope":
        return envelope
    if kind == "mapping":
        return {"schema_version": 1, "financial": component, "handshake": asdict(envelope.handshake)}
    raise ValueError("unregistered transport")


def malformed(case):
    case_id, kind, name, bad = case
    component = owner_request() if case_id in COMPILED_OWNER_CASES else request(events=(revoked(),), observations=False)
    value = transport(component, kind)
    # Bypass dataclass construction guards only to challenge the compiled reader.
    row = replace(component.carry_bundle.events[0], **{name: bad})
    object.__setattr__(component, "carry_bundle", replace(component.carry_bundle, events=(row,)))
    return value


def rejected_provenance(case):
    if case == "old_quote":
        bad = restored(economic_at=20)
    elif case == "source_changed":
        bad = restored(source_id=FX_SOURCE + 1)
    elif case == "sequence_reused":
        bad = restored(source_sequence=FX_SEQUENCE)
    elif case == "revision_regressed":
        bad = restored(revision=1)
    elif case == "event_conflict":
        bad = revoked(payload=(1, 4))
    else:
        raise ValueError("unregistered provenance defect")
    return request(events=(revoked(), bad))


def zero_and_debt_request():
    balances = tuple(
        row for account, base in ((0, EMPTY), (1, (10, 0, 0, 10, 0, 0, 0)), (2, (1, 0, 0, 0, 0, 0, 0)))
        for row in ((account, 0, (100000, 0, 0, 0, 0, 0, 0)), (account, 1, base))
    )
    return request(
        accounts=(0, 1, 2), operations=(), events=(revoked(),), as_of=35,
        opening_balances=balances,
        observation_plan=FinancialObservationPlan(
            opening_at=0, grid_times=(29, 30, 35), maximum_snapshots=16,
        ),
    )


def share_request():
    ratio = CarryEvent(
        event_id=200, kind="share_ratio", payload=(2, 1), rate="1.25",
        economic_at=2, available_at=2, received_at=3,
        source_id=88, source_sequence=1,
    )
    return request(
        operations=(), currencies=(FinancialCurrency("0.01"), FinancialCurrency("1"), FinancialCurrency("1")),
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),
            FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),
            FinancialPrice(125.0, 0, 0, maximum_age_ns=1000)),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)), (0, 2, (1, 0, 0, 0, 0, 0, 0))),
        events=(ratio, revoked(payload=(2, 5)), restored()),
    )


def owner_request():
    orders = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=2, maximum_reports_per_order=4,
            maximum_commands_per_callback=1, submit_latency_ns=0,
            cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0,
        ),
        instruments=(OrderExecutionInstrument(
            symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="0.01", quantity_quantum="1", minimum_lots=1,
            maximum_lots=2, minimum_quote_notional_count=0,
            lower_price_ticks=1, upper_price_ticks=12500,
        ),),
        decision_times=(4, 31, 49), maximum_events=128,
    )
    return request(order_bundle=orders)
