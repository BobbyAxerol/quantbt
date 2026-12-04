"""Public weekly intent policy; all inventory and postings remain Rust-owned."""
from decimal import Decimal

from quantbt.core.order_execution import OrderExecutionCommand

START = 1641168000000000000
DECISION, ENTRY, EXIT = START+1, START+3_600_000_000_000, 1641776400000000000
END = EXIT+2
HOUR, DAY = 3_600_000_000_000, 86_400_000_000_000
LOT = Decimal("0.0001")
COUNTS_PER_LOT = 10_000
BUDGET = 2000*100_000_000


def decision_view(facts):
    rows = {name:{t:(opening,close) for t,opening,close in getattr(facts,name)} for name in ("spot","perpetual")}
    prior = START-HOUR
    if any(prior not in r for r in rows.values()):
        raise ValueError("exact prior completed candles required")
    rates = tuple((at,rate) for at,rate in facts.funding if at <= DECISION)[-3:]
    if len(rates) != 3:
        raise ValueError("three permitted source rates required")
    return dict(cutoff=DECISION, spot_close=rows["spot"][prior][1], perp_close=rows["perpetual"][prior][1], rates=rates)


class WeeklyPolicy:
    def __init__(self, facts, recipe):
        if recipe not in ("funding","basis","financed_carry"):
            raise ValueError("unregistered pilot recipe")
        self.recipe, self.view = recipe, decision_view(facts)
        self.prices = ({t:o for t,o,_ in facts.spot},{t:o for t,o,_ in facts.perpetual})
        self.sent, self.decisions, self.commands = set(), [], []
        self.next_id = 1

    def _send(self, context, key, symbol, side, count, *, budget=False, reduce=False):
        if key in self.sent or count <= 0:
            return
        price = self.prices[symbol].get(context.received_at)
        if price is None:
            return
        ticks = Decimal(price)*100
        if ticks != ticks.to_integral_value():
            raise ValueError("source action open is off declared price grid")
        self.sent.add(key);identifier = self.next_id;self.next_id += 1
        command = OrderExecutionCommand(command_id=identifier,order_id=identifier,task_id=identifier,
            revision_id=1,action="place",account=0,symbol=symbol,side=side,style="limit",
            price_ticks=int(ticks),tif="ioc",demand_unit="quote_notional" if budget else "lots",
            demand_count=count,reduce_only=reduce,post_only=False)
        self.commands.append((context.received_at,command));context.submit(command)

    def on_order_event(self, context):
        at = context.received_at
        if at not in (DECISION,ENTRY,EXIT):
            return
        base, position = context.known_balance_count(0,1), context.known_position_count(0,0)
        for value,keys,key in ((base,context.observations.known_balance_keys,(0,1)),
                              (position,context.observations.known_position_keys,(0,0))):
            if value is None and any(tuple(row) == key for row in keys.reshape(-1,2)):
                raise ValueError("received quantity is unrepresentable, not zero")
        base, position = base or 0, position or 0
        lots = base//COUNTS_PER_LOT
        self.decisions.append((at,int(base),int(position)))
        if at == DECISION:
            return
        if self.recipe == "funding":
            if at == ENTRY:
                total = sum((Decimal(rate) for _t,rate in self.view["rates"]),Decimal(0))
                if total:
                    self._send(context,"entry",1,-1 if total > 0 else 1,BUDGET,budget=True)
            elif position:
                self._send(context,"exit",1,-1 if position > 0 else 1,abs(position),reduce=True)
            return
        active = Decimal(self.view["perp_close"]) > Decimal(self.view["spot_close"])
        if at == ENTRY and active:
            if not lots and not position:
                self._send(context,"spot_entry",0,1,BUDGET,budget=True)
            if lots+position > 0:
                self._send(context,"hedge_entry",1,-1,lots+position)
        elif at == EXIT:
            # First release actual backing. Only received surplus short can be
            # reduced; submitted/accepted spot quantity never counts as sold.
            surplus = max(0,-position-lots)
            if surplus:
                self._send(context,"hedge_exit",1,1,surplus,reduce=True)
            elif lots:
                self._send(context,"spot_exit",0,-1,lots)
