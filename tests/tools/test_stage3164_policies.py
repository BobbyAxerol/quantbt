"""Literal received-state policy traces, not a matcher or native account."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from tools.q121_runtime.stage3164_policies import CalendarSetup,CalendarPolicy,SharedSetup,SharedPolicy


def context(at,near=0,far=0,*,reserved=0,eth=50_000_000,btc=0):
    def position(account,instrument):
        assert account==0
        return (near,far)[instrument]
    def balance(account,currency,bucket):
        assert account==0
        if bucket==1:return reserved
        assert bucket==0
        return (0,eth,btc)[currency]
    return SimpleNamespace(received_at=at,known_position_count=position,known_balance_count=balance)


def test_calendar_package_owns_entry_and_hedge_uses_received_actual_not_request():
    p=CalendarPolicy(CalendarSetup(10,100,20))
    assert p.on_order_event(context(9))==()
    assert p.on_order_event(context(10))==()  # native package owns primary
    assert p.on_order_event(context(11))==()
    hedge,=p.on_order_event(context(12,7))
    assert (hedge.symbol,hedge.side,hedge.demand_count)==(1,-1,7)
    assert not hedge.reduce_only
    assert p.on_order_event(context(13,7,-2))==()
    close,=p.on_order_event(context(100,7,-2))
    assert (close.symbol,close.side,close.demand_count,close.reduce_only)==(0,-1,7,True)
    assert p.on_order_event(context(101,7,-2))==()
    cover,=p.on_order_event(context(102,6,-2))
    assert (cover.symbol,cover.side,cover.demand_count,cover.reduce_only)==(1,1,1,True)
    assert p.on_order_event(context(103,6,-1))==()  # residual survives; no hidden retry


def test_calendar_no_fill_does_not_invent_hedge_or_unwind():
    p=CalendarPolicy(CalendarSetup(10,100,20))
    for at in (10,11,100,101,102):assert p.on_order_event(context(at))==()


@pytest.mark.parametrize('near,far',[(None,0),(True,0),(-1,0),(21,0),(0,1),(0,-21),(0,None)])
def test_calendar_unknown_or_out_of_contract_received_positions_fail(near,far):
    p=CalendarPolicy(CalendarSetup(10,100,20));p.on_order_event(context(10))
    with pytest.raises(ValueError):p.on_order_event(context(11,near,far))


@pytest.mark.parametrize('at',[11,99])
def test_calendar_entry_cannot_backdate(at):
    with pytest.raises(ValueError,match='backdating'):
        CalendarPolicy(CalendarSetup(10,100,20)).on_order_event(context(at))


def setup():return SharedSetup(10,100,104,(500_000,10_000_000),(50_000_000,0))


def test_shared_priority_fee_inclusive_budget_cancel_wait_and_actual_exit():
    p=SharedPolicy(setup())
    entry=p.on_order_event(context(10))
    assert [v.symbol for v in entry]==[0,1]
    assert all(v.demand_unit=='quote_fee_inclusive' and v.demand_count==200_000_000_000
        and v.tif=='gtc' and v.style=='limit' for v in entry)
    cancels=p.on_order_event(context(100))
    assert [v.action for v in cancels]==['cancel','cancel']
    assert [v.order_id for v in cancels]==[v.order_id for v in entry]
    assert p.on_order_event(context(104,reserved=1,eth=50_030_001,btc=350))==()
    exits=p.on_order_event(context(105,eth=50_030_001,btc=350))
    assert [(v.symbol,v.side,v.demand_count) for v in exits]==[(0,-1,3),(1,-1,3)]
    assert p.on_order_event(context(106,eth=50_040_001,btc=450))==()
    assert SharedPolicy(setup()).entry_sent is False


def test_shared_preserves_opening_inventory_and_dust():
    p=SharedPolicy(setup());p.on_order_event(context(10));p.on_order_event(context(100))
    assert p.on_order_event(context(104,eth=50_009_999,btc=99))==()


@pytest.mark.parametrize('reserved',[None,False,1.5])
def test_shared_missing_or_noninteger_reservations_not_treated_as_zero(reserved):
    p=SharedPolicy(setup());p.on_order_event(context(10));p.on_order_event(context(100))
    with pytest.raises(ValueError):p.on_order_event(context(104,reserved=reserved))


@pytest.mark.parametrize('changes',[{'entry_at':True},{'exit_at':100},{'budget_count':0},
    {'upper_ticks':(0,1)},{'opening_base_counts':(-1,0)},{'counts_per_lot':(1,False)}])
def test_shared_setup_validation(changes):
    with pytest.raises(ValueError):replace(setup(),**changes)


def test_shared_missed_cancel_fails_without_backdated_release():
    p=SharedPolicy(setup());p.on_order_event(context(10))
    with pytest.raises(ValueError,match='backdating'):p.on_order_event(context(101))
