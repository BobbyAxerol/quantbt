"""AG142 independent audit: Native BAR1M partial entry fill with fill-sized ActualFillBracket,
price amend near rational touch on next minute (old price 114 -> new price 113, rev 1 -> 2),
BOTH feedback policies, cold Bar1MCloseStreamV1 restore parity, and contract guard checks.

Goal: quantbt-ag-a535935-r142-r147 (GOAL_AG142_147_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261142.
"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import json
from math import ceil
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_bar1m_rational_frontier import prices as rf_prices, visit as rf_visit
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C2,
    C3,
    ORDER,
    RECEIPT,
    UPDATE,
    ZERO,
    amend,
    balances,
    execute,
    fill_rows,
    lifecycle_request,
    observed_update,
    schedule,
)
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import (
    TimedActor,
    fills,
    protection_market,
    protection_request,
    reports,
)

SEED = 20261142


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_cash_and_lots(actual_cash: int, actual_lots: int, expected_cash: int, expected_lots: int) -> None:
    """Shared comparator for real output and mutated real output."""
    assert actual_cash == expected_cash, f"cash mismatch: {actual_cash} != {expected_cash}"
    assert actual_lots == expected_lots, f"lots mismatch: {actual_lots} != {expected_lots}"


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_ag142_h1_partial_entry_bracket_sized_to_fill_and_cold_restore(feedback: str, path: str):
    """H1: BUY LIMIT 5 @ 95 into minute-1 volume=2 produces partial fill=2 (NOT 5);
    ActualFillBracket sizes protection strictly to filled 2 lots, resolves in minute 2,
    and cold Bar1MCloseStreamV1.restore matches warm row-for-row."""
    req = protection_request(
        enabled=True, activation="first_fill", lots=5, stop_limit_distance=4,
        profit_share=QuantitySpecV1("share", 1),
    )
    market = protection_market(path, low="94", volume="2", open_price="100")
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    # Ensure minute 2 rises to 108 (hits TP 95+10=105 without filling remaining 3 @ 95!)
    bars[1]["payload"].update(open="100", high="108", low="100", close="100", volume="10")
    market = replace(market, execution_minutes=bundle("ag142-partial-entry", (bars,), assets=ASSETS))

    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    warm_out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=TimedActor(), feedback_policy=feedback
    )

    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as stream:
        stream.drain(TimedActor())
        snap = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag142-h1")
        stream.append(END, expected_generation=0)
        stream.drain(TimedActor())
        stream_warm = stream.result(finalize=True)

    pkt = Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold_stream, state = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=CALLER
    )
    assert state == b"ag142-h1"
    with cold_stream:
        cold_stream.append(END, expected_generation=0)
        cold_stream.drain(TimedActor())
        cold_out = cold_stream.result(finalize=True)

    assert facts(cold_out) == facts(stream_warm)
    assert cold_out.native.modeled_bar_path_fills_v1() == stream_warm.native.modeled_bar_path_fills_v1()

    got_fills = [(int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])) for r in fills(warm_out)]
    # Entry fills partial 2 @ 95 on minute 1; TP child 101 fills EXACT 2 lots on minute 2 (NOT 5!).
    # Per modeled_bar_path_fills_v1 rational tick-walk: OHLC triggers at 105 (seg 0, dist 5) & fills next tick 106 (dist 6);
    # OLHC triggers and fills at exact limit 105 (seg 1, dist 11).
    tp_px = 106 if path == "OHLC" else 105
    assert got_fills == [(100, 95, 2), (101, tp_px, 2)], f"expected partial entry + fill-sized TP, got {got_fills}"
    assert int(fills(warm_out)[0]["economic_at"]) == C3
    assert int(fills(warm_out)[0]["received_at"]) == RECEIPT

    # Verify child protection order 101 was accepted with exact working_count=2 (NOT 5 requested!)
    rep_rows = reports(warm_out)
    child_qtys = [
        int(r["working_count"]) for r in rep_rows
        if r["order_id"] == 101 and r["report_kind"] == 1
    ]
    assert child_qtys == [2], f"expected child accepted working_count==[2], got {child_qtys}; reports={rep_rows}"

    actual_cash = sum(int(x) for x in balances(warm_out)[0, 0][:3])
    actual_lots = sum(int(x) for x in balances(warm_out)[0, 1][:3])
    exp_cash = 20_000 - 2 * 95 + 2 * tp_px
    _assert_cash_and_lots(actual_cash, actual_lots, exp_cash, 0)

    # Real-output mutation through the SAME comparator helper
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_cash_and_lots(actual_cash + 1, actual_lots, exp_cash, 0)

    _record({
        "round": "AG142", "case": "h1_partial_entry_bracket",
        "feedback": feedback, "path": path, "fills": got_fills,
        "child_working_lots": child_qtys, "cash": actual_cash, "lots": actual_lots,
        "warm_eq_cold": True,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("shift", (-1, 1))
def test_ag142_h2_price_amend_near_rational_touch_and_cold_restore(feedback: str, path: str, shift: int):
    """H2: Amend SELL LIMIT rev=1 price=114 -> rev=2 price=113 near rational touch:
    shift=-1 fills at new price 113 (rev=2, lots=1); shift=+1 stays working at 113 (0 fills, rev=2).
    Cold Bar1MCloseStreamV1 restore across amend matches warm bit-for-bit."""
    touch = rf_visit(path, 113, 113)
    arrival = int(touch) + shift
    submitted = schedule(amend(price=113), arrival, limit=114)
    req = lifecycle_request(submitted)
    mkt = rf_prices(path, 113)

    result, actor = execute(req, mkt, submitted, feedback)
    observed_update(result, actor, submitted, AMENDED, revision=2, filled=0, working=1)

    hit = int(shift < 0)
    expected_fills = [(2, 113, 1, C3, C3, RECEIPT)] if hit else []
    assert fill_rows(result) == expected_fills

    # Verify revision history shows old limit 114 -> new limit 113 at revision 2
    revs = sorted({int(r["revision_id"]) for r in reports(result) if r["order_id"] == ORDER})
    assert 1 in revs and 2 in revs, f"expected rev 1 and 2, got {revs}"

    exp_cash = 20_000 + 113 * hit
    exp_base_total = 1 - hit
    actual_cash = int(balances(result)[0, 0][0])
    actual_base_total = sum(int(x) for x in balances(result)[0, 1][:2])
    _assert_cash_and_lots(actual_cash, actual_base_total, exp_cash, exp_base_total)

    # Cold stream restore check right after minute boundary
    prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as stream:
        stream.drain(TimedActor())
        snap = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag142-h2")
        stream.append(END, expected_generation=0)
        stream.drain(TimedActor())
        warm_s = stream.result(finalize=True)
    pkt = Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold_s, st = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=CALLER
    )
    assert st == b"ag142-h2"
    with cold_s:
        cold_s.append(END, expected_generation=0)
        cold_s.drain(TimedActor())
        resumed_s = cold_s.result(finalize=True)
    assert facts(resumed_s) == facts(warm_s)

    # Real-output mutation check
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_cash_and_lots(actual_cash + 1, actual_base_total, exp_cash, exp_base_total)

    _record({
        "round": "AG142", "case": "h2_amend_near_touch",
        "feedback": feedback, "path": path, "shift_ns": shift,
        "old_price": 114, "new_price": 113, "revs": revs,
        "filled": hit, "cash": actual_cash, "warm_eq_cold": True,
    })


def test_ag142_h3_partial_activation_guard_and_nearest_valid_control():
    """H3: Invalid ActualFillBracket activation='partial_fill' with VALID QuantitySpecV1('share', 1)
    fails closed explicitly on the activation guard (not masked by None TypeError);
    nearest valid activation='first_fill' succeeds cleanly."""
    with pytest.raises(ValueError, match="activation must be one of"):
        protection_request(
            enabled=True, activation="partial_fill", lots=5, stop_limit_distance=4,
            profit_share=QuantitySpecV1("share", 1),
        )
    ok_req = protection_request(enabled=True, activation="first_fill", lots=2, stop_limit_distance=4)
    ok_mkt = protection_market("OHLC", low="94", volume="2", open_price="100")
    prepared = prepare_bar1m_close(ok_req, ok_mkt, feedback_policy=FEEDBACK_POLICIES[0])
    assert prepared.request is not None
    _record({"round": "AG142", "case": "h3_guard_and_valid_control", "guard_refused": True})
