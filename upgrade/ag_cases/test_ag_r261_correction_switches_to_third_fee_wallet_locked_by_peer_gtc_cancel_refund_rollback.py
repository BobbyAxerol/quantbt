"""AG261 independent audit: Funding correction switches/charges into a THIRD fee
currency (ccy=3) while a peer GTC order locks that exact wallet! Test
refund/debit order permutation (reverse in (False, True)), fee_tokens in (1, 2)
across cut in (5, 7, 10), atomic rollback when short 1 unit (fee_tokens=3 vs 2
released, InsufficientSpendable with ZERO partial postings across all audit
tables!), plus control omitting correction and negative comparator check.

Tags: H1 [ENGINE], H2 [GUARD], H3 [ENGINE].
Seed: 20261261.
Route: tests.q12116.test_shared_fee_currency (native_currency_v1).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261261


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("fee_tokens", [1, 2])
@pytest.mark.parametrize("cut", [5, 7, 10])
def test_ag261_h1_correction_switches_to_third_ccy_locked_by_peer_gtc(
    reverse: bool, fee_tokens: int, cut: int
):
    # At t=7 funding bill (ccy=2: 2) arrives; at t=8 correction refunds ccy=2 (-1)
    # and charges THIRD fee currency ccy=3 (fee_tokens) while peer GTC holds ccy=3!
    charges = ((2, 2, 901),)
    delta = ((2, -1, 903), (3, fee_tokens, 904))
    if reverse:
        delta = delta[::-1]
    raw = books("depth", tokens=60, lots=(20, 20), credit="correct", charges=charges, delta=delta)
    out = replay(raw, cut)
    all_costs = charges + delta
    btc = 12 + 4
    eth = 9 - sum(q for c, q, _ in all_costs if c == 2)
    check(out, 60, [(10, 3, 1, (1,)), (11, 101, btc, (1,)), (10, 3, eth, (1,))], funding=4, fees=all_costs)
    got_turnover = sum(px * lots for _, px, lots in fills(out))
    assert got_turnover == 3 * 1 + 101 * btc + 3 * eth
    clocks = out.native.order_execution.account_report_times.reshape(-1, 3).tolist()
    assert clocks.count([7, 7, 12]) == 1
    assert clocks.count([8, 8, 14]) == 1
    _record({
        "round": "AG261",
        "tag": "ENGINE",
        "reverse": reverse,
        "fee_tokens": fee_tokens,
        "cut": cut,
        "turnover": got_turnover,
        "nav": float(out.nav),
    })


@pytest.mark.parametrize("reverse", [False, True])
def test_ag261_h2_guard_short_1unit_atomic_rollback_all_postings(reverse: bool):
    # At t=6 one fee charged and all 21 tokens left are held; shrinking ETH frees 2 tokens.
    # Charging 3 tokens in ccy=3 is 1 unit short -> InsufficientSpendable, 0 partial postings!
    costs = ((2, 2, 911), (3, 3, 912))
    if reverse:
        costs = costs[::-1]
    raw = books("depth", tokens=22, lots=(20, 20), credit="fund", charges=costs)
    prefix = _simulate(view(raw, 6)).native
    assert balances(_simulate(view(raw, 6)))[0, 3][:2] == (0, 21)
    with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
        _simulate(view(raw, 20))
    failed = caught.value.quantbt_financial_partial
    assert failed.balance_keys.tolist() == prefix.balance_keys.tolist()
    assert failed.balance_counts.tolist() == prefix.balance_counts.tolist()
    assert failed.order_execution.original_fill_count == 1
    for table in ("account.operations", "account.cash_postings", "account.terminal_reservations"):
        assert failed.financial_audit_page_v1(table, 0, 64, 4096)["rows"] == prefix.financial_audit_page_v1(table, 0, 64, 4096)["rows"]
    _record({"round": "AG261", "tag": "GUARD", "reverse": reverse, "error": "InsufficientSpendable"})


def test_ag261_h3_control_omit_correction_and_negative_comparator():
    raw_no_corr = books("depth", tokens=60, lots=(20, 20), credit="fund", charges=((2, 2, 901),), delta=())
    out = replay(raw_no_corr, 7)
    check(out, 60, [(10, 3, 1, (1,)), (11, 101, 15, (1,)), (10, 3, 7, (1,))], funding=3, fees=((2, 2, 901),))
    with pytest.raises(AssertionError):
        check(out, 60, [(10, 3, 1, (1,)), (11, 101, 15, (1,)), (10, 3, 8, (1,))], funding=3, fees=((2, 2, 901),))
    _record({"round": "AG261", "tag": "ENGINE", "case": "omit_correction_control"})
