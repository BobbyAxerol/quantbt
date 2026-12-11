"""Receipt-bound control of capital claims on one existing physical account."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from threading import RLock
from types import MappingProxyType

from ..contracts._shared import ContractError, canonical_json, require_digest, strict_json
from ..contracts.numeric import checked_count
from .spec import _identifier

_ACTIONS = ("grant", "recall", "reallocate", "set_mandate", "lock", "unlock", "reserve")
_WORKING = ("accepted", "working", "partial")
_TERMINAL = ("filled", "canceled", "cancelled", "rejected", "expired")
_MAX_ACTIONS_PER_FRONTIER = 64
_MAX_CHECKPOINT_BYTES = 1_048_576
_CHECKPOINT_SCHEMA = "quantbt.mac.capital-control.v1"


def _count(value, path, *, signed=False):
    if type(value) is not int or (not signed and value < 0):
        raise ContractError("INVALID_COUNT", path, "expected an exact int64 count with the declared sign")
    return checked_count(value)


def _id(value, path):
    if type(value) is int and 0 <= value < 1 << 64:
        return value
    return _identifier(value, path)


@dataclass(frozen=True, slots=True)
class CapitalIntent:
    action_key: int | str
    kind: str
    alpha: str
    count: int = 0
    allow_partial: bool = False
    target_alpha: str | None = None
    order_id: int | str | None = None

    def __post_init__(self):
        _id(self.action_key, "intent.action_key")
        _identifier(self.alpha, "intent.alpha")
        _count(self.count, "intent.count")
        if type(self.kind) is not str or self.kind not in _ACTIONS:
            raise ContractError("INVALID_CAPITAL_INTENT", "intent.kind", "expected a supported capital intent")
        if type(self.allow_partial) is not bool:
            raise ContractError("INVALID_CAPITAL_INTENT", "intent.allow_partial", "expected an exact boolean")
        if self.kind == "reallocate":
            _identifier(self.target_alpha, "intent.target_alpha")
            if self.target_alpha == self.alpha:
                raise ContractError("INVALID_CAPITAL_INTENT", "intent.target_alpha", "reallocation requires another owner")
        elif self.target_alpha is not None:
            raise ContractError("INVALID_CAPITAL_INTENT", "intent.target_alpha", "target owner is for reallocation")
        if self.kind == "reserve":
            _id(self.order_id, "intent.order_id")
        elif self.order_id is not None:
            raise ContractError("INVALID_CAPITAL_INTENT", "intent.order_id", "order ID is for reservation")
        if self.kind in ("lock", "unlock") and self.count:
            raise ContractError("INVALID_CAPITAL_INTENT", "intent.count", "lock and unlock carry no amount")


@dataclass(frozen=True, slots=True)
class CapitalResources:
    """Observed resources. Omitted owner-margin rows are authoritative zero entries."""

    frontier_id: int | str
    available_count: int
    headroom_count: int | None
    owner_margin: tuple[tuple[str, int], ...]
    pending_owner: tuple[str, ...] = ()

    def __post_init__(self):
        _id(self.frontier_id, "resources.frontier_id")
        _count(self.available_count, "resources.available_count")
        if self.headroom_count is not None:
            _count(self.headroom_count, "resources.headroom_count", signed=True)
        margins = []
        for owner, count in self.owner_margin:
            _identifier(owner, "resources.owner_margin")
            margins.append((owner, _count(count, "resources.owner_margin")))
        pending = tuple(_identifier(owner, "resources.pending_owner") for owner in self.pending_owner)
        if len(dict(margins)) != len(margins) or len(set(pending)) != len(pending):
            raise ContractError("DUPLICATE_OWNER", "resources", "resource owner rows must be unique")
        object.__setattr__(self, "owner_margin", tuple(sorted(margins)))
        object.__setattr__(self, "pending_owner", tuple(sorted(pending)))

    @property
    def available_headroom(self):
        return 0 if self.headroom_count is None else max(0, min(self.available_count, self.headroom_count))


@dataclass(frozen=True, slots=True)
class OrderCapitalReceipt:
    receipt_id: int | str
    alpha: str
    order_id: int | str
    kind: str
    working: int
    committed: int

    def __post_init__(self):
        _id(self.receipt_id, "receipt.receipt_id")
        _identifier(self.alpha, "receipt.alpha")
        _id(self.order_id, "receipt.order_id")
        _count(self.working, "receipt.working")
        _count(self.committed, "receipt.committed")
        if type(self.kind) is not str or self.kind not in (*_WORKING, *_TERMINAL):
            raise ContractError("INVALID_CAPITAL_RECEIPT", "receipt.kind", "expected a qualified order status")
        if self.kind in _TERMINAL and self.working:
            raise ContractError("INVALID_CAPITAL_RECEIPT", "receipt.working", "terminal receipt has no working remainder")


@dataclass(frozen=True, slots=True)
class ExternalCapitalReceipt:
    receipt_id: int | str
    frontier_id: int | str
    signed_count: int

    def __post_init__(self):
        _id(self.receipt_id, "receipt.receipt_id")
        _id(self.frontier_id, "receipt.frontier_id")
        _count(self.signed_count, "receipt.signed_count", signed=True)
        if not self.signed_count:
            raise ContractError("INVALID_CAPITAL_RECEIPT", "receipt.signed_count", "external cash must be a nonzero posting")


@dataclass(frozen=True, slots=True)
class CapitalDecision:
    action_key: int | str
    kind: str
    alpha: str
    frontier_id: int | str
    requested_count: int
    accepted_count: int
    status: str
    reason: str
    before_version: int
    after_version: int


@dataclass(frozen=True, slots=True)
class CapitalView:
    version: int
    treasury: int
    claims: Mapping
    mandates: Mapping
    locks: frozenset[str]
    holds: Mapping
    root_residual_count: int | None = None


@dataclass(frozen=True, slots=True)
class _OrderHold:
    working: int
    committed: int = 0
    terminal: bool = False


@dataclass(slots=True)
class _State:
    version: int
    treasury: int
    claims: dict
    mandates: dict
    locks: set
    orders: dict
    external_net: int = 0

    def copy(self):
        return replace(self, claims=dict(self.claims), mandates=dict(self.mandates),
                       locks=set(self.locks), orders=dict(self.orders))

    def working(self, alpha):
        return sum(hold.working for (owner, _), hold in self.orders.items() if owner == alpha)


class CapitalController:
    """Control subledger. Native execution retains authority over all financial postings."""

    def __init__(self, owners: tuple[str, ...], opening_count: int):
        if type(owners) is not tuple or not owners:
            raise ContractError("INVALID_FIELDS", "owners", "expected a nonempty ordered owner tuple")
        for owner in owners:
            _identifier(owner, "owners")
        if len(set(owners)) != len(owners):
            raise ContractError("DUPLICATE_OWNER", "owners", "owner priority must be unique")
        _count(opening_count, "opening_count")
        self._owners = owners
        self._priority = {owner: priority for priority, owner in enumerate(owners)}
        self._opening = opening_count
        self._state = _State(0, opening_count, dict.fromkeys(owners, 0), dict.fromkeys(owners, opening_count), set(), {})
        self._decisions = {}
        self._receipts = {}
        self._frontiers = {}
        self._lock = RLock()

    def _require_owner(self, owner):
        if owner not in self._priority:
            raise ContractError("UNKNOWN_OWNER", "alpha", "owner is not bound to this controller")

    def view(self, *, authoritative_root_count=None):
        if authoritative_root_count is not None:
            _count(authoritative_root_count, "authoritative_root_count", signed=True)
        with self._lock:
            state = self._state
            residual = None if authoritative_root_count is None else authoritative_root_count - (
                state.treasury + sum(state.claims.values()))
            return CapitalView(state.version, state.treasury, MappingProxyType(dict(state.claims)),
                               MappingProxyType(dict(state.mandates)), frozenset(state.locks),
                               MappingProxyType({key: hold.working for key, hold in state.orders.items() if hold.working}),
                               residual)

    @property
    def decisions(self):
        with self._lock:
            return tuple(decision for _, decision in self._decisions.values())

    def order_hold(self, alpha, order_id):
        self._require_owner(alpha)
        with self._lock:
            return self._state.orders.get((alpha, order_id))

    def allows_increase(self, alpha, count=0, *, resources=None, reduce_only=False):
        _identifier(alpha, "alpha")
        self._require_owner(alpha)
        _count(count, "count")
        if type(reduce_only) is not bool:
            raise ContractError("INVALID_FIELDS", "reduce_only", "expected an exact boolean")
        with self._lock:
            state = self._state
            if reduce_only:
                return True
            if alpha in state.locks:
                return False
            if resources is None:
                return count == 0
            self._validate_resources(resources)
            budget = self._frontier_budget(resources)
            margin = dict(resources.owner_margin).get(alpha, 0)
            if resources.headroom_count is None:
                return False
            own = min(state.claims[alpha], state.mandates[alpha]) - margin - state.working(alpha)
            return count <= min(own, budget)

    def _validate_resources(self, resources):
        if type(resources) is not CapitalResources:
            raise ContractError("INVALID_FIELDS", "resources", "expected a typed resource observation")
        for owner in (*dict(resources.owner_margin), *resources.pending_owner):
            self._require_owner(owner)

    def _frontier_budget(self, resources):
        latest = next(reversed(self._frontiers), None)
        frontier = resources.frontier_id
        if latest is not None and frontier != latest and (frontier in self._frontiers
                or (type(frontier) is int and type(latest) is int and frontier < latest)):
            raise ContractError("STALE_RESOURCE_FRONTIER", "resources.frontier_id", "resource frontier has already advanced")
        known, used, _ = self._frontiers.get(frontier, (resources, 0, 0))
        if known != resources:
            raise ContractError("STALE_RESOURCE_FRONTIER", "resources.frontier_id", "resource facts changed at a bound frontier")
        return max(0, resources.available_headroom - used)

    def apply(self, intents, *, expected_version, resources, _commit=None):
        _count(expected_version, "expected_version")
        values = tuple(intents)
        self._validate_resources(resources)
        with self._lock:
            batch = {}
            for intent in values:
                if type(intent) is not CapitalIntent:
                    raise ContractError("INVALID_CAPITAL_INTENT", "intent", "expected a typed capital intent")
                self._require_owner(intent.alpha)
                if intent.target_alpha is not None:
                    self._require_owner(intent.target_alpha)
                prior = self._decisions.get(intent.action_key, (batch.get(intent.action_key), None))[0]
                if prior is not None and prior != intent:
                    raise ContractError("DUPLICATE_INTENT_CONFLICT", "intent.action_key", "action key already binds another payload")
                batch[intent.action_key] = intent

            ordered = sorted(batch.values(), key=lambda intent: self._priority[intent.alpha])
            pending = [intent for intent in ordered if intent.action_key not in self._decisions]
            if not pending:
                decisions = tuple(self._decisions[intent.action_key][1] for intent in ordered)
                if _commit is not None:
                    _commit(decisions)
                return decisions
            if expected_version != self._state.version:
                raise ContractError("STALE_STATE_VERSION", "expected_version", "capital state has advanced",
                                    details={"actual": self._state.version})
            budget = self._frontier_budget(resources)
            _, used, historical_actions = self._frontiers.get(resources.frontier_id, (resources, 0, 0))
            action_count = historical_actions + len(pending)
            if action_count > _MAX_ACTIONS_PER_FRONTIER:
                raise ContractError("CAPITAL_ACTION_LIMIT", "resources.frontier_id", "capital action budget exhausted")

            state = self._state.copy()
            fresh = {}
            for intent in pending:
                decision, spent = self._execute(state, intent, resources, budget)
                budget -= spent
                used += spent
                fresh[intent.action_key] = (intent, decision)
            decisions = tuple((fresh.get(intent.action_key) or self._decisions[intent.action_key])[1]
                              for intent in ordered)
            if _commit is not None:
                _commit(decisions)
            self._state = state
            self._decisions.update(fresh)
            self._frontiers[resources.frontier_id] = (resources, used, action_count)
            return decisions

    @staticmethod
    def _execute(state, intent, resources, budget):
        owner, kind, requested = intent.alpha, intent.kind, intent.count
        before = state.version
        accepted, spent, status, reason = 0, 0, "ACCEPTED", "OK"
        changed = False
        if kind in ("lock", "unlock"):
            changed = (owner in state.locks) != (kind == "lock")
            if kind == "lock":
                state.locks.add(owner)
            else:
                state.locks.discard(owner)
        elif kind == "set_mandate":
            target = max(state.mandates[owner], max(0, state.treasury + sum(state.claims.values())))
            if requested > target:
                status, reason = "REJECTED", "PARENT_MANDATE"
            else:
                accepted = requested
                changed = state.mandates[owner] != requested
                state.mandates[owner] = requested
        else:
            claim = state.claims[owner]
            target = intent.target_alpha
            key = (owner, intent.order_id)
            margin = dict(resources.owner_margin).get(owner, 0)
            cap = 0
            if kind == "grant":
                cap = min(state.treasury, state.mandates[owner] - claim)
            elif kind == "reserve" and (owner in state.locks or key in state.orders):
                status = "REJECTED"
                reason = "OWNER_LOCKED" if owner in state.locks else "ORDER_ALREADY_RESERVED"
            elif kind in ("recall", "reallocate") and owner in resources.pending_owner:
                status, reason = "WAIT", "PENDING_OWNER_RECEIPT"
            elif resources.headroom_count is None:
                status, reason = "WAIT", "RESOURCE_UNAVAILABLE"
            else:
                owner_limit = min(claim, state.mandates[owner]) if kind == "reserve" else claim
                cap = min(budget, owner_limit - margin - state.working(owner))
                if kind == "reallocate":
                    cap = min(cap, state.mandates[target] - state.claims[target])

            if status == "ACCEPTED":
                if requested <= cap or requested == 0:
                    accepted = requested
                elif intent.allow_partial and cap > 0:
                    accepted, status, reason = cap, "PARTIAL", "RESOURCE_LIMIT"
                else:
                    status = "WAIT" if kind in ("recall", "reallocate") else "REJECTED"
                    reason = "RESOURCE_LIMIT"
            if accepted:
                changed = True
                if kind == "grant":
                    state.treasury -= accepted
                    state.claims[owner] += accepted
                elif kind == "reserve":
                    state.orders[key] = _OrderHold(accepted)
                    spent = accepted
                else:
                    state.claims[owner] -= accepted
                    if kind == "recall":
                        state.treasury += accepted
                    else:
                        state.claims[target] += accepted
                    spent = accepted
        if changed:
            state.version += 1
        return CapitalDecision(intent.action_key, kind, owner, resources.frontier_id, requested, accepted, status,
                               reason, before, state.version), spent

    def _new_receipt(self, receipt):
        previous = self._receipts.get(receipt.receipt_id)
        if previous is not None and previous != receipt:
            raise ContractError("DUPLICATE_RECEIPT_CONFLICT", "receipt.receipt_id", "receipt ID already binds another payload")
        return previous is None

    def observe_order_receipt(self, receipt):
        if type(receipt) is not OrderCapitalReceipt:
            raise ContractError("INVALID_CAPITAL_RECEIPT", "receipt", "expected an actual order authority receipt")
        self._require_owner(receipt.alpha)
        with self._lock:
            if not self._new_receipt(receipt):
                return receipt
            key = (receipt.alpha, receipt.order_id)
            current = self._state.orders.get(key)
            if (current is None or current.terminal or receipt.committed < current.committed
                    or receipt.working + receipt.committed > current.working + current.committed):
                raise ContractError("INVALID_CAPITAL_RECEIPT", "receipt", "receipt conflicts with working or committed authority")
            if receipt.kind == "rejected" and receipt.committed != current.committed:
                raise ContractError("INVALID_CAPITAL_RECEIPT", "receipt", "a rejection cannot commit new resources")
            new = _OrderHold(receipt.working, receipt.committed, receipt.kind in _TERMINAL)
            if current != new:
                self._state.orders[key] = new
                self._state.version += 1
            self._receipts[receipt.receipt_id] = receipt
            return receipt

    def observe_external_receipt(self, receipt):
        if type(receipt) is not ExternalCapitalReceipt:
            raise ContractError("INVALID_CAPITAL_RECEIPT", "receipt", "expected a signed actual cash posting")
        with self._lock:
            if not self._new_receipt(receipt):
                return receipt
            state = self._state
            treasury = state.treasury + receipt.signed_count
            external = state.external_net + receipt.signed_count
            _count(treasury, "treasury", signed=True)
            _count(external, "external_net", signed=True)
            _count(self._opening + external, "root_claims", signed=True)
            state.treasury, state.external_net = treasury, external
            state.version += 1
            self._receipts[receipt.receipt_id] = receipt
            return receipt

    def checkpoint(self):
        with self._lock:
            state = self._state
            payload = canonical_json({
                "schema": _CHECKPOINT_SCHEMA, "owners": self._owners, "opening_count": self._opening,
                "version": state.version, "treasury": state.treasury, "external_net": state.external_net,
                "claims": state.claims, "mandates": state.mandates, "locks": sorted(state.locks),
                "orders": [(alpha, order, asdict(hold)) for (alpha, order), hold in state.orders.items()],
                "decisions": [(asdict(intent), asdict(decision)) for intent, decision in self._decisions.values()],
                "receipts": [("order" if type(receipt) is OrderCapitalReceipt else "external", asdict(receipt))
                             for receipt in self._receipts.values()],
                "frontiers": [(asdict(resources), used, actions) for resources, used, actions in self._frontiers.values()],
            }).encode("utf-8")
            if len(payload) > _MAX_CHECKPOINT_BYTES:
                raise ContractError("CAPITAL_CHECKPOINT_LIMIT", "checkpoint", "capital checkpoint exceeds the supported limit")
            return payload

    @classmethod
    def restore(cls, packet, *, expected_sha256):
        checksum = require_digest(expected_sha256, "checkpoint.sha256")
        if (type(packet) is not bytes or len(packet) > _MAX_CHECKPOINT_BYTES
                or sha256(packet).hexdigest() != checksum):
            raise ContractError("CAPITAL_CHECKPOINT_MISMATCH", "checkpoint", "expected bounded bytes with the pinned digest")
        try:
            payload = strict_json(packet.decode("utf-8"))
            if payload["schema"] != _CHECKPOINT_SCHEMA:
                raise ValueError("unsupported capital checkpoint schema")
            saved = cls(tuple(payload["owners"]), payload["opening_count"])
            saved._load_checkpoint(payload)
            if saved.checkpoint() != packet:
                raise ValueError("capital checkpoint is not canonical")
            return saved
        except (TypeError, ValueError, KeyError, AttributeError, RecursionError) as error:
            raise ContractError("CAPITAL_CHECKPOINT_MISMATCH", "checkpoint", str(error)) from error

    def _load_checkpoint(self, payload):
        state = self._state
        state.version = _count(payload["version"], "version")
        state.treasury = _count(payload["treasury"], "treasury", signed=True)
        state.external_net = _count(payload["external_net"], "external_net", signed=True)
        for name in ("claims", "mandates"):
            amounts = payload[name]
            if type(amounts) is not dict or amounts.keys() != self._priority.keys():
                raise ValueError(f"checkpoint {name} do not bind to the exact owners")
            setattr(state, name, {owner: _count(count, name) for owner, count in amounts.items()})
        if state.treasury + sum(state.claims.values()) != _count(self._opening + state.external_net, "root_claims", signed=True):
            raise ValueError("checkpoint violates claim conservation")
        state.locks = set(payload["locks"])
        for owner in state.locks:
            self._require_owner(owner)
        for alpha, order, data in payload["orders"]:
            self._require_owner(alpha)
            _id(order, "order_id")
            hold = _OrderHold(**data)
            _count(hold.working, "working")
            _count(hold.committed, "committed")
            key = alpha, order
            if key in state.orders or type(hold.terminal) is not bool or (hold.terminal and hold.working):
                raise ValueError("checkpoint has invalid order holds")
            state.orders[key] = hold
        for data, value in payload["decisions"]:
            intent = CapitalIntent(**data)
            self._require_owner(intent.alpha)
            if intent.target_alpha is not None:
                self._require_owner(intent.target_alpha)
            result = CapitalDecision(**value)
            if (intent.action_key in self._decisions or result.action_key != intent.action_key
                    or result.kind != intent.kind or result.alpha != intent.alpha
                    or result.requested_count != intent.count
                    or not 0 <= result.accepted_count <= intent.count
                    or not 0 <= result.before_version <= result.after_version <= state.version
                    or result.after_version - result.before_version > 1
                    or result.status not in ("ACCEPTED", "PARTIAL", "WAIT", "REJECTED")):
                raise ValueError("checkpoint has an invalid capital decision")
            self._decisions[intent.action_key] = intent, result
        observed_external = 0
        for kind, data in payload["receipts"]:
            receipt_type = {"order": OrderCapitalReceipt, "external": ExternalCapitalReceipt}[kind]
            receipt = receipt_type(**data)
            if not self._new_receipt(receipt):
                raise ValueError("checkpoint has duplicate receipts")
            if type(receipt) is OrderCapitalReceipt:
                self._require_owner(receipt.alpha)
                if (receipt.alpha, receipt.order_id) not in state.orders:
                    raise ValueError("checkpoint receipt has no corresponding order reservation")
            else:
                observed_external += receipt.signed_count
            self._receipts[receipt.receipt_id] = receipt
        if observed_external != state.external_net:
            raise ValueError("checkpoint external treasury changes must match observed receipts")
        for data, used, actions in payload["frontiers"]:
            resources = CapitalResources(**data)
            self._validate_resources(resources)
            _count(used, "used")
            _count(actions, "frontier actions")
            if (resources.frontier_id in self._frontiers or used > resources.available_headroom
                    or not 1 <= actions <= _MAX_ACTIONS_PER_FRONTIER):
                raise ValueError("checkpoint has invalid frontier resources")
            self._frontiers[resources.frontier_id] = resources, used, actions
