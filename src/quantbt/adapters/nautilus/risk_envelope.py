"""Fail closed outside a predeclared financed scenario, without a new account.

Nautilus1.230 RiskEngine skips margin-account risk controls. This observer uses
its native margin primitive for a conservative finite request envelope. It is
not a replacement dynamic margin/liquidation engine and never examines future
prices to choose its capital requirement.
"""
from decimal import Decimal
import math
from ...core.orders import OrderAction
from .owned_cycles import number

class NativeRiskEnvelopeUnavailable(NotImplementedError):
    def __init__(self,message):
        super().__init__(message)
        self.quantbt_preflight_refusal_v1=dict(native_owner_started=False,contract='nautilus-financed-envelope-v1')

def financed_envelope(config,commands,instruments,plan,margin_model,position_side_long):
    ceiling=config.execution_profile.price_ceiling
    if ceiling is None:
        raise NativeRiskEnvelopeUnavailable('native margin admission is unavailable; declare price_ceiling for a fully financed vertex scenario')
    if any(price>ceiling for _,_,_,_,price in plan):raise ValueError('market quotes exceed the predeclared scenario price ceiling')
    quantity={s:0. for s in instruments}
    for c in commands:
        if any(value is not None and (not math.isfinite(value) or value>ceiling)
               for value in (c.price,c.trigger_price)):
            raise ValueError('order price exceeds the predeclared native risk envelope')
        if c.action in (OrderAction.PLACE,OrderAction.REPLACE) and not c.reduce_only:quantity[c.symbol]+=c.qty
        elif c.action is OrderAction.AMEND and c.qty is not None:
            # Conservative overcount: changed pending leaves may add at most
            # this many units, irrespective of the eventual alias disposition.
            if c.symbol not in quantity:raise ValueError('native quantity amendment requires a symbol for its risk envelope')
            quantity[c.symbol]+=c.qty
    loss=fees=initial=maintenance=0.
    for symbol,q in quantity.items():
        if q==0.:continue
        instrument=instruments[symbol];price=instrument.make_price(Decimal(str(ceiling)))
        if number(price)>ceiling:raise ValueError('scenario ceiling must include the actual instrument price tick')
        loss+=q*ceiling
        fees+=2*q*ceiling*max(float(instrument.maker_fee),float(instrument.taker_fee))
        initial+=number(margin_model.calculate_margin_init(instrument,
            instrument.make_qty(Decimal(str(3*q))),price,Decimal(str(config.leverage))))
        maintenance+=number(margin_model.calculate_margin_maint(instrument,position_side_long,
            instrument.make_qty(Decimal(str(q))),price,Decimal(str(config.leverage))))
    rounding_reserve=(len(commands)*4+1)*1e-8
    required=loss+fees+initial+maintenance+rounding_reserve
    if not math.isfinite(required) or config.starting_balance<required:
        raise NativeRiskEnvelopeUnavailable('native margin/liquidation controls are unqualified outside the fully financed predeclared risk envelope')
    return dict(schema='nautilus-financed-envelope-v1',price_ceiling=ceiling,
        worst_lifetime_loss=loss,worst_execution_fees=fees,native_initial_margin_bound=initial,
        native_maintenance_bound=maintenance,currency_rounding_reserve=rounding_reserve,
        required_capital=required,starting_capital=config.starting_balance,
        future_prices_used_for_capital_requirement=False,general_dynamic_margin='UNSUPPORTED_NOT_CERTIFIED')
