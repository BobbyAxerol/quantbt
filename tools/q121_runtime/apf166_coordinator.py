"""Per-run policy dispatch and command namespaces; the native owner keeps all money."""
from dataclasses import dataclass, replace

from .apf166_funding import JointCase, funding_events

STRIDE = 1_000_000


@dataclass(frozen=True)
class PolicyBinding:
    name: str
    symbols: tuple[int, ...]
    namespace: int
    budget_currency: int
    budget_count: int

    def __post_init__(self):
        expected = {"carry": ((0, 1), 1, 0), "ta": ((2,), 2, 2)}
        if (type(self.name) is not str or type(self.symbols) is not tuple
                or any(type(s) is not int for s in self.symbols)
                or type(self.namespace) is not int or type(self.budget_currency) is not int
                or self.name not in expected
                or (self.symbols, self.namespace, self.budget_currency) != expected[self.name]
                or type(self.budget_count) is not int or self.budget_count <= 0):
            raise ValueError("explicit disjoint Packet B policy binding required")

    def identifier(self, local):
        if type(local) is not int or not 0 < local < STRIDE:
            raise ValueError("local command/order/task ID exceeds fixed namespace")
        return self.namespace * STRIDE + local

    def lower(self, command):
        from quantbt.core.order_execution import OrderExecutionCommand
        if type(command) is not OrderExecutionCommand:
            raise TypeError("canonical native order command required")
        if command.action == "place" and (command.account != 0 or command.symbol not in self.symbols):
            raise ValueError("policy crossed account/instrument ownership")
        if command.action == "place" and command.demand_unit.startswith("quote"):
            if self.name != "carry" or command.symbol != 0 or command.side != 1:
                raise ValueError("only carry spot entry uses quote-budget sizing")
            if command.demand_unit != "quote_fee_inclusive":
                raise ValueError("carry quote budget must include its declared fee")
            command = replace(command, demand_count=min(command.demand_count, self.budget_count))
        identities = dict(command_id=self.identifier(command.command_id), order_id=self.identifier(command.order_id))
        if command.task_id is not None:
            identities["task_id"] = self.identifier(command.task_id)
        return replace(command, **identities)


class PolicyContext:
    """Received-state facade, not a virtual balance, position or execution cache."""
    def __init__(self, native_context, binding):
        self._native, self.binding = native_context, binding

    @property
    def received_at(self):
        return self._native.received_at

    @property
    def decision_id(self):
        return self._native.decision_id

    @property
    def observations(self):
        return self._native.observations

    def known_balance_count(self, account, currency, bucket=0):
        return self._native.known_balance_count(account, currency, bucket)

    def known_position_count(self, account, instrument):
        return self._native.known_position_count(account, instrument)

    def submit(self, command):
        self._native.submit(self.binding.lower(command))


class JointCoordinator:
    """Carry-first priority, one shared callback budget; no extra execution pass.

    Policies must be freshly constructed for this run. This source dispatch
    primitive is not a native capability attestation. The eventual replay
    builder must qualify the fill-relative bridge before attaching a TA policy.
    """
    def __init__(self, case, *, carry_factory, ta_factory=None, native_ta_request=None):
        if type(case) is not JointCase:
            raise TypeError("qualified case required")
        caps = case.entry_caps
        if ta_factory is not None and native_ta_request is not None:
            raise ValueError("TA has one authority, never a Python policy plus native controller")
        native_ta = native_ta_request is not None
        if native_ta:
            from quantbt.core.order_bar_controller import CONFIGURE_KINDS, validate_request
            if not validate_request(native_ta_request):
                raise ValueError("native TA request has no admitted controller")
            config = next(e for e in native_ta_request.carry_bundle.events if e.kind in CONFIGURE_KINDS)
            if config.payload[4] != caps["ta_usd"] * 10**8:
                raise ValueError("native controller and joint case TA cap differ")
            if config.payload[5] != 2 * STRIDE:
                raise ValueError("native TA IDs must match the disjoint coordinator namespace")
            if (native_ta_request.order_bundle.started_at != case.opening_at_ns
                    or native_ta_request.accounts != (0,) or native_ta_request.reporting_currency != 0
                    or native_ta_request.opening_positions or native_ta_request.opening_reservations
                    or native_ta_request.opening_transfer_claims
                    or native_ta_request.opening_balances != ((0, 0, (20_000 * 10**8, 0, 0, 0, 0, 0, 0)),)):
                raise ValueError("joint request must preserve one 20000USDT/zeroUSD opening account")
            events = {event.event_id: event for event in native_ta_request.carry_bundle.events}
            if any(events.get(event.event_id) != event for event in funding_events(case)):
                raise ValueError("joint native request lacks the matched finite reserve conversion")
        if caps["ta_usd"] and ta_factory is None and not native_ta:
            raise ValueError("TA fill-relative/intrabar policy must be provided")
        if not caps["ta_usd"] and (ta_factory is not None or native_ta):
            raise ValueError("cash/control case must not stage a TA policy")
        self.case = case
        bindings = [PolicyBinding("carry", (0, 1), 1, 0, caps["carry_usdt"] * 10**8)]
        factories = [carry_factory]
        if caps["ta_usd"] and not native_ta:
            bindings.append(PolicyBinding("ta", (2,), 2, 2, caps["ta_usd"] * 10**8))
            factories.append(ta_factory)
        self.policies = tuple((b, f()) for b, f in zip(bindings, factories))
        if len({id(p) for _, p in self.policies}) != len(self.policies):
            raise ValueError("policies cannot share mutable state")

    def on_order_event(self, context):
        for binding, policy in self.policies:
            policy.on_order_event(PolicyContext(context, binding))
