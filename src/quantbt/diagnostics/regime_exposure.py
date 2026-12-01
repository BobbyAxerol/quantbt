"""Read matched economic outcomes and witnessed exposure on completed accounts."""

from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass
from math import fsum, isclose, isfinite

from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .access import AccessPolicy
from .apf.contracts import APFPlan, integer, number, text
from .apf.errors import EvidenceError, ResourceLimit
from .apf.regime_contracts import APFRegimeRunAccessV1
from .quick_analysis import _same_panel
from .quick_context import align_openings_asof
from .quick_preflight import qualify_quick_snapshot
from .regime_catalog import require_regime_catalog_sources
from .regime_feature_bins import RegimeFeatureBinsV1


SCHEMA = "quantbt.ri.exposure_reference_evidence.v1"
KINDS = {"POSITION", "CASH", "DEBT", "CLAIM"}
COST_KINDS = {"FEE", "FUNDING", "FINANCING", "SLIPPAGE", "OTHER"}


@dataclass(frozen=True, slots=True)
class RegimeExposureReferenceV1:
    """Declare the exact comparator and a testable research contrast."""

    mechanism_id: str
    comparator: str
    falsification: str
    reference: APFRegimeRunAccessV1 | None = None
    feature_bins: RegimeFeatureBinsV1 | None = None

    def __post_init__(self):
        for field in ("mechanism_id", "comparator", "falsification"):
            text(getattr(self, field), field)
        if self.reference is not None and type(self.reference) is not APFRegimeRunAccessV1:
            raise TypeError("typed reference run and exact source grants required")
        if self.feature_bins is not None and type(self.feature_bins) is not RegimeFeatureBinsV1:
            raise TypeError("typed development-fitted feature bins required")

    @property
    def identity(self):
        return digest(dict(schema="quantbt.ri.exposure_reference_plan.v1", **asdict(self)))


def _shape(row, fields, name):
    if type(row) is not dict or set(row) != set(fields):
        raise EvidenceError(f"invalid {name} shape")


def _validate_series(series, start, end, ready, budget):
    if type(series) is not list:
        raise EvidenceError("explicit exposure series roster required")
    series_keys, ids, count = set(), set(), 0
    for item in series:
        _shape(item, ("kind", "component", "unit", "opening_quantity", "intervals"), "exposure series")
        component = text(item["component"], "exposure component")
        text(item["unit"], "quantity unit")
        number(item["opening_quantity"], "recorded quantity before the opening", nullable=True)
        key = item["kind"], component
        if item["kind"] not in KINDS or key in series_keys or type(item["intervals"]) is not list:
            raise EvidenceError("invalid or repeated exposure series")
        series_keys.add(key)
        frontier = start
        count += len(item["intervals"])
        if count + len(series) > budget.max_rows:
            raise ResourceLimit("exposure evidence row budget exceeded")
        for row in item["intervals"]:
            _shape(row, ("id", "start_ns", "end_ns", "quantity", "step_mark", "available_ns"), "exposure interval")
            identifier = text(row["id"], "exposure interval identity")
            left, right, available = (integer(row[name], name) for name in ("start_ns", "end_ns", "available_ns"))
            number(row["quantity"], "observed quantity")
            mark = number(row["step_mark"], "per-unit effective mark", nullable=True)
            if (identifier in ids or left < frontier or not start <= left < right <= end
                    or not right <= available <= ready or (mark is not None and mark <= 0)
                    or (item["kind"] != "POSITION" and mark is not None)):
                raise EvidenceError("exposure intervals need ordered non-overlapping owner clocks and exact units")
            ids.add(identifier)
            frontier = right
    return series


def _interior(periods, context, access, budget):
    """Resolve elapsed state boundaries on the existing point-in-time clock."""
    times = sorted({boundary for row in context.observations if row.available_ns <= access.cutoff_ns
                    for boundary in (row.available_ns, row.expires_ns)})
    intervals, lengths = [], []
    after_publications = 1 + max((row.sequence for row in context.observations), default=0)
    for period in periods:
        start, end = period["start_ns"], period["end_ns"]
        cuts = [start, *times[bisect_right(times, start):bisect_left(times, end)], end]
        lengths.append(len(cuts)-1)
        if len(intervals) + lengths[-1] > budget.max_rows:
            raise ResourceLimit("elapsed regime pieces exceed the exposure row budget")
        intervals.extend((dict(time_ns=left, sequence=after_publications), dict(time_ns=right))
                         for left, right in zip(cuts, cuts[1:]))
    elapsed, witnesses = align_openings_asof(intervals, context, access)
    segments = []
    index = 0
    for count in lengths:
        segments.append(elapsed[index:index+count])
        index += count
    return segments, witnesses


def _integrate(item, pieces, periods):
    rows = item["intervals"]
    ends = [row["end_ns"] for row in rows]
    values = {}
    states = {}
    for key, pieces_in_period in enumerate(pieces):
        period = periods[key]
        start_index = bisect_right(ends, period["start_ns"])
        opening = rows[start_index] if start_index < len(rows) else None
        at_start = opening is not None and opening["start_ns"] < period["start_ns"]
        # The first causal opening comes from its own recorded snapshot.
        # A later boundary with a local size change has no shared microstep here.
        boundary_quantity_known = (opening is not None and start_index > 0
                                   and opening["start_ns"] == period["start_ns"]
                                   and rows[start_index-1]["end_ns"] == period["start_ns"]
                                   and rows[start_index-1]["quantity"] == opening["quantity"])
        quantity_at_start = (item["opening_quantity"] if key == 0 else
                             opening["quantity"] if at_start or boundary_quantity_known else None)
        active_at_start = bool(quantity_at_start) if quantity_at_start is not None else None
        covered = active = marked = 0
        quantity_ns = []
        quote_ns = []
        i = start_index
        for piece in pieces_in_period:
            start, end = piece["start_ns"], piece["end_ns"]
            state = states.setdefault(piece["label"], dict(elapsed_ns=0, covered_ns=0, active_ns=0,
                                                          mark_covered_ns=0, quantity_ns=[], quote_ns=[]))
            state["elapsed_ns"] += end-start
            while i < len(rows) and rows[i]["start_ns"] < end:
                row = rows[i]
                length = min(row["end_ns"], end) - max(row["start_ns"], start)
                absolute = abs(row["quantity"])
                covered += length
                state["covered_ns"] += length
                if absolute:
                    active += length
                    state["active_ns"] += length
                quantity = absolute * length
                quantity_ns.append(quantity)
                state["quantity_ns"].append(quantity)
                if row["step_mark"] is not None or not absolute:
                    marked += length
                    state["mark_covered_ns"] += length
                    notional = quantity * (row["step_mark"] or 0.)
                    quote_ns.append(notional)
                    state["quote_ns"].append(notional)
                if row["end_ns"] > end:
                    break
                i += 1
        values[key] = _exposure_values(period["end_ns"]-period["start_ns"], covered, active, marked,
                                       quantity_ns, quote_ns, item["kind"])
        values[key]["activity_at_start"] = active_at_start
    return dict(component=item["component"], kind=item["kind"], quantity_unit=item["unit"],
                recorded_opening_quantity=item["opening_quantity"],
                intervals=rows, periods=list(values.values()),
                by_elapsed_state={label: _exposure_values(
                    state["elapsed_ns"], state["covered_ns"], state["active_ns"], state["mark_covered_ns"],
                    state["quantity_ns"], state["quote_ns"], item["kind"])
                    for label, state in sorted(states.items())})


def _exposure_values(elapsed, covered, active, marked, quantities, notionals, kind):
    try:
        quantity_ns = fsum(quantities) if covered else None
        notional_ns = fsum(notionals) if kind == "POSITION" and marked else None
        overflow = any(value is not None and not isfinite(value) for value in (quantity_ns, notional_ns))
    except OverflowError:
        overflow, quantity_ns, notional_ns = True, None, None
    return dict(elapsed_ns=elapsed, covered_ns=covered, uncovered_ns=elapsed-covered,
                realized_active_ns=active if covered else None,
                absolute_quantity_ns=quantity_ns if not overflow else None,
                mark_covered_ns=marked if kind == "POSITION" else None,
                marked_notional_ns=notional_ns if not overflow else None,
                reason="EXPOSURE_NUMERIC_OVERFLOW" if overflow else None)


def _outcomes(arm, marks, periods, pieces):
    ledger = arm["economics"]
    _shape(ledger, ("gross_before_costs", "postings", "complete"), "component inventory")
    gross = number(ledger["gross_before_costs"], "gross before cost", nullable=True)
    if type(ledger["complete"]) is not bool or type(ledger["postings"]) is not list:
        raise EvidenceError("explicit component coverage and postings required")
    refs = set()
    for row in ledger["postings"]:
        _shape(row, ("id", "kind", "amount"), "booked component")
        ref = text(row["id"], "posting source ID")
        if row["kind"] not in COST_KINDS or ref in refs:
            raise EvidenceError("invalid or repeated booked component")
        refs.add(ref)
        number(row["amount"], "signed posting")
    values = [row["net_pnl"] for row in marks[1:]]
    observed = [value for value in values if value is not None]
    net = fsum(observed) if observed else None
    accounted = None if gross is None or not ledger["complete"] else fsum(
        (gross, *(row["amount"] for row in ledger["postings"])))
    residual = net-accounted if net is not None and len(observed) == len(periods) and accounted is not None else None
    status = ("RECONCILED" if isclose(residual, 0., abs_tol=1e-9) else "UNRECONCILED") if residual is not None else "PARTIAL"
    rows = []
    for original, mark, slices in zip(periods, marks[1:], pieces, strict=True):
        labels = {item["label"] for item in slices}
        single = len(labels) == 1 and original["label"] in labels and "UNKNOWN" not in labels
        pnl = mark["net_pnl"]
        rows.append(dict(start_ns=original["start_ns"], end_ns=original["end_ns"],
                         opening_label=original["label"], elapsed_labels=sorted(labels),
                         net_pnl=pnl, allocated_net_pnl=pnl if single else None,
                         unallocated_net_pnl=pnl if not single else None,
                         status="ALLOCATED" if single and pnl is not None else "MIXED_OR_UNALLOCATED"
                         if pnl is not None else "MISSING_NET_PNL"))
    return dict(observed_net_pnl=net, closing_capital=marks[-1]["physical_equity"],
                gross_before_costs=gross, booked_components=ledger["postings"],
                posting_roster_complete=ledger["complete"], component_status=status,
                component_residual=residual, periods=rows,
                unallocated_observed_pnl=fsum(row["unallocated_net_pnl"] for row in rows
                                              if row["unallocated_net_pnl"] is not None))


def _efficiency(series, arm, outcomes):
    positions = [row for row in series if row["kind"] == "POSITION"]
    rows = []
    for i, economic in enumerate(outcomes["periods"]):
        values = [item["periods"][i] for item in positions]
        complete = arm["position_roster_complete"] and bool(values) and all(
            val["reason"] is None and val["elapsed_ns"] == val["covered_ns"] == val["mark_covered_ns"]
            for val in values)
        notional = fsum(item["marked_notional_ns"] for item in values) if complete else None
        pnl = economic["allocated_net_pnl"]
        reason = (None if notional and pnl is not None else "MARKED_POSITION_COVERAGE_REQUIRED" if not complete
                  else "ZERO_MARKED_EXPOSURE" if not notional else economic["status"])
        value = pnl / notional * 3_600_000_000_000 if reason is None else None
        if value is not None and not isfinite(value):
            value, reason = None, "EXPOSURE_NUMERIC_OVERFLOW"
        rows.append(dict(marked_notional_ns=notional, net_pnl_per_quote_hour=value, reason=reason))
    return rows


def _arm_summary(arm, panel, periods, pieces, budget, witness):
    _shape(arm, ("bundle_id", "position_roster_complete", "series", "economics"), "arm evidence")
    if type(arm["position_roster_complete"]) is not bool:
        raise EvidenceError("exact exposure roster coverage required")
    start, end = periods[0]["start_ns"], periods[-1]["end_ns"]
    series = _validate_series(arm["series"], start, end, witness.ready_ns, budget)
    if len(series)*(sum(map(len, pieces))) > budget.max_rows:
        raise ResourceLimit("exposure comparison exceeds the series-by-period budget")
    if type(arm["economics"]) is not dict or type(arm["economics"].get("postings")) is not list:
        raise EvidenceError("exact component inventory required")
    if len(arm["economics"]["postings"]) > budget.max_rows:
        raise ResourceLimit("exposure posting roster exceeds the row budget")
    rows = [_integrate(item, pieces, periods) for item in series]
    outcomes = _outcomes(arm, panel["rows"], periods, pieces)
    return dict(series=rows, economics=outcomes, efficiency=_efficiency(rows, arm, outcomes))


def _compatibility(candidate, reference, left, right):
    a, b = candidate.manifest.record.data, reference.manifest.record.data
    scope_keys = ("start_ns", "end_ns", "calendar", "frequency_ns")
    economic_keys = ("native_currency", "capital_basis", "valuation_basis", "flow_contract",
                     "execution_profile", "account_profile", "fee_profile", "funding_profile")
    for section, keys in (("clock", scope_keys), ("economics", economic_keys)):
        if any(a[section][key] != b[section][key] for key in keys):
            return "REFERENCE_BASIS_MISMATCH"
    if (a["evidence_role"], a["stage"], a["observation_status"]) != (b["evidence_role"], b["stage"], b["observation_status"]):
        return "REFERENCE_ROLE_OR_FIDELITY_MISMATCH"
    if left["binding"]["periods"] != right["binding"]["periods"]:
        return "REFERENCE_CLOCK_OR_CONTEXT_MISMATCH"
    opening = lambda bundle: bundle.record.data["tables"]["economic_path"][0]["equity"]
    if opening(candidate) != opening(reference):
        return "REFERENCE_OPENING_CAPITAL_MISMATCH"
    return None


def _paired(candidate, reference):
    rows = []
    for a, b in zip(candidate["rows"][1:], reference["rows"][1:], strict=True):
        x, y = a["simple_net_return"], b["simple_net_return"]
        rows.append(dict(start_ns=a["period_start_ns"], end_ns=a["period_end_ns"],
                         candidate_return=x, reference_return=y,
                         difference=x-y if x is not None and y is not None else None))
    observed = [row["difference"] for row in rows if row["difference"] is not None]
    full = len(observed) == len(rows)
    a, b = candidate["rows"][-1]["physical_equity"], reference["rows"][-1]["physical_equity"]
    capital = candidate["rows"][0]["physical_equity"]
    return dict(status="MATCHED" if full else "OBSERVED_ONLY", matched_periods=len(observed),
                mean_period_return_difference=fsum(observed)/len(observed) if observed else None,
                terminal_net_wealth_difference=a-b if full else None,
                terminal_return_difference=(a-b)/capital if full else None, periods=rows)


def _posting_delta(candidate, reference):
    left, right = candidate["economics"], reference["economics"]
    if not left["posting_roster_complete"] or not right["posting_roster_complete"]:
        return dict(status="UNAVAILABLE", reason="MATCHED_BOOKED_COMPONENTS_REQUIRED")
    kinds = sorted({row["kind"] for side in (left, right) for row in side["booked_components"]})
    delta = {kind: fsum(row["amount"] for row in left["booked_components"] if row["kind"] == kind)
             - fsum(row["amount"] for row in right["booked_components"] if row["kind"] == kind) for kind in kinds}
    return dict(status="MATCHED", deltas=delta)


def analyze_regime_exposure_reference(service, *, exposure_plan, catalog, evidence_ref, **request):
    if type(exposure_plan) is not RegimeExposureReferenceV1:
        raise TypeError("typed exposure-reference plan required")
    plan, access = request["plan"], request["access"]
    if type(plan) is not APFPlan or type(access) is not AccessPolicy or access.purpose != "diagnostic":
        raise PermissionError("current diagnostic access is required")
    (witness,) = require_regime_catalog_sources(catalog, access, evidence_ref)
    if witness.ready_ns > plan.asof_ns:
        raise PermissionError("exposure evidence is unavailable at the requested cutoff")
    metadata = catalog.manifest.data["sources"]
    sizes = [item["bytes"] for item in metadata]
    if not sizes or max(sizes) > service.budget.max_artifact_bytes or sum(sizes) > service.budget.max_total_bytes:
        raise ResourceLimit("retained exposure source exceeds the evidence byte budget")
    qualification, candidate = qualify_quick_snapshot(service, **request, outputs=("STATE_NET_PNL",))
    left = qualification.data
    result = dict(schema="quantbt.ri.exposure_reference_report.v1", plan_id=exposure_plan.identity,
                  mechanism_id=exposure_plan.mechanism_id, reference_scope=exposure_plan.comparator,
                  falsification=exposure_plan.falsification, report_cutoff_ns=plan.asof_ns,
                  source_ref=evidence_ref, source_witness_id=witness.identity, claim="DESCRIPTIVE_ACCOUNT_COMPARISON")
    if left["account_status"] != "compute_from_existing" or not left["binding"]["periods"]:
        return Record.of(result | dict(status="UNAVAILABLE", reason=left["account_reason"]))
    if sum(sizes) + len(candidate.record.payload.encode()) > service.budget.max_total_bytes:
        raise ResourceLimit("exposure and candidate account exceed the evidence byte budget")
    data = catalog.require_ref(evidence_ref)
    catalog.verify_current()
    _shape(data, ("schema", "plan_id", "axis_id", "scope_id", "currency", "cost_basis", "candidate", "reference", "features"),
           "exposure reference evidence")
    if exposure_plan.feature_bins is None and data["features"] is not None:
        raise EvidenceError("evaluation features require a registered development bin fit")
    clock = left["interval"]
    meta = candidate.manifest.record.data
    if ((data["schema"], data["plan_id"], data["axis_id"], data["scope_id"], data["currency"], data["cost_basis"]) !=
            (SCHEMA, exposure_plan.identity, request["context"].axis_id, request["context"].scope_id,
             plan.reporting_currency, "AUTHORITATIVE_NET")
            or (witness.start_ns, witness.end_ns) != (clock["start_ns"], clock["end_ns"])
            or meta["evidence_role"] != "IS" or witness.role != "development"
            or witness.ready_ns < meta["clock"]["available_at_ns"]
            or type(data["candidate"]) is not dict or data["candidate"].get("bundle_id") != candidate.identity):
        raise EvidenceError("exposure evidence differs from the qualified account or comparison")
    periods = left["binding"]["periods"]
    candidate_panel = service._panel(candidate, plan)
    _same_panel(candidate_panel.data, left["binding"])
    pieces, state_witnesses = _interior(periods, request["context"], access, service.budget)
    result["candidate"] = _arm_summary(data["candidate"], candidate_panel.data, periods, pieces, service.budget, witness)
    dependencies = set(left["dependency_ids"]) | {witness.identity, *(ref.identity for ref in state_witnesses)}
    reference = exposure_plan.reference
    reason = "REFERENCE_UNAVAILABLE"
    comparison = dict(status="UNAVAILABLE", reason=reason)
    if reference is not None:
        if reference.run == request["run"]:
            raise EvidenceError("an original distinct reference run is required")
        reference_request = request | dict(run=reference.run, source_dependencies=reference.sources)
        try:
            ref_qualification, bundle = qualify_quick_snapshot(service, **reference_request, outputs=("STATE_NET_PNL",))
        except LookupError:
            bundle = None
        if bundle is not None:
            right = ref_qualification.data
            dependencies.update(right["dependency_ids"])
            blocked = right["account_reason"] or _compatibility(candidate, bundle, left, right)
            if blocked:
                comparison["reason"] = blocked
            elif (type(data["reference"]) is not dict or data["reference"].get("bundle_id") != bundle.identity
                  or witness.ready_ns < bundle.manifest.record.data["clock"]["available_at_ns"]):
                raise EvidenceError("exposure evidence does not bind the exact original reference")
            else:
                if sum(sizes) + len(candidate.record.payload.encode()) + len(bundle.record.payload.encode()) > service.budget.max_total_bytes:
                    raise ResourceLimit("exposure and matched accounts exceed the evidence byte budget")
                panel = service._panel(bundle, plan)
                _same_panel(panel.data, right["binding"])
                result["reference"] = _arm_summary(data["reference"], panel.data, periods, pieces, service.budget, witness)
                comparison = _paired(candidate_panel.data, panel.data)
                comparison["booked_components"] = _posting_delta(result["candidate"], result["reference"])
    elif data["reference"] is not None:
        raise EvidenceError("unregistered reference supplied in retained exposure evidence")
    if exposure_plan.feature_bins is not None:
        if comparison.get("periods") and data["features"] is not None:
            fit = exposure_plan.feature_bins
            result["feature_bins"] = fit.describe(data["features"], comparison["periods"], access,
                                                   service.budget, publication_ns=witness.ready_ns)
            dependencies.update(row.source.identity for row in fit.training)
        else:
            result["feature_bins"] = dict(status="UNAVAILABLE", reason="MATCHED_EVALUATION_FEATURES_REQUIRED")
    result.update(status="OBSERVED_COMPARISON" if comparison["status"] == "MATCHED" else "PARTIAL",
                  comparison=comparison,
                  interpretation=dict(status="ABSTAINED", reason="DESCRIPTIVE_COMPARISON_ONLY"
                                      if comparison["status"] == "MATCHED" else comparison.get("reason", "INCOMPLETE_MATCHED_PATH")),
                  usage_id=digest(dict(policy=access.identity, dependencies=sorted(dependencies), plan=exposure_plan.identity)))
    record = Record.of(result)
    if len(record.payload.encode()) > service.budget.max_total_bytes:
        raise ResourceLimit("exposure report exceeds the evidence byte budget")
    return record
