"""AG318 independent audit: Halt trailing settlement — shifting `funding_payment`
across the reopen execution clock (`t=14`) by `(-1, 0, +1)` ns while keeping the
fixing clock fixed at `t=9`, verifying funding entitlement, exit fills, cash
postings, NAV, and cold restore parity for both sides.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): side in (-1, 1), clip in (1, 4),
    pay_offset in (-1, 0, 1), cut in (13, 15).
    Independent oracle verifies funding amount (`-side * 5`), exact exit fills
    and receipt clocks, audit pages identical across cold restore, and NAV.
  - H2 [ENGINE] (regression, 4 cases): `test_trigger_without_depth_funding_before_execution`
    subset (side in (-1, 1), move in (17, 18), clip=2, cut=14).
  - H3 [GUARD] (new, 1 case): single-field mutation on funding amount caught.

Seed: 20261318.
Route: native Q121 AlgorithmTrailing + funding payment shift (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_halt_trailing_settlement import tape
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261318


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "funding_amount", "nav"):
        if got[k] != exp[k]:
            return k
    return None


def _shifted_tape(side: int, clip: int, pay_offset: int, cut: int = 100):
    req = tape(side, clip, 17, cut=cut)
    f = req.financial
    pay_at = 14 + pay_offset
    evs = []
    for e in f.carry_bundle.events:
        if e.event_id == 502:
            e = replace(
                e,
                economic_at=pay_at,
                available_at=pay_at,
                received_at=pay_at + 4,
            )
        if e.available_at <= cut:
            evs.append(e)
    return replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(evs))))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("pay_offset", [-1, 0, 1])
@pytest.mark.parametrize("cut", [13, 15])
def test_ag318_h1_payment_shift_1ns_across_reopen_both_sides_restore(
    request, side: int, clip: int, pay_offset: int, cut: int
):
    full = _shifted_tape(side, clip, pay_offset, cut=100)
    direct = _simulate(full)
    cold = restart(_shifted_tape(side, clip, pay_offset, cut=cut), full)
    assert reports(direct) == reports(cold)
    for page in (
        "account.cash_postings",
        "account.position_postings",
        "carry.funding_payments",
        "carry.entitlements",
    ):
        assert (
            direct.financial_audit_page(page, 0)["rows"]
            == cold.financial_audit_page(page, 0)["rows"]
        )

    exp_fills = [
        [4, 7, 5, 100],
        [14, 17, clip, 100 + side * 12],
        [20, 23, 5 - clip, 100 - side * 7],
    ]
    got_fills = [
        [r["economic_at"], r["received_at"], r["fill_delta_lots"], r["fill_price_ticks"]]
        for r in reports(cold)
        if r["fill_delta_lots"]
    ]
    fund_amt = int(cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    exp = {
        "fills": exp_fills,
        "funding_amount": -side * 5,
        "nav": 20000 + 12 * clip - 7 * (5 - clip) - side * 5,
    }
    got = {"fills": got_fills, "funding_amount": fund_amt, "nav": int(cold.nav)}
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["funding_amount"] += 1
    assert _first_diff(bad, exp) == "funding_amount"

    _record(
        {
            "round": "AG318",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "clip": clip, "pay_offset": pay_offset, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("move", [17, 18])
def test_ag318_h2_reg_trigger_without_depth(request, side: int, move: int):
    full = tape(side, 2, move)
    direct = _simulate(full)
    cold = restart(tape(side, 2, move, cut=14), full)
    assert reports(direct) == reports(cold)
    assert cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"] == -side * 5
    _record(
        {
            "round": "AG318",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "move": move},
        }
    )


def test_ag318_h3_comparator_catches_funding_drift(request):
    exp = {"fills": [[4, 7, 5, 100]], "funding_amount": -5, "nav": 19995}
    bad = deepcopy(exp)
    bad["funding_amount"] = 5
    assert _first_diff(bad, exp) == "funding_amount"
    _record(
        {
            "round": "AG318",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
        }
    )
