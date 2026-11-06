"""Non-order cash is delivered as financial knowledge, never a fake fill."""
from dataclasses import replace

import numpy as np
import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialOperation
from test_public_financial_orders import S, endpoint, fixture_request, command


class CashObserver:
    def __init__(self, *, fail=False):
        self.views = []
        self.fail = fail

    def on_order_event(self, context):
        snapshot = context.observations
        self.views.append((context.received_at, context.known_balance_count(0, 0),
            snapshot.received_account_report_ids.copy(), snapshot.received_account_report_times.copy(),
            snapshot.received_account_operation_ids.copy()))
        if self.fail and len(snapshot.received_account_operation_ids):
            context.submit(command(99, 99, lots=1))
            raise RuntimeError("cash callback fault")
        for name, dtype, width, _ in snapshot.array_schema:
            value = getattr(snapshot, name)
            assert str(value.dtype) == dtype and len(value) % width == 0
            assert not value.flags.writeable


def cash_request(kind, *, changed=False, retention="audit"):
    request = fixture_request(retention=retention)
    bundle = replace(request.order_bundle, opportunities=(), decision_times=(0, 11*S, 13*S))
    if kind == "income":
        operation = FinancialOperation(50, 50, "income_cashflow", (0, 0, 100 if not changed else 200),
            10*S, 10*S)
        return replace(request, order_bundle=bundle, operations=(operation,))
    events = (
        CarryEvent(50, "funding_entitlement", (0, 0, 100), 8*S, 8*S, 500, 0,
            reference="100", received_at=8*S),
        CarryEvent(51, "funding_payment", (50,), 10*S, 10*S, 500, 1,
            rate="0.001" if not changed else "0.002", received_at=12*S),
    )
    return replace(request, order_bundle=bundle, carry_bundle=CarryBundle(events),
        opening_positions=((0, 0, 100, 100.0, 0),))


@pytest.mark.parametrize("kind,expected", [("income", 2_000_100), ("funding", 1_999_990)])
@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_no_fill_cash_notification_respects_received_clock_and_typed_provenance(kind, expected, retention):
    observer = CashObserver()
    result = endpoint(retention=retention).simulate(
        financial_request=cash_request(kind, retention=retention), strategy=observer)
    assert any(at == 11*S and cash == 2_000_000 and not len(ids)
        for at, cash, ids, _, _ in observer.views)
    received = next(view for view in observer.views if view[0] == 12*S)
    assert received[1] == expected
    assert received[2].shape == (2,) and int(received[2][0]) >= 1 << 63
    assert int(received[2][1]) == (50 if kind == "income" else 51)
    np.testing.assert_array_equal(received[3], [10*S, 10*S, 12*S])
    assert len(received[4]) == 1
    if kind == "income":
        assert int(received[4][0]) == 50
    assert result.nav == pytest.approx(expected / 100, abs=1e-8)
    assert result.native.order_execution.original_fill_count == 0
    assert result.native.order_execution.order_count == 0
    assert result.native.order_execution.rejected_count == 0
    assert result.native.order_execution.account_report_count == 1
    assert result.native.order_execution.delivered_account_report_count == 1
    if retention == "audit":
        np.testing.assert_array_equal(result.native.order_execution.account_report_times, [10*S, 10*S, 12*S])
        np.testing.assert_array_equal(result.native.order_execution.account_report_delivered, [True])
    else:
        assert result.native.order_execution.account_report_times is None


@pytest.mark.parametrize("kind", ["income", "funding"])
def test_future_cash_mutation_preserves_earlier_client_decisions(kind):
    a, b = CashObserver(), CashObserver()
    first = endpoint().simulate(financial_request=cash_request(kind), strategy=a)
    second = endpoint().simulate(financial_request=cash_request(kind, changed=True), strategy=b)
    earlier = lambda observer: [(at, cash, ids.tolist(), times.tolist(), ops.tolist())
        for at, cash, ids, times, ops in observer.views if at <= 11*S]
    assert earlier(a) == earlier(b)
    assert first.nav != second.nav


def test_cash_callback_failure_preserves_committed_cash_without_submitting_staged_order():
    observer = CashObserver(fail=True)
    with pytest.raises(RuntimeError, match="cash callback fault") as raised:
        endpoint().simulate(financial_request=cash_request("income"), strategy=observer)
    partial = raised.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE"
    assert partial.balance_counts.reshape(-1, 7)[0, 0] == 2_000_100
    assert 99 not in partial.order_execution.command_ids
    assert partial.order_execution.original_fill_count == 0
