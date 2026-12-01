"""Cold chart projection of the two observed Quick state tables."""

import numpy as np

from quantbt.diagnostics.apf.errors import EvidenceError, ResourceLimit
from quantbt.mode5.dossier.records import Record

from .domain_types import DomainPanel, DomainSeries, DomainView


def _state_panel(data, views, *, output, key, metric, title, unit):
    view = views.get(output)
    if view is None:
        return DomainPanel(key, title, unit, status="UNAVAILABLE", reason="Output was not requested.")
    if view["status"] in {"BLOCKED", "UNAVAILABLE"}:
        return DomainPanel(key, title, unit, status="UNAVAILABLE", reason=", ".join(view["reasons"]))
    table = data["analysis"][key]
    reference = f"/analysis/{key}"
    if view["data_ref"] != reference or Record.of(table).identity != view["data_id"]:
        raise EvidenceError("Quick chart values must match the qualified table reference")
    rows = table["states"]
    if len(rows) > 32 or any(len(row["label"]) > 128 for row in rows):
        raise ResourceLimit("Quick chart supports up to 32 states with 128 characters per label")
    series = DomainSeries(key, title, np.arange(len(rows)),
                          np.asarray([row[metric] for row in rows], dtype=np.float64),
                          unit, kind="bar", clock="category",
                          labels=tuple(f"{row['label']} ({row['eligible_periods']}/{row['periods']})" for row in rows))
    partial = view["status"] == "PARTIAL"
    facts = tuple((row["label"], row.get("reason") or row.get("volatility_reason") or "Unavailable")
                  for row in rows if row[metric] is None)
    if partial:
        facts += (("Coverage", ", ".join(view["reasons"])),)
    if not series.valid.any():
        return DomainPanel(key, title, unit, status="UNAVAILABLE", reason="No retained state values.")
    return DomainPanel(key, title, unit, (series,), status="PARTIAL" if partial else "AVAILABLE",
                       reason=", ".join(view["reasons"]) if partial else "", facts=facts)


def quick_view(dossier):
    """Keep original magnitudes, units, evidence and display-only state labels."""
    data = dossier.data
    analysis = data["analysis"]
    qualification = analysis["qualification"]
    axis = qualification["binding"]["axis_id"]
    views = {view["output"]: view for view in data["coverage"]["views"]}
    pnl = analysis["state_net_pnl"]
    panels = (
        _state_panel(data, views, output="STATE_NET_PNL", key="state_net_pnl", metric="net_pnl",
                     title="Observed net PnL by state", unit=pnl["currency"] if pnl is not None else "currency"),
        _state_panel(data, views, output="STATE_PERIOD_RETURNS", key="state_period_returns", metric="mean",
                     title="Mean simple period return by state", unit="fraction per period"),
    )
    metadata = (("dossier_id", dossier.identity), ("analysis_id", data["analysis_id"]),
                ("axis_id", axis), ("data_role", qualification["account_role"]),
                ("asof_ns", str(data["asof_ns"])))
    return DomainView("regime intelligence", "quick", "observed account", panels, metadata,
                      ("Observed support is shown as eligible/total periods. States use opening availability.",))
