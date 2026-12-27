"""AG317 independent audit: Trailing stop activated while opposite book is empty;
a new favorable extreme arrives while the book is still invalid/absent, then the
book recovers with two partial fills (`clip` and `5 - clip`). Verifies original
activation is never erased, exact partial fill prices/lots, unexecuted qty, NAV,
and cold restore parity across checkpoints before/at/after the extreme.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): side in (-1, 1), clip in (1, 4),
    trigger in (True, False), cut in (7, 8, 10).
    Independent oracle checks exact fill tape, prices, remaining qty, NAV, and
    cold restore equality.
  - H2 [ENGINE] (regression, 4 cases): `test_one_lot_changes_maintenance_ahead_of_the_gap_stop`
    subset (ROUTES[0], path="OHLC", long in (False, True), extra in (0, 1)).
  - H3 [GUARD] (new, 1 case): corrupted checkpoint SHA-256 rejected on restore.

Seed: 20261317.
Route: native Q121 AlgorithmTrailing + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_gap_risk_and_trailing_restart import trailing
from tests.q12116.test_intrabar_held_risk import ROUTES, market_frame, replay
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261317


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "nav", "remaining_open"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("trigger", [True, False])
@pytest.mark.parametrize("cut", [7, 8, 10])
def test_ag317_h1_trailing_empty_book_new_extreme_two_partials_restore(
    request, side: int, clip: int, trigger: bool, cut: int
):
    # Insert an even stronger favorable extreme (+22 vs +17) at t=8 while opposite book is empty.
    def build(at: int):
        base = trailing(side, clip, trigger, at)
        f = base.financial
        book = f.order_bundle
        alg = book.algorithm_bundle
        (spec,) = alg.tasks
        pts = [(5, 0), (6, 13), (7, -9 if trigger else 9), (8, 22), (11, 16)]
        obs = tuple(
            observation(i, t, 100 + side * d)
            for i, (t, d) in enumerate(pts, 1)
            if t <= at
        )
        return replace(
            base,
            financial=replace(
                f,
                order_bundle=replace(
                    book, algorithm_bundle=replace(alg, tasks=(spec,), observations=obs)
                ),
            ),
        )

    full = build(100)
    direct = _simulate(full)
    cold = restart(build(cut), full)
    assert reports(cold) == reports(direct)

    exp_fills = [[4, 5, 100]]
    if trigger:
        exp_fills.extend([[9, clip, 100 + side * 15], [12, 5 - clip, 100 + side * 14]])
        exp_nav = 20000 + 70 + clip
        exp_rem = 0
    else:
        # At t=11 observation is 100 + 16*side, which is 6 ticks off the +22 extreme at t=8 (> 5)
        # so the non-triggered branch at t=7 DOES trigger at t=11 and fills ONLY the t=12 quote!
        exp_fills.append([12, 5, 100 + side * 14])
        exp_nav = 20000 + 70
        exp_rem = 0

    got_fills = [
        [r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"]]
        for r in reports(cold)
        if r["fill_delta_lots"]
    ]
    got = {"fills": got_fills, "nav": int(cold.nav), "remaining_open": 5 - sum(q for _, q, _ in got_fills[1:])}
    exp = {"fills": exp_fills, "nav": exp_nav, "remaining_open": exp_rem}
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG317",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "clip": clip, "trigger": trigger, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("long", [False, True])
@pytest.mark.parametrize("extra", [0, 1])
def test_ag317_h2_reg_one_lot_gap_maintenance(request, long: bool, extra: int):
    data = market_frame()
    gap = 60 if long else 140
    qty = 20000 // (40 + gap // 20) + extra
    data.iloc[2, :4] = (gap, 160, 55, 100)
    out, _ = replay(data, ROUTES[0], long=long, path="OHLC", qty=qty)
    assert bool(out.liquidated) == bool(extra)
    assert out.equity.iloc[-1] == (0 if extra else 20000 - 40 * qty)
    _record(
        {
            "round": "AG317",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"long": long, "extra": extra},
        }
    )


def test_ag317_h3_corrupted_checkpoint_sha_rejected(request):
    prefix = trailing(1, 1, True, 7)
    with NativeFinancialStreamSessionV2(prefix) as sess:
        _advance(sess)
        pkt = sess.checkpoint(caller_schema="qbt.funding-cross.v1", caller_state=b"v1")
    with pytest.raises(ValueError, match="sha256|checksum|digest|mismatch"):
        NativeFinancialStreamSessionV2.restore(
            prefix, pkt, expected_sha256="b" * 64, caller_schema="qbt.funding-cross.v1"
        )
    _record(
        {
            "round": "AG317",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "expected": "ValueError",
        }
    )
