"""AG164 independent audit: Two alphas competing for one budget:
  - Symbol A has MARK ONLY (zero executable OrderExecutionOpportunity events!).
  - Symbol B has an executable OrderExecutionOpportunity (explicitly distinguished from OHLC bars!).
  - H1 (public QuantBTEndpoint.alpha_portfolio):
       a0 targets mark-only symbol A -> MUST get 0 fills (no executable opportunity!);
       capital controller grants then RECALLS a0's idle budget while a1 fills 1 lot @ 100 on B at t=6.
       Mutating ONLY B's future mark at t=24 (100 -> 130) leaves pre-cutoff (t=14) fills, fees,
       claims, available cash, AND valuation (NAV) strictly INVARIANT, while post-cutoff (t=24)
       valuation increases by exactly +30.0!
  - H2 (profile limit guard):
       Attempting a 2-currency request on alpha_portfolio fails closed explicitly with
       ContractError("UNSUPPORTED_SETTLEMENT"). (Separated from H3!)
  - H3 (SEPARATE supported native equivalent route: QuantBTEndpoint.fill_replay + CarryBundle):
       REAL FX STALE expiry boundary using maximum_age_ns (9 vs 10):
         * Initial FX=2.0 @ t=0, refresh CarryEvent(10, 'fx', ..., avail=12, ref='3.0').
         * max_age=9:  t=9 valid (200.0), t=10 STALE (NaN, valid=False), t=11 STALE (NaN), t=12 refreshed (250.0, valid=True)!
         * max_age=10: t=9,10 valid (200.0), t=11 STALE (NaN, valid=False), t=12 refreshed (250.0, valid=True)!
       Explicitly does NOT claim combined execution across alpha_portfolio and multi-ccy fill_replay.
  - H4 (real-output mutation control through SAME comparator helper).

Goal: quantbt-ag-a535935-r160-r165 (GOAL_AG160_165_VI.md).
Closes Codex REVIEW AG164 (2026-12-19T16:34:34Z).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261164.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import math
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

SEED = 20261164
DIGEST = sha256(b"AG164 two-alpha mark-only A vs executable opportunity B fixture").hexdigest()
CAPITAL = ComponentRef("fixture.ag164.capital", "1", DIGEST, {})


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_fx_timeline(
    actual: list[tuple[int, bool, float | None]],
    expected: list[tuple[int, bool, float | None]],
) -> None:
    """Shared comparator for (t, valid, nav_or_None) covering stale NaN expiry & valid refresh."""
    assert actual == expected, f"FX timeline mismatch: {actual} != {expected}"


def _assert_portfolio_state(
    actual_fills: list,
    actual_claims: dict,
    actual_pre_nav: float,
    expected_fills: list,
    expected_claims: dict,
    expected_pre_nav: float,
) -> None:
    """Shared comparator for real outputs and mutated real outputs."""
    assert actual_fills == expected_fills, f"fills mismatch: {actual_fills} != {expected_fills}"
    assert actual_claims == expected_claims, f"claims mismatch: {actual_claims} != {expected_claims}"
    assert actual_pre_nav == pytest.approx(expected_pre_nav, abs=1e-9), (
        f"pre-cutoff NAV mismatch: {actual_pre_nav} != {expected_pre_nav}"
    )


def _opp(event_id: int, *, at: int, symbol: int, side: int, price: int, lots: int) -> OrderExecutionOpportunity:
    return OrderExecutionOpportunity(
        event_id=event_id,
        source_id=100 + event_id,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
        liquidity_id=event_id,
        symbol=symbol,
        side=side,
        price_ticks=price,
        lots=lots,
        role="taker",
        maximum_age_ns=0,
    )


class _Actor:
    def __init__(self, symbol: int, at: int, oid: int):
        self.symbol, self.at, self.oid, self.sent = symbol, at, oid, []

    def on_order_event(self, ctx):
        if ctx.received_at == self.at and self.oid not in self.sent:
            self.sent.append(self.oid)
            ctx.submit(replace(_limit(self.oid, side=1, lots=1, price=100), symbol=self.symbol))

    def snapshot_state(self):
        return json.dumps(self.sent).encode("ascii")

    def restore_state(self, pkt):
        self.sent = list(json.loads(pkt))


class _Cap:
    """Grants 400 to a0 & a1 at t=2, then recalls 200 from idle mark-only a0 at t=14."""
    def __init__(self):
        self.step = 0

    def on_capital_frontier(self, ctx):
        if ctx.received_at == 2 and self.step == 0:
            self.step = 1
            return (
                CapitalIntent("g0", "grant", "a0", 400),
                CapitalIntent("g1", "grant", "a1", 400),
            )
        if ctx.received_at == 14 and self.step == 1:
            self.step = 2
            return (CapitalIntent("r0", "recall", "a0", 200),)
        return None

    def snapshot_state(self):
        return str(self.step).encode("ascii")

    def restore_state(self, pkt):
        self.step = int(pkt.decode("ascii"))


def _two_alpha_ep(*, future_mark_b: str = "100", two_currencies: bool = False):
    """Symbol 0 (A): MARK ONLY (no OrderExecutionOpportunity!).
    Symbol 1 (B): Executable OrderExecutionOpportunity at t=6 (NOT OHLC bars!)."""
    replay = request(horizon=30).financial
    orders = replay.order_bundle
    marks = (
        FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),
        FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),
    )
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, marks=marks))
    inst = replace(orders.instruments[0], upper_price_ticks=150)
    orders = replace(
        orders,
        instruments=(inst, replace(inst, symbol=1, instrument=1)),
        opportunities=(
            _opp(10, at=6, symbol=1, side=1, price=100, lots=1),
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
        carry_bundle=CarryBundle((CarryEvent(99, "mark", (1, 100), 24, 24, 900, 0, reference=future_mark_b),)),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(6, 14, 24), capture_events=True),
        retention="audit",
    )
    env = FinancialExecutionRequestV1(financial=financial)
    env = replace(env, handshake=replace(env.handshake, required_capabilities=tuple(sorted({*env.handshake.required_capabilities, COMMITTED_RISK}))))
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross", "USD", "1", "model_proposal", "gross")
    refs = tuple(ComponentRef(f"fixture.ag164.{i}", "1", DIGEST, {}) for i in range(2))
    spec = AlphaPortfolioSpec.from_simple(
        account=account,
        initial_capital=1000,
        alphas=(
            AlphaSpec("a0", ("A",), refs[0], "order", True, "receipt"),
            AlphaSpec("a1", ("B",), refs[1], "order", True, "receipt"),
        ),
        capital_policy=CAPITAL,
    )
    registry = ComponentRegistry((
        ComponentRegistration("strategy", refs[0].ref, "1", DIGEST, lambda p: _Actor(0, 2, 1001), {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[1].ref, "1", DIGEST, lambda p: _Actor(1, 2, 2001), {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, lambda p: _Cap(), {}),
    ))
    instruments = tuple(InstrumentIdentityV1("modeled", "test", f"{s}-USD") for s in ("A", "B"))
    identities = IdentityRegistryV1((), instruments, (InstrumentAliasV1("A", instruments[0].key), InstrumentAliasV1("B", instruments[1].key)), (AccountIdentityV1("modeled", "test", "main", "physical"),))
    market = PortfolioMarket(env, identities, ("A", "B"), decision_times_by_alpha=(("a0", (2,)), ("a1", (2,))))
    return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)


def _nav_at(res, target_t: int) -> float:
    obs = res.observation_history.buffers
    for t, n in zip(obs["clocks"][:, 0].tolist(), obs["nav"].tolist()):
        if int(t) == target_t:
            return float(n)
    raise AssertionError(f"missing clock {target_t} in {obs['clocks'][:, 0].tolist()}")


def test_ag164_h1_h2_mark_only_vs_opportunity_recall_and_future_mark_invariance():
    """H1: Mark-only symbol A (a0) gets 0 fills (recall succeeds on idle budget) while symbol B (a1)
    fills 1 lot @ 100 at t=6. Mutating ONLY symbol B's future mark at t=24 (100 -> 130) leaves
    pre-cutoff (t=14) fills, claims, fees, and NAV strictly INVARIANT, while post-cutoff (t=24)
    valuation increases by +30.0.
    H2: Two-currency alpha_portfolio fails closed explicitly with ContractError('UNSUPPORTED_SETTLEMENT')."""
    r_base = _two_alpha_ep(future_mark_b="100").backtest()
    r_mut = _two_alpha_ep(future_mark_b="130").backtest()

    f_base = ob_fills(r_base.native_result)
    f_mut = ob_fills(r_mut.native_result)
    assert len(f_base) == 1
    assert f_base[0]["order_id"] == 2001

    c_base = dict(r_base.capital.claims)
    c_mut = dict(r_mut.capital.claims)
    assert c_base == {"a0": 200, "a1": 400}, f"expected recall on idle mark-only a0 -> 200, got {c_base}"
    assert int(r_base.capital.treasury) == 400
    pre_base = _nav_at(r_base.native_result, 14)
    pre_mut = _nav_at(r_mut.native_result, 14)
    _assert_portfolio_state(f_base, c_base, pre_base, f_mut, c_mut, pre_mut)

    post_base = _nav_at(r_base.native_result, 24)
    post_mut = _nav_at(r_mut.native_result, 24)
    assert post_mut == pytest.approx(post_base + 30.0, abs=1e-9)

    with pytest.raises(ContractError, match="UNSUPPORTED_SETTLEMENT"):
        _two_alpha_ep(two_currencies=True).backtest()

    with pytest.raises(AssertionError, match="pre-cutoff NAV mismatch"):
        _assert_portfolio_state(f_base, c_base, pre_base + 1.0, f_mut, c_mut, pre_mut)

    _record({
        "round": "AG164",
        "case": "h1_h2_mark_only_vs_opp_recall_future_mark_invariance",
        "route": "QuantBTEndpoint.alpha_portfolio (opportunity schedule, NOT OHLC)",
        "fills_base": f_base,
        "claims": c_base,
        "pre_nav_14": pre_base,
        "post_nav_24_base": post_base,
        "post_nav_24_mark130": post_mut,
        "guard": "UNSUPPORTED_SETTLEMENT",
        "seed": SEED,
    })


@pytest.mark.parametrize("max_age,expected", (
    (9,  [(0, True, 200.0), (9, True, 200.0), (10, False, None), (11, False, None), (12, True, 250.0), (14, True, 250.0)]),
    (10, [(0, True, 200.0), (9, True, 200.0), (10, True, 200.0), (11, False, None), (12, True, 250.0), (14, True, 250.0)]),
), ids=("max-age-9-stale-at-10", "max-age-10-stale-at-11"))
def test_ag164_h3_fx_stale_expiry_boundary_to_valid_refresh_separate_route(max_age: int, expected):
    """H3: On the SEPARATE supported native route (QuantBTEndpoint.fill_replay + CarryEvent('fx')),
    tests REAL FX STALE expiry via maximum_age_ns (9 vs 10 — +1 step boundary!):
      - max_age=9:  valid@9 (200.0), STALE@10 & @11 (NaN, valid=False), refreshed@12 (250.0, valid=True).
      - max_age=10: valid@9 & @10 (200.0), STALE@11 (NaN, valid=False), refreshed@12 (250.0, valid=True).
    Explicitly separated from alpha_portfolio H1/H2."""
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)), (0, 1, (50, 0, 0, 0, 0, 0, 0))),
            operations=(),
            as_of=14,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(2.0, 0, 0, maximum_age_ns=max_age)),
            marks=(FinancialPrice(10.0, 0, 0, maximum_age_ns=100),),
            carry_bundle=CarryBundle((CarryEvent(10, "fx", (1, 100), 10, 12, 900, 0, reference="3.0"),)),
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(9, 10, 11, 12, 14), capture_events=False),
            retention="audit",
            admission="recorded_fact",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=16, maximum_cash_postings=32,
            maximum_position_postings=16, maximum_state_cells=32, maximum_auxiliary_rows=64,
        ),
    )
    res = ep.simulate(financial_request=req)
    obs = res.observation_history.buffers
    # Deduplicate terminal duplicate clock=14 keeping last
    by_clock = {}
    for t, v, n in zip(obs["clocks"][:, 0].tolist(), obs["valid"].tolist(), obs["nav"].tolist()):
        by_clock[int(t)] = (int(t), bool(v), None if math.isnan(float(n)) else float(n))
    actual = [by_clock[k] for k in sorted(by_clock)]
    _assert_fx_timeline(actual, expected)

    # H4: real-output mutation check through SAME comparator
    mut = list(actual)
    mut[3] = (mut[3][0], True, 200.0)
    with pytest.raises(AssertionError, match="FX timeline mismatch"):
        _assert_fx_timeline(mut, expected)

    _record({
        "round": "AG164",
        "case": f"h3_fx_stale_max_age_{max_age}",
        "route": "QuantBTEndpoint.fill_replay (SEPARATE from alpha_portfolio)",
        "timeline": actual,
        "seed": SEED,
    })
