"""Declared one-shot client orders driven by received strategy information."""
from dataclasses import dataclass

from ..contracts.information import InformationKeyV1
from ..core.order_execution import OrderExecutionCommand, _I64_MAX, _I64_MIN, _choice, _integer, _tuple


@dataclass(frozen=True, slots=True, kw_only=True)
class ClientConditionalOrderV1:
    key: InformationKeyV1
    order: OrderExecutionCommand
    starts_at: int
    expires_at: int
    trigger_ticks: int
    direction: str
    activation: str

    def __post_init__(self):
        if (type(self.key) is not InformationKeyV1 or self.key.kind != "trigger_price"
                or self.key.clock_role != "strategy_information" or "client" not in self.key.actors):
            raise ValueError("conditional order requires an explicit client trigger price key")
        if type(self.order) is not OrderExecutionCommand or self.order.action != "place":
            raise ValueError("conditional order requires an exact place command")
        _integer(self.starts_at, "starts_at", _I64_MIN, _I64_MAX)
        _integer(self.expires_at, "expires_at", _I64_MIN, _I64_MAX)
        if self.starts_at >= self.expires_at:
            raise ValueError("conditional order requires an ordered active window")
        _integer(self.trigger_ticks, "trigger_ticks", 1, _I64_MAX)
        _choice(self.direction, "direction", ("up", "down"))
        _choice(self.activation, "activation", ("touch", "cross"))


class ClientConditionalOrdersV1:
    """One run's dormant intents, dispatched through the existing strategy callback.

    Touch can activate on the first eligible sample. Cross requires a preceding
    eligible sample on the other side of the threshold. A gap clears comparison
    state. Submitted intents remain latched through unknown or rejected outcomes.
    """

    def __init__(self, conditions: tuple[ClientConditionalOrderV1, ...]):
        _tuple(conditions, "conditions", ClientConditionalOrderV1, 64)
        for identity in ("command_id", "order_id"):
            if len({getattr(condition.order, identity) for condition in conditions}) != len(conditions):
                raise ValueError(f"conditional orders require unique {identity}")
        self._conditions = conditions
        self._previous: dict[int, int] = {}
        self._submitted: set[int] = set()

    def on_order_event(self, context) -> tuple[OrderExecutionCommand, ...]:
        """Stage triggered commands. The financial owner admits their actual orders."""
        commands = []
        for condition in self._conditions:
            order_id = condition.order.order_id
            if order_id in self._submitted or not condition.starts_at <= context.received_at < condition.expires_at:
                continue
            observation = context.information(condition.key)
            if observation.value is None or observation.selected.economic_ns < condition.starts_at:
                self._previous.pop(order_id, None)
                continue
            price = int(observation.value)
            before = self._previous.get(order_id)
            self._previous[order_id] = price
            if condition.direction == "up":
                reached = price >= condition.trigger_ticks
                crossed = before is not None and before < condition.trigger_ticks
            else:
                reached = price <= condition.trigger_ticks
                crossed = before is not None and before > condition.trigger_ticks
            if reached and (condition.activation == "touch" or crossed):
                commands.append(condition.order)
                self._submitted.add(order_id)
        return tuple(commands)
