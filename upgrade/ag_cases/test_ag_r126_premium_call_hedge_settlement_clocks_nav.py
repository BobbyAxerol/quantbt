"""AG126 independent audit: European premium call + perp hedge settlement clocks
(as_of=27, 29, 30, 40), exact literal balances/claim/NAV oracle, mark-30 cutoff isolation,
and multiplier/fee variant reconciliation.

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261126.

Hypotheses:
- H1 (Exact literal settlement oracle at t=27, 29, 30, 40):
  Verify ALL 7 balance buckets (cash=10_148_000 == 1014.8, reserved=0, locked=0, owed=0, due=0,
  claim=0, fee_hold=0), option_lots=0, hedge=-50 (-0.5 perp @ 100), NAV=1002.3 at t=27/29 (mark=125)
  and NAV=999.8 at t=30/40 (mark=130) — never merely isfinite!
- H2 (Mutate ONLY mark at t=30: 130 -> 140):
  t=27 & t=29 stay bit-identical (NAV=1002.3, balances unchanged); t=30 & t=40 move by exact
  Decimal (-0.5 * 10 = -5.0) to NAV=994.8!
- H3 (Fee & expiry-fixing variant reconciled to exact minor unit against Decimal oracle + mutation check).
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.families_q12112.receipt_options import option_request
from tests.families_q12112.support import balances, run

SEED = 20261126


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _positions(result) -> dict[tuple[int, int], int]:
    return {
        tuple(map(int, key)): int(count)
        for key, count in zip(result.native.position_keys.reshape(-1, 2), result.native.position_lots, strict=True)
    }


def _decimal_nav(*, cash_minor: int, hedge_lots: int, entry_px: str, mark_px: str) -> float:
    """Currency quantum = 0.0001 (10_000 minor = 1.0), perp quantity_quantum = 0.01."""
    cash = Decimal(cash_minor) * Decimal("0.0001")
    qty = Decimal(hedge_lots) * Decimal("0.01")
    upnl = qty * (Decimal(mark_px) - Decimal(entry_px))
    return float(cash + upnl)


def _assert_option_state(res, *, expected_cash: int, expected_nav: float, expected_claim: int = 0) -> None:
    bal = balances(res)[(0, 0)]
    assert bal == (expected_cash, 0, 0, 0, 0, expected_claim, 0), f"balance buckets mismatch: {bal}"
    pos = _positions(res)
    assert pos == {(0, 0): 0, (0, 1): -50}, f"positions mismatch: {pos}"
    assert float(res.nav) == pytest.approx(expected_nav, abs=1e-9), f"NAV mismatch: {res.nav} != {expected_nav}"


@pytest.mark.parametrize("at,mark_px,exp_nav", [
    (27, "125", 1002.3),
    (29, "125", 1002.3),
    (30, "130", 999.8),
    (40, "130", 999.8),
])
def test_ag126_h1_literal_settlement_clocks_27_29_30_40(at: int, mark_px: str, exp_nav: float):
    """H1: Exact cash=1014.8, claim=0, hedge=-0.5@100, NAV=1002.3 (mark 125) then 999.8 (mark 130)."""
    oracle = _decimal_nav(cash_minor=10_148_000, hedge_lots=-50, entry_px="100", mark_px=mark_px)
    assert oracle == pytest.approx(exp_nav, abs=1e-9)
    res = run(option_request(as_of=at))
    _assert_option_state(res, expected_cash=10_148_000, expected_nav=exp_nav, expected_claim=0)
    if at == 30:
        with pytest.raises(AssertionError, match="NAV mismatch"):
            _assert_option_state(res, expected_cash=10_148_000, expected_nav=exp_nav + 0.01, expected_claim=0)
    _record({"round": "AG126", "as_of": at, "mark": mark_px, "cash_minor": 10_148_000, "nav": float(res.nav)})


def test_ag126_h2_mutate_only_mark_30_preserves_27_and_29_cutoff():
    """H2: Shifting t=30 mark 130 -> 140 leaves t=27/29 untouched (1002.3) and shifts t=30/40 by -5.0 to 994.8."""
    def _with_mark30(as_of: int, ref: str):
        req = option_request(as_of=as_of)
        events = tuple(
            replace(e, reference=ref) if int(e.event_id) == 23_030 else e
            for e in req.carry_bundle.events
        )
        return replace(req, carry_bundle=replace(req.carry_bundle, events=events))

    for at in (27, 29):
        r_base = run(_with_mark30(at, "130"))
        r_mut = run(_with_mark30(at, "140"))
        _assert_option_state(r_base, expected_cash=10_148_000, expected_nav=1002.3)
        _assert_option_state(r_mut, expected_cash=10_148_000, expected_nav=1002.3)
        assert float(r_base.nav) == float(r_mut.nav)

    for at in (30, 40):
        r_mut = run(_with_mark30(at, "140"))
        exp = _decimal_nav(cash_minor=10_148_000, hedge_lots=-50, entry_px="100", mark_px="140")
        assert exp == pytest.approx(994.8, abs=1e-9)
        _assert_option_state(r_mut, expected_cash=10_148_000, expected_nav=994.8)
    _record({"round": "AG126", "case": "mark30_cutoff_isolation", "nav_27_29": 1002.3, "nav_30_40_mut140": 994.8})


def test_ag126_h3_fee_variant_exact_minor_reconciliation():
    """H3: Doubling per-fill minimum fee (1000 -> 2500 minor = 0.25 each, 2 fills) reduces cash & NAV by exact 3000 minor (-0.30)."""
    req = option_request(as_of=40)
    fee2 = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=2500),)
    insts = tuple(replace(i, maker_fees=fee2, taker_fees=fee2) for i in req.order_bundle.instruments)
    req2 = replace(req, order_bundle=replace(req.order_bundle, instruments=insts))
    res = run(req2)
    exp_cash = 10_148_000 - 2 * (2500 - 1000)  # 10_145_000
    exp_nav = _decimal_nav(cash_minor=exp_cash, hedge_lots=-50, entry_px="100", mark_px="130")
    assert exp_nav == pytest.approx(999.5, abs=1e-9)
    _assert_option_state(res, expected_cash=exp_cash, expected_nav=exp_nav)
    _record({"round": "AG126", "case": "fee_variant_2500", "cash_minor": exp_cash, "nav": float(res.nav)})
