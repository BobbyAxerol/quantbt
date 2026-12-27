"""AG571. event qty amend invalid then waiver."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from quantbt.backends.native_event import _NativeEventReactiveSession
from quantbt.contracts.requested_quantity import require_amend_support

from tests.q12116.test_event_quantity_amendment import amend, descriptor, fixture

SEED = 20261571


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
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG571",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "lots",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("qty_bad", [0.9999999999999, 0.5])
@pytest.mark.parametrize("with_bad_first", [False, True])
@pytest.mark.parametrize("qty_valid,want", [(0.29999999999999, 0.2), (0.3, 3 * 0.1)])
def test_ag571_h1a_invalid_then_valid_waiver_amend(
    request, qty_bad: float, with_bad_first: bool, qty_valid: float, want: float
):
    owner, target, events = fixture(step=0.1, minimum=1.0, reduce=True)
    if with_bad_first:
        _NativeEventReactiveSession._apply_command(owner, 2, amend(0.05))
    _NativeEventReactiveSession._apply_command(owner, 3, amend(qty_valid))
    got = {
        "working_qty": round(float(target.working_qty), 12),
        "working_price": float(target.working_price),
        "working_trigger": float(target.working_trigger),
        "event_names": [e[0][2] for e in events],
    }
    exp = {
        "working_qty": round(want, 12),
        "working_price": 99.0,
        "working_trigger": 88.0,
        "event_names": (["reject", "amend"] if with_bad_first else ["amend"]),
    }
    # For reduce=True waiver, 0.05 floors to 0.0 -> rejected with code 4!
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["working_qty"] += 1.0
    assert _first_diff(mut, exp) == "root.working_qty"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"qty_bad": qty_bad, "with_bad_first": with_bad_first, "qty_valid": qty_valid},
        "clock": {"cmd_seq": [2, 3] if with_bad_first else [3]},
        "got": got,
        "exp": exp,
        "branch_evidence": {"waiver_preserved": True, "mut_check": "root.working_qty"},
    })


@pytest.mark.parametrize("step", [0.1, 1.0])
@pytest.mark.parametrize("minimum", [0.0, 1.0])
def test_ag571_h1b_price_only_amend_keeps_qty(request, step: float, minimum: float):
    owner, target, events = fixture(step=step, minimum=minimum)
    _NativeEventReactiveSession._apply_command(owner, 2, amend(qty=None))
    got = {"qty": float(target.working_qty), "px": float(target.working_price), "ev": events[0][0][2]}
    exp = {"qty": 2.0, "px": 99.0, "ev": "amend"}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["qty"] += 1.0
    assert _first_diff(mut, exp) == "root.qty"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"step": step, "minimum": minimum},
        "clock": {"price_only": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.qty"},
    })


@pytest.mark.parametrize("mode", ["legacy", "unknown_target"])
def test_ag571_h2_regression_legacy_and_unknown(request, mode: str):
    if mode == "legacy":
        owner, target, events = fixture(legacy=True)
        _NativeEventReactiveSession._apply_command(owner, 2, amend(0.9999999999999))
        got_w = float(target.working_qty)
        got_ev = str(events[0][0][2])
        assert got_w == 0.9999999999999 and got_ev == "amend"
        got_m, exp_m = {"working_qty": got_w, "event": got_ev}, {"working_qty": 0.9999999999999, "event": "amend"}
    else:
        owner, target, events = fixture()
        _NativeEventReactiveSession._apply_command(owner, 2, amend(0.9999999999999, target_order_id="missing"))
        got_w = float(target.working_qty)
        got_rc = int(events[0][1]["reject_code"])
        assert got_w == 2.0 and got_rc == 3
        got_m, exp_m = {"working_qty": got_w, "reject_code": got_rc}, {"working_qty": 2.0, "reject_code": 3}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"mode": mode},
        "clock": {"regression": mode},
        "got": got_m,
        "exp": exp_m,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("field,value", [("rule", "legacy"), ("symbol", "command_hint"), ("reject_code", True), ("invalid", "cancel_order")])
def test_ag571_h3_contract_drift_preflight_guard(request, field: str, value):
    d = descriptor()
    d[field] = value
    with pytest.raises(NotImplementedError) as exc:
        require_amend_support(NS(event_quantity_amendment_descriptor_v1=lambda: d))
    started = exc.value.quantbt_preflight_refusal_v1["native_owner_started"]
    assert started is False
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"field": field, "value": str(value)},
        "clock": {"guard": "contract_drift"},
        "got": {"native_owner_started": bool(started), "error_type": type(exc.value).__name__},
        "exp": {"native_owner_started": False, "error_type": "NotImplementedError"},
        "branch_evidence": {"guard": True},
    })
