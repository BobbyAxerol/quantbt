"""Keep native depth, fees and owner continuations on the active price rules."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution_rules import OrderExecutionDefinition

from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_physical_action_durable_receipts import _advance


def _request(*, size=1, alias_only=False, malformed=False, band_change=False, same_epoch_update=False,
             fidelity='synthetic', fee=0):
    levels = ((-1,100,3),(-1,201 if malformed else 102,3))
    first = book_event(1,1,levels=levels)
    if same_epoch_update:
        events = (first,book_event(2,5,kind='absolute',levels=((-1,100,4),),previous=1),
                  book_event(3,6,epoch=2,reset=True,levels=((-1,105,2),)))
    else:
        events = (first,book_event(2,6,epoch=2,reset=True,levels=((-1,105,2),)))
    commands = (place(10,2,tif='ioc',price=100,lots=1),place(11,5,tif='fok',price=105,lots=size),
                place(12,7,tif='ioc',price=105,lots=1))
    raw = request(events,commands,fidelity=fidelity)
    bundle = raw.order_bundle
    fees = (OrderExecutionFee(currency=0,basis='quote_notional',rate='0',minimum_count=fee),) if fee else ()
    old = replace(bundle.instruments[0],upper_price_ticks=200,maker_fees=fees,taker_fees=fees)
    rule = OrderExecutionDefinition(event_id=90,source_id=91,source_sequence=0,economic_at=4,available_at=4,received_at=8,
        binding=replace(old,definition_revision=2,lower_price_ticks=105 if band_change else old.lower_price_ticks),
        display_alias='new alias',price_tick_multiple=1 if alias_only or band_change else 5)
    return replace(raw,order_bundle=replace(bundle,instruments=(old,),definition_events=(rule,)))


def _audited(raw,at):
    plan = FinancialAuditPlanV1(opening_at=0,maximum_operations=96,maximum_cash_postings=512,
        maximum_position_postings=256,maximum_state_cells=128,maximum_auxiliary_rows=4096)
    bundle = raw.order_bundle

    def before(rows):
        return tuple(row for row in rows if row.available_at <= at)

    orders = replace(bundle,scheduled_commands=before(bundle.scheduled_commands),definition_events=before(bundle.definition_events),
                     liquidity_bundle=replace(bundle.liquidity_bundle,events=before(bundle.liquidity_bundle.events)))
    value = replace(raw,order_bundle=orders,as_of=at,carry_bundle=CarryBundle(()))
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(value,audit_plan=plan))


def _run(raw):
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders',profile='audit',backend='rust',accounting_backend='native_currency_v1')
    return endpoint.simulate(financial_request=_audited(raw,8))


def _assert_book(result,*,alias_only=False,fee=0):
    expected = [(10,100,1)]+([(11,100,1)] if alias_only else [])+[(12,105,1)]
    assert fills(result) == expected
    orders = result.native.order_execution
    assert dict(zip(orders.liquidity.counter_names,orders.liquidity.counters,strict=True))['lots_consumed'] == len(expected)
    balances = result.financial_audit_page('account.terminal_balances',0)['rows']
    assert [(row['available'],row['reserved']) for row in balances] == [
        (20_000-sum(price+fee for _,price,_ in expected),0),(len(expected),0)]
    charges = result.financial_audit_page('account.fees',0)['rows']
    assert [row['count'] for row in charges] == ([fee]*len(expected) if fee else [])
    if not alias_only:
        assert 'NO_ELIGIBLE_IMMEDIATE_LIQUIDITY' in orders.report_reasons


@pytest.mark.parametrize('fidelity',('synthetic','observed_l2'))
@pytest.mark.parametrize('size',(1,3),ids=('fits-old-grid','needs-off-grid-tail'))
def test_depth_needs_new_epoch_after_price_grid_activation(fidelity,size):
    _assert_book(_run(_request(fidelity=fidelity,size=size,fee=1)),fee=1)


def test_band_activation_quarantines_same_epoch_updates_and_keeps_new_snapshot():
    _assert_book(_run(_request(band_change=True,same_epoch_update=True,fee=1)),fee=1)


def test_alias_only_redefinition_keeps_price_authority_and_shared_available_depth():
    _assert_book(_run(_request(alias_only=True,fee=1)),alias_only=True,fee=1)


def test_bad_depth_tail_rejects_before_first_order():
    with pytest.raises((ValueError,RuntimeError),match='depth source violates active price rules'):
        _run(_request(malformed=True))


def test_restore_after_activation_keeps_book_unavailable_until_reset():
    raw = _request(fee=1,same_epoch_update=True)
    root = _audited(raw,4)
    schema = 'depth-definition-owner'
    payload = b'caller-state-for-epoch-2'
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=schema,caller_state=payload)
    owner,state = NativeFinancialStreamSessionV2.restore(root,packet,expected_sha256=sha256(packet).hexdigest(),caller_schema=schema)
    with owner:
        assert state == payload
        assert owner.continuation_work()['inherited_nonzero_fills'] == 1
        owner.append(_audited(raw,8),expected_generation=0)
        _advance(owner)
        _assert_book(owner.result(finalize=True),fee=1)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 1
