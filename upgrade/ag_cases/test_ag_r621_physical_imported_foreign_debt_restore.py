"""AG621 independent audit: Physical imported foreign debt restore preserving
original fixings, per-owner FX rounding without double rounding debt, and
stale foreign quote guards!

Source fixture: `test_physical_imported_foreign_debt_restore.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (2 cases): `cross in (False, True)` on
    `foreign_principal_and_interest_keep_original_fixings_across_restore`
    verifying multi-hop checkpoint restore, `native_debt_by_currency`,
    `fx_basis_counts`, and scoped opening cash/debt/equity!
  - H1b [new, ENGINE] (2 cases): `cross in (False, True)` checking scoped
    outcomes at `start_ns=23, end_ns=38` vs `start_ns=34, end_ns=38`.
  - H2 [regression, ENGINE] (1 case):
    `scope_rounds_each_owners_net_foreign_cash_without_rounding_the_debt_twice`
    with `reference='1.026'`.
  - H3 [new, GUARD] (1 case):
    `stale_foreign_quote_does_not_reprice_accrued_interest_from_the_future`
    asserting `OutcomeUnavailable`.

Seed: 20261621.
Route: NativeFinancialStreamSessionV2 (recorded_reports + imported prefix).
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
from tests.q12116.test_physical_action_durable_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _advance,
)
from tests.q12116.test_physical_action_imported_receipts import _first_owner, _values
from tests.q12116.test_physical_action_receipts import _actions, _run
from tests.q12116.test_physical_imported_debt_restore import _restore, _through
from tests.q12116.test_physical_imported_foreign_debt_restore import _foreign_requests

SEED = 20261621


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG621",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_restore(cross: bool):
    prior, terminal, plan = _foreign_requests(cross)
    root, middle = (_through(terminal, at) for at in (17, 33))
    predecessor = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    cfg = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=predecessor)
    with NativeFinancialStreamSessionV2(root, **cfg) as owner:
        _advance(owner)
        root_cp = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, root_cp, cfg) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51, 703, 704))
        owner.append(middle, financial_clocks=clocks, expected_generation=0)
        assert _advance(owner) == [29, 30, 31, 33]
        mid_cp = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, mid_cp, cfg) as owner:
        owner.append(terminal, expected_generation=1)
        assert _advance(owner) == [36]
        return owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))


@pytest.mark.parametrize("cross", [False, True])
def test_ag621_h1a_foreign_debt_original_fixings(request, cross: bool):
    out = _run_restore(cross)
    alpha, beta = _actions(out).values()
    got = {
        "term_ns": [int(alpha["completion"]["terminal_at_ns"]), int(beta["completion"]["terminal_at_ns"])],
        "net": [int(alpha["reporting_net_count"]), int(beta["reporting_net_count"])],
        "debt": dict(alpha["native_debt_by_currency"][1]),
        "fx_accrued": int(alpha["fx_basis_counts"]["accrued_interest_count"]),
        "fx_paid": int(alpha["fx_basis_counts"]["paid_interest_count"]),
    }
    exp = {
        "term_ns": [36, 33],
        "net": [111, -99],
        "debt": {
            "borrowed_principal_count": 20,
            "repaid_principal_count": 20,
            "accrued_interest_count": 4,
            "paid_interest_count": 4,
        },
        "fx_accrued": 8,
        "fx_paid": 4,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["fx_accrued"] += 1
    assert _first_diff(mut, exp) == "root.fx_accrued"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross},
        "clock": {"hops": [17, 33, 38]},
        "got": got,
        "exp": exp,
        "fills": got["net"],
        "raw_row_count": len(got["net"]),
        "raw_total_lots": sum(abs(x) for x in got["net"]),
        "branch_evidence": {"mut_check": "root.fx_accrued"},
    })


@pytest.mark.parametrize("cross", [False, True])
def test_ag621_h1b_scoped_outcomes_after_restore(request, cross: bool):
    out = _run_restore(cross)
    s23 = out.closed_outcomes(start_ns=23, end_ns=38)["closed_action"]
    s34 = out.closed_outcomes(start_ns=34, end_ns=38)["closed_action"]
    got = {
        "s23_avail": int(s23["source"]["scope_opening_available_count"]),
        "s23_debt": int(s23["source"]["scope_opening_reporting_debt_count"]),
        "s23_eq": int(s23["contract"]["baseline_equity"]),
        "s34_vals": list(_values(s34)),
    }
    exp = {"s23_avail": 890, "s23_debt": 72, "s23_eq": 818, "s34_vals": [1.0, 111.0, 5.0, 1.0]}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["s23_eq"] += 1
    assert _first_diff(mut, exp) == "root.s23_eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross},
        "clock": {"windows": [[23, 38], [34, 38]]},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.s23_eq"},
    })


def test_ag621_h2_regression_owner_net_rounding(request):
    prior, terminal, plan = _foreign_requests(False)
    source = _first_owner(prior, plan).with_action_fx_basis((prior,))
    data = terminal.financial
    at_scope, later = data.carry_bundle.events
    data = replace(data, carry_bundle=replace(data.carry_bundle, events=(replace(at_scope, reference="1.026"), later)))
    terminal = replace(terminal, financial=data)
    report = _run(terminal, plan).with_action_history(source).with_action_fx_basis(terminal)
    scope = report.closed_outcomes(start_ns=23, end_ns=38)["closed_action"]
    got = {
        "avail": int(scope["source"]["scope_opening_available_count"]),
        "debt": int(scope["source"]["scope_opening_reporting_debt_count"]),
        "eq": int(scope["contract"]["baseline_equity"]),
    }
    exp = {"avail": 436, "debt": 24, "eq": 412}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"reference": "1.026"},
        "clock": {"regression": "owner_net_rounding"},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


def test_ag621_h3_stale_foreign_quote_guard(request):
    prior, _, plan = _foreign_requests(False)
    values = prior.financial
    reporting, foreign = values.fx
    risk_bundle = values.order_bundle
    fx = (reporting, replace(foreign, maximum_age_ns=1))
    policy = replace(risk_bundle.initial_risk, frame=replace(risk_bundle.initial_risk.frame, fx=fx))
    after_interest = CarryEvent(740, "fx", (1, 100), 3, 3, 740, 0, reference="9", received_at=3, revision=2)
    carry = replace(values.carry_bundle, events=(after_interest,))
    prior = replace(
        prior,
        financial=replace(values, fx=fx, carry_bundle=carry, order_bundle=replace(risk_bundle, initial_risk=policy)),
    )
    out = _first_owner(prior, plan)
    with pytest.raises(OutcomeUnavailable, match="FX fixing observation is stale at actual dispatch") as err:
        out.with_action_fx_basis((prior,))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"max_age_ns": 1},
        "clock": {"guard": "stale_fx_fixing"},
        "got": {"error": type(err.value).__name__},
        "exp": {"error": "OutcomeUnavailable"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "OutcomeUnavailable"},
    })
