"""Canonical WFO research views from an explicitly authorized retained report."""

import numpy as np

from .domain_data import category_panel, numeric, series_panel, unavailable
from .domain_types import DomainPanel, DomainSeries, DomainView


def build_research_view(report, *, access, private=False):
    report.authorize(access)
    data = report.to_dict(private=private, detail=True)
    payload, summary, panels = data["payload"], data["summary"], []
    if data["mode"] == "mode4":
        rows = payload["rows"]
        labels = tuple(str(r['fold_id']) for r in rows)
        for metric, title in (("R", "Matched decay reduction R"),
                              ("Q", "Matched forward difference Q"),
                              ("IS_contribution", "Matched IS contribution")):
            series = []
            for policy, role in (("native", "reference"), ("proposed", "comparison"), ("applied", "primary")):
                values = [((r.get("policies", {}).get(policy, {}).get("effect") or {}).get(metric)) for r in rows]
                series.append(DomainSeries(policy, policy, np.arange(len(rows), dtype=np.int64),
                    numeric(values), "raw Sharpe difference", role=role, kind="line", clock="category", labels=labels))
            panels.append(series_panel(metric, title, "raw Sharpe difference", series,
                facts=(("Data role", "Original authorized post-WFO observations; own-metric masks retained"),)))
        panels.append(DomainPanel("scope", "Interpretation", "retained policy scope", facts=(
            ("Decision use", str(payload["decision_use"])),
            ("Account", "Fold metrics are not a continuous-account equity curve"),
            ("Decomposition", "R and Q are original reducer values; positive R does not imply positive Q"))))
    else:
        if private:
            environments, selection = summary.get("environments", []), summary.get("selection") or {}
        else:
            runtime = summary["mode5_report"]["runtime"]
            selection = runtime.get("decision") or {}
            chosen = selection.get("chosen_candidate")
            winner = next((r for r in runtime["trial_ledger"]
                           if chosen is not None and r.get("candidate_id") == chosen), {})
            environments = winner.get("observations", [])
        labels = tuple(str(o.get("environment_id", "UNAVAILABLE")) for o in environments)
        for field, title, unit in (("raw_sharpe", "Selected dictionary across environments", "raw Sharpe"),
                                   ("net_return", "Environment return", "fraction"),
                                   ("max_drawdown", "Environment drawdown", "fraction"),
                                   ("utility", "Environment utility", "decimal_return"),
                                   ("daily_count", "Environment support", "daily observations")):
            values = [o.get(field) for o in environments]
            if field == "utility":
                values = [v.get("value") if isinstance(v, dict) else v for v in values]
            panels.append(category_panel(field, title, labels, values, unit))
        statuses = tuple((str(o.get("environment_id", "UNAVAILABLE")),
                          str((o.get("utility") or {}).get("status", "UNAVAILABLE")))
                         for o in environments if isinstance(o.get("utility"), dict))
        if statuses:
            panels.append(DomainPanel("utility_status", "Retained utility status", "producer status", facts=statuses))
        panels.append(DomainPanel("selection", "Original fixed selection", "retained evidence", facts=tuple(
            (str(k), str(v)) for k, v in selection.items()) or (("Status", "NOT_SUPPLIED"),)))
        panels.append(unavailable("independent_oos", "Independent forward evidence",
            "Full-development calibration and dependent environment attribution do not establish independent OOS"))
    return DomainView("wfo_research", data["mode"], payload["view"], tuple(panels),
        (("result_id", report.identity), ("decision_use", str(payload["decision_use"])),
         ("private_disclosure", str(private))),
        ("Original authorized reducer output; no fit, scoring, RNG or account replay",))
