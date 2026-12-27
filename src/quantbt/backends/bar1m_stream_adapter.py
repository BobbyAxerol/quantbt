"""Continue the scoped BAR1M close plan in the existing native stream V2."""

from dataclasses import asdict, dataclass, field, fields, replace
from hashlib import sha256
from types import MappingProxyType

from ..contracts._shared import content_digest, require_digest
from ..contracts.bar1m import MODELED_BAR_PATH_LIFECYCLE_POLICY
from ..core.carry import CarryBundle, FUNDING_PAIR_KINDS
from ..core.financial_hedge import (
    BAR1M_CAPABILITY as HEDGE_BAR1M, BAR1M_POOL_DELAY_CAPABILITY, BAR1M_POOL_ROSTER_CAPABILITY,
    BAR1M_CROSS_MARKET_CAPABILITY as HEDGE_CROSS_MARKET,
    MAINTENANCE as HEDGE_MAINTENANCE, bar1m_hedge_profile, hedge_setup,
)
from ..core.financial_audit import FinancialAuditedReplayRequestV2
from ..core.financial_execution_binding import prepare_financial_binding
from ..core.financial_replay import native_financial_module
from ..core.financial_transport import FinancialExecutionRequestV1
from ..core.liquidity_execution import (
    MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY, MODELED_BAR_PATH_CAPABILITY, MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY,
    MODELED_BAR_PATH_LIFECYCLE_CAPABILITY, MODELED_BAR_PATH_MAINTENANCE_FIDELITIES,
    MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY, MODELED_BAR_PATH_PROTECTION_CAPABILITY,
    MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY, MODELED_BAR_PATH_SUFFIX_CAPABILITY, LiquidityExecutionBundle,
    ModeledBarPathCrossMarketProfileV1, ModeledBarPathLifecycleProfileV1, ModeledBarPathRiskProfileV1,
    ModeledBarPathPooledMarketProfileV1, ModeledBarPathSuffixProfileV1, modeled_bar_path_capabilities,
)
from ..core.order_execution import FEEDBACK_POLICIES
from ..core.order_maintenance import (
    BAR1M_COLLATERAL_FX_CAPABILITY,
    BAR1M_CROSS_MINUTE_CAPABILITY, BAR1M_CROSS_POOL_DELAYED_CAPABILITY, BAR1M_CROSS_POOL_FUNDING_CAPABILITY,
    BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY,
    BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY,
    BAR1M_DETECTION_KIND,
    BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY, BAR1M_POOLED_PRIORITY_CAPABILITY,
    KIND as MAINTENANCE,
    modeled_extra_collateral_wallets,
)
from ..core.risk import BAR1M_EXPANDED_POOL_CAPABILITY
from ..optimization.work_capture import _safe_note
from ..planning.bar1m import CONTRACT, PreparedBar1MCloseV1
from ._financial_callback import dispatch_callback
from .financial_order_adapter import FinancialOrderContext
from .financial_stream_adapter import NativeFinancialStreamSessionV2


_NATIVE_STATE = "quantbt.financial_input_stream_state.v2"
_CHECKPOINT_SCHEMA = "quantbt.bar1m_close_stream_checkpoint.v1"


@dataclass(frozen=True, slots=True)
class _Progress:
    schema: str
    root_identity: str
    generation: int
    horizon: int
    input_identity: str
    execution_source: str
    finalized: bool


@dataclass(frozen=True, slots=True)
class Bar1MCloseCheckpointV1:
    """Opaque native packet with a digest over its plan and progress custody."""

    plan_fingerprint: str
    root_horizon: int
    root_binding: str
    current_binding: str
    progress: _Progress
    parent_delivered: bool
    caller_schema: str
    caller_sha256: str
    packet_sha256: str
    packet: bytes = field(repr=False)

    @property
    def fingerprint(self):
        return content_digest((_CHECKPOINT_SCHEMA, self.plan_fingerprint,
            self.root_horizon, self.root_binding, self.current_binding, self.progress,
            self.parent_delivered, self.caller_schema, self.caller_sha256, self.packet_sha256))

    def manifest(self):
        """Keep the portable metadata separate from the existing native bytes."""
        return {"schema": _CHECKPOINT_SCHEMA, **{
            item.name: asdict(self.progress) if item.name == "progress" else getattr(self, item.name)
            for item in fields(self) if item.name != "packet"
        }}

    @classmethod
    def from_manifest(cls, manifest, packet):
        """Read exact JSON-shaped metadata, then use restore for custody checks."""
        expected = {item.name for item in fields(cls)} - {"packet"}
        if (cls is not Bar1MCloseCheckpointV1 or type(manifest) is not dict or type(packet) is not bytes
                or set(manifest) != expected | {"schema"} or manifest["schema"] != _CHECKPOINT_SCHEMA):
            raise ValueError("invalid BAR1M checkpoint manifest")
        progress = manifest["progress"]
        if type(progress) is not dict or set(progress) != {item.name for item in fields(_Progress)}:
            raise ValueError("invalid BAR1M checkpoint progress manifest")
        return cls(packet=packet, progress=_Progress(**progress), **{
            key: manifest[key] for key in expected - {"progress"}
        })


def _validate_plan(prepared):
    if type(prepared) is not PreparedBar1MCloseV1 or type(prepared.request) is not FinancialExecutionRequestV1:
        raise TypeError("BAR1M continuation requires an exact prepared close plan")
    component = prepared.request.financial
    plan = prepared.plan
    provenance = dict(prepared.provenance)
    active_maintenance = provenance.get("native_active_maintenance")
    if (type(component) is not FinancialAuditedReplayRequestV2 or type(component.carry_bundle) is not CarryBundle
            or (active_maintenance is None and component.carry_bundle.events)):
        raise ValueError("BAR1M continuation requires an audited component and an explicit empty CarryBundle")
    capabilities = prepared.request.handshake.required_capabilities
    hedge = HEDGE_BAR1M if bar1m_hedge_profile(component) else None
    if provenance.get("native_physical_hedge") != hedge or (hedge is not None and hedge not in capabilities):
        raise ValueError("BAR1M continuation physical hedge policy mismatch")
    hedge_accounts = {row.payload[0] for row in hedge_setup(component)}
    hedge_roster = BAR1M_POOL_ROSTER_CAPABILITY if hedge is not None and len(hedge_accounts) == 2 else None
    hedge_delay = BAR1M_POOL_DELAY_CAPABILITY if (
        hedge is not None and len(component.accounts) > 1
        and any(event.kind == BAR1M_DETECTION_KIND for event in component.carry_bundle.events)
    ) else None
    hedge_joint = HEDGE_CROSS_MARKET if hedge is not None and len(component.instruments) > 1 else None
    hedge_traders = tuple(account for account in component.accounts if account in hedge_accounts) if hedge_roster else None
    if (provenance.get("native_physical_hedge_pool_roster") != hedge_roster
            or provenance.get("native_physical_hedge_pool_delay") != hedge_delay
            or provenance.get("native_physical_hedge_cross_market") != hedge_joint
            or any(cap not in capabilities for cap in (hedge_roster, hedge_delay, hedge_joint) if cap is not None)
            or provenance.get("native_hedge_trading_accounts") != hedge_traders):
        raise ValueError("BAR1M continuation physical hedge pool policy mismatch")
    binding = prepare_financial_binding(prepared.request)
    orders = component.order_bundle
    path = provenance.get("intraminute_path")
    arrival_policy = provenance.get("modeled_arrival_policy")
    lifecycle_policy = provenance.get("modeled_lifecycle_policy")
    expected_fidelity = "bar_conditional"
    expected_profile = ModeledBarPathSuffixProfileV1
    pooled_traders = provenance.get("native_pooled_trading_accounts")
    if path in ("OHLC", "OLHC"):
        expected_fidelity = (MODELED_BAR_PATH_SUFFIX_CAPABILITY if arrival_policy == "equal_thirds_v1"
                             else MODELED_BAR_PATH_CAPABILITY)
    if lifecycle_policy is not None:
        if (type(lifecycle_policy) is not str or lifecycle_policy != MODELED_BAR_PATH_LIFECYCLE_POLICY
                or expected_fidelity != MODELED_BAR_PATH_SUFFIX_CAPABILITY
                or (active_maintenance is None and MODELED_BAR_PATH_LIFECYCLE_CAPABILITY not in capabilities)):
            raise ValueError("BAR1M continuation lifecycle policy mismatch")
        expected_fidelity = MODELED_BAR_PATH_LIFECYCLE_CAPABILITY
        expected_profile = ModeledBarPathLifecycleProfileV1
    if active_maintenance is not None:
        if (prepared.active_risk_evidence is None
                or provenance.get("active_maintenance_evidence") != content_digest(prepared.active_risk_evidence)
                or active_maintenance != MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY
                or lifecycle_policy is None or active_maintenance not in capabilities
                or "financial_stream_committed_risk_report_v1" not in capabilities
                or component.risk_request is None or orders is None or orders.algorithm_bundle is None):
            raise ValueError("BAR1M continuation active maintenance policy mismatch")
        expected_fidelity = MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY
        expected_profile = ModeledBarPathRiskProfileV1
        if provenance.get("native_cross_market_maintenance") is not None:
            expected_fidelity = (MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY if pooled_traders is None
                                 else MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY)
            expected_profile = (ModeledBarPathCrossMarketProfileV1 if pooled_traders is None
                                else ModeledBarPathPooledMarketProfileV1)
            if (provenance["native_cross_market_maintenance"] != expected_fidelity
                    or expected_fidelity not in capabilities):
                raise ValueError("BAR1M continuation cross-market maintenance policy mismatch")
        if pooled_traders is not None:
            profile = getattr(orders.liquidity_bundle, "profile", None)
            if (type(profile) is not ModeledBarPathPooledMarketProfileV1
                    or profile.trading_accounts != pooled_traders or pooled_traders != component.accounts[:2]
                    or profile.third_symbol != provenance.get("third_symbol")
                    or not set(modeled_bar_path_capabilities(orders.liquidity_bundle)) <= set(capabilities)):
                raise ValueError("BAR1M continuation pooled trading roster mismatch")
    delayed_cross_pool = (expected_fidelity in (MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY,
                                                MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY)
                          and any(event.kind == BAR1M_DETECTION_KIND for event in component.carry_bundle.events))
    delayed_capability = BAR1M_CROSS_POOL_DELAYED_CAPABILITY if delayed_cross_pool else None
    if (provenance.get("native_cross_pool_delayed_maintenance") != delayed_capability
            or (delayed_capability is not None and delayed_capability not in capabilities)):
        raise ValueError("BAR1M continuation delayed cross-pool maintenance policy mismatch")
    multi_delay = delayed_cross_pool and sum(
        event.kind == BAR1M_DETECTION_KIND for event in component.carry_bundle.events) > 1
    multi_delay_capability = BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY if multi_delay else None
    if (provenance.get("native_cross_pool_multi_delay") != multi_delay_capability
            or (multi_delay_capability is not None and multi_delay_capability not in capabilities)):
        raise ValueError("BAR1M continuation multiple cross-pool maintenance policy mismatch")
    priority = tuple(row.event_id for row in sorted(component.carry_bundle.events, key=lambda row: row.microstep)
                     if row.microstep > 0 and row.kind in (MAINTENANCE, HEDGE_MAINTENANCE))
    donor_start = 1 if pooled_traders is None else 2
    if (provenance.get("native_pooled_maintenance_priority") != (priority or None)
            or bool(priority) != (BAR1M_POOLED_PRIORITY_CAPABILITY in capabilities)
            or provenance.get("native_collateral_only_accounts") != (
                component.accounts[donor_start:] if BAR1M_EXPANDED_POOL_CAPABILITY in capabilities else None)):
        raise ValueError("BAR1M continuation pooled maintenance priority or collateral roster mismatch")
    collateral_fx = provenance.get("native_collateral_fx")
    if (bool(collateral_fx) != (BAR1M_COLLATERAL_FX_CAPABILITY in capabilities)
            or collateral_fx and (collateral_fx[:2],) != modeled_extra_collateral_wallets(component)):
        raise ValueError("BAR1M continuation collateral FX authority mismatch")
    funding = any(event.kind in FUNDING_PAIR_KINDS for event in component.carry_bundle.events)
    funding_capability = (BAR1M_CROSS_POOL_FUNDING_CAPABILITY
                          if delayed_cross_pool and pooled_traders is None and hedge_joint is None and funding else None)
    if (provenance.get("native_cross_pool_funding") != funding_capability
            or (funding_capability is not None and funding_capability not in capabilities)):
        raise ValueError("BAR1M continuation cross-pool funding policy mismatch")
    funding_schedule = (BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY
                        if BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY in capabilities else None)
    if provenance.get("native_cross_pool_funding_schedule") != funding_schedule:
        raise ValueError("BAR1M continuation cross-pool funding schedule mismatch")
    owned_funding = (BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY
                     if (pooled_traders is not None or hedge_joint is not None) and funding else None)
    if (provenance.get("native_owned_funding_schedule") != owned_funding
            or owned_funding is not None and owned_funding not in capabilities):
        raise ValueError("BAR1M continuation owned funding schedule mismatch")
    contract = CONTRACT if active_maintenance is None else MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY
    if (plan.contract_id != contract or plan != replace(plan, plan_fingerprint="").with_fingerprint()
            or plan.request_fingerprint != binding.request_identity
            or plan.capability_fingerprint != binding.transport_identity
            or plan.projection_fingerprint != content_digest(provenance)
            or provenance.get("parent_information_fingerprint") != prepared.information.fingerprint
            or prepared.feedback_policy not in FEEDBACK_POLICIES
            or provenance.get("feedback_policy") != prepared.feedback_policy
            or orders is None or type(orders.liquidity_bundle) is not LiquidityExecutionBundle
            or orders.liquidity_bundle.profile.fidelity != expected_fidelity):
        raise ValueError("BAR1M continuation plan identity mismatch")
    protection = provenance.get("native_protection")
    combined = provenance.get("native_lifecycle_protection")
    expected_combined = (MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY
                         if protection is not None and lifecycle_policy is not None else None)
    if combined != expected_combined or (combined is not None and combined not in capabilities):
        raise ValueError("BAR1M continuation lifecycle protection policy mismatch")
    if orders.algorithm_bundle is not None or protection is not None:
        if (expected_fidelity not in (MODELED_BAR_PATH_SUFFIX_CAPABILITY, MODELED_BAR_PATH_LIFECYCLE_CAPABILITY,
                                      *MODELED_BAR_PATH_MAINTENANCE_FIDELITIES)
                or orders.algorithm_bundle is None
                or protection != MODELED_BAR_PATH_PROTECTION_CAPABILITY
                or protection not in capabilities):
            raise ValueError("BAR1M continuation protection policy mismatch")
    if arrival_policy is not None:
        profile = orders.liquidity_bundle.profile
        origin = provenance["origin_utc_ns"]
        if (arrival_policy != "equal_thirds_v1" or type(profile) is not expected_profile
                or profile.execution_open_at != provenance["execution_start_utc_ns"] - origin
                or profile.execution_end_at != provenance["execution_close_utc_ns"] - origin
                or any(event.path != path for event in orders.liquidity_bundle.events)):
            raise ValueError("BAR1M continuation clock policy mismatch")


def _at(prepared, horizon):
    component = prepared.request.financial
    orders = component.order_bundle
    if type(horizon) is not int or not max(component.audit_plan.opening_at, orders.started_at) <= horizon <= component.as_of:
        raise ValueError("BAR1M continuation horizon is outside the prepared plan")
    liquidity = orders.liquidity_bundle
    # Availability admits the event. Preserve its original later client receipt.
    cut_liquidity = replace(liquidity, events=tuple(event for event in liquidity.events if event.available_at <= horizon))
    cut_orders = replace(orders, liquidity_bundle=cut_liquidity,
                         decision_times=tuple(clock for clock in orders.decision_times if clock <= horizon))
    changes = {}
    if liquidity.profile.fidelity in MODELED_BAR_PATH_MAINTENANCE_FIDELITIES:
        cut_orders = replace(cut_orders, opportunities=tuple(
            row for row in orders.opportunities if row.available_at <= horizon), scheduled_commands=tuple(
            row for row in orders.scheduled_commands if row.available_at <= horizon))
        carry = component.carry_bundle
        risk = component.risk_request
        changes.update(carry_bundle=replace(carry, events=tuple(
            row for row in carry.events if row.available_at <= horizon)),
            risk_request=replace(risk, frame=replace(risk.frame, as_of=horizon),
                                 scenarios=tuple(replace(s, frame=replace(s.frame, as_of=horizon))
                                                 for s in risk.scenarios)))
    # The full handshake remains the contract even before a detection is available.
    return replace(prepared.request, financial=replace(component, as_of=horizon, order_bundle=cut_orders, **changes))


class Bar1MCloseStreamV1:
    """Use the full immutable prepared plan with cumulative native admission cuts."""

    def __init__(self, prepared, *, horizon):
        _validate_plan(prepared)
        root = _at(prepared, horizon)
        binding = prepare_financial_binding(root).identity
        if BAR1M_CROSS_MINUTE_CAPABILITY in prepared.request.handshake.required_capabilities:
            native_financial_module(prepared.request)
        owner = NativeFinancialStreamSessionV2(root, feedback_policy=prepared.feedback_policy)
        self._adopt(prepared, owner, horizon, binding, False)

    def _adopt(self, prepared, owner, root_horizon, root_binding, parent_delivered):
        self._prepared = prepared
        self._validate_commands = prepared.maintenance_command_validator()
        self._owner = owner
        self._root_horizon = root_horizon
        self._root_binding = root_binding
        self._parent_delivered = parent_delivered

    def state(self):
        return self._owner.state()

    def append(self, horizon, *, expected_generation):
        return self._owner.append(_at(self._prepared, horizon), expected_generation=expected_generation)

    def drain(self, strategy):
        callback = getattr(strategy, "on_order_event", None)
        if not callable(callback):
            raise TypeError("financial order strategy must implement on_order_event(context)")
        prepared = self._prepared
        maximum = prepared.request.financial.order_bundle.profile.maximum_commands_per_callback
        instrument = dict(prepared.provenance)["instrument_id"]
        while (observation := self._owner.advance_orders()) is not None:
            information = prepared.information.bind_client(received_at_ns=observation.received_at,
                decision_id=observation.decision_id, event_id=observation.event_id)
            context = FinancialOrderContext(observation, maximum, _information=information)
            delivered = context.parent_bar_close(instrument) is not None
            try:
                returned = dispatch_callback(strategy, callback, context, None)
                commands = context._finished_commands(returned)
                if self._validate_commands is not None:
                    self._validate_commands(commands)
            except BaseException as error:
                try:
                    self._owner.fail_order_callback()
                    partial = self._owner.result()
                    error.quantbt_financial_partial = partial.native
                except BaseException as reporting_error:
                    _safe_note(error, f"financial callback stopped; partial adaptation failed: {type(reporting_error).__name__}")
                raise
            self._owner.submit_orders(commands)
            self._parent_delivered = self._parent_delivered or delivered

    def result(self, *, finalize=False):
        result = self._owner.result(finalize=finalize)
        horizon = None if self._prepared.active_risk_evidence is None else self.state()["horizon"]
        return replace(result, metadata=MappingProxyType({
            **result.metadata,
            **self._prepared.metadata(horizon=horizon, native=result.native),
            "information_snapshot_fingerprint": self._prepared.information.fingerprint,
        }))

    def continuation_work(self):
        return self._owner.continuation_work()

    def checkpoint(self, *, caller_schema, caller_state):
        progress = _Progress(**self.state())
        current = prepare_financial_binding(_at(self._prepared, progress.horizon)).identity
        packet = self._owner.checkpoint(caller_schema=caller_schema, caller_state=caller_state)
        return Bar1MCloseCheckpointV1(self._prepared.plan.plan_fingerprint, self._root_horizon,
            self._root_binding, current, progress, self._parent_delivered, caller_schema,
            sha256(caller_state).hexdigest(), sha256(packet).hexdigest(), packet)

    @classmethod
    def restore(cls, prepared, checkpoint, *, expected_sha256, caller_schema):
        _validate_plan(prepared)
        if type(checkpoint) is not Bar1MCloseCheckpointV1 or type(checkpoint.progress) is not _Progress:
            raise TypeError("exact Bar1MCloseCheckpointV1 required")
        if (checkpoint.fingerprint != require_digest(expected_sha256, "BAR1M checkpoint")
                or checkpoint.plan_fingerprint != prepared.plan.plan_fingerprint
                or checkpoint.caller_schema != caller_schema):
            raise ValueError("BAR1M checkpoint seal, plan or caller codec mismatch")
        capability = prepared.request.handshake.required_capabilities
        # The second name marks the same packet with released protection rights.
        magic = (b"QBTFC003", b"QBTFR003") if HEDGE_BAR1M in capability else (b"QBTFC002", b"QBTFR002")
        if (type(checkpoint.packet) is not bytes or not checkpoint.packet.startswith(magic)
                or sha256(checkpoint.packet).hexdigest() != checkpoint.packet_sha256):
            raise ValueError("BAR1M native packet SHA mismatch")
        require_digest(checkpoint.caller_sha256, "BAR1M caller")
        progress = checkpoint.progress
        require_digest(progress.root_identity, "BAR1M native root")
        require_digest(progress.input_identity, "BAR1M native input")
        provenance = dict(prepared.provenance)
        parent_at = provenance["parent_receipt_utc_ns"] - provenance["origin_utc_ns"]
        if (type(progress.generation) is not int or progress.generation < 0
                or type(progress.finalized) is not bool or type(checkpoint.parent_delivered) is not bool
                or progress.schema != _NATIVE_STATE or progress.execution_source != "native"
                or type(progress.horizon) is not int or type(checkpoint.root_horizon) is not int
                or progress.horizon < checkpoint.root_horizon
                or (checkpoint.parent_delivered and progress.horizon < parent_at)):
            raise ValueError("BAR1M checkpoint progress is outside the plan")
        root = _at(prepared, checkpoint.root_horizon)
        current = _at(prepared, progress.horizon)
        if (prepare_financial_binding(root).identity != checkpoint.root_binding
                or prepare_financial_binding(current).identity != checkpoint.current_binding):
            raise ValueError("BAR1M checkpoint projected request mismatch")
        if BAR1M_CROSS_MINUTE_CAPABILITY in prepared.request.handshake.required_capabilities:
            native_financial_module(prepared.request)
        owner, caller = NativeFinancialStreamSessionV2.restore(root, checkpoint.packet,
            expected_sha256=checkpoint.packet_sha256, caller_schema=caller_schema,
            feedback_policy=prepared.feedback_policy)
        try:
            if _Progress(**owner.state()) != progress or sha256(caller).hexdigest() != checkpoint.caller_sha256:
                raise ValueError("BAR1M restored native progress or caller bytes mismatch")
            instance = cls.__new__(cls)
            instance._adopt(prepared, owner, checkpoint.root_horizon, checkpoint.root_binding, checkpoint.parent_delivered)
            return instance, caller
        except BaseException:
            owner.close()
            raise

    def close(self):
        self._owner.close()

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        self.close()
