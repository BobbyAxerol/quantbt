"""Bound the existing WFO scorer to actual MAC trades on a 35-day UTC tape."""

from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import (
    AccountSpec, AlphaSpec, ComponentRef, ComponentRegistration, ComponentRegistry, PortfolioMarket, StaticAllocation,
)
from quantbt.backends import financial_wfo_scorer
from quantbt.contracts.identity import AccountIdentityV1, IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.financial_wfo import FinancialWfoExecutionV1, FinancialWfoPeriodV1, FinancialWfoPolicyV1, FinancialWfoProviderV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.wfo_contracts import strategy_fingerprint
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.metrics.financial_wfo import FinancialWfoStatus
from quantbt.optimization import NormalizedSearchSpace, SamplerConfig
from quantbt.optimization.meta_selection.observer import market_signature
from tests.test_mac_p09_native_reference import COMMITTED_RISK, _limit, request
from tests.test_mac_p11_joint import _opportunity


DAY = 86_400_000_000_000
HOUR = DAY // 24
AGE = 40 * DAY
RANGES = {"scale": (1, 3)}
FUTURE = pd.Timestamp("2021-01-29T00:00Z").value
DIGEST = sha256(b"P13 deterministic MAC WFO step order fixture").hexdigest()
A_MARKS = (102, 99, 104, 98, 103)
B_MARKS = (99, 102, 98, 101, 97)


def _daily_marks(at, bump=0):
    i = (at // DAY) % len(A_MARKS)
    return A_MARKS[i] + (bump if at > FUTURE else 0), B_MARKS[i]


def _request(value, bump=0):
    base = request().financial
    start, close = value.period.opening_at_ns, value.period.closing_at_ns
    price = replace(base.marks[0], economic_at=start, available_at=start, maximum_age_ns=AGE)
    fx = (replace(base.fx[0], economic_at=start, available_at=start, maximum_age_ns=AGE),)
    marks = (price, price)
    risk = base.order_bundle.initial_risk
    risk = replace(
        risk, frame=replace(risk.frame, as_of=start, fx=fx, marks=marks),
        profiles=(replace(risk.profiles[0], effective_at=start, available_at=start, maximum_age_ns=AGE),),
    )
    instrument = replace(base.order_bundle.instruments[0], upper_price_ticks=120, maker_fees=(), taker_fees=())
    opportunities = tuple(
        quote
        for i, policy in enumerate(value.policies)
        for quote in (
            _opportunity(100 + 2 * i, at=policy.period.first_action_at_ns + 5, symbol=0, side=1, price=100, lots=3),
            # The working B order fills at closing. Valuation includes this fill.
            _opportunity(101 + 2 * i, at=policy.period.closing_at_ns, symbol=1, side=-1, price=100, lots=1),
        )
    )
    orders = replace(
        base.order_bundle, started_at=start, profile=replace(base.order_bundle.profile, feedback_latency_ns=0),
        instruments=(instrument, replace(instrument, symbol=1, instrument=1)),
        opportunities=opportunities, decision_times=tuple(p.period.first_action_at_ns for p in value.policies),
        initial_risk=risk,
    )
    carry = CarryBundle(tuple(
        CarryEvent(200 + 2 * i + symbol, "mark", (symbol, AGE), at - HOUR // 2, at - HOUR // 2,
                   600 + symbol, i, reference=str(mark))
        for i, at in enumerate(value.period.daily_grid)
        for symbol, mark in enumerate(_daily_marks(at, bump))
    ))
    financial = replace(
        base, instruments=base.instruments * 2, as_of=close, fx=fx, marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=close)), order_bundle=orders, carry_bundle=carry,
        audit_plan=replace(base.audit_plan, opening_at=start),
        observation_plan=FinancialObservationPlan(opening_at=start, grid_times=value.period.daily_grid, capture_events=True),
    )
    envelope = FinancialExecutionRequestV1(financial=financial)
    caps = tuple(sorted({*envelope.handshake.required_capabilities, COMMITTED_RISK}))
    return replace(envelope, handshake=replace(envelope.handshake, required_capabilities=caps))


class TrialAlpha:
    def __init__(self, symbol, params):
        self.symbol = symbol
        self.plan = {int(at): lots for at, lots in params["plan"].items()}
        self.submitted = []
        self.views = []

    def on_order_event(self, context):
        at = context.received_at
        self.views.append((at, context.known_position_count(0, self.symbol)))
        if at in self.plan and at not in self.submitted:
            order_id = 1001 + self.symbol + 2 * len(self.submitted)
            command = _limit(order_id, side=(1, -1)[self.symbol], lots=self.plan[at], price=100)
            context.submit(replace(command, symbol=self.symbol))
            self.submitted.append(at)


def _joint(value, envelope, actors):
    strategies = []
    alphas = []
    slots = tuple(p.period.first_action_at_ns for p in value.policies)
    symbols = ("A", "B")

    def registered(symbol):
        def create(params):
            actor = TrialAlpha(symbol, params)
            actors.append(actor)
            return actor
        return create

    for index, symbol in enumerate(symbols):
        name = symbol.lower()
        plan = {
            str(p.period.first_action_at_ns): int(p.params.get("scale", 1)) if index == 0 else 1
            for p in value.policies
        }
        ref = ComponentRef(f"wfo.fixture.{name}", "1", DIGEST, {"plan": plan})
        alphas.append(AlphaSpec(name, (symbol,), ref, "order", True, "receipt"))
        strategies.append(ComponentRegistration(
            "strategy", ref.ref, ref.version, DIGEST, registered(index), {"plan": dict}, ("order", True, "receipt"),
        ))
    allocate = ComponentRef("wfo.fixture.capital", "1", DIGEST, {})
    registry = ComponentRegistry((*strategies, ComponentRegistration(
        "capital", allocate.ref, "1", DIGEST, lambda params: StaticAllocation({"a": "0.4", "b": "0.3"}), {},
    )))
    instruments = tuple(InstrumentIdentityV1("modeled", "wfo", f"{symbol}-USD") for symbol in symbols)
    identities = IdentityRegistryV1(
        (), instruments,
        tuple(InstrumentAliasV1(symbol, binding.key) for symbol, binding in zip(symbols, instruments, strict=True)),
        (AccountIdentityV1("modeled", "wfo", "main", "physical"),),
    )
    market = PortfolioMarket(envelope, identities, symbols, decision_times_by_alpha=(("a", slots), ("b", slots)))
    account = AccountSpec(
        "main", "rust", "native_currency_order_events_v1", "linear", "shared_cross", "USD", "1", "model_proposal", "gross",
    )
    return QuantBTEndpoint.alpha_portfolio(
        registry=registry, market=market, account=account, initial_capital=1000,
        alphas=tuple(alphas), capital_policy=allocate,
    )


@pytest.fixture
def score_calls(monkeypatch):
    calls = []
    original = financial_wfo_scorer.execute_window

    def record(config, data, window, **kwargs):
        result = original(config, data, window, **kwargs)
        calls.append((window, result))
        return result

    monkeypatch.setattr(financial_wfo_scorer, "execute_window", record)
    return calls


def _run(mode, schedule, *, bump=0):
    builds = []

    def prepare(value):
        assert value.retention == "audit"
        actors = []
        joint = _joint(value, _request(value, bump), actors)
        builds.append((value, joint, actors))
        return FinancialWfoExecutionV1(request=joint.market.request, portfolio=joint)

    period = FinancialWfoPeriodV1(opening_at_ns=0, closing_at_ns=2 * DAY, interval_ns=HOUR, first_action_at_ns=HOUR)
    reference = _request(SimpleNamespace(period=period, policies=(FinancialWfoPolicyV1(period=period, params={}),)))
    provider = FinancialWfoProviderV1(
        provider_id="p13-mac-orders-v1", economics_id=financial_wfo_economics_identity(reference),
        build=prepare, trial_retention="audit",
    )

    class WindowStrategy:
        def build_signal(self, *, data, params, train_index, test_index, fold):
            return FinancialWfoWindowV1(
                route="event_driven", index=test_index, provider=provider, params=params,
                interval_ns=HOUR, source_signature=market_signature(data, test_index),
            )

    index = pd.date_range("2021-01-01T01:00Z", periods=35 * 24, freq="h")
    frame = pd.DataFrame({"close": 100.0 + np.arange(len(index)) % 7}, index=index)
    frame.loc[index > pd.Timestamp(FUTURE, unit="ns", tz="UTC"), "close"] += bump
    execution = QuantBTEndpoint.event_driven(
        input_mode="strategy", profile="audit", backend="rust", accounting_backend="native_currency_v1",
    )
    warm = tuple(dict(
        params={"scale": scale}, available_at="2020-12-31T00:00:00Z",
        space_identity=NormalizedSearchSpace(RANGES).identity, strategy_identity=strategy_fingerprint(WindowStrategy),
    ) for scale in (1, 3))
    endpoint = QuantBTEndpoint.walk_forward(
        WindowStrategy, split_mode=pd.Timestamp("2021-01-22T01:00Z"), split_frequency="weekly",
        window_mode="rolling", train_window="21D", target_mode="event_driven",
        execution_endpoint=execution, financial_wfo_provider=provider,
        optimization_mode=mode, optimization_schedule=schedule, optuna_trials=2, optuna_early_stopping=None,
        random_seed=731, optimization_config=dict(
            is_subperiods=1, top_is_fraction=1.0, flat_min_samples=1, flat_eps=2.0,
            compact_trial_ledger=False, profile_walkforward=True, financial_retention="audit",
            research_retention="full_trial_ledger", sampler_config=SamplerConfig(name="tpe_legacy"),
            sampler_warm_start=warm,
        ),
    )
    original = frame.copy(deep=True)
    result = endpoint.backtest(data=frame, param_ranges=RANGES)
    pd.testing.assert_frame_equal(frame, original, check_exact=True)
    return result, builds


def _assert_original_score(result, policies, period, bump=0):
    expected = []
    for at in period.daily_grid:
        mark_a, mark_b = _daily_marks(at, bump)
        long = sum(p.params["scale"] for p in policies if p.period.first_action_at_ns < at)
        short = sum(p.period.closing_at_ns <= at for p in policies)
        expected.append(1000 + long * (mark_a - 100) - short * (mark_b - 100))
    score = result.score
    assert score.status is FinancialWfoStatus.VALID
    assert score.opening_nav == 1000 and score.sample_count == len(expected)
    np.testing.assert_array_equal(score.end_times_ns, period.daily_grid)
    np.testing.assert_array_equal(score.nav, expected)
    returns = np.diff([1000, *expected]) / np.array([1000, *expected[:-1]])
    np.testing.assert_allclose(score.returns, returns, rtol=0, atol=1e-15)
    assert score.raw_sharpe == pytest.approx(np.mean(returns) / np.std(returns, ddof=1) * np.sqrt(365))
    assert score.original_fill_count == result.native.order_execution.original_fill_count == 2 * len(policies)
    assert result.nav == expected[-1]


@pytest.mark.parametrize(("mode", "schedule"), (
    ("mode_1_decay", "global"),
    ("mode_4_is_only_robust", "per_fold_causal"),
))
def test_mac_wfo_scores_actual_orders_and_deploys_one_continuous_account(mode, schedule, score_calls):
    from quantbt.optimization.work_capture import capture_actual_work

    with capture_actual_work(run_id="mac-joint-study", producer_revision="a" * 64) as capture:
        result, builds = _run(mode, schedule)
        work = capture.snapshot()
    windows = [entry for entry in work.records if entry.kind == "financial_window"]
    assert all(entry.outcome == "COMPLETE" for entry in windows)
    assert len(windows) == len(builds)
    assert any(entry.source == "AlphaPortfolioRun.alpha_callback" for entry in work.records)
    final, = [row for row in builds if row[0].account_role == "continuous_deployment"]
    value, _, actors = final
    assert len(value.policies) == 2
    _assert_original_score(result, value.policies, value.period)
    assert result.metadata["wfo_execution_window"]["final_stitch"] == "ONE_NATIVE_ACCOUNT_FROM_SEALED_POLICIES"
    terminal, = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert (terminal["account"], terminal["currency"], terminal["available"], terminal["reserved"]) == (0, 0, 1000, 0)
    positions = {row["instrument"]: row["lots"] for row in result.financial_audit_page("account.terminal_positions", 0)["rows"]}
    assert positions == {0: sum(p.params["scale"] for p in value.policies), 1: -2}
    actual_fills = [
        (row["instrument"], row["economic_at"], row["lots"], row["price"])
        for row in result.financial_audit_page("account.operations", 0)["rows"]
        if row["kind"] == "PositionFill" and row["parent_row"] is None
    ]
    assert actual_fills == [
        fill
        for policy in value.policies
        for fill in (
            (0, policy.period.first_action_at_ns + 5, policy.params["scale"], "100"),
            (1, policy.period.closing_at_ns, -1, "100"),
        )
    ]
    first, second = value.policies
    for actor, prior in zip(actors, (first.params["scale"], -1), strict=True):
        assert (second.period.first_action_at_ns, prior) in actor.views

    all_actors = []
    for build, _, account_actors in builds:
        assert len(account_actors) == 2
        for actor in account_actors:
            assert actor.views[0][1] == 0
            assert actor.submitted == [p.period.first_action_at_ns for p in build.policies]
            assert all(any(p.period.first_action_at_ns <= at < p.period.closing_at_ns for p in build.policies)
                       for at, _ in actor.views)
            all_actors.append(actor)
    assert len({id(actor) for actor in all_actors}) == len(all_actors)
    study_meta = result.metadata["walk_forward"]["sampler_studies"]
    assert study_meta and all(study["attempts"] == study["requested_trials"] == 2 for study in study_meta)
    for study in study_meta:
        assert {row["effective_params"]["scale"]: row["state"] for row in study["rows"]} == {
            1: "COMPLETE", 3: "COMPLETE",
        }

    by_period = {}
    for window, original in score_calls:
        policy = FinancialWfoPolicyV1(period=window.period, params=window.params)
        _assert_original_score(original, (policy,), window.period)
        by_period.setdefault(window.period, {})[window.params["scale"]] = original.score.raw_sharpe
    assert any(scores.keys() == {1, 3} and scores[1] != scores[3] for scores in by_period.values())


def test_mac_mode4_does_not_reselect_past_folds_after_future_mark_changes():
    before, old = _run("mode_4_is_only_robust", "per_fold_causal")
    after, new = _run("mode_4_is_only_robust", "per_fold_causal", bump=7)
    old_final, = [value for value, _, _ in old if value.account_role == "continuous_deployment"]
    new_final, = [value for value, _, _ in new if value.account_role == "continuous_deployment"]
    old_prefix = [p for p in old_final.policies if p.period.closing_at_ns <= FUTURE]
    new_prefix = [p for p in new_final.policies if p.period.closing_at_ns <= FUTURE]
    assert old_prefix and old_prefix == new_prefix
    prefix = before.score.end_times_ns <= FUTURE
    assert prefix.any() and not prefix.all()
    np.testing.assert_array_equal(before.score.end_times_ns, after.score.end_times_ns)
    np.testing.assert_array_equal(before.score.nav[prefix], after.score.nav[prefix])
    assert before.score.nav[-1] != after.score.nav[-1]
    _assert_original_score(after, new_final.policies, new_final.period, bump=7)
