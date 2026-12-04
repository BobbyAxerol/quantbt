"""Pure source/quantity/affordability guards before three successor accounts."""
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

import test_public_causality as causal
from tools.q121_runtime.final164.u02_successor import successor_request, FixedLotsWeeklyPolicy
from tools.q121_runtime.pilot164_policy import ENTRY,BUDGET,LOT
from tools.q121_runtime.pilot164_request import make_request


def test_real_source_prefix_band_restores_exact_original_request():
    facts,_=causal._retained_week()
    old=make_request(facts,"funding",retention="audit")
    new=successor_request(old,facts)
    assert replace(new,order_bundle=replace(new.order_bundle,
        instruments=old.order_bundle.instruments)) == old
    assert all(b.upper_price_ticks < 1_000_000 for b in new.order_bundle.instruments)
    changed=replace(facts,perpetual=tuple((at,"999999",close) if at>ENTRY else (at,opening,close)
        for at,opening,close in facts.perpetual))
    assert successor_request(old,changed) == new


def test_fixed_sell_lots_preserves_budget_at_available_limit_and_is_affordable():
    facts,_=causal._retained_week()
    request=successor_request(make_request(facts,"funding",retention="audit"),facts)
    policy=FixedLotsWeeklyPolicy(facts,"funding")
    commands=[]
    context=SimpleNamespace(received_at=ENTRY,submit=commands.append)
    policy._send(context,"entry",1,-1,BUDGET,budget=True)
    command,=commands
    assert (command.demand_unit,command.demand_count,command.price_ticks,command.side) == (
        "lots",5256,380458,-1)
    quantity=Decimal(command.demand_count)*LOT
    limit=Decimal(command.price_ticks)*Decimal("0.01")
    assert quantity*limit <= Decimal(2000) < (quantity+LOT)*limit
    upper=Decimal(request.order_bundle.instruments[1].upper_price_ticks)*Decimal("0.01")
    assert quantity*upper*Decimal("1.0004") < Decimal(20000)
