"""Retained WFO selection facts, without scoring or reconstructing accounts."""

from collections.abc import Mapping

from .domain_data import category_panel, metadata_of, unavailable
from .domain_types import DomainPanel


def wfo_panels(result):
    import pandas as pd

    wf = metadata_of(result).get("walk_forward")
    if not isinstance(wf, Mapping):
        return (unavailable("wfo", "Walk-forward selection", "Original WFO metadata not retained"),)
    selection = wf.get("fold_selection_table")
    if not isinstance(selection, pd.DataFrame) or selection.empty:
        return (unavailable("wfo", "Walk-forward selection", "Original fold-selection table not retained"),)
    if "fold_id" not in selection or selection["fold_id"].duplicated().any():
        raise ValueError("unique original fold identities required")
    rows = selection.sort_values("fold_id", kind="stable")
    labels = tuple(f"Fold {v}" for v in rows["fold_id"])
    panels = []
    for column, title in (("candidate_is_metric", "Selected IS metric"),
                          ("candidate_oos_metric", "Realized forward metric"),
                          ("candidate_decay", "Realized IS minus forward decay")):
        panels.append(category_panel(column, title, labels, rows[column],
                      "producer objective units") if column in rows else
                      unavailable(column, title, "Producer metric not retained"))
    facts = tuple((f"Fold {row['fold_id']}",
                   f"trial={row.get('selected_trial_id', 'UNAVAILABLE')}; "
                   f"params={row.get('selected_params', 'UNAVAILABLE')}; "
                   f"selection={row.get('causality_claim', 'UNAVAILABLE')}")
                  for row in rows.to_dict("records"))
    panels.append(DomainPanel("selection", "Original selected parameters", "producer evidence", facts=facts))
    panels.append(unavailable("rq", "Meta R / Q", "Requires an authorized ResearchDecisionReport; "
        "IS/forward metrics alone do not define a matched native/meta contrast"))
    panels.append(unavailable("scope_account", "Scoped account performance", "Use the original continuous "
        "account and an explicit reporting baseline; fold diagnostic accounts are not stitched here"))
    return tuple(panels)
