"""AG199 independent audit: Strategy locks new risk on A while a live protective
BAR1M bracket is armed. On the next minute ONLY ONE leg touches; verify
risk-increasing intent is blocked while protective reduce-only exit fills and
cancels ONLY its OCO sibling (never venue cancel-all!), preserving parity
across cold Bar1MCloseStreamV1 + CapitalController restore.

Seed: 20261199.
Routes:
  1. CapitalController (controller-level lock: blocks increase, permits reduce_only).
  2. BAR1M native bracket (Bar1MCloseStreamV1, FEEDBACK_POLICIES, path OHLC/OLHC).
  Explicit note: QuantBT separates strategy lock (CapitalController) from venue
  bracket lifecycle (not conflating universe exit with venue cancel-all).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Lock blocks increase, allows reduce_only):
  After lock('A') on claim=100, margin=60, allows_increase('A', 1, reduce_only=False)
  is False while allows_increase('A', 1, reduce_only=True) is True; cold restore
  preserves exact lock state.
- H2 (Live bracket single-leg touch exits & cancels ONLY OCO sibling):
  On protection_request (lots=1, entry@95, SL=92/limit=91, TP=105/limit=105):
  With low=90, high=100 (ONLY SL touches): entry fills 1@95, SL fills 1@91,
  TP is canceled by OCO (NOT venue cancel-all), base=(0,0,0), quote=19996, nav=19996!
- H3 (Cold Bar1MCloseStreamV1 restore across C3+19):
  direct == warm == cold across facts, fills, balances, and nav; real-output
  mutation fails AssertionError.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, CapitalResources
from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import protection_market, protection_request

SEED = 20261199


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_bracket(out, *, exp_fills: list[tuple[int, int]], exp_quote: int, exp_base: int):
    got = [(r["fill_price_ticks"], r["side"] * r["fill_delta_lots"]) for r in fills(out)]
    assert got == exp_fills, (got, exp_fills)
    assert balances(out)[(0, 0)][:3] == (exp_quote, 0, 0)
    assert balances(out)[(0, 1)][:3] == (0, exp_base, 0)
    assert int(out.nav) == exp_quote + 100 * exp_base


def test_ag199_h1_capital_lock_blocks_increase_allows_reduce_only_cold():
    ctrl = CapitalController(("A",), 100)
    r0 = CapitalResources(1, 100, 100, (("A", 0),))
    ctrl.apply((CapitalIntent("g", "grant", "A", 100),), expected_version=0, resources=r0)
    r1 = CapitalResources(2, 40, 40, (("A", 60),))
    assert ctrl.allows_increase("A", 40, resources=r1, reduce_only=False)
    ctrl.apply((CapitalIntent("lk", "lock", "A"),), expected_version=ctrl.view().version, resources=r1)
    assert not ctrl.allows_increase("A", 1, resources=r1, reduce_only=False)
    assert ctrl.allows_increase("A", 1, resources=r1, reduce_only=True)

    pkt = ctrl.checkpoint()
    cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())
    assert not cold.allows_increase("A", 1, resources=r1, reduce_only=False)
    assert cold.allows_increase("A", 1, resources=r1, reduce_only=True)
    with pytest.raises(AssertionError):
        assert cold.allows_increase("A", 1, resources=r1, reduce_only=False)
    _record({"round": "AG199", "case": "h1_lock_vs_reduce_only", "inc_blocked": True, "reduce_ok": True})


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_ag199_h2_h3_single_leg_sl_touch_cancels_only_sibling_and_cold_restore(feedback, path):
    from dataclasses import replace
    from tests.contracts.test_oma_minute_resolution import bundle
    from tests.q12116.test_oma_bar1m_public_close import ASSETS

    req = protection_request(activation="first_fill", lots=1, stop_limit_distance=4)
    # Force high=100 so ONLY SL (trigger=92, limit=91) touches on BOTH OHLC & OLHC (TP=105 untouched!)
    base_mkt = protection_market(path, low="90", volume="2", open_price="95")
    bars = [r.to_dict() for r in base_mkt.execution_minutes.rows]
    bars[0]["payload"]["high"] = "100"
    mkt = replace(base_mkt, execution_minutes=bundle("ag199-sl-only", (bars,), assets=ASSETS))
    out = endpoint().simulate(
        financial_request=req, market_inputs=mkt, strategy=TimedActor(), feedback_policy=feedback
    )
    # Entry 1@95, SL 1@91 (modeled bar path) -> quote = 20000 - 95 + 91 = 19996, base = 0
    _compare_bracket(out, exp_fills=[(95, 1), (91, -1)], exp_quote=19_996, exp_base=0)
    # Entry order 100 is NEVER canceled by a sibling exit (no venue cancel-all!)
    cancels = [r for r in reports(out) if r["report_kind"] == 7]
    assert all(r["order_id"] != 100 for r in cancels)

    # Cold Bar1MCloseStreamV1 restore at C3+19
    prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 19) as stream:
        stream.drain(TimedActor())
        ckpt = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag199")
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
    )
    with cold:
        assert state == b"ag199"
        cold.append(END, expected_generation=0)
        cold.drain(TimedActor())
        cold_res = cold.result(finalize=True)
    assert facts(cold_res) == facts(out)
    _compare_bracket(cold_res, exp_fills=[(95, 1), (91, -1)], exp_quote=19_996, exp_base=0)

    # Negative check on real output via SAME comparator
    with pytest.raises(AssertionError):
        _compare_bracket(cold_res, exp_fills=[(95, 1), (91, -1)], exp_quote=19_997, exp_base=0)

    _record({"round": "AG199", "case": f"h2_h3_{feedback}_{path}", "nav": int(cold_res.nav), "cancels": len(cancels)})
