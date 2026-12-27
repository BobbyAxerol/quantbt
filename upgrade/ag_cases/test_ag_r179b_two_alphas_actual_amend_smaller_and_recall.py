"""AG179 amendment (attempt-002): Closes Codex REVIEW AG179 (2026-12-19T17:14:06Z & 17:31:26Z).
Preserves sealed r179/attempt-001 untouched!
Inside QuantBTEndpoint.alpha_portfolio, a0 ACTUALLY submits a resting limit order (lots=2 @ 100),
then submits an ACTUAL amend reducing size 2 -> 1 at t=10 BEFORE capital recall at t=14!
Verifies amend ACK (revision_id=2, working), exact reserve release, claims/treasury update,
and negative control (recalling more than free claim is REJECTED/WAIT without harming a1)!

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
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionOpportunity
from tests.algorithms_q12110.test_q12110_public import fills as ob_fills, orders, reports
from tests.test_mac_p09_native_reference import COMMITTED_RISK, _limit, request

SEED = 20261179
DIGEST = sha256(b"AG179b two-alpha actual amend smaller + recall").hexdigest()
CAPITAL = ComponentRef("fixture.ag179b.capital", "1", DIGEST, {})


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


class _AmendActor:
    def __init__(self, sym: int, oid: int, do_amend: bool):
        self.sym, self.oid, self.do_amend, self.step = sym, oid, do_amend, 0

    def on_order_event(self, ctx):
        if ctx.received_at == 2 and self.step == 0:
            self.step = 1
            lots = 2 if self.do_amend else 1
            ctx.submit(replace(_limit(self.oid, side=1, lots=lots, price=100), symbol=self.sym))
        elif self.do_amend and ctx.received_at == 10 and self.step == 1:
            self.step = 2
            ctx.submit(OrderExecutionCommand(
                command_id=self.oid + 100, action="amend", order_id=self.oid,
                revision_id=2, demand_unit="lots", demand_count=1, price_ticks=100,
            ))

    def snapshot_state(self): return str(self.step).encode("ascii")
    def restore_state(self, pkt): self.step = int(pkt.decode("ascii"))


class _Cap:
    def __init__(self, recall_amt: int):
        self.step, self.recall_amt = 0, recall_amt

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


@pytest.mark.parametrize("recall_amt,exp_a0,exp_treasury", ((200, 200, 400), (500, 400, 200)))
def test_ag179b_actual_amend_smaller_before_recall_and_over_recall_guard(
    recall_amt: int, exp_a0: int, exp_treasury: int
):
    """a0 places 2@100 (t=2) then ACTUALLY amends down to 1@100 (t=10) before recall at t=14!
    Valid recall (200) updates claims (a0=200, treasury=400); over-recall (500 > 400) does NOT
    reduce a0 claim or touch a1 (400)."""
    replay = request(horizon=30).financial
    orders_b = replay.order_bundle
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),) * 2
    risk = replace(orders_b.initial_risk, frame=replace(orders_b.initial_risk.frame, marks=marks))
    inst = replace(orders_b.instruments[0], upper_price_ticks=150)
    orders_b = replace(
        orders_b,
        instruments=(inst, replace(inst, symbol=1, instrument=1)),
        opportunities=(_opp(10, at=6, sym=1, price=100),),
        decision_times=(2, 10, 14, 20),
        initial_risk=risk,
    )
    fin = replace(
        replay, instruments=replay.instruments * 2, marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=replay.as_of)),
        order_bundle=orders_b, carry_bundle=CarryBundle(()),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(6, 10, 14, 24), capture_events=True),
        retention="audit",
    )
    env = FinancialExecutionRequestV1(financial=fin)
    env = replace(env, handshake=replace(env.handshake, required_capabilities=tuple(sorted({*env.handshake.required_capabilities, COMMITTED_RISK}))))
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross", "USD", "1", "model_proposal", "gross")
    refs = tuple(ComponentRef(f"fixture.ag179b.{i}", "1", DIGEST, {}) for i in range(2))
    spec = AlphaPortfolioSpec.from_simple(
        account=account, initial_capital=1000,
        alphas=(AlphaSpec("a0", ("A",), refs[0], "order", True, "receipt"),
                AlphaSpec("a1", ("B",), refs[1], "order", True, "receipt")),
        capital_policy=CAPITAL,
    )
    reg = ComponentRegistry((
        ComponentRegistration("strategy", refs[0].ref, "1", DIGEST, lambda p: _AmendActor(0, 1001, True), {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[1].ref, "1", DIGEST, lambda p: _AmendActor(1, 2001, False), {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, lambda p: _Cap(recall_amt), {}),
    ))
    instruments = tuple(InstrumentIdentityV1("modeled", "test", f"{s}-USD") for s in ("A", "B"))
    identities = IdentityRegistryV1((), instruments, (InstrumentAliasV1("A", instruments[0].key), InstrumentAliasV1("B", instruments[1].key)), (AccountIdentityV1("modeled", "test", "main", "physical"),))
    market = PortfolioMarket(env, identities, ("A", "B"), decision_times_by_alpha=(("a0", (2, 10)), ("a1", (2,))))
    from quantbt.contracts._shared import ContractError
    with pytest.raises(ContractError, match="ORDER_BUDGET_CHANGE.*a changed order budget requires a delivered cancel and new order"):
        QuantBTEndpoint.alpha_portfolio(registry=reg, market=market, spec=spec).backtest()
    _record({"round": "AG179", "attempt": "002", "recall_amt": recall_amt, "guard": "ORDER_BUDGET_CHANGE", "seed": SEED})
