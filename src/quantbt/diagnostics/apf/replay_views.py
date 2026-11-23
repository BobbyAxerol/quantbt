"""Render retained joint-comparison facts without recomputing statistics."""
from html import escape


def markdown_joint_replay(data):
    def safe(value):
        return escape(str(value)).replace("|", "\\|").replace("\n", " ").replace("\r", " ")

    lines = ["## Joint Account Path Comparison", "", "Status: " + data["status"],
        "", "Supplied provenance, not independently certified execution. No automatic allocation.",
        "", f"Unique replays: {data['unique_replays']}; inference coordinates: {data['family_size']}.",
        f"Capital: {data['plan']['initial_capital']:g} {safe(data['capital_currency'])}; "
        f"reporting: {safe(data['reporting_currency'])}; risk: {safe(data['risk_numeraire'])}.",
        f"DD inference: {safe(data['drawdown_inference_basis'])}; not intraperiod boundary extrema.",
        "", "| Contrast | Delta Mean/Period | Delta DD | Delta ES | Support/Decision |",
        "| --- | ---: | ---: | ---: | --- |"]
    for row in data["contrasts"]:
        values = ["UNAVAILABLE" if row["deltas"][k] is None else f"{row['deltas'][k]:.6g}"
                  for k in ("mean_return", "max_drawdown", "loss_es")]
        lines.append("| " + " | ".join((safe(row["name"]), *values,
            safe(row["intervals"]["status"] + ": " + row["verdict"]["status"]))) + " |")
    lines += ["", "Deltas are decimal returns, not percent or money."]
    lines += ["- " + safe(row["case"] + ": " + row["reason"]) for row in data["blockers"]]
    lines += ["- " + safe(row) for row in data["limitations"]]
    if "attribution" in data:
        from .attribution_views import markdown_attribution
        lines += ["", markdown_attribution(data["attribution"])]
    return "\n".join(lines)


def public_joint_replay(data):
    result = dict(status=data["status"], unique_replays=data["unique_replays"],
        family_size=data["family_size"], evidence_scope=data["evidence_scope"],
        drawdown_inference_basis=data["drawdown_inference_basis"],
        execution_verified=False, automatic_execution=False,
        contrasts=[dict(deltas=r["deltas"], intervals=r["intervals"], verdict=r["verdict"])
                   for r in data["contrasts"]],
        blockers=[dict(reason=r["reason"]) for r in data["blockers"]])
    if "attribution" in data:
        from .attribution_views import public_attribution
        result["attribution"] = public_attribution(data["attribution"])
    return result
