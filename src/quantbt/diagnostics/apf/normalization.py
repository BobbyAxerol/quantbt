"""One cold APF adapter into the versioned shared reporting unitization service."""
from math import isfinite

from quantbt.metrics.reporting.flow_units import (
    ExactBoundary, FlowAwareReportingContractV1, exact_interval, reduce_unit_path,
)
from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from quantbt.mode5.dossier.records import Record

from .contracts import APFPlan, EvidenceBundle, number
from .errors import EvidenceError
from .normalization_inputs import FXView, clock, external_amount, revision_reasons, validate_points

DAY_NS = 86_400_000_000_000


def _metric(value, reason=None, unit="ratio"):
    if value is not None and not isfinite(value):
        value, reason = None, "NUMERIC_OVERFLOW"
    return dict(value=value, status="VALID" if value is not None else "UNAVAILABLE",
                reason=reason, unit=unit)


def _summary(rows, plan, reasons, unit_path, physical_path, coverage_reasons):
    unavailable = _metric(None, "COMPLETE_CONTIGUOUS_UNIT_PATH_REQUIRED")
    metrics = dict(total_return=unavailable, cagr=unavailable, investment_max_drawdown=unavailable)
    if rows and not reasons and len(rows) >= 2 and len({r["segment_id"] for r in rows}) == 1:
        nav = [r["unit_nav"] for r in unit_path]
        if all(v is not None for v in nav) and nav[0] > 0:
            reduced = reduce_unit_path([r["time_ns"] for r in unit_path], nav,
                FlowAwareReportingContractV1(plan.reporting_currency, plan.risk_numeraire, plan.year_days))
            for target, source in (("total_return", "account.total_return"), ("cagr", "account.cagr_elapsed"),
                                   ("investment_max_drawdown", "drawdown.max_depth")):
                m = reduced[source]
                metrics[target] = _metric(m["value"], m["reason"])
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
    if physical and not coverage_reasons and all(x is not None for x in physical) and physical[0] > 0:
        maximum = scan_ordered_mark_depth([r[0] for r in physical_path], [r[1] for r in physical_path])
        metrics["physical_funds_max_drawdown"] = _metric(maximum)
        metrics["physical_funds_growth"] = _metric(physical[-1]/physical[0]-1)
    else:
        metrics["physical_funds_max_drawdown"] = _metric(None, "FULL_VALUED_PHYSICAL_PATH_REQUIRED")
        metrics["physical_funds_growth"] = _metric(None, "POSITIVE_OPENING_PHYSICAL_NAV_REQUIRED")
    metrics["closed_trade_profit_factor"] = _metric(None, "AUTHORITATIVE_CLOSED_TRADE_LEDGER_REQUIRED")
    metrics["closed_action_win_rate"] = _metric(None, "AUTHORITATIVE_ACTION_ATTRIBUTION_REQUIRED")
    return metrics


def _unit_mark(path, time_ns, nav, segment, origin, event_ref=None):
    if nav is None:
        return
    previous = path[-1] if path and path[-1]["segment_id"] == segment else None
    simple = nav/previous["unit_nav"]-1 if previous and previous["unit_nav"] > 0 else None
    from math import log
    path.append(dict(time_ns=time_ns, unit_nav=nav, segment_id=segment, origin=origin, event_ref=event_ref,
        peak_unit_nav=max(previous["peak_unit_nav"],nav) if previous else nav,
        investment_drawdown=1-nav/max(previous["peak_unit_nav"],nav) if previous else 0.,
        simple_net_return=simple, log_net_return=log(1+simple) if simple is not None and simple > -1 else None,
        log_reason="NONPOSITIVE_GROSS_RETURN" if simple is not None and simple <= -1 else None))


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
    if m["economics"]["flow_contract"] == "UNKNOWN":
        global_reasons.append("FLOW_HISTORY_UNKNOWN")
    if m["economics"]["flow_contract"] == "ATTESTED_NONE" and flows:
        global_reasons.append("NO_FLOW_ATTESTATION_CONTRADICTED")
    if m["economics"]["flow_contract"] == "EXPLICIT_EVENTS" and "cashflows" not in tables:
        global_reasons.append("FLOW_TABLE_MISSING")
    if m["economics"]["valuation_basis"] != "FULL_ECONOMIC_NAV":
        global_reasons.append("FULL_ECONOMIC_NAV_REQUIRED")
    if m["economics"]["capital_basis"] not in {"FULL_ACCOUNT", "FULL_FUNDED_SCOPE"}:
        global_reasons.append("INCOMPATIBLE_CAPITAL_BASIS")
    if m["scope"]["kind"] == "SLEEVE" and m["scope"]["attribution"] != "RECONCILED_SLEEVE":
        global_reasons.append("ATTRIBUTION_UNAVAILABLE")
    fx = FXView(tables.get("fx", []), m, plan)
    rows, invalidity, unit_path, physical_path = [], [], [], []
    units, previous_nav, peak = None, None, None
    cursor, previous, terminal, segment_seen = 0, None, False, set()
    for point in points:
        if point["time_ns"] > plan.asof_ns:
            break
        current_clock = clock(point)
        reasons = list(global_reasons)
        physical = None
        if point["available_at_ns"] > plan.asof_ns:
            reasons.append("VALUATION_NOT_AVAILABLE")
        if point["status"] != "VALID":
            reasons.append("VALUATION_" + point["status"])
        elif point["available_at_ns"] <= plan.asof_ns:
            try:
                physical = point["equity"] * fx.at(point["time_ns"], point["available_at_ns"])
                number(physical)
            except (EvidenceError, OverflowError):
                reasons.append("FX_MISSING_OR_STALE")
                physical = None
        boundaries, boundary_flows, external = [], [], 0.
        while cursor < len(flows) and clock(flows[cursor]) <= current_clock:
            flow = flows[cursor]
            cursor += 1
            if previous is None or clock(flow) <= clock(previous):
                reasons.append("FLOW_OUTSIDE_OBSERVED_BOUNDARY")
                continue
            if flow["available_at_ns"] > min(plan.asof_ns, point["available_at_ns"]):
                reasons.append("FLOW_NOT_AVAILABLE_AT_VALUATION")
                continue
            try:
                amount = external_amount(flow, m)
                if amount or flow["pre_equity"] is not None and flow["post_equity"] is not None:
                    rate = fx.at(flow["time_ns"], flow["available_at_ns"])
                    pre, post = number(flow["pre_equity"]), number(flow["post_equity"])
                    investment = flow["kind"] in {"FUNDING", "FEE", "INTEREST", "REWARD", "PNL", "BORROW_PRINCIPAL"}
                    before, after, amount_report = number(pre*rate), number(post*rate), number(amount*rate)
                    boundaries.append(ExactBoundary(before, after, amount_report, investment))
                    boundary_flows.append(flow)
                    physical_path.extend(((flow["time_ns"], before), (flow["time_ns"], after)))
                    external = number(external + amount_report)
            except (EvidenceError, OverflowError) as error:
                reasons.append(str(error))
        new_segment = previous is None or point["segment_id"] != previous["segment_id"]
        if new_segment:
            if point["segment_id"] in segment_seen:
                raise EvidenceError("segment identity cannot be reused after discontinuity")
            segment_seen.add(point["segment_id"])
            if previous is not None:
                reasons.append("EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING")
            terminal = False
            units = physical if physical is not None and physical > 0 and not [r for r in reasons if r != "EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING"] else None
            previous_nav, peak = (1., 1.) if units is not None else (None, None)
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
                            _unit_mark(unit_path, flow["time_ns"], value, point["segment_id"], side, flow["flow_id"])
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
        _unit_mark(unit_path, point["time_ns"], nav, point["segment_id"], "ACCOUNT_MARK")
        if physical is not None:
            physical_path.append((point["time_ns"], physical))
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
            available_at_ns=point["available_at_ns"], segment_id=point["segment_id"],
            native_equity=point["equity"] if point["available_at_ns"] <= plan.asof_ns else None,
            native_currency=m["economics"]["native_currency"],
            physical_equity=physical, reporting_currency=plan.reporting_currency,
            risk_numeraire=plan.risk_numeraire, unit_nav=nav, units=units,
            simple_net_return=simple, log_net_return=log, log_reason=log_reason,
            investment_drawdown=dd, external_flow=external if not reasons else None, net_pnl=pnl,
            active_exposure=point["active_exposure"] if point["available_at_ns"] <= plan.asof_ns else None,
            valuation_status=point["status"],
            stage=m["stage"], data_role=role, source_revision=m["key"]["revision"],
            observation_status=m["observation_status"],
            event_refs=point["event_refs"] if point["available_at_ns"] <= plan.asof_ns else [],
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
    return Record.of(dict(schema="quantbt.canonical_return_panel.v1", manifest_id=bundle.manifest.identity,
        evidence_id=bundle.identity, plan_id=plan.identity, rows=rows, invalidity=invalidity,
        status="SUPPORTED_RETURN" if not reasons and valid else "PARTIAL" if valid else "BLOCKED",
        reasons=reasons, qualified_intervals=valid, observed_intervals=max(0, len(rows)-1),
        metrics=_summary(rows, plan, reasons, unit_path, physical_path, coverage_reasons),
        unit_path=unit_path,
        physical_path=[dict(time_ns=t, physical_equity=value) for t,value in physical_path],
        fields_available={"returns": bool(valid), "physical_equity": any(r["physical_equity"] is not None for r in rows),
                          "exposure": "exposure" in tables, "replay": False},
        limits=["Read-only account normalization, not sleeve attribution or executable joint replay.",
                "Investment metrics use unit NAV; physical-funds metrics are separately labelled.",
                "No closed-trade/action metrics are inferred from a return panel."]))
