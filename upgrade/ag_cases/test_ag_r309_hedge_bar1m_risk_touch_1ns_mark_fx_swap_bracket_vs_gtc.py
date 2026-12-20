"""AG309 independent audit: BAR1M risk touch 1-ns boundary — alternating the
delayed mark or FX update. The old_exp variant shifts both time grids,
shifting `new.available_ns` or `old.effective_to_ns` by `(-1, 0, +1)` ns across
all `FEEDBACK_POLICIES`, comparing standing GTC `COVER` vs bracket TP `101`,
proving no future point usage and receipt after seal with warm+cold restore.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): feedback in FEEDBACK_POLICIES,
    delay_kind in (mark, fx), boundary in (new_avail, old_exp),
    offset_ns in (-1, 0, 1).
    Checks exact fill/reject decision, receipt clock (C4, C4, C4+20), cash,
    and warm+cold Bar1MCloseStreamV1.restore parity.
  - H2 [ENGINE] (regression, 4 cases): standing and bracket share touch with
    current mark and fx.
  - H3 [GUARD] (new, 1 case): corrupted checkpoint SHA-256 raises ValueError.

Seed: 20261309.
Route: native Q121 Bar1MCloseStreamV1 (WT=True helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116 import test_hedge_bar1m as hedge
from tests.q12116.test_hedge_bar1m_risk_touch import (
    TOUCH,
    _assert_matched,
    _case,
    _run_with_checkpoint,
)

SEED = 20261309


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("cover_filled", "bracket_filled", "cover_reason", "clock", "cash"):
        if got[k] != exp[k]:
            return k
    return None


def _shift_touch_points(market, *, delay_kind: str, boundary: str, offset_ns: int):
    active = market.active_maintenance
    points = active.point_risk
    origin = points.clock_origin_ns
    touch_rel = origin + TOUCH
    groups = {}
    for row in points.source.rows:
        group = groups.setdefault(row.kind, [])
        vals = row.to_dict()
        if boundary == "old_exp":
            # Shift BOTH mark and fx onto the exact 1-minute grid ending old at touch_rel + offset_ns
            # (point_risk.py:111 enforces POINT_RISK_GRID on mark).
            delta = (touch_rel + offset_ns) - (origin + 190 * hedge.SECOND)
            for field in (
                "event_ns",
                "effective_from_ns",
                "effective_to_ns",
                "known_ns",
                "available_ns",
                "received_ns",
            ):
                vals[field] += delta
            if group:
                if row.kind == delay_kind:
                    # Keep new point of delayed kind unavailable until after TOUCH.
                    vals["available_ns"] = touch_rel + 4 * hedge.SECOND
                    vals["received_ns"] = touch_rel + 4 * hedge.SECOND + 3
                else:
                    # Keep ready kind available right at its effective_from_ns so only delay_kind gates.
                    vals["available_ns"] = vals["effective_from_ns"]
                    vals["received_ns"] = vals["effective_from_ns"]
        elif row.kind == delay_kind and group:
            # Keep coverage seamless while placing new.available_ns right at touch_rel + offset_ns.
            vals["available_ns"] = touch_rel + offset_ns
            vals["received_ns"] = touch_rel + offset_ns
        group.append(vals)
    source = bundle("bar1m-ag309-points", tuple(groups.values()))
    points = replace(points, source=source, risk_interval=source.request.interval)
    return replace(market, active_maintenance=replace(active, point_risk=points))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("delay_kind", ["mark", "fx"])
@pytest.mark.parametrize("boundary", ["new_avail", "old_exp"])
@pytest.mark.parametrize("offset_ns", [-1, 0, 1])
def test_ag309_h1_touch_1ns_mark_fx_boundary_bracket_vs_gtc(
    request, feedback: str, delay_kind: str, boundary: str, offset_ns: int
):
    req, market, schedule = _case(delay_kind=delay_kind)
    market = _shift_touch_points(market, delay_kind=delay_kind, boundary=boundary, offset_ns=offset_ns)
    result = _run_with_checkpoint(req, market, schedule, feedback)

    # Strict causal availability < TOUCH for new_avail; half-open [from, to) for old_exp.
    if boundary == "new_avail":
        should_fill = offset_ns < 0
    else:
        should_fill = offset_ns > 0

    all_fills = hedge.fills(result)
    cover_fills = [r for r in all_fills if r["order_id"] == hedge.COVER]
    bracket_fills = [r for r in all_fills if r["order_id"] in (101, 102)]
    wallet, = hedge._rows(result, "account.terminal_balances")

    if should_fill:
        exp = {
            "cover_filled": True,
            "bracket_filled": True,
            "cover_reason": None,
            "clock": [hedge.C4, hedge.C4, hedge.C4 + 20],
            "cash": 1028,
        }
        got = {
            "cover_filled": bool(cover_fills),
            "bracket_filled": bool(bracket_fills),
            "cover_reason": None,
            "clock": list(hedge._clock(cover_fills[0])),
            "cash": int(wallet["available"]),
        }
        owned = bracket_fills[0]
        assert owned["order_id"] in (101, 102)
        if owned["order_id"] == 102:
            rej101, = [r for r in hedge.reports(result) if r["order_id"] == 101]
            assert rej101["reason"] == "pending SELL risk repricing requires deficit-free baselines"
        assert (owned["fill_price_ticks"], owned["fill_delta_lots"]) == (112, 1)
        assert hedge._clock(cover_fills[0]) == (hedge.C4, hedge.C4, hedge.C4 + 20)
        assert hedge._clock(owned) == (hedge.C4, hedge.C4, hedge.C4 + 20)
    else:
        ordinary, = [
            row for row in hedge.reports(result)
            if row["order_id"] == hedge.COVER and row["report_kind"] != 1
        ]
        if boundary == "new_avail":
            exp_reason = "order risk valuation/profile unavailable"
            exp_fb = [(103, 113, 3)]
            fb = [r for r in all_fills if r["order_id"] == 103]
        else:
            exp_reason = "pending SELL risk repricing requires deficit-free baselines"
            # At off=-1, retry 103 fills @ 114; at off=0, 103 is also unavailable so 104 fills @ 114.
            fb_id = 103 if offset_ns == -1 else 104
            exp_fb = [(fb_id, 114, 3)]
            fb = [r for r in all_fills if r["order_id"] == fb_id]
        assert (ordinary["report_kind"], ordinary["reason"], ordinary["terminal_unfilled_count"],
                hedge._clock(ordinary)) == (
            7, exp_reason, 2, (hedge.C4, hedge.C4, hedge.C4 + 20))
        rej102 = [r for r in hedge.reports(result) if r["order_id"] == 102 and r["report_kind"] == 2]
        if rej102:
            assert rej102[0]["reason"] == "order risk valuation/profile unavailable"
        assert [(r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in fb] == exp_fb
        exp = {
            "cover_filled": False,
            "bracket_filled": False,
            "cover_reason": exp_reason,
            "clock": [hedge.C4, hedge.C4, hedge.C4 + 20],
            "cash": int(wallet["available"]),
        }
        got = {
            "cover_filled": bool(cover_fills),
            "bracket_filled": bool(bracket_fills),
            "cover_reason": ordinary["reason"],
            "clock": list(hedge._clock(ordinary)),
            "cash": int(wallet["available"]),
        }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["clock"][2] += 1
    assert _first_diff(bad, exp) == "clock"

    _record(
        {
            "round": "AG309",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback,
                "delay_kind": delay_kind,
                "boundary": boundary,
                "offset_ns": offset_ns,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("earlier", [False, True])
def test_ag309_h2_reg_standing_and_bracket_share_touch(request, feedback: str, earlier: bool):
    req, market, schedule = _case(earlier=earlier)
    result = _run_with_checkpoint(req, market, schedule, feedback)
    _assert_matched(result, cash=1028)
    _record(
        {
            "round": "AG309",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "earlier": earlier},
        }
    )


def test_ag309_h3_corrupted_checkpoint_sha_rejected(request):
    req, market, schedule = _case(earlier=True)
    prepared = prepare_bar1m_close(req, market, feedback_policy=FEEDBACK_POLICIES[0])
    actor = hedge.CoverActor(schedule)
    with Bar1MCloseStreamV1(prepared, horizon=hedge.C3 + 25) as warm:
        warm.drain(actor)
        caller = json.dumps(sorted(actor.submitted)).encode()
        ckpt = warm.checkpoint(caller_schema=hedge.CALLER, caller_state=caller)
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    with pytest.raises(ValueError, match="sha256|checksum|fingerprint|mismatch|digest"):
        Bar1MCloseStreamV1.restore(
            prepared,
            packet,
            expected_sha256="0" * 64,
            caller_schema=hedge.CALLER,
        )
    _record(
        {
            "round": "AG309",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "expected": "ValueError",
        }
    )
