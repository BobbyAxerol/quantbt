"""AG398. BAR1M gap child recovery and partial fills."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import ARRIVAL, protection_request

SEED = 20261398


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


def _run_carry(feedback: str, path: str, open2: int, high2: int, depth: int, cut: int):
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    bars[1]["payload"].update(
        open=str(open2), high=str(high2), low=str(min(open2, high2)),
        close=str(high2), volume=str(depth),
    )
    market = replace(market, execution_minutes=m.bundle("ag398-carry", (bars,), assets=m.ASSETS))
    req = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        snap = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"ag398")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        direct = warm.result(finalize=True)
    pkt = m.Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold, state = m.Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert state == b"ag398"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        resumed = cold.result(finalize=True)
        restore_ok = (
            m.facts(resumed) == m.facts(direct)
            and resumed.native.modeled_bar_path_fills_v1() == direct.native.modeled_bar_path_fills_v1()
        )
    fill_px = open2 if open2 >= 85 else 85
    sold = depth if high2 >= 85 else 0
    exp_fills = [[100, 88, 3, m.C3]]
    if sold:
        exp_fills.append([101, fill_px, -sold, m.C4])
    cash = 20000 - 3 * 88 + sold * fill_px
    got = {
        "fills": [
            [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
            for r in m.fills(direct)
        ],
        "late_receipt_ok": all(r["received_at"] == r["economic_at"] + 20 for r in m.fills(direct)),
        "cash": int(sum(m.balances(direct)[0, 0][:3])),
        "inv": int(sum(m.balances(direct)[0, 1][:3])),
        "nav_exact": format(Decimal(str(direct.nav)).normalize(), "f"),
        "restore_ok": restore_ok,
    }
    exp = {
        "fills": exp_fills,
        "late_receipt_ok": True,
        "cash": cash,
        "inv": 3 - sold,
        "nav_exact": format(Decimal(cash + 100 * (3 - sold)).normalize(), "f"),
        "restore_ok": True,
    }
    return got, exp


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("high2", [84, 86])
@pytest.mark.parametrize("depth", [1, 2])
def test_ag398_h1_open_below_stop_limit_recovery_partial(
    request, feedback: str, path: str, high2: int, depth: int
):
    got, exp = _run_carry(feedback, path, 82, high2, depth, m.C3)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav_exact"] = format((Decimal(bad["nav_exact"]) + Decimal("0.5")).normalize(), "f")
    assert _first_diff(bad, exp) == "nav_exact"

    _record(
        {
            "round": "AG398",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path, "open2": 82, "high2": high2, "depth": depth},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("second", [84, 85])
def test_ag398_h2_reg_better_entry_stop_baseline(request, feedback: str, second: int):
    got, exp = _run_carry(feedback, "OHLC", second, second, 1, m.C3 + 19)
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG398",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "second": second},
        }
    )


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_ag398_h3_one_tick_short_recovery_leaves_all_three_lots(request, feedback: str):
    got, exp = _run_carry(feedback, "OHLC", 82, 84, 2, m.C3 + 19)
    assert _first_diff(got, exp) is None
    assert got["inv"] == 3
    assert len(got["fills"]) == 1
    _record(
        {
            "round": "AG398",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "no_stop_limit_fill_at_84",
        }
    )
