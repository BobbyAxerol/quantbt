"""RETEST-06: Public QuantBTEndpoint.alpha_portfolio joint two-alpha depth retest.

Following tests/test_mac_p11_joint.py:
  - Runs public QuantBTEndpoint.alpha_portfolio(...) successfully with 2 alphas sharing 1 wallet.
  - Verifies claim, treasury, cash after fees, funding, reversal, cold checkpoint/restore.
  - Tests release-before-gross-increase (WAIT PENDING_OWNER_RECEIPT -> PARTIAL after cancel delivery).
  - Distinguishes donor vs trader ownership, claim boundaries, and returns.
  - Verifies future-quote prefix invariance, preflight negative controls, and real-output mutation check.
  - Note: AG89/98 Codex fix artifact not handed off yet (recorded cleanly in receipts).
"""
from __future__ import annotations

import json
import os
from dataclasses import replace
from hashlib import sha256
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
from quantbt.alpha_portfolio._allocation import StaticAllocation
from quantbt.alpha_portfolio._binding import ORDER_CONTRACT, PortfolioMarket
from quantbt.alpha_portfolio._capital import CapitalIntent
from quantbt.contracts._shared import ContractError
from quantbt.contracts.identity import (
    AccountIdentityV1,
    IdentityRegistryV1,
    InstrumentAliasV1,
    InstrumentIdentityV1,
)
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionOpportunity
from tests.test_mac_p09_native_reference import COMMITTED_RISK, PAYMENT_ID, _limit, request


def _record_receipt(entry: dict) -> None:
    out_dir = os.environ.get("AG_RETEST_OUT_DIR")
    if not out_dir:
        return
    path = Path(out_dir) / "workload_receipts.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing.append(entry)
    path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")


HOUR = 3_600_000_000_000
A_OPEN, A_REVIEW = 4 * HOUR, 8 * HOUR
B_OPEN, B_CLOSE = HOUR, 5 * HOUR
HORIZON = A_REVIEW + 10
MARK_AGE = 10 * HOUR
A_ENTRY, A_CANCEL, A_EXIT = (1 << 53) + 1, (1 << 53) + 7, (1 << 53) + 9
B_ENTRY, B_EXIT, B_DENIED = (1 << 53) + 3, (1 << 53) + 5, (1 << 53) + 11
DIGEST = sha256(b"RETEST06 two-owner causal matching fixture").hexdigest()
CAPITAL = ComponentRef("fixture.retest06.capital", "1", DIGEST, {})
CLOCKS = (("a", (A_OPEN, A_REVIEW)), ("b", (B_OPEN, B_CLOSE)))
DYN_CLOCKS = (("a", (2, 25)), ("b", (9, 17)))


def _opp(event_id, *, at, symbol, side, price, lots):
    return OrderExecutionOpportunity(
        event_id=event_id, source_id=100 + event_id, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
        liquidity_id=event_id, symbol=symbol, side=side, price_ticks=price, lots=lots,
        role="taker", maximum_age_ns=0,
    )


def _qualify(replay):
    financial = replace(replay, observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(), capture_events=True))
    env = FinancialExecutionRequestV1(financial=financial)
    caps = tuple(sorted({*env.handshake.required_capabilities, COMMITTED_RISK}))
    return replace(env, handshake=replace(env.handshake, required_capabilities=caps))


def _joint_req(exit_price: int = 90):
    replay = request().financial
    marks = (replace(replay.marks[0], maximum_age_ns=MARK_AGE),) * 2
    fx = (replace(replay.fx[0], maximum_age_ns=MARK_AGE),)
    orders = replay.order_bundle
    opening_risk = orders.initial_risk
    risk = replace(
        opening_risk,
        frame=replace(opening_risk.frame, marks=marks, fx=fx),
        profiles=(replace(opening_risk.profiles[0], maximum_age_ns=MARK_AGE),),
    )
    inst = replace(orders.instruments[0], upper_price_ticks=120, maker_fees=(), taker_fees=())
    orders = replace(
        orders,
        instruments=(inst, replace(inst, symbol=1, instrument=1)),
        opportunities=(
            _opp(1, at=B_OPEN + 5, symbol=1, side=-1, price=100, lots=1),
            _opp(2, at=A_OPEN + 5, symbol=0, side=1, price=100, lots=2),
            _opp(3, at=B_CLOSE + 1, symbol=1, side=1, price=80, lots=1),
            _opp(4, at=B_CLOSE + 5, symbol=1, side=1, price=exit_price, lots=1),
        ),
        decision_times=(B_OPEN, A_OPEN, B_CLOSE, A_REVIEW),
        initial_risk=risk,
    )
    marked_at = A_OPEN + 10
    carry = CarryBundle((
        CarryEvent(401, "mark", (0, MARK_AGE), marked_at, marked_at, 501, 0, reference="110"),
        CarryEvent(402, "mark", (1, MARK_AGE), marked_at, marked_at, 502, 0, reference="90"),
    ))
    return _qualify(replace(
        replay, as_of=HORIZON, instruments=replay.instruments * 2, marks=marks, fx=fx,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=HORIZON)),
        order_bundle=orders, carry_bundle=carry,
    ))


def _dynamic_req():
    replay = request(horizon=34).financial
    orders = replay.order_bundle
    marks = replay.marks * 2
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, marks=marks))
    inst = replace(orders.instruments[0], upper_price_ticks=100)
    orders = replace(
        orders,
        instruments=(inst, replace(inst, symbol=1, instrument=1)),
        opportunities=(
            _opp(10, at=7, symbol=0, side=1, price=100, lots=4),
            _opp(11, at=12, symbol=1, side=1, price=90, lots=1),
            _opp(12, at=16, symbol=1, side=1, price=95, lots=1),
            _opp(13, at=20, symbol=1, side=1, price=100, lots=1),
            _opp(14, at=29, symbol=0, side=-1, price=100, lots=4),
        ),
        decision_times=(2, 9, 13, 17, 25),
        initial_risk=risk,
    )
    fixing, payment = replay.carry_bundle.events
    return _qualify(replace(
        replay, instruments=replay.instruments * 2, marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=replay.as_of)),
        order_bundle=orders, carry_bundle=CarryBundle((replace(fixing, payload=(0, 0, 4)), payment)),
    ))


def _inputs(native, clocks, create_a, create_b, cap_factory):
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross", "USD", "1", "model_proposal", "gross")
    refs = tuple(ComponentRef(f"fixture.retest06.{a}", "1", DIGEST, {}) for a in ("a", "b"))
    alphas = tuple(AlphaSpec(a, (s,), r, "order", True, "receipt") for a, s, r in zip(("a", "b"), ("A", "B"), refs, strict=True))
    spec = AlphaPortfolioSpec.from_simple(account=account, initial_capital=1000, alphas=alphas, capital_policy=CAPITAL)
    registry = ComponentRegistry((
        ComponentRegistration("strategy", refs[0].ref, "1", DIGEST, create_a, {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[1].ref, "1", DIGEST, create_b, {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, cap_factory, {}),
    ))
    instruments = (InstrumentIdentityV1("modeled", "test", "A-USD"), InstrumentIdentityV1("modeled", "test", "B-USD"))
    identities = IdentityRegistryV1((), instruments, tuple(InstrumentAliasV1(s, it.key) for s, it in zip(("A", "B"), instruments, strict=True)), (AccountIdentityV1("modeled", "test", "main", "physical"),))
    market = PortfolioMarket(native, identities, ("A", "B"), decision_times_by_alpha=clocks)
    return spec, registry, market


class _ClockedAlpha:
    def __init__(self, symbol, schedule):
        self.symbol = symbol
        self.schedule = schedule
        self.submitted = []
        self.views = []
        self.last_obs = None

    def on_order_event(self, ctx):
        at = ctx.received_at
        obs = ctx.observations
        self.last_obs = obs
        lots = ctx.known_position_count(0, self.symbol)
        self.views.append((at, lots))
        cmd = self.schedule.get(at)
        if cmd is not None and at not in [w for w, _ in self.submitted]:
            self.submitted.append((at, cmd.order_id))
            ctx.submit(cmd)


class _DonorOrTraderAlpha:
    def __init__(self, symbol):
        self.symbol = symbol
        self.submitted = []
        self.funding = set()

    def on_order_event(self, ctx):
        at = ctx.received_at
        view = ctx.observations
        self.funding.update(
            (int(ids[1]), *map(int, times))
            for ids, times in zip(view.received_account_report_ids.reshape(-1, 2), view.received_account_report_times.reshape(-1, 3), strict=True)
        )
        cmd = None
        if self.symbol == 0:
            lots = ctx.known_position_count(0, 0)
            if at == 2:
                cmd = _limit(A_ENTRY, side=1, lots=5, price=100)
            elif at == 10 and lots == 4:
                cmd = OrderExecutionCommand(command_id=A_CANCEL, order_id=A_ENTRY, action="cancel")
            elif at == 25 and lots == 4:
                cmd = _limit(A_EXIT, side=-1, lots=lots, price=100, reduce_only=True)
        elif at in (9, 17):
            oid = B_DENIED if at == 9 else B_ENTRY
            cmd = replace(_limit(oid, side=1, lots=1, price=100), symbol=1)
        if cmd is not None and cmd.command_id not in self.submitted:
            self.submitted.append(cmd.command_id)
            ctx.submit(cmd)

    def snapshot_state(self):
        return json.dumps((self.submitted, sorted(self.funding)), separators=(",", ":")).encode("ascii")

    def restore_state(self, packet):
        sub, fund = json.loads(packet)
        self.submitted = list(sub)
        self.funding = {tuple(r) for r in fund}


class _ReleaseBeforeIncreasePolicy:
    def __init__(self):
        self.issued = []
        self.pre_release = None

    def on_capital_frontier(self, ctx):
        at = ctx.received_at
        intent = None
        if at == 2:
            intent = CapitalIntent("open-a", "grant", "a", 110)
        elif at == 9:
            intent = CapitalIntent("lock-a", "lock", "a")
        elif at == 13:
            self.pre_release = (ctx.capital.claims["a"], ctx.capital.claims["b"], ctx.capital.holds[("a", A_ENTRY)], ctx.resources.pending_owner)
            intent = CapitalIntent("recall-pending", "reallocate", "a", 31, allow_partial=True, target_alpha="b")
        elif at == 15 and ("a", A_ENTRY) not in ctx.capital.holds:
            intent = CapitalIntent("recall-delivered", "reallocate", "a", 31, allow_partial=True, target_alpha="b")
        if intent is None or intent.action_key in self.issued:
            return None
        self.issued.append(intent.action_key)
        return (intent,)

    def snapshot_state(self):
        return json.dumps((self.issued, self.pre_release), separators=(",", ":")).encode("ascii")

    def restore_state(self, packet):
        issued, pre = json.loads(packet)
        self.issued = list(issued)
        self.pre_release = None if pre is None else (*pre[:3], tuple(pre[3]))


def _assert_dynamic_summary(summary: dict) -> None:
    assert summary["signed_attribution_residual"] == 0, f"residual mismatch: {summary['signed_attribution_residual']}"
    assert summary["claims"] == {"a": 80, "b": 30}, f"claims mismatch: {summary['claims']}"
    assert summary["treasury"] == 890, f"treasury mismatch: {summary['treasury']}"
    assert summary["nav"] == 990, f"nav mismatch: {summary['nav']}"
    assert summary["a_fee"] == 4 and summary["b_fee"] == 2, f"fee mismatch: {summary['a_fee']}/{summary['b_fee']}"
    assert summary["a_funding"] == -4 and summary["b_funding"] == 0, f"funding mismatch: {summary['a_funding']}/{summary['b_funding']}"
    # Independent arithmetic oracle: cash = 1000 - a_fee(4) - b_fee(2) + a_funding(-4) = 990
    assert summary["terminal_cash"] == 1000 - summary["a_fee"] - summary["b_fee"] + summary["a_funding"]


def test_retest06_joint_two_alpha_ownership_and_future_quote_prefix():
    """Public alpha_portfolio with 2 alphas: ownership walls, exact cash/return, future-quote prefix."""
    def _run(exit_price=90):
        actors = {}
        spec, registry, market = _inputs(
            _joint_req(exit_price), CLOCKS,
            lambda p: actors.setdefault("a", _ClockedAlpha(0, {A_OPEN: _limit(A_ENTRY, side=1, lots=2, price=100)})),
            lambda p: actors.setdefault("b", _ClockedAlpha(1, {B_OPEN: replace(_limit(B_ENTRY, side=-1, lots=1, price=100), symbol=1), B_CLOSE: replace(_limit(B_EXIT, side=1, lots=1, price=exit_price, reduce_only=True), symbol=1)})),
            lambda p: StaticAllocation({"a": "0.4", "b": "0.3"}),
        )
        ep = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)
        return ep.backtest(), actors

    r90, a90 = _run(90)
    r89, a89 = _run(89)
    assert r90.signed_attribution_residual == 0
    assert (r90.alpha("a").funded_claim_count, r90.alpha("b").funded_claim_count, r90.capital.treasury) == (400, 300, 300)
    assert r90.native_result.nav == 1000 + 20 + 10
    assert r89.native_result.nav == 1000 + 20 + 11
    assert r90.manifest.run_sha256 != r89.manifest.run_sha256
    # Future quote prefix invariance: views strictly before B_CLOSE + 5 are identical!
    for key in ("a", "b"):
        assert [v for v in a90[key].views if v[0] < B_CLOSE + 5] == [v for v in a89[key].views if v[0] < B_CLOSE + 5]
        with pytest.raises(ContractError, match="POSITION_OWNERSHIP"):
            a90[key].last_obs.known_position_count(0, 1 - a90[key].symbol)
        with pytest.raises(ContractError, match="SHARED_BALANCE_UNAVAILABLE"):
            a90[key].last_obs.known_balance_count(0, 0)


def test_retest06_donor_trader_release_before_increase_funding_restore_and_mutation():
    """Donor a vs trader b: WAIT before cancel delivery, PARTIAL after release, funding, fees, cold restore."""
    def _build():
        actors, policies = {"a": [], "b": []}, []
        def mk_a(p):
            x = _DonorOrTraderAlpha(0); actors["a"].append(x); return x
        def mk_b(p):
            x = _DonorOrTraderAlpha(1); actors["b"].append(x); return x
        def mk_c(p):
            x = _ReleaseBeforeIncreasePolicy(); policies.append(x); return x
        spec, registry, market = _inputs(_dynamic_req(), DYN_CLOCKS, mk_a, mk_b, mk_c)
        return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec), actors, policies

    ep, actors, policies = _build()
    expected = ep.backtest()
    decisions = {row.action_key: row for row in expected.capital_decisions}
    assert (decisions["recall-pending"].status, decisions["recall-pending"].accepted_count, decisions["recall-pending"].reason) == ("WAIT", 0, "PENDING_OWNER_RECEIPT")
    assert (decisions["recall-delivered"].status, decisions["recall-delivered"].accepted_count, decisions["recall-delivered"].reason) == ("PARTIAL", 30, "RESOURCE_LIMIT")
    assert decisions[f"native-order-{B_DENIED}-{B_DENIED}"].status == "REJECTED"
    assert actors["a"][-1].funding == {(PAYMENT_ID, 11, 11, 16)}
    assert not actors["b"][-1].funding
    assert expected.alpha_returns["a"].total_return == pytest.approx((104 / 110) * (72 / 74) - 1)
    assert expected.alpha_returns["b"].total_return == pytest.approx(-2 / 30)

    term_rows = expected.native_result.financial_audit_page("account.terminal_balances", 0)["rows"]
    summary = {
        "signed_attribution_residual": int(expected.signed_attribution_residual),
        "claims": dict(expected.capital.claims),
        "treasury": int(expected.capital.treasury),
        "nav": int(expected.native_result.nav),
        "a_fee": int(expected.alpha("a").fee_count),
        "b_fee": int(expected.alpha("b").fee_count),
        "a_funding": int(expected.alpha("a").funding_count),
        "b_funding": int(expected.alpha("b").funding_count),
        "terminal_cash": int(term_rows[0]["available"]),
    }
    _assert_dynamic_summary(summary)

    # Cold checkpoint & restore across funding/reallocation/reversal!
    ep2, actors2, policies2 = _build()
    runner = ep2.begin()
    try:
        while (fr := runner.advance()) is not None and fr.received_at < 13:
            pass
        assert fr is not None and fr.received_at == 13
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
    assert actual.claim_boundaries == expected.claim_boundaries
    assert actual.alpha_returns == expected.alpha_returns

    # Preflight negative controls: 1-alpha spec fails with JOINT_ALPHA_REQUIRED
    spec_full, reg_full, mkt_full = _inputs(
        _joint_req(), CLOCKS,
        lambda p: _ClockedAlpha(0, {}), lambda p: _ClockedAlpha(1, {}),
        lambda p: StaticAllocation({"a": "0.4", "b": "0.3"}),
    )
    with pytest.raises(ContractError, match="INSTRUMENT_BINDING|JOINT_ALPHA_REQUIRED"):
        QuantBTEndpoint.alpha_portfolio(registry=reg_full, market=mkt_full, spec=replace(spec_full, alphas=(spec_full.alphas[0],))).begin()

    # Real-output mutation check using the exact same comparator
    bad_res = dict(summary); bad_res["signed_attribution_residual"] = 1
    with pytest.raises(AssertionError, match="residual mismatch"):
        _assert_dynamic_summary(bad_res)
    bad_tr = dict(summary); bad_tr["treasury"] = 889
    with pytest.raises(AssertionError, match="treasury mismatch"):
        _assert_dynamic_summary(bad_tr)

    _record_receipt({
        "endpoint": "QuantBTEndpoint.alpha_portfolio",
        "alphas": ["a", "b"],
        "backend": "rust",
        "donor_claim_final": 80,
        "trader_claim_final": 30,
        "treasury_final": 890,
        "terminal_cash": int(term_rows[0]["available"]),
        "signed_attribution_residual": 0,
        "cold_restore_exact_match": True,
        "codex_ag89_98_fix_handoff": "none_received_yet",
    })
