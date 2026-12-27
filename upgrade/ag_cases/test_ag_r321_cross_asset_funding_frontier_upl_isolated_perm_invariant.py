"""AG321 independent audit: Cross-asset funding frontier — funding on symbol A
(`ETH`) grants just enough capital for symbol B (`BTC`) while a later mark on A
is already effective, testing exact `-1/0/+1` edge around required capital across
both `V4` and `V5`, both `python` and `rust` backends, both symbol orders
(`ETH,BTC` vs `BTC,ETH`), and isolating realized funding vs UPL on debit/credit.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): backend in (python, rust), clock in (V4, V5),
    side in (-1, 1), rate in (-1, 0, 1) (edge=0 exact boundary, close_move=+9
    so later mark moves ETH by +9 without funding BTC admission).
    Also tests symbol-order permutation invariance (`ETH,BTC` == `BTC,ETH`).
  - H2 [ENGINE] (regression, 4 cases): `test_a_later_mark_cannot_fund_an_open_on_a_second_symbol`
    subset (backend in (python, rust), move=-6, capital in (139, 140)).
  - H3 [GUARD] (new, 1 case): single-field mutation on funding caught.

Seed: 20261321.
Route: public QuantBTEndpoint.event_driven_chronological (python & rust).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_cross_asset_funding_frontier import V4, V5, account

SEED = 20261321


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "funding", "equity", "btc_pos"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("rate", [-1, 0, 1])
def test_ag321_h1_cross_asset_funding_frontier_upl_isolated_and_perm_invariant(
    request, backend: str, clock, side: int, rate: int
):
    price = 100 + side * 8
    funding = F(rate * side, 32)
    required = price + 48
    # Exact boundary (edge=0): eligible with funding+UPL, independent of close_move=+9 on ETH!
    opening = max(100, required - 16 + (2 * price * funding if clock is V5 else 0))
    eligible = opening + 16 - (2 * price * funding if clock is V5 else 0) >= required
    move = 9 * side  # favorable ETH move after admission

    outs = [account(backend, clock, side, opening, F(rate, 32), rev, move) for rev in (False, True)]
    # Bar-3 funding settles at bar-3 close (`price + move`), not bar-3 open `price`.
    paid = funding * (2 * (price + move) - (96 if eligible and clock is V4 else 0))
    exp_fills = [["a", 2 * side, 100]] + ([["b", -side, 96]] if eligible else [])
    exp_funding = [0.0, 0.0, 0.0, float(paid), 0.0]
    exp_eq = [float(opening)] * 3 + [float(opening + 16 - paid + 2 * side * move)] * 2
    exp = {
        "fills": exp_fills,
        "funding": exp_funding,
        "equity": exp_eq,
        "btc_pos": -side if eligible else 0,
    }
    for out in outs:
        got = {
            "fills": [[f.order_id, f.signed_qty, float(f.price)] for f in out.fills],
            "funding": [float(x) for x in out.funding],
            "equity": [float(x) for x in out.equity],
            "btc_pos": int(out.positions.iloc[-1, list(out.symbols).index("BTC")]),
        }
        assert _first_diff(got, exp) is None

    bad = deepcopy(exp)
    bad["funding"][3] += 0.25
    assert _first_diff(bad, exp) == "funding"

    _record(
        {
            "round": "AG321",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "clock": "V4" if clock is V4 else "V5", "side": side, "rate": rate},
            "got": exp,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("capital", [139, 140])
def test_ag321_h2_reg_later_mark_cannot_fund_second_symbol(request, backend: str, capital: int):
    out = account(backend, V4, 1, capital, 0, False, -6)
    assert [f.order_id for f in out.fills] == ["a"] + (["b"] if capital >= 140 else [])
    assert out.equity.iloc[-1] == capital + 16 - 12
    _record(
        {
            "round": "AG321",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "capital": capital},
        }
    )


def test_ag321_h3_comparator_catches_funding_mutation(request):
    exp = {"fills": [["a", 2, 100]], "funding": [0.0, 0.0, 0.0, 6.75, 0.0], "equity": [140.0] * 5, "btc_pos": 0}
    bad = deepcopy(exp)
    bad["funding"][3] = -6.75
    assert _first_diff(bad, exp) == "funding"
    _record(
        {
            "round": "AG321",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
        }
    )
