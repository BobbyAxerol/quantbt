"""One cold APF adapter into the versioned shared reporting unitization service."""
from math import isfinite

import numpy as np

from quantbt.metrics.reporting.flow_units import (
    FlowAwareReportingContractV1, UNIT_DRAWDOWN_DETAIL_METRICS, exact_interval, reduce_unit_path,
)
from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from quantbt.mode5.dossier.records import Record

from .contracts import APFPlan, EvidenceBundle
from .errors import EvidenceError
from .normalization_inputs import FXView, clock, reporting_amount, revision_reasons, validate_points
from .normalization_boundaries import collect_boundaries

DAY_NS = 86_400_000_000_000


def _metric(value, reason=None, unit="ratio"):
    if value is not None and not isfinite(value):
        value, reason = None, "NUMERIC_OVERFLOW"
    return dict(value=value, status="VALID" if value is not None else "UNAVAILABLE",
                reason=reason, unit=unit)


def _worst_periods(rows, reasons):
    qualified = [(index, row) for index, row in enumerate(rows)
                 if row["normalization"] == "EXACT" and row["simple_net_return"] is not None]
    ranked = sorted(qualified, key=lambda item: item[1]["simple_net_return"])
    selected = ranked[:10]
    return dict(status="VALID" if selected and not reasons else "OBSERVED_INTERVALS_ONLY" if selected else "UNAVAILABLE",
        reason="QUALIFIED_OBSERVED_INTERVALS_ONLY" if selected and reasons else None if selected else "NO_QUALIFIED_RETURN_INTERVALS",
        return_basis="net_mtm_twr_v1", unit="ratio", row_reference_basis="ZERO_BASED_PANEL_ROWS",
        period_basis="OBSERVED_INTERVALS_NOT_RETROFILLED_CALENDAR_DAYS",
        population="EXACT_NORMALIZATION_WITH_OBSERVED_SIMPLE_NET_RETURN_INCLUDING_OPEN_MTM",
        population_count=len(ranked), observed_period_count=max(0, len(rows)-1),
        unqualified_period_count=max(0, len(rows)-1)-len(ranked), limit=10,
        returned_count=len(selected), omitted_count=len(ranked)-len(selected),
        ordering="SIMPLE_NET_RETURN_ASCENDING",
        tie_policy="EXACT_RETURN_TIES_KEEP_SOURCE_CHRONOLOGY_NO_CUTOFF_EXPANSION",
        cutoff_tie_omitted_count=sum(row["simple_net_return"] == selected[-1][1]["simple_net_return"]
            for _, row in ranked[10:]) if selected else 0,
        rows=[dict(row_index=index, period_start_ns=row["period_start_ns"], period_end_ns=row["period_end_ns"],
                   segment_id=row["segment_id"], simple_net_return=row["simple_net_return"])
              for index, row in selected])


def _drawdown_reporting(rows, plan, reasons, unit_path):
    segments, paths = {}, {}
    for row in rows:
        segments.setdefault(row["segment_id"], []).append(row)
    for mark in unit_path:
        paths.setdefault(mark["segment_id"], []).append(mark)
    complete = not reasons and len(rows) >= 2 and len(segments) == 1
    reports, complete_reduced = [], None
    contract = FlowAwareReportingContractV1(plan.reporting_currency, plan.risk_numeraire, plan.year_days)
    for segment, observations in segments.items():
        blocked = next((row for row in observations
                        if set(row["reasons"])-{"EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING"}), None)
        # Keep independently valued boundary marks, but never an invalid account
        # endpoint or later marks across that interval's missing qualification.
        marks = [mark for mark in paths.get(segment, []) if blocked is None
                 or mark["time_ns"] < blocked["period_end_ns"]
                 or mark["time_ns"] == blocked["period_end_ns"] and mark["origin"] != "ACCOUNT_MARK"]
        if marks and marks[0]["unit_nav"] > 0:
            reduced = reduce_unit_path([mark["time_ns"] for mark in marks], [mark["unit_nav"] for mark in marks],
                                       contract, include_drawdown_details=True)
            detail = reduced["drawdown_details"]
            if complete:
                complete_reduced = reduced
        else:
            detail = dict(status="UNAVAILABLE", reason="OBSERVED_POSITIVE_UNIT_PATH_REQUIRED", metrics={}, episodes=None,
                          observed_start_ns=None, observed_end_ns=None)
        reports.append(dict(detail, segment_id=segment,
            scope_status="COMPLETE_HORIZON" if complete else "OBSERVED_PREFIX_ONLY",
            scope_reason=None if complete else "COMPLETE_INVESTMENT_HORIZON_NOT_QUALIFIED",
            first_blocked_time_ns=blocked["period_end_ns"] if blocked is not None else None))
    if len(reports) > 1:
        status, reason = "INDEPENDENT_SEGMENTS_ONLY", "CONTIGUOUS_SINGLE_SEGMENT_REQUIRED_FOR_ELAPSED_DRAWDOWN"
    elif reports and reports[0]["status"] == "VALID":
        status = "VALID" if complete else "OBSERVED_PREFIX_ONLY"
        reason = None if complete else "COMPLETE_INVESTMENT_HORIZON_NOT_QUALIFIED"
    else:
        status, reason = "UNAVAILABLE", reports[0]["reason"] if reports else "OBSERVED_POSITIVE_UNIT_PATH_REQUIRED"
    return dict(schema="quantbt.apf_unit_drawdown_reporting.v1", status=status, reason=reason,
        basis="FLOW_ADJUSTED_UNIT_NAV_INCLUDING_OPEN_MTM", duration_unit="nanoseconds",
        duration_basis="ELAPSED_PEAK_TO_RECOVERY_OR_LAST_OBSERVED_MARK",
        missing_clock_policy="OBSERVED_ONLY_NO_RETROFILL", segment_policy="INDEPENDENT_NO_STITCHING",
        segments=reports), complete_reduced


def _summary(rows, unit_path, physical_path, coverage_reasons, physical_boundaries_complete, valuation_issue,
             drawdown_reporting, reduced, worst_periods):
    unavailable = _metric(None, "COMPLETE_CONTIGUOUS_UNIT_PATH_REQUIRED")
    metrics = dict(total_return=unavailable, cagr=unavailable, investment_max_drawdown=unavailable)
    if reduced is not None:
        for target, source in (("total_return", "account.total_return"), ("cagr", "account.cagr_elapsed"),
                               ("investment_max_drawdown", "drawdown.max_depth")):
            m = reduced[source]
            metrics[target] = _metric(m["value"], m["reason"])
    for name in UNIT_DRAWDOWN_DETAIL_METRICS:
        unit = "nanoseconds" if name.endswith("_ns") else "count"
        metric = _metric(None, drawdown_reporting["reason"], unit)
        if drawdown_reporting["status"] in {"VALID", "OBSERVED_PREFIX_ONLY"}:
            source = drawdown_reporting["segments"][0]["metrics"][name]
            metric = dict(value=source["value"], status=source["status"].upper(), reason=source["reason"], unit=source["unit"])
            if metric["value"] is not None and drawdown_reporting["status"] == "OBSERVED_PREFIX_ONLY":
                metric.update(status="OBSERVED_PREFIX_ONLY", reason=drawdown_reporting["reason"])
        metrics[name] = metric
    metrics["worst_period_return"] = _metric(worst_periods["rows"][0]["simple_net_return"] if worst_periods["rows"] else None,
                                            worst_periods["reason"])
    if worst_periods["status"] == "OBSERVED_INTERVALS_ONLY":
        metrics["worst_period_return"]["status"] = "OBSERVED_INTERVALS_ONLY"
    if unit_path and metrics["investment_max_drawdown"]["value"] is None:
        segments = {}
        for row in unit_path:
            segments.setdefault(row["segment_id"], []).append(row)
        depths = [scan_ordered_mark_depth([r["time_ns"] for r in part], [r["unit_nav"] for r in part])
                  for part in segments.values() if part[0]["unit_nav"] > 0]
        if depths:
            metrics["investment_max_drawdown"] = dict(value=max(depths), status="OBSERVED_PREFIX_ONLY",
                reason="COMPLETE_INVESTMENT_HORIZON_NOT_QUALIFIED", unit="ratio")
    physical = [r["physical_equity"] for r in rows]
    has_endpoints = bool(valuation_issue is None and physical and physical[0] is not None and physical[0] > 0
                         and physical[-1] is not None)
    if (has_endpoints and not coverage_reasons and physical_boundaries_complete
            and all(equity is not None for equity in physical)):
        # Preserve the rounded depth and let _metric classify an infinite result.
        with np.errstate(over="ignore", under="ignore"):
            maximum = scan_ordered_mark_depth([r[0] for r in physical_path], [r[1] for r in physical_path])
        metrics["physical_funds_max_drawdown"] = _metric(maximum)
    else:
        metrics["physical_funds_max_drawdown"] = _metric(None, valuation_issue or "FULL_VALUED_PHYSICAL_PATH_REQUIRED")
    if has_endpoints and not any(reason in coverage_reasons for reason in (
        "DECLARED_HORIZON_NOT_FULLY_OBSERVED", "FLOW_AFTER_TERMINAL_VALUATION",
    )):
        metrics["physical_funds_growth"] = _metric(physical[-1]/physical[0]-1)
    else:
        metrics["physical_funds_growth"] = _metric(None, valuation_issue or "POSITIVE_OPENING_PHYSICAL_NAV_REQUIRED")
    metrics["closed_trade_profit_factor"] = _metric(None, "AUTHORITATIVE_CLOSED_TRADE_LEDGER_REQUIRED")
    metrics["closed_action_win_rate"] = _metric(None, "AUTHORITATIVE_ACTION_ATTRIBUTION_REQUIRED")
    return metrics


def _unit_mark(path, time_ns, available_at, nav, segment, origin, event_ref=None):
    if nav is None:
        return
    previous = path[-1] if path and path[-1]["segment_id"] == segment else None
    gross = nav/previous["unit_nav"] if previous and previous["unit_nav"] > 0 else None
    simple = gross-1 if gross is not None and isfinite(gross) else None
    from math import log
    log_return = log(nav)-log(previous["unit_nav"]) if previous and previous["unit_nav"] > 0 and nav > 0 else None
    if previous:
        available_at = max(available_at, previous["available_at_ns"])
    path.append(dict(time_ns=time_ns, available_at_ns=available_at, unit_nav=nav,
        segment_id=segment, origin=origin, event_ref=event_ref,
        peak_unit_nav=max(previous["peak_unit_nav"],nav) if previous else nav,
        investment_drawdown=1-nav/max(previous["peak_unit_nav"],nav) if previous else 0.,
        simple_net_return=simple, log_net_return=log_return,
        simple_reason="NUMERIC_OVERFLOW" if gross is not None and not isfinite(gross) else None,
        log_reason="NONPOSITIVE_GROSS_RETURN" if previous and previous["unit_nav"] > 0 and nav <= 0 else None))


def _role(point, previous, manifest):
    intervals = manifest.get("data_role_intervals", [])
    role = manifest["evidence_role"]
    if intervals:
        role = next(i["role"] for i in intervals if i["start_ns"] < point["time_ns"] <= i["end_ns"]
                    or point["time_ns"] == manifest["clock"]["start_ns"] == i["start_ns"])
    crossing = previous is not None and any(previous["time_ns"] < i["end_ns"] < point["time_ns"] for i in intervals[:-1])
    return "mixed" if crossing else role, crossing


def normalize(bundle: EvidenceBundle, plan: APFPlan):
    if not isinstance(bundle, EvidenceBundle) or not isinstance(plan, APFPlan):
        raise TypeError("immutable evidence bundle and APF plan required")
    data = bundle.record.data
    m, tables = data["manifest"], data["tables"]
    points = tables["economic_path"]
    validate_points(points, m)
    flows = tables.get("cashflows", [])
    if len({r.get("flow_id") for r in flows}) != len(flows) or len({clock(r) for r in flows}) != len(flows):
        raise EvidenceError("distinct flow IDs and microstep clocks required")
    if flows != sorted(flows, key=clock):
        raise EvidenceError("ordered flow tape required")
    global_reasons = revision_reasons(m)
    if m["economics"]["valuation_basis"] != "FULL_ECONOMIC_NAV":
        global_reasons.append("FULL_ECONOMIC_NAV_REQUIRED")
    if m["economics"]["capital_basis"] not in {"FULL_ACCOUNT", "FULL_FUNDED_SCOPE"}:
        global_reasons.append("INCOMPATIBLE_CAPITAL_BASIS")
    if m["scope"]["kind"] == "SLEEVE" and m["scope"]["attribution"] != "RECONCILED_SLEEVE":
        global_reasons.append("ATTRIBUTION_UNAVAILABLE")
    valuation_issue = next(iter(global_reasons), None)
    flow_contract = m["economics"]["flow_contract"]
    physical_boundaries_complete = False
    if flow_contract == "UNKNOWN":
        global_reasons.append("FLOW_HISTORY_UNKNOWN")
    elif flow_contract == "ATTESTED_NONE" and flows:
        global_reasons.append("NO_FLOW_ATTESTATION_CONTRADICTED")
    elif flow_contract == "EXPLICIT_EVENTS" and "cashflows" not in tables:
        global_reasons.append("FLOW_TABLE_MISSING")
    else:
        physical_boundaries_complete = True
    fx = FXView(tables.get("fx", []), m, plan)
    rows, invalidity, unit_path, physical_path = [], [], [], []
    units, previous_nav, peak = None, None, None
    cursor, previous, terminal, segment_seen = 0, None, False, set()
    for point in points:
        if point["time_ns"] > plan.asof_ns:
            break
        reasons = list(global_reasons)
        physical = None
        valuation_available_at = point["available_at_ns"]
        mark_available_at = valuation_available_at
        valuation_known = valuation_available_at <= plan.asof_ns
        valuation_status = point["status"] if valuation_known else "NOT_AVAILABLE"
        if not valuation_known:
            reasons.append("VALUATION_NOT_AVAILABLE")
        elif valuation_status != "VALID":
            reasons.append("VALUATION_" + valuation_status)
        else:
            try:
                rate, fx_available_at = fx.at(point["time_ns"], valuation_available_at)
                mark_available_at = max(valuation_available_at, fx_available_at)
                physical = reporting_amount(point["equity"], rate)
            except EvidenceError as error:
                reasons.append(str(error))
        batch = collect_boundaries(flows, cursor, previous, point, fx, m, plan)
        cursor, boundaries, boundary_flows, external = batch.next_cursor, batch.boundaries, batch.flows, batch.external_flow
        reasons.extend(batch.reasons)
        physical_path.extend(batch.physical_marks)
        physical_boundaries_complete = physical_boundaries_complete and batch.physical_marks_complete
        new_segment = previous is None or point["segment_id"] != previous["segment_id"]
        available_at = mark_available_at
        if new_segment:
            if point["segment_id"] in segment_seen:
                raise EvidenceError("segment identity cannot be reused after discontinuity")
            segment_seen.add(point["segment_id"])
            if previous is not None:
                if boundaries and units is not None and previous_nav is not None and previous_nav > 0 and not global_reasons and not batch.reasons:
                    try:
                        old = exact_interval(units, previous_nav, boundaries[-1].post_nav, boundaries)
                        for flow, navs in zip(boundary_flows, old.boundary_unit_navs):
                            for side, value in zip(("PRE_FLOW", "POST_FLOW"), navs):
                                _unit_mark(unit_path, flow["time_ns"], flow["available_at_ns"], value,
                                           previous["segment_id"], side, flow["flow_id"])
                    except ValueError as error:
                        reasons.append(str(error))
                reasons.append("EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING")
            terminal = False
            units = physical if physical is not None and physical > 0 and not [r for r in reasons if r != "EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING"] else None
            previous_nav, peak = (1., 1.) if units is not None else (None, None)
        else:
            # Returns, unit NAV and drawdown depend on the opening unit
            # state as well as current marks and accepted flow valuations.
            available_at = max(available_at, rows[-1]["available_at_ns"],
                               *(ready for _, _, ready in batch.physical_marks))
        interval_reasons = [r for r in reasons if r != "EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING"]
        if previous is not None and plan.frequency_ns is not None and point["time_ns"]-previous["time_ns"] != plan.frequency_ns:
            interval_reasons.append("CALENDAR_GAP_OR_FREQUENCY_MISMATCH")
        simple, log, log_reason, nav = None, None, None, previous_nav if new_segment else None
        pnl = None
        if not new_segment:
            if terminal:
                interval_reasons.append("NONPOSITIVE_CAPITAL_CONTINUATION")
            elif units is None or previous_nav is None:
                interval_reasons.append("UNIT_PATH_CONTINUITY_UNAVAILABLE")
            if not interval_reasons and physical is not None:
                try:
                    result = exact_interval(units, previous_nav, physical, tuple(boundaries))
                    for flow, navs in zip(boundary_flows, result.boundary_unit_navs):
                        for side, value in zip(("PRE_FLOW", "POST_FLOW"), navs):
                            _unit_mark(unit_path, flow["time_ns"], flow["available_at_ns"], value,
                                       point["segment_id"], side, flow["flow_id"])
                            if value is not None:
                                peak = max(peak if peak is not None else value, value)
                    units, nav, simple, log, log_reason = (result.units, result.unit_nav,
                        result.simple_return, result.log_return, result.log_reason)
                    if rows[-1]["physical_equity"] is not None:
                        pnl = physical - rows[-1]["physical_equity"] - external
                        if not isfinite(pnl):
                            pnl = None
                    if nav <= 0:
                        terminal = True
                    previous_nav = nav
                    if result.terminal_boundary_index is not None:
                        interval_reasons.append(result.terminal_reason)
                        nav, simple, log, log_reason = None, None, None, result.terminal_reason
                        terminal = True
                except ValueError as error:
                    interval_reasons.append(str(error))
            if interval_reasons:
                units, previous_nav = None, None
        if new_segment and physical is not None and physical <= 0:
            interval_reasons.append("NONPOSITIVE_OPENING_CAPITAL")
            nav = None
            terminal = True
        _unit_mark(unit_path, point["time_ns"], available_at, nav, point["segment_id"], "ACCOUNT_MARK")
        if physical is not None:
            physical_path.append((point["time_ns"], physical, mark_available_at))
        role, role_crossing = _role(point, previous, m)
        if role_crossing:
            interval_reasons.append("DATA_ROLE_BOUNDARY_REQUIRES_VALUATION")
            simple, log, log_reason = None, None, "DATA_ROLE_BOUNDARY_REQUIRES_VALUATION"
        dd = None
        if nav is not None:
            peak = max(peak if peak is not None else nav, nav)
            dd = 1-nav/peak
        reasons = sorted(set(reasons + interval_reasons))
        row = dict(run_key=m["key"], scope_id=m["scope"]["scope_id"],
            period_start_ns=previous["time_ns"] if previous is not None else point["time_ns"],
            period_end_ns=point["time_ns"], observed_at_ns=point["time_ns"],
            available_at_ns=available_at, valuation_available_at_ns=valuation_available_at,
            segment_id=point["segment_id"], native_equity=point["equity"] if valuation_known else None,
            native_currency=m["economics"]["native_currency"],
            physical_equity=physical, reporting_currency=plan.reporting_currency,
            risk_numeraire=plan.risk_numeraire, unit_nav=nav, units=units,
            simple_net_return=simple, log_net_return=log, log_reason=log_reason,
            investment_drawdown=dd, external_flow=external if not reasons else None, net_pnl=pnl,
            active_exposure=point["active_exposure"] if valuation_known else None,
            valuation_status=valuation_status,
            stage=m["stage"], data_role=role, source_revision=m["key"]["revision"],
            observation_status=m["observation_status"],
            event_refs=point["event_refs"] if valuation_known else [],
            return_basis=plan.normalization, normalization="EXACT" if not reasons else "BLOCKED",
            reasons=reasons)
        rows.append(row)
        if reasons or log_reason:
            invalidity.append(dict(time_ns=point["time_ns"], reasons=reasons, log_reason=log_reason))
        previous = point
    coverage_reasons = []
    if any("CALENDAR_GAP_OR_FREQUENCY_MISMATCH" in r["reasons"] for r in rows):
        coverage_reasons.append("PHYSICAL_OBSERVATION_GRID_INCOMPLETE")
    if cursor < len(flows) and flows[cursor]["time_ns"] <= min(m["clock"]["watermark_ns"], plan.asof_ns):
        coverage_reasons.append("FLOW_AFTER_TERMINAL_VALUATION")
    if not rows or rows[0]["period_end_ns"] != m["clock"]["start_ns"] or rows[-1]["period_end_ns"] != min(m["clock"]["watermark_ns"], plan.asof_ns):
        coverage_reasons.append("DECLARED_HORIZON_NOT_FULLY_OBSERVED")
    reasons = sorted(set(global_reasons + coverage_reasons + [r for row in rows for r in row["reasons"]]))
    valid = sum(row["simple_net_return"] is not None for row in rows)
    worst_periods = _worst_periods(rows, reasons)
    drawdown_reporting, reduced = _drawdown_reporting(rows, plan, reasons, unit_path)
    return Record.of(dict(schema="quantbt.canonical_return_panel.v1", manifest_id=bundle.manifest.identity,
        evidence_id=bundle.identity, plan_id=plan.identity, rows=rows, invalidity=invalidity,
        status="SUPPORTED_RETURN" if not reasons and valid else "PARTIAL" if valid else "BLOCKED",
        reasons=reasons, qualified_intervals=valid, observed_intervals=max(0, len(rows)-1),
        metrics=_summary(rows, unit_path, physical_path, coverage_reasons, physical_boundaries_complete, valuation_issue,
                         drawdown_reporting, reduced, worst_periods),
        worst_periods=worst_periods, drawdown_reporting=drawdown_reporting,
        unit_path=unit_path,
        physical_path=[dict(time_ns=t, physical_equity=value, available_at_ns=available)
                       for t, value, available in physical_path],
        fields_available={"returns": bool(valid), "physical_equity": any(r["physical_equity"] is not None for r in rows),
                          "exposure": any(r["active_exposure"] is not None and r["valuation_status"] == "VALID" for r in rows),
                          "exposure_table_present_unqualified": "exposure" in tables, "replay": False},
        limits=["Read-only account normalization, not sleeve attribution or executable joint replay.",
                "Investment metrics use unit NAV; physical-funds metrics are separately labelled.",
                "No closed-trade/action metrics are inferred from a return panel."]))
