"""AG284 independent audit: Foreign principal & interest repayment across detached
checkpoint/restore boundaries (isolated & pooled-cross), including (1) baseline
regression, (2) NEW `H1b` splitting interest payment 704 (count=4) into TWO real
payments (704 count=2 @ t=30 under FX=1, FX shift to '2' @ t=31, 705 count=2 @ t=32
under FX=2) with restore BEFORE & AFTER Part 2 plus future-only FX shift control
('5' @ t=35), (3) per-wallet rounding regression, (4) stale foreign quote guard,
and (5) duplicate conflicting payment operation_id guard through session validation.

Hypotheses:
  - H1 [ENGINE] (regression, 2 cases): `_foreign_requests` two detached restores.
  - H1b [ENGINE] (new, 4 cases): cross in (False, True), future_fx_shift in (False, True).
    Independent oracle: debt=(20,20,4,4), fx_accrued=8, fx_paid=6 (2*1 + 2*2, NOT 4!),
    net_counts=[111, -99], baseline=818.0, nav=612.0 — IDENTICAL with/without future FX shift.
    Negative mutation (fx_paid=4) pinpoints 'fx_paid'.
  - H2 [ENGINE] (regression, 1 case): Scope rounding without double-rounding debt.
  - H3a [GUARD] (regression, 1 case): Stale foreign FX quote raises OutcomeUnavailable.
  - H3b [GUARD] (new, 1 case): Duplicate payment operation_id=704 with conflicting
    payload (count=3 vs 4) through NativeFinancialStreamSessionV2 raises ValueError
    matching 'conflicting event/operation ID in combined inputs'.

Seed: 20261284.
Route: recorded_reports foreign debt restore (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.outcome_source import OutcomeUnavailable
from tests.q12116.test_physical_imported_foreign_debt_restore import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _actions,
    _advance,
    _first_owner,
    _foreign_requests,
    _restore,
    _run,
    _through,
    _values,
)

SEED = 20261284


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("terminal_at", "net_counts", "metrics", "debt", "fx_accrued", "fx_paid", "baseline"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "cross"))
def test_ag284_h1_foreign_debt_two_detached_restores(request, cross: bool):
    prior, terminal, plan = _foreign_requests(cross)
    root, middle = (_through(terminal, at) for at in (17, 33))
    predecessor = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=predecessor)

    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        cp1 = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, cp1, config) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 2
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51, 703, 704))
        owner.append(middle, financial_clocks=clocks, expected_generation=0)
        assert _advance(owner) == [29, 30, 31, 33]
        cp2 = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, cp2, config) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 4
        owner.append(terminal, expected_generation=1)
        assert _advance(owner) == [36]
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))

    alpha, beta = _actions(result).values()
    scope = result.closed_outcomes(start_ns=23, end_ns=38)["closed_action"]
    got = {
        "terminal_at": [a["completion"]["terminal_at_ns"] for a in (alpha, beta)],
        "net_counts": [a["reporting_net_count"] for a in (alpha, beta)],
        "metrics": _values(result.closed_outcomes()["closed_action"]),
        "debt": alpha["native_debt_by_currency"][1],
        "fx_accrued": alpha["fx_basis_counts"]["accrued_interest_count"],
        "fx_paid": alpha["fx_basis_counts"]["paid_interest_count"],
        "baseline": scope["contract"]["baseline_equity"],
    }
    exp = {
        "terminal_at": [36, 33],
        "net_counts": [111, -99],
        "metrics": [2, 12, 12, 0.5],
        "debt": dict(borrowed_principal_count=20, repaid_principal_count=20, accrued_interest_count=4, paid_interest_count=4),
        "fx_accrued": 8,
        "fx_paid": 4,
        "baseline": 818,
    }
    assert _first_diff(got, exp) is None, (got, exp)

    _record({
        "test_id": request.node.nodeid,
        "round": "AG284",
        "kind": "regression",
        "tag": "ENGINE",
        "execution_source": "recorded_reports",
        "cross": cross,
        "fx_accrued": got["fx_accrued"],
        "fx_paid": got["fx_paid"],
        "baseline": got["baseline"],
    })


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "cross"))
@pytest.mark.parametrize("future_fx_shift", (False, True), ids=("no-future-fx", "future-fx-5"))
def test_ag284_h1b_split_two_payments_fx_shift_between_receipts(
    request, cross: bool, future_fx_shift: bool
):
    prior, terminal, plan = _foreign_requests(cross)
    tfin = terminal.financial
    op704 = next(op for op in tfin.operations if op.operation_id == 704)
    op704_p1 = replace(op704, payload=(0, 1, 2), economic_at=30, available_at=30)
    op705_p2 = replace(op704, operation_id=705, source_event_id=705, payload=(0, 1, 2), economic_at=32, available_at=32)
    new_ops = tuple(op704_p1 if op.operation_id == 704 else op for op in tfin.operations) + (op705_p2,)
    e602 = tfin.carry_bundle.events[1]
    fx_between = replace(e602, event_id=603, source_id=603, source_sequence=0, economic_at=31, available_at=31, received_at=None, reference="2", revision=4)
    evs = (*tfin.carry_bundle.events, fx_between)
    if future_fx_shift:
        fx_future = replace(e602, event_id=604, source_id=604, source_sequence=0, economic_at=35, available_at=35, received_at=None, reference="5", revision=5)
        evs = (*evs, fx_future)
    term2 = replace(terminal, financial=replace(tfin, operations=new_ops, carry_bundle=replace(tfin.carry_bundle, events=evs)))
    root = _through(term2, 17)
    mid1 = _through(term2, 31)  # BEFORE part 2, after part 1 (FX=1) & FX shift (FX=2)
    mid2 = _through(term2, 33)  # AFTER part 2 (FX=2)
    predecessor = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=predecessor)
    clocks_all = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51, 703, 704, 705))

    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        cp1 = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, cp1, config) as owner:
        owner.append(mid1, financial_clocks=clocks_all[:4], expected_generation=0)
        assert _advance(owner) == [29, 30, 31]
        cp2 = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, cp2, config) as owner:
        owner.append(mid2, financial_clocks=clocks_all, expected_generation=1)
        assert _advance(owner) == [33]
        cp3 = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, cp3, config) as owner:
        owner.append(term2, financial_clocks=clocks_all, expected_generation=2)
        assert _advance(owner) == [36, 38]
        res = owner.result(finalize=True).with_action_fx_basis((root, mid1, mid2, term2))

    alpha, beta = _actions(res).values()
    scope = res.closed_outcomes(start_ns=23, end_ns=38)["closed_action"]
    got = {
        "terminal_at": [a["completion"]["terminal_at_ns"] for a in (alpha, beta)],
        "net_counts": [a["reporting_net_count"] for a in (alpha, beta)],
        "metrics": _values(res.closed_outcomes()["closed_action"]),
        "debt": alpha["native_debt_by_currency"][1],
        "fx_accrued": alpha["fx_basis_counts"]["accrued_interest_count"],
        "fx_paid": alpha["fx_basis_counts"]["paid_interest_count"],
        "baseline": scope["contract"]["baseline_equity"],
    }
    exp = {
        "terminal_at": [38, 33],  # op705_p2 @ t=32 delivers receipt at 32 + 6 = 38
        "net_counts": [111, -99],
        "metrics": [2, 12, 12, 0.5],
        "debt": dict(borrowed_principal_count=20, repaid_principal_count=20, accrued_interest_count=4, paid_interest_count=4),
        "fx_accrued": 8,
        "fx_paid": 6,  # 2 * FX(1) + 2 * FX(2) == 6
        "baseline": 818.0,
    }
    assert _first_diff(got, exp) is None, (cross, future_fx_shift, got, exp)
    assert float(res.nav) == 612.0

    mut_pin = None
    if cross and not future_fx_shift:
        mut = deepcopy(got)
        mut["fx_paid"] = 4
        mut_pin = _first_diff(mut, exp)
        assert mut_pin == "fx_paid"

    _record({
        "test_id": request.node.nodeid,
        "round": "AG284",
        "kind": "new",
        "tag": "ENGINE",
        "execution_source": "recorded_reports",
        "cross": cross,
        "future_fx_shift": future_fx_shift,
        "fx_accrued": got["fx_accrued"],
        "fx_paid": got["fx_paid"],
        "baseline": got["baseline"],
        "nav": float(res.nav),
        "mut_pinpoint": mut_pin,
    })


def test_ag284_h2_scope_rounding_no_double_round_debt(request):
    prior, terminal, plan = _foreign_requests(False)
    source = _first_owner(prior, plan).with_action_fx_basis((prior,))
    data = terminal.financial
    at_scope, later = data.carry_bundle.events
    data = replace(data, carry_bundle=replace(data.carry_bundle, events=(replace(at_scope, reference="1.026"), later)))
    terminal = replace(terminal, financial=data)
    report = _run(terminal, plan).with_action_history(source).with_action_fx_basis(terminal)
    scope = report.closed_outcomes(start_ns=23, end_ns=38)["closed_action"]
    assert _values(scope) == [2, 12, 12, 0.5]
    assert scope["source"]["scope_opening_available_count"] == 436
    assert scope["source"]["scope_opening_reporting_debt_count"] == 24
    assert scope["contract"]["baseline_equity"] == 412
    _record({
        "test_id": request.node.nodeid,
        "round": "AG284",
        "kind": "regression",
        "tag": "ENGINE",
        "baseline": 412,
        "opening_debt": 24,
    })


def test_ag284_h3a_stale_foreign_quote_guard(request):
    prior, _, plan = _foreign_requests(False)
    values = prior.financial
    reporting, foreign = values.fx
    risk_bundle = values.order_bundle
    fx = (reporting, replace(foreign, maximum_age_ns=1))
    policy = replace(risk_bundle.initial_risk, frame=replace(risk_bundle.initial_risk.frame, fx=fx))
    after_interest = CarryEvent(740, "fx", (1, 100), 3, 3, 740, 0, reference="9", received_at=3, revision=2)
    carry = replace(values.carry_bundle, events=(after_interest,))
    prior = replace(prior, financial=replace(values, fx=fx, carry_bundle=carry, order_bundle=replace(risk_bundle, initial_risk=policy)))
    result = _first_owner(prior, plan)
    with pytest.raises(OutcomeUnavailable, match="FX fixing observation is stale at actual dispatch"):
        result.with_action_fx_basis((prior,))
    _record({
        "test_id": request.node.nodeid,
        "round": "AG284",
        "kind": "regression",
        "tag": "GUARD",
        "guard": "stale_foreign_quote",
    })


def test_ag284_h3b_duplicate_operation_id_guard(request):
    prior, terminal, plan = _foreign_requests(False)
    tfin = terminal.financial
    op704 = next(op for op in tfin.operations if op.operation_id == 704)
    bad_dup = replace(terminal, financial=replace(tfin, operations=(*tfin.operations, replace(op704, payload=(0, 1, 3)))))
    predecessor = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=predecessor)
    with pytest.raises(ValueError, match="conflicting event/operation ID in combined inputs"):
        with NativeFinancialStreamSessionV2(bad_dup, **config) as owner:
            _advance(owner)
    _record({
        "test_id": request.node.nodeid,
        "round": "AG284",
        "kind": "new",
        "tag": "GUARD",
        "guard": "conflicting_duplicate_operation_id",
    })
