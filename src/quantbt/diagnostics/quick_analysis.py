"""Descriptive RI Quick reductions over an authorized APF return panel."""

from collections import defaultdict
from itertools import groupby
from math import fsum, isfinite, ulp
from statistics import mean, median, pstdev, quantiles

from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from quantbt.mode5.dossier.records import Record

from .apf.errors import EvidenceConflict, ResourceLimit
from .quick_growth import selected_interval_growth
from .quick_preflight import qualify_quick_snapshot
from .regime_conditional_risk import conditional_account_risk


def _coverage(eligible, periods):
    return dict(periods=periods, eligible_periods=eligible,
                missing_periods=periods - eligible,
                status="COMPLETE" if eligible == periods else "OBSERVED_ONLY" if eligible else "UNAVAILABLE")


def _money(rows):
    values = [row["net_pnl"] for row in rows if row["net_pnl"] is not None]
    coverage = _coverage(len(values), len(rows))
    try:
        amount = fsum(values) if values else None
    except OverflowError:
        return dict(**(coverage | {"status": "UNAVAILABLE"}), net_pnl=None, reason="NUMERIC_OVERFLOW")
    return dict(**coverage, net_pnl=amount,
                reason="NO_OBSERVED_NET_PNL" if not values else None)


def _pnl_by_state(groups, rows, currency):
    states = [dict(label=label, **_money(group)) for label, group in sorted(groups.items())]
    account = _money(rows)
    amounts = [state["net_pnl"] for state in states if state["net_pnl"] is not None]
    expected = account["net_pnl"]
    attributed, residual, tolerance = None, None, None
    status = "UNAVAILABLE"
    if expected is not None and all(state["reason"] != "NUMERIC_OVERFLOW" for state in states):
        try:
            total = fsum(amounts)
            difference = expected - total
            if isfinite(difference):
                attributed, residual = total, difference
                tolerance = fsum(ulp(value) for value in (expected, total, *amounts))
                status = "RECONCILED" if abs(residual) <= tolerance else "OUTSIDE_ROUNDING_TOLERANCE"
        except OverflowError:
            status = "UNAVAILABLE"
    return dict(currency=currency, account=account, states=states,
                reconciliation=dict(status=status, attributed_net_pnl=attributed,
                                    residual=residual, rounding_tolerance=tolerance))


def _state_returns(groups, *, include_distribution=False):
    states = []
    for label, rows in sorted(groups.items()):
        returns = [row["simple_net_return"] for row in rows if row["simple_net_return"] is not None]
        coverage = _coverage(len(returns), len(rows))
        average = mean(returns) if returns else None
        volatility, reason = None, None
        if returns:
            try:
                volatility = pstdev(returns)
            except OverflowError:
                reason = "NUMERIC_OVERFLOW"
        else:
            reason = "NO_OBSERVED_SIMPLE_RETURN"
        row = dict(label=label, **coverage, mean=average, volatility=volatility, volatility_reason=reason,
                   log_eligible_periods=sum(row["log_net_return"] is not None for row in rows))
        if include_distribution:
            if len(returns) >= 2:
                p25, center, p75 = quantiles(returns, method="inclusive")
            elif returns:
                p25 = center = p75 = median(returns)
            else:
                p25 = center = p75 = None
            overflow = any(value is not None and not isfinite(value) for value in (p25, center, p75))
            row.update(p25=None if overflow else p25, median=None if overflow else center,
                       p75=None if overflow else p75,
                       distribution_reason="NUMERIC_OVERFLOW" if overflow else None)
        states.append(row)
    return dict(basis="CANONICAL_SIMPLE_NET_RETURN", variance_ddof=0, frequency="PER_PERIOD", states=states)


def _episode_labels(periods, marks):
    for period, opening, closing in zip(periods, marks, marks[1:]):
        if period["label"] == "UNKNOWN":
            yield None, "UNKNOWN_STATE"
        elif (opening["unit_nav"] is None or opening["unit_nav"] <= 0
              or closing["unit_nav"] is None or closing["simple_net_return"] is None):
            yield None, "INVALID_UNIT_PATH"
        else:
            yield period["label"], None


def _episodes(periods, marks, *, unit_path=None):
    tags = list(_episode_labels(periods, marks))
    episodes = []
    indices = ({(row["segment_id"], row["time_ns"]): index
                for index, row in enumerate(unit_path) if row["origin"] == "ACCOUNT_MARK"}
               if unit_path is not None else {})
    start = 0
    for label, group in groupby(tags, key=lambda tag: tag[0]):
        stop = start + sum(1 for _ in group)
        if label is not None:
            path = marks[start:stop + 1]
            times = [row["period_end_ns"] for row in path]
            nav = [row["unit_nav"] for row in path]
            left = "ACCOUNT_START" if start == 0 else tags[start - 1][1] or "STATE_CHANGE"
            right = "ACCOUNT_TERMINATED" if nav[-1] <= 0 else (
                "HORIZON_END" if stop == len(tags) else tags[stop][1] or "STATE_CHANGE")
            total_return = nav[-1] / nav[0] - 1
            segment = path[0]["segment_id"]
            if unit_path is None:
                local_depth = scan_ordered_mark_depth(times, nav)
                global_depth = max(row["investment_drawdown"] for row in path)
            else:
                lo, hi = indices[segment, times[0]], indices[segment, times[-1]]
                canonical = unit_path[lo:hi + 1]
                local_depth = scan_ordered_mark_depth([row["time_ns"] for row in canonical],
                                                      [row["unit_nav"] for row in canonical])
                global_depth = max(row["investment_drawdown"] for row in canonical)
                if left == "INVALID_UNIT_PATH" and start > 0 and marks[start - 1]["segment_id"] != segment:
                    left = "CAPITAL_SEGMENT_START"
            episode = dict(
                label=label, start_ns=times[0], end_ns=times[-1], periods=stop - start,
                opening_unit_nav=nav[0], closing_unit_nav=nav[-1],
                net_pnl=_money(path[1:]),
                simple_return=total_return if isfinite(total_return) else None,
                return_reason=None if isfinite(total_return) else "NUMERIC_OVERFLOW",
                local_max_drawdown=local_depth,
                opening_global_drawdown=path[0]["investment_drawdown"],
                worst_global_drawdown=global_depth,
                left_boundary=left, right_boundary=right,
                left_censored=left != "STATE_CHANGE", right_censored=right != "STATE_CHANGE",
            )
            if unit_path is not None:
                episode.update(capital_segment_id=segment, canonical_unit_marks=len(canonical))
            episodes.append(episode)
        start = stop
    return dict(**_coverage(sum(row["periods"] for row in episodes), len(periods)),
                unknown_periods=sum(period["label"] == "UNKNOWN" for period in periods), episodes=episodes)


def _same_panel(panel, binding):
    periods, marks = binding["periods"], panel["rows"]
    if (panel["schema"] != "quantbt.canonical_return_panel.v1"
            or any(panel[field] != binding[field] for field in ("manifest_id", "evidence_id", "plan_id"))
            or not periods or len(marks) != len(periods) + 1
            or marks[0]["period_end_ns"] != periods[0]["start_ns"]
            or list(dict.fromkeys(row["segment_id"] for row in marks))
               != binding.get("capital_segments", [binding["capital_segment_id"]])
            or any((period["start_ns"], period["end_ns"]) != (row["period_start_ns"], row["period_end_ns"])
                   for period, row in zip(periods, marks[1:]))):
        raise EvidenceConflict("canonical panel differs from the authorized Quick account and periods")


def _occupancy(periods):
    groups = defaultdict(list)
    for row in periods:
        groups[row["label"]].append(row["end_ns"] - row["start_ns"])
    return dict(basis="QUALIFIED_ACCOUNT_OPENING_GRID", duration_unit="nanoseconds", periods=len(periods),
                states=[dict(label=label, periods=len(lengths), duration_ns=sum(lengths))
                        for label,lengths in sorted(groups.items())])


def _seal_result(result, service, opted):
    record = Record.of(result)
    if opted and len(record.payload.encode()) > service.budget.max_total_bytes:
        if "selected_interval_growth" in result:
            raise ResourceLimit("Quick selected-interval growth report exceeds evidence byte budget")
        raise ResourceLimit("Quick flow and FX report exceeds evidence byte budget")
    return record


def analyze_quick(service, **request):
    admitted, bundle = qualify_quick_snapshot(service, **request)
    qualification = admitted.data
    requested = {row["output"] for row in qualification["outputs"] if row["status"] == "compute_from_existing"}
    result = dict(schema="quantbt.ri.quick_analysis.v1", qualification=qualification,
                  canonical=None, state_net_pnl=None, state_period_returns=None, episodes=None)
    opted = request.get("economics_profile") is not None
    risk = "CONDITIONAL_RISK" in request["outputs"]
    growth = "SELECTED_INTERVAL_GROWTH" in request["outputs"]
    if risk:
        result["conditional_risk"] = None
    if growth:
        result["selected_interval_growth"] = None
    if opted:
        result["occupancy"] = _occupancy(qualification["binding"]["periods"]) if "OCCUPANCY" in requested else None
    if not requested.intersection(("STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES", "CONDITIONAL_RISK",
                                   "SELECTED_INTERVAL_GROWTH")):
        return _seal_result(result, service, opted or risk or growth)

    canonical = service._panel(bundle, request["plan"])
    panel, binding = canonical.data, qualification["binding"]
    _same_panel(panel, binding)
    periods, marks = binding["periods"], panel["rows"]
    rows = marks[1:]
    result["canonical"] = dict(panel_id=canonical.identity, status=panel["status"],
                               invalidity=panel["invalidity"],
                               closing_physical_equity=marks[-1]["physical_equity"],
                               investment_max_drawdown=panel["metrics"]["investment_max_drawdown"])
    if opted:
        fields = ("period_start_ns","period_end_ns","segment_id","native_equity","physical_equity","unit_nav",
                  "external_flow","net_pnl","simple_net_return","log_net_return","log_reason","normalization","reasons")
        result["canonical"].update(periods=[{field: row[field] for field in fields} for row in rows],
                                   reasons=panel["reasons"], drawdown_reporting=panel["drawdown_reporting"],
                                   reporting_currency=request["plan"].reporting_currency)
    if requested.intersection(("STATE_NET_PNL", "STATE_PERIOD_RETURNS")):
        groups = defaultdict(list)
        for period, row in zip(periods, rows, strict=True):
            groups[period["label"]].append(row)
        if "STATE_NET_PNL" in requested:
            result["state_net_pnl"] = _pnl_by_state(groups, rows, request["plan"].reporting_currency)
        if "STATE_PERIOD_RETURNS" in requested:
            result["state_period_returns"] = _state_returns(groups, include_distribution=opted)
    if "EPISODES" in requested:
        result["episodes"] = _episodes(periods, marks, unit_path=panel["unit_path"] if opted else None)
    if "CONDITIONAL_RISK" in requested:
        plan = request["plan"]
        result["conditional_risk"] = conditional_account_risk(
            periods, panel, panel_id=canonical.identity, currency=plan.reporting_currency,
            frequency_ns=plan.frequency_ns, recipe=request["conditional_plan"])
    if "SELECTED_INTERVAL_GROWTH" in requested:
        result["selected_interval_growth"] = selected_interval_growth(periods, marks)
    return _seal_result(result, service, opted or risk or growth)
