"""Cold-only valuation controls; never a source/native execution certificate."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialPrice
from test_limited_packets import EXPECTED, UNITS, output, seal
from tools.q121_runtime.limited165 import cold, source_audit, valuation


def inputs(*, base=2, rate=None, events=(), status=None):
    value = output()
    n = value.native
    n.status = status or ("COMPLETE" if base == 0 or rate is not None else "UNPRICEABLE")
    n.carry_pending_events = n.carry_rejected = n.carry_shortfalls = 0
    n.carry_outstanding = []
    n.lifecycle_status = "NO_OUTSTANDING_OBLIGATIONS"
    n.carry_observations = len(events)
    n.carry_trace = np.array([[e.event_id, e.economic_at, e.available_at, -1, 1,
                              0, 0, 0, 1] for e in events], dtype="int64").reshape(-1)
    n.account_ids = np.array([0], dtype="uint32")
    n.balance_counts[7] = base
    n.nav = 798.0 + base * rate.value if rate is not None else 798.0 if base == 0 else None
    n.account_nav = np.array([n.nav or 0.0], dtype="float64")
    n.account_nav_valid = np.array([n.nav is not None], dtype="bool")
    n.valuation_issues = [] if n.nav is not None else ["MissingFx(CurrencyId(1))"]
    context = valuation.SpotValuationContext(UNITS,
        (FinancialPrice(1.0, 0, 0, maximum_age_ns=30), rate), tuple(events))
    return value, context


def event(*, kind="fx", at=20, economic=20, currency=1, value="100", age=10):
    return CarryEvent(101, kind, (currency, age if kind == "fx" else 2),
                      economic, at, 72, 0, received_at=at, reference=value)


def packet(value):
    from tools.q121_runtime.limited165.packets import ColdPacket
    return ColdPacket("a" * 64, {"complete_output": True},
                      NS(native=value.native, exception=None, capture_errors=[]))


def test_missing_fx_is_explicit_opt_in_and_does_not_rewrite_raw_status(tmp_path):
    value, context = inputs()
    _, _, saved = seal(tmp_path, value)
    with pytest.raises(ValueError, match="incomplete native status"):
        cold.validate_spot(saved, units=UNITS, expected_orders=EXPECTED)
    result = cold.validate_spot(saved, units=UNITS, expected_orders=EXPECTED, valuation_context=context)
    assert result["principal_counts"] == 200 and result["fee_counts"] == 2
    assert result["acquired_base_counts"] == 2 and saved.result.native.status == "UNPRICEABLE"
    witness = valuation.terminal_witness(saved, context)
    assert witness["status"] == "PASS_EXPECTED_UNAVAILABLE" and witness["nav"] is None
    assert witness["base_counts"] == 2 and witness["quote_counts"] == 798


@pytest.mark.parametrize("rate,base,expected", [(None, 0, 798.0),
    (FinancialPrice(100.0, 0, 0, maximum_age_ns=30), 2, 998.0)])
def test_valid_fx_or_zero_base_is_complete_and_independently_valued(rate, base, expected):
    value, context = inputs(base=base, rate=rate)
    result = valuation.terminal_witness(packet(value), context)
    assert result["status"] == "PASS" and result["nav"] == expected


@pytest.mark.parametrize("kind", ["missing", "stale", "invalidation"])
def test_missing_stale_and_committed_invalidation_are_distinct(kind):
    events = (event(kind="fx_invalidate"),) if kind == "invalidation" else ()
    rate = FinancialPrice(100.0, 0, 0, maximum_age_ns=29) if kind == "stale" else None
    value, context = inputs(rate=rate, events=events)
    value.native.status, value.native.nav = "UNPRICEABLE", None
    value.native.account_nav[:], value.native.account_nav_valid[:] = 0, False
    reason = "StaleFx" if kind == "stale" else "MissingFx"
    value.native.valuation_issues = [reason + "(CurrencyId(1))"]
    result = valuation.terminal_witness(packet(value), context)
    assert result["fx_reason"] == reason and result["committed_fx_observations"] == len(events)


def test_committed_positive_fx_at_freshness_equality_is_valid():
    value, context = inputs(events=(event(),))
    value.native.status, value.native.nav = "COMPLETE", 998.0
    value.native.account_nav[:], value.native.account_nav_valid[:] = 998, True
    value.native.valuation_issues = []
    assert valuation.terminal_witness(packet(value), context)["nav"] == 998.0


@pytest.mark.parametrize("field,change", [
    ("status", "INCOMPLETE"), ("status", "COMPLETE"), ("nav", 998.0),
    ("account_nav", np.array([998.0])), ("account_nav_valid", np.array([True])),
    ("account_ids", np.array([1], dtype="uint32")), ("carry_pending_events", 1),
    ("carry_outstanding", ["debt"]), ("lifecycle_status", "CARRY_INCOMPLETE"),
    ("carry_rejected", 1), ("carry_shortfalls", 1), ("carry_observations", 1),
    ("valuation_issues", ["MissingMark(InstrumentId(0))"]),
    ("balance_counts", np.array([798, 0, 0, 0, 1, 0, 0, 2, 0, 0, 0, 0, 0, 0], dtype="int64")),
])
def test_unpriceable_opt_in_never_accepts_incomplete_or_false_valuation(field, change):
    value, context = inputs()
    setattr(value.native, field, change)
    with pytest.raises(ValueError):
        valuation.terminal_witness(packet(value), context)


@pytest.mark.parametrize("field", ["exception", "capture_errors", "complete_output"])
def test_partial_custody_remains_failure(field):
    value, context = inputs()
    saved = packet(value)
    if field == "complete_output": saved.manifest[field] = False
    else: setattr(saved.result, field, {"error": "retained"})
    with pytest.raises(ValueError, match="custody"):
        valuation.terminal_witness(saved, context)


@pytest.mark.parametrize("base,rate", [(0, None),
    (2, FinancialPrice(100.0, 0, 0, maximum_age_ns=30))])
def test_zero_base_or_valid_fx_cannot_excuse_unpriceable(base, rate):
    value, context = inputs(base=base, rate=rate, status="UNPRICEABLE")
    with pytest.raises(ValueError, match="unexpected unpriceable"):
        valuation.terminal_witness(packet(value), context)


@pytest.mark.parametrize("fx", [event(at=31), event(at=20, economic=21),
    event(currency=0), event(value="0"), event(age=-1)])
def test_future_unknown_or_invalid_fx_never_authorizes_status(fx):
    value, context = inputs(events=(fx,))
    with pytest.raises(ValueError):
        valuation.terminal_witness(packet(value), context)


@pytest.mark.parametrize("damage", ["missing", "clock", "disposition", "duplicate"])
def test_declared_fx_must_match_actual_committed_trace(damage):
    value, context = inputs(events=(event(kind="fx_invalidate"),))
    trace = value.native.carry_trace
    if damage == "missing": value.native.carry_trace = trace[:0]
    elif damage == "clock": trace[2] += 1
    elif damage == "disposition": trace[8] = 3
    else: value.native.carry_trace = np.concatenate((trace, trace))
    with pytest.raises(ValueError, match="committed"):
        valuation.terminal_witness(packet(value), context)


@pytest.mark.parametrize("name,index", [("posting_counts", 0), ("report_fee_counts", 0)])
def test_valuation_permission_preserves_money_and_fee_checks(tmp_path, name, index):
    value, context = inputs()
    obj = value.native.order_execution if name.startswith("report_") else value.native
    getattr(obj, name)[index] += 1
    _, _, saved = seal(tmp_path, value)
    with pytest.raises(ValueError):
        cold.validate_spot(saved, units=UNITS, expected_orders=EXPECTED, valuation_context=context)


def test_source_checks_still_use_actual_fill_and_depletion_with_opt_in():
    from test_actual_source_audit import declared
    saved, args = declared()
    value, context = inputs(base=4)
    context = replace(context, units=replace(UNITS, symbol_id=0, horizon_ns=9),
                      opening_fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=9), None))
    value.native.order_execution = saved.result.native.order_execution
    saved.result.native = value.native
    with pytest.raises(ValueError, match="incomplete native status"):
        source_audit.audit_source_fills(saved, **args)
    result = source_audit.audit_source_fills(saved, **args, valuation_context=context)
    assert result["filled_lots"] == {11: 4}
    saved.result.native.order_execution.liquidity.level_values[0][2] = 5
    with pytest.raises(ValueError, match="consumption/mask"):
        source_audit.audit_source_fills(saved, **args, valuation_context=context)


def test_context_requires_same_account_currency_and_terminal_horizon():
    financial = NS(reporting_currency=0, accounts=(0,), as_of=30,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=30), None), carry_bundle=NS(events=()))
    before = deepcopy(financial)
    assert valuation.context_from_request(NS(financial=financial), UNITS).units == UNITS
    assert financial == before
    financial.as_of = 31
    with pytest.raises(ValueError, match="contract"):
        valuation.context_from_request(NS(financial=financial), UNITS)
