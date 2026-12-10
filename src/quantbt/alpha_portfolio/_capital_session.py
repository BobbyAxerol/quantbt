"""Capital control bound to one native account and its delivered receipts."""

from __future__ import annotations

from base64 import b64decode, b64encode
from dataclasses import astuple, dataclass
from hashlib import sha256

from ..contracts._shared import ContractError, canonical_json, strict_json
from ..contracts.numeric import checked_count
from ..core.order_execution import OrderExecutionCommand

from ._capital import CapitalController, CapitalIntent, OrderCapitalReceipt
from ._capital_feedback import (
    CommittedCapital, SubmittedCapitalBudget, external_capital_receipts, order_capital_receipts,
)
from ._session import AccountCheckpoint, AccountFrontier, AccountSession


@dataclass(frozen=True, slots=True)
class CapitalFrontier:
    account: AccountFrontier
    committed: CommittedCapital


class CapitalSession:
    """Move claims at native frontiers and take economic effects from the owner."""

    def __init__(self, bound, *, policy_observations=False):
        self._policy_observations = policy_observations
        self.session = AccountSession(bound)
        try:
            opening = bound.market.request.financial.opening_balances[0][2][0]
            self.controller = CapitalController(tuple(alpha for alpha, _ in bound.ownership), opening)
            self._budgets: dict[int, SubmittedCapitalBudget] = {}
            self._frontier: CapitalFrontier | None = None
        except BaseException:
            self.session.close()
            raise

    def _sync(self, account: AccountFrontier) -> CapitalFrontier:
        order = order_capital_receipts(account, self._budgets)
        capital = external_capital_receipts(
            account, self.session.bound.market.capital_events, self.session.bound.physical_account,
        )
        events = sorted((*order, *capital), key=lambda row: row[0])
        for _, receipt in events:
            if type(receipt) is OrderCapitalReceipt:
                self.controller.observe_order_receipt(receipt)
            else:
                self.controller.observe_external_receipt(receipt)
        holds = self.controller.view().holds
        working = {order_id: holds.get((budget.alpha, order_id), 0) // budget.per_lot_count
                   for order_id, budget in self._budgets.items()}
        resources = self.session.capital_resources(
            expected=account, expected_working=working, include_received=self._policy_observations,
        )
        return CapitalFrontier(account, resources)

    def advance(self) -> CapitalFrontier | None:
        if self._frontier is not None:
            raise ContractError("PENDING_DECISION", "session", "resolve the current capital frontier")
        account = self.session.advance()
        if account is not None:
            self._frontier = self._sync(account)
        return self._frontier

    def _require_current(self, expected):
        if self._frontier is None or expected is not self._frontier:
            raise ContractError("STALE_DECISION", "frontier", "expected this session's current capital frontier")

    def apply(self, intents, *, expected: CapitalFrontier, expected_version: int):
        self._require_current(expected)
        intents = tuple(intents)
        if any(type(intent) is not CapitalIntent or intent.kind == "reserve" for intent in intents):
            raise ContractError("INVALID_CAPITAL_INTENT", "intents", "order reserves bind actual submitted commands")
        return self.controller.apply(intents, expected_version=expected_version, resources=expected.committed.resources)

    def submit(self, batches, *, expected: CapitalFrontier, per_lot_budgets=()):
        self._require_current(expected)
        per_lot_budgets = tuple(per_lot_budgets)
        values = dict(per_lot_budgets)
        if len(values) != len(per_lot_budgets):
            raise ContractError("DUPLICATE_ORDER_BUDGET", "orders", "order budget IDs must be unique")
        new = {}
        accepted_batches = []
        locks = self.controller.view().locks
        working_by_id = {row[0]: row for row in expected.committed.working_orders}
        changes = set()
        for alpha, commands in batches:
            accepted = []
            for command in commands:
                if type(command) is not OrderExecutionCommand:
                    raise ContractError("UNSUPPORTED_INTENT", alpha, "expected a native order command")
                if command.action == "place" and not command.reduce_only:
                    per_lot = values.pop(command.order_id, 0)
                    if type(per_lot) is not int or per_lot <= 0:
                        raise ContractError("ORDER_BUDGET_REQUIRED", alpha, "increasing orders require a positive quote budget per lot")
                    if command.order_id in new or command.order_id in self._budgets:
                        raise ContractError("ORDER_OWNERSHIP", alpha, "order ID has already been budgeted")
                    new[command.order_id] = SubmittedCapitalBudget(alpha, command.command_id, command.demand_count, per_lot)
                elif command.action == "amend" and command.order_id in self._budgets:
                    if alpha in locks:
                        raise ContractError("OWNER_LOCKED", alpha, "locked owners can cancel or submit reduce-only orders")
                    budget = self._budgets[command.order_id]
                    hold = self.controller.order_hold(alpha, command.order_id)
                    current = working_by_id.get(command.order_id)
                    if (command.price_ticks is not None or current is None or hold is None or hold.terminal
                            or hold.working != current[3] * budget.per_lot_count or command.order_id in changes
                            or command.demand_count * budget.per_lot_count > hold.working + hold.committed):
                        raise ContractError("ORDER_BUDGET_CHANGE", alpha, "a changed order budget requires a delivered cancel and new order")
                    changes.add(command.order_id)
                elif command.action == "amend" and command.order_id in new:
                    raise ContractError("ORDER_BUDGET_CHANGE", alpha, "a new order must receive its initial report before amendment")
                accepted.append(command)
            accepted_batches.append((alpha, tuple(accepted)))
        if values:
            raise ContractError("ORPHAN_ORDER_BUDGET", "orders", "expected a matching increasing place command")

        intents = tuple(
            CapitalIntent(
                f"native-order-{key}-{row.command_id}", "reserve", row.alpha,
                checked_count(row.lots * row.per_lot_count), order_id=key,
            )
            for key, row in new.items()
        )
        denied = set()

        def apply_capital(validated, commit):
            def submit_allowed(decisions):
                rejected = {row.action_key for row in decisions if row.status != "ACCEPTED"}
                denied.update(intent.order_id for intent in intents if intent.action_key in rejected)
                commit(tuple(command for command in validated if command.order_id not in denied))

            self.controller.apply(
                intents, expected_version=self.controller.view().version, resources=expected.committed.resources,
                _commit=submit_allowed,
            )

        self.session.submit(tuple(accepted_batches), expected=expected.account, _ingress=apply_capital)
        self._budgets.update((key, value) for key, value in new.items() if key not in denied)
        self._frontier = None
        return tuple(order_id for order_id in new if order_id in denied)

    def checkpoint(self, caller_state: bytes = b"") -> AccountCheckpoint:
        if type(caller_state) is not bytes:
            raise TypeError("capital caller state must be immutable bytes")
        control = self.controller.checkpoint()
        payload = canonical_json({
            "schema": "quantbt.mac.capital_session.v1",
            "control": b64encode(control).decode("ascii"),
            "control_sha256": sha256(control).hexdigest(),
            "budgets": tuple((key, astuple(value)) for key, value in sorted(self._budgets.items())),
            "caller": b64encode(caller_state).decode("ascii"),
        }).encode("ascii")
        return self.session.checkpoint(payload)

    @classmethod
    def restore(cls, bound, checkpoint: AccountCheckpoint, *, policy_observations=False) -> tuple[CapitalSession, bytes]:
        session, state = AccountSession.restore(bound, checkpoint)
        try:
            payload = strict_json(state.decode("ascii"))
            if payload["schema"] != "quantbt.mac.capital_session.v1":
                raise ContractError("CHECKPOINT_BINDING", "checkpoint", "invalid capital session schema")
            result = cls.__new__(cls)
            result.session = session
            result._policy_observations = policy_observations
            result.controller = CapitalController.restore(
                b64decode(payload["control"], validate=True), expected_sha256=payload["control_sha256"],
            )
            result._budgets = {key: SubmittedCapitalBudget(*value) for key, value in payload["budgets"]}
            result._frontier = result._sync(session.pending) if session.pending is not None else None
            return result, b64decode(payload["caller"], validate=True)
        except BaseException:
            session.close()
            raise

    @property
    def pending(self) -> CapitalFrontier | None:
        return self._frontier

    def finish(self):
        return self.session.finish()

    def close(self):
        self.session.close()

    def __enter__(self) -> CapitalSession:
        return self

    def __exit__(self, *exception) -> None:
        self.close()
