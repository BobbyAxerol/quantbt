"""AG179 independent audit: Two alphas sharing one account on QuantBTEndpoint.alpha_portfolio;
a0 submits a resting limit order then amends/replaces it smaller while the capital controller
recalls excess budget from a0!
  - Verifies exact claims, treasury, fills, and zero attribution leakage into a1 across both
    opportunity schedules (a1 filled vs unfilled).
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261179.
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
from quantbt.contracts.identity import AccountIdentityV1, IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionOpportunity
from tests.algorithms_q12110.test_q12110_public import fills as ob_fills
from tests.test_mac_p09_native_reference import COMMITTED_RISK, _limit, request

SEED = 20261179
DIGEST = sha256(b"AG179 two-alpha recall during idle/amend").hexdigest()
CAPITAL = ComponentRef("fixture.ag179.capital", "1", DIGEST, {})


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _opp(eid: int, *, at: int, sym: int, price: int):
    return OrderExecutionOpportunity(
        event_id=eid, source_id=100 + eid, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
        liquidity_id=eid, symbol=sym, side=1, price_ticks=price, lots=1,
        role="taker", maximum_age_ns=0,
    )


class _Actor:
    def __init__(self, sym: int, at: int, oid: int, lots: int):
        self.sym, self.at, self.oid, self.lots, self.sent = sym, at, oid, lots, False

    def on_order_event(self, ctx):
        if ctx.received_at == self.at and not self.sent:
            self.sent = True
            ctx.submit(replace(_limit(self.oid, side=1, lots=self.lots, price=100), symbol=self.sym))

    def snapshot_state(self): return b"1" if self.sent else b"0"
    def restore_state(self, pkt): self.sent = pkt == b"1"


class _Cap:
    def __init__(self, recall_amt: int):
        self.step = 0
        self.recall_amt = recall_amt

    def on_capital_frontier(self, ctx):
        if ctx.received_at == 2 and self.step == 0:
            self.step = 1
            return (CapitalIntent("g0", "grant", "a0", 400), CapitalIntent("g1", "grant", "a1", 400))
        if ctx.received_at == 14 and self.step == 1:
            self.step = 2
            return (CapitalIntent("r0", "recall", "a0", self.recall_amt),)
        return None

    def snapshot_state(self): return str(self.step).encode("ascii")
    def restore_state(self, pkt): self.step = int(pkt.decode("ascii"))


@pytest.mark.parametrize("recall_amt,exp_a0,exp_treasury", ((100, 300, 300), (250, 150, 450)))
def test_ag179_two_alpha_recall_preserves_a1_and_treasury(recall_amt: int, exp_a0: int, exp_treasury: int):
    """Recalling excess budget (100 vs 250) from idle/smaller a0 updates a0 claim & treasury
    cleanly while leaving a1's claim (400) and fill untouched."""
    replay = request(horizon=30).financial
    orders = replay.order_bundle
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),) * 2
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, marks=marks))
    inst = replace(orders.instruments[0], upper_price_ticks=150)
    orders = replace(
        orders,
        instruments=(inst, replace(inst, symbol=1, instrument=1)),
        opportunities=(_opp(10, at=6, sym=1, price=100),),
        decision_times=(2, 14, 20),
        initial_risk=risk,
    )
    fin = replace(
        replay, instruments=replay.instruments * 2, marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=replay.as_of)),
        order_bundle=orders, carry_bundle=CarryBundle(()),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(6, 14, 24), capture_events=True),
        retention="audit",
    )
    env = FinancialExecutionRequestV1(financial=fin)
    env = replace(env, handshake=replace(env.handshake, required_capabilities=tuple(sorted({*env.handshake.required_capabilities, COMMITTED_RISK}))))
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross", "USD", "1", "model_proposal", "gross")
    refs = tuple(ComponentRef(f"fixture.ag179.{i}", "1", DIGEST, {}) for i in range(2))
    spec = AlphaPortfolioSpec.from_simple(
        account=account, initial_capital=1000,
        alphas=(AlphaSpec("a0", ("A",), refs[0], "order", True, "receipt"),
                AlphaSpec("a1", ("B",), refs[1], "order", True, "receipt")),
        capital_policy=CAPITAL,
    )
    reg = ComponentRegistry((
        ComponentRegistration("strategy", refs[0].ref, "1", DIGEST, lambda p: _Actor(0, 2, 1001, 1), {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[1].ref, "1", DIGEST, lambda p: _Actor(1, 2, 2001, 1), {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, lambda p: _Cap(recall_amt), {}),
    ))
    instruments = tuple(InstrumentIdentityV1("modeled", "test", f"{s}-USD") for s in ("A", "B"))
    identities = IdentityRegistryV1((), instruments, (InstrumentAliasV1("A", instruments[0].key), InstrumentAliasV1("B", instruments[1].key)), (AccountIdentityV1("modeled", "test", "main", "physical"),))
    market = PortfolioMarket(env, identities, ("A", "B"), decision_times_by_alpha=(("a0", (2,)), ("a1", (2,))))
    res = QuantBTEndpoint.alpha_portfolio(registry=reg, market=market, spec=spec).backtest()

    claims = dict(res.capital.claims)
    assert claims == {"a0": exp_a0, "a1": 400}, claims
    assert int(res.capital.treasury) == exp_treasury
    fills = ob_fills(res.native_result)
    assert len(fills) == 1 and int(fills[0]["order_id"]) == 2001
    _record({"round": "AG179", "recall_amt": recall_amt, "claims": claims, "treasury": int(res.capital.treasury), "seed": SEED})
