"""The shared prepared callback must guard new owned entries before matching."""
from types import SimpleNamespace as NS
from quantbt.strategies.driver import PreparedStrategyAdapter

def test_compatibility_callback_uses_shared_idempotent_owned_lowering():
    # Exercise the actual shared call method with its nonfinancial dispatch
    # dependencies, rather than run another account as a unit test.
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide,OrderType
    from quantbt.core.owned_protection import OwnedProtectionV2,expand_owned_brackets
    c=OrderCommand(timestamp='2026-01-01T00:00:00Z',symbol='A',
        side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.,order_id='entry',
        strategy_id='a',group_id='g',owned_protection=OwnedProtectionV2(.03,.05))
    for result in [(c,),expand_owned_brackets((c,))]:
        adapter=NS(requirements=NS(context_mode='compatibility'),
            _callback=lambda _:lambda context:result,callback_count=0,callback_ns=0,
            legacy_command_objects=0,strategy_id='a')
        commands=PreparedStrategyAdapter.call(adapter,NS(), 'initialize',0,context=NS())
        assert len(commands)==3 and commands[0] is c
        assert adapter.legacy_command_objects==len(result)
        assert all(x.parent_order_id=='entry' for x in commands[1:])
