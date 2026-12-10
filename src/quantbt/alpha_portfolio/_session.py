"""Orchestrate one native account using its delivered decision frontier."""

from __future__ import annotations

from base64 import b64decode, b64encode
from dataclasses import dataclass, field
from hashlib import sha256

from ..backends._financial_callback import dispatch_callback
from ..backends._financial_wfo_ownership import ReusedFinancialCallbackActor, claim_financial_callback_actors
from ..backends.financial_order_adapter import FinancialOrderContext
from ..backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from ..contracts._shared import ContractError, canonical_json, strict_json
from ..core.order_execution import OrderExecutionCommand

from ._binding import FEEDBACK_POLICY, BoundPortfolio, revalidate
from ._capital_feedback import committed_capital


CHECKPOINT_SCHEMA = "quantbt.mac.account_session.v1"


@dataclass(frozen=True, slots=True)
class AccountFrontier:
    root_identity: str
    input_generation: int
    decision_id: int
    event_id: int
    received_at: int
    observations: object = field(repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class AccountCheckpoint:
    wire: bytes = field(repr=False)
    sha256: str
    run_sha256: str


class AccountSession:
    """Own the native session handle and the submitted order ownership index."""

    def __init__(self, bound: BoundPortfolio) -> None:
        bound = revalidate(bound)
        owner = NativeFinancialStreamSessionV2(bound.market.request, feedback_policy=FEEDBACK_POLICY)
        try:
            self._attach(bound, owner)
        except BaseException:
            owner.close()
            raise

    def _attach(self, bound, owner):
        self.bound = bound
        self._owner = owner
        self._symbols = {key: frozenset(symbols) for key, symbols in bound.ownership}
        self._maximum = bound.market.request.financial.order_bundle.profile.maximum_commands_per_callback
        stream = owner.state()
        self._root = stream["root_identity"]
        self._generation = stream["generation"]
        self._orders: dict[int, str] = {}
        self._command_ids: set[int] = set()
        self._pending: AccountFrontier | None = None
        self._drained = False

    def _capture(self, observation) -> AccountFrontier:
        return AccountFrontier(
            self._root, self._generation, observation.decision_id,
            observation.event_id, observation.received_at, observation,
        )

    @property
    def pending(self) -> AccountFrontier | None:
        return self._pending

    @property
    def maximum_commands(self) -> int:
        return self._maximum

    def advance(self) -> AccountFrontier | None:
        if self._pending is not None:
            raise ContractError("PENDING_DECISION", "session", "resolve the delivered decision before advancing")
        if self._drained:
            return None
        observation = self._owner.advance_orders()
        if observation is None:
            self._drained = True
            return None
        self._pending = self._capture(observation)
        return self._pending

    def capital_resources(self, *, expected: AccountFrontier, expected_working, include_received=False):
        if self._pending is None or expected is not self._pending:
            raise ContractError("STALE_DECISION", "frontier", "capital resources require this session's current decision")
        payload = self._owner.capital_resources_at_pending_decision(
            expected.decision_id, expected.event_id, include_received=include_received,
        )
        return committed_capital(self.bound, expected, payload, self._orders, expected_working,
                                 include_received=include_received)

    def submit(
        self,
        batches: tuple[tuple[str, tuple[OrderExecutionCommand, ...]], ...],
        *,
        expected: AccountFrontier,
        _ingress=None,
    ) -> None:
        """Validate the entire scoped batch before submitting it at the native decision."""
        if self._pending is None or expected is not self._pending:
            raise ContractError("STALE_DECISION", "frontier", "submit requires this session's current decision")
        staged_orders = {}
        staged_commands = set()
        commands = []
        for alpha, intents in batches:
            symbols = self._symbols.get(alpha)
            if symbols is None:
                raise ContractError("UNKNOWN_ALPHA", "commands", "command origin is not bound to the account")
            for command in intents:
                if type(command) is not OrderExecutionCommand:
                    raise ContractError("UNSUPPORTED_INTENT", alpha, "expected typed native order commands")
                if command.command_id in staged_commands or command.command_id in self._command_ids:
                    raise ContractError("DUPLICATE_COMMAND", alpha, "command ID has already been submitted")
                if command.action != "cancel" and command.demand_unit != "lots":
                    raise ContractError("UNSUPPORTED_INTENT", alpha, "this portfolio profile accepts native lots")
                owner = staged_orders.get(command.order_id, self._orders.get(command.order_id))
                if command.action == "place":
                    if owner is not None or command.account != self.bound.physical_account or command.symbol not in symbols:
                        raise ContractError("ORDER_OWNERSHIP", alpha, "order ID, account, or instrument conflicts with ownership")
                    staged_orders[command.order_id] = alpha
                elif owner != alpha:
                    raise ContractError("ORDER_OWNERSHIP", alpha, "cancel or amend must address an order of this alpha")
                staged_commands.add(command.command_id)
                commands.append(command)

        if len(commands) > self._maximum:
            raise ContractError("COMMAND_CAPACITY", "commands", "batch exceeds the native callback capacity")
        def commit(selected):
            self._owner.submit_orders(selected)
            self._orders.update((cmd.order_id, staged_orders[cmd.order_id])
                                for cmd in selected if cmd.action == "place")
            self._command_ids.update(cmd.command_id for cmd in selected)

        if _ingress is None:
            commit(tuple(commands))
        else:
            _ingress(tuple(commands), commit)
        self._pending = None

    def finish(self):
        if not self._drained or self._pending is not None:
            raise ContractError("OPEN_DECISION", "session", "finish requires the complete native frontier")
        return self._owner.result(finalize=True)

    def checkpoint(self, caller_state: bytes) -> AccountCheckpoint:
        if type(caller_state) is not bytes:
            raise TypeError("caller_state must be immutable bytes")
        payload = canonical_json({
            "run": self.bound.manifest.run_sha256,
            "orders": tuple(sorted(self._orders.items())),
            "commands": tuple(sorted(self._command_ids)),
            "caller": b64encode(caller_state).decode("ascii"),
            "drained": self._drained,
        }).encode("ascii")
        wire = self._owner.checkpoint(caller_schema=CHECKPOINT_SCHEMA, caller_state=payload)
        return AccountCheckpoint(wire, sha256(wire).hexdigest(), self.bound.manifest.run_sha256)

    @classmethod
    def restore(cls, bound: BoundPortfolio, checkpoint: AccountCheckpoint) -> tuple[AccountSession, bytes]:
        bound = revalidate(bound)
        if type(checkpoint) is not AccountCheckpoint or checkpoint.run_sha256 != bound.manifest.run_sha256:
            raise ContractError("CHECKPOINT_BINDING", "checkpoint", "checkpoint must bind the resolved run")
        owner, caller = NativeFinancialStreamSessionV2.restore(
            bound.market.request, checkpoint.wire, expected_sha256=checkpoint.sha256,
            caller_schema=CHECKPOINT_SCHEMA, feedback_policy=FEEDBACK_POLICY,
        )
        try:
            session = cls.__new__(cls)
            session._attach(bound, owner)
            state = strict_json(caller.decode("ascii"))
            session._load_caller(state)
            observation = owner.pending_decision()
            if observation is not None:
                if session._drained:
                    raise ContractError("CHECKPOINT_BINDING", "checkpoint", "drained session cannot have a pending decision")
                session._pending = session._capture(observation)
            return session, b64decode(state["caller"], validate=True)
        except BaseException:
            owner.close()
            raise

    def _load_caller(self, state):
        good = (
            type(state) is dict and set(state) == {"run", "orders", "commands", "caller", "drained"}
            and state["run"] == self.bound.manifest.run_sha256
            and type(state["orders"]) is list and type(state["commands"]) is list
            and type(state["caller"]) is str
            and type(state["drained"]) is bool
            and all(type(row) is list and len(row) == 2 and type(row[0]) is int
                    and 0 <= row[0] < (1 << 63) and type(row[1]) is str and row[1] in self._symbols
                    for row in state["orders"])
            and all(type(key) is int and 0 <= key < (1 << 64) for key in state["commands"])
        )
        if not good:
            raise ContractError("CHECKPOINT_BINDING", "checkpoint", "invalid ownership state for this run")
        self._orders = dict(state["orders"])
        self._command_ids = set(state["commands"])
        self._drained = state["drained"]
        if len(self._orders) != len(state["orders"]) or len(self._command_ids) != len(state["commands"]):
            raise ContractError("CHECKPOINT_BINDING", "checkpoint", "duplicate order or command in checkpoint")

    def fail_callback(self, error: BaseException) -> None:
        """Discard staged user work and retain evidence from the stopped owner."""
        try:
            self._owner.fail_order_callback()
            self._pending = None
            self._owner.result()
        except BaseException as report_failure:
            error.add_note(f"Financial callback stopped: {type(report_failure).__name__}")
        if self._owner.last_native_result is not None:
            error.quantbt_financial_partial = self._owner.last_native_result

    def close(self) -> None:
        self._owner.close()

    def __enter__(self) -> AccountSession:
        return self

    def __exit__(self, *exception) -> None:
        self.close()


def claim_runtime_actors(strategies: dict[str, object], *, policy=None) -> None:
    """Bind fresh factory instances before a MAC account can open or restore."""
    owners = tuple(strategies)
    actors = tuple(strategies.values())
    if policy is not None:
        actors += (policy,)
    try:
        claim_financial_callback_actors(actors)
    except ReusedFinancialCallbackActor as error:
        if error.actor_index == len(owners):
            raise ContractError(
                "SHARED_CAPITAL_POLICY_STATE", "capital_policy", "factory must return a fresh policy instance",
            ) from error
        raise ContractError(
            "SHARED_STRATEGY_STATE", owners[error.actor_index], "factory must return a fresh strategy instance",
        ) from error
    except TypeError as error:
        raise ContractError(
            "UNSUPPORTED_ACTOR_OWNERSHIP", "factories",
            "factory instances must support weak references; slotted actors can add a __weakref__ slot",
        ) from error


def run_single_alpha(bound: BoundPortfolio):
    """Run one qualified alpha through the existing native feedback contract."""
    bound = revalidate(bound)
    if len(bound.spec.alphas) != 1:
        raise ContractError("SINGLE_ALPHA_REQUIRED", "alphas", "use exactly one alpha for standalone parity")
    alpha, = bound.spec.alphas
    resolved, = bound.strategies
    strategy = resolved.instantiate()
    callback = getattr(strategy, "on_order_event", None)
    if not callable(callback):
        raise ContractError("UNSUPPORTED_STRATEGY", alpha.id, "expected an executable native order callback")
    claim_runtime_actors({alpha.id: strategy})

    with AccountSession(bound) as session:
        while (frontier := session.advance()) is not None:
            context = FinancialOrderContext(frontier.observations, session.maximum_commands)
            try:
                returned = dispatch_callback(strategy, callback, context, None)
                commands = context._finished_commands(returned)
                session.submit(((alpha.id, commands),), expected=frontier)
            except BaseException as error:
                session.fail_callback(error)
                raise
        return session.finish()
