"""AG338 independent audit: BAR1M minute protection gap competition — stop
triggered after partial TP (`clip=3`), changing ONLY the recovery minute's
liquidity (`depth in (0, 2, 6, 12)`) while keeping endpoint closes fixed (`100`
and `87`, `high=92`), checking cold restore via `Bar1MCloseStreamV1.restore` at
both seal horizons (`C3+19` and `C4+19`) across both `FEEDBACK_POLICIES` and
paths (`OHLC`, `OLHC`), plus real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): feedback in FEEDBACK_POLICIES, path in (OHLC, OLHC),
    depth in (0, 2, 6, 12).
    Note: uses 2-minute `cor12_market` layout (bar 1 volume varied, bar 0 and
    endpoint closes fixed). Verifies exact fills, `balances`, `nav`, cold
    restore `facts(resumed) == facts(out)`, `modeled_bar_path_fills_v1()`, and
    real-`got` mutation.
  - H2 [regression, ENGINE] (4 cases): `test_partial_profit_then_gap_no_extrapolation`
    subset (feedback in FEEDBACK_POLICIES, depth in (2, 12), path=OHLC, clip=1, high=91).
  - H3 [new, GUARD] (2 cases): corrupted `expected_sha256` rejected by
    `Bar1MCloseStreamV1.restore` (feedback in FEEDBACK_POLICIES).

Seed: 20261338.
Route: oma_bar1m_public_close + Bar1MCloseStreamV1 (SEQUENTIAL & SEALED_BATCH).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills
from tests.q12116.test_minute_protection_gap_competition import case
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_request

SEED = 20261338


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "base_held", "nav", "cash"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("depth", [0, 2, 6, 12])
def test_ag338_h1_bar1m_gap_competition_mid_depth_restore(
    request, feedback: str, path: str, depth: int
):
    req = cor12_request()
    market = case(path, 3, 92, depth)
    out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=TimedActor(), feedback_policy=feedback
    )
    stop = min(6, depth)
    second = min(1, max(0, depth - stop))
    exp_fills = [[95, 10, C3], [106, -3, C3]]
    if stop:
        exp_fills.append([91, -stop, C4])
    if second:
        exp_fills.append([92, -second, C4])
    exp_cash = 20000 - sum(px * q for px, q, _ in exp_fills)
    exp_rem = 10 - 3 - stop - second
    exp_nav = exp_cash + 100 * exp_rem

    # Cold restore at C3+19 (before bar 1) for depth in (0, 2, 6), at C4+19 for depth=12
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    horizon = (C4 if depth == 12 else C3) + 19
    with Bar1MCloseStreamV1(prepared, horizon=horizon) as stream:
        stream.drain(TimedActor())
        ckpt = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag338")
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
    )
    with cold:
        assert state == b"ag338"
        cold.append(END, expected_generation=0)
        cold.drain(TimedActor())
        resumed = cold.result(finalize=True)
        assert facts(resumed) == facts(out)
        assert resumed.native.modeled_bar_path_fills_v1() == out.native.modeled_bar_path_fills_v1()

    got = {
        "fills": [[int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])] for r in fills(out)],
        "base_held": int(balances(out)[0, 1][1]),
        "nav": int(out.nav),
        "cash": int(sum(balances(out)[0, 0][:3])),
    }
    exp = {
        "fills": exp_fills,
        "base_held": exp_rem,
        "nav": exp_nav,
        "cash": exp_cash,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG338",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path, "depth": depth, "horizon": horizon},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [2, 12])
def test_ag338_h2_reg_partial_profit_then_gap(request, feedback: str, depth: int):
    req = cor12_request()
    market = case("OHLC", 1, 91, depth)
    out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=TimedActor(), feedback_policy=feedback
    )
    stop = min(6, depth)
    expected = [(95, 10, C3), (106, -1, C3), (91, -stop, C4)]
    assert [
        (r["fill_price_ticks"], r["side"] * r["fill_delta_lots"], r["economic_at"])
        for r in fills(out)
    ] == expected
    assert out.nav == 20000 - sum(p * n for p, n, _ in expected) + 100 * (9 - stop)
    _record(
        {
            "round": "AG338",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "depth": depth},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag338_h3_corrupt_checkpoint_sha_rejected(request, feedback: str):
    prepared = prepare_bar1m_close(cor12_request(), case("OHLC", 3, 92, 6), feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 19) as stream:
        stream.drain(TimedActor())
        ckpt = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag338")
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    with pytest.raises(ValueError, match="sha256|digest|fingerprint|mismatch"):
        Bar1MCloseStreamV1.restore(
            prepared, packet, expected_sha256="f" * 64, caller_schema=CALLER
        )
    _record(
        {
            "round": "AG338",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "ValueError",
        }
    )
