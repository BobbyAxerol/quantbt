"""AG642 independent audit: Hedge funding & liquidation — physical-side funding
entitlements post once across warm/cold restore, maintenance reduces only the
authorized side against executable depth, and waits for same-side cancel to
take effect!

Source fixture: `test_hedge_funding_liquidation.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (5 cases): `long-sells-bid`, `short-buys-ask`,
    `wrong-side-quote`, `insufficient-cash`, `healthy-no-maintenance`.
  - H1b [new, ENGINE] (2 cases): `cutoff in (12, 17)` warm/cold funding restore
    keeping both entitlements (`long 10`, `short -6`) and posting `-1000`, `+600` once!
  - H2 [regression, ENGINE] (2 cases): `cancel_at in (12, 14)` verifying
    maintenance waits for same-side cancel to be effective.
  - H3 [new, GUARD] (2 cases): Wrong-side quote leaves cash `9800` untouched
    + `_first_diff` negative mutation check.

Seed: 20261642.
Route: QuantBTEndpoint.event_driven (native_currency_v1, hedge funding/liquidation).
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_hedge_funding_liquidation import (
    _assert_funded_book,
    _funded_case,
    _ledger,
    _maintenance_case,
    _risk,
)
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261642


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
            "round": "AG642",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("pside,tside,price,mark,exp_cash,exp_pos,exp_risk", [
    ("long", -1, 65, 60, 2700, {"long": [8, 100.0, -7000], "short": [-6, 110.0, 0]}, (7, 840, 42, 8.4, 1.4)),
    ("short", 1, 55, 60, 20_700, {"long": [10, 100.0, 0], "short": [-4, 110.0, 11_000]}, (7, 840, 42, 8.4, 1.4)),
    ("long", 1, 65, 60, 9800, {"long": [10, 100.0, 0], "short": [-6, 110.0, 0]}, (-2, 960, 48, 9.6, 11.6)),
    ("long", -1, 25, 60, 9800, {"long": [10, 100.0, 0], "short": [-6, 110.0, 0]}, (-2, 960, 48, 9.6, 11.6)),
    ("long", -1, 65, 105, 9800, {"long": [10, 100.0, 0], "short": [-6, 110.0, 0]}, (178, 1680, 84, 16.8, 0)),
])
def test_ag642_h1a_maintenance_authorized_side(request, pside, tside, price, mark, exp_cash, exp_pos, exp_risk):
    res = run_hedge(_maintenance_case(pside, tside, price, mark))
    cash_t, pos_d = _ledger(res)
    got = {"cash": list(cash_t), "pos": {k: list(v) for k, v in pos_d.items()}}
    exp = {"cash": [exp_cash, 0, 0, 0], "pos": exp_pos}
    assert _first_diff(got, exp) is None
    assert _risk(res) == pytest.approx(exp_risk)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"pside": pside, "tside": tside, "price": price, "mark": mark},
        "clock": {"maintenance": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"reduced": exp_cash != 9800},
    })


@pytest.mark.parametrize("cutoff", (12, 17))
def test_ag642_h1b_side_funding_restore(request, cutoff: int):
    root = _funded_case(cutoff)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema="test.hedge.funding.v1", caller_state=b"both sides")
    restored, caller = NativeFinancialStreamSessionV2.restore(root, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema="test.hedge.funding.v1")
    with restored:
        assert caller == b"both sides"
        restored.append(_funded_case(), expected_generation=0)
        _advance(restored)
        res = restored.result(finalize=True)
    _assert_funded_book(res)
    got = {"cash": _ledger(res)[0][0], "cutoff": cutoff}
    exp = {"cash": 101_600, "cutoff": cutoff}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cutoff": cutoff},
        "clock": {"restore": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"posted_once": True},
    })


@pytest.mark.parametrize("cancel_at,exp_cash", ((12, 2700), (14, 9800)))
def test_ag642_h2_regression_wait_for_same_side_cancel(request, cancel_at: int, exp_cash: int):
    working = _command(302, 11, 0, -1, 1, 100, reduce_only=True)
    res = run_hedge(_maintenance_case("long", -1, 65, 60, at=15, commands=(working, cancel(303, 302, cancel_at)), sides=((302, "long"),)))
    got = {"cash": _ledger(res)[0][0], "orders": [int(r["order_id"]) for r in fills(res)]}
    exp = {"cash": exp_cash, "orders": [101, 102, 301] if cancel_at == 12 else [101, 102]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cancel_at": cancel_at},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"ok": True},
    })


@pytest.mark.parametrize("case", ("wrong_side_quote", "insufficient_cash"))
def test_ag642_h3_unfillable_maintenance_guard(request, case: str):
    tside, price = (1, 65) if case == "wrong_side_quote" else (-1, 25)
    res = run_hedge(_maintenance_case("long", tside, price, 60))
    sample = {"cash": _ledger(res)[0][0], "n_reductions": sum(1 for r in fills(res) if r["order_id"] == 301)}
    assert sample == {"cash": 9800, "n_reductions": 0}
    mut = deepcopy(sample)
    mut["n_reductions"] = 1
    assert _first_diff(mut, sample) == "root.n_reductions"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"case": case},
        "clock": {"guard": case},
        "got": sample,
        "exp": {"cash": 9800, "n_reductions": 0},
        "branch_evidence": {"mut_check": "root.n_reductions"},
    })
