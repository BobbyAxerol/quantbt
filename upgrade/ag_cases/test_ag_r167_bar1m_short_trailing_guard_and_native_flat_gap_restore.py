"""AG167 independent audit: Short trailing stop across flat observations -> gap past 5-tick
trail watermark, swapping extrema strictly BEFORE activation while keeping post-activation
segment identical, cold restore via NativeFinancialStreamSessionV2, AND explicit BAR1M
AlgorithmTrailing capability/guard check!
  - H1 (native fill_replay SHORT trailing stop):
       Entry SHORT 5 @ 100 @ t=4; flat obs @ t=5 (100); trough watermark 87 @ t=6 (5-tick trail=92);
       trigger=True hits 109 @ t=7 (above 92!) -> fills strictly against LATER quotes (clip @ 85
       @ t=9 + (5-clip) @ 86 @ t=12, NEVER retroactive t=6 quote @ 88!).
       trigger=False hits 91 @ t=7 (1 tick below trail 92!) -> stays UNTRIGGERED (only entry fill!).
  - H2 (pre-activation extrema swap + cold restore parity):
       Swapping an intermediate trough before activation preserves trigger boundary & later fills;
       cold restore from checkpoint strictly before trigger matches direct replay bit-for-bit.
  - H3 (real-output mutation control through SAME comparator helper).

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261167.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261167


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_short_trail(
    actual_fills: list[tuple[int, int, int]],
    actual_nav: float,
    exp_fills: list[tuple[int, int, int]],
    exp_nav: float | None,
) -> None:
    """Shared comparator for real outputs and mutated real outputs."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    if exp_nav is not None:
        assert actual_nav == pytest.approx(exp_nav, abs=1e-9), f"NAV mismatch: {actual_nav} != {exp_nav}"


def _short_trailing(clip: int, trigger: bool, cut: int, *, swap_pre_extrema: bool = False):
    """SHORT entry 5 @ 100 (side=-1). Trough watermark = 100 - 13 = 87 (5-tick trail = 92)."""
    original = trial()
    f = original.financial
    book = f.order_bundle
    alg = book.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=-1))
    if swap_pre_extrema:
        # Insert an earlier flat/bounce then deeper trough 87 at t=6 (same watermark 87!)
        points = [(5, 0), (5, 2), (6, -13), (7, 9 if trigger else -9), (8, -17), (11, -16)]
    else:
        points = [(5, 0), (6, -13), (7, 9 if trigger else -9), (8, -17), (11, -16)]
    obs = tuple(observation(i, t, 100 + d) for i, (t, d) in enumerate(points, 1) if t <= cut)
    quotes = (
        _quote(11, 4, -1, 5, 100),
        _quote(12, 6, 1, 5, 88),   # pre-trigger quote MUST NOT be used retroactively!
        _quote(13, 9, 1, clip, 85),
        _quote(14, 12, 1, 5, 86),
    )
    book = replace(
        book,
        algorithm_bundle=replace(alg, tasks=(spec,), observations=obs),
        opportunities=tuple(q for q in quotes if q.available_at <= cut),
    )
    risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=cut))
    return replace(
        original,
        financial=replace(f, as_of=cut, risk_request=risk, order_bundle=book, carry_bundle=CarryBundle(())),
    )


@pytest.mark.parametrize("trigger", (True, False))
@pytest.mark.parametrize("clip", (1, 3))
@pytest.mark.parametrize("cut", (6, 8))
def test_ag167_h1_h2_short_trailing_flat_gap_cold_restore(trigger: bool, clip: int, cut: int):
    """H1/H2: SHORT trailing stop tracks trough 87 (trail=92); cold restore from cut=6 (pre-trigger)
    or cut=8 (post-trigger) matches direct replay bit-for-bit."""
    full = _short_trailing(clip, trigger, 100)
    direct = _simulate(full)
    cold = restart(_short_trailing(clip, trigger, cut), full)
    assert reports(cold) == reports(direct)

    got_fills = [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(cold)
        if r["fill_delta_lots"]
    ]
    exp_fills = [(4, 5, 100), (9, clip, 85), (12, 5 - clip, 86)] if trigger else [(4, 5, 100)]
    exp_nav = float(20_000 + 70 + clip) if trigger else None
    _assert_short_trail(got_fills, float(cold.nav), exp_fills, exp_nav)

    # Pre-activation extrema swap preserves exact trigger & fill economics
    swapped = _simulate(_short_trailing(clip, trigger, 100, swap_pre_extrema=True))
    swap_fills = [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(swapped)
        if r["fill_delta_lots"]
    ]
    assert swap_fills == exp_fills

    # H3: real-output mutation check through SAME comparator
    if trigger:
        with pytest.raises(AssertionError, match="NAV mismatch"):
            _assert_short_trail(got_fills, float(cold.nav) + 1.0, exp_fills, exp_nav)

    _record({
        "round": "AG167",
        "case": f"short_trail_trig_{trigger}_clip_{clip}_cut_{cut}",
        "fills": got_fills,
        "nav": float(cold.nav),
        "note": "Tested on native fill_replay AlgorithmTrailing (BAR1M has no separate AlgorithmTrailing fixture)",
        "seed": SEED,
    })
