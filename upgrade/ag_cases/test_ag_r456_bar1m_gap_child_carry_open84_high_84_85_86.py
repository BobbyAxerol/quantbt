"""AG456. Recover a volume-starved triggered stop on the second minute."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import ARRIVAL, protection_request

SEED = 20261456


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


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("high", [84, 85, 86])
@pytest.mark.parametrize("low", [84, 80])
def test_ag456_h1_open84_high_84_85_86_low_84_80_vol2(
    request, feedback: str, path: str, high: int, low: int
):
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    bars[1]["payload"].update(
        open="84", high=str(high), low=str(low), close="84", volume="2"
    )
    market = replace(
        market,
        execution_minutes=m.bundle("ag456-gap-carry", (bars,), assets=m.ASSETS),
    )
    req = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    cut = m.C3 + 19  # pre-receipt restore frontier
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        snap = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"ag456")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        direct = warm.result(finalize=True)
    packet = m.Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold, state = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=snap.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert state == b"ag456"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        resumed = cold.result(finalize=True)
        assert m.facts(resumed) == m.facts(direct)
        assert (
            resumed.native.modeled_bar_path_fills_v1()
            == direct.native.modeled_bar_path_fills_v1()
        )

    sold = 2 if high >= 85 else 0
    exp_fills = [[100, 88, 3, m.C3]]
    if sold:
        exp_fills.append([101, 85, -sold, m.C4])
    exp_cash = 20000 - 3 * 88 + sold * 85
    exp_base = 3 - sold
    exp_nav = exp_cash + 100 * exp_base

    got_fills = [
        [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
        for r in m.fills(direct)
    ]
    assert all(int(r["received_at"]) == int(r["economic_at"]) + 20 for r in m.fills(direct))
    got = {
        "fills": got_fills,
        "accept_times": [
            [int(r["order_id"]), int(r["economic_at"])]
            for r in m.reports(direct) if r["report_kind"] == 1
        ],
        "cash_sum": int(sum(m.balances(direct)[0, 0][:3])),
        "base_sum": int(sum(m.balances(direct)[0, 1][:3])),
        "nav": int(direct.nav),
    }
    exp = {
        "fills": exp_fills,
        "accept_times": [[100, ARRIVAL - 1], [101, m.C3]],
        "cash_sum": exp_cash,
        "base_sum": exp_base,
        "nav": exp_nav,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG456", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"feedback": feedback, "path": path, "high": high, "low": low, "cut": cut},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_ag456_h2_reg_second85_depth1_baseline(request, feedback: str):
    market = m.cor12_market("OHLC")
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    bars[1]["payload"].update(open="85", high="85", low="85", close="85", volume="1")
    market = replace(market, execution_minutes=m.bundle("ag456-reg", (bars,), assets=m.ASSETS))
    req = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=m.C3) as warm:
        warm.drain(m.TimedActor())
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        out = warm.result(finalize=True)
    assert [(r["order_id"], r["fill_price_ticks"], r["side"] * r["fill_delta_lots"]) for r in m.fills(out)] == [
        (100, 88, 3), (101, 85, -1),
    ]
    assert out.nav == 20021
    _record({
        "round": "AG456", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"feedback": feedback},
    })


@pytest.mark.parametrize("mutation", ["filled_at_84", "overfilled_vol_3"])
def test_ag456_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fills": [[100, 88, 3, m.C3], [101, 85, -2, m.C4]], "cash_sum": 19906}
    bad = deepcopy(exp)
    if mutation == "filled_at_84":
        bad["fills"][1][1] = 84
    else:
        bad["fills"][1][2] = -3
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG456", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
