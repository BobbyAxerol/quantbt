"""Owner-approved finite-price/fixed-lot U02 fixture, not a core change."""
from dataclasses import replace
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from ..pilot164_policy import WeeklyPolicy, LOT, decision_view


def successor_request(request,facts):
    view=decision_view(facts)
    upper=tuple(int((Decimal(view[name])*Decimal("1.25")*100).to_integral_value(
        rounding=ROUND_CEILING)) for name in ("spot_close","perp_close"))
    bindings=tuple(replace(b,upper_price_ticks=upper[b.symbol])
        for b in request.order_bundle.instruments)
    if any(b.lower_price_ticks >= b.upper_price_ticks for b in bindings):
        raise ValueError("invalid fixed prefix band")
    for event in request.order_bundle.opportunities:
        binding=bindings[event.symbol]
        if not binding.lower_price_ticks <= event.price_ticks <= binding.upper_price_ticks:
            raise ValueError("source execution price exceeds frozen prefix band")
    result=replace(request,order_bundle=replace(request.order_bundle,instruments=bindings))
    if replace(result,order_bundle=replace(result.order_bundle,
            instruments=request.order_bundle.instruments)) != request:
        raise ValueError("U02 successor changed fields beyond explicit upper bands")
    return result


class FixedLotsWeeklyPolicy(WeeklyPolicy):
    def _send(self,context,key,symbol,side,count,*,budget=False,reduce=False):
        if budget and side < 0:
            price=self.prices[symbol].get(context.received_at)
            if price is None:
                return
            count=int((Decimal(count)*Decimal("0.00000001")/(Decimal(price)*LOT)).to_integral_value(
                rounding=ROUND_FLOOR))
            budget=False
        return super()._send(context,key,symbol,side,count,budget=budget,reduce=reduce)
