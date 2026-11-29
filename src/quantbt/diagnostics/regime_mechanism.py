"""Read retained opportunity, realized exposure and recognition facts on one Quick account."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from math import fsum, isfinite, ulp

from quantbt.mode5.dossier.records import Record

from .apf.errors import ResourceLimit
from .quick_analysis import _same_panel
from .quick_mechanism import MECHANISM_REQUIREMENTS
from .quick_preflight import qualify_quick_snapshot
from .regime_catalog import require_regime_catalog_sources
from .regime_mechanism_evidence import EXECUTION_PROFILES, NATIVE_CLOSE_PROFILE, validate_mechanism_evidence


OUTPUT_SCHEMA = "quantbt.ri.regime_mechanism.v1"
_OUTPUTS = ("STATE_NET_PNL", *MECHANISM_REQUIREMENTS)


def _ratio(count, total):
    return count / total if total else None


def _opportunity_summary(roots):
    mature = [row for row in roots if row["maturity"] == "MATURE_ELIGIBILITY_WINDOW"]
    attempted = sum(row["eligible_attempts"] > 0 for row in mature)
    admitted = sum(row["admitted_attempts"] > 0 for row in mature)
    filled = sum(row["observed_fills"] > 0 for row in mature)
    return dict(
        roots=len(roots), mature_roots=len(mature), pending_roots=len(roots) - len(mature),
        attempted_mature_roots=attempted, admitted_mature_roots=admitted,
        any_fill_mature_roots=filled, late_opportunity_reports=sum(row["late_report"] for row in roots),
        observed_fills=sum(row["observed_fills"] for row in roots),
        rejected_attempts=sum(row["rejected_attempts"] for row in roots),
        excluded_attempts=sum(row["excluded_attempts"] for row in roots),
        attempt_rate=_ratio(attempted, len(mature)), admission_rate_given_attempt=_ratio(admitted, attempted),
        observed_any_fill_given_admission=_ratio(filled, admitted),
    )


def _participation(tables, periods, end, denominator):
    if any(tables[name] is None for name in ("opportunities", "attempts", "fills")):
        return dict(status="UNAVAILABLE", reason="PARTICIPATION_EVENT_ROSTER_REQUIRED")
    opening_times = [row["start_ns"] for row in periods]
    opportunities = {row["id"]: row for row in tables["opportunities"]}
    roots = {}
    for key, row in opportunities.items():
        first_known = row["available_ns"]
        within_scope = first_known < end and first_known < row["expires_ns"]
        roots[key] = dict(id=key, cohort_label=periods[bisect_right(opening_times, first_known) - 1]["label"]
                          if within_scope else None, observed_ns=row["observed_ns"],
                          available_ns=first_known, expires_ns=row["expires_ns"],
                          late_report=first_known > row["observed_ns"],
                          maturity=("MATURE_ELIGIBILITY_WINDOW" if row["expires_ns"] <= end else "PENDING_HORIZON")
                          if within_scope else "OUTSIDE_KNOWN_ELIGIBILITY_WINDOW",
                          eligible_attempts=0, admitted_attempts=0, rejected_attempts=0,
                          excluded_attempts=0, observed_fills=0)

    attempts = {}
    attempt_results = []
    for row in tables["attempts"]:
        key = row["opportunity_id"]
        if key not in opportunities:
            raise ValueError("attempt does not resolve to a registered opportunity root")
        opportunity = opportunities[key]
        root = roots[key]
        if row["time_ns"] < opportunity["observed_ns"]:
            raise ValueError("attempt precedes the registered opportunity")
        reason = None
        if not opportunity["available_ns"] <= row["time_ns"] < end:
            reason = "OUTSIDE_KNOWN_ACCOUNT_WINDOW"
        elif row["time_ns"] >= opportunity["expires_ns"]:
            reason = "OPPORTUNITY_EXPIRED"
        admitted = row["disposition"] == "ADMITTED"
        if reason is not None:
            if admitted:
                raise ValueError("admitted attempt outside the opportunity eligibility window")
            root["excluded_attempts"] += 1
        else:
            root["eligible_attempts"] += 1
            root["admitted_attempts"] += admitted
            root["rejected_attempts"] += not admitted
        attempts[row["id"]] = row
        attempt_results.append(dict(id=row["id"], opportunity_id=key, exclusion=reason))

    for row in tables["fills"]:
        attempt = attempts.get(row["attempt_id"])
        # Outcome availability can lag economic execution, including an attempt report.
        if attempt is None or attempt["disposition"] != "ADMITTED" or row["time_ns"] < attempt["time_ns"]:
            raise ValueError("fill requires a prior admitted attempt for the same roster")
        roots[attempt["opportunity_id"]]["observed_fills"] += 1

    groups = defaultdict(list)
    for root in roots.values():
        if root["cohort_label"] is not None:
            groups[root["cohort_label"]].append(root)
    eligible = [root for group in groups.values() for root in group]
    return dict(
        status="COMPLETE", denominator=denominator, cohort_clock="FIRST_PRODUCER_AVAILABILITY",
        fill_basis="OBSERVED_THROUGH_ACCOUNT_CLOSE", window_maturity_basis="REGISTERED_ELIGIBILITY_EXPIRY",
        registered_roots=len(roots), outside_known_window_roots=len(roots) - len(eligible),
        account=_opportunity_summary(eligible),
        states=[dict(label=label, **_opportunity_summary(groups[label]))
                for label in sorted({period["label"] for period in periods})],
        roots=list(roots.values()), attempts=attempt_results,
        fill_links=[dict(id=row["id"], attempt_id=row["attempt_id"]) for row in tables["fills"]],
    )


def _duration_row(label, elapsed, covered, active):
    return dict(label=label, calendar_ns=elapsed, covered_ns=covered, uncovered_ns=elapsed - covered,
                active_ns=active if covered else None, inactive_ns=covered - active if covered else None)


def _exposure(rows, periods, measure):
    if rows is None:
        return dict(status="UNAVAILABLE", reason="REALIZED_EXPOSURE_INTERVALS_REQUIRED")
    intervals = sorted(rows, key=lambda row: row["start_ns"])
    if any(left["end_ns"] > right["start_ns"] for left, right in zip(intervals, intervals[1:])):
        raise ValueError("overlapping realized exposure intervals")
    cursor = 0
    groups = defaultdict(lambda: [0, 0, 0])
    for period in periods:
        start, end = period["start_ns"], period["end_ns"]
        group = groups[period["label"]]
        group[0] += end - start
        while cursor < len(intervals) and intervals[cursor]["start_ns"] < end:
            row = intervals[cursor]
            duration = min(end, row["end_ns"]) - max(start, row["start_ns"])
            group[1] += duration
            group[2] += duration if row["active"] else 0
            if row["end_ns"] > end:
                break
            cursor += 1
    total = _duration_row(None, *map(sum, zip(*groups.values())))
    status = "COMPLETE" if not total["uncovered_ns"] else "PARTIAL" if total["covered_ns"] else "UNAVAILABLE"
    return dict(status=status, reason=None if status == "COMPLETE" else "REALIZED_EXPOSURE_COVERAGE_GAP",
                measure=measure, unit="nanosecond", account=total,
                states=[_duration_row(label, *values) for label, values in sorted(groups.items())])


def _sum_costs(rows):
    if not rows:
        return None
    return {name: fsum(row[name] for row in rows)
            for name in ("gross_before_fee_carry", "fee", "carry", "net_pnl")}


def _cost_attribution(tables, periods, marks, currency, equity_precision=0.0):
    if any(tables[name] is None for name in ("costs", "gross")):
        return dict(status="UNAVAILABLE", reason="RECONCILED_COST_POSTINGS_REQUIRED")
    period_keys = [(period["start_ns"], period["end_ns"]) for period in periods]
    valid_keys = set(period_keys)
    gross = {}
    for row in tables["gross"]:
        key = (row["start_ns"], row["end_ns"])
        if key not in valid_keys or key in gross:
            raise ValueError("gross evidence must identify one exact canonical interval")
        gross[key] = row
    costs = defaultdict(list)
    stops = [end for _, end in period_keys]
    for row in tables["costs"]:
        index = bisect_left(stops, row["time_ns"])
        costs[index, row["kind"]].append(row)

    rows, groups, period_support = [], defaultdict(list), defaultdict(int)
    for i, (period, mark, key) in enumerate(zip(periods, marks, period_keys)):
        label = period["label"]
        period_support[label] += 1
        fee, carry = costs[i, "FEE"], costs[i, "CARRY"]
        item = dict(label=label, start_ns=key[0], end_ns=key[1], net_pnl=mark["net_pnl"],
                    gross_id=gross[key]["id"] if key in gross else None,
                    fee_ids=[row["id"] for row in fee], carry_ids=[row["id"] for row in carry])
        if key not in gross or item["net_pnl"] is None:
            rows.append(dict(item, status="UNAVAILABLE", reason="CANONICAL_NET_OR_GROSS_MISSING"))
            continue
        components = dict(gross_before_fee_carry=gross[key]["amount"],
                          fee=fsum(row["amount"] for row in fee), carry=fsum(row["amount"] for row in carry))
        actual = fsum(components.values())
        residual = item["net_pnl"] - actual
        tolerance = fsum((equity_precision, *(4 * ulp(value)
                         for value in (*components.values(), item["net_pnl"], actual))))
        if not isfinite(residual) or abs(residual) > tolerance:
            rows.append(dict(item, status="UNRECONCILED", reason="COMPONENTS_DO_NOT_RECONCILE"))
            continue
        result = dict(item, **components, status="RECONCILED", residual=residual)
        groups[label].append(result)
        rows.append(result)

    reconciled = [row for row in rows if row["status"] == "RECONCILED"]
    status = "COMPLETE" if len(reconciled) == len(rows) else "PARTIAL" if reconciled else "UNAVAILABLE"
    return dict(status=status, currency=currency, recognition_interval="(opening, closing]",
                reason=None if status == "COMPLETE" else "PERIOD_RECONCILIATION_INCOMPLETE",
                periods=rows, account=dict(periods=len(rows), reconciled_periods=len(reconciled),
                                          observed_components=_sum_costs(reconciled)),
                states=[dict(label=label, periods=count, reconciled_periods=len(groups[label]),
                             observed_components=_sum_costs(groups[label]))
                        for label, count in sorted(period_support.items())])


def _hypothesis(components, source_ref):
    if any(row["status"] != "COMPLETE" for row in components.values()):
        return dict(status="ABSTAINED", reason="MECHANISM_COVERAGE_INCOMPLETE", hypotheses=[])
    hypotheses = []
    for row in components["COST_ATTRIBUTION"]["states"]:
        summary = row["observed_components"]
        if row["label"] != "UNKNOWN" and summary["gross_before_fee_carry"] > 0 > summary["net_pnl"] and summary["fee"] < 0:
            hypotheses.append(dict(
                id="COST_SENSITIVE", label=row["label"], evidence_ref=source_ref,
                alternative="Carry or differences in realized exposure may explain the observed loss.",
                control="Compare the same registered signal, opportunity population, capital and exposure policy.",
                required_inputs=["matched execution/cost profile", "same-scope recognition and exposure witnesses"],
                falsification="The matched cost change fails to improve net outcomes on the same cohort.",
            ))
    return dict(status="HYPOTHESIS" if hypotheses else "ABSTAINED",
                reason=None if hypotheses else "NO_QUALIFIED_COST_SENSITIVE_PATTERN", hypotheses=hypotheses)


def analyze_regime_mechanism(service, *, catalog=None, evidence_ref=None, transition_plan_ref=None,
                             transition_cost_model_ref=None, **request):
    if (catalog is None) != (evidence_ref is None):
        raise ValueError("both mechanism catalog and exact evidence reference are required")
    if transition_plan_ref is not None and catalog is None:
        raise ValueError("transition assessment requires native mechanism evidence")
    plan, access = request["plan"], request["access"]
    witness = transition_witness = None
    if catalog is not None:
        refs = (evidence_ref, *(ref for ref in (transition_plan_ref, transition_cost_model_ref) if ref is not None))
        witnesses = require_regime_catalog_sources(catalog, access, *refs)
        witness = witnesses[0]
        if transition_plan_ref is not None:
            transition_witness = witnesses[1]
        if any(source.ready_ns > plan.asof_ns for source in witnesses):
            raise PermissionError("mechanism evidence unavailable at the account snapshot cutoff")
        source_ids = {ref["source"] for ref in refs}
        sizes = [source["bytes"] for source in catalog.manifest.data["sources"] if source["source_id"] in source_ids]
        source_bytes = sum(sizes)
        if max(sizes) > service.budget.max_artifact_bytes or source_bytes > service.budget.max_total_bytes:
            raise ResourceLimit("mechanism evidence byte budget exceeded")
    qualification, bundle = qualify_quick_snapshot(service, **request, outputs=_OUTPUTS)
    quick = qualification.data
    binding = quick["binding"]
    meta = bundle.manifest.record.data
    exact = {key: binding[key] for key in ("manifest_id", "evidence_id", "axis_id", "scope_id")}
    exact.update(account_scope_id=meta["scope"]["scope_id"], currency=meta["economics"]["native_currency"])
    result = dict(schema=OUTPUT_SCHEMA, binding=exact, cutoff_ns=plan.asof_ns,
                  qualification_id=qualification.identity, usage_id=quick["usage_id"],
                  source_ref=None, source_witness_id=None, canonical_panel_id=None,
                  state_periods=binding["periods"],
                  inventory=quick["mechanism"]["inventory"], components={})
    if catalog is None or not binding["periods"]:
        components = {row["output"]: dict(status="UNAVAILABLE", reason=row["reason"])
                      for row in quick["outputs"] if row["output"] in MECHANISM_REQUIREMENTS}
        return Record.of(dict(result, status="UNAVAILABLE", components=components,
                              interpretation=dict(status="ABSTAINED", reason="MECHANISM_COVERAGE_INCOMPLETE",
                                                  hypotheses=[])))
    profile = EXECUTION_PROFILES.get(meta["economics"]["execution_profile"])
    if profile is None:
        raise ValueError("unsupported retained mechanism execution profile")
    if source_bytes + len(bundle.record.payload.encode("utf-8")) > service.budget.max_total_bytes:
        raise ResourceLimit("mechanism and account snapshot byte budget exceeded")
    catalog.verify_current()
    evidence = catalog.require_ref(evidence_ref)
    start, end = quick["interval"]["start_ns"], quick["interval"]["end_ns"]
    tables = validate_mechanism_evidence(evidence, binding=exact, witness=witness,
                                         budget=service.budget, limits=(start, end), profile=profile)
    if profile == NATIVE_CLOSE_PROFILE and not any(
            row["kind"] == "valuation" and row["revision"] == evidence["native"]["trace_id"]
            for row in meta["source_revisions"]):
        raise ValueError("native mechanism source differs from the account trace")
    canonical = service._panel(bundle, plan)
    panel = canonical.data
    _same_panel(panel, binding)
    periods = binding["periods"]
    # The owner posts gross and cash components separately. Subtraction of
    # two full-account equity levels also carries their binary rounding.
    equity_precision = 0.0
    if profile == NATIVE_CLOSE_PROFILE:
        equity_precision = 4 * max(ulp(row["equity"]) for row in bundle.record.data["tables"]["economic_path"]
                                   if row["equity"] is not None)
    components = dict(
        PARTICIPATION=_participation(tables, periods, end, evidence["producer"]["denominator"]),
        REALIZED_EXPOSURE_TIME=_exposure(tables["exposure"], periods, evidence["producer"]["exposure_measure"]),
        COST_ATTRIBUTION=_cost_attribution(tables, periods, panel["rows"][1:], exact["currency"], equity_precision),
    )
    statuses = {row["status"] for row in components.values()}
    if transition_plan_ref is not None:
        from .regime_transition import describe_native_transitions

        if profile != NATIVE_CLOSE_PROFILE:
            raise ValueError("observed transition recovery requires the native V5 close profile")
        registration = catalog.require_ref(transition_plan_ref)
        transitions = describe_native_transitions(
            registration, transition_witness=transition_witness,
            evidence=evidence, evidence_witness=witness, mechanism=tables, context=request["context"],
            periods=periods, marks=panel["rows"], attribution=components["COST_ATTRIBUTION"],
            frequency_ns=plan.frequency_ns, account_key=meta["key"], budget=service.budget,
            plan_ref=transition_plan_ref, mechanism_ref=evidence_ref)
        if transition_cost_model_ref is not None:
            from .regime_transition_costs import compare_transition_cost_model

            transitions["cost_comparison"] = compare_transition_cost_model(
                catalog.require_ref(transition_cost_model_ref), witness=witnesses[2],
                registration=registration, transitions=transitions, source_ref=transition_cost_model_ref,
            )
        result["transitions"] = transitions
        catalog.verify_current()
    return Record.of(dict(result, status=next(iter(statuses)) if len(statuses) == 1 else "PARTIAL",
                          source_ref=evidence_ref, source_witness_id=witness.identity, profile=profile,
                          producer=evidence["producer"], canonical_panel_id=canonical.identity,
                          components=components, interpretation=_hypothesis(components, evidence_ref)))
