"""AG617 independent audit: Protection book recovery across rule/tick changes,
stale residual depth after epoch reset, and partial trailing reissue after funding!

Source fixture: `test_protection_book_recovery.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (20 cases): `clip in (1, 3)` x
    `(ahead, printed) in ((0, 94), (2, 94), (4, 94), (5, 94), (2, 92))` x
    `cut in (8, 12)` on `stop_reissue_uses_only_visible_queue_after_reset`.
    Independent oracle verifies visible queue priority after reset, fee counts,
    terminal balances, NAV, and `DEFINITION_CHANGED_CANCEL_ALL`.
  - H1b [new, ENGINE] (12 cases): `side in (-1, 1)` x `clip in (1, 2, 4)` x
    `cut in (15, 20)` on `partial_trail_reissue_after_funding_and_tick_change`
    checking funding payment `-5 * side`, exact fills, NAV, and cold parity.
  - H2 [regression, ENGINE] (2 cases): `stop_reissue` at `cut in (4, 15)`
    (`clip=1, ahead=2, printed=94`).
  - H3 [new, GUARD] (2 cases): `stop_reissue` comparing `ahead=0` (missing level
    gives no queue estimate, `extra=0`) vs `ahead=2` (`extra=3`) at `cut=9`.

Seed: 20261617.
Route: native order algorithms + restart.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_protection_book_recovery import replay, stop, trades, trail

SEED = 20261617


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
            "round": "AG617",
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


@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize("ahead,printed", [(0, 94), (2, 94), (4, 94), (5, 94), (2, 92)])
@pytest.mark.parametrize("cut", [8, 12])
def test_ag617_h1a_stop_reissue_visible_queue(
    request, clip: int, ahead: int, printed: int, cut: int
):
    cold = replay(stop(clip, ahead, cut, printed=printed), stop(clip, ahead, printed=printed), "account.fees")
    extra = min(5 - clip, 5 - ahead) if ahead and printed == 94 else 0
    expected = [[2, 5, 5, 100], [5, 8, clip, 94]]
    if extra:
        expected.append([13, 16, extra, 94])
    sold = clip + extra
    cash_exp = 20000 - 500 + sold * 94 - len(expected)
    actual_trades = [list(x) for x in trades(cold)]
    actual_bal = [[int(r["available"]), int(r["reserved"])] for r in cold.financial_audit_page("account.terminal_balances", 0)["rows"]]
    (old_rep,) = [r for r in reports(cold) if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"]
    got = {
        "trades": actual_trades,
        "balances": actual_bal,
        "nav": int(cold.nav),
        "cancel_meta": [int(old_rep["economic_at"]), int(old_rep["received_at"]), int(old_rep["filled_count"])],
    }
    exp = {
        "trades": expected,
        "balances": [[cash_exp, 0], [0, 5 - sold]],
        "nav": cash_exp + (5 - sold) * 100,
        "cancel_meta": [9, 15, clip],
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"clip": clip, "ahead": ahead, "printed": printed, "cut": cut},
        "clock": {"cut": cut, "def_change": 9},
        "got": got,
        "exp": exp,
        "fills": actual_trades,
        "raw_row_count": len(actual_trades),
        "raw_total_lots": sum(r[2] for r in actual_trades),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 2, 4])
@pytest.mark.parametrize("cut", [15, 20])
def test_ag617_h1b_partial_trail_funding_tick_change(
    request, side: int, clip: int, cut: int
):
    out = replay(
        trail(side, clip, cut),
        trail(side, clip),
        "account.position_postings",
        "carry.funding_payments",
        "carry.entitlements",
    )
    actual_trades = [list(x) for x in trades(out)]
    actual_funding = [int(r["amount"]) for r in out.financial_audit_page("carry.funding_payments", 0)["rows"]]
    got = {"trades": actual_trades, "funding": actual_funding, "nav": int(out.nav)}
    exp = {
        "trades": [[4, 7, 5, 100], [14, 17, clip, 100 + 12 * side], [20, 23, 5 - clip, 100 - 10 * side]],
        "funding": [-5 * side],
        "nav": 20000 + 12 * clip - 10 * (5 - clip) - 5 * side,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["funding"][0] += 1
    assert _first_diff(mut, exp) == "root.funding[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "clip": clip, "cut": cut},
        "clock": {"cut": cut, "def_change": 16},
        "got": got,
        "exp": exp,
        "fills": actual_trades,
        "raw_row_count": len(actual_trades),
        "raw_total_lots": sum(r[2] for r in actual_trades),
        "branch_evidence": {"mut_check": "root.funding[0]"},
    })


@pytest.mark.parametrize("cut", [4, 15])
def test_ag617_h2_regression_stop_reissue_cuts(request, cut: int):
    cold = replay(stop(1, 2, cut, printed=94), stop(1, 2, printed=94), "account.fees")
    actual_trades = [list(x) for x in trades(cold)]
    exp_trades = [[2, 5, 5, 100], [5, 8, 1, 94], [13, 16, 3, 94]]
    assert _first_diff(actual_trades, exp_trades) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cut": cut},
        "clock": {"regression": "stop_reissue_cuts"},
        "got": {"trades": actual_trades, "nav": int(cold.nav)},
        "exp": {"trades": exp_trades, "nav": 20000 - 500 + 4 * 94 - 3 + 100},
        "fills": actual_trades,
        "raw_row_count": len(actual_trades),
        "raw_total_lots": sum(r[2] for r in actual_trades),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("ahead", [0, 2])
def test_ag617_h3_missing_level_no_queue_estimate_guard(request, ahead: int):
    cold = replay(stop(1, ahead, 9, printed=94), stop(1, ahead, printed=94), "account.fees")
    actual_trades = [list(x) for x in trades(cold)]
    exp_extra = 0 if ahead == 0 else 3
    got = {"trade_count": len(actual_trades), "extra_lots": actual_trades[2][2] if len(actual_trades) > 2 else 0}
    exp = {"trade_count": 2 + int(exp_extra > 0), "extra_lots": exp_extra}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"ahead": ahead},
        "clock": {"guard": "missing_level_queue"},
        "got": got,
        "exp": exp,
        "fills": actual_trades,
        "raw_row_count": len(actual_trades),
        "raw_total_lots": sum(r[2] for r in actual_trades),
        "branch_evidence": {"guard": f"ahead:{ahead}"},
    })
