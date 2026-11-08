"""Public carry recipe literal units, clocks, native postings and retention."""
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from examples._q121_carry_inputs import CarryFacts,make_request
from examples._q121_carry_policy import BASE_COUNTS_PER_LOT,DAY,HOUR,CarryPolicy,validate_params
from examples.q121_public_carry import make_endpoint,make_provider
from quantbt import QuantBTEndpoint
from quantbt.core.financial_wfo import FinancialWfoPeriodV1,FinancialWfoPolicyV1
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.wfo_execution import execute_window


def facts(days=5):
    bars = tuple((at,"100.00","100.00") for at in range(0,days*DAY,HOUR))
    rates = tuple((at,"0.0001" if at < 4*DAY else "-0.0001")
        for at in range(0,days*DAY+1,8*HOUR))
    return CarryFacts(bars,bars,rates,"a"*64)


def value(*,start=2*DAY,end=5*DAY,retention="audit",params=None):
    period = FinancialWfoPeriodV1(opening_at_ns=start,closing_at_ns=end,
        first_action_at_ns=start+HOUR,interval_ns=HOUR)
    policy = FinancialWfoPolicyV1(period=period,params=params or {"funding_lookback":3,"entry_bps":0.})
    return SimpleNamespace(period=period,policies=(policy,),retention=retention)


def run(retention="audit",source=None):
    source = facts() if source is None else source
    owner = make_provider(source)
    window = FinancialWfoWindowV1(route="event_driven",index=pd.date_range(
        "1970-01-03T01:00Z","1970-01-06T00:00Z",freq="h"),params=value().policies[0].params,
        provider=owner,interval_ns=HOUR,source_signature="b"*64)
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy",backend="rust",
        accounting_backend="native_currency_v1",profile={"audit":"audit","compact":"research","score":"optimize"}[retention])
    return execute_window(endpoint.config,None,window)


def test_known_base_currency_counts_convert_to_contract_lots_not_one_to_one():
    class Context:
        received_at = 2*DAY+HOUR
        observations = SimpleNamespace()
        def known_balance_count(self,*args): return 123*BASE_COUNTS_PER_LOT
        def known_position_count(self,*args): return -23
        def submit(self,command): self.command = command
    context = Context()
    policy = CarryPolicy(facts(),value().policies)
    policy.on_order_event(context)
    assert context.command.symbol == 1 and context.command.side == -1
    assert context.command.demand_count == 100
    policy.on_order_event(context)
    assert policy.next_id == 2  # No duplicate working hedge at the same frontier.


def test_current_boundary_funding_is_excluded_from_predictor():
    source = facts()
    changed = replace(source,funding=tuple((at,"99" if at >= 2*DAY else rate) for at,rate in source.funding))
    def decision(data):
        policy = CarryPolicy(data,value().policies)
        context = SimpleNamespace(received_at=2*DAY+HOUR,
            known_balance_count=lambda *a:0,known_position_count=lambda *a:0,submit=lambda c:None)
        policy.on_order_event(context)
        return policy.decisions
    assert decision(source) == decision(changed)


def test_funding_subhour_source_clock_is_not_rounded_or_used_early():
    source = facts()
    late = replace(source,funding=tuple((at+2_000_000,rate) for at,rate in source.funding))
    request = make_request(late,value())
    payments = [row for row in request.carry_bundle.events if row.kind == "funding_payment"]
    assert payments and all(row.economic_at % HOUR == 2_000_000 for row in payments)
    assert all(row.economic_at <= request.as_of for row in payments)
    assert not any(row.economic_at == request.as_of for row in payments)


@pytest.mark.parametrize("retention",["score","compact","audit"])
def test_original_native_actual_feedback_fees_funding_and_daily_nav(retention):
    result = run(retention)
    assert result.score.status.value == "VALID"
    assert result.score.sample_count == 3
    assert result.score.original_fill_count == 2
    # Two quote fees0.79968 each, five positive and four negative funding
    # payments of0.19992, zero basis PnL at the constant100 source prices.
    assert result.nav == pytest.approx(19998.60056,abs=1e-8,rel=0)
    assert result.native.position_lots.tolist() == [-19992]
    assert result.metadata["risk_execution_status"] == "COMMITTED_CARRY_PRICES_COMPLETION_ENVELOPE_V1"
    assert result.metadata["financial_wfo_economics_id"] == make_provider(facts()).economics_id
    if retention == "audit":
        orders = result.native.order_execution
        codes = orders.report_codes.reshape(-1,2)[:,0]
        fill_mask = codes == 3
        quantities = orders.report_fill_delta_lots[fill_mask]
        assert len(quantities) >= 2 and quantities[0] == quantities[1]
        assert quantities[0] == 19992  # 19.992ETH, within quote-fee-inclusive2k.
        assert orders.report_fee_counts[0] > 0


def test_retention_preserves_actual_native_account_and_all_daily_observations():
    left,right = run("score"),run("audit")
    for name in ("balance_keys","balance_counts","position_keys","position_lots","position_basis"):
        np.testing.assert_array_equal(getattr(left.native,name),getattr(right.native,name))
    np.testing.assert_array_equal(left.score.nav,right.score.nav)
    assert left.score.original_fill_count == right.score.original_fill_count


def test_missing_daily_valuation_or_funding_blocks_not_zero_or_stale_proxy():
    source = facts()
    with pytest.raises(ValueError,match="daily spot close missing"):
        make_request(replace(source,spot=tuple(row for row in source.spot if row[0] != 3*DAY-HOUR)),value())
    with pytest.raises(ValueError,match="every modeled8h funding"):
        make_request(replace(source,funding=source.funding[:-1]),value())


def test_no_callback_at_close_and_fresh_strategy_per_candidate():
    owner = make_provider(facts())
    validate_params({"funding_lookback":3,"entry_bps":.30000000000000004})
    # Public option constructors are also checked before any real pilot.
    for mode in ("off","shadow","active"):
        assert make_endpoint(owner,meta_mode=mode).config.wfo_financial_provider is owner
    for params in ({"funding_lookback":4,"entry_bps":0.}, {"funding_lookback":3,"entry_bps":.15}):
        with pytest.raises(ValueError): validate_params(params)
    request = make_request(facts(),value())
    assert all(at < request.as_of for at in request.order_bundle.decision_times)
    assert request.order_bundle.decision_times[0] == value().period.first_action_at_ns
