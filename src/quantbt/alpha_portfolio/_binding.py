"""Bind the flat portfolio to one audited financial owner before opening it."""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import file_digest
from math import isfinite
from pathlib import Path

from ..backends.financial_order_adapter import require_feedback_delivery
from ..backends.financial_stream_adapter import DESCRIPTOR, require_stream_support
from ..contracts._shared import ContractError, content_digest
from ..contracts.identity import IdentityRegistryV1
from ..contracts.numeric import DecimalQuantumV1, checked_count
from ..core.financial_audit import FinancialAuditedReplayRequestV2
from ..core.financial_execution_binding import prepare_financial_binding
from ..core.financial_replay import FinancialOperation, FinancialPrice, native_financial_module
from ..core.financial_transport import FinancialExecutionRequestV1
from ..core.order_execution import OrderExecutionBundle
from ..core.order_risk_observations import OrderRiskObservationPlanV2
from ..core.risk import RiskProfile

from .registry import ComponentRegistry, ResolvedComponent
from .spec import AlphaPortfolioSpec


ORDER_CONTRACT = "native_currency_order_events_v1"
FEEDBACK_POLICY = "SEQUENTIAL_FEEDBACK"
RISK_CAPABILITY = "financial_stream_committed_risk_report_v1"


@dataclass(frozen=True, slots=True)
class PortfolioMarket:
    """Names correspond to the exact order of the native symbol bindings."""

    request: FinancialExecutionRequestV1
    identities: IdentityRegistryV1
    symbols: tuple[str, ...]
    capital_events: tuple[FinancialOperation, ...] = ()
    decision_times_by_alpha: tuple[tuple[str, tuple[int, ...]], ...] = ()


@dataclass(frozen=True, slots=True)
class RunManifest:
    spec_sha256: str
    economic_spec_sha256: str
    financial_binding_sha256: str
    prepared_inputs_sha256: str
    registry_sha256: str
    native_descriptor_sha256: str
    native_elf_sha256: str
    seed: int
    resolved_backend: str
    backend_reason: str
    feedback_policy: str
    retention: str

    @property
    def run_sha256(self) -> str:
        return content_digest(("quantbt.mac.run.v1", self))

    @property
    def report_sha256(self) -> str:
        return content_digest(("quantbt.mac.report.v1", self.run_sha256, self.retention))


@dataclass(frozen=True, slots=True)
class BoundPortfolio:
    spec: AlphaPortfolioSpec
    market: PortfolioMarket
    registry: ComponentRegistry = field(repr=False)
    manifest: RunManifest
    physical_account: int
    ownership: tuple[tuple[str, tuple[int, ...]], ...]
    strategies: tuple[ResolvedComponent, ...] = field(repr=False)


def _require(condition, code, path, message):
    if not condition:
        raise ContractError(code, path, message)


def _price_available(price, at: int) -> bool:
    return (
        type(price) is FinancialPrice and isfinite(price.value) and price.value > 0
        and price.economic_at <= price.available_at <= at
        and at - price.economic_at <= price.maximum_age_ns
    )


def _validate_account(spec, orders, request):
    _require(len(spec.accounts) == len(spec.initial_funds) == len(request.accounts) == 1,
             "UNSUPPORTED_ACCOUNT_TOPOLOGY", "accounts", "one physical account and one opening fund are required")
    account, = spec.accounts
    funds, = spec.initial_funds
    _require((account.product, account.mode, account.contract, account.admission, account.risk_profile)
             == ("linear", "shared_cross", ORDER_CONTRACT, "model_proposal", "gross"),
             "UNSUPPORTED_EXECUTION_PROFILE", "accounts[0]", "expected the modeled linear gross order owner")
    _require(spec.retention == request.retention == "audit",
             "UNSUPPORTED_RETENTION", "retention", "the durable order owner requires audit retention")
    _require(request.admission == account.admission and type(orders.risk_observation_plan) is OrderRiskObservationPlanV2,
             "UNSUPPORTED_EXECUTION_PROFILE", "financial_request", "committed carry prices V2 are required")
    _require(len(request.currencies) == 1 and request.reporting_currency == 0
             and account.currency == funds.currency == spec.reporting_currency and funds.account_id == account.id,
             "UNSUPPORTED_SETTLEMENT", "initial_funds", "the opening fund must be in the sole quote currency")
    quantum = DecimalQuantumV1(request.currencies[0].quantum)
    amount = quantum.count(funds.amount)
    physical, = request.accounts
    _require(quantum == DecimalQuantumV1(account.cash_quantum) and request.currencies[0].principal_limit == 0
             and amount > 0 and request.opening_balances == ((physical, 0, (amount, 0, 0, 0, 0, 0, 0)),)
             and not (request.opening_positions or request.opening_reservations or request.opening_transfer_claims),
             "OPENING_FUNDS_MISMATCH", "initial_funds", "the spec must match one flat native opening balance exactly")
    risk = orders.initial_risk
    _require(risk is not None and len(risk.profiles) == 1 and type(risk.profiles[0]) is RiskProfile
             and risk.profiles[0].account == physical and risk.profiles[0].method == "gross"
             and risk.frame.risk_currency == 0,
             "UNSUPPORTED_MARGIN", "financial_request.order_bundle.initial_risk",
             "expected one native gross profile for the physical account")
    return physical


def _bind_instruments(spec, market, orders, request):
    _require(type(market.identities) is IdentityRegistryV1 and len(market.identities.accounts) == 1
             and market.identities.accounts[0].account == spec.accounts[0].id,
             "PHYSICAL_ACCOUNT_BINDING", "market.identities", "exactly one registered physical account must match the spec")
    _require(type(market.symbols) is tuple and len(market.symbols) == len(orders.instruments),
             "INSTRUMENT_BINDING", "market.symbols", "bind every native symbol in bundle order")
    keys = market.identities.dense_ids(market.symbols)
    mapping = dict(zip(keys, (item.symbol for item in orders.instruments), strict=True))
    positions = tuple(item.instrument for item in orders.instruments)
    _require(len(set(mapping.values())) == len(keys)
             and all(item.kind == "position" for item in orders.instruments)
             and len(positions) == len(set(positions)) == len(request.instruments)
             and set(positions) == set(range(len(request.instruments)))
             and all(item.product == "linear" and item.settlement == 0 for item in request.instruments),
             "UNSUPPORTED_PRODUCT", "market.symbols", "each order symbol must own a distinct linear quote-settled instrument")
    _require(len(request.marks) == len(positions)
             and all(_price_available(price, orders.started_at) for price in request.marks),
             "MISSING_OPENING_MARK", "financial_request.marks", "each bound instrument requires a causal opening mark")
    _require(len(request.fx) == 1 and _price_available(request.fx[0], orders.started_at)
             and request.fx[0].value == 1.,
             "OPENING_VALUATION", "financial_request.fx", "reporting in the quote currency requires unit conversion")
    used = set()
    ownership = []
    for alpha in spec.alphas:
        _require(alpha.account_id == spec.accounts[0].id,
                 "ALPHA_ACCOUNT_BINDING", alpha.id, "alpha must use the shared physical account")
        _require(alpha.intent_kind == "order" and alpha.needs_feedback and alpha.data_role == "receipt",
                 "UNSUPPORTED_INTENT_OR_CLOCK", alpha.id, "expected received native order feedback")
        universe = market.identities.dense_ids(alpha.instruments)
        _require(set(universe) <= mapping.keys() and not used.intersection(universe),
                 "ALPHA_INSTRUMENT_OWNERSHIP", alpha.id, "alpha universe must be present and disjoint")
        used.update(universe)
        ownership.append((alpha.id, tuple(mapping[key] for key in universe)))
    _require(bool(ownership) and used == mapping.keys(),
             "INSTRUMENT_BINDING", "alphas", "every traded native instrument must have a declared alpha owner")
    return tuple(ownership)


def _validate_capital_events(market, request, orders, physical):
    _require(type(market.capital_events) is tuple and market.capital_events == request.operations,
             "UNSUPPORTED_INTENT_SOURCE", "market.capital_events", "native inputs must match the explicit external flow tape")
    for row in market.capital_events:
        _require(type(row) is FinancialOperation and row.kind == "capital" and len(row.payload) == 4,
                 "UNSUPPORTED_CAPITAL_EVENT", "market.capital_events", "expected an external native capital operation")
        source, destination, currency, count = row.payload
        _require(
            (source, destination) in ((-1, physical), (physical, -1))
            and currency == 0 and count > 0 and not row.resources and row.reservation_id is None
            and row.replacement is None and row.revision == 0
            and orders.started_at <= row.economic_at <= row.available_at
            and row.available_at + orders.profile.feedback_latency_ns <= request.as_of
            and all(fee_currency == 0 for fee_currency, _, _ in row.fees),
            "UNSUPPORTED_CAPITAL_EVENT", "market.capital_events",
            "external quote flow and feedback must be within the modeled session",
        )


def bind_portfolio(spec: AlphaPortfolioSpec, registry: ComponentRegistry,
                   market: PortfolioMarket, *, seed: int = 0) -> BoundPortfolio:
    """Resolve an immutable plan. The only executable factories here read descriptors."""
    _require(type(spec) is AlphaPortfolioSpec and type(registry) is ComponentRegistry
             and type(market) is PortfolioMarket and type(market.request) is FinancialExecutionRequestV1,
             "PORTFOLIO_BINDING", "inputs", "expected typed spec, trusted registry and market")
    checked_count(seed)
    _require(type(seed) is int and seed >= 0, "INVALID_SEED", "seed", "expected nonnegative exact integer")
    market.request.validate_components()
    request = market.request.financial
    _require(type(request) is FinancialAuditedReplayRequestV2 and type(request.order_bundle) is OrderExecutionBundle
             and request.carry_bundle is not None and request.product_bundle is None
             and RISK_CAPABILITY in market.request.handshake.required_capabilities,
             "UNSUPPORTED_EXECUTION_PROFILE", "financial_request", "expected the audited committed-risk stream")
    orders = request.order_bundle
    _require(not (orders.recorded_reports or orders.scheduled_commands or orders.package_bundle
                  or orders.algorithm_bundle or orders.liquidity_bundle),
             "UNSUPPORTED_INTENT_SOURCE", "financial_request", "use modeled quotes with intents owned by registered alphas")
    physical = _validate_account(spec, orders, request)
    _validate_capital_events(market, request, orders, physical)
    ownership = _bind_instruments(spec, market, orders, request)
    strategies = tuple(registry.resolve(alpha.strategy, "strategy", path=alpha.id) for alpha in spec.alphas)
    for alpha, component in zip(spec.alphas, strategies, strict=True):
        _require(component.registration.requirement == (alpha.intent_kind, alpha.needs_feedback, alpha.data_role),
                 "COMPONENT_REQUIREMENT", alpha.id, "registry must declare the selected intent and feedback clock")
    registry.resolve(spec.capital_policy, "capital")
    for value, kind in ((spec.risk_policy, "risk"), (spec.admission_policy, "admission")):
        if value is not None:
            registry.resolve(value, kind)

    backend = spec.accounts[0].backend
    _require(backend in ("rust", "auto"), "UNSUPPORTED_BACKEND", "accounts[0].backend",
             "the modeled native-currency stream owns this contract")
    native = native_financial_module(market.request)
    require_stream_support(native)
    require_feedback_delivery(native.NativeFeedbackSessionCore, FEEDBACK_POLICY)
    descriptor = native.q121_boundary_descriptor()
    from _quantbt_native import _quantbt_native as elf

    with Path(elf.__file__).open("rb") as binary:
        elf_sha256 = file_digest(binary, "sha256").hexdigest()

    before = prepare_financial_binding(market.request)
    prepared = (before.request_identity, market.identities, market.symbols, ownership)
    if market.decision_times_by_alpha:
        prepared += (market.decision_times_by_alpha,)
    manifest = RunManifest(
        spec_sha256=spec.fingerprint,
        economic_spec_sha256=spec.economic_fingerprint,
        financial_binding_sha256=before.identity,
        prepared_inputs_sha256=content_digest(prepared),
        registry_sha256=registry.fingerprint,
        native_descriptor_sha256=content_digest((descriptor, DESCRIPTOR)),
        native_elf_sha256=elf_sha256,
        seed=seed,
        resolved_backend="rust",
        backend_reason="explicit" if backend == "rust" else "only qualified owner for the declared contract",
        feedback_policy=FEEDBACK_POLICY,
        retention=spec.retention,
    )
    return BoundPortfolio(spec, market, registry, manifest, physical, ownership, strategies)


def revalidate(bound: BoundPortfolio) -> BoundPortfolio:
    current = bind_portfolio(bound.spec, bound.registry, bound.market, seed=bound.manifest.seed)
    _require(current.manifest == bound.manifest and current.ownership == bound.ownership
             and current.physical_account == bound.physical_account,
             "PORTFOLIO_PLAN_DRIFT", "manifest", "prepared inputs or native authority changed")
    return current
