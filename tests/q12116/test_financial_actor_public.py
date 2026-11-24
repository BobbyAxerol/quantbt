"""Two new bounded financial ownership witnesses, not optimizer replay."""
from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_wfo import FinancialWfoExecutionV1, FinancialWfoProviderV1
from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionOpportunity
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.wfo_execution import execute_window
from tests.financial_wfo_q121163.test_public_runtime import DAY, HOUR, build


class EnterOnce:
    def __init__(self):
        self.sent = False
        self.received = []

    def on_order_event(self, context):
        self.received.append(context.received_at)
        if self.sent:
            return ()
        self.sent = True
        return (OrderExecutionCommand(command_id=100, action="place", order_id=100,
            task_id=100, revision_id=1, account=0, symbol=0, side=1, style="limit",
            price_ticks=10, tif="gtc", demand_unit="lots", demand_count=1,
            reduce_only=False, post_only=False),)


def control():
    actor = EnterOnce()
    start = pd.Timestamp('2021-01-01T00:00Z').value
    period = FinancialWfoPeriodV1(opening_at_ns=start, closing_at_ns=start + 2 * DAY,
        interval_ns=HOUR, first_action_at_ns=start + HOUR)

    def prepare(value):
        request = build(value).request
        at = value.period.closing_at_ns
        bundle = replace(request.order_bundle, decision_times=(value.period.first_action_at_ns,),
            opportunities=(OrderExecutionOpportunity(event_id=1000, source_id=10, source_sequence=1,
                economic_at=at, available_at=at, received_at=at, liquidity_id=1000,
                symbol=0, side=1, price_ticks=10, lots=1, role="taker", maximum_age_ns=0),))
        return FinancialWfoExecutionV1(request=replace(request, order_bundle=bundle),
            strategy_factory=lambda: actor)

    reference = prepare(SimpleNamespace(period=period,
        policies=(FinancialWfoPolicyV1(period=period, params={}),), retention='audit'))
    provider = FinancialWfoProviderV1(provider_id='fresh-actor-control-v1',
        economics_id=financial_wfo_economics_identity(reference.request), build=prepare)
    window = FinancialWfoWindowV1(route='event_driven', index=pd.date_range(
        pd.Timestamp(start + HOUR, tz='UTC'), pd.Timestamp(period.closing_at_ns, tz='UTC'), freq='h'),
        provider=provider, params={}, source_signature='b' * 64, interval_ns=HOUR)
    endpoint = QuantBTEndpoint.event_driven(input_mode='strategy', profile='audit', backend='rust',
        accounting_backend='native_currency_v1')
    return dict(actor=actor, window=window, config=endpoint.config,
        request=reference.request, expected_nav=20005.0,
        expected_daily_nav=(20002.0, 20005.0))


def execute(row):
    return execute_window(row['config'], None, row['window'])


@pytest.mark.parametrize('name', ['first-owner', 'independent-fresh-owner'])
def test_fresh_actor_financial_account_and_reuse_rejection(name, monkeypatch):
    from quantbt.backends import financial_wfo_runtime as runtime

    row = control()
    assert not row['actor'].sent and not row['actor'].received
    result = execute(row)
    assert result.native.order_execution.original_fill_count == 1
    assert result.nav == row['expected_nav']
    assert result.score.nav.tolist() == list(row['expected_daily_nav'])
    balances = dict(zip(map(tuple, result.native.balance_keys.reshape(-1, 2)),
        result.native.balance_counts.reshape(-1, 7), strict=True))
    assert balances[(0, 0)].tolist() == [19990, 0, 0, 0, 0, 5, 0]
    assert balances[(0, 1)].tolist() == [1, 0, 0, 0, 0, 0, 0]
    assert row['actor'].sent and row['actor'].received
    assert max(row['actor'].received) < row['window'].period.closing_at_ns
    seen = list(row['actor'].received)

    def forbidden(*args, **kwargs):
        raise AssertionError('reused actor must fail before a second native dispatch')

    monkeypatch.setattr(runtime, 'execute_financial_wfo_account', forbidden)
    with pytest.raises(ValueError, match='reused a live callback actor'):
        execute_window(row['config'], None, row['window'])
    assert row['actor'].received == seen
