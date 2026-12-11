"""Project qualified mark/FX points into the existing native CarryEvent tape."""

from dataclasses import dataclass, replace
from math import isfinite

from ..contracts._shared import content_digest
from ..contracts.bundle import MiniDataRowV1, _verified_content
from ..contracts.data import _check, _decimal
from ..contracts.point_risk import MAX_EXTERNAL_EVENT_ID, MINUTE_NS, PointRiskMarketInputsV1
from ..core.carry import CarryBundle, CarryEvent
from ..core.financial_audit import FinancialAuditedReplayRequestV2
from ..core.financial_execution_binding import prepare_financial_binding
from ..core.financial_transport import FinancialExecutionRequestV1
from ..core.order_execution import OrderExecutionBundle
from ..core.order_risk_observations import OrderRiskObservationPlanV2
from ..core.risk import RiskProfile
from .models import (AccountModelRef, BackendDecisionReason, BackendKind, DetailLevel, ExecutionPlan, MarketLayout,
                     NumericPolicy, OutputRequirements, PathMask, RunProfile, StrategyMode, TraceRequirements,
                     WorkloadClass)


CONTRACT = "point_risk_v1"
_COMMITTED_RISK = "financial_stream_committed_risk_report_v1"
_MAX_NATIVE_CLOCK = (1 << 63) - 1


@dataclass(frozen=True, slots=True)
class _BoundPoint:
    source: MiniDataRowV1
    event: CarryEvent
    admitted: bool

    def metadata(self):
        row, event = self.source, self.event
        return {"record_id": row.record_id, "instrument_id": row.instrument_id, "kind": row.kind,
                "role": row.role, "unit": row.unit, "event_id": event.event_id, "native_id": event.payload[0],
                "maximum_age_ns": event.payload[1], "source_id": event.source_id,
                "source_sequence": event.source_sequence, "revision": event.revision, "value": event.reference,
                "economic_at": event.economic_at, "available_at": event.available_at, "received_at": event.received_at,
                "known_utc_ns": row.known_ns, "effective_to_utc_ns": row.effective_to_ns, "admitted": self.admitted}


def _projection(provenance, points):
    return dict(provenance, events=tuple(point.metadata() for point in points if point.admitted))


@dataclass(frozen=True, slots=True)
class PreparedPointRiskV1:
    request: FinancialExecutionRequestV1
    plan: ExecutionPlan
    provenance: tuple[tuple[str, str | int], ...]
    points: tuple[_BoundPoint, ...]

    def metadata(self):
        return {"execution_plan": self.plan.to_dict(), CONTRACT: _projection(self.provenance, self.points)}


def _check_scope(component):
    orders = component.order_bundle
    _check(type(component) is FinancialAuditedReplayRequestV2 and type(orders) is OrderExecutionBundle
           and component.admission == "model_proposal" and component.retention == "audit"
           and len(component.accounts) == len(component.instruments) == len(orders.instruments) == 1,
           "POINT_RISK_SCOPE", "financial_request", "expected one audited modeled linear account and instrument")
    instrument, = component.instruments
    binding, = orders.instruments
    _check(instrument.product == "linear" and instrument.price_domain == "positive"
           and binding.kind == "position" and binding.instrument == 0 and component.product_bundle is None
           and not (orders.algorithm_bundle or orders.package_bundle or orders.recorded_reports or orders.decision_times
                    or orders.liquidity_bundle or orders.definition_events or orders.business_response_plan),
           "POINT_RISK_SCOPE", "financial_request", "expected static ordinary linear orders with explicit opportunity input")
    validate_isolated_point_policy(component)


def validate_isolated_point_policy(component):
    orders = component.order_bundle
    initial = orders.initial_risk
    _check(type(orders.risk_observation_plan) is OrderRiskObservationPlanV2 and initial is not None
           and len(initial.profiles) == 1 and type(initial.profiles[0]) is RiskProfile
           and initial.profiles[0].method == "gross" and initial.profiles[0].account == component.accounts[0]
           and initial.frame.risk_currency == component.reporting_currency,
           "POINT_RISK_SCOPE", "initial_risk", "expected one isolated gross V2 policy in the reporting currency")
    report = component.risk_request
    _check(report is not None and report.profiles == initial.profiles
           and report.frame.risk_currency == component.reporting_currency,
           "POINT_RISK_REPORT", "risk_request", "expected an explicit report using the declared policy and numeraire")
    _check(report.frame.as_of == component.as_of, "POINT_RISK_REPORT_HORIZON", "risk_request.frame.as_of",
           "committed risk reporting must use the native request horizon")


def _lower_points(inputs, component, manifest, rows, mark_target, fx_target):
    interval = inputs.risk_interval
    origin = inputs.clock_origin_ns
    qualified = inputs.source.request.interval
    _check(qualified.start_ns <= interval.start_ns and interval.end_ns <= qualified.end_ns,
           "POINT_RISK_QUALIFICATION", "risk_interval", "point interval exceeds the source request interval")
    opening = max(component.audit_plan.opening_at, component.order_bundle.started_at)
    _check(opening <= component.as_of and interval.start_ns - origin >= opening,
           "POINT_RISK_HORIZON", "risk_interval", "point source must begin at or after the native opening")
    points = []
    for binding in inputs.bindings:
        need = binding.requirement
        valid_mapping = (binding.native_id == mark_target if need.kind == "mark" else
                         binding.native_id == fx_target != component.reporting_currency and fx_target < len(component.currencies))
        _check(valid_mapping, "POINT_RISK_MAPPING", "bindings", "point target does not match the declared instrument or currency")
        _check(need in inputs.source.request.requirements, "POINT_RISK_ROLE", "bindings",
               "point role must be qualified by the exact source request")
        key = (need.instrument_id, need.kind, need.role)
        layer = next(layer for layer in manifest.layers if (layer.instrument_id, layer.kind, layer.role) == key)
        selected = tuple(row for row in rows if row.key == key and interval.start_ns <= row.event_ns < interval.end_ns)
        _check(bool(selected), "POINT_RISK_MISSING", "source", "qualified point role has no row inside the risk interval")
        if need.kind == "mark":
            _check(len(selected) == (interval.end_ns - interval.start_ns) // MINUTE_NS
                   and all(row.event_ns == interval.start_ns + seq * MINUTE_NS for seq, row in enumerate(selected)),
                   "POINT_RISK_GRID", "source", "require one mark at each declared minute origin")
        for seq, row in enumerate(selected):
            loc = f"source.{row.record_id}"
            _check(row.effective_from_ns == row.event_ns and row.available_ns is not None and row.received_ns is not None
                   and row.event_ns <= row.known_ns <= row.available_ns <= row.received_ns
                   and row.available_ns < row.effective_to_ns and row.received_ns - origin <= _MAX_NATIVE_CLOCK,
                   "POINT_RISK_CLOCK", loc, "require explicit economic, knowledge, available and receipt clocks")
            age = min(need.max_staleness_ns, layer.max_staleness_ns, row.effective_to_ns - row.event_ns - 1)
            _check(row.available_ns - row.event_ns <= age, "POINT_RISK_STALE", loc,
                   "point is already stale at availability")
            value = _decimal(row.payload["value"], loc)
            native_value = float(value)
            _check(native_value > 0 and isfinite(native_value), "POINT_RISK_VALUE", loc,
                   "native point value must be positive and finite")
            event_id, revision = binding.first_event_id + seq, binding.first_revision + seq
            _check(event_id <= MAX_EXTERNAL_EVENT_ID and revision < 1 << 32,
                   "POINT_RISK_IDENTITY", loc, "point ID or revision exceeds the external native namespace")
            event = CarryEvent(event_id, need.kind, (binding.native_id, age), row.event_ns - origin,
                               row.available_ns - origin, binding.source_id, seq, reference=format(value, "f"),
                               received_at=row.received_ns - origin, revision=revision)
            points.append(_BoundPoint(row, event, event.available_at <= component.as_of))
    return tuple(points)


def _merge_carry(component, points):
    carry = component.carry_bundle if component.carry_bundle is not None else CarryBundle(())
    orders = component.order_bundle
    liquidity = () if orders.liquidity_bundle is None else orders.liquidity_bundle.events
    siblings = (*carry.events, *orders.scheduled_commands, *orders.opportunities, *liquidity)
    existing_events = {row.event_id for row in siblings}
    existing_events.update(identifier for row in component.operations for identifier in (row.operation_id, row.source_event_id))
    existing_sources = {row.source_id for row in siblings}
    projected = {point.event.event_id: point for point in points}
    targets = {(point.event.kind, point.event.payload[0]) for point in points}
    _check(len(projected) == len(points) and all(point.event.event_id not in existing_events
           and point.event.source_id not in existing_sources for point in points),
           "POINT_RISK_IDENTITY", "source", "point IDs and sources must be disjoint from caller events")
    _check(not any(("fx" if row.kind == "fx_invalidate" else row.kind, row.payload[0]) in targets
                   for row in carry.events if row.payload and row.kind in ("mark", "fx", "fx_invalidate")),
           "POINT_RISK_AUTHORITY", "carry_bundle", "an admitted point target must have one update source")
    for row in carry.events:
        for cause in row.causes:
            point = projected.get(cause)
            if point is not None and row.available_at <= component.as_of:
                _check(point.admitted and point.event.available_at <= row.available_at,
                       "POINT_RISK_CAUSAL_ORDER", "carry_bundle.causes", "declared cause is unavailable at the action clock")
    due = tuple(point.event for point in points if point.admitted)
    _check(len(carry.events) + len(due) <= carry.maximum_events,
           "POINT_RISK_BUDGET", "carry_bundle", "point source exceeds the declared event budget")
    # The native clock owns same-time phases and explicit dependencies. This
    # stable order gives equivalent finite and cumulative inputs the same tape.
    return replace(carry, events=tuple(sorted(carry.events + due, key=lambda event: event.available_at)))


def bind_point_observations(inputs, component, *, mark_target=0):
    """Return the original qualified input witness and stable native point rows."""
    source = inputs.source
    manifest, rows, _, witness = _verified_content(source.manifest_bytes, source.rows_bytes, source.request)
    settlement = component.instruments[mark_target].settlement
    return witness, manifest.rows_sha256, _lower_points(inputs, component, manifest, rows, mark_target, settlement)


def bind_collateral_fx_observations(inputs, component):
    """Lower the independently qualified FX-only layer through the point owner."""
    source = inputs.source
    manifest, rows, _, _ = _verified_content(source.manifest_bytes, source.rows_bytes, source.request)
    return _lower_points(inputs, component, manifest, rows, None, inputs.binding.native_id)


def prepare_point_risk(request, inputs):
    """Bind one qualified point source to a static native financial execution."""
    if type(inputs) is not PointRiskMarketInputsV1 or type(request) is not FinancialExecutionRequestV1:
        raise TypeError("point risk requires exact PointRiskMarketInputsV1 and FinancialExecutionRequestV1")
    inputs.__post_init__()
    request.validate_components()
    component = request.financial
    _check_scope(component)
    witness, rows_sha256, points = bind_point_observations(inputs, component)
    lowered = replace(component, carry_bundle=_merge_carry(component, points))
    required = FinancialExecutionRequestV1(financial=lowered).handshake.required_capabilities
    handshake = replace(request.handshake, required_capabilities=tuple(sorted({
        *required, *request.handshake.required_capabilities, _COMMITTED_RISK,
    })))
    envelope = FinancialExecutionRequestV1(financial=lowered, handshake=handshake)
    binding = prepare_financial_binding(envelope)
    profile, = component.order_bundle.initial_risk.profiles
    provenance = tuple(dict(schema="quantbt.point_risk.v1", scope="STATIC_MODELED_LINEAR_ISOLATED_POINT_RISK",
        source_fingerprint=content_digest(witness), source_manifest_sha256=witness.manifest_sha256,
        source_rows_sha256=rows_sha256, risk_start_utc_ns=inputs.risk_interval.start_ns,
        risk_end_utc_ns=inputs.risk_interval.end_ns, clock_origin_ns=inputs.clock_origin_ns,
        clock_model="INDEPENDENT_MINUTE_MARKS_AND_POINT_FX", native_as_of=component.as_of,
        native_symbol=component.order_bundle.instruments[0].symbol, reporting_currency=component.reporting_currency,
        risk_profile_id=profile.profile_id, risk_profile_revision=profile.revision,
    ).items())
    plan = ExecutionPlan(CONTRACT, WorkloadClass.STATIC_COMMAND_TAPE, BackendKind.RUST,
        BackendDecisionReason.EXPLICIT_RUST_CERTIFIED, StrategyMode.STATIC_COMMANDS, RunProfile.AUDIT,
        OutputRequirements(dense_paths=PathMask.NONE, fill_detail=DetailLevel.FULL, event_detail=DetailLevel.FULL,
                           active_order_detail=DetailLevel.FULL, materialize_pandas=False),
        TraceRequirements(enabled=True, schema="financial_native_audit_v1"), NumericPolicy(), MarketLayout.POINT_EVENT_STREAM,
        AccountModelRef.NATIVE_CURRENCY_LINEAR_ISOLATED_GROSS, binding.transport_identity,
        binding.request_identity, content_digest(_projection(provenance, points))).with_fingerprint()
    return PreparedPointRiskV1(envelope, plan, provenance, points)
