"""AG381 independent audit: Sibling fee priority — tests `FOK` on symbol 1
(exact `lots=2` filling the 2-lot ask ladder vs `lots=3` short by 1 lot!),
holding symbol 0's passive maker print fixed (`first_size=3`). Compares
maker fee tier transition (`threshold in (100, 101, 102)` — with `2*101=202`
fee volume when `lots=2` vs `0` when `lots=3`!), match order, executed
volume, working reserve, per-fill fees, and checkpoint/restore at `cut=4`.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): take_lots in (2, 3), threshold in (200, 202, 203),
    budget in (201, 202), restore in (False, True) (`cross_symbol=True`, `first_size=3`).
    At `take_lots=2`, symbol-1 FOK takes BOTH resting asks (`202` volume -> crosses
    threshold `200` and `202`, NOT `203`!). At `take_lots=3`, FOK fails with `0` fill.
  - H2 [regression, ENGINE] (4 cases): reference `test_committed_volume_before_print_is_independent_of_duplicate_snapshot`
    subset (`cross_symbol=True`, `first_size=3`, `threshold in (100, 102)`, `budget in (201, 202)`).
  - H3 [new, GUARD] (2 cases): `take_lots=3` (short by 1 lot) on symbol 1 leaves
    `fee_volume_counts == [100]` and zero symbol-1 fills across `budget in (201, 202)`.

Seed: 20261381.
Route: NativeFinancialStreamSessionV2 / public depth sibling fee tier.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run
from tests.q12116.test_fee_tier_working_cash import crossing, restore
from tests.q12116.test_modeled_opportunity_eligibility import _audited
from tests.q12116.test_sibling_fee_priority import ladder, passive, setup, trade

SEED = 20261381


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


def _build(take_lots: int, budget: int, threshold: int, cut: int):
    raw = crossing("depth", 3, 1, threshold=threshold, delay=4)
    b = raw.order_bundle
    other = replace(b.instruments[0], symbol=1, base=2)
    raw = replace(
        raw,
        currencies=(*raw.currencies, raw.currencies[-1]),
        fx=(*raw.fx, raw.fx[-1]),
        order_bundle=replace(b, instruments=(*b.instruments, other)),
    )
    events = [
        book_event(1, 1, levels=ladder()),
        replace(book_event(51, 1, levels=ladder()), symbol=1, source_id=72, source_sequence=1, sequence=1),
        trade(2, 7, 3),
    ]
    take = replace(place(11, 3, price=101, lots=take_lots, tif="fok"), command=replace(place(11, 3, price=101, lots=take_lots, tif="fok").command, symbol=1))
    return setup(raw, events, [passive(2, budget), take], cut)


@pytest.mark.parametrize("take_lots", [2, 3])
@pytest.mark.parametrize("threshold", [200, 202, 203])
@pytest.mark.parametrize("budget", [201, 202])
@pytest.mark.parametrize("do_restore", [False, True])
def test_ag381_h1_sibling_fok_exact_vs_short_tier_boundary(
    request, take_lots: int, threshold: int, budget: int, do_restore: bool
):
    full = _build(take_lots, budget, threshold, 15)
    out = restore(_audited(_build(take_lots, budget, threshold, 4), 4), _audited(full, 15)) if do_restore else run(full)

    fok_ok = take_lots == 2
    # tier() uses fee(0, 3): quote_notional rate=0, minimum_count=3 PER FILL (not per lot!)
    fok_fee = 3 if fok_ok else 0
    fok_cost = (202 + fok_fee) if fok_ok else 0
    fok_vol = 202 if fok_ok else 0
    eligible = fok_ok and (fok_vol >= threshold)
    maker_lots = 2 if eligible else 1
    maker_fee = 1 if eligible else 3
    maker_cost = 100 * maker_lots + maker_fee
    held = 101 if (budget - maker_cost >= 101) else 0

    exp_fills = ([[11, 101, 2]] if fok_ok else []) + [[10, 100, maker_lots]]
    exp_fees = ([fok_fee] if fok_ok else []) + [maker_fee]
    exp_bal0 = [1000 - fok_cost - maker_cost - held, held]
    exp_bal1 = [maker_lots, 0]
    exp_bal2 = [2 if fok_ok else 0, 0]
    exp_vol = [fok_vol + 100 * maker_lots]
    # Symbol-1 FOK fills 2 lots @ 101 marked @ 100 -> -2 mark-to-market difference!
    exp_nav = exp_bal0[0] + exp_bal0[1] + 100 * exp_bal1[0] + 100 * exp_bal2[0]

    bals = balances(out)
    got = {
        "fills": [list(x) for x in fills(out)],
        "bal_c0": list(bals.get((0, 0), (0, 0, 0))[:2]),
        "bal_c1": list(bals.get((0, 1), (0, 0, 0))[:2]),
        "bal_c2": list(bals.get((0, 2), (0, 0, 0))[:2]),
        "report_fees": list(out.native.order_execution.report_fee_counts.tolist()),
        "fee_volume": list(out.native.order_execution.fee_volume_counts.tolist()),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "bal_c0": exp_bal0,
        "bal_c1": exp_bal1,
        "bal_c2": exp_bal2,
        "report_fees": exp_fees,
        "fee_volume": exp_vol,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fee_volume"][0] += 1
    assert _first_diff(bad, exp) == "fee_volume"
    bad_mark = deepcopy(got)
    bad_mark["nav_exact"] = format((Decimal(bad_mark["nav_exact"]) + Decimal(2 if fok_ok else 1)).normalize(), "f")
    assert _first_diff(bad_mark, exp) == "nav_exact"

    _record(
        {
            "round": "AG381",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"take_lots": take_lots, "threshold": threshold, "budget": budget, "restore": do_restore},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("threshold", [100, 102])
@pytest.mark.parametrize("budget", [201, 202])
def test_ag381_h2_reg_committed_volume_baseline(request, threshold: int, budget: int):
    raw = crossing("depth", 3, 1, threshold=threshold, delay=4)
    b = raw.order_bundle
    other = replace(b.instruments[0], symbol=1, base=2)
    raw = replace(
        raw,
        currencies=(*raw.currencies, raw.currencies[-1]),
        fx=(*raw.fx, raw.fx[-1]),
        order_bundle=replace(b, instruments=(*b.instruments, other)),
    )
    events = [
        book_event(1, 1, levels=ladder()),
        replace(book_event(51, 1, levels=ladder()), symbol=1, source_id=72, source_sequence=1, sequence=1),
        trade(2, 7, 3),
    ]
    take = replace(place(11, 3, price=101, lots=1, tif="fok"), command=replace(place(11, 3, price=101, lots=1, tif="fok").command, symbol=1))
    out = run(setup(raw, events, [passive(2, budget), take], 15))
    eligible = 101 >= threshold
    lots = 2 if eligible else 1
    assert fills(out) == [(11, 101, 1), (10, 100, lots)]
    _record(
        {
            "round": "AG381",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"threshold": threshold, "budget": budget},
        }
    )


@pytest.mark.parametrize("budget", [201, 202])
def test_ag381_h3_failed_fok_leaves_maker_and_volume_unmoved(request, budget: int):
    out = run(_build(3, budget, 200, 15))
    assert fills(out) == [(10, 100, 1)]
    assert balances(out).get((0, 2), (0, 0, 0))[:2] == (0, 0)
    assert out.native.order_execution.fee_volume_counts.tolist() == [100]
    _record(
        {
            "round": "AG381",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"budget": budget},
            "expected": "failed_sibling_fok_no_tier_upgrade",
        }
    )
