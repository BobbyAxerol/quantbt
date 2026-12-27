"""AG561. funding bankruptcy disclosure signed cash."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderCommand, OrderSide, OrderType

from tests.q12116.test_funding_bankruptcy_disclosure import bars, engine, replay

SEED = 20261561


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
            "round": "AG561",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD_5.1",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("phase", ["before_fills_at_close", "after_fills_at_close"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("level", ["standard", "audit"])
@pytest.mark.parametrize("fee", [0.0, 0.0003])
def test_ag561_h1a_funding_bankruptcy_signed_cash_single_deficit(
    request, phase: str, side: int, level: str, fee: float
):
    res = replay(0.005, phase=phase, fee=fee, side=side, level=level)
    exp_def = float((Decimal("0.006") + Decimal(str(fee))) * 1000 - Decimal("5.1"))
    bd = res.diagnostics.bankruptcy_deficit.tolist()
    nonzero_bars = [i for i, v in enumerate(bd) if v != 0.0]
    got = {
        "equity_final": round(float(res.equity.iloc[-1]), 10),
        "deficit_meta": round(float(res.metadata["bankruptcy_deficit"]), 10),
        "nonzero_deficit_bars": nonzero_bars,
        "liq_bar": int(res.liquidation_bar),
        "final_pos": int(res.positions.iloc[-1, 0]),
        "treatment": str(res.metadata["bankruptcy_ledger_v1"]["equity_treatment"]),
    }
    exp = {
        "equity_final": round(-exp_def, 10),
        "deficit_meta": round(exp_def, 10),
        "nonzero_deficit_bars": [3],
        "liq_bar": 3,
        "final_pos": 0,
        "treatment": "signed_terminal_balance",
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["deficit_meta"] += 1.0
    assert _first_diff(mut, exp) == "root.deficit_meta"

    actual_fills = [[f.order_id, float(f.qty), float(f.price)] for f in res.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"phase": phase, "side": side, "level": level, "fee": fee},
        "clock": {"funding_bar": 3},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"single_recognition_bar3": True, "mut_check": "root.deficit_meta"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fee", [0.0, 0.0003])
def test_ag561_h1b_rate_shift_exact_deficit_delta(request, side: int, fee: float):
    r_lo = replay(0.005, fee=fee, side=side, rate=0.006)
    r_hi = replay(0.005, fee=fee, side=side, rate=0.007)
    d_lo = round(float(r_lo.metadata["bankruptcy_deficit"]), 10)
    d_hi = round(float(r_hi.metadata["bankruptcy_deficit"]), 10)
    got = {"delta": round(d_hi - d_lo, 10)}
    exp = {"delta": 1.0}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["delta"] += 1.0
    assert _first_diff(mut, exp) == "root.delta"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "fee": fee},
        "clock": {"rates": [0.006, 0.007]},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.delta"},
    })


@pytest.mark.parametrize("case_kind", ["disabled_mm", "breach_no_bankruptcy"])
def test_ag561_h2_regression_non_bankruptcy_disclosure(request, case_kind: str):
    if case_kind == "disabled_mm":
        res = replay(0.0)
        assert not res.liquidated and res.metadata["bankruptcy_deficit"] == 0
        assert res.metadata["ending_deficit"] == pytest.approx(0.9)
    else:
        res = replay(0.005, rate=0.0002)
        assert res.liquidated and res.metadata["bankruptcy_deficit"] == 0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"case_kind": case_kind},
        "clock": {"regression": case_kind},
        "got": {"deficit": float(res.metadata["bankruptcy_deficit"])},
        "exp": {"deficit": 0.0},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("req_key", ["mark_px", "post_only"])
def test_ag561_h3_legacy_unsupported_venue_semantics_guard(request, req_key: str):
    frame = bars()
    entry = OrderCommand(timestamp=frame.index[1], order_id="e", symbol="A", side=OrderSide.BUY, order_type=OrderType.LIMIT, price=101.0, qty=10.0)
    if req_key == "mark_px":
        frame["mark_px"] = [100.0, 100.0, 1.0, 1.0, 1.0, 1.0]
    else:
        entry.metadata[req_key] = True
    with pytest.raises(NotImplementedError, match=req_key) as exc:
        engine("rust", capital=1000.0, rate=0.0, data=frame, commands=[entry])
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"req_key": req_key},
        "clock": {"guard": req_key},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": req_key},
    })
