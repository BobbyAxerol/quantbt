"""Headless projection of the original Research mechanism exposure table."""

import numpy as np

from quantbt.diagnostics.apf.errors import EvidenceError, ResourceLimit
from quantbt.mode5.dossier.records import Record

from .domain_types import DomainPanel, DomainSeries, DomainView


def exposure_view(dossier):
    data = dossier.data
    mechanism = data["sections"]["mechanism"]
    source = mechanism["components"]["REALIZED_EXPOSURE_TIME"]
    title = "Observed active exposure time by regime"
    key = "realized_exposure_time"
    unit = source.get("unit", "nanosecond")
    reference = "/sections/mechanism/components/REALIZED_EXPOSURE_TIME"
    if source["status"] in {"UNAVAILABLE", "BLOCKED"}:
        panel = DomainPanel(key, title, unit, status="UNAVAILABLE",
                            reason=source["reason"] or "The dossier has no eligible exposure observations.")
    else:
        rows = source["states"]
        if not 1 <= len(rows) <= 32 or any(len(row["label"]) > 128 for row in rows):
            raise ResourceLimit("exposure figure supports 1–32 states with at most 128 characters per label")
        values = []
        for row in rows:
            active, covered, missing, total = (row[k] for k in ("active_ns","covered_ns","uncovered_ns","calendar_ns"))
            if (any(type(value) is not int for value in (covered, missing, total))
                    or covered < 0 or missing < 0 or covered + missing != total
                    or (covered and (type(active) is not int or not 0 <= active <= covered))
                    or (not covered and active is not None)):
                raise EvidenceError("retained exposure and coverage are inconsistent")
            if covered and int(float(active)) != active:
                raise ResourceLimit("observed nanoseconds exceed exact figure coordinates")
            values.append(float(active) if covered else np.nan)
        series = DomainSeries(key,title,np.arange(len(rows)),np.asarray(values),unit,kind="bar",clock="category",
                              labels=tuple(row["label"] for row in rows))
        facts = tuple((row["label"], f"{row['covered_ns']}/{row['calendar_ns']} ns observed; "
                       f"{row['uncovered_ns']} ns unobserved") for row in rows)
        partial = source["status"] != "COMPLETE"
        panel = DomainPanel(key,title,unit,(series,),status="PARTIAL" if partial else "AVAILABLE",
                            reason=(source["reason"] or "Some intervals have no exposure observations.") if partial else "",
                            facts=facts)
    return DomainView("regime intelligence","research","observed mechanism",(panel,),
        (("dossier_id",dossier.identity),("mechanism_id",data["section_ids"]["mechanism"]),
         ("table_id",Record.of(source).identity),("table_ref",reference),
         ("axis_id",mechanism["binding"]["axis_id"]),("cutoff_ns",str(mechanism["cutoff_ns"]))),
        ("Active time is reported over observed intervals. Coverage gives observed and unobserved nanoseconds.",))
