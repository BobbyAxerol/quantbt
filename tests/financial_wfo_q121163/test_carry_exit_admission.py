"""Actual-feedback exit/retry controls for the public carry sample only."""
from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest

from examples._q121_carry_inputs import CarryFacts
from examples._q121_carry_policy import BASE_COUNTS_PER_LOT, DAY, HOUR, CarryPolicy
from examples.q121_public_carry import make_provider
from quantbt import QuantBTEndpoint
from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.wfo_execution import execute_window
from tools.q121_runtime.wfo163_account_bridge import count, net
from decimal import Decimal


def facts():
    bars = tuple((at, "100.00", "100.00") for at in range(0, 8*DAY, HOUR))
    return CarryFacts(bars, bars, tuple((at, "0.0001" if at < 4*DAY else "-0.0001")
        for at in range(0, 8*DAY+1, 8*HOUR)), "a"*64)


def policies():
    period = FinancialWfoPeriodV1(opening_at_ns=2*DAY, closing_at_ns=8*DAY,
        interval_ns=HOUR, first_action_at_ns=2*DAY+HOUR)
    return (FinancialWfoPolicyV1(period=period, params={"funding_lookback": 3, "entry_bps": 0.}),)


class Context:
    observations = SimpleNamespace()
    def __init__(self, lots, hedge):
        self.received_at, self.base, self.hedge = 5*DAY+HOUR, lots*BASE_COUNTS_PER_LOT, hedge
        self.commands = []
    def known_balance_count(self, *args): return self.base
    def known_position_count(self, *args): return self.hedge
    def submit(self, command): self.commands.append(command)


def test_exit_reduces_only_filled_spot_and_retries_partial_or_rejected_leg():
    policy, context = CarryPolicy(facts(), policies()), Context(10, -10)
    policy.on_order_event(context)
    assert [(c.symbol, c.side, c.demand_count) for c in context.commands] == [(0, -1, 10)]
    policy.on_order_event(context)  # Acceptance/rejection alone is not a fill.
    assert len(context.commands) == 1
    context.base = 6*BASE_COUNTS_PER_LOT
    policy.on_order_event(context)
    assert (context.commands[-1].symbol, context.commands[-1].side,
            context.commands[-1].demand_count, context.commands[-1].reduce_only) == (1, 1, 4, True)
    policy.on_order_event(context)
    assert len(context.commands) == 2
    context.received_at += DAY
    context.hedge = -6
    policy.on_order_event(context)
    assert (context.commands[-1].symbol, context.commands[-1].demand_count) == (0, 6)
    context.base = 0
    policy.on_order_event(context)
    assert (context.commands[-1].symbol, context.commands[-1].demand_count) == (1, 6)


def test_missing_hedge_quote_keeps_spot_backing_and_residual_short_retry_is_latched():
    source = facts()
    context = Context(10, -10)
    missing = replace(source, perpetual=tuple(r for r in source.perpetual if r[0] != context.received_at))
    policy = CarryPolicy(missing, policies())
    policy.on_order_event(context)
    assert context.commands == []
    context.received_at += DAY
    policy.on_order_event(context)
    assert context.commands[-1].symbol == 0
    context.base = 0
    policy.on_order_event(context)
    assert context.commands[-1].symbol == 1
    context.hedge = -4  # A partial/rejected hedge close is still a liability.
    policy.on_order_event(context)
    assert len(context.commands) == 2
    context.received_at += DAY
    policy.on_order_event(context)
    assert context.commands[-1].demand_count == 4


def native_exit_result(missing=None, partial=False, *, constant_risk=True,
                       observed_risk=False, retention="audit"):
    source = facts()
    if missing:
        source = replace(source, **{missing: tuple(r for r in getattr(source, missing)
            if r[0] != 5*DAY+HOUR)})
    owner = make_provider(source)
    if partial or constant_risk or not observed_risk:
        original = owner.build
        def build(value):
            execution = original(value)
            request = execution.request
            opportunities = tuple(replace(o, lots=4000) if partial and
                (o.economic_at == 5*DAY+HOUR and o.symbol == 0 and o.side == -1) else o
                for o in request.order_bundle.opportunities)
            risk = request.order_bundle.initial_risk
            if constant_risk:
                # Literal fixed-price100 model only. This is NOT the real-data
                # recipe's8h risk profile or a refresh of an observed vintage.
                frame = replace(risk.frame,
                    fx=tuple(replace(p, maximum_age_ns=8*DAY) for p in risk.frame.fx),
                    marks=tuple(replace(p, maximum_age_ns=8*DAY) for p in risk.frame.marks))
                risk = replace(risk, frame=frame)
            return replace(execution, request=replace(request,
                order_bundle=replace(request.order_bundle, opportunities=opportunities, initial_risk=risk,
                    risk_observation_plan=request.order_bundle.risk_observation_plan if observed_risk else None)))
        from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
        reference = build(SimpleNamespace(period=policies()[0].period, policies=policies(), retention=retention))
        owner = replace(owner, build=build, economics_id=financial_wfo_economics_identity(reference.request))
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust",
        accounting_backend="native_currency_v1",
        profile={"audit":"audit", "compact":"research", "score":"optimize"}[retention])
    window = FinancialWfoWindowV1(route="event_driven", provider=owner,
        params=policies()[0].params, interval_ns=HOUR, source_signature="b"*64,
        index=pd.date_range("1970-01-03T01:00Z", "1970-01-09T00:00Z", freq="h"))
    return execute_window(endpoint.config, None, window)


@pytest.mark.parametrize("missing,partial,expected_fills,expected_nav", [
    (None, False, 4, 19997.0012),
    ("spot", False, 4, 19996.40144),
    ("perpetual", False, 4, 19996.40144),
    (None, True, 6, 19996.52144),
])
def test_original_native_constant_price_account_exit_fees_funding_and_partial_residual(
        missing, partial, expected_fills, expected_nav):
    result = native_exit_result(missing, partial)
    assert result.native.order_execution.original_fill_count == expected_fills
    assert result.nav == pytest.approx(expected_nav, abs=1e-8, rel=0)
    assert result.native.position_lots.tolist() == [0]
    balances = dict(zip(map(tuple, result.native.balance_keys.reshape(-1, 2)),
                        result.native.balance_counts.reshape(-1, 7)))
    assert net(balances[(0, 1)]) == 0
    assert net(balances[(0, 0)]) == round(expected_nav*100_000_000)


def test_real_recipe_risk_vintage_stales_despite_fresh_financial_nav_observations():
    result = native_exit_result(constant_risk=False)
    orders = result.native.order_execution
    assert orders.original_fill_count == 2
    assert "order risk valuation/profile unavailable" in orders.report_reasons
    assert result.score.valid.all()
    # This is a BLOCKED integration witness, not economics or exit promotion.
    assert result.native.position_lots.tolist() == [-19992]


def test_independent_net_and_half_even_quantum_oracle():
    assert net((100, 5, 6, 7, 8, 9, 10)) == 95
    assert count(Decimal("0.000000005")) == 0
    assert count(Decimal("0.000000015")) == 2
    assert count(Decimal("-0.000000015")) == -2


def test_corrected_recipe_has_an_explicit_new_history_identity(monkeypatch):
    from examples.q121_public_carry import RECIPE_ID, make_strategy
    from quantbt.core.wfo_contracts import strategy_fingerprint
    provider = make_provider(facts())
    strategy = make_strategy(provider)
    current = strategy_fingerprint(strategy)
    assert provider.provider_id == strategy.strategy_version == RECIPE_ID
    assert RECIPE_ID != "q121-public-carry-v1"
    monkeypatch.setattr(strategy, "strategy_version", "q121-public-carry-v1")
    assert strategy_fingerprint(strategy) != current
