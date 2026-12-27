"""Lower bounded BAR1M observations to the existing native owner."""

from dataclasses import dataclass, replace
from decimal import Decimal, localcontext
from fractions import Fraction

from ..contracts._shared import content_digest
from ..contracts.bar1m import MODELED_BAR_PATH_LIFECYCLE_POLICY, Bar1MCloseInputsV1
from ..contracts.bundle import _confirmed_minute_bars, _verified_content
from ..contracts.data import DataIntervalV1, _check
from ..contracts.information import InformationKeyV1, InformationRevisionV1, InformationViewV1
from ..contracts.minute_resolution import resolve_minute_data
from ..core.financial_audit import FinancialAuditedReplayRequestV2
from ..core.financial_transport import FinancialExecutionRequestV1
from ..core.liquidity_execution import (
    MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY,
    MODELED_BAR_PATH_CAPABILITY, MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY, MODELED_BAR_PATH_PROTECTION_CAPABILITY,
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionProfile, ModeledBarPathEventV1,
    ModeledBarPathCrossMarketProfileV1, ModeledBarPathLifecycleProfileV1, ModeledBarPathRiskProfileV1,
    ModeledBarPathPooledMarketProfileV1, ModeledBarPathSuffixProfileV1,
)
from ..core.order_execution import FEEDBACK_POLICIES, OrderExecutionBundle
from ..core.order_maintenance import (
    BAR1M_CROSS_POOL_DELAYED_CAPABILITY, BAR1M_CROSS_POOL_FUNDING_CAPABILITY,
    BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY,
    BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY, BAR1M_DETECTION_KIND, BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY,
    KIND as MAINTENANCE_KIND,
)
from ..metrics._financial_wfo_identity import request_identity
from .bar1m_active_maintenance import (CONTRACT as ACTIVE_MAINTENANCE_CONTRACT, PreparedBar1MActiveRiskV1,
                                       bind_active_maintenance, validate_active_maintenance_scope)
from .bar1m_cross_margin import bind_bar1m_cross_margin
from .models import (AccountModelRef, BackendDecisionReason, BackendKind, DetailLevel, ExecutionPlan, MarketLayout,
                     NumericPolicy, OutputRequirements, PathMask, RunProfile, StrategyMode,
                     TraceRequirements, WorkloadClass)

CONTRACT = "bar1m_spot_close_v1"
MINUTE_NS = 60_000_000_000
MAX_CLOCK = (1 << 63) - 1


def _verified(bundle):
    manifest, rows, _, witness = _verified_content(bundle.manifest_bytes, bundle.rows_bytes, bundle.request)
    return manifest, rows, content_digest(witness)


def _layer(manifest, row, inputs, *, allow_legacy_assets):
    layer = next(candidate for candidate in manifest.layers
                 if (candidate.instrument_id, candidate.kind, candidate.role) == row.key)
    assets = (layer.base_asset_id, layer.quote_asset_id)
    _check(row.observation == "synthetic" and layer.observation == "synthetic",
           "UNSUPPORTED_BAR1M_SOURCE", "observation", "BAR1M close requires a declared synthetic bar source")
    active = getattr(inputs, "active_maintenance", None) is not None
    settlement = inputs.quote_asset_id if active else None
    _check(layer.unit == "quote_per_base;volume=base" and layer.settlement_asset_id == settlement,
           "BAR1M_UNIT_MISMATCH", "unit", "expected quote/base price and base-unit volume on the declared settlement basis")
    _check(assets == (inputs.base_asset_id, inputs.quote_asset_id)
           or (allow_legacy_assets and assets == (None, None)),
           "MARKET_ASSET_MISMATCH", "layer", "bars must match the declared synthetic execution basis")
    return layer


def _grid_count(value, scale, quantum, name, *, minimum):
    count = Fraction(Decimal(value)) * Fraction(scale) / Fraction(Decimal(quantum))
    _check(count.denominator == 1 and minimum <= count <= MAX_CLOCK,
           "BAR1M_OFF_GRID", name, "value must map exactly to the native price or lot grid")
    return count.numerator


def _event(row, layer, instrument, inputs, sequence, *, path=None, corroboration_only=False, market_index=0):
    _check(row.clock_role == "execution_observation" and row.event_ns == row.known_ns == row.available_ns,
           "UNSUPPORTED_BAR_CLOSE_AVAILABILITY", "execution_minutes", "native matching requires an on-time trade close")
    # Contiguous bundle coverage can be supplied by the preceding row until
    # after this close. Only this minute's own validity permits its trade.
    _check(row.effective_from_ns <= row.event_ns < row.effective_to_ns,
           "BAR1M_CLOSE_NOT_EFFECTIVE", "execution_minutes", "the execution bar must be effective at its own close")
    received = row.event_ns + inputs.market_receipt_delay_ns
    _check(row.received_ns is None or row.received_ns == received,
           "BAR1M_RECEIPT_MISMATCH", "market_receipt_delay_ns", "declared delay differs from the source receipt")
    origin = inputs.clock_origin_ns
    payload = row.payload
    common = dict(
        event_id=(0, 1 << 55, 3 << 54)[market_index] + sequence, source_id=market_index + 1,
        source_sequence=sequence, symbol=instrument.symbol,
        epoch=1, sequence=sequence, previous_sequence=sequence-1 if sequence > 1 else None,
        economic_at=row.event_ns-origin, available_at=row.available_ns-origin, received_at=received-origin,
        bar_open_at=payload["open_ns"]-origin,
    )
    close = _grid_count(payload["close"], layer.price_scale, instrument.price_quantum, "close", minimum=1)
    volume = _grid_count(payload["volume"], layer.quantity_scale, instrument.quantity_quantum, "volume", minimum=0)
    if path is not None:
        ticks = {f"{name}_ticks": _grid_count(payload[name], layer.price_scale, instrument.price_quantum, name, minimum=1)
                 for name in ("open", "high", "low")}
        _check(all((instrument.lower_price_ticks is None or instrument.lower_price_ticks <= value)
                   and (instrument.upper_price_ticks is None or value <= instrument.upper_price_ticks)
                   for value in (close, *ticks.values())),
               "BAR1M_PATH_PRICE_BAND", "execution_minutes", "modeled path prices must be on the instrument's fixed band")
        return ModeledBarPathEventV1(**common, **ticks, path=path, close_ticks=close,
                                    volume_lots=0 if corroboration_only else volume)
    return LiquidityExecutionEvent(**common, kind="bar", price_ticks=close, lots=volume)


def _additional_trade_events(inputs, execution, orders, path, market, index):
    manifest, rows, identity = _verified(market.execution_minutes)
    closes = _confirmed_minute_bars(rows, market.execution_minutes.request, instrument_id=market.instrument_id,
        role="trade_price", parent=execution, known_at_ns=execution.end_ns)
    basis = _layer(manifest, closes[0], replace(inputs, cross_market=None, collateral_fx=None,
                   trading_accounts=None, third_market=None, instrument_id=market.instrument_id,
                   base_asset_id=market.base_asset_id, quote_asset_id=market.quote_asset_id or inputs.quote_asset_id),
                   allow_legacy_assets=False)
    binding = orders.instruments[index]
    events = tuple(_event(row, basis, binding, inputs, sequence, path=path, market_index=index)
                   for sequence, row in enumerate(closes, start=1))
    return events, identity


def _validate_hedge_entry(component, rows, participation_ppm):
    orders = component.order_bundle
    _check(len(orders.scheduled_commands) == 1, "BAR1M_CROSS_MARKET_ENTRY", "scheduled_commands",
           "declare one start-flat hedge entry for the first sealed minute")
    scheduled, = orders.scheduled_commands
    command = scheduled.command
    first = rows[0]
    _check(command.action == "place" and command.account == component.accounts[0]
           and command.symbol == first.symbol and command.side == -1
           and command.style == "limit" and command.tif == "gtc" and command.demand_unit == "lots"
           and not command.reduce_only and not command.post_only
           and command.price_ticks <= first.open_ticks
           and 0 < command.demand_count <= first.volume_lots * participation_ppm // 1_000_000
           and scheduled.economic_at == scheduled.available_at == scheduled.received_at <= first.bar_open_at,
           "BAR1M_CROSS_MARKET_ENTRY", "scheduled_commands", "hedge entry must fit the qualified first opening price and depth")


def _validate_pooled_entries(component, traders, first_bars, participation_ppm, scopes):
    _check(traders == component.accounts[:len(traders)], "BAR1M_CROSS_MARKET_ENTRY",
           "trading_accounts", "use the first two accounts in the exact pool roster")
    sides = {(row.payload[0], row.payload[1], order): side for row in scopes
             for order, side in zip(row.payload[2::2], row.payload[3::2], strict=True)}
    entries = set()
    lots = {bar.symbol: 0 for bar in first_bars}
    bars = {bar.symbol: bar for bar in first_bars}
    for scheduled in component.order_bundle.scheduled_commands:
        command = scheduled.command
        side = sides.get((command.account, command.symbol, command.order_id))
        owner = command.account, command.symbol, side
        first_bar = bars.get(command.symbol)
        _check(first_bar is not None and command.account in traders and owner not in entries
               and command.action == "place" and command.style == "limit"
               and command.tif == "gtc" and command.demand_unit == "lots" and command.demand_count > 0
               and not command.reduce_only and not command.post_only
               and (not scopes or (side, command.side) in ((1, 1), (2, -1)))
               and command.side * (command.price_ticks - first_bar.open_ticks) >= 0
               and scheduled.economic_at == scheduled.available_at == scheduled.received_at < first_bar.bar_open_at,
               "BAR1M_CROSS_MARKET_ENTRY", "scheduled_commands",
               "declare one eligible GTC per trading account, market and position side strictly before the first Open")
        entries.add(owner)
        lots[command.symbol] += command.demand_count
    _check(all(any(account == trader for account, _, _ in entries) for trader in traders[1:])
           and all(0 < lots[bar.symbol] <= bar.volume_lots * participation_ppm // 1_000_000
                   for bar in first_bars[1:]),
           "BAR1M_CROSS_MARKET_ENTRY", "scheduled_commands",
           "bind the second trading account and share each additional market's qualified opening depth")


@dataclass(frozen=True, slots=True)
class PreparedBar1MCloseV1:
    request: FinancialExecutionRequestV1
    information: InformationViewV1
    plan: ExecutionPlan
    # Immutable projection facts retained on the resulting public execution.
    provenance: tuple[tuple[str, str | int | None], ...]
    feedback_policy: str
    active_risk_evidence: PreparedBar1MActiveRiskV1 | None = None

    def maintenance_command_validator(self):
        """Reserve the same mandate identities for finite and cumulative admission."""
        from ..core.financial_hedge import MAINTENANCE as HEDGE_MAINTENANCE, hedge_setup
        if self.active_risk_evidence is None:
            return None
        rows = tuple(row.payload for row in self.request.financial.carry_bundle.events
                     if row.kind in (MAINTENANCE_KIND, BAR1M_DETECTION_KIND, HEDGE_MAINTENANCE))
        orders, tasks, commands = ({payload[index] for payload in rows} for index in (2, 3, 4))
        provenance = dict(self.provenance)
        trader = provenance.get("native_trading_account")
        hedge_traders = {row.payload[0] for row in hedge_setup(self.request.financial)}
        traders = hedge_traders or {trader}
        cross_market = provenance.get("native_cross_market_maintenance")

        def validate(batch):
            if cross_market and batch:
                raise ValueError("BAR1M_CROSS_MARKET_SCOPE: the joint campaign takes no callback orders")
            if any(command.order_id in orders or command.task_id in tasks or command.command_id in commands
                   for command in batch):
                raise ValueError("BAR1M_RISK_IDENTITY: callback cannot use reserved maintenance identities")
            if trader is not None and any(command.action == "place" and command.account not in traders for command in batch):
                raise ValueError("BAR1M_CROSS_MARGIN_SCOPE: the collateral-only member cannot trade")

        return validate

    def metadata(self, *, horizon=None, native=None):
        metadata = {"execution_plan": self.plan.to_dict(), "bar1m_close_v1": dict(self.provenance)}
        if self.active_risk_evidence is not None:
            cutoff = self.request.financial.as_of if horizon is None else horizon
            risk_metadata = self.active_risk_evidence.metadata(cutoff)
            if "funded_episode_attribution" in risk_metadata and callable(
                    getattr(native, "modeled_bar_funding_episodes_v1", None)):
                risk_metadata["funded_episode_attribution"] = "NATIVE_POSITION_EPISODE"
            metadata[ACTIVE_MAINTENANCE_CONTRACT] = risk_metadata
        return metadata


def prepare_bar1m_close(request, inputs, *, feedback_policy):
    """Validate byte ownership and clock roles before loading the native owner."""
    if type(inputs) is not Bar1MCloseInputsV1 or type(request) is not FinancialExecutionRequestV1:
        raise TypeError("BAR1M close requires exact Bar1MCloseInputsV1 and FinancialExecutionRequestV1")
    _check(type(feedback_policy) is str and feedback_policy in FEEDBACK_POLICIES,
           "BAR1M_FEEDBACK_POLICY", "feedback_policy",
           "select explicit sequential or sealed feedback")
    request.validate_components()
    component = request.financial
    orders = component.order_bundle
    from ..core.financial_hedge import hedge_setup

    scopes = hedge_setup(component)
    path = getattr(inputs, "modeled_path", None)
    arrival_policy = getattr(inputs, "modeled_arrival_policy", None)
    suffix = arrival_policy is not None
    _check(not suffix or (type(arrival_policy) is str and arrival_policy == "equal_thirds_v1"
                         and path in ("OHLC", "OLHC")),
           "BAR1M_MODELED_ARRIVAL_POLICY", "modeled_arrival_policy",
           "equal_thirds_v1 requires an explicit modeled path")
    lifecycle_policy = getattr(inputs, "modeled_lifecycle_policy", None)
    _check(lifecycle_policy is None or (type(lifecycle_policy) is str
           and lifecycle_policy == MODELED_BAR_PATH_LIFECYCLE_POLICY and suffix),
           "BAR1M_MODELED_LIFECYCLE_POLICY", "modeled_lifecycle_policy",
           "native_limit_lifecycle_v1 requires equal_thirds_v1 and an explicit OHLC or OLHC path")
    active = getattr(inputs, "active_maintenance", None) is not None
    pool = getattr(inputs, "cross_margin_pool_id", None)
    cross = getattr(inputs, "cross_market", None)
    traders = getattr(inputs, "trading_accounts", None)
    third = getattr(inputs, "third_market", None)
    if active:
        inputs.__post_init__()
    _check(type(component) is FinancialAuditedReplayRequestV2
           and type(orders) is OrderExecutionBundle and len(orders.instruments) == 1 + (cross is not None) + (third is not None)
           and len(component.accounts) == (1 if pool is None else
                                           2 + len(getattr(inputs, "additional_collateral_accounts", ())))
           and orders.instruments[0].kind == ("position" if active else "spot")
           and component.admission == "model_proposal" and component.retention == "audit",
           "UNSUPPORTED_BAR1M_SCOPE", "financial_request", "expected the account roster for the explicitly declared profile")
    _check(orders.liquidity_bundle is None and not orders.opportunities and not orders.recorded_reports,
           "BAR1M_MIXED_LIQUIDITY", "financial_request", "minute data is the sole execution observation source")
    instrument = orders.instruments[0]
    if active:
        validate_active_maintenance_scope(component, inputs)
    else:
        _check(len(component.currencies) == 2 and {instrument.base, instrument.quote} == {0, 1}
               and component.reporting_currency == instrument.quote and component.risk_request is None
               and component.product_bundle is None and component.observation_plan is None
               and not component.instruments and not component.opening_positions
               and not component.operations and not component.opening_reservations and not component.opening_transfer_claims
               and (component.carry_bundle is None or not component.carry_bundle.events)
               and orders.initial_risk is None and orders.risk_observation_plan is None
               and orders.package_bundle is None and orders.business_response_plan is None,
               "UNSUPPORTED_BAR1M_SCOPE", "financial_request", "margin, product and package profiles require separate qualification")
        available_assets = (instrument.base, instrument.quote) if path is not None else (instrument.quote,)
        _check(all(account == component.accounts[0] and currency in available_assets
                   and len(amounts) == 7 and amounts[0] >= 0 and not any(amounts[1:])
                   for account, currency, amounts in component.opening_balances),
               "UNSUPPORTED_BAR1M_SCOPE", "opening_balances", "cash spot requires available opening balances without holds or debts")
    protection = orders.algorithm_bundle is not None
    _check(not protection or suffix, "UNSUPPORTED_MODELED_BAR_PATH_PROTECTION", "financial.order_bundle.algorithm_bundle",
           "native protection requires equal_thirds_v1 on an explicit modeled path")
    if path is not None:
        _check(all(currency.principal_limit == 0 for currency in component.currencies),
               "UNSUPPORTED_BAR1M_SCOPE", "currencies", "modeled paths forbid borrowing")
        _check(not orders.fee_profiles, "UNSUPPORTED_BAR1M_SCOPE", "fee_profiles",
               "modeled paths use the instrument's static fee terms")
        _check(inputs.market_receipt_delay_ns > 0 and orders.profile.feedback_latency_ns > 0,
               "BAR1M_MODELED_PATH_FEEDBACK", "market_receipt_delay_ns",
               "modeled paths require positive market receipt and native feedback delays")

    parent_end = inputs.parent_interval.end_ns
    resolution = resolve_minute_data(inputs.parent_source, inputs.parent_minutes,
        instrument_id=inputs.instrument_id, parent=inputs.parent_interval, signal_role="trade_price",
        known_at_ns=parent_end)
    parent = resolution.parent_signal
    signal_manifest, _, _ = _verified(inputs.parent_source)
    parent_basis = _layer(signal_manifest, parent, inputs, allow_legacy_assets=not active)
    prefix = ()
    if not suffix:
        prior_manifest, _, _ = _verified(inputs.parent_minutes)
        prior = resolution.execution_rows[-1]
        prior_basis = _layer(prior_manifest, prior, inputs, allow_legacy_assets=True)
        prefix = (_event(prior, prior_basis, instrument, inputs, 1, path=path,
                         corroboration_only=path is not None),)
    market_manifest, rows, market_identity = _verified(inputs.execution_minutes)
    explicit_interval = getattr(inputs, "execution_interval", None)
    execution = explicit_interval or DataIntervalV1(parent_end, parent_end + MINUTE_NS)
    closes = _confirmed_minute_bars(rows, inputs.execution_minutes.request, instrument_id=inputs.instrument_id,
        role="trade_price", parent=execution, known_at_ns=execution.end_ns)
    market_basis = _layer(market_manifest, closes[0], inputs, allow_legacy_assets=False)
    # The contiguous UTC grid fixes the source sequence of every admitted prefix.
    execution_events = tuple(
        _event(close, market_basis, instrument, inputs, sequence, path=path)
        for sequence, close in enumerate(closes, start=len(prefix) + 1)
    )
    events = prefix + execution_events
    hedge_identity = third_identity = None
    if cross is not None:
        hedge_events, hedge_identity = _additional_trade_events(inputs, execution, orders, path, cross, 1)
        cohorts = (execution_events, hedge_events)
        if third is not None:
            third_events, third_identity = _additional_trade_events(inputs, execution, orders, path, third, 2)
            cohorts += (third_events,)
        if traders is None and not scopes:
            _validate_hedge_entry(component, hedge_events, inputs.participation_ppm)
        else:
            _validate_pooled_entries(component, traders or component.accounts[:1],
                                     tuple(cohort[0] for cohort in cohorts), inputs.participation_ppm, scopes)
        events = tuple(event for cohort in zip(*cohorts, strict=True) for event in cohort)

    received = parent.received_ns if inputs.parent_receipt_ns is None else inputs.parent_receipt_ns
    _check(received is not None and max(parent.available_ns, parent.effective_from_ns) <= received < parent.effective_to_ns
           and (parent.received_ns is None or received == parent.received_ns),
           "BAR1M_PARENT_RECEIPT", "parent_receipt_ns", "declare a receipt matching the source and still effective at receipt")
    origin = inputs.clock_origin_ns
    parent_clock = received-origin
    last = events[-1]
    _check(orders.started_at <= events[0].bar_open_at and execution_events[0].economic_at > parent_clock
           and component.as_of >= max(last.received_at, last.available_at + orders.profile.feedback_latency_ns),
           "BAR1M_REQUEST_HORIZON", "financial_request", "cover the parent, execution interval and the modeled feedback frontier")
    _check((cross is not None or not orders.scheduled_commands) and not orders.definition_events,
           "UNSUPPORTED_BAR1M_SCOPE", "financial_request", "the close cell uses the existing strategy and a fixed instrument grid")

    basis = (signal_manifest.dataset_id, inputs.base_asset_id, inputs.quote_asset_id, str(parent_basis.price_scale))
    parent_basis_ref = content_digest((*basis, parent_basis.settlement_asset_id) if active else basis)
    parent_identity = content_digest((parent_basis_ref, parent.to_dict(), origin, received))
    key = InformationKeyV1(inputs.instrument_id, "bar_close", "close", "parent_signal", "quote_per_base",
        signal_manifest.dataset_id, parent_basis_ref, parent.effective_to_ns-parent.event_ns-1, actors=("client",))
    # Decimal precision is bounded by the mini-bundle contract; integer-ratio
    # validation above stays independent of the process decimal context.
    with localcontext() as ctx:
        ctx.prec = 160
        ctx.Emax, ctx.Emin = 200, -200
        signal_price = Decimal(parent.payload["close"]) * parent_basis.price_scale
    view = InformationViewV1((key,), (InformationRevisionV1(key, parent.record_id, parent.record_id, 0, signal_price,
        parent.event_ns-origin, parent.effective_from_ns-origin, parent.effective_to_ns-origin,
        parent.known_ns-origin, parent.available_ns-origin, parent_clock, observation=parent.observation),), parent_identity)

    profile_args = dict(revision=1, model_id=1, maximum_age_ns=MINUTE_NS,
                        participation_ppm=inputs.participation_ppm)
    if suffix:
        if cross is not None:
            profile_type = ModeledBarPathCrossMarketProfileV1
            profile_args.update(primary_symbol=instrument.symbol, hedge_symbol=orders.instruments[1].symbol)
            if traders is not None:
                profile_type = ModeledBarPathPooledMarketProfileV1
                profile_args.update(trading_accounts=traders, third_symbol=None if third is None else orders.instruments[2].symbol)
        elif active:
            profile_type = ModeledBarPathRiskProfileV1
        else:
            profile_type = ModeledBarPathSuffixProfileV1 if lifecycle_policy is None else ModeledBarPathLifecycleProfileV1
        profile = profile_type(execution_open_at=execution.start_ns-origin, execution_end_at=execution.end_ns-origin,
                               **profile_args)
    else:
        fidelity = MODELED_BAR_PATH_CAPABILITY if path is not None else "bar_conditional"
        profile = LiquidityExecutionProfile(fidelity=fidelity, **profile_args)
    liquidity = LiquidityExecutionBundle(profile=profile, events=events)
    lowered = replace(component, order_bundle=replace(orders, liquidity_bundle=liquidity,
        decision_times=tuple(sorted(set(orders.decision_times) | {parent_clock}))))
    risk_evidence = None
    if active:
        lowered, risk_evidence = bind_active_maintenance(lowered, inputs)
        if pool is not None:
            lowered = bind_bar1m_cross_margin(lowered, pool)
    required = FinancialExecutionRequestV1(financial=lowered).handshake.required_capabilities
    handshake = replace(request.handshake, required_capabilities=tuple(set(required) | set(request.handshake.required_capabilities)))
    envelope = FinancialExecutionRequestV1(financial=lowered, handshake=handshake)
    contract = MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY if active else CONTRACT
    provenance = dict(resolution=contract, scope="EXECUTION_AND_RISK_CASH_SPOT_CLOSE", backend="rust",
        parent_source=resolution.parent_source_sha256, parent_minute_source=resolution.minute_source_sha256,
        execution_minute_source=market_identity, parent_receipt_utc_ns=received,
        parent_close_utc_ns=parent.event_ns, execution_close_utc_ns=execution.end_ns,
        market_receipt_delay_ns=inputs.market_receipt_delay_ns, origin_utc_ns=origin,
        instrument_id=inputs.instrument_id, base_asset_id=inputs.base_asset_id, quote_asset_id=inputs.quote_asset_id,
        native_symbol=instrument.symbol, native_base_currency=instrument.base, native_quote_currency=instrument.quote,
        parent_price_basis=parent_basis_ref, parent_information_fingerprint=view.fingerprint,
        participation_ppm=inputs.participation_ppm, feedback_policy=feedback_policy,
        price_kind="TRADE_CLOSE", ancillary_market_roles="UNUSED_IN_CASH_SPOT_CLOSE_CELL")
    if path is not None:
        provenance.update(execution_start_utc_ns=execution.start_ns, execution_minute_count=len(closes),
                          scope="EXECUTION_CASH_SPOT_MODELED_PATH", clock_model="MODELED_PATH_AT_CLOSE",
                          price_kind="TRADE_OHLC_MODELED_PATH", intraminute_path=path,
                          prior_corroboration_capacity="ZERO")
        if suffix:
            provenance.update(scope="EXECUTION_CASH_SPOT_MODELED_PATH_SUFFIX",
                              clock_model="MODELED_EQUAL_THIRDS_AT_CLOSE", modeled_arrival_policy=arrival_policy,
                              prior_corroboration_capacity="NOT_ADMITTED")
            if lifecycle_policy is not None:
                provenance.update(scope="EXECUTION_CASH_SPOT_MODELED_PATH_LIFECYCLE",
                                  modeled_lifecycle_policy=lifecycle_policy)
            if protection:
                provenance["native_protection"] = MODELED_BAR_PATH_PROTECTION_CAPABILITY
                if lifecycle_policy is not None:
                    provenance["native_lifecycle_protection"] = MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY
    elif explicit_interval is not None:
        provenance.update(execution_start_utc_ns=execution.start_ns, execution_minute_count=len(closes),
                          clock_model="TRADE_CLOSE_ONLY")
    account_model = AccountModelRef.NATIVE_CURRENCY_CASH_SPOT
    from ..core.financial_hedge import (
        BAR1M_CAPABILITY as HEDGE_BAR1M, BAR1M_POOL_DELAY_CAPABILITY, BAR1M_POOL_ROSTER_CAPABILITY,
        BAR1M_CROSS_MARKET_CAPABILITY as HEDGE_CROSS_MARKET,
    )
    if active:
        account_model = AccountModelRef.NATIVE_CURRENCY_LINEAR_ISOLATED_GROSS
        provenance.update(scope="EXECUTION_LINEAR_ISOLATED_GROSS_MODELED_PATH_ACTIVE_MAINTENANCE",
                          native_active_maintenance=MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY,
                          active_maintenance_evidence=content_digest(risk_evidence),
                          native_quote_currency=component.instruments[0].settlement,
                          ancillary_market_roles="QUALIFIED_MARK_FX_AND_INDEPENDENT_EXECUTABLE_QUOTE")
        if pool is not None:
            account_model = AccountModelRef.NATIVE_CURRENCY_LINEAR_SHARED_GROSS_POOL
            provenance.update(scope="EXECUTION_LINEAR_SHARED_GROSS_POOL_MODELED_PATH_ACTIVE_MAINTENANCE",
                              native_margin_pool_id=pool, native_trading_account=component.accounts[0])
            from ..core.financial_hedge import BAR_JOINT_CAPABILITY
            if BAR_JOINT_CAPABILITY in required:
                account_model = AccountModelRef.NATIVE_CURRENCY_LINEAR_SHARED_STRESS_POOL
                provenance.update(scope="EXECUTION_LINEAR_SHARED_STRESS_POOL_MODELED_PATH_ACTIVE_MAINTENANCE",
                                  native_joint_hedge_margin=BAR_JOINT_CAPABILITY)
            if traders is None and BAR1M_POOL_ROSTER_CAPABILITY not in required:
                provenance["native_collateral_only_account"] = component.accounts[1]
            if getattr(inputs, "additional_collateral_accounts", ()):
                donor_start = 1 if traders is None else 2
                provenance["native_collateral_only_accounts"] = component.accounts[donor_start:]
        priority = getattr(inputs.active_maintenance, "pooled_priority", None)
        if priority is not None:
            provenance["native_pooled_maintenance_priority"] = priority.arrival_event_ids
        if HEDGE_BAR1M in required:
            provenance.update(scope="EXECUTION_LINEAR_PHYSICAL_HEDGE_MODELED_PATH",
                              native_physical_hedge=HEDGE_BAR1M)
            if BAR1M_POOL_ROSTER_CAPABILITY in required:
                hedge_accounts = {row.payload[0] for row in scopes}
                provenance.update(native_hedge_trading_accounts=tuple(
                                      account for account in component.accounts if account in hedge_accounts),
                                  native_physical_hedge_pool_roster=BAR1M_POOL_ROSTER_CAPABILITY)
            if BAR1M_POOL_DELAY_CAPABILITY in required:
                provenance["native_physical_hedge_pool_delay"] = BAR1M_POOL_DELAY_CAPABILITY
        if cross is not None:
            provenance.update(scope="EXECUTION_LINEAR_TWO_MARKET_SHARED_GROSS_POOL_MODELED_PATH",
                              native_cross_market_maintenance=profile.fidelity,
                              hedge_instrument_id=cross.instrument_id, hedge_symbol=orders.instruments[1].symbol,
                              hedge_execution_minute_source=hedge_identity)
            if BAR1M_CROSS_POOL_DELAYED_CAPABILITY in required:
                provenance.update(scope="EXECUTION_LINEAR_TWO_MARKET_SHARED_GROSS_POOL_DELAYED_MAINTENANCE",
                                  native_cross_pool_delayed_maintenance=BAR1M_CROSS_POOL_DELAYED_CAPABILITY)
            if BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY in required:
                provenance["native_cross_pool_multi_delay"] = BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY
            if BAR1M_CROSS_POOL_FUNDING_CAPABILITY in required:
                provenance.update(
                    scope="EXECUTION_LINEAR_TWO_MARKET_SHARED_GROSS_POOL_FUNDED_DELAYED_MAINTENANCE",
                    native_cross_pool_funding=BAR1M_CROSS_POOL_FUNDING_CAPABILITY,
                )
            if BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY in required:
                provenance["native_cross_pool_funding_schedule"] = BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY
            if traders is not None:
                provenance.update(scope="EXECUTION_LINEAR_TWO_TRADER_SHARED_GROSS_POOL_MODELED_PATH",
                                  native_pooled_trading_accounts=traders)
                if third is not None:
                    provenance.update(third_instrument_id=third.instrument_id, third_symbol=orders.instruments[2].symbol,
                                      third_execution_minute_source=third_identity)
            if BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY in required:
                provenance["native_owned_funding_schedule"] = BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY
            if HEDGE_CROSS_MARKET in required:
                provenance["native_physical_hedge_cross_market"] = HEDGE_CROSS_MARKET
            collateral_fx = getattr(inputs, "collateral_fx", None)
            if collateral_fx is not None:
                provenance["native_collateral_fx"] = (
                    collateral_fx.donor_account, collateral_fx.binding.native_id,
                    collateral_fx.binding.requirement.instrument_id, collateral_fx.source.fingerprint,
                )
    plan = ExecutionPlan(contract, WorkloadClass.PYTHON_CALLBACK, BackendKind.RUST,
        BackendDecisionReason.EXPLICIT_RUST_CERTIFIED, StrategyMode.PYTHON_CALLBACK_COMPAT, RunProfile.AUDIT,
        OutputRequirements(dense_paths=PathMask.NONE, fill_detail=DetailLevel.FULL, event_detail=DetailLevel.FULL,
                           active_order_detail=DetailLevel.FULL, materialize_pandas=False),
        TraceRequirements(enabled=True, schema="financial_native_audit_v1"), NumericPolicy(), MarketLayout.ALIGNED_OHLCV,
        account_model, handshake.fingerprint,
        request_identity(lowered), content_digest(provenance)).with_fingerprint()
    return PreparedBar1MCloseV1(envelope, view, plan, tuple(provenance.items()), feedback_policy, risk_evidence)
