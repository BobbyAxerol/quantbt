"""AG127 independent audit: Public QuantBTEndpoint.alpha_portfolio with THREE distinct
alphas sharing ONE physical account — 1-minor treasury shortfall on two concurrent requests,
3rd alpha release, exact receipt/fee/root-residual reconciliation, label permutation keeping
declared priority, and cold checkpoint/restore.

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261127.

NOTE: Explicitly exercises public QuantBTEndpoint.alpha_portfolio(...) — distinct from
AG116's bare CapitalController test!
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
from quantbt.contracts.identity import (
    AccountIdentityV1,
    IdentityRegistryV1,
    InstrumentAliasV1,
    InstrumentIdentityV1,
)
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionOpportunity
from tests.test_mac_p09_native_reference import COMMITTED_RISK, _limit, request

SEED = 20261127
DIGEST = sha256(b"AG127 three-alpha shared public endpoint fixture").hexdigest()
CAPITAL = ComponentRef("fixture.ag127.capital", "1", DIGEST, {})


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _opp(event_id, *, at, symbol, side, price, lots):
    return OrderExecutionOpportunity(
        event_id=event_id, source_id=100 + event_id, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
        liquidity_id=event_id, symbol=symbol, side=side, price_ticks=price, lots=lots,
        role="taker", maximum_age_ns=0,
    )


def _three_alpha_native_req():
    replay = request(horizon=34).financial
    orders = replay.order_bundle
    marks = replay.marks * 3
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, marks=marks))
    inst = replace(orders.instruments[0], upper_price_ticks=120)
    orders = replace(
        orders,
        instruments=(inst, replace(inst, symbol=1, instrument=1), replace(inst, symbol=2, instrument=2)),
        opportunities=(
            _opp(10, at=6, symbol=0, side=1, price=100, lots=1),
            _opp(11, at=12, symbol=1, side=1, price=100, lots=1),
            _opp(12, at=16, symbol=2, side=1, price=100, lots=1),
            _opp(13, at=24, symbol=0, side=-1, price=100, lots=1),
        ),
        decision_times=(2, 8, 14, 20),
        initial_risk=risk,
    )
    financial = replace(
        replay,
        instruments=replay.instruments * 3,
        marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=replay.as_of)),
        order_bundle=orders,
        carry_bundle=CarryBundle(()),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(), capture_events=True),
    )
    env = FinancialExecutionRequestV1(financial=financial)
    caps = tuple(sorted({*env.handshake.required_capabilities, COMMITTED_RISK}))
    return replace(env, handshake=replace(env.handshake, required_capabilities=caps))


class _SimpleTradeAlpha:
    def __init__(self, symbol: int, buy_at: int, oid: int, sell_at: int | None = None, exit_oid: int | None = None):
        self.symbol = symbol
        self.buy_at = buy_at
        self.oid = oid
        self.sell_at = sell_at
        self.exit_oid = exit_oid
        self.submitted: list[int] = []

    def on_order_event(self, ctx):
        at = ctx.received_at
        cmd = None
        if at == self.buy_at and self.oid not in self.submitted:
            cmd = replace(_limit(self.oid, side=1, lots=1, price=100), symbol=self.symbol)
        elif self.sell_at is not None and at == self.sell_at and self.exit_oid not in self.submitted:
            lots = ctx.known_position_count(0, self.symbol)
            if lots > 0:
                cmd = replace(_limit(self.exit_oid, side=-1, lots=lots, price=100, reduce_only=True), symbol=self.symbol)
        if cmd is not None:
            self.submitted.append(cmd.command_id)
            ctx.submit(cmd)

    def snapshot_state(self):
        return json.dumps(self.submitted, separators=(",", ":")).encode("ascii")

    def restore_state(self, packet):
        self.submitted = list(json.loads(packet))


class _ThreeAlphaShortfallPolicy:
    """Grants 500 to alpha_0, then at t=8 alpha_1 & alpha_2 request 251 each (sum=502 vs 500 treasury ->
    short by 1 minor after partial grant of 249 to alpha_2!). At t=20 alpha_0 releases 200 to treasury."""
    def __init__(self, names: tuple[str, str, str]):
        self.names = names
        self.issued: list[str] = []

    def on_capital_frontier(self, ctx):
        n0, n1, n2 = self.names
        at = ctx.received_at
        intents = ()
        if at == 2 and "g0" not in self.issued:
            intents = (CapitalIntent("g0", "grant", n0, 500),)
            self.issued.append("g0")
        elif at == 8 and "g1" not in self.issued:
            # Remaining treasury is 500; n1 asks 251 (granted 251 -> left 249);
            # n2 asks 250 (1 minor SHORT of 250 -> partial grant 249, treasury=0!)
            intents = (
                CapitalIntent("g1", "grant", n1, 251, allow_partial=True),
                CapitalIntent("g2", "grant", n2, 250, allow_partial=True),
            )
            self.issued.extend(["g1", "g2"])
        elif at == 20 and "r0" not in self.issued:
            intents = (CapitalIntent("r0", "recall", n0, 200, allow_partial=True),)
            self.issued.append("r0")
        return intents or None

    def snapshot_state(self):
        return json.dumps(self.issued, separators=(",", ":")).encode("ascii")

    def restore_state(self, packet):
        self.issued = list(json.loads(packet))


def _build_ep(names: tuple[str, str, str]):
    n0, n1, n2 = names
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross", "USD", "1", "model_proposal", "gross")
    refs = tuple(ComponentRef(f"fixture.ag127.{i}", "1", DIGEST, {}) for i in range(3))
    alphas = (
        AlphaSpec(n0, ("A",), refs[0], "order", True, "receipt"),
        AlphaSpec(n1, ("B",), refs[1], "order", True, "receipt"),
        AlphaSpec(n2, ("C",), refs[2], "order", True, "receipt"),
    )
    spec = AlphaPortfolioSpec.from_simple(account=account, initial_capital=1000, alphas=alphas, capital_policy=CAPITAL)
    registry = ComponentRegistry((
        ComponentRegistration("strategy", refs[0].ref, "1", DIGEST, lambda p: _SimpleTradeAlpha(0, 2, 1001, 20, 1004), {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[1].ref, "1", DIGEST, lambda p: _SimpleTradeAlpha(1, 8, 1002), {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[2].ref, "1", DIGEST, lambda p: _SimpleTradeAlpha(2, 14, 1003), {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, lambda p: _ThreeAlphaShortfallPolicy(names), {}),
    ))
    instruments = tuple(InstrumentIdentityV1("modeled", "test", f"{s}-USD") for s in ("A", "B", "C"))
    identities = IdentityRegistryV1(
        (), instruments,
        tuple(InstrumentAliasV1(s, it.key) for s, it in zip(("A", "B", "C"), instruments, strict=True)),
        (AccountIdentityV1("modeled", "test", "main", "physical"),),
    )
    clocks = ((n0, (2, 20)), (n1, (8,)), (n2, (14,)))
    market = PortfolioMarket(_three_alpha_native_req(), identities, ("A", "B", "C"), decision_times_by_alpha=clocks)
    return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)


def _assert_three_alpha_reconciled(result, names: tuple[str, str, str]) -> None:
    n0, n1, n2 = names
    claims = dict(result.capital.claims)
    # n0: 500 - 200 released = 300; n1: 251; n2: 249 (1 minor short of 250!); treasury = 200
    assert claims == {n0: 300, n1: 251, n2: 249}, f"claims mismatch: {claims}"
    assert int(result.capital.treasury) == 200, f"treasury mismatch: {result.capital.treasury}"
    assert int(result.capital.treasury) + sum(claims.values()) == 1000, "capital conservation violated!"
    assert result.native_result is not None
    assert float(result.nav) == pytest.approx(992.0, abs=1e-9), f"NAV mismatch: {result.nav}"
    assert float(result.signed_attribution_residual) == pytest.approx(0.0, abs=1e-9), (
        f"root residual mismatch: {result.signed_attribution_residual}"
    )


def test_ag127_h1_h2_public_three_alpha_1minor_shortfall_and_rename():
    """H1/H2: Public QuantBTEndpoint.alpha_portfolio with 3 alphas, 1-minor shortfall, release & ID-priority ordering.
    Note: spec.py:279 canonically sorts alphas by alpha.id and _capital.py:284 orders batch intents by that priority."""
    names_a = ("a0", "a1", "a2")
    names_ord = ("a0_zeta", "a1_mu", "a2_omega")  # same canonical alpha.id order
    names_flip = ("z_first", "m_second", "b_third")  # reverses b_third < m_second
    ra = _build_ep(names_a).backtest()
    r_ord = _build_ep(names_ord).backtest()
    r_flip = _build_ep(names_flip).backtest()
    _assert_three_alpha_reconciled(ra, names_a)
    _assert_three_alpha_reconciled(r_ord, names_ord)
    assert [ra.capital.claims[k] for k in names_a] == [r_ord.capital.claims[k] for k in names_ord]

    # Non-monotonic rename flips b_third ahead of m_second under spec.py:279 + _capital.py:284
    assert dict(r_flip.capital.claims) == {"z_first": 300, "m_second": 250, "b_third": 250}
    assert int(r_flip.capital.treasury) == 200
    assert float(r_flip.signed_attribution_residual) == pytest.approx(0.0, abs=1e-9)

    # Real-output mutation check
    with pytest.raises(AssertionError, match="claims mismatch"):
        _assert_three_alpha_reconciled(replace(ra, capital=replace(ra.capital, claims={**ra.capital.claims, "a2": 250})), names_a)
    _record({
        "round": "AG127", "case": "public_3alpha_1minor_shortfall_rename",
        "claims_a": dict(ra.capital.claims), "claims_flip": dict(r_flip.capital.claims),
        "treasury": int(ra.capital.treasury), "nav": float(ra.nav),
    })


def test_ag127_h3_public_three_alpha_cold_checkpoint_restore():
    """H3: Cold checkpoint/restore mid-session on public 3-alpha endpoint matches warm run bit-for-bit."""
    names = ("a0", "a1", "a2")
    warm = _build_ep(names).backtest()
    ep = _build_ep(names)
    runner = ep.begin()
    try:
        while (fr := runner.advance()) is not None and fr.received_at < 14:
            pass
        assert fr is not None
        ckpt = runner.checkpoint()
    finally:
        runner.close()
    restored = ep.begin(checkpoint=ckpt)
    try:
        while restored.advance() is not None:
            pass
        cold = restored.finish()
    finally:
        restored.close()
    assert cold.manifest == warm.manifest
    assert cold.capital_decisions == warm.capital_decisions
    assert cold.capital.claims == warm.capital.claims
    _record({"round": "AG127", "case": "public_3alpha_cold_restore", "matched_manifest": True})
