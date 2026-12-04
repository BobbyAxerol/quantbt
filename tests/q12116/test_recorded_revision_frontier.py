"""Recorded native executions need an economic edge at revision acceptance."""
from dataclasses import replace

import pytest

from quantbt import FinancialActionPlanV2
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_imported_receipts import _values
from .test_physical_action_receipts import _inputs, _run


ERROR = 'recorded execution lacks order within the accepted revision timestamp'


def _request(cross, *, economic, available, microstep=0):
    request, plan = _inputs(35,cross=cross,with_fees=True)
    financial = request.financial
    orders = financial.order_bundle
    alpha, beta = orders.recorded_reports
    operation = replace(alpha.operation,economic_at=economic,available_at=available)
    alpha = replace(alpha,economic_at=economic,available_at=available,microstep=microstep,operation=operation)
    return replace(request,financial=replace(financial,order_bundle=replace(orders,recorded_reports=(alpha,beta)))),plan


def _root(request):
    financial = request.financial
    return replace(request,financial=replace(financial,as_of=2,order_bundle=replace(financial.order_bundle,
        scheduled_commands=(),recorded_reports=())))


def _assert_valid(result):
    assert _values(result.closed_outcomes()['closed_action']) == [2,0,5,.5]
    _assert_booked(result)


def _assert_booked(result):
    assert result.native.order_execution.original_fill_count == 2
    rows = result.financial_audit_page('account.terminal_balances',0)['rows']
    assert [row['available'] for row in rows] == [108,92]


def _assert_no_fill(error):
    partial = error.value.quantbt_financial_partial
    assert partial.order_execution.original_fill_count == 0
    rows = partial.financial_audit_page_v1('account.operations',0,32,4096)['rows']
    assert 210 not in {row['operation_id'] for row in rows}
    fees = partial.financial_audit_page_v1('account.fees',0,32,4096)['rows']
    assert not any(row['source_id']==700 for row in fees)
    positions = partial.financial_audit_page_v1('account.terminal_positions',0,32,4096)['rows']
    assert [(row['account'],row['lots']) for row in positions] == [(0,1),(1,1)]


@pytest.mark.parametrize('cross',(False,True),ids=('isolated','pooled-cross'))
def test_recorded_fill_at_revision_time_requires_native_order(cross):
    uncertain, plan = _request(cross,economic=4,available=8)
    with pytest.raises(ValueError,match=ERROR) as failure:
        _run(uncertain,plan)
    _assert_no_fill(failure)
    for economic,available,microstep in ((5,8,0),(4,4,3)):
        request, plan = _request(cross,economic=economic,available=available,microstep=microstep)
        _assert_valid(_run(request,plan))


@pytest.mark.parametrize('cross',(False,True),ids=('isolated','pooled-cross'))
def test_recorded_amendment_uses_the_fill_revision_clock(cross):
    def amended(economic, available, microstep, revision):
        request, plan = _request(cross,economic=economic,available=available,microstep=microstep)
        financial = request.financial
        orders = financial.order_bundle
        alpha, beta = orders.scheduled_commands
        fill, other = orders.recorded_reports
        command = OrderExecutionCommand(command_id=75,action='amend',order_id=10,revision_id=2,
                                        demand_unit='lots',demand_count=1,price_ticks=109)
        amend = replace(alpha,command=command,event_id=175,source_id=175,economic_at=6,available_at=6,received_at=6)
        orders = replace(orders,scheduled_commands=(alpha,beta,amend),
                         recorded_reports=(replace(fill,order_revision_id=revision),other))
        outcome_plan = FinancialActionPlanV2(actions=plan.actions,reporting_currency=plan.reporting_currency)
        return replace(request,financial=replace(financial,order_bundle=orders)),outcome_plan

    with pytest.raises(ValueError,match=ERROR) as failure:
        _run(*amended(6,8,0,2))
    _assert_no_fill(failure)
    for trial in (amended(5,8,0,1),amended(6,6,3,2)):
        result = _run(*trial)
        _assert_booked(result)
        rows = result.financial_audit_page('account.operations',0)['rows']
        alpha, = (row for row in rows if row['operation_id']==210)
        assert (alpha['lots'],alpha['price']) == (-1,'110')


@pytest.mark.parametrize('cross',(False,True),ids=('isolated','pooled-cross'))
def test_pending_restore_cannot_publish_an_uncertified_fill(cross):
    uncertain, plan = _request(cross,economic=4,available=8)
    root = _root(uncertain)
    for valid in (False,True):
        request, _ = _request(cross,economic=5 if valid else 4,available=8)
        with NativeFinancialStreamSessionV2(root,execution_source='recorded_reports',outcome_plan=plan) as owner:
            _advance(owner)
            owner.append(request,expected_generation=0)
            checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA,caller_state=CALLER_BYTES)
        with _restore(root,plan,checkpoint) as owner:
            if not valid:
                with pytest.raises(ValueError,match=ERROR) as failure:
                    _advance(owner)
                _assert_no_fill(failure)
                continue
            _advance(owner)
            result = owner.result(finalize=True)
            _assert_valid(result)
            assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
