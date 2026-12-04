"""Continuous weekly intents, never a Python financial/account authority."""
from dataclasses import dataclass
from decimal import Decimal

from quantbt.core.order_execution import OrderExecutionCommand
from .campaign164_calendar import SourceIndex, calendar
from .pilot164_policy import COUNTS_PER_LOT, BUDGET
from .pilot164_request import ticks


@dataclass(frozen=True)
class Received:
    available_base: int
    total_base: int
    reserved_quote: int
    reserved_base: int
    position: int
    principal: int


def received(context):
    obs = context.observations
    def balance(currency, bucket):
        value = context.known_balance_count(0, currency, bucket)
        if value is None and any(tuple(k) == (0, currency) for k in obs.known_balance_keys.reshape(-1, 2)):
            raise ValueError("unrepresentable received balance, not zero")
        return 0 if value is None else value
    position = context.known_position_count(0, 0)
    if position is None and any(tuple(k) == (0, 0) for k in obs.known_position_keys.reshape(-1, 2)):
        raise ValueError("unrepresentable received position, not zero")
    base = tuple(balance(1, b) for b in (0, 1, 2))
    return Received(base[0], sum(base), balance(0, 1), base[1], position or 0, balance(0, 3))


class LongWeeklyPolicy:
    def __init__(self, index, recipe, slots=None):
        if recipe not in ("funding", "basis", "financed_carry"):
            raise ValueError("unregistered long recipe")
        self.index, self.recipe = index, recipe
        self.slots = calendar() if slots is None else tuple(slots)
        self.by_decision = {s.decision: s for s in self.slots}
        self.by_entry = {s.entry: s for s in self.slots}
        self.actions = {s.entry for s in self.slots} | {s.exit for s in self.slots}
        self.sent, self.signals, self.commands, self.decisions, self.views = set(), {}, [], [], []
        self.active, self.next_id, self.frontier = None, 1, None
        self.exiting = False

    def _send(self, ctx, campaign, leg, symbol, side, count, *, budget=False, reduce=False):
        # One attempt per declared frontier; only a later weekly frontier can
        # retry a surviving leg with new source liquidity. Never refill here.
        key = campaign, leg, ctx.received_at
        if key in self.sent or count <= 0:
            return
        row = self.index.rows[symbol].get(ctx.received_at)
        if row is None:
            raise ValueError("exact action open missing; no replacement price")
        self.sent.add(key)
        identifier = self.next_id
        self.next_id += 1
        if identifier > 512:
            raise ValueError("registered long order capacity exceeded")
        command = OrderExecutionCommand(command_id=identifier, order_id=identifier, task_id=identifier,
            revision_id=1, action="place", account=0, symbol=symbol, side=side,
            style="limit", price_ticks=ticks(row[0]), tif="ioc",
            demand_unit="quote_notional" if budget else "lots", demand_count=count,
            reduce_only=reduce, post_only=False)
        self.commands.append((ctx.received_at, campaign, leg, command))
        ctx.submit(command)

    def _close(self, ctx, state):
        campaign = self.active
        if self.recipe == "funding":
            if state.position:
                self._send(ctx, campaign, "exit", 1, -1 if state.position > 0 else 1,
                    abs(state.position), reduce=True)
                return False
        else:
            if state.position > 0:
                raise ValueError("unexpected positive basis hedge")
            # Reserved/locked base is still actual inventory, not sold output.
            surplus = max(0, -state.position-state.total_base//COUNTS_PER_LOT)
            if surplus:
                self._send(ctx, campaign, "hedge_exit", 1, 1, surplus, reduce=True)
                return False
            if state.total_base:
                if not state.reserved_base:
                    self._send(ctx, campaign, "spot_exit", 0, -1, state.available_base//COUNTS_PER_LOT)
                return False
        return not (state.total_base or state.position or state.reserved_base or state.reserved_quote)

    def on_order_event(self, context):
        at = context.received_at
        if at in self.by_decision:
            slot = self.by_decision[at]
            if slot.identifier not in self.signals:
                view, identity = self.index.view(at)
                if self.recipe == "funding":
                    total = sum((Decimal(r) for _, r in view["rates"]), Decimal(0))
                    direction = -1 if total > 0 else 1 if total < 0 else 0
                else:
                    direction = int(Decimal(view["perp_close"]) > Decimal(view["spot_close"]))
                self.signals[slot.identifier] = direction
                self.views.append(dict(campaign=slot.identifier, permitted_identity=identity, **view))
            return
        if at not in self.actions:
            return
        state = received(context)
        if self.frontier != at:
            self.frontier, self.exiting = at, self.active is not None
        self.decisions.append((at, context.decision_id, self.active, state.available_base,
            state.total_base, state.position, state.reserved_quote, state.reserved_base, state.principal))
        if self.exiting:
            if not self._close(context, state):
                return
            self.active, self.exiting = None, False
        slot = self.by_entry.get(at)
        if slot is None:
            return
        if slot.identifier not in self.signals:
            raise ValueError("new action precedes its sealed signal")
        direction = self.signals[slot.identifier]
        if not direction:
            return
        if self.recipe == "financed_carry" and state.principal < 1000*100_000_000:
            return
        if self.active is None:
            if state.total_base or state.position or state.reserved_quote or state.reserved_base:
                return
            self.active = slot.identifier
        if self.active != slot.identifier:
            return
        if self.recipe == "funding":
            self._send(context, self.active, "entry", 1, direction, BUDGET, budget=True)
        else:
            if not state.total_base and not state.position:
                self._send(context, self.active, "spot_entry", 0, 1, BUDGET, budget=True)
            surplus = state.total_base//COUNTS_PER_LOT+state.position
            if surplus > 0:
                self._send(context, self.active, "hedge_entry", 1, -1, surplus)
