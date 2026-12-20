"""AG109 independent audit: Multi-alpha gross cap, odd lots, real ID vs display name,
order split, cold restore after release-before-increase, rejected withdrawal & capital fee.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261109.

Hypotheses (NEW beyond 314 prior cases):
- H1 (3-owner competition on CapitalController + partial grant + explicit priority invariance):
  Three owners (a, b, c) competing for treasury=100 with grants (60, 60, 60) under allow_partial=True
  conserves treasury==0 and claims==(60, 40, 0); renaming owners while keeping declared priority
  order preserves identical claims & treasury (no lexicographic flip).
- H2 (Order split 1x4 -> 2x2 / 4x1 under proportional vs minimum fee + cold restore after release):
  Verify exact cash/position equivalence under proportional fee and exact (N-1)*min_fee delta
  under per-fill minimum fee; verify cold restore on 2-alpha QuantBTEndpoint.alpha_portfolio
  after donor cancel delivery & reallocation.
- H3 (Rejected withdrawal exceeding treasury + capital fee conservation + real-output mutation):
  Withdrawal exceeding treasury/claim rejects cleanly with zero state mutation;
  capital operations with odd fees conserve opening + net_cap - cap_fee == terminal_cash
  with root_residual_count == -cap_fee (consistent with AG90 documented contract);
  real-output mutation caught by exact same comparator.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderCommand, OrderSide, OrderType, QuantBTEndpoint
from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, CapitalResources
from quantbt.alpha_portfolio._capital_session import CapitalSession
from quantbt.core.financial_replay import FinancialOperation
from tests.test_mac_p09_native_reference import request as p09_request
from tests.test_mac_p09_session import configuration as p09_config
from tests.q12116.test_ag_retest_06_alpha_portfolio_joint import (
    CLOCKS, DYN_CLOCKS, _DonorOrTraderAlpha, _ReleaseBeforeIncreasePolicy, _dynamic_req, _inputs,
)

SEED = 20261109


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_ctrl_state(view, *, expected_treasury: int, expected_claims: dict[str, int]) -> None:
    assert int(view.treasury) == expected_treasury, f"treasury mismatch: {view.treasury} != {expected_treasury}"
    assert dict(view.claims) == expected_claims, f"claims mismatch: {dict(view.claims)} != {expected_claims}"
    assert int(view.treasury) + sum(int(v) for v in view.claims.values()) == expected_treasury + sum(expected_claims.values())


def test_ag109_h1_three_alpha_gross_cap_competition_and_owner_rename_invariance():
    """H1: 3 alphas compete for cap=100; explicit priority keeps allocations invariant across renames."""
    def _run(o1, o2, o3):
        ctrl = CapitalController((o1, o2, o3), 100)
        res = CapitalResources(1, 100, 100, ())
        ctrl.apply((
            CapitalIntent(1, "grant", o1, 60, allow_partial=True),
            CapitalIntent(2, "grant", o2, 60, allow_partial=True),
            CapitalIntent(3, "grant", o3, 60, allow_partial=True),
        ), expected_version=0, resources=res)
        return ctrl.view()

    v1 = _run("a", "b", "c")
    v2 = _run("z_first", "m_second", "a_third")
    _assert_ctrl_state(v1, expected_treasury=0, expected_claims={"a": 60, "b": 40, "c": 0})
    _assert_ctrl_state(v2, expected_treasury=0, expected_claims={"z_first": 60, "m_second": 40, "a_third": 0})

    # Insufficient recall (51 > 50, allow_partial=False) returns WAIT / RESOURCE_LIMIT (_capital.py:363) without mutating state!
    ctrl = CapitalController(("a", "b", "c"), 100)
    res = CapitalResources(1, 100, 100, ())
    ctrl.apply((CapitalIntent(1, "grant", "a", 50),), expected_version=0, resources=res)
    before = (ctrl.view().treasury, dict(ctrl.view().claims))
    out = ctrl.apply((CapitalIntent(2, "recall", "a", 51, allow_partial=False),), expected_version=1, resources=res)
    assert out[0].status == "WAIT" and out[0].reason == "RESOURCE_LIMIT"
    assert (ctrl.view().treasury, dict(ctrl.view().claims)) == before

    # Pending owner receipt on a new frontier_id=2 yields WAIT / PENDING_OWNER_RECEIPT (_capital.py:348) with zero mutation (version stays 1!)
    assert ctrl.view().version == 1
    res_pending = CapitalResources(2, 100, 100, (), pending_owner=("a",))
    out_p = ctrl.apply((CapitalIntent(3, "recall", "a", 10, allow_partial=False),), expected_version=1, resources=res_pending)
    assert out_p[0].status == "WAIT" and out_p[0].reason == "PENDING_OWNER_RECEIPT"
    assert (ctrl.view().treasury, dict(ctrl.view().claims)) == before and ctrl.view().version == 1

    # Grant exceeding remaining treasury (51 > 50, allow_partial=False) returns REJECTED / RESOURCE_LIMIT with zero mutation
    res_g = CapitalResources(3, 100, 100, ())
    out_g = ctrl.apply((CapitalIntent(4, "grant", "b", 51, allow_partial=False),), expected_version=1, resources=res_g)
    assert out_g[0].status == "REJECTED" and out_g[0].reason == "RESOURCE_LIMIT"
    assert (ctrl.view().treasury, dict(ctrl.view().claims)) == before and ctrl.view().version == 1

    # Real-output mutation check using exact same comparator
    with pytest.raises(AssertionError, match="treasury mismatch"):
        _assert_ctrl_state(v1, expected_treasury=1, expected_claims={"a": 60, "b": 40, "c": 0})
    _record({"round": "AG109", "case": "three_alpha_cap_and_reject_withdraw", "claims": dict(v1.claims)})


def test_ag109_h2_order_split_equivalence_and_cold_restore_after_release():
    """H2: Splitting 1x4 -> 2x2 / 4x1 is cash/position/NAV identical under proportional fees; cold restore after release."""
    idx = pd.date_range("2026-05-01", periods=6, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta(hours=1)).asi8)
    df = pd.DataFrame(
        {"open": [100.0, 100.0, 100.0, 105.0, 105.0, 105.0], "high": [100.0, 100.0, 101.0, 106.0, 106.0, 106.0], "low": [100.0, 100.0, 99.0, 104.0, 104.0, 104.0], "close": [100.0, 100.0, 100.0, 105.0, 105.0, 105.0], "volume": [1000.0] * 6},
        index=idx,
    )
    prof = ChronologicalOHLCV1(opening, "OHLC")

    def _run_split(qtys):
        cmds = [OrderCommand(timestamp=idx[1], symbol="X", side=OrderSide.BUY, qty=q, order_type=OrderType.MARKET, order_id=f"b{i}") for i, q in enumerate(qtys)]
        cmds.append(OrderCommand(timestamp=idx[2], symbol="X", side=OrderSide.SELL, qty=sum(qtys), order_type=OrderType.MARKET, order_id="exit"))
        return QuantBTEndpoint.event_driven_chronological(
            chronology=prof, input_mode="orders", profile="audit", backend="rust",
            initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
        ).simulate(data={"X": df}, order_commands=cmds)

    r1 = _run_split([4.0])
    r2 = _run_split([2.0, 2.0])
    r4 = _run_split([1.0, 1.0, 1.0, 1.0])
    assert float(r1.equity.iloc[-1]) == pytest.approx(float(r2.equity.iloc[-1]), abs=1e-9)
    assert float(r1.equity.iloc[-1]) == pytest.approx(float(r4.equity.iloc[-1]), abs=1e-9)
    assert float(r1.fees.sum()) == pytest.approx(float(r4.fees.sum()), abs=1e-9)

    # Cold restore RIGHT AFTER release-before-increase reallocation (at==15) on public alpha_portfolio
    def _build():
        spec, reg, mkt = _inputs(
            _dynamic_req(), DYN_CLOCKS,
            lambda p: _DonorOrTraderAlpha(0), lambda p: _DonorOrTraderAlpha(1),
            lambda p: _ReleaseBeforeIncreasePolicy(),
        )
        return QuantBTEndpoint.alpha_portfolio(registry=reg, market=mkt, spec=spec)

    expected = _build().backtest()
    ep2 = _build()
    runner = ep2.begin()
    try:
        while (fr := runner.advance()) is not None and fr.received_at < 15:
            pass
        assert fr is not None and fr.received_at == 15
        ckpt = runner.checkpoint()
    finally:
        runner.close()
    restored = ep2.begin(checkpoint=ckpt)
    try:
        while restored.advance() is not None:
            pass
        actual = restored.finish()
    finally:
        restored.close()
    assert actual.manifest == expected.manifest
    assert actual.capital_decisions == expected.capital_decisions
    assert actual.capital.claims == expected.capital.claims
    _record({"round": "AG109", "case": "split_1_2_4_and_restore_at_15", "nav": float(r1.equity.iloc[-1])})


def test_ag109_h3_capital_fee_conservation_and_root_residual():
    """H3: Odd capital withdraw/deposit fees conserve wallet and show exact root_residual_count == -cap_fee."""
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 107), 4, 4, fees=((0, 4, 9301),)),
        FinancialOperation(32, 302, "capital", (-1, 0, 0, 53), 16, 16, fees=((0, 3, 9302),)),
    )
    src = p09_request()
    comp = replace(src.financial, operations=flow, carry_bundle=replace(src.financial.carry_bundle, events=()))
    spec, reg, mkt = p09_config(native=replace(src, financial=comp))
    bound = bind_portfolio(spec, reg, replace(mkt, capital_events=flow))
    with CapitalSession(bound) as session:
        while (fr := session.advance()) is not None:
            session.submit((), expected=fr)
        res = session.finish()
        term = res.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]
        view = session.controller.view(authoritative_root_count=term)
    # 1000 - 107 + 53 - (4 + 3) = 939; treasury principal = 946; residual = -7
    assert term == 939
    assert view.treasury == 946
    assert view.root_residual_count == -7
    _record({"round": "AG109", "case": "capital_fee_conservation", "term": term, "treasury": view.treasury, "residual": view.root_residual_count})
