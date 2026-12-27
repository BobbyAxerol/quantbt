"""Owner binding for native scheduled orders, bracket trees and maintenance.

The only ledger is the one in the financial request. This module does not
construct fills, net pending orders, reserve money or prorate portfolio IM.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from ..contracts._shared import content_digest
from ..core.financial_execution_binding import prepare_financial_binding
from ..core.financial_hedge import hedge_setup
from ..core.financial_transport import FinancialExecutionRequestV1
from ..core.order_algorithms import AlgorithmBracket, ActualFillBracket
from ..core.order_execution import OrderExecutionBundle
from ..core.order_maintenance import HEDGE_KIND, KIND
from ._reduction_rights import opening_books, reduction_limits
from ._owned_readback import SharedOrderResultV1, allocate


@dataclass(frozen=True, slots=True)
class _Root:
    first: int
    last: int
    task: int
    symbol: int
    key: tuple[int, int, str]  # account, instrument, position side
    owner: str | None
    forced: bool


def _owners(rows, width):
    if type(rows) is not tuple or any(
        type(row) is not tuple
        or len(row) != width
        or type(row[-1]) is not str
        or not row[-1].strip()
        or row[-1].strip() != row[-1]
        or any(type(key) is not int or key < 0 for key in row[:-1])
        for row in rows
    ):
        raise ValueError("bind immutable integer IDs and nonempty alpha names")
    result = {row[:-1]: row[-1] for row in rows}
    if len(result) != len(rows):
        raise ValueError("duplicate owner binding")
    return result


def _bind(component, commands, openings, splits, mandates, reduction_policy):
    if (
        type(mandates) is not tuple
        or any(type(i) is not int or i < 0 for i in mandates)
        or len(set(mandates)) != len(mandates)
    ):
        raise ValueError("bind each pooled mandate command exactly once")
    if type(reduction_policy) is not str or reduction_policy not in (
        "opening_only", "received_fills_v1", "received_release_v1", "received_release_v2",
    ):
        raise ValueError("unsupported reduction policy")
    pending = set(mandates)
    budgets = defaultdict(int)
    reductions, maxima = {}, {}
    book = component.order_bundle
    if (
        component.retention != "audit"
        or component.operations
        or type(book) is not OrderExecutionBundle
        or component.admission != "model_proposal"
        or component.product_bundle is not None
        or book.initial_risk is None
        or component.risk_request is None
    ):
        raise ValueError("owned orders require audited native order risk without external postings")
    bindings = {item.symbol: item.instrument for item in book.instruments}
    if (
        len(bindings) != len(book.instruments)
        or len(set(bindings.values())) != len(bindings)
        or set(bindings.values()) != set(range(len(component.instruments)))
        or any(item.kind != "position" for item in book.instruments)
        or any(item.product != "linear" for item in component.instruments)
    ):
        raise ValueError("bind each linear position instrument to exactly one native symbol")

    sides = {}
    hedge = set()
    for marker in hedge_setup(component):
        account, symbol, *pairs = marker.payload
        hedge.add((account, symbol))
        for order, code in zip(pairs[::2], pairs[1::2], strict=True):
            sides[account, symbol, order] = {1: "long", 2: "short"}[code]
    owners = defaultdict(set)
    directions = defaultdict(set)
    exclusive = set()
    initial = {}
    for account, instrument, lots, *_ in component.opening_positions:
        key = (account, instrument, "net")
        owner = openings.pop((account, instrument), None)
        parts = splits.pop((account, instrument), None)
        if (owner is None) == (parts is None) or key in initial or sides:
            raise ValueError("bind a sole owner or explicit splits for each opening NET position")
        if parts is None:
            parts = {owner: lots}
        elif sum(parts.values()) != lots or any(n * lots <= 0 for n in parts.values()):
            raise ValueError("opening splits must conserve the signed NET position without offsets")
        initial[key] = parts
        owners[key].update(parts)
        if lots:
            directions[key].add(1 if lots > 0 else -1)
    roots = {}
    command_ranges = []

    def consume(command_id, count=0):
        owner = commands.pop((command_id,), None)
        if owner is None:
            raise ValueError("missing or reused command owner")
        command_ranges.append((command_id, command_id + count))
        return owner

    def register(order, task, account, symbol, owner, *, count=0, forced=False, direction=None):
        if order in roots or symbol not in bindings or account not in component.accounts:
            raise ValueError("invalid or duplicate order root")
        side = sides.get((account, symbol, order), "net")
        if (account, symbol) in hedge and side == "net":
            raise ValueError("hedge order is missing an explicit position side")
        key = (account, bindings[symbol], side)
        roots[order] = _Root(order, order + count, task, symbol, key, owner, forced)
        if owner is not None:
            owners[key].add(owner)
            if forced:
                exclusive.add(key)
        if direction is not None:
            directions[key].add(direction)
        return key

    controls = []
    for row in book.scheduled_commands:
        cmd = row.command
        owner = consume(cmd.command_id)
        if cmd.action != "place":
            controls.append((cmd.order_id, owner))
            if cmd.action == "amend":
                maxima.setdefault(cmd.order_id, []).append(cmd)
        else:
            if cmd.reduce_only:
                reductions[cmd.order_id] = cmd
            register(
                cmd.order_id,
                cmd.task_id,
                cmd.account,
                cmd.symbol,
                owner,
                direction=None if cmd.reduce_only else cmd.side,
            )
    if any(order not in roots or roots[order].owner != owner for order, owner in controls):
        raise ValueError("amend/cancel must belong to the scheduled parent owner")
    if book.algorithm_bundle is not None:
        for task in book.algorithm_bundle.tasks:
            cmd = task.template
            if not isinstance(task.policy, (AlgorithmBracket, ActualFillBracket)) or cmd.reduce_only:
                raise ValueError("only independent native entry bracket policies are supported")
            owner = consume(task.command_id_base, task.maximum_actions)
            register(
                cmd.order_id,
                cmd.task_id,
                cmd.account,
                cmd.symbol,
                owner,
                count=task.maximum_actions,
                direction=cmd.side,
            )
    for event in () if component.carry_bundle is None else component.carry_bundle.events:
        if event.kind in (KIND, HEDGE_KIND):
            account, symbol, order, task, command = event.payload[:5]
            if command in pending:
                pending.remove(command)
                command_ranges.append((command, command))
                key = register(order, task, account, symbol, None, forced=True)
                budgets[key] += event.payload[5]
            else:
                register(order, task, account, symbol, consume(command), forced=True)
    if not roots or commands or openings or splits or pending:
        raise ValueError("expected exact command and opening owner rosters")
    for intervals in (sorted(command_ranges), sorted((row.first, row.last) for row in roots.values())):
        if any(left[1] >= right[0] for left, right in zip(intervals, intervals[1:])):
            raise ValueError("overlapping native identity ranges")
    for key, roster in owners.items():
        if len(roster) > 1 and (key in exclusive or len(directions[key]) != 1):
            raise ValueError("independent owners cannot consume each other's lots on the same book")
    ceilings = {}
    for order, cmd in reductions.items():
        versions = [cmd, *maxima.get(order, ())]
        if all(item.demand_unit == "lots" for item in versions):
            ceilings[order] = max(item.demand_count for item in versions)
    dynamic = reduction_policy != "opening_only"
    if dynamic:
        for order, cmd in reductions.items():
            key = roots[order].key
            if key in exclusive:
                raise ValueError("received reductions sharing a mandate require pooled maintenance")
            if order not in ceilings or directions[key] != {-cmd.side}:
                raise ValueError("received rights require lot demand against same-direction inventory")
    limits = reduction_limits(roots, owners, initial, reductions, ceilings, dynamic=dynamic)
    for key, total in budgets.items():
        if not owners.get(key) or key in exclusive:
            raise ValueError("pooled maintenance needs owners and a single allocation policy")
        # A forced fill can precede any future amend. Reserve the worst case per
        # owner at preflight without changing how already executed fills split.
        if not dynamic and any(n + total > abs(initial[key][alpha]) for alpha, n in limits.get(key, {}).items()):
            raise ValueError("maintenance and manual reductions overcommit opening exposure")
        if any(row.key == key and row.first != row.last for row in roots.values()):
            from ..core.liquidity_execution import MODELED_BAR_PATH_MAINTENANCE_FIDELITIES

            # The native BAR agenda retires protection on the affected side
            # before the IOC. Ordinary mandates have no such authority.
            profile = getattr(book.liquidity_bundle, "profile", None)
            if getattr(profile, "fidelity", None) not in MODELED_BAR_PATH_MAINTENANCE_FIDELITIES:
                raise ValueError("pooled maintenance cannot consume a live bracket entitlement")
    return roots, owners, initial, limits, frozenset(reductions), dict(budgets)


@dataclass(frozen=True, slots=True, kw_only=True)
class SharedOrderPlanV1:
    """Freeze ownership by scheduled command ID, bracket command base and mandate ID."""

    financial_request: FinancialExecutionRequestV1
    command_owners: tuple[tuple[int, str], ...]
    opening_owners: tuple[tuple[int, int, str], ...] = ()
    opening_splits: tuple[tuple[int, int, str, int], ...] = ()
    pooled_maintenance: tuple[int, ...] = ()
    reduction_policy: str = "opening_only"
    identity: str = field(init=False)

    def _prepare(self):
        request = self.financial_request
        if type(request) is not FinancialExecutionRequestV1:
            raise TypeError("expected FinancialExecutionRequestV1")
        request.validate()
        binding = prepare_financial_binding(request)
        bound = _bind(
            request.financial,
            _owners(self.command_owners, 2),
            _owners(self.opening_owners, 3),
            opening_books(self.opening_splits),
            self.pooled_maintenance,
            self.reduction_policy,
        )
        identity = content_digest(
            (
                "shared_orders.v1",
                binding.request_identity,
                binding.transport_identity,
                sorted(self.command_owners),
                sorted(self.opening_owners),
            )
        )
        if self.opening_splits or self.pooled_maintenance:
            identity = content_digest(
                ("shared_reductions.v1", identity, sorted(self.opening_splits), sorted(self.pooled_maintenance))
            )
        if self.reduction_policy != "opening_only":
            identity = content_digest((self.reduction_policy, identity))
        return identity, bound

    def __post_init__(self):
        object.__setattr__(self, "identity", self._prepare()[0])

    def simulate(self) -> SharedOrderResultV1:
        """Replay once via the public orders route. Return physical result plus owner receipts."""
        from .. import QuantBTEndpoint

        identity, bound = self._prepare()
        if identity != self.identity:
            raise ValueError("owned order plan changed after binding")
        result = QuantBTEndpoint.event_driven(
            input_mode="orders",
            backend="rust",
            profile="audit",
            accounting_backend="native_currency_v1",
        ).simulate(financial_request=self.financial_request)
        return allocate(self, result, *bound)

    def reconcile(self, result, *, expected_plan_identity: str) -> SharedOrderResultV1:
        """Replay attribution from a full audit using the saved caller's plan digest."""
        identity, bound = self._prepare()
        if identity != self.identity or identity != expected_plan_identity:
            raise ValueError("saved ownership identity differs from the shared order plan")
        return allocate(self, result, *bound)
