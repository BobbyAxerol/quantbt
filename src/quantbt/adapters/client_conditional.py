"""Declared one-shot client orders driven by received strategy information."""
from dataclasses import dataclass
import json

from ..contracts._shared import canonical_json, content_digest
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

    caller_schema = "quantbt.client-conditional-state.v1"

    def __init__(self, conditions: tuple[ClientConditionalOrderV1, ...]):
        _tuple(conditions, "conditions", ClientConditionalOrderV1, 64)
        for identity in ("command_id", "order_id"):
            if len({getattr(condition.order, identity) for condition in conditions}) != len(conditions):
                raise ValueError(f"conditional orders require unique {identity}")
        self._conditions = conditions
        self._previous: dict[int, int] = {}
        self._submitted: set[int] = set()

    def checkpoint(self) -> bytes:
        """Return bounded caller state for the existing financial checkpoint."""
        return canonical_json({
            "plan": content_digest(self._conditions),
            "previous": sorted(self._previous.items()),
            "submitted": sorted(self._submitted),
        }).encode()

    @classmethod
    def restore(cls, conditions: tuple[ClientConditionalOrderV1, ...], payload: bytes):
        """Restore the exact dormant and emitted intents on a sealed caller state."""
        if type(payload) is not bytes or len(payload) > 16_384:
            raise ValueError("conditional checkpoint requires bounded bytes")
        state = json.loads(payload)
        owner = cls(conditions)
        if (type(state) is not dict or set(state) != {"plan", "previous", "submitted"}
                or state["plan"] != content_digest(conditions)):
            raise ValueError("conditional checkpoint plan mismatch")
        eligible = {condition.order.order_id for condition in conditions}
        previous, submitted = state["previous"], state["submitted"]
        if type(previous) is not list or type(submitted) is not list or max(len(previous), len(submitted)) > len(eligible):
            raise ValueError("invalid conditional checkpoint state bounds")
        for pair in previous:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("invalid conditional checkpoint observation")
            order_id, price = pair
            _integer(order_id, "order_id", high=_I64_MAX)
            _integer(price, "price", 1, _I64_MAX)
            if order_id not in eligible or order_id in owner._previous:
                raise ValueError("invalid conditional checkpoint observation identity")
            owner._previous[order_id] = price
        for order_id in submitted:
            _integer(order_id, "order_id", high=_I64_MAX)
            if order_id not in owner._previous or order_id in owner._submitted:
                raise ValueError("invalid conditional checkpoint submitted identity")
            owner._submitted.add(order_id)
        if owner.checkpoint() != payload:
            raise ValueError("conditional checkpoint requires canonical encoding")
        return owner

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
