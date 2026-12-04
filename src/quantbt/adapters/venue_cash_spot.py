"""Bind declared cash-spot policy to the existing native financial orders route."""

from dataclasses import asdict, dataclass

from ..contracts._shared import ContractError, content_digest, require_identifier
from ..contracts.numeric import DecimalQuantumV1, PriceDomain, QuantityUnit
from ..core.financial_replay import FinancialCurrency
from ..core.financial_transport import financial_component
from ..core.order_execution import OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile
from .venue_execution import VenueExecutionContextV1, validate_policy_context


@dataclass(frozen=True, slots=True, kw_only=True)
class CashSpotBalanceEvidenceV1:
    """Synthetic currency-level opening fields in the declared custody scope."""

    asset: str
    custody_scope: str
    available: str | None
    reserved: str | None

    def __post_init__(self):
        require_identifier(self.asset, "asset")
        require_identifier(self.custody_scope, "custody_scope")
        for label in ("available", "reserved"):
            value = getattr(self, label)
            if value is not None and type(value) is not str:
                raise TypeError(f"{label} requires a decimal string or null")

    def counts(self, currency):
        quantum = DecimalQuantumV1(currency.quantum)
        values = tuple(None if value is None or value == "" else quantum.count(value)
                       for value in (self.available, self.reserved))
        if any(value is not None and value < 0 for value in values):
            raise ContractError("POLICY_BALANCE_NEGATIVE", "opening_balance", "cash spot requires owned funds")
        return values


@dataclass(frozen=True, slots=True, kw_only=True)
class CashSpotVenueBindingV1:
    context: VenueExecutionContextV1
    account: int
    instrument: OrderExecutionInstrument
    order_profile: OrderExecutionProfile
    currencies: tuple[FinancialCurrency, FinancialCurrency]
    opening_evidence: tuple[CashSpotBalanceEvidenceV1, ...] = ()

    def __post_init__(self):
        context = self.context
        validate_policy_context(context, "synthetic_cash_spot")
        scope = context.profile.policy.scope
        if (scope.account_type, scope.collateral_mode, scope.service, context.position_mode) != (
            "cash", "owned_cash", "ordinary", "net",
        ):
            raise ContractError("UNSUPPORTED_POLICY_ACCOUNT", "account_type", "declare ordinary owned cash spot")
        if type(self.account) is not int or not 0 <= self.account < 2**32:
            raise ValueError("native account requires a uint32 identifier")
        if type(self.instrument) is not OrderExecutionInstrument or self.instrument.kind != "spot":
            raise TypeError("exact native spot order instrument required")
        if type(self.order_profile) is not OrderExecutionProfile:
            raise TypeError("exact native order profile required")
        if (type(self.currencies) is not tuple or len(self.currencies) != 2
                or any(type(currency) is not FinancialCurrency or currency.principal_limit != 0 for currency in self.currencies)
                or {self.instrument.base, self.instrument.quote} != {0, 1}):
            raise ContractError("POLICY_CURRENCY_SCOPE", "currencies", "bind two distinct native currencies without borrowing")

        definition = context.definition
        units = definition.units
        if (units.payoff != "spot_exchange" or units.quantity_unit is not QuantityUnit.BASE
                or units.price_domain is not PriceDomain.POSITIVE or units.multiplier != 1
                or units.quote_asset != units.settlement_asset or units.base_asset == units.quote_asset):
            raise ContractError("POLICY_PRODUCT_SCOPE", "definition", "spot requires exact base lots and quote settlement")
        quote_quantum = DecimalQuantumV1(self.currencies[self.instrument.quote].quantum)
        if (DecimalQuantumV1(self.instrument.price_quantum) != definition.price_tick
                or DecimalQuantumV1(self.instrument.quantity_quantum) != definition.quantity_step
                or self.instrument.minimum_lots != context.minimum_lots
                or quote_quantum.count(context.minimum_notional) != self.instrument.minimum_quote_notional_count):
            raise ContractError("POLICY_UNIT_MISMATCH", "instrument", "policy and native instrument grids or minima differ")
        if (type(self.opening_evidence) is not tuple or len(self.opening_evidence) > 2
                or any(type(row) is not CashSpotBalanceEvidenceV1 for row in self.opening_evidence)):
            raise TypeError("opening evidence requires an immutable currency-level tuple")
        assets = {units.base_asset, units.quote_asset}
        for row in self.opening_evidence:
            if row.asset not in assets or row.custody_scope != scope.custody_scope:
                raise ContractError("POLICY_BALANCE_SCOPE", "opening_evidence", "currency rows must be unique within custody scope")
            assets.remove(row.asset)

    @property
    def fingerprint(self):
        return content_digest(self)

    def validate_request(self, request):
        self.__post_init__()
        component = financial_component(request)
        bundle = component.order_bundle
        if type(bundle) is not OrderExecutionBundle or bundle.instruments != (self.instrument,) or bundle.profile != self.order_profile:
            raise ContractError("POLICY_DEFINITION_MISMATCH", "order_bundle", "request uses a different native instrument or rule revision")
        if component.accounts != (self.account,) or component.currencies != self.currencies:
            raise ContractError("POLICY_SCOPE_MISMATCH", "account", "request uses a different account or native currency table")
        if (component.operations or component.instruments or component.opening_positions or component.opening_transfer_claims
                or component.carry_bundle is not None or component.product_bundle is not None or component.risk_request is not None
                or bundle.algorithm_bundle is not None or bundle.package_bundle is not None or bundle.business_response_plan is not None
                or bundle.initial_risk is not None or bundle.risk_observation_plan is not None or bundle.definition_events or bundle.fee_profiles):
            raise ContractError("UNSUPPORTED_POLICY_OVERRIDE", "financial_request", "cash policy covers one unchanged instrument and fee revision")
        context = self.context
        if not context.decision_ns <= bundle.started_at <= component.as_of or any(
            not record.window.permits(clock, context.known_at_ns, allow_counterfactual=context.allow_counterfactual)
            for record in (context.profile, context.definition) for clock in (bundle.started_at, component.as_of)
        ):
            raise ContractError("POLICY_WINDOW_MISMATCH", "financial_request", "resolve the policy for the complete execution window")
        if any(row.command.account not in (None, self.account) or row.command.symbol not in (None, self.instrument.symbol)
               for row in bundle.scheduled_commands):
            raise ContractError("POLICY_SCOPE_MISMATCH", "scheduled_commands", "orders must use the bound account and instrument")
        openings = {(account, currency): values for account, currency, values in component.opening_balances}
        if len(openings) != len(component.opening_balances) or any(
            account != self.account or currency not in (self.instrument.base, self.instrument.quote) or any(counts[2:])
            for (account, currency), counts in openings.items()
        ):
            raise ContractError("POLICY_BALANCE_SCOPE", "opening_balances", "cash opening rows must be unique, owned and free of liabilities")
        for row, index in self._balances_by_currency():
            counts = row.counts(self.currencies[index])
            if None in counts:
                raise ContractError("POLICY_BALANCE_MISSING", "opening_evidence", "unknown currency amount requires evidence")
            if counts != openings.get((self.account, index), (0, 0))[:2]:
                raise ContractError("POLICY_BALANCE_MISMATCH", "opening_evidence", "currency evidence differs from the native opening")

    def _balances_by_currency(self):
        base = self.context.definition.units.base_asset
        return ((row, self.instrument.base if row.asset == base else self.instrument.quote) for row in self.opening_evidence)

    def to_metadata(self):
        context = self.context
        evidence = []
        for row, index in self._balances_by_currency():
            available, reserved = row.counts(self.currencies[index])
            evidence.append(dict(asset=row.asset, currency=index, custody_scope=row.custody_scope,
                                 available_count=available, reserved_count=reserved))
        return dict(schema="quantbt.venue-cash-spot-binding.v1", fingerprint=self.fingerprint,
                    profile_fingerprint=context.profile.fingerprint, definition_fingerprint=context.definition.fingerprint,
                    venue_policy_v1=asdict(context.profile.policy), decision_ns=context.decision_ns, known_at_ns=context.known_at_ns,
                    native_account=self.account, native_symbol=self.instrument.symbol, native_base=self.instrument.base,
                    native_quote=self.instrument.quote, native_definition_revision=self.instrument.definition_revision,
                    native_order_profile_revision=self.order_profile.revision,
                    balance_evidence=tuple(evidence),
                    evidence_scope="DECLARED_SYNTHETIC_CASH_SPOT")
