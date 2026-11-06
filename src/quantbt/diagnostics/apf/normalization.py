"""One cold APF adapter into the versioned shared reporting unitization service."""
from math import isfinite

from quantbt.metrics.reporting.flow_units import (
    FlowAwareReportingContractV1, exact_interval, reduce_unit_path,
)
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


def _summary(rows, plan, reasons):
    unavailable = _metric(None, "COMPLETE_CONTIGUOUS_UNIT_PATH_REQUIRED")
    metrics = dict(total_return=unavailable, cagr=unavailable, investment_max_drawdown=unavailable)
    if rows and not reasons and len(rows) >= 2 and len({r["segment_id"] for r in rows}) == 1:
        nav = [r["unit_nav"] for r in rows]
        if all(v is not None for v in nav) and nav[0] > 0:
            reduced = reduce_unit_path([r["period_end_ns"] for r in rows], nav,
                FlowAwareReportingContractV1(plan.reporting_currency, plan.risk_numeraire, plan.year_days))
            for target, source in (("total_return", "account.total_return"), ("cagr", "account.cagr_elapsed"),
                                   ("investment_max_drawdown", "drawdown.max_depth")):
                m = reduced[source]
                metrics[target] = _metric(m["value"], m["reason"])
    physical = [r["physical_equity"] for r in rows]
    if physical and all(x is not None for x in physical) and physical[0] > 0:
        peak, maximum = physical[0], 0.
        for value in physical:
            peak = max(peak, value)
            maximum = max(maximum, 1-value/peak)
        metrics["physical_funds_max_drawdown"] = _metric(maximum)
        metrics["physical_funds_growth"] = _metric(physical[-1]/physical[0]-1)
    else:
        metrics["physical_funds_max_drawdown"] = _metric(None, "FULL_VALUED_PHYSICAL_PATH_REQUIRED")
        metrics["physical_funds_growth"] = _metric(None, "POSITIVE_OPENING_PHYSICAL_NAV_REQUIRED")
    metrics["closed_trade_profit_factor"] = _metric(None, "AUTHORITATIVE_CLOSED_TRADE_LEDGER_REQUIRED")
    metrics["closed_action_win_rate"] = _metric(None, "AUTHORITATIVE_ACTION_ATTRIBUTION_REQUIRED")
    return metrics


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
    if m["scope"]["kind"] == "SLEEVE" and m["scope"]["attribution"] != "RECONCILED_SLEEVE":
        global_reasons.append("ATTRIBUTION_UNAVAILABLE")
    fx = FXView(tables.get("fx", []), m, plan)
    rows, invalidity = [], []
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
        else:
            try:
                physical = point["equity"] * fx.at(point["time_ns"], point["available_at_ns"])
                number(physical)
            except (EvidenceError, OverflowError):
                reasons.append("FX_MISSING_OR_STALE")
                physical = None
        boundaries, external = [], 0.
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
                if amount:
                    rate = fx.at(flow["time_ns"], flow["available_at_ns"])
                    pre, post = number(flow["pre_equity"]), number(flow["post_equity"])
                    boundaries.append((pre*rate, post*rate, amount*rate))
                    external += amount*rate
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
                    units, nav, simple, log, log_reason = (result.units, result.unit_nav,
                        result.simple_return, result.log_return, result.log_reason)
                    if rows[-1]["physical_equity"] is not None:
                        pnl = physical - rows[-1]["physical_equity"] - external
                    if nav <= 0:
                        terminal = True
                    previous_nav = nav
                except ValueError as error:
                    interval_reasons.append(str(error))
            if interval_reasons:
                units, previous_nav = None, None
        if new_segment and physical is not None and physical <= 0:
            interval_reasons.append("NONPOSITIVE_OPENING_CAPITAL")
            nav = None
            terminal = True
        dd = None
        if nav is not None:
            peak = max(peak or nav, nav)
            dd = 1-nav/peak
        reasons = sorted(set(reasons + interval_reasons))
        role = m["evidence_role"]
        if m.get("data_role_intervals"):
            role = next(i["role"] for i in m["data_role_intervals"] if
                i["start_ns"] < point["time_ns"] <= i["end_ns"] or point["time_ns"] == m["clock"]["start_ns"] == i["start_ns"])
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
        metrics=_summary(rows, plan, reasons),
        fields_available={"returns": bool(valid), "physical_equity": any(r["physical_equity"] is not None for r in rows),
                          "exposure": "exposure" in tables, "replay": False},
        limits=["Read-only account normalization, not sleeve attribution or executable joint replay.",
                "Investment metrics use unit NAV; physical-funds metrics are separately labelled.",
                "No closed-trade/action metrics are inferred from a return panel."]))
