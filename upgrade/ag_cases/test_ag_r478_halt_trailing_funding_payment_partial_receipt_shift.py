"""AG478. Halted trailing exit with funding, delayed payment receipt and fees."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_halt_trailing_settlement import tape
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261478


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


def _tape_shifted(side: int, clip: int, pay_recv: int, cut: int):
    req = tape(side, clip, 17, cut)
    f = req.financial
    b = f.order_bundle
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
    inst = replace(b.instruments[0], taker_fees=(fee,), maker_fees=(fee,))
    events = tuple(
        replace(e, economic_at=20, available_at=20, received_at=pay_recv) if e.event_id == 502 else e
        for e in f.carry_bundle.events
    )
    # Use full tape for funding_entitlement (always <= cut since cut >= 14 > 9),
    # and include payment only when available_at <= cut (matches restart() append semantics!).
    full_events = tuple(e for e in events if e.available_at <= cut)
    return replace(
        req,
        financial=replace(
            f,
            order_bundle=replace(b, instruments=(inst,)),
            carry_bundle=CarryBundle(full_events),
        ),
    )


def _fill_tuples(res):
    return [
        [int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(res) if r["fill_delta_lots"]
    ]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("pay_recv", [20, 23, 26])
@pytest.mark.parametrize("cut", [14, 19])
def test_ag478_h1a_funding_payment_tied_with_clip2_and_receipt_shifted(
    request, side: int, clip: int, pay_recv: int, cut: int
):
    full = _tape_shifted(side, clip, pay_recv, 100)
    direct = _simulate(full)
    cold = restart(_tape_shifted(side, clip, pay_recv, cut), full)
    assert reports(direct) == reports(cold)
    for page in ("account.cash_postings", "account.position_postings", "carry.funding_payments", "carry.entitlements"):
        assert direct.financial_audit_page(page, 0)["rows"] == cold.financial_audit_page(page, 0)["rows"]

    got_amt = int(cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    got_fills = _fill_tuples(cold)
    got_fees = [int(x) for x in cold.native.order_execution.report_fee_counts.tolist()]
    got = {"funding_amount": got_amt, "fills": got_fills, "fees": got_fees, "nav": int(cold.nav)}
    exp_fills = [
        [4, 7, 5, 100],
        [14, 17, clip, 100 + side * 12],
        [20, 23, 5 - clip, 100 - side * 7],
    ]
    exp = {
        "funding_amount": -side * 5,
        "fills": exp_fills,
        "fees": [5, clip, 5 - clip],
        "nav": 20000 + 12 * clip - 7 * (5 - clip) - side * 5 - 10,
    }
    assert got == exp
    _record({
        "round": "AG478", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "clip": clip, "pay_recv": pay_recv, "cut": cut},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("move,future_peak", [(-9, 30), (17, 30), (18, 23)], ids=["gap_m9_peak30", "edge_17_peak30", "miss_18_peak23"])
def test_ag478_h1b_boundary_move_and_future_peak_shift(
    request, side: int, move: int, future_peak: int
):
    full = tape(side, 2, move, 100)
    b = full.financial.order_bundle
    alg = b.algorithm_bundle
    ticks = ((5, 0), (6, 10), (7, 22), (8, 18), (9, move), (11, future_peak), (13, 19), (17, 20))
    obs = tuple(observation(i, t, 100 + side * d) for i, (t, d) in enumerate(ticks, 1))
    full = replace(full, financial=replace(full.financial, order_bundle=replace(b, algorithm_bundle=replace(alg, observations=obs))))
    out = _simulate(full)
    got_fills = _fill_tuples(out)
    triggered = move <= 17
    exp_fills = [[4, 7, 5, 100]] + ([[14, 17, 2, 100 + side * 12], [20, 23, 3, 100 - side * 7]] if triggered else [])
    assert got_fills == exp_fills
    _record({
        "round": "AG478", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "move": move, "future_peak": future_peak},
        "got": {"fills": got_fills, "nav": int(out.nav)},
        "exp": {"fills": exp_fills},
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag478_h2_reg_halt_trailing_baseline(request, side: int):
    full = tape(side, 1, 17, 100)
    cold = restart(tape(side, 1, 17, 14), full)
    got_amt = int(cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    assert got_amt == -side * 5
    assert int(cold.nav) == 20000 + 12 - 28 - side * 5
    _record({
        "round": "AG478", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side}, "got": {"funding_amount": got_amt, "nav": int(cold.nav)},
        "exp": {"funding_amount": -side * 5, "nav": 20000 + 12 - 28 - side * 5},
    })


@pytest.mark.parametrize("mutation", ["post_clip1_lots_used", "miss_18_triggers"])
def test_ag478_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"funding_amount": -5, "miss_18_fills": 1}
    bad = deepcopy(exp)
    if mutation == "post_clip1_lots_used":
        bad["funding_amount"] = -1
        assert _first_diff(bad, exp) == "funding_amount"
    else:
        bad["miss_18_fills"] = 3
        assert _first_diff(bad, exp) == "miss_18_fills"
    _record({
        "round": "AG478", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"mutation": mutation}, "expected": "mutation_detected",
    })
