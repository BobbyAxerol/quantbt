"""Orchestrate the scoped multi-alpha contract on the existing account session."""

from __future__ import annotations

from base64 import b64decode, b64encode
from dataclasses import asdict, dataclass, replace
from fractions import Fraction
from math import ceil

from ..backends._financial_callback import dispatch_callback
from ..backends._financial_wfo_ownership import claim_financial_wfo_actor
from ..backends.financial_order_adapter import FinancialOrderContext
from ..contracts._shared import ContractError, canonical_json, content_digest, strict_json
from ..contracts.numeric import checked_count
from ..core.financial_replay import native_financial_module
from ..optimization.work_capture import work_span

from ._allocation import StaticAllocation
from ._binding import PortfolioMarket, bind_portfolio
from ._capital import CapitalIntent, CapitalResources, CapitalView
from ._capital_session import CapitalSession
from ._contribution_returns import ClaimBoundary
from ._owner_observation import OwnerReceiptCursor, owner_observation, scheduled_decision_index
from ._result import AlphaPortfolioResult, portfolio_result
from ._session import AccountCheckpoint
from .registry import ComponentRegistry
from .spec import AlphaPortfolioSpec


@dataclass(frozen=True, slots=True)
class AlphaCapitalView:
    funded_claim_count: int
    mandate_count: int
    held_count: int
    locked: bool
    currency: str
    cash_quantum: str


@dataclass(frozen=True, slots=True, kw_only=True)
class AlphaOrderContext(FinancialOrderContext):
    capital: AlphaCapitalView
    seed: int


@dataclass(frozen=True, slots=True)
class CapitalPolicyContext:
    received_at: int
    decision_id: int
    capital: CapitalView
    resources: CapitalResources


def _schedules(bound):
    native_times = bound.market.request.financial.order_bundle.decision_times
    source = bound.market.decision_times_by_alpha
    owners = tuple(alpha for alpha, _ in bound.ownership)
    if type(source) is not tuple or len(source) != len(owners) or len(set(native_times)) != len(native_times):
        raise ContractError("ALPHA_CLOCKS", "decision_times_by_alpha", "declare one schedule per alpha on distinct native slots")
    result = {}
    native = frozenset(native_times)
    for entry in source:
        if type(entry) is not tuple or len(entry) != 2:
            raise ContractError("ALPHA_CLOCKS", "decision_times_by_alpha", "expected immutable alpha and times pairs")
        owner, slots = entry
        if (type(owner) is not str or owner not in owners or owner in result or type(slots) is not tuple
                or any(type(at) is not int or at not in native for at in slots)
                or tuple(sorted(set(slots))) != slots):
            raise ContractError("ALPHA_CLOCKS", "decision_times_by_alpha", "clock must identify sorted, unique native slots of a bound alpha")
        result[owner] = frozenset(slots)
    return result


def _capital_budget_table(bound):
    """Conservative quote holds from the frozen price band and fee schedule."""
    request = bound.market.request.financial
    orders = request.order_bundle
    risk = orders.initial_risk
    margin = risk.profiles[0].margin
    currency = Fraction(request.currencies[0].quantum)
    rate = max(Fraction(str(margin.initial_rate)), Fraction(str(margin.maintenance_rate)))
    floor = max(Fraction(str(margin.initial_floor)), Fraction(str(margin.maintenance_floor)))
    addon = max(Fraction(str(margin.initial_addon)), Fraction(str(margin.maintenance_addon)))
    budgets = {}
    for row in orders.instruments:
        instrument = request.instruments[row.instrument]
        quantity = Fraction(instrument.quantity_quantum) * Fraction(instrument.multiplier)
        notional = quantity * Fraction(row.price_quantum) * row.upper_price_ticks
        role_counts = []
        for fees in (row.maker_fees, row.taker_fees):
            counts = 0
            for fee in fees:
                if fee.currency != 0 or fee.basis == "base_quantity":
                    raise ContractError("UNSUPPORTED_ORDER_BUDGET", "fees", "shared linear budgets require quote-native fees")
                fee_rate = Fraction(fee.rate)
                if fee_rate >= 0:
                    basis = notional if fee.basis == "quote_notional" else 1
                    counts += max(fee.minimum_count, ceil(fee_rate * basis / currency))
            role_counts.append(counts)
        risk_counts = ceil((max(notional * rate, floor) + addon) / currency)
        budgets[row.symbol] = max(1, checked_count(risk_counts + max(role_counts)))
    return budgets


@dataclass(frozen=True, slots=True)
class AlphaPortfolioEndpoint:
    spec: AlphaPortfolioSpec
    registry: ComponentRegistry
    market: PortfolioMarket
    seed: int = 0

    def _prepare(self):
        bound = bind_portfolio(self.spec, self.registry, self.market, seed=self.seed)
        request = bound.market.request.financial
        orders = request.order_bundle
        if len(bound.ownership) < 2:
            raise ContractError("JOINT_ALPHA_REQUIRED", "alphas", "the shared portfolio requires at least two distinct alphas")
        if self.spec.risk_policy is not None or self.spec.admission_policy is not None:
            raise ContractError("UNSUPPORTED_POLICY", "spec", "the shared portfolio uses native gross risk and configured capital authority")
        if orders.fee_profiles or orders.definition_events or orders.business_response_plan:
            raise ContractError("UNSUPPORTED_ORDER_BUDGET", "market", "joint holds require fixed price bands and fee rules")
        if request.observation_plan is None:
            raise ContractError("OBSERVATION_PLAN_REQUIRED", "market", "joint attribution requires native retained valuations")
        events = request.carry_bundle.events
        for row in events:
            if row.kind not in ("mark", "fx", "funding_entitlement", "funding_payment", "funding_correction"):
                raise ContractError("UNSUPPORTED_CARRY_EVENT", "market", "joint carry accepts modeled valuation and net funding")
            if row.kind == "fx" and (row.payload[:1] != (0,) or Fraction(row.reference) != 1):
                raise ContractError("UNSUPPORTED_SETTLEMENT", "market", "the quote wallet and reporting currency are identical")
        schedules = _schedules(bound)
        native = native_financial_module(self.market.request)
        if not callable(getattr(native.NativeFeedbackSessionCore, "capital_resources_at_pending_decision_v1", None)):
            raise ContractError("UNSUPPORTED_NATIVE_CAPITAL", "backend", "install the companion native capital resource reader")
        return bound, schedules, _capital_budget_table(bound)

    def validate(self):
        """Resolve exact artifacts, topology and clocks without running factories."""
        bound, _, _ = self._prepare()
        return bound.manifest

    def with_parameters(self, changes):
        """Bind candidate overrides by literal ('alpha', id, parameter) or ('capital', parameter)."""
        if type(changes) is not tuple:
            raise ContractError("INVALID_PARAMETER_PATH", "parameters", "use immutable path/value pairs")
        alphas = {alpha.id: alpha for alpha in self.spec.alphas}
        capital = self.spec.capital_policy
        seen = set()
        for entry in changes:
            if type(entry) is not tuple or len(entry) != 2:
                raise ContractError("INVALID_PARAMETER_PATH", "parameters", "expected a path and candidate value")
            path, value = entry
            if type(path) is not tuple or any(type(part) is not str or not part for part in path):
                raise ContractError("INVALID_PARAMETER_PATH", "parameters", "paths are tuples of literal names")
            if path in seen:
                raise ContractError("DUPLICATE_PARAMETER_PATH", "parameters", "a candidate path may be set once")
            seen.add(path)
            if len(path) == 2 and path[0] == "capital":
                capital = replace(capital, params={**capital.params, path[1]: value})
                self.registry.resolve(capital, "capital")
            elif len(path) == 3 and path[0] == "alpha" and path[1] in alphas:
                alpha = alphas[path[1]]
                strategy = replace(alpha.strategy, params={**alpha.strategy.params, path[2]: value})
                self.registry.resolve(strategy, "strategy", path=alpha.id)
                alphas[alpha.id] = replace(alpha, strategy=strategy)
            else:
                raise ContractError("INVALID_PARAMETER_PATH", "parameters", "path must name a bound alpha or the capital policy")
        return replace(self, spec=replace(self.spec, alphas=tuple(alphas.values()), capital_policy=capital))

    def begin(self, *, checkpoint: AccountCheckpoint | None = None) -> AlphaPortfolioRun:
        return AlphaPortfolioRun(*self._prepare(), checkpoint=checkpoint)

    def backtest(self) -> AlphaPortfolioResult:
        with self.begin() as run:
            while run.advance() is not None:
                pass
            return run.finish()

    def _backtest_wfo(self, periods) -> AlphaPortfolioResult:
        with AlphaPortfolioRun(*self._prepare(), checkpoint=None, periods=periods) as run:
            while run.advance() is not None:
                pass
            return run.finish()


class AlphaPortfolioRun:
    """Step the original native owner, using private, owner-local callback views."""

    def __init__(self, bound, schedules, budgets, *, checkpoint, periods=()):
        self._bound = bound
        self._schedules = schedules
        self._budget_by_symbol = budgets
        self._native_times = bound.market.request.financial.order_bundle.decision_times
        self._actors = {alpha: component.instantiate()
                        for (alpha, _), component in zip(bound.ownership, bound.strategies, strict=True)}
        self._callbacks = {alpha: getattr(actor, "on_order_event", None) for alpha, actor in self._actors.items()}
        if any(not callable(value) for value in self._callbacks.values()):
            raise ContractError("UNSUPPORTED_STRATEGY", "alphas", "each configured alpha needs an owner-scoped order callback")
        if len({id(actor) for actor in self._actors.values()}) != len(self._actors):
            raise ContractError("SHARED_STRATEGY_STATE", "alphas", "each alpha requires its own strategy instance")
        self._policy = bound.registry.resolve(bound.spec.capital_policy, "capital").instantiate()
        self._static = type(self._policy) is StaticAllocation
        self._policy_callback = getattr(self._policy, "on_capital_frontier", None)
        if not self._static and not callable(self._policy_callback):
            raise ContractError("UNSUPPORTED_CAPITAL_POLICY", "capital_policy", "expected static allocation or a typed capital callback")
        self._periods = periods
        if periods:
            for actor in self._actors.values():
                claim_financial_wfo_actor(actor)
            if not self._static:
                claim_financial_wfo_actor(self._policy, callback="on_capital_frontier")
        self._authorized = tuple(self._actors)
        self._seeds = {alpha: int(content_digest((bound.manifest.seed, alpha))[:16], 16) for alpha in self._authorized}
        self._sequences = dict.fromkeys(self._authorized, 0)
        self._cursors = dict.fromkeys(self._authorized)
        self._started = False
        self._boundaries = []
        self._result = None
        self._failed = False
        if checkpoint is None:
            self._capital = CapitalSession(bound)
        else:
            self._capital, state = CapitalSession.restore(bound, checkpoint)
            try:
                self._restore_state(state)
            except BaseException:
                self._capital.close()
                raise

    def _capital_intents(self, frontier):
        if self._static:
            if self._started:
                return ()
            count = self._bound.market.request.financial.opening_balances[0][2][0]
            return tuple(CapitalIntent(f"opening-{alpha}", "grant", alpha, amount)
                         for alpha, amount in self._policy.initial_grants(count, self._authorized))
        context = CapitalPolicyContext(
            frontier.account.received_at, frontier.account.decision_id, self._capital.controller.view(),
            frontier.committed.resources,
        )
        with work_span("user_callback", "AlphaPortfolioRun.capital_policy",
                       labels=(("received_at_ns", context.received_at),)):
            returned = self._policy_callback(context)
        if returned is None:
            return ()
        if type(returned) is not tuple or any(type(item) is not CapitalIntent for item in returned):
            raise ContractError("INVALID_CAPITAL_INTENT", "capital_policy", "return an immutable tuple of typed intents")
        return returned

    def advance(self):
        if self._failed or self._result is not None:
            raise ContractError("PORTFOLIO_STOPPED", "run", "a finalized or failed run cannot advance")
        try:
            frontier = self._capital.pending or self._capital.advance()
            if frontier is None:
                return None
            account = frontier.account
            if self._periods and not any(
                window.first_action_at_ns <= account.received_at < window.closing_at_ns for window in self._periods
            ):
                self._capital.submit((), expected=frontier)
                return account
            capital = self._capital.controller.view()
            actions = self._capital_intents(frontier)
            if actions:
                self._capital.apply(actions, expected=frontier, expected_version=capital.version)
                after = self._capital.controller.view()
                movements = tuple((alpha, after.claims[alpha] - capital.claims[alpha])
                                  for alpha in self._authorized if after.claims[alpha] != capital.claims[alpha])
                if movements:
                    self._boundaries.append(ClaimBoundary(
                        account.event_id, account.received_at, frontier.committed.last_committed_operation, movements,
                    ))
                capital = after
            self._started = True
            scheduled = scheduled_decision_index(account, self._native_times) is not None
            batches = []
            budgets = []
            for alpha, actor in self._actors.items():
                seq = self._sequences[alpha] + 1
                view = owner_observation(self._capital.session, account, alpha, decision_sequence=seq)
                if not ((scheduled and account.received_at in self._schedules[alpha])
                        or view.has_new_receipts(self._cursors[alpha])):
                    continue
                self._sequences[alpha] = seq
                self._cursors[alpha] = view.receipt_cursor
                command_capacity = self._capital.session.maximum_commands
                scoped = AlphaCapitalView(
                    capital.claims[alpha], capital.mandates[alpha],
                    sum(amount for (owner, _), amount in capital.holds.items() if owner == alpha),
                    alpha in capital.locks, self._bound.spec.reporting_currency,
                    self._bound.spec.accounts[0].cash_quantum,
                )
                context = AlphaOrderContext(view, command_capacity, capital=scoped, seed=self._seeds[alpha])
                with work_span("user_callback", "AlphaPortfolioRun.alpha_callback",
                               labels=(("alpha", alpha), ("received_at_ns", context.received_at))):
                    returned = dispatch_callback(actor, self._callbacks[alpha], context, None)
                commands = context._finished_commands(returned)
                for row in commands:
                    if row.action == "place" and not row.reduce_only:
                        if row.symbol not in self._capital.session._symbols[alpha]:
                            raise ContractError("ORDER_OWNERSHIP", alpha, "cannot budget another alpha's instrument")
                        budgets.append((row.order_id, self._budget_by_symbol[row.symbol]))
                batches.append((alpha, commands))
            self._capital.submit(tuple(batches), expected=frontier, per_lot_budgets=tuple(budgets))
        except BaseException as error:
            self._failed = True
            if self._capital.session.pending is not None:
                self._capital.session.fail_callback(error)
            raise
        return account

    def finish(self) -> AlphaPortfolioResult:
        if self._failed:
            raise ContractError("PORTFOLIO_STOPPED", "run", "the shared account callback failed")
        if self._result is None:
            result = self._capital.finish()
            self._result = portfolio_result(
                self._bound, result, self._capital.controller, self._capital.session._orders, self._boundaries,
            )
        return self._result

    @staticmethod
    def _snapshot_actor(actor):
        snapshot = getattr(actor, "snapshot_state", None)
        restore = getattr(actor, "restore_state", None)
        if not callable(snapshot) or not callable(restore):
            raise ContractError("ALPHA_STATE_REQUIRED", "checkpoint", "callbacks must provide both explicit state methods")
        state = snapshot()
        if type(state) is not bytes:
            raise ContractError("ALPHA_STATE_REQUIRED", "checkpoint", "callback state must be immutable bytes")
        return b64encode(state).decode("ascii")

    def checkpoint(self) -> AccountCheckpoint:
        if self._failed or self._result is not None:
            raise ContractError("PORTFOLIO_STOPPED", "checkpoint", "checkpoint an active portfolio")
        state = {
            "schema": "quantbt.mac.joint_run.v1",
            "started": self._started,
            "boundaries": [asdict(row) for row in self._boundaries],
            "owners": {alpha: {"sequence": self._sequences[alpha],
                               "receipt_cursor": None if self._cursors[alpha] is None else asdict(self._cursors[alpha]),
                               "state": self._snapshot_actor(actor)}
                       for alpha, actor in self._actors.items()},
            "policy_state": None if self._static else self._snapshot_actor(self._policy),
        }
        return self._capital.checkpoint(canonical_json(state).encode("ascii"))

    def _restore_state(self, packet):
        state = strict_json(packet.decode("ascii"))
        if (type(state) is not dict or state.get("schema") != "quantbt.mac.joint_run.v1"
                or set(state) != {"schema", "owners", "started", "policy_state", "boundaries"}
                or set(state["owners"]) != set(self._authorized) or type(state["started"]) is not bool
                or (state["policy_state"] is None) != self._static):
            raise ContractError("CHECKPOINT_BINDING", "checkpoint", "invalid joint portfolio scope or state")
        self._started = state["started"]
        self._boundaries = [ClaimBoundary(
            row["event_id"], row["received_at"], row["last_operation_id"],
            tuple(tuple(item) for item in row["movements"]),
        ) for row in state["boundaries"]]
        for alpha, row in state["owners"].items():
            if (set(row) != {"sequence", "receipt_cursor", "state"} or type(row["sequence"]) is not int
                    or row["sequence"] < 0 or (row["receipt_cursor"] is None) != (row["sequence"] == 0)):
                raise ContractError("CHECKPOINT_BINDING", "checkpoint", "invalid alpha clock state")
            cursor = None if row["receipt_cursor"] is None else OwnerReceiptCursor(**row["receipt_cursor"])
            if cursor is not None and cursor.alpha != alpha:
                raise ContractError("CHECKPOINT_BINDING", "checkpoint", "receipt cursor belongs to another alpha")
            self._sequences[alpha], self._cursors[alpha] = row["sequence"], cursor
            self._actors[alpha].restore_state(b64decode(row["state"], validate=True))
        if not self._static:
            self._policy.restore_state(b64decode(state["policy_state"], validate=True))

    def close(self) -> None:
        self._capital.close()

    def __enter__(self) -> AlphaPortfolioRun:
        return self

    def __exit__(self, *exception) -> None:
        self.close()
