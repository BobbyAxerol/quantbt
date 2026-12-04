"""Risk-qualification disclosure from canonical fields; no financial work."""


def public_risk(record):
    return dict(schema=record["schema"], counts=record["counts"],
        requested_intervals=sum(r["requested_intervals"] for r in record["runs"]),
        supported_intervals=sum(r["supported_intervals"] for r in record["runs"]),
        reasons=sorted(set(record["reasons"]) | {reason for run in record["runs"] for row in run["observations"] for reason in row["reasons"]}),
        scope="DECLARED_PRE_PERIOD_GROSS_BASIS_NOT_EQUIVALENT_RISK")


def markdown_risk(record):
    lines = ["## Risk-Sizing Qualification", "",
        "Declared gross notional / pre-period capital; not configured margin leverage or a certificate of equal risk.", "",
        "| Run | Supported / Requested Intervals | Gross / Capital Range |",
        "| --- | --- | --- |"]
    from html import escape
    for run in record["runs"]:
        name = escape(run["run_key"]["run_id"]).replace("|", "\\|").replace("\n", " ").replace("\r", " ")
        span = "UNAVAILABLE" if run["ratio_min"] is None else f"{run['ratio_min']:.6g} to {run['ratio_max']:.6g}"
        lines.append(f"| {name} | {run['supported_intervals']} / {run['requested_intervals']} | {span} |")
    lines += ["", "Pair qualifications: " + ", ".join(f"{key}={value}" for key, value in record["counts"].items()) + "."]
    reasons = public_risk(record)["reasons"]
    if reasons:
        lines += ["", "Qualification reasons: " + ", ".join(reasons) + "."]
    lines += ["", *["- " + value for value in record["limitations"]]]
    return "\n".join(lines)
