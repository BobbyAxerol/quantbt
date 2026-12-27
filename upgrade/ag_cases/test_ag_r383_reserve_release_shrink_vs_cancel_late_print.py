"""AG383 independent audit: Reserve release priority — after a partial fill
(`partial=True`), compares `cancel` vs `shrink` (returning inventory) under a
late print whose `economic_at` moves across the effective time (`7`):
`economic in (6, 7, 8)`. Also checks `other` symbol isolation, `fee in (0, 1)`,
ID priority, total sold qty, reserve per owner, receipt effect, and
checkpoint/restore at `cut=7`.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): action in ("cancel", "shrink"),
    other in (False, True), fee in (0, 1), economic in (6, 7, 8)
    with `partial=True` (1 lot sold at `t=4`!) and cold restore at `cut=7`.
  - H2 [regression, ENGINE] (4 cases): reference `test_late_trade_uses_the_queue_revision_at_its_own_cutoff`
    subset (action in ("cancel", "shrink"), other=False, economic in (6, 8), partial=False).
  - H3 [new, GUARD] (2 cases): at `economic=6` (before effective release at `t=7`),
    the second sale `12` gets ZERO fill at `t=6` even though `cancel`/`shrink`
    was requested at `t=5` and the print arrives at `t=9`.

Seed: 20261383.
Route: NativeFinancialStreamSessionV2 / reserve release priority.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_reserve_release_priority import scenario, settled, wallet

SEED = 20261383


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


@pytest.mark.parametrize("action", ["cancel", "shrink"])
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("economic", [6, 7, 8])
def test_ag383_h1_partial_cancel_vs_shrink_late_print_cutoff(
    request, action: str, other: bool, fee: int, economic: int
):
    raw = scenario(action, other=other, partial=True, fee=fee, late=economic)
    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, 7), full)
    assert reports(warm) == reports(cold)

    opening = 4 * (1 + fee) + 4
    unit = 1 + fee
    if economic < 7:
        # Late print at t=6 cannot use release effective at t=7 -> only the t=4 partial executes!
        # By terminal t=20, order 10's cancel/shrink HAS taken effect at t=7 (retaining 0 or 2*unit),
        # while order 12 still holds its unexecuted reserve (4 - unit) because t=6 print cannot spend it!
        exp_fills = [[12, 101, 1]]
        exp_order10_ret = (0 if action == "cancel" else 2) * unit
        exp_order12_ret = 4 - unit
        exp_retained = exp_order10_ret + exp_order12_ret
        exp_avail = opening - unit - exp_retained
        exp_cash = 20000 + 101
        exp_nav = exp_cash + (exp_avail + exp_retained) * 100
        exp_fees = [fee]
    else:
        retained = (0 if action == "cancel" else 2) * unit
        avail_for_12 = opening - retained - unit
        exp_fills = [[12, 101, 1], [12, 101, avail_for_12 - fee]]
        exp_retained = retained
        exp_avail = 0
        exp_cash = 20000 + 101 * sum(n for _, _, n in exp_fills)
        exp_nav = exp_cash + retained * 100
        exp_fees = [fee, fee]

    got = {
        "fills": [list(x) for x in fills(cold)],
        "wallet_base": list(wallet(cold, 0, 1)),
        "wallet_cash": list(wallet(cold, 0, 0)),
        "fees": list(cold.native.order_execution.report_fee_counts.tolist()),
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "wallet_base": [exp_avail, exp_retained],
        "wallet_cash": [exp_cash, 0],
        "fees": exp_fees,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["wallet_base"][1] += 1
    assert _first_diff(bad, exp) == "wallet_base"

    _record(
        {
            "round": "AG383",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"action": action, "other": other, "fee": fee, "economic": economic},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("action", ["cancel", "shrink"])
@pytest.mark.parametrize("economic", [6, 8])
def test_ag383_h2_reg_late_trade_cutoff_baseline(request, action: str, economic: int):
    raw = scenario(action, other=False, late=economic)
    full = _audited(raw, 20)
    out = restart(_audited(raw, 7), full)
    if economic < 7:
        assert fills(out) == []
        assert sum(wallet(out, 0, 1)) == 8
    else:
        settled(out, action, 0, False)
    _record(
        {
            "round": "AG383",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"action": action, "economic": economic},
        }
    )


@pytest.mark.parametrize("action", ["cancel", "shrink"])
def test_ag383_h3_pre_effect_print_cannot_consume_pending_release(request, action: str):
    raw = scenario(action, other=False, partial=False, fee=0, late=6)
    out = _simulate(_audited(raw, 20))
    assert fills(out) == []
    assert sum(wallet(out, 0, 1)) == 8
    _record(
        {
            "round": "AG383",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"action": action},
            "expected": "zero_fills_for_pre_effect_print",
        }
    )
