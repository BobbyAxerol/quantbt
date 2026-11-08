"""Policy boundaries do not clear cancellation, reserves, interest or claims."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_wfo import FinancialWfoExecutionV1, FinancialWfoProviderV1
from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.financial_wfo import FinancialWfoWindowV1, stitch_financial_windows
from quantbt.wfo_execution import execute_window

from .test_public_runtime import DAY, HOUR, build


def run(retention):
    seen = []

    def place(identifier, lots):
        return OrderExecutionCommand(command_id=identifier, action="place", order_id=identifier,
            task_id=identifier, revision_id=1, account=0, symbol=0, side=1, style="limit",
            price_ticks=10, tif="gtc", demand_unit="lots", demand_count=lots,
            reduce_only=False, post_only=False)

    class Policy:
        def __init__(self):
            self.acted = set()

        def on_order_event(self, context):
            at = context.received_at
            seen.append((at, tuple(context.known_balance_count(0, 0, i) for i in range(7))))
            if at in self.acted:
                return ()
            self.acted.add(at)
            if at == HOUR:
                return (place(10, 3),)
            if at == 2*DAY-HOUR:
                return (OrderExecutionCommand(command_id=11, action="cancel", order_id=10),)
            if at == 3*DAY:
                return (place(20, 2),)
            return ()

    def prepare(value):
        request = build(value).request
        operations = tuple(FinancialOperation(i, i, kind, (0, 0, count), at, at)
            for i, kind, count, at in ((1, "borrow", 1000, HOUR),
                (2, "accrue_interest", 7, 2*DAY-HOUR),
                (3, "accrue_receivable", 11, 2*DAY-HOUR),
                (4, "accrue_payable", 3, 2*DAY-HOUR)))
        profile = replace(request.order_bundle.profile, cancel_latency_ns=6*HOUR)
        bundle = replace(request.order_bundle, profile=profile,
            decision_times=(HOUR, 2*DAY-HOUR, 2*DAY+HOUR, 3*DAY))
        return FinancialWfoExecutionV1(request=replace(request, operations=operations,
            order_bundle=bundle), strategy_factory=Policy)

    overall = FinancialWfoPeriodV1(opening_at_ns=0, closing_at_ns=4*DAY,
        interval_ns=HOUR, first_action_at_ns=HOUR)
    reference = prepare(SimpleNamespace(period=overall,
        policies=(FinancialWfoPolicyV1(period=overall, params={}),), retention=retention)).request
    owner = FinancialWfoProviderV1(provider_id="terminal-obligations-v1",
        economics_id=financial_wfo_economics_identity(reference), build=prepare)
    children = tuple(FinancialWfoWindowV1(route="event_driven", index=pd.date_range(
        pd.Timestamp(start+HOUR, tz="UTC"), pd.Timestamp(start+2*DAY, tz="UTC"), freq="h"),
        provider=owner, params={"policy": i}, source_signature=str(i+1)*64, interval_ns=HOUR)
        for i, start in enumerate((0, 2*DAY)))
    window = stitch_financial_windows(children, children[0].index.append(children[1].index))
    execution = QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust",
        profile={"score":"optimize", "compact":"research", "audit":"audit"}[retention],
        accounting_backend="native_currency_v1")
    return execute_window(execution.config, None, window), seen


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_cancel_pending_and_unsettled_obligations_survive_the_policy_switch(retention):
    result, seen = run(retention)
    # A pending cancellation keeps the original30 quote units reserved across
    # the policy switch. Interest/claim/payable remain economic obligations.
    assert (2*DAY+HOUR, (20970, 30, 0, 1000, 7, 11, 3)) in seen
    assert not any(at == 2*DAY for at, _ in seen)
    balances = dict(zip(map(tuple, result.native.balance_keys.reshape(-1, 2)),
        result.native.balance_counts.reshape(-1, 7), strict=True))
    assert balances[(0, 0)].tolist() == [20980, 20, 0, 1000, 7, 11, 3]
    assert result.native.order_execution.original_fill_count == 0
    assert result.nav == 20001.
    assert result.full_report()["terminal_policy"] == "MARK_AND_RETAIN_OBLIGATIONS_NO_IMPLICIT_FLATTEN"
    assert result.metadata["wfo_execution_window"]["account_role"] == "continuous_deployment"
    assert result.score.nav.tolist() == [20000., 20001., 20001., 20001.]


def test_requested_retention_does_not_change_outstanding_native_state():
    results = [run(level)[0] for level in ("score", "compact", "audit")]
    for other in results[1:]:
        for name in ("balance_keys", "balance_counts", "position_lots", "position_basis"):
            np.testing.assert_array_equal(getattr(results[0].native, name), getattr(other.native, name))
        np.testing.assert_array_equal(results[0].score.nav, other.score.nav)
