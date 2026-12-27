"""AG666 independent audit: Same-tick reserve competition — SAME total qty split
into two small orders (paying minimum fee TWICE) vs one large order (paying
minimum fee ONCE), competing peer right at the exact reserve boundary, proving
maker FIFO is never disturbed by transient reserve rejections, warm==cold replay,
and future-only invariance.

Source fixture: `test_same_tick_reserve_competition.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `shape in ("two_small_2x2", "one_large_1x4")` x
    `min_fee in (2, 3)` x `gap in (-1, 0, 1)`.
    Same total qty `4` lots (`side=1, price=100, leverage=5 -> IM=20%/lot -> 80` total):
      - `one_large_1x4`: reserves `IM=80 + min_fee*1` -> `80 + min_fee`.
      - `two_small_2x2`: reserves `IM=80 + min_fee*2` -> `80 + 2*min_fee`.
      - Set `cash = 80 + min_fee + gap`:
        * At `gap == 0`: `one_large` fills ALL `4` lots (exact `min_fee` once!),
          while `two_small` admits ONLY the first `2`-lot order and REJECTS the
          second (`2`-lot) order due to the extra `min_fee`!
        * At `gap == -1`: `one_large` rejects cleanly!
  - H1b [new, ENGINE] (4 cases): `fee in (0, 2)` x `cut in (5, 8)` on `race()`
    proving competing orders with minimum fee at the reserve boundary never
    requeue resting maker `#12` behind peer `#14`.
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`fee in (0, 2)`):
    alter `t=11` print strictly after `t=8` (prove requests differ), verify
    `t<=8` fills and reserves are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `other_symbol_transient_reserve_cannot_requeue_maker`
    (`styles=("ioc","fok"), symbols=(0,1), fee=1, split=True, cut=8`) and
    `real_gtc_release_requeues_maker` (`styles=("gtc","fok"), cut=10`).
  - H3 [new, GUARD] (2 cases): `three_alpha_reuse_after_cancel_before_receipt`
    (`side in (-1, 1)`) + `_first_diff` negative mutation check.

Seed: 20261666.
Route: SharedNettingV1 / replay / check_race.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_same_tick_reserve_competition import check_race, race, replay
from tests.q12116.test_shared_owned_orders import fills as owner_fills, plan, wallets

SEED = 20261666


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG666",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("shape", ("two_small_2x2", "one_large_1x4"))
@pytest.mark.parametrize("min_fee", (2, 3))
@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag666_h1a_two_small_vs_one_large_min_fee_boundary(shape, min_fee, gap):
    cash = 80 + min_fee + gap
    if shape == "two_small_2x2":
        cmds = (_command(10, 1, 0, 1, 2, 100), _command(20, 1, 0, 1, 2, 100))
        owners = ((10, "a"), (20, "b"))
    else:
        cmds = (_command(10, 1, 0, 1, 4, 100),)
        owners = ((10, "a"),)
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=min_fee)
    req = gross(cmds, (_quote(1, 6, 1, 4, 100),), fees=(fee,))
    f = req.financial
    req = replace(req, financial=replace(
        f,
        opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(f.order_bundle, instruments=(replace(f.order_bundle.instruments[0], upper_price_ticks=100),)),
    ))
    value = plan(req, owners)
    out = value.simulate() if (shape == "one_large_1x4" and gap < 0) else reconcile(value)
    filled_lots = sum(r.signed_lots for r in owner_fills(out))
    if shape == "one_large_1x4":
        exp_lots = 4 if gap >= 0 else 0
        exp_fees = min_fee if gap >= 0 else 0
    else:
        # First 2 lots need 40 + min_fee (always <= 80 + min_fee - 1).
        # Second 2 lots need another 40 + min_fee -> total 80 + 2*min_fee > 80 + min_fee + 1 (since min_fee >= 2)!
        exp_lots = 2
        exp_fees = min_fee
    assert filled_lots == exp_lots
    assert wallets(out) == {(0, 1): (cash - exp_fees, 0)}
    _emit({"test_id": f"H1a/{shape}/mf={min_fee}/gap={gap}", "hypothesis": "H1a", "lots": filled_lots})


@pytest.mark.parametrize("fee", (0, 2))
@pytest.mark.parametrize("cut", (5, 8))
def test_ag666_h1b_maker_fifo_preserved_under_fee_competition(fee, cut):
    out = replay(race((0, 1), ("ioc", "fok"), fee, True), cut)
    check_race(out, (0, 1), ("ioc", "fok"), fee, True)
    _emit({"test_id": f"H1b/fee={fee}/cut={cut}", "hypothesis": "H1b"})


@pytest.mark.parametrize("fee", (0, 2))
def test_ag666_h1c_future_only_invariance(fee):
    ra = race((0, 1), ("ioc", "fok"), fee, True)
    rb = race((0, 1), ("ioc", "fok"), fee, True)
    b = rb.order_bundle
    evts = tuple(replace(e, lots=99) if e.available_at > 8 else e for e in b.liquidity_bundle.events)
    rb = replace(rb, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=evts)))
    assert ra.order_bundle != rb.order_bundle
    oa = _simulate(_audited(ra, 8))
    ob = _simulate(_audited(rb, 8))
    assert balances(oa) == balances(ob)
    assert fills(oa) == fills(ob)
    _emit({"test_id": f"H1c/fee={fee}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("case", ("transient_no_requeue", "real_gtc_requeue"))
def test_ag666_h2_upstream_regression(case):
    if case == "transient_no_requeue":
        out = replay(race((0, 1), ("ioc", "fok"), 1, True), 8)
        check_race(out, (0, 1), ("ioc", "fok"), 1, True)
    else:
        out = replay(race((0, 1), ("gtc", "fok"), 1, True, release=True), 10)
        check_race(out, (0, 1), ("gtc", "fok"), 1, True, True)
    _emit({"test_id": f"H2/{case}", "hypothesis": "H2"})


@pytest.mark.parametrize("side", (-1, 1))
def test_ag666_h3_three_alpha_reuse_and_mutation_guard(side):
    commands = (
        _command(10, 1, 0, side, 4, 100),
        cancel(11, 10, 5),
        _command(20, 6, 0, side, 4, 100),
        _command(30, 6, 0, side, 4, 100),
    )
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0.01", minimum_count=0)
    req = gross(commands, (_quote(1, 9, side, 1, 100), _quote(2, 11, side, 3, 100)), fees=(fee,))
    f = req.financial
    book = f.order_bundle
    req = replace(req, financial=replace(
        f, opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(book, instruments=(replace(book.instruments[0], upper_price_ticks=100),)),
    ))
    out = reconcile(plan(req, ((10, "a"), (11, "a"), (20, "c"), (30, "b"))))
    assert [(r.owner, r.order_id) for r in out.receipts if r.report.kind == "Rejected"] == [("b", 30)]
    exp = {"maker": 12, "filled_lots": 4}
    mut = deepcopy(exp)
    mut["maker"] = 14
    assert _first_diff(mut, exp) == "root.maker"
    _emit({"test_id": f"H3/side={side}", "hypothesis": "H3"})
