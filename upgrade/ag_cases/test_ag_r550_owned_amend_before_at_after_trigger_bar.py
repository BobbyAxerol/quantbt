"""AG550. owned amend before at after trigger bar."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.core.owned_protection import protection_ids

from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_owned_amend_trigger_boundary import amend, base
from tests.q12116.test_r3_b_chronology import FLAT, _endpoint, _market, _run

SEED = 20261550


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
            "round": "AG550",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD_1000",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("amend_bar", [1, 2, 3])
def test_ag550_h1a_owned_amend_before_at_after_trigger_bar(
    request, backend: str, version: int, side: int, amend_bar: int
):
    frame = _market(
        FLAT,
        FLAT,
        candle(side, -5),
        FLAT,
        FLAT,
        candle(side, 0, 4, 0),
    )
    entry = base(frame, side)
    tp, sl, _ = protection_ids(entry)
    cmd = amend(frame, entry, 1, stop=None, bar=amend_bar)
    out = _run(frame, [entry, cmd], version, backend, capacity=(0, 5, 2, 0, 5, 5), fee=1 / 256)

    got_fills = [{"order_id": f.order_id, "signed_qty": int(f.signed_qty), "px": int(f.price)} for f in out.fills]
    lc = out.metadata["chronology_lifecycle_v1"]["event_name"].tolist()
    got = {
        "fills": got_fills,
        "final_pos": int(out.positions.iloc[-1, 0]),
        "reject_count": lc.count("reject"),
        "fees_num": round(float(out.fees.sum()), 10),
        "equity": round(float(out.equity.iloc[-1]), 10),
    }

    # Independent oracle (exact declared V4 vs V5 boundary):
    # - amend_bar == 1: disables stop BEFORE trigger bar 2 in BOTH V4 and V5 -> TP (+4) fills all 5 at bar 5! (reject_count=0)
    # - amend_bar == 2:
    #     * V4 (ChronologicalOHLCV1): command stamped at idx[2] arrives at bar 2 OPEN (BEFORE trigger) -> disables stop, TP fills all 5! (reject_count=0)
    #     * V5 (CloseIngressOHLCV1): command stamped at idx[2] arrives at bar 2 CLOSE (AFTER trigger) -> stop already latched, reject_count=1!
    # - amend_bar == 3: stop ALREADY triggered at bar 2 in BOTH V4 and V5 -> reject_count=1!
    disabled_before_trigger = amend_bar == 1 or (amend_bar == 2 and version == 4)
    if disabled_before_trigger:
        exp_fills = [
            {"order_id": "base", "signed_qty": 5 * side, "px": 100},
            {"order_id": tp, "signed_qty": -5 * side, "px": 100 + 4 * side},
        ]
        exp_rej = 0
    else:
        exp_fills = [
            {"order_id": "base", "signed_qty": 5 * side, "px": 100},
            {"order_id": sl, "signed_qty": -2 * side, "px": 100 - 5 * side},
            {"order_id": sl, "signed_qty": -3 * side, "px": 100},
        ]
        exp_rej = 1
    fee_f = sum(Fraction(abs(r["signed_qty"]) * r["px"], 256) for r in exp_fills)
    pnl_f = sum(Fraction((100 - r["px"]) * r["signed_qty"]) for r in exp_fills)
    exp = {
        "fills": exp_fills,
        "final_pos": 0,
        "reject_count": exp_rej,
        "fees_num": round(float(fee_f), 10),
        "equity": round(float(Fraction(1000) + pnl_f - fee_f), 10),
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["reject_count"] += 1
    assert _first_diff(mut, exp) == "root.reject_count"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"backend": backend, "version": version, "side": side, "amend_bar": amend_bar},
        "clock": {"entry_bar": 1, "trigger_bar": 2, "amend_bar": amend_bar, "tp_bar": 5},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["fills"][1:],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(abs(r["signed_qty"]) for r in got["fills"]),
        "branch_evidence": {"mut_check": "root.reject_count"},
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
def test_ag550_h1b_future_bar6_divergence_invariance(request, backend: str, side: int):
    d_lo = _market(FLAT, FLAT, candle(side, -5), FLAT, FLAT, candle(side, 0, 4, 0), FLAT)
    d_hi = _market(FLAT, FLAT, candle(side, -5), FLAT, FLAT, candle(side, 0, 4, 0), candle(side, 15))
    assert float(d_lo.iloc[6, 3]) != float(d_hi.iloc[6, 3])
    entry = base(d_lo, side)
    cmd = amend(d_lo, entry, 1, stop=None, bar=3)
    r_lo = _run(d_lo, [entry, cmd], 4, backend, capacity=(0, 5, 2, 0, 5, 5, 5), fee=1 / 256)
    r_hi = _run(d_hi, [entry, cmd], 4, backend, capacity=(0, 5, 2, 0, 5, 5, 5), fee=1 / 256)
    got_lo = {"fills": [(f.order_id, int(f.signed_qty), int(f.price)) for f in r_lo.fills], "eq": round(float(r_lo.equity.iloc[-1]), 10)}
    got_hi = {"fills": [(f.order_id, int(f.signed_qty), int(f.price)) for f in r_hi.fills], "eq": round(float(r_hi.equity.iloc[-1]), 10)}
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["eq"] += 1.0
    assert _first_diff(mut, got_hi) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"backend": backend, "side": side},
        "clock": {"future_bar": 6},
        "got": got_lo,
        "exp": got_hi,
        "fills": [],
        "exits": [],
        "raw_row_count": len(r_lo.fills),
        "raw_total_lots": int(sum(f.qty for f in r_lo.fills)),
        "branch_evidence": {"future_input_diff": True},
    })


@pytest.mark.parametrize("distance", [4, 5])
def test_ag550_h2_regression_disable_stop_cannot_withdraw_triggered_exit(request, distance: int):
    frame = _market(FLAT, FLAT, candle(1, -distance), FLAT, FLAT, candle(1, 0, 4, 0))
    entry = base(frame, 1)
    out = _run(frame, [entry, amend(frame, entry, 1)], 4, "rust", capacity=(0, 5, 2, 0, 5, 5), fee=1 / 256)
    rej = out.metadata["chronology_lifecycle_v1"]["event_name"].tolist().count("reject")
    assert rej == int(distance >= 5)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"distance": distance},
        "clock": {"regression": "test_disabling_stop_cannot_withdraw_an_already_triggered_exit"},
        "got": {"reject_count": rej},
        "exp": {"reject_count": int(distance >= 5)},
        "fills": [],
        "exits": [],
        "raw_row_count": len(out.fills),
        "raw_total_lots": int(sum(f.qty for f in out.fills)),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("symbol,owner", [("Y", "alpha"), ("X", "beta")])
def test_ag550_h3_wrong_book_rejected(request, symbol: str, owner: str):
    frame = _market(FLAT, FLAT, FLAT, FLAT, candle(1, 0, 4, 0), FLAT)
    entry = base(frame, 1)
    cmd = amend(frame, entry, 0, symbol=symbol, owner=owner, stop=0.09)
    ep = _endpoint(frame, 4, "rust", fee=1 / 256)
    out = ep.simulate(data={"X": frame, "Y": frame}, symbols=["X", "Y"], order_commands=[entry, cmd])
    rej = out.metadata["chronology_lifecycle_v1"]["event_name"].tolist().count("reject")
    assert rej == 1
    assert len(out.fills) == 1
    actual_fills = [[f.symbol, int(f.qty), float(f.price)] for f in out.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"symbol": symbol, "owner": owner},
        "clock": {"guard": "wrong_book_rejected"},
        "got": {"reject_count": rej},
        "exp": {"reject_count": 1},
        "fills": actual_fills,
        "exits": [],
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": True},
    })
