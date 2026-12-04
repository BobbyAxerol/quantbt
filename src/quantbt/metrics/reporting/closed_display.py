"""Text-only display of already reduced, recorded closed-position outcomes."""

from collections.abc import Mapping
import math


_ROWS = (
    ("closed_count", "Closed Count"),
    ("win_count", "Net Win Count"),
    ("win_rate", "Net Win Rate"),
    ("net_pnl", "Net PnL"),
    ("profit_factor", "Net Profit Factor"),
    ("expected_payoff", "Expected Payoff"),
)


def legacy_population_labels_for_display(report):
    if report.get("metric_population"):
        return report
    labels = {
        "profit_factor": "Period Profit Factor", "long_hitrate_pct": "Long State Hit Rate",
        "short_hitrate_pct": "Short State Hit Rate", "num_trades": "Position State Count",
        "avg_win_pct": "Mean Positive Period Return", "avg_loss_pct": "Mean Negative Period Return",
        "period_expected_return_pct": "Mean Period Return", "max_dd_duration_days": "Max Underwater Daily Closes",
    }
    return dict(report, metric_population={key: {"label": value} for key, value in labels.items()})


def _metric_text(metric, name):
    if metric is None:
        return "N/A [unavailable: metric not provided]"
    status = metric.get("status", "unavailable")
    count = metric.get("sample_count")
    support = f"n={count}" if count is not None else "n=N/A"
    reason = metric.get("reason")
    if status != "valid":
        value = "No Loss" if status == "no_loss" else "N/A"
        return f"{value} [{status}; {support}: {reason or 'metric not available'}]"
    value = metric.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return f"N/A [invalid; {support}: non-finite or missing metric value]"
    unit = metric.get("unit")
    if name == "win_rate" and unit in {"ratio", "fraction"}:
        text = f"{value * 100:.2f}%"
    elif unit == "count":
        text = f"{value:,.0f}"
    elif unit == "ratio":
        text = f"{value:,.3f}"
    elif isinstance(unit, str) and unit:
        text = f"{value:,.4f} {unit}"
    else:
        return f"N/A [invalid; {support}: metric unit missing]"
    return f"{text} [{status}; {support}]"


def format_closed_actions_section(group: Mapping) -> str:
    """Display the separately supplied native action population and support."""
    status = group.get("status", "unavailable")
    available = status in {"available", "valid"}
    metrics = {row.get("metric_id"): row for row in group.get("metrics", ()) if isinstance(row, Mapping)}
    rows = [("Support", "Available" if available else f"N/A [{status}: {group.get('reason') or 'action authority unavailable'}]")]
    rows.extend((label, _metric_text(metrics.get("reporting.closed_action." + name), name) if available else "N/A")
                for name, label in _ROWS)
    width = max(len(label) for label, _ in rows)
    return "\n".join(["  Closed Campaign Actions (Net)", *(
        f"    {label:<{width}}  {value}" for label, value in rows)])


def format_closed_outcomes_section(group: Mapping | None) -> str:
    """Use only serialized metric facts; never obtain or reduce an outcome ledger."""
    if group is None:
        status, reason = "unavailable", "executed-outcome metrics not provided"
    elif not isinstance(group, Mapping):
        status, reason = "invalid", "closed-outcome group must be a metadata mapping"
    else:
        status = group.get("status", "unavailable")
        reason = group.get("reason")
    available = status in {"available", "valid"}
    metrics = {}
    if available:
        for metric in group.get("metrics", ()):
            if isinstance(metric, Mapping):
                metrics[metric.get("metric_id")] = metric
    support = "Available" if available else f"N/A [{status}: {reason or 'executed outcomes unavailable'}]"
    rows = [("Support", support)]
    for name, label in _ROWS:
        metric = metrics.get("reporting.closed_trade." + name)
        rows.append((label, _metric_text(metric, name) if available else "N/A"))
    width = max(len(label) for label, _ in rows)
    lines = ["  Closed Position Episodes (Net)"]
    lines.extend(f"    {label:<{width}}  {value}" for label, value in rows)
    provenance = group.get("provenance") if available else None
    account = provenance.get("executed_account_reconciliation") if isinstance(provenance, Mapping) else None
    if isinstance(account, Mapping):
        lines.append("  Executed Account Reconciliation")
        for key, label in (("initial_equity", "Opening Equity"),
                ("all_episode_realized_net", "All-Episode Realized Net"),
                ("terminal_unrealized", "Open Unrealized PnL"),
                ("non_trading_account_adjustment", "Account Adjustment (Non-Trading)"),
                ("terminal_equity", "Terminal Equity"), ("reconciliation_error", "Reconciliation Error")):
            value, currency = account.get(key), group.get("currency")
            text = (f"{value:,.4f} {currency}" if not isinstance(value, bool)
                and isinstance(value, (int, float)) and math.isfinite(value)
                and isinstance(currency, str) and currency else "N/A [invalid account observation]")
            lines.append(f"    {label:<32}  {text}")
    actions = group.get("closed_action") if isinstance(group, Mapping) else None
    if isinstance(actions, Mapping) and actions.get("status") in {"available", "valid", "invalid"}:
        lines.append(format_closed_actions_section(actions))
    return "\n".join(lines)
