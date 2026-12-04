"""Status: NOT_RUN. Authored audit/trace getters, NOT executed accounts.

These fixtures reuse literal page/funding helpers. The fake delegate calls no
engine: real prepare/complete binding APIs only validate its supplied facts.
Neither rates, prices, matching nor account state calculate the expected PnL.
"""

import builtins
from copy import deepcopy
from dataclasses import replace
from unittest.mock import Mock

import numpy as np
import pytest

from quantbt.backends import financial_replay_adapter as replay
from quantbt.core import financial_replay
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionInstrument,
    OrderExecutionProfile,
)
from quantbt.metrics.reporting import ledger as ledger_module

from .financial_order_outcome_report_fixture import OrderNativeDouble, order_rows
from .financial_outcome_report_fixture import (
    SyntheticCase,
    synthetic_request,
    synthetic_rows,
)
from .test_financial_funding_attribution import (
    _base,
    _case,
    _chronology,
    _entitlement,
    _funding_cash,
    _payment,
    _refresh,
    _trace,
)
from .test_financial_outcome_projection import CASES, _pages


LONG = "financial:0:0:1"
SHORT = "financial:0:0:2"
FUNDED_STATIC = "funded_static_linear_position_episode_v1"
FUNDED_ORDER = "funded_order_linear_position_episode_v1"
LOSS_FILLS = ((0, 0, 2, 0, 0, (3,)), (0, 2, 0, 0, -2000, (5,)))
SHORT_FILLS = ((0, 0, -2, 0, 0, (3,)), (0, -2, 0, 0, 500, (5,)))


def forbidden(*args, **kwargs):
    pytest.fail("funded source controls must not execute native/account/JIT work")


@pytest.fixture(autouse=True)
def no_financial_runtime(monkeypatch):
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "_quantbt_native",
            "quantbt_native",
            "numba",
            "optuna",
        }, "source-only test attempted native/JIT/optimizer import: " + name
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    monkeypatch.setattr(financial_replay, "native_financial_module", forbidden)
    monkeypatch.setattr(financial_replay, "run_financial_replay", forbidden)
    monkeypatch.setattr(replay, "run_financial_replay", forbidden)
    monkeypatch.setattr(ledger_module, "_compiled_streaks", forbidden)


def raw_funded_case(name="LONG_DEBIT"):
    """Return detached header, full unfiltered pages and nine-column facts."""
    if name == "LONG_DEBIT":
        case = _case(-17)
    elif name == "LOSS_IMPROVED":
        case = _case(17, transitions=LOSS_FILLS)
    elif name == "LOSS_TO_WIN":
        case = _case(2100, transitions=LOSS_FILLS)
    elif name == "WIN_TO_LOSS":
        case = _case(-2100)
    elif name == "SHORT_CREDIT":
        case = _case(17, transitions=SHORT_FILLS, lots=-2, requested=-999)
    elif name == "PARTIAL":
        case = _case(-23, transitions=CASES["A03"], boundary=21, lots=2)
    elif name == "LATE_PAY":
        case = _case(
            31,
            transitions=(*CASES["A02"], (0, 0, -3, 2000, 2000, ())),
            payment_at=80,
        )
    elif name == "LATE_ENTITLEMENT":
        case = _case(
            -31,
            transitions=CASES["A04"],
            entitlement_available=30,
        )
    elif name in {"PAID_ZERO", "FLAT_ZERO", "HIGH_IDS"}:
        options = (
            dict(amount=0)
            if name == "PAID_ZERO"
            else (
                dict(amount=0, transitions=(), lots=0)
                if name == "FLAT_ZERO"
                else dict(amount=-17, entitlement_id=1 << 63, payment_id=(1 << 64) - 1)
            )
        )
        case = _case(**options)
    elif name in {"REVISED_DEBIT", "REVISED_ZERO", "REVISED_CREDIT"}:
        metadata, rows, trace = _case(17)
        final, difference = {
            "REVISED_DEBIT": (-5, -22),
            "REVISED_ZERO": (0, -17),
            "REVISED_CREDIT": (21, 4),
        }[name]
        _funding_cash(metadata, rows, 301, difference, 60)
        rows["carry.funding_payments"][0].update(amount=final, revision=1)
        case = metadata, rows, (*trace, _trace(301, 60, 60, 2, difference))
    elif name == "REVERSAL":
        metadata, rows = _base(CASES["A04"])
        _entitlement(rows, 101, lots=2)
        _entitlement(rows, 102, lots=-1, requested=-999)
        _payment(rows, 201, 101, 17)
        _payment(rows, 202, 102, -9)
        _funding_cash(metadata, rows, 201, 17, 40)
        _funding_cash(metadata, rows, 202, -9, 41)
        case = (
            metadata,
            rows,
            (
                _trace(101, 15, 15, 2),
                _trace(102, 21, 21, -1, requested=-999),
                _trace(201, 40, 40, 2, 17),
                _trace(202, 41, 41, -1, -9, -999),
            ),
        )
    elif name == "ZERO_OPENING_BASELINE":
        metadata, rows = _base(
            ((0, 0, 2, 77, 77, (3,)), (0, 2, 0, 77, 2077, (5,))),
            instruments=(0, 1),
            opening_positions=((0, 0, 77), (1, 0, 13)),
        )
        _entitlement(rows)
        _payment(rows, amount=-17)
        _funding_cash(metadata, rows, 201, -17)
        case = (
            metadata,
            rows,
            (
                _trace(101, 15, 15, 2),
                _trace(201, 40, 40, 2, -17),
            ),
        )
    elif name == "ORDER_DEBIT":
        metadata, base_rows = _base()
        rows = order_rows()
        rows["carry.frontier"] = deepcopy(base_rows["carry.frontier"])
        _entitlement(rows, lots=2)
        rows["carry.entitlements"][0]["account"] = 7
        _payment(rows, amount=-17)
        operation = _funding_cash(metadata, rows, 201, -17)
        operation["account"] = 7
        rows["account.cash_postings"][-1]["account"] = 7
        case = (
            metadata,
            rows,
            (
                _trace(101, 15, 15, 2, account=7),
                _trace(201, 40, 40, 2, -17, account=7),
            ),
        )
    else:
        raise ValueError("unknown authored funded case: " + name)
    metadata, rows, trace = case
    _refresh(metadata, rows)
    metadata["sections"] = {section: len(values) for section, values in rows.items()}
    return metadata, rows, trace


def pages_and_chronology(raw):
    metadata, rows, trace = raw
    return _pages(metadata, rows), _chronology(
        trace, closing_ns=metadata["requested_as_of"]
    )


def readonly_trace(rows):
    flat = tuple(cell for row in rows for cell in row)
    # Immutable bytes owner also prevents making a supposedly readonly view writable.
    return np.frombuffer(np.array(flat, dtype=np.int64).tobytes(), dtype=np.int64)


class FundedNativeDouble(OrderNativeDouble):
    """Read-only raw fact getters, not an account, order session or engine."""

    def __init__(self, header, rows, trace, events, *, has_orders=False):
        super().__init__(header, rows, events)
        if not has_orders:
            self.order_execution = None
        self._trace_buffer = readonly_trace(trace)
        self._visited = len(trace)
        self.trace_calls = self.visited_calls = 0
        self.trace_error = self.visited_error = None
        self.on_trace = self.on_visited = None
        self.on_header = None

    @property
    def carry_trace(self):
        self.trace_calls += 1
        self.events.append("trace")
        if self.trace_error is not None:
            raise self.trace_error
        if self.on_trace is not None:
            self.on_trace(self)
        return self._trace_buffer

    @property
    def carry_visited(self):
        self.visited_calls += 1
        if self.visited_error is not None:
            raise self.visited_error
        if self.on_visited is not None:
            self.on_visited(self)
        return self._visited

    @carry_visited.setter
    def carry_visited(self, value):
        # The inherited getter fixture initializes a summary count here.
        self._visited = value

    def financial_audit_metadata_v1(self):
        if self.on_header is not None:
            self.on_header(self)
        return super().financial_audit_metadata_v1()


def _order_bundle():
    return OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=7,
            maximum_orders=4,
            maximum_reports_per_order=4,
            maximum_commands_per_callback=4,
            submit_latency_ns=0,
            cancel_latency_ns=0,
            amend_latency_ns=0,
            feedback_latency_ns=0,
        ),
        instruments=(
            OrderExecutionInstrument(
                symbol=0,
                definition_revision=7,
                kind="position",
                instrument=0,
                price_quantum="1",
                quantity_quantum="1",
                minimum_lots=1,
                maximum_lots=10,
                minimum_quote_notional_count=0,
            ),
        ),
        decision_times=(10, 20),
    )


def _carry_inputs(rows, trace):
    entitlements = {row["entitlement_id"]: row for row in rows["carry.entitlements"]}
    payments = {row["payment_id"]: row for row in rows["carry.funding_payments"]}
    events = []
    for index, fact in enumerate(trace):
        event = fact[0] & ((1 << 64) - 1)
        if event in entitlements:
            row = entitlements[event]
            kind, payload = (
                "funding_entitlement",
                (
                    row["account"],
                    row["instrument"],
                    row["requested_lots"],
                ),
            )
        elif event in payments:
            kind, payload = "funding_payment", (payments[event]["entitlement"],)
        else:
            # Only the single-payment revised fixtures declare this target.
            kind, payload = "funding_correction", (201,)
        events.append(
            CarryEvent(
                event_id=event,
                kind=kind,
                payload=payload,
                economic_at=fact[1],
                available_at=fact[2],
                source_id=700,
                source_sequence=index,
                reference="100",
                rate="0",
                revision=1 if kind == "funding_correction" else 0,
            )
        )
    return CarryBundle(events=tuple(events))


def make_funded_case(
    name="LONG_DEBIT",
    *,
    bound=True,
    page_rows=64,
    change_raw=None,
):
    header, rows, trace = raw_funded_case(name)
    order = name == "ORDER_DEBIT"
    if order:
        request = replace(
            synthetic_request(synthetic_rows("NO_TRADES")), order_bundle=_order_bundle()
        )
    else:
        request_rows = deepcopy(rows)
        request_rows["account.operations"] = [
            row for row in rows["account.operations"] if row["kind"] == "PositionFill"
        ]
        request = synthetic_request(request_rows)
        request = replace(
            request,
            opening_positions=tuple(
                (
                    row["account"],
                    row["instrument"],
                    row["lots"],
                    row["average_entry"],
                    row["realized_native_count"],
                )
                for row in rows["account.opening_positions"]
            ),
        )
    request = replace(request, carry_bundle=_carry_inputs(rows, trace))
    header["page_limits"]["page_rows"] = page_rows
    if change_raw is not None:
        changed = change_raw(header, rows, trace)
        if changed is not None:
            trace = changed
    header["sections"] = {section: len(values) for section, values in rows.items()}
    events = []
    before = prepare_financial_binding(request) if bound else None
    events.append("before" if bound else "free_adaptation")

    def fake_delegate(actual_request):
        assert actual_request is request
        events.append("fake_delegate")
        return FundedNativeDouble(header, rows, trace, events, has_orders=order)

    delegate = Mock(side_effect=fake_delegate)
    native = delegate(request)
    extra = (
        dict(
            engine_id="native_currency_order_events_v1",
            order_schema=1,
            algorithm_schema=None,
        )
        if order
        else None
    )
    result = replay.adapt_native_financial_result(
        request,
        native,
        execution_binding=before,
        extra_metadata=extra,
    )
    return SyntheticCase(request, result, native, delegate, events)
