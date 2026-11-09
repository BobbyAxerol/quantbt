"""Pilot behavior gates are distinct from correct inactive-account arithmetic."""


def require_behavior(oracle, family, scenario):
    required = {("index_basket", "base"): 6, ("index_basket", "adverse"): 4,
                ("triangular", "base"): 21, ("triangular", "adverse"): 14}
    count = required[family, scenario]
    if oracle["original_fills"] < count:
        raise ValueError("registered positive/partial pilot branches not exercised; accounting alone is not pilot acceptance")
    values = oracle["terminal_currency_counts"]
    if scenario == "adverse" and not any(value > 0 for name, value in values.items() if name != "USDT"):
        raise ValueError("adverse pilot did not retain its prescribed inventory")
    for row in oracle["resource_checks"]:
        missing = family == "index_basket" and scenario == "adverse" and row["currency"] == "SOL"
        if not missing and row["actual_predecessor_net_count"] <= 0:
            raise ValueError("actual-output resource branch not exercised")
        if scenario == "base" and row["actual_consumer_debit_count"] <= 0:
            raise ValueError("actual resource-funded exit/conversion branch not exercised")


def report_text(order):
    """Preserve audit strings separately from the existing numeric packet schema."""
    reasons = order.report_reasons
    if not order.reports_available or reasons is None or len(reasons) != order.report_count:
        raise ValueError("complete original report reason strings required")
    if any(value is not None and type(value) is not str for value in reasons):
        raise TypeError("report reasons must be native strings or null")
    return dict(schema="quantbt.q121164.spot_report_text.v1", report_reasons=list(reasons))
