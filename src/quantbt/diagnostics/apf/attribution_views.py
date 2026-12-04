"""Render reconciled attribution values without allocating money or execution."""
from html import escape


def _safe(value):
    return escape(str(value)).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def markdown_attribution(data):
    lines = ["## Shared-Account Attribution", "", data["provenance"],
        "", "Net contributions already include fees. Residuals are not netting savings.",
        "", "| Case | Status | Account PnL | Assigned Net PnL | Unallocated Residual | Currency |",
        "| --- | --- | ---: | ---: | ---: | --- |"]
    for row in data["cases"]:
        values = [row.get(key) for key in ("account_pnl", "assigned_net_pnl", "unallocated_residual")]
        lines.append("| " + " | ".join((_safe(row["case"]), row["status"],
            *("UNAVAILABLE" if v is None else _safe(v) for v in values), _safe(row["currency"]))) + " |")
    for row in data["cases"]:
        lines += ["", "### " + _safe(row["case"]), "", "Rule: " + _safe(row["rule_id"])
            + "; role: " + _safe(row["role"]) + "; available at: " + str(row["available_at_ns"]),
            "", "| Sleeve | Capital Source | Net PnL |", "| --- | --- | ---: |"]
        for component in row["components"]:
            lines.append("| " + " | ".join(_safe(component[k]) for k in ("sleeve_id", "capital_source", "net_pnl")) + " |")
        lines += ["", "| Fee | Native Currency | Quantum | Expense Counts | Unallocated Counts | Assigned Sleeve Counts |",
            "| --- | --- | ---: | ---: | ---: | --- |"]
        for fee in row["fees"]:
            assigned = "; ".join(_safe(a["sleeve_id"]) + ": " + str(a["count"]) for a in fee["allocations"]) or "none"
            lines.append("| " + " | ".join((_safe(fee["fee_id"]), _safe(fee["currency"]), _safe(fee["quantum"]),
                str(fee["count"]), str(fee["unallocated_count"]), assigned)) + " |")
        lines += ["", "| Resource | Observation Time | Unit | Account Total | Unallocated |",
            "| --- | ---: | --- | ---: | ---: |"]
        for resource in row["resources"]:
            lines.append("| " + " | ".join(_safe(resource[k]) for k in
                ("resource_id", "time_ns", "unit", "account_total", "unallocated_amount")) + " |")
        lines += ["", "Effects: " + _safe(row["effects"])]
    lines += ["", *("- " + _safe(value) for value in data["limitations"])]
    return "\n".join(lines)


def public_attribution(data):
    cases = []
    for index, row in enumerate(data["cases"]):
        currencies = {}
        fees = []
        for fee in row["fees"]:
            ordinal = currencies.setdefault(fee["currency"], len(currencies))
            fees.append(dict(currency_ordinal=ordinal, quantum=fee["quantum"], count=fee["count"],
                allocated_count=fee["allocated_count"], unallocated_count=fee["unallocated_count"]))
        cases.append(dict(case_ordinal=index, status=row["status"], account_pnl=row["account_pnl"],
            assigned_net_pnl=row["assigned_net_pnl"], unallocated_residual=row["unallocated_residual"],
            components=[dict(sleeve_ordinal=i, net_pnl=c["net_pnl"]) for i, c in enumerate(row["components"])],
            fees=fees, resources=[dict(resource_ordinal=i, account_total=r["account_total"],
                allocated_amount=r["allocated_amount"], unallocated_amount=r["unallocated_amount"])
                for i, r in enumerate(row["resources"])], effects=row["effects"]))
    return dict(schema=data["schema"], status=data["status"], cases=cases, provenance=data["provenance"],
        fee_policy=data["fee_policy"], financial_execution=False, automatic_allocation=False)
