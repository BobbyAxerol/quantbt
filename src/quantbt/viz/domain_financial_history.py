"""Read-only native history views; no valuation, return or account inference."""
from collections import Counter
import json

import numpy as np

from .domain_data import unavailable
from .domain_types import DomainPanel, DomainSeries

BUCKETS = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")


def _reason(history, sparse=False):
    parts = []
    if not history.complete:
        parts.append("Native capture incomplete; no missing observations reconstructed")
    if sparse:
        parts.append("Sparse retained key; absent snapshots are not filled with zero or connected")
    return "; ".join(parts)


def _counts_panel(history, key, title, unit, times, values, names, sparse):
    reason = _reason(history, sparse)
    status = "PARTIAL" if reason else "AVAILABLE"
    if any(abs(int(value)) > 2**53 for value in values.ravel()):
        facts = (("Display", "Exact native integer table; unsafe float bars are not drawn"),) + tuple(
            (f"UTC ns {int(at)} / retained row {i}", json.dumps(dict(zip(names, map(int,row), strict=True)), sort_keys=True))
            for i,(at,row) in enumerate(zip(times,values,strict=True)))
        return DomainPanel(key,title,unit,status=status,reason=reason,facts=facts)
    series = tuple(DomainSeries(name, name.replace("_", " ").title(), times, values[:,i], unit,
        kind="scatter" if sparse else "step", role="entity", entity=key+":"+name)
        for i,name in enumerate(names))
    return DomainPanel(key,title,unit,series,status=status,reason=reason,
        facts=(("Unit policy", "Native integer counts, not converted money or a PnL attribution"),))


def financial_history_panels(result):
    history = getattr(result, "observation_history", None)
    if history is None:
        return (unavailable("native_history:nav", "Retained native account path",
                            "Observation history was not requested or retained"),)
    validate = getattr(history, "validate_native_schema", None)
    if not callable(validate):
        raise TypeError("validated FinancialObservationHistory required for native history views")
    count = validate()
    if not count:
        return (unavailable("native_history:nav", "Retained native account path", "No retained native observations"),)
    b, panels = history.buffers, []
    times, nav, valid = b["clocks"][:,0], b["nav"], b["valid"]
    numeraire = str(result.metadata.get("reporting_numeraire") or "reporting numeraire (unspecified)")
    reason = _reason(history)
    if not valid.all():
        reason = "; ".join(p for p in (reason, "Invalid native valuations remain unavailable; no imputation") if p)
    if valid.any():
        series = DomainSeries("nav", "Retained account NAV (not TWR)", times, nav, numeraire, valid=valid)
        panels.append(DomainPanel("native_history:nav", "Retained account NAV (not TWR)", numeraire,
            (series,), status="PARTIAL" if reason else "AVAILABLE", reason=reason,
            facts=(("Scope", "One native account owner; not summed independent account curves"),)))
    else:
        panels.append(unavailable("native_history:nav", "Retained account NAV (not TWR)", reason, numeraire))
    issues = Counter(issue for row in history.issues for issue in row)
    panels.append(DomainPanel("native_history:scope", "Native observation scope and clocks", "producer metadata",
        facts=(("Native schema", str(history.schema_version)), ("Capture complete", str(history.complete)),
               ("Observations / valid NAV", f"{count} / {int(valid.sum())}"),
               ("Clock columns", "sampled_at/economic_at/available_at/received_at UTC ns; original order retained"),
               ("Availability", "Sampled native state may precede client receipt; not strategy-available signal data"),
               ("Duplicate time", "Same-time observations retain native commit order; no elapsed-time spacing invented"),
               ("Cumulative flow-count frequencies", json.dumps(dict(Counter(map(int,b["flow_counts"]))),sort_keys=True)),
               ("Declared currency quanta", json.dumps(result.metadata.get("currency_units",()),sort_keys=True)),
               ("Issue counts", json.dumps(dict(issues),sort_keys=True)),
               ("Detail", "All original clocks/identities/kinds/issue rows remain in observation_history; no sampling"),
               ("Return authority", "Native NAV facts only; no new TWR/drawdown or per-leg PnL"))))
    for group,names in (("wallet",BUCKETS), ("position",("native_lots",))):
        keys,offsets = b[group+"_keys"], b[group+"_offsets"]
        samples = np.repeat(np.arange(count),np.diff(offsets))
        values = b["wallet_counts"] if group == "wallet" else b["position_lots"].reshape(-1,1)
        for account,item in dict.fromkeys(tuple(map(int,row)) for row in keys):
            take = np.flatnonzero(np.all(keys == (account,item),axis=1))
            noun = "currency" if group == "wallet" else "instrument"
            unit = f"account[{account}] {noun}[{item}] raw native {'counts' if group == 'wallet' else 'lots'}"
            key = f"native_history:{group}:{account}:{item}"
            panels.append(_counts_panel(history,key,f"Account {account} / {noun} {item} retained inventory",
                unit,times[samples[take]],values[take],names,len(take)!=count))
        if not len(keys):
            panels.append(unavailable("native_history:"+group, "Retained "+group+" inventory",
                "No retained rows; no zero exposure inferred from missing keys"))
    return tuple(panels)
