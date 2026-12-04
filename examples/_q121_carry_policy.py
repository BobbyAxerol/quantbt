"""Public carry intent policy. All balances, fills and funding are native-owned."""
from bisect import bisect_left, bisect_right
from decimal import Decimal

from quantbt.core.order_execution import OrderExecutionCommand

DAY = 86_400_000_000_000
HOUR = DAY // 24
BASE_COUNTS_PER_LOT = 100_000  # ETH quantum1e-8 versus contract/spot lot0.001.
ENTRY_BUDGET_COUNTS = 2000 * 100_000_000


def validate_params(params):
    if set(params) != {"funding_lookback", "entry_bps"}:
        raise ValueError("P-CARRY requires its two declared parameters")
    lookback, threshold = params["funding_lookback"], params["entry_bps"]
    if (type(lookback) is not int or not 3 <= lookback <= 60 or lookback % 3
            or isinstance(threshold,bool) or not Decimal(0) <= Decimal(str(threshold)) <= Decimal(2)
            or abs(Decimal(str(threshold))*10-(Decimal(str(threshold))*10).to_integral_value()) > Decimal("1e-12")):
        raise ValueError("P-CARRY parameter outside the registered grid")


class CarryPolicy:
    def __init__(self, facts, policies):
        self.facts, self.policies = facts, policies
        self.starts = tuple(p.period.opening_at_ns for p in policies)
        self.rates_at = tuple(at for at,_rate in facts.funding)
        self.rates = tuple(Decimal(rate) for _at,rate in facts.funding)
        self.spot_times = frozenset(at for at,_open,_close in facts.spot)
        self.prices = ({at:opening for at,opening,_close in facts.spot},
            {at:opening for at,opening,_close in facts.perpetual})
        self.next_id = 1
        self.primary_day = self.exit_day = None
        self.hedged_lots_requested = 0
        self.last_hedge_at = None
        self.last_reduce_at = None
        self.exiting = False
        self.decisions = []

    def _intent(self, context, symbol, side, lots, *, budget=False, reduce=False):
        price = self.prices[symbol].get(context.received_at)
        if price is None:
            return False  # No fabricated quote or execution for a missing source open.
        ticks = Decimal(price)*100
        if ticks != ticks.to_integral_value():
            raise ValueError("P-CARRY action open is off its declared price grid")
        identifier = self.next_id
        self.next_id += 1
        context.submit(OrderExecutionCommand(command_id=identifier,action="place",order_id=identifier,
            task_id=identifier,revision_id=1,account=0,symbol=symbol,side=side,style="limit",price_ticks=int(ticks),
            tif="ioc",demand_unit="quote_fee_inclusive" if budget else "lots",
            demand_count=ENTRY_BUDGET_COUNTS if budget else lots,reduce_only=reduce,post_only=False))
        return True

    def _exit(self, context, day, lots, hedge):
        at = context.received_at
        # IOC/zero-latency profile: at most one attempt per leg/frontier. Never
        # infer a filled spot sale from its submitted or accepted quantity.
        surplus_short = max(0, -hedge-lots)
        if surplus_short and self.last_reduce_at != at:
            if self._intent(context,1,1,surplus_short,reduce=True):
                self.last_reduce_at = at
        if surplus_short or self.last_reduce_at == at:
            return
        if lots and self.exit_day != day:
            if hedge and at not in self.prices[1]:
                return  # Do not intentionally sell backing without a hedge quote.
            if self._intent(context,0,-1,lots):
                self.exit_day = day
        if not lots and not hedge:
            self.exiting = False

    def on_order_event(self, context):
        at = context.received_at
        day = (at-HOUR)//DAY*DAY
        # This profile exposes liquidity only at01:00, with zero modeled
        # latency. Received feedback at that same frontier can stage the hedge.
        if at != day+HOUR:
            return
        policy = self.policies[bisect_right(self.starts,at)-1]
        if not policy.period.first_action_at_ns <= at < policy.period.closing_at_ns:
            return
        params = policy.params
        stop = bisect_left(self.rates_at,day)  # Equal-time funding is not a predictor.
        count = params["funding_lookback"]
        if stop < count:
            return
        forecast = sum(self.rates[stop-count:stop],Decimal(0))/count
        threshold = Decimal(str(params["entry_bps"])).quantize(Decimal(".1"))/10_000
        base = context.known_balance_count(0,1)
        hedge = context.known_position_count(0,0)
        if base is None:
            keys = context.observations.known_balance_keys.reshape(-1,2)
            if any(tuple(row) == (0,1) for row in keys):
                raise ValueError("P-CARRY received base count is unrepresentable")
            base = 0
        if hedge is None:
            keys = context.observations.known_position_keys.reshape(-1,2)
            if any(tuple(row) == (0,0) for row in keys):
                raise ValueError("P-CARRY received hedge count is unrepresentable")
            hedge = 0
        lots = base//BASE_COUNTS_PER_LOT
        if hedge > 0:
            raise ValueError("P-CARRY cannot silently repair an unexpected long perpetual")
        self.decisions.append((at,int(base),int(hedge),str(forecast)))
        if (lots or hedge) and forecast <= threshold/2:
            self.exiting = True
        if self.exiting or (not lots and hedge < 0):
            self.exiting = True
            self._exit(context,day,lots,hedge)
            return
        if not lots and not hedge and forecast > threshold and self.primary_day != day and at in self.spot_times:
            self.primary_day = day
            self._intent(context,0,1,0,budget=True)
        if lots:
            remaining = lots+hedge
            # Never stage a duplicate while its original same-time receipt is
            # pending. A later frontier can retry only the actually unhedged lots.
            if remaining > 0 and self.last_hedge_at != at:
                self.last_hedge_at = at
                self._intent(context,1,-1,remaining)
