"""U03 dimension-aware public metamorphisms, not a financial engine.

Parent owns the serial grant, exact artifact/source freeze, resources and full
save-before-assert capture. Rename changes actual typed family identities, not
numeric ABI addresses, event causes or economic tie-break order. All policies
retain their declared canonical physical/count/tick units and source prefix.
"""
from dataclasses import dataclass, fields, is_dataclass, replace
from decimal import Decimal, localcontext
from fractions import Fraction

from quantbt.contracts._shared import canonical_json
from quantbt.core import carry as c, financial_replay as f, order_execution as o
from quantbt.core import package_execution as p, risk as r, product_lifecycle as product
from .final164_units_registry import DimensionError, Unit, FIELD_UNITS, CARRY_PAYLOAD_UNITS
from .final164_units_identity import IdentityBijection, rename_spec, inverse_spec
from .final164_units_sources import (
    Profile, Pilot, PROFILES, RUNNABLE_PROFILES, ARM_SURFACES,
    NATIVE_SESSION_PLAN, PLANNED_NATIVE_SESSIONS, reconstruct,
)


def scaled(value, factor):
    """Keep decimal ingress exact; never route a decimal string through float."""
    if value is None or factor == 1:
        return value
    if type(value) is float:
        return value * float(factor)
    if type(value) is not str:
        raise DimensionError("a declared decimal or binary analytic value is required")
    number = Fraction(value) * factor
    with localcontext() as context:
        context.prec = 100
        result = Decimal(number.numerator) / Decimal(number.denominator)
    if Fraction(result) != number:
        raise DimensionError("nonterminating transformed ingress decimal")
    return format(result, "f")


@dataclass(frozen=True)
class Denomination:
    request: f.FinancialReplayRequest
    factor: int = 100

    def __post_init__(self):
        if type(self.factor) is not int or self.factor not in (1, 100):
            raise DimensionError("only unchanged or the admitted x100 denomination")
        if (len(self.request.fx) != len(self.request.currencies)
                or not 0 <= self.request.reporting_currency < len(self.request.currencies)
                or self.request.fx[self.request.reporting_currency] is None
                or self.request.fx[self.request.reporting_currency].value != 1):
            raise DimensionError("explicit reporting FX=1 and complete currency dimensions required")

    def currency(self, currency):
        if type(currency) is not int or not 0 <= currency < len(self.request.currencies):
            raise DimensionError("unknown currency dimension")
        return Fraction(self.factor if currency == self.request.reporting_currency else 1)

    def fx(self, currency):
        return self.currency(self.request.reporting_currency) / self.currency(currency)

    def mark(self, instrument):
        if type(instrument) is not int or not 0 <= instrument < len(self.request.instruments):
            raise DimensionError("unknown derivative mark dimension")
        definition = self.request.instruments[instrument]
        if definition.product != "linear":
            raise DimensionError("unregistered nonlinear/inverse derivative mark/multiplier")
        # Accepted linear lots/multipliers are physical contract units, not cash.
        return self.currency(definition.settlement)

    def grids(self, binding):
        if binding.kind == "spot":
            return self.currency(binding.quote) / self.currency(binding.base), self.currency(binding.base)
        if binding.kind == "position":
            return self.mark(binding.instrument), Fraction(1)
        raise DimensionError("unknown instrument price/quantity dimensions")

    def _price(self, value, factor):
        if value is None:
            return None
        self._schema(value)
        return replace(value, value=scaled(value.value, factor))

    @staticmethod
    def _schema(value):
        registry = FIELD_UNITS.get(type(value))
        if registry is None or set(registry) != {v.name for v in fields(value)}:
            raise DimensionError("unknown typed dimensional schema: " + type(value).__name__)
        return registry

    def transform(self, value):
        if value is None:
            return None
        if type(value) is tuple:
            return tuple(self.transform(v) for v in value)
        if not is_dataclass(value):
            raise DimensionError("expected a registered typed record")
        registry = self._schema(value)
        changes = {name: self.transform(getattr(value, name)) for name, unit in registry.items()
                   if unit == Unit.CHILD}
        if type(value) is f.FinancialReplayRequest:
            if value is not self.request:
                raise DimensionError("denomination owner request differs")
            if value.operations:
                raise DimensionError("supplied operations are not public family pilot inputs")
            changes.update(fx=tuple(self._price(v, self.fx(i)) for i, v in enumerate(value.fx)),
                           marks=tuple(self._price(v, self.mark(i)) for i, v in enumerate(value.marks)),
                           opening_positions=tuple((a, i, n, scaled(b, self.mark(i)), realized)
                               for a, i, n, b, realized in value.opening_positions))
            changes["currencies"] = tuple(replace(v, quantum=scaled(v.quantum, self.currency(i)))
                for i, v in enumerate(value.currencies))
            for currency in value.currencies:
                self._schema(currency)
        elif type(value) is f.FinancialCurrency:
            raise DimensionError("currency quantum needs its owning dense slot")
        elif type(value) is f.FinancialInstrument:
            if value.product != "linear":
                raise DimensionError("unregistered product/multiplier dimension")
        elif type(value) is r.RiskFrame:
            if value.risk_currency != self.request.reporting_currency:
                raise DimensionError("mixed risk/reporting denomination")
            changes.update(fx=tuple(self._price(v, self.fx(i)) for i, v in enumerate(value.fx)),
                           marks=tuple(self._price(v, self.mark(i)) for i, v in enumerate(value.marks)))
        elif type(value) is r.MarginParameters:
            changes.update({name: scaled(getattr(value, name), Fraction(self.factor)) for name in
                            ("initial_floor", "maintenance_floor", "initial_addon", "maintenance_addon")})
        elif type(value) is r.CollateralSchedule:
            changes["tiers"] = tuple(replace(t, upper_bound=scaled(t.upper_bound, self.currency(value.currency)))
                                     for t in value.tiers)
            for tier in value.tiers:
                self._schema(tier)
        elif type(value) is r.RiskRequest:
            if value.commitments or value.planner is not None or value.factor_bands:
                raise DimensionError("unregistered commitment/planner/risk-factor derivatives and tolerance")
        elif type(value) is o.OrderExecutionInstrument:
            price, quantity = self.grids(value)
            basis_currency = value.quote if value.kind == "spot" else self.request.instruments[value.instrument].settlement
            base_scale = quantity
            def fees(rows):
                result = []
                for fee in rows:
                    self._schema(fee)
                    basis_scale = {"quote_notional": price * base_scale,
                                   "base_quantity": base_scale, "native_per_lot": Fraction(1)}.get(fee.basis)
                    if basis_scale is None:
                        raise DimensionError("unknown fee basis dimension")
                    # Local quote/base percentage fees stay dimensionless. A fee
                    # in another currency is a conversion coefficient, not %.
                    result.append(replace(fee, rate=scaled(fee.rate, self.currency(fee.currency) / basis_scale)))
                return tuple(result)
            self.currency(basis_currency)
            changes.update(price_quantum=scaled(value.price_quantum, price),
                           quantity_quantum=scaled(value.quantity_quantum, quantity),
                           maker_fees=fees(value.maker_fees), taker_fees=fees(value.taker_fees))
        elif type(value) is c.CarryEvent:
            layout = CARRY_PAYLOAD_UNITS.get(value.kind)
            if layout is None or len(value.payload) != len(layout) or any(type(v) is not int for v in value.payload):
                raise DimensionError("unknown carry payload dimensions: " + value.kind)
            if value.kind == "fx":
                factor = self.fx(value.payload[0])
            elif value.kind == "mark":
                factor = self.mark(value.payload[0])
            elif value.kind == "funding_entitlement":
                factor = self.mark(value.payload[1])
            else:
                if Fraction(value.reference) != 0:
                    raise DimensionError("non-price carry reference has unknown dimension")
                factor = Fraction(1)
            changes["reference"] = scaled(value.reference, factor)
        elif type(value) is o.OrderExecutionBundle:
            if value.business_response_plan is not None:
                raise DimensionError("unregistered order business response plan dimensions")
            if value.fee_profiles or value.definition_events or value.recorded_reports or value.liquidity_bundle is not None or value.algorithm_bundle is not None:
                raise DimensionError("unregistered effective rules/recorded/liquidity/algorithm profile")
        elif type(value) is p.PackageExecutionBundle:
            if value.quotes or value.hedge_updates:
                raise DimensionError("unregistered package quote/hedge-factor dimensions")
        elif type(value) is p.PackagePlan:
            if value.hedge is not None:
                raise DimensionError("unregistered package factor, residual and tolerance unit")
        elif type(value) is product.ProductEvent:
            if value.kind != "definition" or value.payload or value.risk is not None or Fraction(value.value) != 0:
                raise DimensionError("only accepted pre-expiry product definitions are registered")
        elif type(value) is product.ProductProfile:
            if value.kind != "linear_future" or value.quote_currency != value.settlement_currency:
                raise DimensionError("unregistered product strike/mark/multiplier dimensions")
            changes["strike"] = scaled(value.strike, self.mark(value.instrument))
        elif any(unit == Unit.CONTEXT for unit in registry.values()):
            raise DimensionError("missing owning dimension for " + type(value).__name__)
        return replace(value, **changes)


@dataclass(frozen=True)
class Arm:
    name: str
    request: f.FinancialReplayRequest
    spec: object
    units: Denomination
    identities: IdentityBijection | None = None


def arms(pilot):
    baseline = Denomination(pilot.request, 1)
    baseline.transform(pilot.request)  # Fail input admission before spending any session.
    renamed, bijection = rename_spec(pilot.spec)
    units = Denomination(pilot.request)
    request = units.transform(pilot.request)
    by_symbol = {b.symbol: b for b in request.order_bundle.instruments}
    spec = replace(pilot.spec, instruments=tuple(replace(b, definition=by_symbol[b.definition.symbol]) for b in pilot.spec.instruments))
    return (Arm("baseline", pilot.request, pilot.spec, baseline),
            Arm("rename", pilot.request, renamed, baseline, bijection),
            Arm("denomination_x100", request, spec, units))


def run_public(pilot, arm, facade):
    """Exactly ONE public session. Caller must hold the frozen serial grant.

    Existing policy setup is canonical physical/count/tick state: all these
    counts and ticks are invariant. Source prices in old policies remain in
    their original declared grids; they are not reinterpreted as new-unit money.
    No shadow account, supplied final NAV or final-NAV helper is used.
    """
    from quantbt import QuantBTEndpoint
    from .final164_units_trace import RecordedPolicy, capture
    policy = pilot.new_strategy()
    recorded = None if policy is None else RecordedPolicy(policy)
    kwargs = dict(input_mode="orders" if recorded is None else "strategy", backend="rust",
                  accounting_backend="native_currency_v1")
    retention = arm.request.retention
    if facade == "family":
        if arm.spec.family == "portfolio":
            endpoint = QuantBTEndpoint.portfolio(financial_family=arm.spec, report_level=retention, **kwargs)
        else:
            endpoint = QuantBTEndpoint.arbitrage(arm.spec.family, arm.spec, report_level=retention, **kwargs)
    elif facade == "generic":
        endpoint = QuantBTEndpoint.event_driven(profile={
            "audit":"audit","score":"optimize","compact":"research"}[retention], **kwargs)
    else:
        raise DimensionError("public family or generic surface required")
    result = endpoint.simulate(financial_request=arm.request, **({} if recorded is None else {"strategy": recorded}))
    if facade == "family":
        if (result.metadata.get("financial_family_json") != canonical_json(arm.spec)
                or result.metadata.get("family_spec_digest") != arm.spec.fingerprint
                or result.metadata.get("family_binding_status") != "EXECUTED_ON_SHARED_NATIVE_OWNER"):
            raise DimensionError("actual public family identity/binding was not exercised")
    elif result.metadata.get("family_schema") is not None:
        raise DimensionError("generic control unexpectedly transported a family identity")
    return capture(result, arm, () if recorded is None else recorded.records)
