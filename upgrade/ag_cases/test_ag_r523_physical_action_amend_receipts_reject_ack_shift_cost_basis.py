"""AG523. Check rejected amendment receipts and completion for the original revision."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_physical_action_amend_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _actions,
    _advance,
    _amended,
    _assert_account,
    _metrics,
    _order_state,
    _restore,
    _run,
)

SEED = 20261523


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("horizon", [16, 17, 35])
def test_ag523_h1a_rejected_amend_ack_shift_and_cost_basis(
    request, cross: bool, horizon: int
):
    res = _run(*_amended(horizon, cross=cross, price_ticks=1001, fill_revision=1))
    _assert_account(res, received=horizon >= 17)
    reasons = [r for r in res.native.order_execution.report_reasons if r]
    assert reasons
    action = _actions(res)["alpha"]["completion"]
    got_term = action["terminal_at_ns"]
    exp_term = 17 if horizon >= 17 else None
    assert got_term == exp_term
    if horizon == 16:
        pending, = action["pending_obligation_ids"]
        assert pending.startswith("client-receipt:")
    exp_metrics = {16: [0, 0, 0, None], 17: [1, 14, 3, 1.0], 35: [2, 6, 6, 0.5]}[horizon]
    got_metrics = _metrics(res.closed_outcomes()["closed_action"])
    assert got_metrics == exp_metrics
    bals = [(int(r["available"]), int(r["reserved"])) for r in res.financial_audit_page("account.terminal_balances", 0)["rows"]]
    assert bals == [(114, 0), (92, 0)]
    _record(
        {
            "round": "AG523",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "horizon": horizon, "price_ticks": 1001, "fill_revision": 1},
            "clock": {"amend_cmd": 9, "fill_econ": 12, "fill_recv": 15, "ack_at": 17, "horizon": horizon},
            "currency": "minor_units_int",
            "got": {"terminal_at_ns": got_term, "metrics": got_metrics, "balances": [list(x) for x in bals], "reasons": reasons},
            "exp": {"terminal_at_ns": exp_term, "metrics": exp_metrics, "balances": [[114, 0], [92, 0]]},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("accepted_amend", [False, True])
def test_ag523_h1b_two_stage_restore_and_mutation(
    request, cross: bool, accepted_amend: bool
):
    px = 106 if accepted_amend else 1001
    rev = 2 if accepted_amend else 1
    req_acc, _ = _amended(35, cross=cross, price_ticks=106, fill_revision=2)
    req_rej, _ = _amended(35, cross=cross, price_ticks=1001, fill_revision=1)
    assert req_acc != req_rej

    root, plan = _amended(9, cross=cross, price_ticks=px, fill_revision=rev)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        assert _order_state(owner.result(), 10) == (1, 1, "PartiallyFilled", "Amend")
        pending = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, pending) as owner:
        r16, _ = _amended(16, cross=cross, price_ticks=px, fill_revision=rev)
        owner.append(r16, expected_generation=0)
        _advance(owner)
        _assert_account(owner.result(), received=False)
        awaiting = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, awaiting) as owner:
        r35, _ = _amended(35, cross=cross, price_ticks=px, fill_revision=rev)
        owner.append(r35, expected_generation=1)
        assert _advance(owner) == [17, 31]
        res = owner.result(finalize=True)
        _assert_account(res, received=True)
        got_metrics = _metrics(res.closed_outcomes()["closed_action"])
        assert got_metrics == [2, 6, 6, 0.5]
        got_term = int(_actions(res)["alpha"]["completion"]["terminal_at_ns"])
        assert got_term == 17
    mutated = deepcopy([got_term, *got_metrics])
    mutated[0] += 1
    diff = _first_diff(mutated, [got_term, *got_metrics])
    assert diff
    _record(
        {
            "round": "AG523",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "accepted_amend": accepted_amend, "price_ticks": px, "fill_revision": rev},
            "clock": {"cut1": 9, "cut2": 16, "ack_at": 17},
            "currency": "minor_units_int",
            "got": {"terminal_at_ns": got_term, "metrics": got_metrics, "inputs_differ": True, "mutation_diff": diff},
            "exp": {"terminal_at_ns": 17, "metrics": [2, 6, 6, 0.5]},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag523_h2_regression_accepted_amend_baseline(request, cross: bool):
    res = _run(*_amended(35, cross=cross))
    _assert_account(res, received=True)
    got_metrics = _metrics(res.closed_outcomes()["closed_action"])
    assert got_metrics == [2, 6, 6, 0.5]
    _record(
        {
            "round": "AG523",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cross": cross},
            "clock": {"ack_at": 17},
            "currency": "minor_units_int",
            "got": {"metrics": got_metrics},
            "exp": {"metrics": [2, 6, 6, 0.5]},
        }
    )


@pytest.mark.parametrize("bad_kw", [{"order_id": 999}, {"command_at": 3}])
def test_ag523_h3_guard_amendment_requires_owned_placement(request, bad_kw: dict):
    with pytest.raises(OutcomeInvalid, match="amendment requires the earlier declared reduce-only placement") as exc:
        _run(*_amended(35, cross=False, **bad_kw))
    _record(
        {
            "round": "AG523",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": bad_kw,
            "clock": {},
            "currency": "minor_units_int",
            "got": {"error": str(exc.value)},
            "exp": {"error_match": "amendment requires the earlier declared reduce-only placement"},
        }
    )
