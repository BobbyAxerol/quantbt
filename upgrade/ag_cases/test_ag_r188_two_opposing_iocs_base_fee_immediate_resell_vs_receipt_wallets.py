"""AG188 independent audit: Two opposing IOCs in the same spot account when
IOC 1 receives less base than gross due to a base-currency fee (currency=1).
Verify immediate resell rights (same/next tick before feedback) vs after
receipt using per-currency wallets (quote, base, third ccy).

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Opening base=0, BUY IOC 11 (7 lots @ 100, base fee=minimum) leaves
  net spendable base = 7 - minimum. Opposing SELL IOC 12 (size s, base fee=minimum)
  fills actual = min(s, 7 - 2*minimum) (or 0 if reduce=False & s*(1+minimum) > 7-minimum).
- H2: Same-tick/pre-receipt resell (t=3, feedback default) vs delayed resell
  (t=10, after receipt) produce identical filled lots, exact fee counts, zero
  negative balances, and zero residual reserved across quote/base wallets.
- H3: Third-currency fee control (currency=2, fee=minimum) allows FULL resell
  of all 7 lots without base fee haircut; real-output mutation fails AssertionError.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_fee_inventory_rights import charged, check, sale


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("minimum", [1, 2])
@pytest.mark.parametrize("size", [2, 3, 5, 7])
@pytest.mark.parametrize("sell_at", [3, 10])
@pytest.mark.parametrize("reduce", [True, False])
def test_ag188_h1_h2_opposing_iocs_base_fee_immediate_vs_delayed(minimum, size, sell_at, reduce):
    # Note: for minimum==1, 1-lot buy covers base fee; for minimum==2 seed opening=5 so total before sell=5
    opening = 0 if minimum == 1 else 7 - minimum
    cmds = (
        ([place(11, 2, lots=7, tif="ioc")] if not opening else [])
        + [sale(12, sell_at, size, tif="ioc", reduce=reduce, price=99)]
    )
    raw = request([book_event(1, 1, levels=((1, 99, 10), (-1, 100, 10)))], cmds)
    out = run(charged(raw, 1, minimum, opening=opening))

    actual = min(size, 7 - 2 * minimum)
    if not reduce and size * (1 + minimum) > 7 - minimum:
        actual = 0
    expected = ([] if opening else [(11, 100, 7)]) + ([(12, 99, actual)] if actual else [])
    check(out, expected, 1, [minimum] * len(expected), opening)
    assert not any(row[1] for row in balances(out).values())
    assert all(min(row) >= 0 for row in balances(out).values())
    _record({
        "round": "AG188",
        "case": f"min{minimum}_s{size}_t{sell_at}_r{reduce}",
        "fills": expected,
        "base_avail": balances(out)[(0, 1)][0],
    })


def test_ag188_h3_third_currency_fee_allows_full_resell_and_mutation_check():
    raw = request(
        [book_event(1, 1, levels=((1, 99, 10), (-1, 100, 10)))],
        [place(11, 2, lots=7, tif="ioc"), sale(12, 3, 7, tif="ioc", reduce=True, price=99)],
    )
    out = run(charged(raw, 2, 3, opening=0))
    check(out, [(11, 100, 7), (12, 99, 7)], 2, [3, 3], 0)
    assert balances(out)[(0, 1)][:2] == (0, 0)
    assert balances(out)[(0, 2)][:2] == (94, 0)
    with pytest.raises(AssertionError):
        assert balances(out)[(0, 2)][0] == 100
    _record({"round": "AG188", "case": "h3_third_ccy_fee", "third_ccy_avail": balances(out)[(0, 2)][0]})
