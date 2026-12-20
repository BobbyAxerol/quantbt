"""AG157 independent audit: Public alpha_portfolio timeline using OrderExecutionOpportunity events
(explicitly distinguished from OHLC candle bars!) interleaved with observation grid marks:
  - H1: Public QuantBTEndpoint.alpha_portfolio (2 alphas owning A, B on one shared account):
        proves a0 ACTUALLY fills 1 lot @ 100 BEFORE cutoff t=14 (t=6), while mutating a1's
        future opportunity at t=22 (price 100 -> 140) flips a1 from FILLED (1 lot @ 100) to
        UNFILLED (0 lots, resting!) without affecting a0's pre-cutoff fill, receipt clock,
        claims or treasury!
  - H2: Attempting a 2-currency request on alpha_portfolio fails closed explicitly with
        ContractError("UNSUPPORTED_SETTLEMENT") (profile limit, separated from executed proof!).
  - H3: On the supported native equivalent route (QuantBTEndpoint.fill_replay with CarryEvent('fx')),
        shifting FX available_at by 1 step (10 -> 11 -> 12) shifts the NAV step 200.0 -> 250.0
        to the EXACT matching observation grid tick (never retroactive!), with real-output
        mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r154-r159 (GOAL_AG154_159_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261157.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import (
    AccountSpec,
    AlphaPortfolioSpec,
    AlphaSpec,
    ComponentRef,
    ComponentRegistration,
    ComponentRegistry,
)
from quantbt.alpha_portfolio._binding import ORDER_CONTRACT, PortfolioMarket
from quantbt.alpha_portfolio._capital import CapitalIntent
from quantbt.contracts._shared import ContractError
from quantbt.contracts.identity import AccountIdentityV1, IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionOpportunity
from tests.algorithms_q12110.test_q12110_public import fills as ob_fills
from tests.test_mac_p09_native_reference import COMMITTED_RISK, _limit, request

SEED = 20261157
DIGEST = sha256(b"AG157 two-alpha interleaved opportunity/mark fixture").hexdigest()
CAPITAL = ComponentRef("fixture.ag157.capital", "1", DIGEST, {})


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_nav_curve(actual: list[tuple[int, float]], expected: list[tuple[int, float]]) -> None:
    """Shared comparator for real NAV timelines and mutated real outputs."""
    assert actual == expected, f"NAV timeline mismatch: {actual} != {expected}"


def _opp(event_id, *, at, symbol, side, price, lots):
    return OrderExecutionOpportunity(
        event_id=event_id, source_id=100 + event_id, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
        liquidity_id=event_id, symbol=symbol, side=side, price_ticks=price, lots=lots,
        role="taker", maximum_age_ns=0,
    )


class _Actor:
    def __init__(self, symbol: int, at: int, oid: int):
        self.symbol, self.at, self.oid, self.sent = symbol, at, oid, []

    def on_order_event(self, ctx):
        if ctx.received_at == self.at and self.oid not in self.sent:
            self.sent.append(self.oid)
            ctx.submit(replace(_limit(self.oid, side=1, lots=1, price=100), symbol=self.symbol))

    def snapshot_state(self): return json.dumps(self.sent).encode("ascii")
    def restore_state(self, pkt): self.sent = list(json.loads(pkt))


class _Cap:
    def __init__(self): self.done = False
    def on_capital_frontier(self, ctx):
        if ctx.received_at == 2 and not self.done:
            self.done = True
            return (CapitalIntent("g0", "grant", "a0", 400), CapitalIntent("g1", "grant", "a1", 400))
        return None
    def snapshot_state(self): return b"1" if self.done else b"0"
    def restore_state(self, pkt): self.done = pkt == b"1"


def _two_alpha_ep(*, future_price: int = 100, two_currencies: bool = False):
    replay = request(horizon=30).financial
    orders = replay.order_bundle
    marks = replay.marks * 2
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, marks=marks))
    inst = replace(orders.instruments[0], upper_price_ticks=150)
    orders = replace(
        orders,
        instruments=(inst, replace(inst, symbol=1, instrument=1)),
        opportunities=(
            _opp(10, at=6, symbol=0, side=1, price=100, lots=1),
            _opp(11, at=22, symbol=1, side=1, price=future_price, lots=1),
        ),
        decision_times=(2, 14, 20),
        initial_risk=risk,
    )
    currencies = (FinancialCurrency("1"), FinancialCurrency("1")) if two_currencies else replay.currencies
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1000), FinancialPrice(2.0, 0, 0, maximum_age_ns=1000)) if two_currencies else replay.fx
    financial = replace(
        replay,
        currencies=currencies,
        fx=fx,
        instruments=replay.instruments * 2,
        marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=replay.as_of)),
        order_bundle=orders,
        carry_bundle=CarryBundle(()),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(6, 14, 22), capture_events=True),
    )
    env = FinancialExecutionRequestV1(financial=financial)
    env = replace(env, handshake=replace(env.handshake, required_capabilities=tuple(sorted({*env.handshake.required_capabilities, COMMITTED_RISK}))))
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross", "USD", "1", "model_proposal", "gross")
    refs = tuple(ComponentRef(f"fixture.ag157.{i}", "1", DIGEST, {}) for i in range(2))
    spec = AlphaPortfolioSpec.from_simple(
        account=account, initial_capital=1000,
        alphas=(
            AlphaSpec("a0", ("A",), refs[0], "order", True, "receipt"),
            AlphaSpec("a1", ("B",), refs[1], "order", True, "receipt"),
        ),
        capital_policy=CAPITAL,
    )
    registry = ComponentRegistry((
        ComponentRegistration("strategy", refs[0].ref, "1", DIGEST, lambda p: _Actor(0, 2, 1001), {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[1].ref, "1", DIGEST, lambda p: _Actor(1, 20, 1002), {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, lambda p: _Cap(), {}),
    ))
    instruments = tuple(InstrumentIdentityV1("modeled", "test", f"{s}-USD") for s in ("A", "B"))
    identities = IdentityRegistryV1((), instruments, (InstrumentAliasV1("A", instruments[0].key), InstrumentAliasV1("B", instruments[1].key)), (AccountIdentityV1("modeled", "test", "main", "physical"),))
    market = PortfolioMarket(env, identities, ("A", "B"), decision_times_by_alpha=(("a0", (2,)), ("a1", (20,))))
    return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)


def test_ag157_h1_h2_future_opp_invariance_and_two_currency_guard():
    """H1: Proves a0 ACTUALLY fills 1 lot @ 100 before cutoff (t=6) while mutating a1's future
    opportunity at t=22 (price 100 -> 140) flips a1 from FILLED (1@100) to UNFILLED (0 lots)
    without altering a0's pre-cutoff fill, receipt clock, claims or treasury.
    H2: 2-currency alpha_portfolio fails closed with ContractError('UNSUPPORTED_SETTLEMENT')."""
    r1 = _two_alpha_ep(future_price=100).backtest()
    r2 = _two_alpha_ep(future_price=140).backtest()

    f1 = [(int(x["order_id"]), int(x["economic_at"]), int(x["fill_price_ticks"]), int(x["fill_delta_lots"])) for x in ob_fills(r1.native_result)]
    f2 = [(int(x["order_id"]), int(x["economic_at"]), int(x["fill_price_ticks"]), int(x["fill_delta_lots"])) for x in ob_fills(r2.native_result)]
    assert f1 == [(1001, 6, 100, 1), (1002, 22, 100, 1)], f1
    assert f2 == [(1001, 6, 100, 1)], f2
    assert dict(r1.capital.claims) == dict(r2.capital.claims) == {"a0": 400, "a1": 400}
    assert int(r1.capital.treasury) == int(r2.capital.treasury) == 200
    assert r1.capital_decisions == r2.capital_decisions

    with pytest.raises(ContractError, match="UNSUPPORTED_SETTLEMENT"):
        _two_alpha_ep(two_currencies=True).validate()

    _record({"round": "AG157", "case": "h1_h2_prefix_invariance_and_guard", "fills_100": f1, "fills_140": f2, "claims": dict(r1.capital.claims), "guard": "UNSUPPORTED_SETTLEMENT"})


def test_ag157_h3_fx_1step_available_at_cutoff_on_native_equivalent_route():
    """H3: On QuantBTEndpoint.fill_replay with CarryEvent('fx') (separate equivalent route for
    multi-currency FX), shifting FX available_at by 1 step (10 -> 11 -> 12) shifts NAV 200.0 -> 250.0
    (100 + 50*2.0 -> 100 + 50*3.0) to exact matching tick."""
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    expected_by_av = {
        10: [(0, 200.0), (9, 200.0), (10, 250.0), (11, 250.0), (12, 250.0), (20, 250.0)],
        11: [(0, 200.0), (9, 200.0), (10, 200.0), (11, 250.0), (12, 250.0), (20, 250.0)],
        12: [(0, 200.0), (9, 200.0), (10, 200.0), (11, 200.0), (12, 250.0), (20, 250.0)],
    }
    last_navs = None
    for av, exp in expected_by_av.items():
        req = FinancialAuditedReplayRequestV2.from_financial(
            FinancialReplayRequest(
                accounts=(0,), currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
                instruments=(FinancialInstrument(0, "1"),),
                opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)), (0, 1, (50, 0, 0, 0, 0, 0, 0))),
                operations=(), as_of=20, reporting_currency=0,
                fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(2.0, 0, 0, maximum_age_ns=100)),
                marks=(FinancialPrice(10.0, 0, 0, maximum_age_ns=100),),
                carry_bundle=CarryBundle((CarryEvent(10, "fx", (1, 100), 10, av, 900, 0, reference="3.0"),)),
                observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(9, 10, 11, 12), capture_events=False),
                retention="audit", admission="recorded_fact",
            ),
            audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=16, maximum_cash_postings=32, maximum_position_postings=16, maximum_state_cells=32, maximum_auxiliary_rows=64),
        )
        res = ep.simulate(financial_request=req)
        got = [(int(t), float(n)) for t, n in zip(res.observation_history.buffers["clocks"][:, 0], res.observation_history.buffers["nav"])]
        _assert_nav_curve(got, exp)
        last_navs = got

    # Real-output mutation check through SAME comparator helper
    mut = list(last_navs)
    mut[2] = (mut[2][0], 250.0)
    with pytest.raises(AssertionError, match="NAV timeline mismatch"):
        _assert_nav_curve(mut, expected_by_av[12])

    _record({"round": "AG157", "case": "h3_fx_1step_cutoff", "tested_available_at": [10, 11, 12]})
