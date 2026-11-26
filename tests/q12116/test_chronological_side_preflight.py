"""Canonical side admission before the one actual chronological account."""
from dataclasses import replace
import pytest

from quantbt.backends.native_event_chronological_tape import bind_commands
from quantbt.core.order_compiler import compile_order_commands
from quantbt.core.orders import OrderAction,OrderCommand
from quantbt.core.schema import OrderSide
from .test_strategy_margin_orchestration import inputs


@pytest.mark.parametrize('side,code',[(OrderSide.BUY,1),(OrderSide.SELL,-1)])
def test_valid_canonical_sides_keep_exact_preexisting_primitives(side,code):
    endpoint,_,frame,commands=inputs()
    command=replace(commands[0],side=side)
    compiled=compile_order_commands(frame.index,(command,),{'A':0})
    ordered,_=bind_commands(chronology=endpoint.config.execution_contract,compiled=compiled,
        commands=(command,),idx=frame.index)
    assert ordered==(command,) and compiled.command_side.tolist()==[code]


@pytest.mark.parametrize('side',['buy','sell','BUY',True,1,object()],ids=['buy-string','sell-string','upper-string','bool','int','object'])
def test_raw_side_cannot_reach_chronological_owner_as_implicit_sell(side):
    endpoint,_,frame,commands=inputs()
    command=replace(commands[0],side=side)
    compiled=compile_order_commands(frame.index,(command,),{'A':0})
    with pytest.raises(TypeError,match='canonical OrderSide'):
        bind_commands(chronology=endpoint.config.execution_contract,compiled=compiled,
            commands=(command,),idx=frame.index)


def test_cancel_all_can_keep_its_explicit_all_sides_scope():
    endpoint,_,frame,_=inputs()
    command=OrderCommand(timestamp=frame.index[1],action=OrderAction.CANCEL_ALL,strategy_id='alpha')
    compiled=compile_order_commands(frame.index,(command,),{'A':0})
    ordered,_=bind_commands(chronology=endpoint.config.execution_contract,compiled=compiled,idx=frame.index)
    assert ordered==(command,) and compiled.command_side.tolist()==[0]


def test_invalid_last_strategy_side_is_refused_before_first_physical_account():
    endpoint,plan,frame,commands=inputs()
    invalid=replace(commands[0],strategy_id='beta',order_id='beta-entry',side='buy')
    with pytest.raises(TypeError,match='canonical OrderSide'):
        endpoint.simulate(data=frame,symbols=['A'],order_commands=(*commands,invalid),strategy_margin_plan=plan)
