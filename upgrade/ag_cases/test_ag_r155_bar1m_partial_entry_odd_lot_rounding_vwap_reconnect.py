"""AG155 independent audit: BAR1M partial entry with NEW prices (2@100 + 3@103 -> 5 odd lots,
VWAP = 509/5 = 101.8, distinct from Codex's 2@92 + 4@95!), odd-lot share allocation (1/2 ->
2 TP lots + 3 runner lots), and RoundingMode comparison:
  - H1: RoundingMode.EXACT rejects non-integer VWAP 101.8 with explicit InvalidInput
        ("MODELED_BAR_PATH_EXECUTION_TERMINAL"); activation='parent_terminal_with_fill' is
        explicitly guarded by ContractError("UNSUPPORTED_MODELED_BAR_PATH_PROTECTION").
  - H2: RoundingMode.FLOOR vs CEILING vs HALF_EVEN across BOTH FEEDBACK_POLICIES and Low +-1 tick
        controls ('96', '97', '98'): verifies trigger vs fill tick separately AND modeled bar-path
        segment/distance cursor & clocks (segment 0 down-leg vs segment 1 rebound!).
  - H3: Cold Bar1MCloseStreamV1 checkpoint/restore across reconnect matches warm bit-for-bit
        and confirms NO stale TP is re-issued after parent reaches terminal state.

Goal: quantbt-ag-a535935-r154-r159 (GOAL_AG154_159_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261155.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import ActualFillBracket, ExecutionAlgorithmBundle, FillProfitTarget
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, orders, task, template
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import (
    ARRIVAL,
    ENTRY,
    TimedActor,
    protection_market,
    protection_request,
)

SEED = 20261155


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_fills_bal(got_fills, got_cash: int, got_base: int, exp_fills, exp_cash: int, exp_base: int) -> None:
    """Shared comparator for real BAR1M output and mutated real output."""
    assert got_fills == exp_fills, f"fills mismatch: {got_fills} != {exp_fills}"
    assert got_cash == exp_cash, f"cash mismatch: {got_cash} != {exp_cash}"
    assert got_base == exp_base, f"base mismatch: {got_base} != {exp_base}"


def _build_case(rounding: RoundingMode, path: str, *, activation: str = "full_fill", high2: str = "115", low2: str = "97"):
    base = protection_request(enabled=True, activation=activation, lots=5, stop_limit_distance=6, profit_share=QuantitySpecV1("share", 1, 2))
    comp = base.financial
    bracket = ActualFillBracket(
        activation=activation, anchor="activation_vwap", oco="fill", source="last",
        stop=LevelSpecV1("distance_ticks", 4), stop_rounding=rounding,
        stop_limit=LevelSpecV1("distance_ticks", 6),
        take_profits=(FillProfitTarget(
            trigger=LevelSpecV1("distance_ticks", 10), limit=LevelSpecV1("distance_ticks", 10),
            quantity=QuantitySpecV1("share", 1, 2), rounding=rounding,
        ),),
    )
    spec = task(bracket, place=template(order_id=ENTRY, price_ticks=103, demand_count=5),
                locus="native", starts_at=ARRIVAL - 1, submit_at=ARRIVAL - 1, maximum_actions=8, deadline_at=comp.as_of + 10)
    ord_b = replace(comp.order_bundle, algorithm_bundle=ExecutionAlgorithmBundle(tasks=(spec,)))
    mkt = protection_market(path, low="99", volume="2", open_price="100")
    bars = [x.to_dict() for x in mkt.execution_minutes.rows]
    # Minute 1: fills 2 @ 100; Minute 2: fills 3 @ 103 -> 5 odd lots, VWAP = 509/5 = 101.8!
    bars[0]["payload"].update(open="100", high="101", low="99", close="100", volume="2")
    bars[1]["payload"].update(open="103", high=high2, low=low2, close="103" if path == "OLHC" else "110", volume="10")
    return FinancialExecutionRequestV1(financial=replace(comp, order_bundle=ord_b)), replace(mkt, execution_minutes=bundle(f"ag155-{path}", (bars,), assets=ASSETS))


def test_ag155_h1_exact_rounding_and_terminal_activation_guards():
    """H1: Non-integer VWAP 509/5=101.8 fails closed under RoundingMode.EXACT; parent_terminal_with_fill
    is explicitly rejected by UNSUPPORTED_MODELED_BAR_PATH_PROTECTION."""
    req_exact, mkt_exact = _build_case(RoundingMode.EXACT, "OLHC")
    with pytest.raises(ValueError, match="MODELED_BAR_PATH_EXECUTION_TERMINAL"):
        endpoint().simulate(financial_request=req_exact, market_inputs=mkt_exact, strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0])

    req_term, mkt_term = _build_case(RoundingMode.FLOOR, "OLHC", activation="parent_terminal_with_fill")
    with pytest.raises(ContractError, match="UNSUPPORTED_MODELED_BAR_PATH_PROTECTION"):
        endpoint().simulate(financial_request=req_term, market_inputs=mkt_term, strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0])

    _record({"round": "AG155", "case": "h1_guards", "exact_err": "MODELED_BAR_PATH_EXECUTION_TERMINAL", "term_err": "UNSUPPORTED_MODELED_BAR_PATH_PROTECTION"})


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rounding,low2,exp_child_fill,exp_lots,exp_seg,exp_dist", [
    # FLOOR (stop=floor(101.8-4)=97, tp=floor(101.8+10)=111):
    #   low2=96 breaches 97 on segment 0 (dist 7) -> fills 96
    #   low2=97 touches 97 at turn -> fills NEXT tick 98 on segment 1 (rebound, dist 1)
    #   low2=98 misses 97 -> TP triggers 111, fills 112 (2 lots, 3 runner) on segment 1 (dist 14)
    (RoundingMode.FLOOR, "96", 96, 5, 0, 7),
    (RoundingMode.FLOOR, "97", 98, 5, 1, 1),
    (RoundingMode.FLOOR, "98", 112, 2, 1, 14),
    # CEILING (stop=ceil(101.8-4)=98):
    #   low2=96/97 breaches 98 on segment 0 (dist 6) -> fills 97
    #   low2=98 touches 98 at turn -> fills NEXT tick 99 on segment 1 (rebound, dist 1)
    (RoundingMode.CEILING, "96", 97, 5, 0, 6),
    (RoundingMode.CEILING, "97", 97, 5, 0, 6),
    (RoundingMode.CEILING, "98", 99, 5, 1, 1),
    # HALF_EVEN matches CEILING for 97.8 -> 98 and 111.8 -> 112
    (RoundingMode.HALF_EVEN, "97", 97, 5, 0, 6),
])
def test_ag155_h2_low_pm1_trigger_vs_fill_segment_and_both_feedbacks(feedback: str, rounding, low2: str, exp_child_fill: int, exp_lots: int, exp_seg: int, exp_dist: int):
    """H2: Verify trigger vs fill tick, segment 0 (down-leg) vs segment 1 (rebound), distance cursor,
    clocks (econ=240s, recv=240s+20ns), cash & base across BOTH FEEDBACK_POLICIES and Low +-1 tick."""
    req, mkt = _build_case(rounding, "OLHC", high2="115", low2=low2)
    res = endpoint().simulate(financial_request=req, market_inputs=mkt, strategy=TimedActor(), feedback_policy=feedback)
    fl = [(int(x["order_id"]), int(x["fill_price_ticks"]), int(x["fill_delta_lots"])) for x in fills(res)]
    exp_cash = 20_000 - (2 * 100 + 3 * 103) + exp_lots * exp_child_fill
    exp_base = 5 - exp_lots
    _assert_fills_bal(
        fl, int(balances(res)[0, 0][0]), int(balances(res)[0, 1][0]),
        [(100, 100, 2), (100, 103, 3), (101, exp_child_fill, exp_lots)], exp_cash, exp_base,
    )
    prov = res.native.modeled_bar_path_fills_v1()["rows"]
    assert (prov[2]["price_ticks"], prov[2]["segment"], prov[2]["distance_ticks"]) == (exp_child_fill, exp_seg, exp_dist)
    assert (int(fills(res)[2]["economic_at"]), int(fills(res)[2]["received_at"])) == (240_000_000_000, 240_000_000_020)

    # Real-output 1-tick mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_fills_bal(
            fl, int(balances(res)[0, 0][0]) + 1, int(balances(res)[0, 1][0]),
            [(100, 100, 2), (100, 103, 3), (101, exp_child_fill, exp_lots)], exp_cash, exp_base,
        )

    _record({"round": "AG155", "case": f"h2_{rounding.value}_low{low2}", "feedback": feedback, "child_fill": exp_child_fill, "lots": exp_lots, "seg": exp_seg, "dist": exp_dist, "cash": exp_cash})


def test_ag155_h3_cold_reconnect_no_duplicate_tp_after_terminal():
    """H3: Checkpoint strictly before minute-2 fill (horizon=C2+10), restore cold, finalize ->
    matches warm bit-for-bit with EXACTLY ONE TP child order (no stale TP re-issued after terminal)."""
    req, mkt = _build_case(RoundingMode.FLOOR, "OHLC", high2="113", low2="100")
    prepared = prepare_bar1m_close(req, mkt, feedback_policy=FEEDBACK_POLICIES[0])
    with Bar1MCloseStreamV1(prepared, horizon=C2 + 10) as stream:
        stream.drain(TimedActor())
        assert fills(stream.result()) == []
        snap = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag155-pre")
        stream.append(END, expected_generation=0)
        stream.drain(TimedActor())
        warm = stream.result(finalize=True)

    pkt = Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold_s, st = Bar1MCloseStreamV1.restore(prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=CALLER)
    assert st == b"ag155-pre"
    with cold_s:
        cold_s.append(END, expected_generation=0)
        cold_s.drain(TimedActor())
        cold = cold_s.result(finalize=True)

    assert facts(cold) == facts(warm)
    child_ids = [int(o["order_id"]) for o in orders(warm) if int(o["order_id"]) != ENTRY]
    assert child_ids == [101], f"expected single TP child, got {child_ids}"
    assert int(balances(cold)[0, 0][0]) == 19_715 and int(balances(cold)[0, 1][0]) == 3
    _record({"round": "AG155", "case": "h3_cold_reconnect_single_tp", "child_ids": child_ids, "warm_eq_cold": True})
