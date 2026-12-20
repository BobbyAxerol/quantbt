"""AG283 independent audit: Split the same aggregate long position into two owners
('c' and 'e') with (1) baseline `divided(...)` regression, and (2) NEW `H1b` using
two genuinely DIFFERENT cost bases (2 @ 48 and 2 @ 52, same total notional 200),
swapping owners ('c' vs 'e'), and shifting funding event 503 by EXACTLY 1 minor
unit (299 vs 300 via reference '149.5' vs '150') across the forced liquidation
threshold. Explicitly separates physical account ledger ([ENGINE]) from alpha
allocation ([CONTROLLER]).

Hypotheses:
  - H1 [ENGINE+CONTROLLER] (regression — `divided`, 12 cases):
    Splitting LONG (4 lots -> (4-n) on 'c', n on 'e') preserves identical physical
    cash, positions, pool_summary, and funding vs single-owner baseline.
  - H1b [ENGINE+CONTROLLER] (new — two distinct cost bases + 1-minor-unit funding shift, 8 cases):
    funding_minor in (299, 300), swap_prices in (False, True), reverse in (False, True).
    * Physical ledger invariant across swap_prices & reverse:
      - funding_minor=299 (ref='149.5'): cash={(0,0): 5800, (7,1): 4999}, pool_nav=37.98,
        pool_mm=0.0, amt504=(('d', 299),), 1 forced fill on 'e' (-1, -1000, ((1, 100),)).
      - funding_minor=300 (ref='150'): cash={(0,0): 5800, (7,1): 6100}, pool_nav=0.0,
        pool_mm=0.0, amt504=(('d', 300),), 0 forced fills.
    * Controller allocation: alpha_lots == {'c': 2, 'd': -2, 'e': 2 - int(forced)}.
    * Negative mutation swapping 1 lot 'c' <-> 'e' pinpoints ('alpha_lots', 'c').
  - H3 [GUARD] (new, 1 case): Missing owner binding raises ValueError/ContractError.

Seed: 20261283.
Route: `SharedNettingV1` hedge split (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.financial_hedge import hedge_order_sides, SETUP
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_shared_joint_split import OTHER, divided
from tests.q12116.test_shared_reduction_authority import (
    CLOSE,
    LONG,
    OWNERS,
    SHORT,
    TRADER,
    _command,
    _quote,
    cash,
    envelope,
    fills,
    plan,
    pool_summary,
    positions,
    split_plan,
)

SEED = 20261283


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("cash", "positions", "pool_nav"):
        if got[k] != exp[k]:
            return ("physical", k)
    for o in ("c", "d", "e"):
        if got["alpha_lots"][o] != exp["alpha_lots"][o]:
            return ("alpha_lots", o)
    return None


def _two_basis_funding(swap_prices: bool, funding_ref: str, opening_adj: int = 2000):
    req = envelope(funding=True, liquidation=True).financial
    book = req.order_bundle
    p1, p2 = (52, 48) if swap_prices else (48, 52)
    old = tuple(
        replace(s, command=replace(s.command, demand_count=2, price_ticks=p1))
        if s.command.order_id == LONG else s
        for s in book.scheduled_commands
    )
    new = _command(OTHER, 14, TRADER, 1, 2, p2)
    new = replace(new, command=replace(new.command, symbol=1))
    quotes = [replace(q, lots=2, price_ticks=p1) if q.event_id == 30011 else q for q in book.opportunities]
    quotes.append(replace(_quote(14, 15, 1, 2, p2), symbol=1))
    commands = tuple(sorted((*old, new), key=lambda s: s.available_at))
    quotes = tuple(sorted(quotes, key=lambda q: q.available_at))
    marker = hedge_order_sides(
        account=TRADER, symbol=1, started_at=0, binding_index=1,
        sides=((LONG, "long"), (SHORT, "short"), (OTHER, "long"), (CLOSE, "long")),
    )
    events = [
        marker if e.kind == SETUP and e.payload[0] == TRADER
        else (replace(e, reference=funding_ref) if e.event_id == 503 else e)
        for e in req.carry_bundle.events
    ]
    opening = tuple(
        (a, c, (v[0] + 100 + opening_adj, *v[1:])) if a == TRADER and c == 1 else (a, c, v)
        for a, c, v in req.opening_balances
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            req,
            opening_balances=opening,
            carry_bundle=replace(req.carry_bundle, events=tuple(events)),
            order_bundle=replace(book, scheduled_commands=commands, opportunities=quotes),
        )
    )


@pytest.mark.parametrize("n", [1, 2, 3])
@pytest.mark.parametrize("liquidation", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag283_h1_h2_split_two_owners_same_pool_physical_vs_controller(
    request, n: int, liquidation: bool, reverse: bool
):
    plain = plan(
        envelope(funding=not liquidation, liquidation=liquidation),
        OWNERS + (((CLOSE, "c"),) if liquidation else ()),
    ).simulate()
    bindings = OWNERS + ((OTHER, "e"),)
    req = divided(n, liquidation)
    out = split_plan(
        req,
        bindings[::-1] if reverse else bindings,
        (),
        (CLOSE,) if liquidation else (),
    ).simulate()

    assert cash(out.physical) == cash(plain.physical)
    assert positions(out.physical) == positions(plain.physical)
    assert pool_summary(out) == pool_summary(plain)
    assert out.funding == plain.funding

    held = out.received_lots(40)
    got = {
        "cash": {str(k): v for k, v in cash(out.physical).items()},
        "positions": list(positions(out.physical)),
        "pool_nav": pool_summary(out)["nav"],
        "alpha_lots": {
            "c": int(held[TRADER, 1, "long", "c"]),
            "d": int(held[TRADER, 1, "short", "d"]),
            "e": int(held[TRADER, 1, "long", "e"]),
        },
    }
    exp = {
        "cash": {str(k): v for k, v in cash(plain.physical).items()},
        "positions": list(positions(plain.physical)),
        "pool_nav": pool_summary(plain)["nav"],
        "alpha_lots": {"c": 4 - n, "d": -2, "e": n - int(liquidation)},
    }
    assert _first_diff(got, exp) is None, (got, exp)

    if liquidation:
        (forced,) = [f for f in fills(out) if f.forced]
        (owned,) = forced.portions
        assert (owned.owner, owned.signed_lots, owned.physical_realized_count, owned.fees) == (
            "e", -1, -1000, ((1, 100),)
        )

    mut_pin = None
    if n == 2 and liquidation and not reverse:
        mut = deepcopy(got)
        mut["alpha_lots"]["c"] += 1
        mut["alpha_lots"]["e"] -= 1
        assert sum(mut["alpha_lots"].values()) == sum(got["alpha_lots"].values())
        mut_pin = list(_first_diff(mut, exp))
        assert mut_pin == ["alpha_lots", "c"]

    _record({
        "test_id": request.node.nodeid,
        "round": "AG283",
        "kind": "regression",
        "tag": "ENGINE+CONTROLLER",
        "n": n,
        "liquidation": liquidation,
        "reverse": reverse,
        "alpha_lots": got["alpha_lots"],
        "pool_nav": got["pool_nav"],
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize("funding_minor", [299, 300])
@pytest.mark.parametrize("swap_prices", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag283_h1b_two_distinct_bases_1unit_funding_threshold(
    request, funding_minor: int, swap_prices: bool, reverse: bool
):
    ref = "149.5" if funding_minor == 299 else "150"
    bindings = OWNERS + ((OTHER, "e"),)
    req = _two_basis_funding(swap_prices, ref)
    out = split_plan(req, bindings[::-1] if reverse else bindings, (), (CLOSE,)).simulate()
    ps = pool_summary(out)
    forced_expected = funding_minor == 299
    forced = [f for f in fills(out) if f.forced]
    held = out.received_lots(40)
    alpha = {
        "c": int(held[TRADER, 1, "long", "c"]),
        "d": int(held[TRADER, 1, "short", "d"]),
        "e": int(held[TRADER, 1, "long", "e"]),
    }

    assert out.funding[1].payment.amount_counts == (("d", funding_minor),)
    assert ps["maintenance_margin"] == pytest.approx(0.0)
    if forced_expected:
        assert cash(out.physical) == {(0, 0): 5800, (7, 1): 4999}
        assert ps["nav"] == pytest.approx(37.98)
        assert len(forced) == 1
        (owned,) = forced[0].portions
        assert (owned.owner, owned.signed_lots, owned.physical_realized_count, owned.fees) == (
            "e", -1, -1000, ((1, 100),)
        )
        exp_alpha = {"c": 2, "d": -2, "e": 1}
    else:
        assert cash(out.physical) == {(0, 0): 5800, (7, 1): 6100}
        assert ps["nav"] == pytest.approx(0.0)
        assert forced == []
        exp_alpha = {"c": 2, "d": -2, "e": 2}
    assert alpha == exp_alpha

    got = {"cash": {str(k): v for k, v in cash(out.physical).items()}, "positions": list(positions(out.physical)), "pool_nav": round(float(ps["nav"]), 6), "alpha_lots": alpha}
    # The first account never trades after opening. On the second
    # account c and e each buy two lots. Only e can lose a long lot.
    exp_positions = [
        (0, 0, "long", 10),
        (0, 0, "short", -6),
        (TRADER, 1, "long", 4 - int(forced_expected)),
        (TRADER, 1, "short", -2),
    ]
    exp = {
        "cash": {"(0, 0)": 5800, "(7, 1)": 4999 if forced_expected else 6100},
        "positions": exp_positions,
        "pool_nav": 37.98 if forced_expected else 0.0,
        "alpha_lots": exp_alpha,
    }
    assert _first_diff(got, exp) is None
    wrong_position = deepcopy(got)
    account, symbol, side, lots = wrong_position["positions"][2]
    wrong_position["positions"][2] = account, symbol, side, lots + 1
    assert _first_diff(wrong_position, exp) == ("physical", "positions")

    mut_pin = None
    if funding_minor == 299 and not swap_prices and not reverse:
        mut = deepcopy(got)
        mut["alpha_lots"]["c"] += 1
        mut["alpha_lots"]["e"] -= 1
        assert sum(mut["alpha_lots"].values()) == sum(got["alpha_lots"].values())
        mut_pin = list(_first_diff(mut, exp))
        assert mut_pin == ["alpha_lots", "c"]

    _record({
        "test_id": request.node.nodeid,
        "round": "AG283",
        "kind": "new",
        "tag": "ENGINE+CONTROLLER",
        "funding_minor": funding_minor,
        "swap_prices": swap_prices,
        "c_basis": 52 if swap_prices else 48,
        "e_basis": 48 if swap_prices else 52,
        "reverse": reverse,
        "forced": forced_expected,
        "alpha_lots": alpha,
        "pool_nav": round(float(ps["nav"]), 6),
        "mut_pinpoint": mut_pin,
    })


def test_ag283_h3_missing_owner_binding_guard(request):
    req = divided(1, False)
    with pytest.raises((ValueError, ContractError), match="owner|command|binding|missing"):
        split_plan(req, OWNERS, (), ())
    _record({
        "test_id": request.node.nodeid,
        "round": "AG283",
        "kind": "new",
        "tag": "GUARD",
        "guard": "missing_owner_binding",
    })
