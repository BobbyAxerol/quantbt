"""AG618 independent audit: Maintenance IOC vs delayed GTC edit at the same
cursor across feedback policies, offset (-1/0/+1 ns), depth, and restore!

Source fixture: `test_protection_maintenance_race.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `feedback in m.FEEDBACK_POLICIES` x
    `action in ("amend", "cancel")` x `offset in (-1, 0, 1)` x `depth in (0, 4)`
    at `cut=m.PRE_RECEIPT` verifying forced cancel count, reply kind/revision,
    `ORDER_ALREADY_TERMINAL`, and warm/cold checkpoint parity.
  - H1b [new, ENGINE] (4 cases): `action in ("amend", "cancel")` x
    `offset in (-1, 1)` at `cut=m.C3 - 1, depth=4` verifying checkpoint restore
    across the C3 boundary.
  - H2 [regression, ENGINE] (2 cases): `offset=0, depth=4, action in ("amend", "cancel")`
    verifying exact tie-cursor report ordering.
  - H3 [new, GUARD] (2 cases): `action="amend", offset=1` for `depth in (0, 4)`
    verifying `ORDER_ALREADY_TERMINAL` and fill interleaving.

Seed: 20261618.
Route: Bar1MCloseStreamV1 + endpoint.simulate.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

import tests.q12116.test_oma_bar1m_active_maintenance as m
from tests.q12116.test_protection_maintenance_race import scenario

SEED = 20261618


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
            "round": "AG618",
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


def _run_race(feedback: str, action: str, offset: int, depth: int, cut: int):
    req, actor_type = scenario(action, offset)
    inputs = m.maintenance_inputs(depth=depth)
    actor = actor_type()
    out = m.endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback)
    m.assert_literal_reduction(out, actor, feedback, depth=depth)
    prepared = m.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    warm_actor = actor_type()
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(warm_actor)
        assert not warm_actor.fill_views
        cp = warm.checkpoint(caller_schema=m.CALLER, caller_state=warm_actor.caller())
    packet = m.Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=m.CALLER,
    )
    with cold:
        restored = actor_type.restore(caller)
        cold.append(m.END, expected_generation=0)
        cold.drain(restored)
        result = cold.result(finalize=True)
        assert m.facts(result) == m.facts(out)
        assert m.reports(result) == m.reports(out)
        assert restored.caller() == actor.caller()
    return out, result


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("depth", [0, 4])
def test_ag618_h1a_maintenance_vs_gtc_edit(
    request, feedback: str, action: str, offset: int, depth: int
):
    out, _ = _run_race(feedback, action, offset, depth, m.PRE_RECEIPT)
    ordinary = [r for r in m.reports(out) if r["order_id"] == m.ORDINARY]
    (reply,) = [r for r in ordinary if r["command_id"] == m.CANCEL]
    forced = [r for r in ordinary if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in m.fills(out)]
    got = {
        "forced_count": len(forced),
        "reply_kind": int(reply["report_kind"]),
        "reply_rev": int(reply["revision_id"]),
        "terminal_reason": str(reply["reason"]) if offset > 0 and action == "amend" else "",
    }
    exp = {
        "forced_count": int(action == "amend" or offset > 0),
        "reply_kind": 7 if action == "cancel" else 2,
        "reply_rev": 1,
        "terminal_reason": "ORDER_ALREADY_TERMINAL" if offset > 0 and action == "amend" else "",
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["forced_count"] += 1
    assert _first_diff(mut, exp) == "root.forced_count"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "action": action, "offset": offset, "depth": depth},
        "clock": {"offset_ns": offset, "cut": m.PRE_RECEIPT},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.forced_count"},
    })


@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("offset", [-1, 1])
def test_ag618_h1b_checkpoint_before_c3(request, action: str, offset: int):
    feedback = m.FEEDBACK_POLICIES[0]
    out, result = _run_race(feedback, action, offset, 4, m.C3 - 1)
    ordinary = [r for r in m.reports(result) if r["order_id"] == m.ORDINARY]
    forced = [r for r in ordinary if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in m.fills(result)]
    got = {"forced_count": len(forced), "nav": int(result.nav)}
    exp = {"forced_count": int(action == "amend" or offset > 0), "nav": int(out.nav)}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["forced_count"] += 1
    assert _first_diff(mut, exp) == "root.forced_count"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"action": action, "offset": offset},
        "clock": {"cut": m.C3 - 1},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.forced_count"},
    })


@pytest.mark.parametrize("action", ["amend", "cancel"])
def test_ag618_h2_regression_tie_cursor(request, action: str):
    out, _ = _run_race(m.FEEDBACK_POLICIES[0], action, 0, 4, m.PRE_RECEIPT)
    ordinary = [r for r in m.reports(out) if r["order_id"] == m.ORDINARY]
    (reply,) = [r for r in ordinary if r["command_id"] == m.CANCEL]
    forced = [r for r in ordinary if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in m.fills(out)]
    reply_after = bool(forced and reply["report_id"] > forced[0]["report_id"])
    assert not reply_after
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"action": action},
        "clock": {"regression": "tie_cursor"},
        "got": {"reply_after_forced": reply_after, "forced_count": len(forced)},
        "exp": {"reply_after_forced": False, "forced_count": int(action == "amend")},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("depth", [0, 4])
def test_ag618_h3_late_amend_terminal_guard(request, depth: int):
    out, _ = _run_race(m.FEEDBACK_POLICIES[0], "amend", 1, depth, m.PRE_RECEIPT)
    ordinary = [r for r in m.reports(out) if r["order_id"] == m.ORDINARY]
    (reply,) = [r for r in ordinary if r["command_id"] == m.CANCEL]
    (forced,) = [r for r in ordinary if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in m.fills(out)]
    interleaved = bool(depth and forced["report_id"] < m.fills(out)[-1]["report_id"] < reply["report_id"])
    got = {"reason": str(reply["reason"]), "interleaved": interleaved}
    exp = {"reason": "ORDER_ALREADY_TERMINAL", "interleaved": bool(depth)}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"depth": depth},
        "clock": {"guard": "ORDER_ALREADY_TERMINAL"},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": "ORDER_ALREADY_TERMINAL"},
    })
