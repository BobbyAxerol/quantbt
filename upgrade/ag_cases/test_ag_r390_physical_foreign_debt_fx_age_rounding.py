"""AG390. Test stale interest fixings and owner balances at two non-tie rates.\nThe separate scope FX tests cover half-even ties."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal, ROUND_HALF_UP
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.outcome_source import OutcomeUnavailable
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_physical_action_imported_receipts import _first_owner, _values
from tests.q12116.test_physical_action_receipts import _actions, _run
from tests.q12116.test_physical_imported_debt_restore import _restore, _through
from tests.q12116.test_physical_imported_foreign_debt_restore import _foreign_requests

SEED = 20261390


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("scope_fx", ["1.024", "1.026"])
def test_ag390_h1_owner_rounding_and_foreign_debt_fixings(request, cross: bool, scope_fx: str):
    prior, terminal, plan = _foreign_requests(cross)
    source = _first_owner(prior, plan).with_action_fx_basis((prior,))
    data = terminal.financial
    at_scope, later = data.carry_bundle.events
    data = replace(data, carry_bundle=replace(data.carry_bundle, events=(replace(at_scope, reference=scope_fx), later)))
    terminal = replace(terminal, financial=data)
    report = _run(terminal, plan).with_action_history(source).with_action_fx_basis(terminal)
    scope = report.closed_outcomes(start_ns=23, end_ns=38)["closed_action"]

    # Exact owner balances just before scope start (t=23):
    #   quote_total = 200 (100 + 100)
    #   owner 0: native_count = 128, native_debt_count = 24 -> net = 104
    #   owner 1: native_count = 102, native_debt_count = 0
    # Per scope_opening_fx_cash: each owner's foreign cash and net cash are rounded
    # independently, and debt_adjustment = o0_gross - o0_net (no double rounding!).
    fx_d = Decimal(scope_fx)
    o0_gross = int((Decimal(128) * fx_d).to_integral_value(rounding=ROUND_HALF_UP))
    o0_net = int((Decimal(104) * fx_d).to_integral_value(rounding=ROUND_HALF_UP))
    o1_gross = int((Decimal(102) * fx_d).to_integral_value(rounding=ROUND_HALF_UP))
    exp_avail = 200 + o0_gross + o1_gross
    exp_debt = o0_gross - o0_net
    got = {
        "metrics": list(_values(scope)),
        "scope_avail": int(scope["source"]["scope_opening_available_count"]),
        "scope_debt": int(scope["source"]["scope_opening_reporting_debt_count"]),
        "baseline_eq": int(scope["contract"]["baseline_equity"]),
    }
    exp = {
        "metrics": [2, 12, 12, 0.5],
        "scope_avail": exp_avail,
        "scope_debt": exp_debt,
        "baseline_eq": exp_avail - exp_debt,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["scope_debt"] += 1
    assert _first_diff(bad, exp) == "scope_debt"

    _record(
        {
            "round": "AG390",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "scope_fx": scope_fx},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
def test_ag390_h2_reg_foreign_debt_restore_baseline(request, cross: bool):
    prior, terminal, plan = _foreign_requests(cross)
    root, middle = (_through(terminal, at) for at in (17, 33))
    predecessor = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=predecessor)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        root_ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, root_ckpt, config) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51, 703, 704))
        owner.append(middle, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        mid_ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, mid_ckpt, config) as owner:
        owner.append(terminal, expected_generation=1)
        _advance(owner)
        res = owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))
    alpha, beta = _actions(res).values()
    assert [alpha["reporting_net_count"], beta["reporting_net_count"]] == [111, -99]
    assert _values(res.closed_outcomes()["closed_action"]) == [2, 12, 12, 0.5]
    _record(
        {
            "round": "AG390",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross},
        }
    )


@pytest.mark.parametrize("max_age", [1, 2])
def test_ag390_h3_stale_foreign_fx_boundary_no_future_borrow(request, max_age: int):
    prior, _, plan = _foreign_requests(False)
    values = prior.financial
    reporting, foreign = values.fx
    risk_bundle = values.order_bundle
    fx = (reporting, replace(foreign, maximum_age_ns=max_age))
    policy = replace(risk_bundle.initial_risk, frame=replace(risk_bundle.initial_risk.frame, fx=fx))
    after_interest = CarryEvent(740, "fx", (1, 100), 3, 3, 740, 0, reference="9", received_at=3, revision=2)
    carry = replace(values.carry_bundle, events=(after_interest,))
    prior = replace(
        prior,
        financial=replace(values, fx=fx, carry_bundle=carry, order_bundle=replace(risk_bundle, initial_risk=policy)),
    )
    res = _first_owner(prior, plan)
    if max_age == 1:
        with pytest.raises(OutcomeUnavailable, match="FX fixing observation is stale at actual dispatch"):
            res.with_action_fx_basis((prior,))
    else:
        qualified = res.with_action_fx_basis((prior,))
        assert qualified.closed_outcomes()["closed_action"]["status"] == "available"
    _record(
        {
            "round": "AG390",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"max_age": max_age},
            "expected": "stale_at_1_valid_at_2",
        }
    )
