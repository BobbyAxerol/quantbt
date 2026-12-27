"""AG300 independent audit: Delayed `reduce_only` order crossing TWO sign
reversals (`+4*sign -> -2*sign -> +3*sign`), ending back on the original side
in a NEW episode of size 3 (vs control arriving at `t=2` between flip #1 and
#2 when opposite side `-2*sign`), with cold checkpoint/restore strictly before
each flip (`cut in (2, 4, 6)`). Contrasts position-level `reduce_only` rights
against order-bound `SharedNettingV1` opening exposure rights.

Hypotheses:
  - H1 [ENGINE] (new, 36 cases): sign in (1, -1), tif in ('ioc', 'gtc', 'fok'),
    arrive in (5, 2), cut in (2, 4, 6).
    * Non-crossed book for BOTH signs:
      `levels = ((sign, 100, 6), (sign, 100 - sign, 4), (-sign, 100 + sign, 5))`
    * Venue timeline (`submit_latency_ns=2`):
      - `#10` (`t=1` -> venue `t=3`): `-sign`, 6 lots -> flips `+4*sign -> -2*sign`
      - `#11` (`t=3` -> venue `t=5`): `+sign`, 5 lots -> flips `-2*sign -> +3*sign`
        (realized on `-2*sign` covered @ `100+sign` = `-2`).
      - `#12` (`t=arrive` -> venue `arrive+2`): `-sign`, 4 lots, `reduce_only=True`:
        * `arrive == 2` (venue `t=4`): same dir as `-2*sign` -> REJECTED (0 fills).
        * `arrive == 5` (venue `t=7`): back on `+3*sign` (NEW episode):
          - `ioc`/`gtc`: clamped to 3 lots @ `100-sign` (realized `-6`, total `-8`, flat!).
          - `fok`: `demand=4 > 3` -> REJECTED (0 fills, pos `+3*sign`, total `-2`).
    * Cold `compare_restart` parity at cuts `(2, 4, 6)`.
    * Single-field mutations on copy of real `got` (`terminal_pos`, `realized`)
      pinpoint cleanly.
  - H2 [ENGINE+CONTROLLER] (new, 2 cases): `SharedNettingV1` order-bound
    `opening_only` reduction contrast (`side in (1, -1)`): overcommitting an
    owner's bound opening lots raises `ValueError("maintenance and manual reductions overcommit opening exposure")`.
  - H3 [ENGINE] (regression, 4 cases): `test_reduction_racing_with_multi_level_sweep`
    subset (sign in (1, -1), first=2, tif in ('ioc', 'exact_fok'), cut=4).

Seed: 20261300.
Route: native Q121 depth `reduce_only` + `SharedNettingV1` contrast (`WT=True`).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from itertools import groupby
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import KIND
from tests.liquidity_q12109.test_public_depth import book_event, request
from tests.q12116.test_manual_exit_before_maintenance import compare_restart, rows
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_reduce_only_depth_reversal import sweep
from tests.q12116.test_shared_owned_orders import plan

SEED = 20261300


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "fees", "terminal_pos", "realized", "cash", "nav"):
        if got[k] != exp[k]:
            return k
    return None


def _double_flip(sign: int, tif: str, arrive: int, horizon: int = 60):
    cmds = (
        _command(10, 1, 0, -sign, 6, 100, tif="ioc"),
        _command(11, 3, 0, sign, 5, 100 + sign, tif="ioc"),
        _command(12, arrive, 0, -sign, 4, 100 - sign, tif=tif, reduce_only=True),
    )
    levels = (
        (sign, 100, 6),
        (sign, 100 - sign, 4),
        (-sign, 100 + sign, 5),
    )
    book = request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    f = gross(cmds, opening_lots=4 * sign, fees=(fee(1, 1),), horizon=horizon).financial
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=replace(f.order_bundle, liquidity_bundle=book))
    )


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("tif", ["ioc", "gtc", "fok"])
@pytest.mark.parametrize("arrive", [5, 2])
@pytest.mark.parametrize("cut", [2, 4, 6])
def test_ag300_h1_delayed_reduce_only_two_sign_reversals_restore(
    request, sign: int, tif: str, arrive: int, cut: int
):
    full = _double_flip(sign, tif, arrive)
    out = _simulate(full)
    compare_restart(_double_flip(sign, tif, arrive, cut), full, out)

    # Pure independent tape oracle
    exp_fills = [
        (10, 0, 3, -6 * sign, "100"),
        (11, 0, 5, 5 * sign, str(100 + sign)),
    ]
    if arrive == 5 and tif in ("ioc", "gtc"):
        exp_fills.append((12, 0, 7, -3 * sign, str(100 - sign)))
        exp_pos = 0
        exp_realized = -8
        exp_nav_delta = 0
    else:
        exp_pos = 3 * sign
        exp_realized = -2
        # Mark=100 vs avg entry=100+sign -> unrealized = 3 * (100 - (100+sign)) * sign = -3
        exp_nav_delta = -3

    exp_cash = 20000 + exp_realized - len(exp_fills)
    (pos,) = rows(out, "account.terminal_positions")
    (w,) = rows(out, "account.terminal_balances")
    got = {
        "fills": _fills(out),
        "fees": [int(x["count"]) for x in rows(out, "account.fees")],
        "terminal_pos": int(pos["lots"]),
        "realized": int(pos["realized_native_count"]),
        "cash": (int(w["available"]), int(w["reserved"])),
        "nav": int(out.nav),
    }
    exp = {
        "fills": exp_fills,
        "fees": [1] * len(exp_fills),
        "terminal_pos": exp_pos,
        "realized": exp_realized,
        "cash": (exp_cash, 0),
        "nav": exp_cash + exp_nav_delta,
    }
    assert _first_diff(got, exp) is None, (sign, tif, arrive, cut, got, exp)

    mut_pins = None
    if sign == 1 and tif == "ioc" and arrive == 5 and cut == 4:
        m1 = deepcopy(got)
        m1["terminal_pos"] = 1
        assert _first_diff(m1, exp) == "terminal_pos"
        m2 = deepcopy(got)
        m2["realized"] = -2
        assert _first_diff(m2, exp) == "realized"
        mut_pins = {"terminal_pos": "terminal_pos", "realized": "realized"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG300",
        "kind": "new",
        "tag": "ENGINE",
        "sign": sign,
        "tif": tif,
        "arrive": arrive,
        "cut": cut,
        "terminal_pos": got["terminal_pos"],
        "realized": got["realized"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("sign", [1, -1])
def test_ag300_h2_order_bound_opening_only_reduction_contrast(request, sign: int):
    # Contrasts position-level reduce_only (H1) with SharedNettingV1 opening_only
    # rights on a shared book (>=2 owners): total symbol position is 4*sign,
    # owner 'a' holds only 2*sign -> qty=2 succeeds, qty=3 exceeds owner 'a'.
    splits = ((0, 0, "a", 2 * sign), (0, 0, "b", 2 * sign))
    cmds_ok = (_command(10, 1, 0, -sign, 2, 100, reduce_only=True),)
    ok_plan = SharedNettingV1.from_orders(
        financial_request=gross(cmds_ok, opening_lots=4 * sign, horizon=40),
        command_owners=((10, "a"),),
        opening_splits=splits,
    )
    assert ok_plan.identity

    cmds_over = (_command(10, 1, 0, -sign, 3, 100, reduce_only=True),)
    with pytest.raises(ValueError, match="shared reductions exceed the owner's uncommitted opening lots"):
        SharedNettingV1.from_orders(
            financial_request=gross(cmds_over, opening_lots=4 * sign, horizon=40),
            command_owners=((10, "a"),),
            opening_splits=splits,
        )
    _record({
        "test_id": request.node.nodeid,
        "round": "AG300",
        "kind": "new",
        "tag": "ENGINE+CONTROLLER",
        "sign": sign,
        "contrast": "shared_book_owner_opening_limit",
    })


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("tif", ["ioc", "exact_fok"])
def test_ag300_h3_multi_level_sweep_regression(request, sign: int, tif: str):
    full = sweep(sign, 2, tif)
    out = _simulate(full)
    tape = [100 + sign] * 2 + [100] * 2 + [100 - sign] * 3
    second = 0 if tif == "fok" else 2
    expected = []
    for order, prices in enumerate((tape[:2], tape[2 : 2 + second], tape[2 + second :]), 10):
        for px, lots in groupby(prices):
            expected.append((order, 0, order - 7, -sign * len(list(lots)), str(px)))
    assert _fills(out) == expected
    compare_restart(sweep(sign, 2, tif, 4), full, out)
    _record({"test_id": request.node.nodeid, "round": "AG300", "kind": "regression", "tag": "ENGINE", "sign": sign, "tif": tif})
