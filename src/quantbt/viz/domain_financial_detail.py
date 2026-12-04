"""Lossless cold projection of producer diagnostics; no valuation or reduction."""

import json

from .domain_data import unavailable
from .domain_types import DomainPanel


def financial_detail_panels(summary, native):
    groups = (
        ("carry", "Carry and outstanding obligations", (
            "carry_events", "carry_shortfalls", "carry_rejected", "outstanding", "funding_entitlement_policy")),
        ("product", "Product and settlement observations", tuple(
            key for key in summary if key.startswith("product_")) + ("instrument_units",)),
        ("risk", "Retained risk observations", ("risk",)),
        ("orders", "Retained order and liquidity observations", ("orders", "liquidity")),
    )
    panels = []
    for key, title, fields in groups:
        facts = tuple((name, json.dumps(summary[name], sort_keys=True, allow_nan=False))
                      for name in fields if name in summary)
        if facts:
            panels.append(DomainPanel("financial_detail:" + key, title,
                "Producer-declared units / native counts; fields are not summed", facts=facts))
        else:
            panels.append(unavailable("financial_detail:" + key, title,
                "Not requested or omitted by the producer contract"))
    issues = getattr(native, "valuation_issues", None)
    if issues is None:
        panels.append(unavailable("valuation_issues", "Valuation diagnostics", "No retained valuation-issue witness"))
    else:
        panels.append(DomainPanel("valuation_issues", "Valuation diagnostics", "original producer diagnostic",
            facts=(("valuation_issues", json.dumps(list(issues), allow_nan=False)),)))
    return panels
