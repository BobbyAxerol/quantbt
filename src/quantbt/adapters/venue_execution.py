"""Versioned venue translation, not matching or a second account owner."""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
import hashlib
from typing import ClassVar
from urllib.parse import urlsplit

from ..contracts._shared import ContractError, canonical_json, require_identifier, strict_json, timestamp_ns
from ..contracts.numeric import checked_count, PriceDomain, QuantityUnit, validate_rate
from ..contracts.profiles import InstrumentDefinitionV1, RevisionWindowV1
from .venue_conditional_placement import VenuePlacementReferenceV1, validate_okx_placement
from .venue_policy import VenuePolicyRevisionV1


def _positive(value, name):
    result = checked_count(value)
    if result <= 0:
        raise ValueError(name + " must be a positive integer count")
    return result


def _boolean(value, name):
    if type(value) is not bool:
        raise TypeError(name + " must be bool")


def _choice(value, name, choices):
    if type(value) is not str or value not in choices:
        raise ValueError(name + " must be one of " + repr(choices))


def amount(quantum, count):
    return format(quantum.amount(count), "f")


@dataclass(frozen=True, slots=True)
class VenueExecutionProfileV1:
    venue: str
    revision: str
    window: RevisionWindowV1
    source_urls: tuple[str, ...]
    policy: VenuePolicyRevisionV1 | None = None

    def __post_init__(self):
        _choice(self.venue, "venue", ("binance_usdm", "okx_swap", "synthetic_cash_spot"))
        require_identifier(self.revision, "revision")
        if type(self.window) is not RevisionWindowV1:
            raise TypeError("profile window must be an exact RevisionWindowV1")
        if (type(self.source_urls) is not tuple or not 1 <= len(self.source_urls) <= 8
                or len(set(self.source_urls)) != len(self.source_urls)):
            raise ValueError("unique immutable HTTPS source URLs required")
        for url in self.source_urls:
            if type(url) is not str:
                raise TypeError("source URL must be str")
            if len(url) > 2048:
                raise ValueError("source URL exceeds the bounded 2048-character profile field")
            parsed = urlsplit(url)
            if (parsed.scheme != "https" or not parsed.netloc
                    or parsed.username is not None or parsed.password is not None or parsed.query):
                raise ValueError("explicit HTTPS source without credentials or query parameters required")
        if self.venue == "synthetic_cash_spot" and self.policy is None:
            raise ContractError("POLICY_AUTHORITY_REQUIRED", "policy", "cash spot requires an explicit scope and revision")
        if self.policy is not None:
            if type(self.policy) is not VenuePolicyRevisionV1:
                raise TypeError("exact VenuePolicyRevisionV1 required")
            if self.policy.scope.venue != self.venue:
                raise ContractError("POLICY_SCOPE_MISMATCH", "venue", "profile and policy venues differ")
            counterfactual = self.policy.mode == "current_policy_counterfactual"
            if counterfactual != (self.window.basis == "current_rules_counterfactual"):
                raise ContractError("POLICY_MODE_MISMATCH", "basis", "profile window and policy mode differ")
            activation = self.policy.account_effective_at_ns
            if self.policy.mode == "historical_as_of" and activation is not None and activation != self.window.effective_from_ns:
                raise ContractError("POLICY_ACTIVATION_MISMATCH", "effective_from_ns", "window must start at account activation")

    @property
    def fingerprint(self):
        fields = asdict(self)
        if self.policy is None:
            del fields["policy"]
        return hashlib.sha256(canonical_json(fields).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class VenueExecutionContextV1:
    profile: VenueExecutionProfileV1
    definition: InstrumentDefinitionV1
    venue_symbol: str
    account_id: str
    decision_ns: int
    known_at_ns: int
    minimum_lots: int
    minimum_notional: str
    allow_counterfactual: bool = False
    position_mode: str = "net"
    margin_mode: str = "cross"
    close_all_authorized: bool = False

    def __post_init__(self):
        if type(self.profile) is not VenueExecutionProfileV1 or type(self.definition) is not InstrumentDefinitionV1:
            raise TypeError("exact venue profile and instrument definition required")
        for name in ("venue_symbol", "account_id"):
            require_identifier(getattr(self, name), name)
        for name in ("decision_ns", "known_at_ns"):
            object.__setattr__(self, name, timestamp_ns(getattr(self, name), name))
        for name in ("allow_counterfactual", "close_all_authorized"):
            _boolean(getattr(self, name), name)
        object.__setattr__(self, "minimum_lots", _positive(self.minimum_lots, "minimum_lots"))
        if type(self.minimum_notional) is not str:
            raise TypeError("minimum_notional must be an explicit exact decimal string")
        object.__setattr__(self, "minimum_notional", format(validate_rate(self.minimum_notional), "f"))
        _choice(self.position_mode, "position_mode", ("net", "hedge"))
        margin_modes = ("cash",) if self.profile.venue == "synthetic_cash_spot" else ("cross", "isolated")
        _choice(self.margin_mode, "margin_mode", margin_modes)
        if self.known_at_ns > self.decision_ns and not self.allow_counterfactual:
            raise ValueError("future knowledge requires explicit counterfactual consent")


@dataclass(frozen=True, slots=True)
class VenueOrderSpecV1:
    side: int
    kind: str
    lots: int | None
    limit_ticks: int | None = None
    trigger_ticks: int | None = None
    trigger_source: str = "last"
    tif: str = "gtc"
    expires_at_ns: int | None = None
    reduce_only: bool = False
    post_only: bool = False
    close_all: bool = False
    client_id: str | None = None

    def __post_init__(self):
        if checked_count(self.side) not in {-1, 1}:
            raise ValueError("side must be -1 or +1")
        object.__setattr__(self, "side", checked_count(self.side))
        _choice(self.kind, "kind", ("market", "limit", "stop_market", "stop_limit",
            "take_profit_market", "take_profit_limit"))
        _choice(self.trigger_source, "trigger_source", ("last", "mark", "index"))
        _choice(self.tif, "tif", ("gtc", "ioc", "fok", "gtd"))
        for name in ("reduce_only", "post_only", "close_all"):
            _boolean(getattr(self, name), name)
        if self.close_all != (self.lots is None):
            raise ValueError("lots=None is required exactly for Close-All")
        if self.lots is not None:
            object.__setattr__(self, "lots", _positive(self.lots, "lots"))
        limit = self.kind in {"limit", "stop_limit", "take_profit_limit"}
        conditional = self.kind not in {"market", "limit"}
        if limit != (self.limit_ticks is not None) or conditional != (self.trigger_ticks is not None):
            raise ValueError("limit/trigger fields must match the exact order kind")
        for name in ("limit_ticks", "trigger_ticks"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, _positive(getattr(self, name), name))
        if not conditional and self.trigger_source != "last":
            raise ValueError("ordinary orders cannot declare a trigger source")
        if (self.tif == "gtd") != (self.expires_at_ns is not None):
            raise ValueError("expiry is required exactly for GTD")
        if self.expires_at_ns is not None:
            object.__setattr__(self, "expires_at_ns", timestamp_ns(self.expires_at_ns, "expires_at_ns"))
        if self.post_only and (self.kind != "limit" or self.tif != "gtc"):
            raise ValueError("post-only requires an ordinary GTC limit")
        if self.close_all and (self.kind not in {"stop_market", "take_profit_market"}
                or self.reduce_only or self.post_only):
            raise ValueError("Close-All requires a conditional market without quantity/reduceOnly/post-only")
        if self.client_id is not None:
            require_identifier(self.client_id, "client_id")


@dataclass(frozen=True, slots=True)
class VenueAttachedExitV1:
    kind: str
    trigger_ticks: int | None
    order_ticks: int
    lots: int | None = None
    trigger_source: str = "last"
    tp_kind: str = "condition"

    def __post_init__(self):
        _choice(self.kind, "kind", ("tp", "sl"))
        _choice(self.trigger_source, "trigger_source", ("last", "mark", "index"))
        _choice(self.tp_kind, "tp_kind", ("condition", "limit"))
        if self.kind == "sl" and self.tp_kind != "condition":
            raise ValueError("SL must be conditional")
        resting = self.kind == "tp" and self.tp_kind == "limit"
        if resting != (self.trigger_ticks is None):
            raise ValueError("trigger is absent exactly for resting limit TP")
        if resting and (self.order_ticks == -1 or self.trigger_source != "last"):
            raise ValueError("resting TP requires a limit price and no trigger-source override")
        if self.trigger_ticks is not None:
            object.__setattr__(self, "trigger_ticks", _positive(self.trigger_ticks, "trigger_ticks"))
        if checked_count(self.order_ticks) != -1:
            object.__setattr__(self, "order_ticks", _positive(self.order_ticks, "order_ticks"))
        else:
            object.__setattr__(self, "order_ticks", -1)
        if self.lots is not None:
            object.__setattr__(self, "lots", _positive(self.lots, "lots"))
        if self.kind == "sl" and self.lots is not None:
            raise ValueError("attached SL has no independent size")


def validate_policy_context(context, venue):
    if type(context) is not VenueExecutionContextV1:
        raise TypeError("exact VenueExecutionContextV1 required")
    if context.profile.venue != venue:
        raise ValueError("venue profile does not match adapter")
    if (policy := context.profile.policy) is not None:
        scope = policy.scope
        if context.allow_counterfactual != (policy.mode == "current_policy_counterfactual"):
            raise ContractError("POLICY_MODE_MISMATCH", "allow_counterfactual", "consent and policy mode must agree")
        for name, expected in (
            ("account_id", context.account_id), ("instrument_id", context.definition.instrument_id),
            ("venue_symbol", context.venue_symbol),
            ("position_mode", context.position_mode), ("margin_mode", context.margin_mode),
            ("settlement_currency", context.definition.units.settlement_asset),
            ("product_family", venue),
        ):
            if getattr(scope, name) != expected:
                raise ContractError("POLICY_SCOPE_MISMATCH", name, "context does not match declared policy scope")
        if policy.definition_sha256 != context.definition.fingerprint:
            raise ContractError("POLICY_DEFINITION_MISMATCH", "definition_sha256", "policy names another definition")
        if policy.mode == "historical_as_of" and policy.account_effective_at_ns is None:
            raise ContractError("POLICY_ACTIVATION_UNKNOWN", "account_effective_at_ns", "account activation is unresolved")
        if scope.environment != "synthetic":
            raise ContractError("POLICY_AUTHORITY_REQUIRED", "environment", "account-effective evidence is required")
    for record in (context.profile, context.definition):
        if not record.window.permits(context.decision_ns, context.known_at_ns,
                allow_counterfactual=context.allow_counterfactual):
            raise ValueError("profile/definition not available at effective and knowledge cutoffs")


def validate_context(context, venue, quantity_unit):
    validate_policy_context(context, venue)
    policy = context.profile.policy
    if policy is not None and (policy.scope.account_type != "ordinary" or policy.scope.collateral_mode != "single_currency"):
        raise ContractError("UNSUPPORTED_POLICY_ACCOUNT", "account_type",
                            "this route requires ordinary single-currency derivatives")
    if context.position_mode != "net" or context.margin_mode != "cross":
        raise NotImplementedError("venue translation currently admits net/cross accounts only")
    units = context.definition.units
    if (units.quantity_unit is not QuantityUnit(quantity_unit) or units.payoff != "linear"
            or units.price_domain is not PriceDomain.POSITIVE or units.quote_asset != units.settlement_asset):
        raise NotImplementedError("explicit linear positive-price quote-settled quantity units required")


def validate_order(context, order):
    if type(order) is not VenueOrderSpecV1:
        raise TypeError("exact VenueOrderSpecV1 required")
    if order.close_all and not context.close_all_authorized:
        raise ValueError("Close-All requires explicit account-position scope authorization")
    if order.lots is not None:
        if order.lots < context.minimum_lots:
            raise ValueError("quantity is below the explicitly declared minimum_lots")
        context.definition.quantity_step.amount(order.lots)
    for value in (order.limit_ticks, order.trigger_ticks):
        if value is not None:
            context.definition.price_tick.amount(value)
    if order.expires_at_ns is not None and order.expires_at_ns <= context.decision_ns:
        raise ValueError("GTD expiry must be after decision")


@dataclass(frozen=True, slots=True)
class VenueOrderMappingV1:
    context: VenueExecutionContextV1
    order: VenueOrderSpecV1
    route: str
    payload_json: str
    attached: tuple[VenueAttachedExitV1, ...] = ()
    placement_reference: ClassVar[VenuePlacementReferenceV1 | None] = None

    def __post_init__(self):
        if type(self.context) is not VenueExecutionContextV1 or type(self.order) is not VenueOrderSpecV1:
            raise TypeError("typed context and order required")
        unit = "base" if self.context.profile.venue == "binance_usdm" else "contracts"
        validate_context(self.context, self.context.profile.venue, unit)
        validate_order(self.context, self.order)
        if (type(self.attached) is not tuple or len(self.attached) > 11
                or any(type(item) is not VenueAttachedExitV1 for item in self.attached)):
            raise TypeError("attached exits must be an exact immutable typed tuple")
        if type(self.route) is not str or not self.route.startswith("/"):
            raise ValueError("relative venue route required")
        if (policy := self.context.profile.policy) is not None:
            ordinary = self.order.kind in {"market", "limit"}
            service = "attached" if self.attached else "ordinary" if ordinary else "conditional"
            if policy.scope.service != service:
                raise ContractError("POLICY_SERVICE_MISMATCH", "service", "policy does not cover this order channel")
        if type(self.payload_json) is not str or len(self.payload_json.encode("utf-8")) > 65536:
            raise ValueError("venue mapping payload must be bounded UTF-8 JSON at most 64 KiB")
        parsed = strict_json(self.payload_json)
        if type(parsed) is not dict:
            raise ValueError("venue payload must be a strict JSON object")
        object.__setattr__(self, "payload_json", canonical_json(parsed))

    @property
    def payload(self):
        return strict_json(self.payload_json)

    @property
    def fingerprint(self):
        identity = self._identity()
        identity["payload"] = self.payload
        del identity["payload_json"]
        return hashlib.sha256(canonical_json(identity).encode()).hexdigest()

    def _identity(self):
        fields = asdict(self)
        if self.context.profile.policy is None:
            del fields["context"]["profile"]["policy"]
        return fields

    def to_metadata(self):
        self._validate_binding()
        units = self.context.definition.units
        result = dict(schema="quantbt.venue-order-mapping.v1", fingerprint=self.fingerprint,
            venue=self.context.profile.venue, profile_revision=self.context.profile.revision,
            profile_fingerprint=self.context.profile.fingerprint,
            definition_fingerprint=self.context.definition.fingerprint,
            account_id=self.context.account_id, venue_symbol=self.context.venue_symbol,
            quantity_unit=units.quantity_unit.value, multiplier=format(units.multiplier, "f"),
            minimum_lots=self.context.minimum_lots,
            minimum_notional=self.context.minimum_notional,
            minimum_notional_admission="requires_actual_execution_price_not_proved_by_translation",
            profile_basis=self.context.profile.window.basis,
            source_urls=list(self.context.profile.source_urls), decision_ns=self.context.decision_ns,
            known_at_ns=self.context.known_at_ns, counterfactual=self.context.allow_counterfactual,
            route=self.route, payload=self.payload, venue_execution_equivalence=False,
            attached_activation="NOT_QUALIFIED" if self.attached else "not_applicable")
        if self.context.profile.policy is not None:
            result["venue_policy_v1"] = asdict(self.context.profile.policy)
        if self.placement_reference is not None:
            result["conditional_placement_v1"] = {
                "status": "DIRECTION_RULE_PASSED", "placement_ns": self.context.decision_ns,
                "reference": asdict(self.placement_reference), "source_authentication": "CALLER_DECLARED",
            }
        return result

    def _validate_binding(self):
        if self.context.profile.venue == "binance_usdm":
            from .binance_usdm_execution import BinanceUsdMExecutionAdapter as Adapter
        else:
            from .okx_swap_execution import OKXSwapExecutionAdapter as Adapter
        if self.placement_reference is not None:
            expected = Adapter(self.context).translate(self.order, attached=self.attached,
                                                       placement_reference=self.placement_reference)
        else:
            expected = Adapter(self.context).translate(self.order, attached=self.attached)
        if (expected.route, expected.payload_json) != (self.route, self.payload_json):
            raise ValueError("venue mapping payload/route differs from its exact typed inputs")

    def to_order_command(self, timestamp, *, execution_config, execution_index, allow_modeled_execution=False):
        _boolean(allow_modeled_execution, "allow_modeled_execution")
        if not allow_modeled_execution:
            raise ValueError("explicit modeled-execution consent required; venue matching is not implied")
        self._validate_binding()
        if (self.attached or self.order.close_all or self.order.post_only
                or self.order.kind.startswith("take_profit") or self.order.trigger_source != "last"):
            raise NotImplementedError("mapping semantics are not representable by this OrderCommand profile")
        binding = self._validate_execution_config(execution_config)
        import pandas as pd
        from ..core.constraints import quantize_signed_quantity
        from ..contracts.numeric import RoundingMode
        from ..core.orders import OrderCommand
        from ..core.schema import OrderSide, OrderType, TimeInForce
        timestamp = pd.Timestamp(timestamp)
        binding.update(self._opening_binding(timestamp,execution_config.execution_contract,execution_index))
        definition = self.context.definition
        def exact_float(quantum, count):
            if count is None:
                return None
            value = float(quantum.amount(count))
            if quantum.count(value) != count:
                raise ValueError("legacy float boundary cannot preserve the exact tick/lot count")
            return value
        quantity = exact_float(definition.quantity_step, self.order.lots)
        preflight = quantize_signed_quantity(quantity,1.,1.,float(definition.quantity_step.amount(1)),0.,0.)
        if definition.quantity_step.count(preflight,RoundingMode.HALF_EVEN) != self.order.lots:
            raise ValueError("legacy quantity preflight cannot preserve the requested lot count")
        from dataclasses import replace
        from ..core.venue_command import venue_digest
        command = OrderCommand(timestamp=timestamp, symbol=definition.instrument_id,
            side=OrderSide.BUY if self.order.side == 1 else OrderSide.SELL,
            order_type=OrderType(self.order.kind), qty=quantity,
            price=exact_float(definition.price_tick, self.order.limit_ticks),
            trigger_price=exact_float(definition.price_tick, self.order.trigger_ticks),
            tif=TimeInForce(self.order.tif), reduce_only=self.order.reduce_only,
            expires_at=None if self.order.expires_at_ns is None else pd.Timestamp(self.order.expires_at_ns,tz="UTC"),
            order_id=self.order.client_id, metadata={"venue_execution_mapping_v1":self.to_metadata(),
                "venue_modeled_execution_binding_v2":binding})
        return replace(command, venue_digest=venue_digest(command))

    def _opening_binding(self, timestamp, profile, index):
        import pandas as pd
        if (not isinstance(index,pd.DatetimeIndex) or index.tz is None or index.hasnans
                or not index.is_unique or not index.is_monotonic_increasing or len(index)<2
                or len(index)!=len(profile.opening_ns)):
            raise ValueError("execution requires an exact aware chronological calendar aligned to opening clocks")
        index=index.as_unit("ns")
        previous=None
        for opening,closing in zip(profile.opening_ns,index.asi8):
            if (opening<=-(2**63) or opening>=closing or (previous is not None and opening<previous)):
                raise ValueError("execution calendar and profile opening clocks overlap or are invalid")
            previous=int(closing)
        if timestamp.tzinfo is None or pd.isna(timestamp):
            raise ValueError("command requires an aware effective close-label timestamp")
        row=int(index.get_indexer([timestamp])[0])
        if row<0:
            raise ValueError("command timestamp is outside the exact execution calendar")
        if row==0:
            raise ValueError("initial snapshot bar cannot execute a venue command")
        opening=int(profile.opening_ns[row])
        if self.placement_reference is not None and opening != self.context.decision_ns:
            raise ValueError("conditional placement reference is bound to another opening frontier")
        if opening<self.context.decision_ns:
            raise ValueError("mapped decision is after the actual opening; command cannot be backdated")
        context = self.context
        if any(
            not record.window.permits(opening, context.known_at_ns,
                                      allow_counterfactual=context.allow_counterfactual)
            for record in (context.profile, context.definition)
        ):
            raise ContractError("POLICY_CHANGED_BEFORE_OPEN", "effective_opening_ns",
                                "resolve the applicable policy and definition again before lowering")
        ends = [record.window.effective_to_ns for record in (context.profile, context.definition)
                if record.window.effective_to_ns is not None]
        expiry=self.order.expires_at_ns
        if expiry is not None:
            if expiry<=opening:
                raise ValueError("GTD order is expired at the actual opening")
            if expiry not in {*profile.opening_ns,*map(int,index.asi8)}:
                raise ValueError("GTD expiry must name an explicit opening or closing boundary")
            if self.context.profile.venue=="binance_usdm" and expiry<=opening+600*10**9:
                raise ValueError("Binance GTD requires more than 600 seconds after the actual opening")
        from ..core.venue_command import calendar_digest
        digest = calendar_digest(index, profile)
        return dict(schema="quantbt.venue-modeled-execution-binding.v2",bar_index=row,
            command_timestamp_semantics="effective_bar_close_label",effective_opening_ns=opening,
            closing_label_ns=int(index.asi8[row]), calendar_fingerprint=digest,
            **({"valid_until_ns": min(ends)} if ends else {}))

    def _validate_execution_config(self, config):
        from ..endpoint import EndpointConfig
        from ..core.constraints import build_quantity_constraints, _instrument_map
        from ..core.event_chronology_contract import ChronologicalOHLCV1
        from ..core.schema import MarginMode, OmsMode
        from ..contracts.numeric import DecimalQuantumV1
        if type(config) is not EndpointConfig or config.mode not in {"orders", "native_event_strategy"}:
            raise TypeError("exact original event EndpointConfig required for modeled lowering")
        if config.backend != "native_event" or config.metadata.get("financial_contract") is not None:
            raise NotImplementedError("modeled OrderCommand requires the original native-event account")
        if type(config.execution_contract) is not ChronologicalOHLCV1:
            raise ValueError("modeled venue commands require an explicit chronological OHLC profile")
        definition = self.context.definition
        symbol = definition.instrument_id
        if (config.symbols is None or symbol not in config.symbols
                or config.account.base_currency != definition.units.settlement_asset
                or config.account.margin_mode is not MarginMode.CROSS or config.account.oms_mode is not OmsMode.NETTING):
            raise ValueError("execution symbol/currency/netting/cross scope differs from venue mapping")
        size = config.contract_size.get(symbol) if isinstance(config.contract_size, dict) else config.contract_size
        if DecimalQuantumV1(definition.units.multiplier).count(size) != 1:
            raise ValueError("execution contract_size differs from the explicit product multiplier")
        instrument = _instrument_map(config.instruments).get(symbol)
        if instrument is None or definition.price_tick.count(instrument.tick_size) != 1:
            raise ValueError("execution requires the exact instrument price grid")
        if DecimalQuantumV1(definition.units.multiplier).count(instrument.contract_size) != 1:
            raise ValueError("execution instrument multiplier differs from the product")
        constraints = build_quantity_constraints([symbol], instruments=config.instruments,
            qty_step=config.qty_step, lot_size=config.lot_size, slot_size=config.slot_size,
            min_qty=config.min_qty, min_notional=config.min_notional)
        if (definition.quantity_step.count(constraints.qty_step[0]) != 1
                or definition.quantity_step.count(constraints.min_qty[0]) != self.context.minimum_lots):
            raise ValueError("effective execution lot/minimum grid differs from venue mapping")
        minimum = max(float(constraints.min_notional[0]), float(instrument.min_notional),
            float(config.execution.min_order_notional))
        if validate_rate(minimum) != validate_rate(self.context.minimum_notional):
            raise ValueError("effective execution minimum notional differs from venue mapping")
        return dict(symbol=symbol, currency=config.account.base_currency,
            multiplier=amount(DecimalQuantumV1(definition.units.multiplier),1),
            price_quantum=amount(definition.price_tick,1),
            quantity_quantum=amount(definition.quantity_step,1), minimum_lots=self.context.minimum_lots,
            minimum_notional=self.context.minimum_notional,
            execution_policy_fingerprint=config.execution_contract.fingerprint)


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueConditionalOrderMappingV1(VenueOrderMappingV1):
    """A mapping with direction evidence for a new independent conditional."""

    placement_reference: VenuePlacementReferenceV1 = field()

    def __post_init__(self):
        VenueOrderMappingV1.__post_init__(self)
        if self.context.profile.venue != "okx_swap":
            raise ValueError("conditional placement references require the OKX SWAP adapter")
        validate_okx_placement(self.context, self.order, self.placement_reference, self.attached)


def mapping(context, order, route, payload, attached=(), *, placement_reference=None):
    payload_json = canonical_json(payload)
    if placement_reference is None:
        return VenueOrderMappingV1(context, order, route, payload_json, attached)
    return VenueConditionalOrderMappingV1(context, order, route, payload_json, attached,
                                          placement_reference=placement_reference)
