"""AG552. depth definition epoch gap and reset."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.liquidity_q12109.test_public_depth import book_event, fills

from tests.q12116.test_depth_definition_epoch import _audited, _request, _run
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261552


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
            "round": "AG552",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _measure(res):
    fls = [[int(o), int(p), int(l)] for o, p, l in fills(res)]
    oe = res.native.order_execution
    cnt = int(dict(zip(oe.liquidity.counter_names, oe.liquidity.counters, strict=True))["lots_consumed"])
    bals = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    fees = [int(r["count"]) for r in res.financial_audit_page("account.fees", 0)["rows"]]
    return {
        "fills": fls,
        "lots_consumed": cnt,
        "cash_avail": int(bals[0]["available"]),
        "cash_res": int(bals[0]["reserved"]),
        "base_avail": int(bals[1]["available"]),
        "fees": fees,
        "has_no_liq": "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY" in oe.report_reasons,
    }


@pytest.mark.parametrize("fidelity", ["synthetic", "observed_l2"])
@pytest.mark.parametrize("size", [1, 3])
@pytest.mark.parametrize("same_epoch_update", [False, True])
@pytest.mark.parametrize("band_change", [False, True])
def test_ag552_h1a_definition_epoch_gap_and_reset(
    request, fidelity: str, size: int, same_epoch_update: bool, band_change: bool
):
    raw = _request(fidelity=fidelity, size=size, same_epoch_update=same_epoch_update, band_change=band_change, fee=1)
    got = _measure(_run(raw))
    exp = {
        "fills": [[10, 100, 1], [12, 105, 1]],
        "lots_consumed": 2,
        "cash_avail": 20000 - (100 + 1 + 105 + 1),
        "cash_res": 0,
        "base_avail": 2,
        "fees": [1, 1],
        "has_no_liq": True,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["lots_consumed"] += 1
    assert _first_diff(mut, exp) == "root.lots_consumed"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"fidelity": fidelity, "size": size, "same_epoch_update": same_epoch_update, "band_change": band_change},
        "clock": {"ord10": 2, "def_rev2": 4, "gap_ord11": 5, "ep2_reset": 6, "ord12": 7},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": 2,
        "branch_evidence": {"gap_quarantined": True, "mut_check": "root.lots_consumed"},
    })


@pytest.mark.parametrize("fidelity", ["synthetic", "observed_l2"])
@pytest.mark.parametrize("same_epoch_update", [False, True])
def test_ag552_h1b_future_epoch3_divergence_invariance(request, fidelity: str, same_epoch_update: bool):
    def build(ask: int):
        raw = _request(fidelity=fidelity, size=1, same_epoch_update=same_epoch_update, fee=1)
        b = raw.order_bundle
        ev = (*b.liquidity_bundle.events, book_event(len(b.liquidity_bundle.events) + 1, 12, epoch=3, reset=True, levels=((-1, ask, 5),)))
        return replace(raw, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=ev)))

    r_lo, r_hi = build(110), build(120)
    assert r_lo.order_bundle.liquidity_bundle.events[-1].levels != r_hi.order_bundle.liquidity_bundle.events[-1].levels
    got_lo, got_hi = _measure(_run(r_lo)), _measure(_run(r_hi))
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["cash_avail"] += 1
    assert _first_diff(mut, got_hi) == "root.cash_avail"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"fidelity": fidelity, "same_epoch_update": same_epoch_update},
        "clock": {"future_ep3_at": 12},
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "raw_row_count": len(got_lo["fills"]),
        "raw_total_lots": 2,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.cash_avail"},
    })


@pytest.mark.parametrize("mode", ["alias_only", "restore_after_activation"])
def test_ag552_h2_regression_alias_and_restore(request, mode: str):
    if mode == "alias_only":
        got = _measure(_run(_request(alias_only=True, fee=1)))
        assert got["fills"] == [[10, 100, 1], [11, 100, 1], [12, 105, 1]]
    else:
        raw = _request(fee=1, same_epoch_update=True)
        root = _audited(raw, 4)
        schema = "depth-definition-owner-552"
        with NativeFinancialStreamSessionV2(root) as owner:
            _advance(owner)
            packet = owner.checkpoint(caller_schema=schema, caller_state=b"ep2")
        owner, state = NativeFinancialStreamSessionV2.restore(
            root, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
        )
        with owner:
            assert state == b"ep2"
            owner.append(_audited(raw, 8), expected_generation=0)
            _advance(owner)
            got = _measure(owner.result(finalize=True))
        assert got["fills"] == [[10, 100, 1], [12, 105, 1]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"mode": mode},
        "clock": {"regression": mode},
        "got": got,
        "exp": {"ok": True},
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": len(got["fills"]),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("malformed", [True, False])
def test_ag552_h3_malformed_tail_guard(request, malformed: bool):
    if malformed:
        with pytest.raises((ValueError, RuntimeError), match="depth source violates active price rules") as exc:
            _run(_request(malformed=True))
        res_info = {"error": type(exc.value).__name__}
    else:
        got = _measure(_run(_request(malformed=False, fee=1)))
        assert got["fills"] == [[10, 100, 1], [12, 105, 1]]
        res_info = {"valid_fills": len(got["fills"])}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"malformed": malformed},
        "clock": {"guard": "depth_source_price_rules"},
        "got": res_info,
        "exp": {"rejected": malformed},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": malformed},
    })
