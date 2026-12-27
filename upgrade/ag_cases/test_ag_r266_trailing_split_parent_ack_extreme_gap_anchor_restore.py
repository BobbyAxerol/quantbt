"""AG266 independent audit: Split-parent two-price entry reversing immediately
after the second fill, with shifted fill-ACK latency across the extreme anchor,
separating anchor price, trailing trigger price, and gap execution price across
both sides and cold checkpoint/restore boundaries.

Hypotheses:
  - H1 [ENGINE]: Entry clips `clip` @ 100 (t=4) and `5-clip` @ px(2) (t=5) with
    shifted `feedback_latency_ns in (1, 3)` (ACK arrives BEFORE vs AFTER extreme
    anchor `px(14)` at t=7). Trailing distance=5 sets trigger at `px(9)` (obs at
    t=8/10), gap quote at t=9/11 executes at `px(6)` (distinct from anchor `px(14)`
    AND trigger `px(9)`!), residual `clip` exits at `px(19)` (t=13). Independent
    integer oracle checks `(economic_at, received_at, fill_delta_lots, fill_price_ticks)`
    and terminal NAV (`20000 - 2*(5-clip) + 6*(5-clip) + 19*clip == 20000 + 4*(5-clip) + 19*clip`).
  - H2 [ENGINE]: Cold `restart(prefix(cut), full)` at `cut in (4, 5, 7, 8, 9, 10, 11)`
    matches direct across reports, `account.cash_postings`, `account.position_postings`,
    and NAV.
  - H3 [ENGINE+GUARD]: Single-field negative mutation on `_first_diff` (mutating
    gap fill price from `px(6)` to trigger price `px(9)`, or shifting 1 `received_at`
    by +1) pinpoints exact `(idx, field)`; invalid `TrailingDistance(kind='ticks', value=0)`
    raises `ValueError`.

Seed: 20261266.
Route: QuantBTEndpoint.fill_replay / native trailing (WT=True helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import TrailingDistance
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261266


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _extract_fills(result) -> list[dict]:
    return [
        {
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "fill_delta_lots": int(r["fill_delta_lots"]),
            "fill_price_ticks": int(r["fill_price_ticks"]),
        }
        for r in reports(result)
        if r["fill_delta_lots"]
    ]


def _first_diff(got: dict, exp: dict):
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for fld in ("economic_at", "received_at", "fill_delta_lots", "fill_price_ticks"):
            if gf[fld] != ef[fld]:
                return (i, fld)
    if got["nav"] != exp["nav"]:
        return "nav"
    return None


def _fixture(side: int, clip: int, lat: int, end: int) -> FinancialExecutionRequestV1:
    def px(offset: int) -> int:
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    # Distinct prices:
    #   entry: 100 (t=4, clip) and px(2) (t=5, 5-clip)
    #   extreme anchor: px(14) (t=7) -> trailing trigger (dist=5): px(9)
    #   obs crossing trigger: px(9) at t=8 (and rebound obs px(10) at t=10)
    #   gap execution quote: px(6) at t=9 (strictly past trigger px(9), distinct from anchor px(14) & trigger px(9)!)
    #   residual exit: px(19) at t=13 (obs px(20) at t=12)
    points = ((6, 2), (7, 14), (8, 9), (10, 10), (12, 20))
    obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end)
    quotes = (
        _quote(11, 4, side, clip, 100),
        _quote(12, 5, side, 5 - clip, px(2)),
        _quote(13, 9, -side, 5 - clip, px(6)),
        _quote(14, 13, -side, 5, px(19)),
    )
    orders = replace(
        b,
        profile=replace(b.profile, feedback_latency_ns=lat),
        algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
        opportunities=tuple(q for q in quotes if q.available_at <= end),
    )
    risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=end))
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            order_bundle=orders,
            as_of=end,
            risk_request=risk,
            carry_bundle=CarryBundle(()),
        )
    )


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("clip", (1, 4))
@pytest.mark.parametrize("lat", (1, 3))
@pytest.mark.parametrize("cut", (4, 5, 7, 8, 9, 10, 11))
def test_ag266_h1_h2_split_parent_ack_shift_gap_distinct_from_anchor_and_trigger(
    side: int, clip: int, lat: int, cut: int
):
    def px(offset: int) -> int:
        return 100 + side * offset

    full = _fixture(side, clip, lat, 100)
    direct = _simulate(full)
    cold = restart(_fixture(side, clip, lat, cut), full)

    # Verify restore parity on reports & ledger pages (H2)
    assert reports(cold) == reports(direct)
    for page in ("account.cash_postings", "account.position_postings"):
        assert (
            cold.financial_audit_page(page, 0)["rows"]
            == direct.financial_audit_page(page, 0)["rows"]
        )

    # Independent integer oracle (H1):
    # Entry 1: clip @ 100 (t=4), Entry 2: (5-clip) @ px(2) (t=5)
    # Gap exit: (5-clip) @ px(6) (t=9) -> PnL = (6 - 2) * (5 - clip) = 4 * (5 - clip)
    # Residual exit: clip @ px(19) (t=13) -> PnL = (19 - 0) * clip = 19 * clip
    exp = {
        "fills": [
            {"economic_at": 4, "received_at": 4 + lat, "fill_delta_lots": clip, "fill_price_ticks": 100},
            {"economic_at": 5, "received_at": 5 + lat, "fill_delta_lots": 5 - clip, "fill_price_ticks": px(2)},
            {"economic_at": 9, "received_at": 9 + lat, "fill_delta_lots": 5 - clip, "fill_price_ticks": px(6)},
            {"economic_at": 13, "received_at": 13 + lat, "fill_delta_lots": clip, "fill_price_ticks": px(19)},
        ],
        "nav": 20000 + 4 * (5 - clip) + 19 * clip,
    }
    # Confirm anchor (px(14)), trigger (px(9)), and gap fill (px(6)) are strictly distinct
    assert len({px(14), px(9), px(6)}) == 3

    for result in (direct, cold):
        got = {"fills": _extract_fills(result), "nav": int(result.nav)}
        assert _first_diff(got, exp) is None, (got, exp)

    if cut == 9:
        # H3a [ENGINE]: Single-field negative mutation check on SAME comparator
        got = {"fills": _extract_fills(direct), "nav": int(direct.nav)}
        mut_px = deepcopy(got)
        mut_px["fills"][2]["fill_price_ticks"] = px(9)
        assert _first_diff(mut_px, exp) == (2, "fill_price_ticks")
        mut_ack = deepcopy(got)
        mut_ack["fills"][1]["received_at"] += 1
        assert _first_diff(mut_ack, exp) == (1, "received_at")
        _record({
            "round": "AG266",
            "tag": "ENGINE",
            "side": side,
            "clip": clip,
            "lat": lat,
            "gap_px": px(6),
            "trigger_px": px(9),
            "anchor_px": px(14),
            "nav": got["nav"],
            "mut_px_pinpoint": [2, "fill_price_ticks"],
            "mut_ack_pinpoint": [1, "received_at"],
        })


def test_ag266_h3b_invalid_trailing_distance_guard():
    with pytest.raises(ValueError, match="value must be in"):
        TrailingDistance(kind="ticks", value=0)
    _record({"round": "AG266", "tag": "GUARD", "guard": "TrailingDistance(ticks,0)"})
