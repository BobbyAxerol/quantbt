"""AG149 independent audit: Native BAR1M multi-slice parent fill at TWO distinct prices (2@92 + 4@95),
ActualFillBracket sizing & anchor comparison ('first_fill' anchor=92 vs 'full_fill' VWAP anchor=94),
OHLC vs OLHC swapping extrema so child TP fires BEFORE parent slice 2 on OHLC (and AFTER on OLHC),
both FEEDBACK_POLICIES, and cold Bar1MCloseStreamV1 checkpoint cut strictly BEFORE activation.

Goal: quantbt-ag-a535935-r148-r153 (GOAL_AG148_153_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261149.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import (
    TimedActor,
    balances,
    fills,
    protection_market,
    protection_request,
    reports,
)

SEED = 20261149


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_fills_and_cash(actual_fills, actual_cash: int, exp_fills, exp_cash: int) -> None:
    """Shared comparator for real output and mutated real output."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_cash == exp_cash, f"cash mismatch: {actual_cash} != {exp_cash}"


def _two_slice_market(path: str):
    """Minute 1: open=92, high=93, low=91, close=92, vol=2 -> fills slice 1 (2 @ 92, improved below 95!).
    Minute 2: open=100, high=106, low=94, close=96, vol=10:
      - OHLC (100->106->94->96): TP (92+10=102) triggers & fills 2 BEFORE parent slice 2 (4 @ 95)!
      - OLHC (100->94->106->96): parent slice 2 (4 @ 95) fills BEFORE 106 triggers TP!"""
    mkt = protection_market(path, low="91", volume="2", open_price="92")
    bars = [r.to_dict() for r in mkt.execution_minutes.rows]
    bars[0]["payload"].update(open="92", high="93", low="91", close="92", volume="2")
    bars[1]["payload"].update(open="100", high="106", low="94", close="96", volume="10")
    return replace(mkt, execution_minutes=bundle("ag149-multislice", (bars,), assets=ASSETS))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_ag149_h1_h2_multislice_first_fill_swap_extrema_and_cold_ckpt_before_activation(feedback: str, path: str):
    """H1/H2: Parent BUY LIMIT 6 @ 95 fills slice 1 (2 @ 92) on minute 1; child TP fires at 102+
    BEFORE slice 2 (4 @ 95) on OHLC, and AFTER slice 2 on OLHC. Cold checkpoint strictly BEFORE
    activation (horizon=C2+10, 0 fills) matches warm bit-for-bit."""
    req = protection_request(
        enabled=True, activation="first_fill", lots=6, stop_limit_distance=4,
        profit_share=QuantitySpecV1("share", 1),
    )
    mkt = _two_slice_market(path)
    prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)

    # Checkpoint strictly BEFORE activation (horizon=C2+10 -> 0 fills!)
    with Bar1MCloseStreamV1(prepared, horizon=C2 + 10) as stream:
        stream.drain(TimedActor())
        pre = stream.result()
        assert fills(pre) == [], f"expected 0 fills before activation, got {fills(pre)}"
        snap = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag149-pre-act")
        stream.append(END, expected_generation=0)
        stream.drain(TimedActor())
        warm = stream.result(finalize=True)

    pkt = Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold_s, st = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=CALLER
    )
    assert st == b"ag149-pre-act"
    with cold_s:
        cold_s.append(END, expected_generation=0)
        cold_s.drain(TimedActor())
        cold = cold_s.result(finalize=True)

    assert facts(cold) == facts(warm)
    assert cold.native.modeled_bar_path_fills_v1() == warm.native.modeled_bar_path_fills_v1()

    got = [(int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])) for r in fills(warm)]
    actual_cash = int(balances(warm)[0, 0][0])
    actual_base_avail = int(balances(warm)[0, 1][0])
    actual_base_resv = int(balances(warm)[0, 1][1])

    # Literal expected fills & balances per fill_bracket.rs:403-449:
    # activation_vwap/first_fill freezes the anchor price (92+10=102 -> child fills next tick 103),
    # while child quota scales up with actual_entry_lots (2 on OHLC before slice 2; 6 on OLHC after slice 2).
    if path == "OHLC":
        exp_fills = [(100, 92, 2), (101, 103, 2), (100, 95, 4)]
        exp_cash, exp_base_avail, exp_base_resv = 19_642, 0, 4
    else:
        exp_fills = [(100, 92, 2), (100, 95, 4), (101, 103, 6)]
        exp_cash, exp_base_avail, exp_base_resv = 20_054, 0, 0

    _assert_fills_and_cash(got, actual_cash, exp_fills, exp_cash)
    assert (actual_base_avail, actual_base_resv) == (exp_base_avail, exp_base_resv), (
        f"base wallet mismatch on {path}: {(actual_base_avail, actual_base_resv)} != {(exp_base_avail, exp_base_resv)}"
    )
    assert int(balances(warm)[0, 0][1]) == 0

    # Real-output mutation check through SAME comparator helper (against literal expected!)
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_fills_and_cash(got, actual_cash + 1, exp_fills, exp_cash)

    _record({
        "round": "AG149", "case": "h1_h2_multislice_first_fill",
        "feedback": feedback, "path": path, "fills": got,
        "child_before_slice2": path == "OHLC",
        "cash": actual_cash, "base_avail": actual_base_avail, "base_resv": actual_base_resv,
        "warm_eq_cold": True,
    })


def test_ag149_h3_first_fill_vs_full_fill_vwap_anchor_difference():
    """H3: On the identical two-slice parent (2@92 + 4@95), 'first_fill' anchors TP at 92+10=102
    (fills next tick 103, sized=6 on OLHC), while 'full_fill' waits for both slices and anchors
    VWAP at (2*92+4*95)/6 = 94 (+10 = 104, fills next tick 105, sized=6 on OLHC; OHLC already
    passed 106 so child stays unexecuted with 6 base available)."""
    mkt_olhc = _two_slice_market("OLHC")
    mkt_ohlc = _two_slice_market("OHLC")
    r_first = endpoint().simulate(
        financial_request=protection_request(enabled=True, activation="first_fill", lots=6, stop_limit_distance=4, profit_share=QuantitySpecV1("share", 1)),
        market_inputs=mkt_olhc, strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0],
    )
    r_full_olhc = endpoint().simulate(
        financial_request=protection_request(enabled=True, activation="full_fill", lots=6, stop_limit_distance=4, profit_share=QuantitySpecV1("share", 1)),
        market_inputs=mkt_olhc, strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0],
    )
    r_full_ohlc = endpoint().simulate(
        financial_request=protection_request(enabled=True, activation="full_fill", lots=6, stop_limit_distance=4, profit_share=QuantitySpecV1("share", 1)),
        market_inputs=mkt_ohlc, strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0],
    )
    f_first = [(int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])) for r in fills(r_first)]
    f_full_olhc = [(int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])) for r in fills(r_full_olhc)]
    f_full_ohlc = [(int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])) for r in fills(r_full_ohlc)]

    assert f_first == [(100, 92, 2), (100, 95, 4), (101, 103, 6)]
    assert int(balances(r_first)[0, 0][0]) == 20_054
    assert f_full_olhc == [(100, 92, 2), (100, 95, 4), (101, 105, 6)]
    assert int(balances(r_full_olhc)[0, 0][0]) == 20_066
    assert f_full_ohlc == [(100, 92, 2), (100, 95, 4)]
    assert int(balances(r_full_ohlc)[0, 0][0]) == 19_436
    assert int(balances(r_full_ohlc)[0, 1][0]) == 6
    _record({
        "round": "AG149", "case": "h3_first_vs_full_vwap_anchor",
        "first_olhc": f_first, "full_olhc": f_full_olhc, "full_ohlc": f_full_ohlc,
    })
