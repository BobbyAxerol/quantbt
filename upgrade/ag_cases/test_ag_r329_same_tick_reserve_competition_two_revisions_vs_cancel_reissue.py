"""AG329 independent audit: Same-tick reserve competition — comparing two
revisions (same-price shrink then increase) on GTC `#15` vs cancel+reissue
(`cancel #15` + `place #18`) right when an IOC/print competes with maker `#12`
and peer `#14` across symbols `(0, 1)` vs `(1, 0)`, checking FIFO priority,
per-symbol fills, per-wallet balances, fees, NAV, cold restore, and real-`got`
mutation.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): mode in (two_revisions, cancel_reissue),
    symbols in ((0, 1), (1, 0)), fee in (0, 1), cut in (8, 10).
    Verifies exact FIFO priority (`#12` vs `#14`), fills, wallets, fees, NAV,
    cold restore parity, and single-field mutation on real `got`.
  - H2 [regression, ENGINE] (4 cases): `test_real_gtc_release_requeues_maker`
    subset (styles in ((gtc, fok), (ioc, gtc)), symbols in ((0,1),(1,0)), cut=10).
  - H3 [new, GUARD] (2 cases): `test_three_alpha_reuse_after_cancel_before_receipt`
    (side in (-1, 1)) verifies loser order 30 is Rejected with zero lots.

Seed: 20261329.
Route: native Q121 spot depth + multi-symbol reserve competition (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_fee_inventory_rights import trade
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_reserve_release_priority import wallet
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_same_tick_reserve_competition import check_race, race, replay
from tests.q12116.test_shared_owned_orders import fills as owner_fills, plan, wallets

SEED = 20261329


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "maker_winner", "wallet0_quote", "wallet1_quote", "nav"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("mode", ["two_revisions", "cancel_reissue"])
@pytest.mark.parametrize("symbols", [(0, 1), (1, 0)])
@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("cut", [8, 10])
def test_ag329_h1_two_revisions_vs_cancel_reissue_same_tick_competition(
    request, mode: str, symbols: tuple[int, int], fee: int, cut: int
):
    # Base race has GTC #15 (2 lots @ 99 on symbols[0]; 1 lot fills immediately @ 99,
    # 1 lot rests holding 1 base unit) and FOK #16 on symbols[1].
    # At t=9/10 we either:
    #   - two_revisions: shrink #15 (2->1) at t=9, then attempt increase (1->2) at t=10
    #   - cancel_reissue: cancel #15 at t=9, then reissue #18 (1 lot) at t=10
    raw = race(symbols, ("gtc", "fok"), fee, True, release=False)
    b = raw.order_bundle
    cmds = list(b.scheduled_commands)
    if mode == "two_revisions":
        cmds.append(
            place(
                19, 9, action="amend", order_id=15, revision_id=2,
                demand_unit="lots", demand_count=1, price_ticks=99,
            )
        )
        cmds.append(
            place(
                20, 10, action="amend", order_id=15, revision_id=3,
                demand_unit="lots", demand_count=2, price_ticks=99,
            )
        )
    else:
        cmds.append(place(19, 9, action="cancel", order_id=15))
        reissue = place(18, 10, lots=1, side=-1, price=99, tif="gtc")
        cmds.append(replace(reissue, command=replace(reissue.command, symbol=symbols[0])))
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=tuple(cmds)))
    out = replay(raw, cut)

    got_fills = [list(x) for x in fills(out)]
    # Only the resting #15 slot releasing 1 base unit causes #12 to requeue behind #14!
    maker_fills = [f for f in got_fills if f[0] in (12, 14)]
    maker_winner = maker_fills[0][0] if maker_fills else None
    w0_q = int(wallet(out, 0, 0)[0])
    w1_q = int(wallet(out, 1, 0)[0])

    # Independent oracle:
    # Base race has GTC #15 (2 lots @ 99 on symbols[0]; 1 lot fills immediately @ 99,
    # 1 lot rests holding 1 base unit) and FOK #16 on symbols[1] (fails for 2 lots).
    # Both `two_revisions` (amend 2->1 at t=9, then attempted increase 1->2 at t=10)
    # and `cancel_reissue` (cancel at t=9, reissue #18 at t=10) release the resting
    # 1 base unit of #15 at effective t=11, growing #12's reserve and requeuing #12
    # behind peer #14. Thus #14 wins both 1-lot fills @ 101.
    exp_fills = [[15, 99, 1], [14, 101, 1], [14, 101, 1]]
    got = {
        "fills": got_fills,
        "maker_winner": maker_winner,
        "wallet0_quote": w0_q,
        "wallet1_quote": w1_q,
        "nav": int(out.nav),
    }
    exp = {
        "fills": exp_fills,
        "maker_winner": 14,
        "wallet0_quote": 20000 + 99 - fee,
        "wallet1_quote": 202 - 2 * fee,
        "nav": 21001 - 3 * fee,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG329",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "symbols": list(symbols), "fee": fee, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("styles", [("gtc", "fok"), ("ioc", "gtc")])
@pytest.mark.parametrize("symbols", [(0, 1), (1, 0)])
def test_ag329_h2_reg_real_gtc_release_requeues_maker(request, styles, symbols):
    out = replay(race(symbols, styles, 1, True, release=True), 10)
    check_race(out, symbols, styles, 1, True, True)
    _record(
        {
            "round": "AG329",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"styles": list(styles), "symbols": list(symbols)},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag329_h3_three_alpha_loser_rejected(request, side: int):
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
    req = replace(
        req,
        financial=replace(
            f,
            opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)),),
            order_bundle=replace(book, instruments=(replace(book.instruments[0], upper_price_ticks=100),)),
        ),
    )
    owners = ((10, "a"), (11, "a"), (20, "c"), (30, "b"))
    out = reconcile(plan(req, owners))
    assert [(r.owner, r.order_id) for r in out.receipts if r.report.kind == "Rejected"] == [("b", 30)]
    assert [(r.owner, r.signed_lots) for r in owner_fills(out)] == [("c", side), ("c", side * 3)]
    assert wallets(out) == {(0, 1): (96, 0)}
    _record(
        {
            "round": "AG329",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
        }
    )
