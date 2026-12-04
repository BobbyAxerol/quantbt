"""Render-ready APF projections of canonical paths, support and research fields."""

import numpy as np

from .domain_data import category_panel, numeric, series_panel, unavailable
from .domain_types import DomainPanel, DomainSeries


def _path(key, label, rows, field, unit, *, role="primary", breaks=(), segment=False):
    times, values, pending = [], [], sorted(set(breaks))
    cursor, previous_segment = 0, None
    for row in rows:
        timestamp = int(row["time_ns"])
        while cursor < len(pending) and pending[cursor] <= timestamp:
            times.append(pending[cursor])
            values.append(None)
            cursor += 1
        if segment and previous_segment is not None and row.get("segment_id") != previous_segment:
            times.append(timestamp)
            values.append(None)
        times.append(timestamp)
        values.append(row.get(field))
        previous_segment = row.get("segment_id")
    while cursor < len(pending):
        times.append(pending[cursor])
        values.append(None)
        cursor += 1
    return DomainSeries(key, label, np.asarray(times, dtype=np.int64), numeric(values), unit, role=role)


def apf_panels(data):
    panels = []
    for index, entry in enumerate(data.get("series", ())):
        manifest, panel = entry["manifest"], entry["panel"]
        key = str(index)
        run = str(manifest.get("key", {}).get("run_id", "run"))
        breaks = [row["time_ns"] for row in panel.get("invalidity", ()) if row.get("reasons")]
        facts = (("Return status", str(panel.get("status", "UNAVAILABLE"))),
                 ("Stage", str(manifest.get("stage", "UNAVAILABLE"))),
                 ("Data role", str(manifest.get("evidence_role", "UNAVAILABLE"))),
                 ("Source revision", str(manifest.get("key", {}).get("revision", "UNAVAILABLE"))))
        paths = (("unit", "Unit NAV", "unit_path", "unit_nav", "unit NAV", "primary"),
                 ("dd", "Investment drawdown", "unit_path", "investment_drawdown", "fraction", "loss"),
                 ("physical", "Physical funds (not TWR)", "physical_path", "physical_equity",
                  str(data.get("plan", {}).get("reporting_currency", "reporting currency (unspecified)")), "comparison"))
        for suffix, title, source, field, unit, role in paths:
            series = _path(key + ":" + suffix, run, panel.get(source, ()), field, unit,
                           role=role, breaks=breaks, segment=source == "unit_path")
            panels.append(series_panel(key + ":" + suffix, run + " | " + title, unit, (series,), facts=facts))
    joint = data.get("joint_replay")
    if joint is not None:
        panels.append(DomainPanel("joint:scope", "Joint replay comparison scope", "status",
            facts=(("Status", joint["status"]), ("Evidence", joint["evidence_scope"]),
                   ("Unique replays", str(joint["unique_replays"])),
                   ("Execution independently verified", "False"))))
        for key in ("mean_return", "max_drawdown", "loss_es"):
            panels.append(category_panel("joint:" + key, "Joint paths | Delta " + key,
                [r["name"] for r in joint["contrasts"]],
                [r["deltas"][key] for r in joint["contrasts"]], "decimal return"))
    analysis = data.get("analysis")
    if analysis is None:
        panels.append(unavailable("research", "APF research", "No retained APF research recipe/result"))
        return panels
    support = analysis.get("support", {})
    panels.append(DomainPanel("support", "APF evidence support", "declared support counts",
        facts=tuple((str(k), str(v)) for k, v in support.items()) or (("Status", "UNAVAILABLE"),)))
    for field, unit in (("pearson_simple", "correlation"), ("mutual_information", "nats (unsigned)")):
        pairs = [p for p in analysis.get("dependence", ()) if "unconditional" in p.get("diagnostics", {})]
        values = [p["diagnostics"]["unconditional"][field].get("value") for p in pairs]
        labels = [p["reference"]["run_id"] for p in pairs]
        panels.append(category_panel(field, "Retained " + field.replace("_", " "), labels, values, unit))
    for index, cell in enumerate(analysis.get("contribution", {}).get("surface", ())):
        for field, unit, role in (("unit_nav", "unit NAV", "primary"), ("drawdown", "fraction", "loss")):
            series = tuple(_path(name, name, cell[name].get("path", ()), field, unit,
                                 role="reference" if name == "p0" else "comparison" if name == "pcash" else role)
                           for name in ("p0", "pcash", "pnew") if name in cell)
            panels.append(series_panel(f"allocation:{index}:{field}",
                f"Allocation {cell['size']} | {field}", unit, series,
                facts=(("Scope", "Analytical return screen, not shared-account replay"),)))
    bridge = analysis.get("execution_bridge", {})
    panels.append(DomainPanel("bridge", "Replay evidence scope", "status",
        facts=(("Status", str(bridge.get("status", "NOT_SUPPLIED"))),
               ("Scope", "Recorded fills, intent execution and policy rerun are separate claims"))))
    return panels
