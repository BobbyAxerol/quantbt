"""Read fixed-fact marks and bound capital events from one executed account."""

from dataclasses import dataclass

from ..backends.financial_observations import FinancialObservationHistory, financial_observation_identity
from ..backends.financial_replay_adapter import NativeFinancialReplayResult
from ..contracts._shared import ContractError, content_digest
from ..core.financial_execution_binding import FinancialExecutedBindingV1, executed_financial_binding
from ..core.financial_stream_binding import FinancialExecutedBindingV2
from ..core.financial_transport import financial_component
from ..core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from ._financial_wfo_evidence import Evidence, MissingEvidence, capital_boundaries
from .reporting.drawdown import scan_ordered_mark_depth
from .reporting.flow_units import FlowAwareReportingContractV1, exact_interval, reduce_unit_path


@dataclass(frozen=True, slots=True)
class FixedFactValuationV1:
    execution_identity: str
    reporting_identity: str
    reporting_numeraire: str
    requested_grid_ns: tuple[int, ...]
    sampled_at_ns: tuple[int, ...]
    observation_indices: tuple[int, ...]
    economic_nav: tuple[float | None, ...]
    unit_nav: tuple[float | None, ...]
    capital_operation_count: int
    drawdown_depth: float | None
    unit_drawdown_depth: float | None
    status: str
    reason: str | None
    schema: str = "quantbt.financial-fixed-valuation.v1"
    resolution: str = "VALUATION_ONLY"

    @property
    def fingerprint(self):
        return content_digest(self)


def _samples(evidence, grid):
    b = evidence.buffers
    rows = {}
    selected = []
    if len(b["kinds"]) < 2 or b["kinds"][0] != 0 or b["kinds"][-1] != 5:
        raise ContractError("VALUATION_BOUNDARIES_REQUIRED", "observation_history", "opening and closing observations are required")
    for i, kind in enumerate(b["kinds"]):
        if kind == 4:
            clock = int(b["clocks"][i, 0])
            if clock in rows:
                raise ContractError("VALUATION_GRID_DUPLICATE", "observation_history", "duplicate retained grid observation")
            rows[clock] = i
        else:
            selected.append(i)
    for clock in grid:
        if clock not in rows:
            raise ContractError("VALUATION_GRID_MISSING", "sample_times_ns", f"no committed observation for {clock}")
        selected.append(rows[clock])
    return tuple(sorted(selected))


def _stream_capital_sources(evidence, originals, admission_clocks):
    """Bind posted capital to the first native admission of each raw operation."""
    required = set(map(int, evidence.flows[:, 0]))
    sources = {}
    for generation, (original, clocks) in enumerate(zip(originals, admission_clocks, strict=True)):
        overrides = {op_id: (source, sequence) for op_id, source, sequence in clocks}
        for index, operation in enumerate(financial_component(original).operations):
            op_id = operation.operation_id
            if op_id not in required:
                continue
            override = overrides.get(op_id)
            if op_id in sources:
                previous, source = sources[op_id]
                if previous != operation or (override is not None and override != source):
                    raise ContractError("VALUATION_STREAM_CAPITAL_AUTHORITY_REQUIRED", "capital_flows",
                                        "later admissions changed the original capital operation or source clock")
                continue
            # The root uses its raw input ordinal. Only the first admitting suffix
            # can introduce an explicit clock for a new operation.
            source = override if generation else (0, index)
            if source is None:
                raise ContractError("VALUATION_STREAM_CAPITAL_AUTHORITY_REQUIRED", "capital_flows",
                                    "the first admitting suffix lacks a capital source clock")
            sources[op_id] = (operation, source)
    if sources.keys() != required:
        raise ContractError("VALUATION_STREAM_CAPITAL_AUTHORITY_REQUIRED", "capital_flows",
                            "every native capital row requires an original admitted raw operation")
    return sources


def _unit_path(evidence, request, indices, nav, *, operation_sources=None):
    pairs = capital_boundaries(evidence, request, operation_sources=operation_sources)
    output = [nav[0]]
    units = 1.0
    reason = None
    for index, value in zip(indices[1:], nav[1:]):
        if reason is not None:
            output.append(None)
            continue
        interval = exact_interval(units, output[-1], value, pairs.get(index, ()))
        output.append(interval.unit_nav)
        units = interval.units
        if interval.unit_nav <= 0:
            reason = "NONPOSITIVE_UNIT_NAV_REQUIRES_RECAPITALIZATION"
        elif interval.terminal_reason is not None:
            reason = interval.terminal_reason
    return tuple(output), reason


def _require_observation_source(result, binding):
    history = getattr(result, "observation_history", None)
    if history is None:
        raise ContractError("VALUATION_HISTORY_REQUIRED", "observation_history", "missing retained history")
    try:
        identity = financial_observation_identity(history, binding.result_identity)
        original = None
        if type(result) is NativeFinancialReplayResult:
            original = getattr(result, "_fixed_fact_observation_identity", None)
        if original is None:
            # Copied and historical results prove their bytes through the original owner.
            raw = getattr(result.native, "observation_history", None)
            if raw is None:
                raise ValueError("original native observation history is unavailable")
            original_history = FinancialObservationHistory.from_native(raw)
            original = financial_observation_identity(original_history, binding.result_identity)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ContractError("VALUATION_OBSERVATION_SOURCE_REQUIRED", "observation_history", str(error)) from error
    if original != identity:
        raise ContractError("VALUATION_OBSERVATION_SOURCE_MISMATCH", "observation_history",
                            "retained observation bytes differ from the original execution")


def fixed_fact_valuation(result, original_request, *, sample_times_ns, reporting):
    """Evaluate a nested grid on the original audited native observations."""
    if type(reporting) is not FlowAwareReportingContractV1:
        raise TypeError("exact FlowAwareReportingContractV1 required")
    if (type(sample_times_ns) is not tuple
            or any(type(t) is not int or not -(2**63) < t < 2**63 for t in sample_times_ns)
            or any(a >= b for a, b in zip(sample_times_ns, sample_times_ns[1:]))):
        raise ValueError("sample_times_ns requires exact increasing UTC nanoseconds")
    binding = executed_financial_binding(result.metadata)
    stream = type(binding) is FinancialExecutedBindingV2
    if type(binding) is FinancialExecutedBindingV1:
        binding.request.validate_request(original_request)
        request = financial_component(original_request)
    elif stream and type(original_request) is tuple:
        try:
            admission_clocks = binding.request._validated_admission_clocks(original_request)
        except OutcomeUnavailable as error:
            raise ContractError("VALUATION_STREAM_FINALIZATION_REQUIRED", "result",
                                "use a finalized native stream result") from error
        except OutcomeInvalid as error:
            raise ContractError("VALUATION_STREAM_REQUEST_CHAIN_MISMATCH", "original_request",
                                "provide all original admitted requests in order") from error
        request = financial_component(original_request[-1])
    else:
        raise ContractError("VALUATION_EXECUTION_BINDING_REQUIRED", "result",
                            "use the original audited static request or the complete original stream request tuple")
    binding.validate_native(result.native)
    numeraire = f"currency:{request.reporting_currency}"
    if reporting.reporting_currency != numeraire or reporting.risk_numeraire != numeraire:
        raise ContractError("VALUATION_NUMERAIRE_MISMATCH", "reporting", "use the original signed reporting-currency basis")
    if request.observation_plan is None or (not request.observation_plan.capture_events and result.native.posting_count):
        raise ContractError("VALUATION_POSTING_MARKS_REQUIRED", "observation_plan", "preserve the committed posting clock coverage")
    _require_observation_source(result, binding)
    try:
        evidence = Evidence.read(result, request.accounts)
    except MissingEvidence as error:
        raise ContractError("VALUATION_HISTORY_REQUIRED", "observation_history", str(error)) from error
    if not evidence.complete or result.native.status not in ("COMPLETE", "UNPRICEABLE"):
        raise ContractError("VALUATION_HISTORY_INCOMPLETE", "observation_history", "complete retained valuation required")
    operation_sources = None
    if stream and len(evidence.flows):
        operation_sources = _stream_capital_sources(evidence, original_request, admission_clocks)
    selected = _samples(evidence, sample_times_ns)
    b = evidence.buffers
    if stream and (int(b["clocks"][0, 0]), int(b["clocks"][-1, 0])) != (
            binding.request.opening_ns, binding.request.closing_ns):
        raise ContractError("VALUATION_STREAM_BOUNDARY_MISMATCH", "observation_history",
                            "opening and closing observations must match the admitted native window")
    clocks = tuple(int(b["clocks"][i, 0]) for i in selected)
    nav = tuple(float(b["nav"][i]) if b["valid"][i] else None for i in selected)
    reason = next((evidence.reason(i) for i in selected if evidence.reason(i) is not None), None)
    unit_nav = (None,) * len(nav)
    raw_depth = unit_depth = None
    status = "UNAVAILABLE"
    if reason is None and nav[0] <= 0:
        reason = "NONPOSITIVE_OPENING_EQUITY"
    if reason is None:
        raw_depth = scan_ordered_mark_depth(clocks, nav)
        try:
            unit_nav, reason = _unit_path(evidence, request, selected, nav, operation_sources=operation_sources)
        except ContractError:
            raise
        except ValueError as error:
            reason = str(error)
        if reason is None:
            unit_depth = reduce_unit_path(clocks, unit_nav, reporting)["drawdown.max_depth"]["value"]
            status = "VALID"
    return FixedFactValuationV1(binding.result_identity, reporting.identity, numeraire, sample_times_ns, clocks,
        selected, nav, unit_nav, len(evidence.flows), raw_depth, unit_depth, status, reason)
