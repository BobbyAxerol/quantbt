"""Terminal native financial facts; deliberately not an invented NAV/TWR path."""

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation, localcontext

import numpy as np

from .domain_data import category_panel, metadata_of, unavailable
from .domain_types import DomainPanel


BUCKETS = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")


def _currency_quantum(metadata, currency):
    if metadata.get("unit_mapping_status") != "QUALIFIED_EFFECTIVE_ASOF":
        return None
    units = metadata.get("currency_units", ())
    if isinstance(units, Mapping):
        value = units.get(currency, units.get(str(currency)))
        if isinstance(value, Mapping):
            value = value.get("quantum")
    else:
        value = next((row[1] for row in units if len(row) >= 2 and int(row[0]) == currency), None)
    try:
        quantum = Decimal(str(value))
    except InvalidOperation:
        return None
    return quantum if quantum.is_finite() and quantum > 0 else None


def _counts_panel(key, title, labels, counts, unit, quantum=None):
    counts = [int(value) for value in counts]
    with localcontext() as context:
        context.prec = max([28] + [len(str(abs(value))) + len(quantum.as_tuple().digits) + 2
                                  for value in counts if quantum is not None])
        exact = [str(Decimal(value) * quantum) if quantum is not None else str(value) for value in counts]
    facts = tuple(zip(map(str, labels), exact))
    if quantum is None and any(abs(value) > 2**53 for value in counts):
        return DomainPanel(key, title, unit, facts=facts + (("Display", "Exact integers; no lossy float bars"),))
    values = [float(value) for value in exact]
    if not np.isfinite(values).all():
        return DomainPanel(key, title, unit, facts=facts + (("Display", "Exact values exceed float display range"),))
    panel = category_panel(key, title, labels, values, unit)
    return DomainPanel(panel.key, panel.title, panel.unit, panel.series,
                       status=panel.status, reason=panel.reason, facts=facts)


def financial_panels(result):
    metadata = metadata_of(result)
    summary = result.summary()
    native = result.native
    numeraire = str(metadata.get("reporting_numeraire") or "reporting numeraire (unspecified)")
    fields = ("nav", "collateral_adjusted_value", "financial_status", "lifecycle_status", "performance_status")
    facts = tuple((name, "UNAVAILABLE" if summary.get(name) is None else str(summary[name])) for name in fields)
    facts += (("Valuation as-of UTC ns", str(metadata.get("valuation_asof_ns", "UNAVAILABLE"))),)
    panels = [DomainPanel("financial", "Terminal financial snapshot", numeraire, facts=facts),
              unavailable("twr", "Investment return / drawdown", "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL; "
                          "terminal NAV and postings do not supply a NAV history", "fraction")]
    keys = np.asarray(getattr(native, "balance_keys", ())).reshape(-1, 2)
    counts = np.asarray(getattr(native, "balance_counts", ())).reshape(-1, 7)
    for (account, currency), row in zip(keys, counts, strict=True):
        account, currency = int(account), int(currency)
        quantum = _currency_quantum(metadata, currency)
        unit = f"currency[{currency}] units" if quantum is not None else f"currency[{currency}] raw native counts"
        panels.append(_counts_panel(f"balance:{account}:{currency}", f"Account {account} / currency {currency}",
                                    BUCKETS, row, unit, quantum))
    if not len(keys):
        panels.append(unavailable("balances", "Native balances", "No retained balance rows"))
    position_keys = np.asarray(getattr(native, "position_keys", ())).reshape(-1, 2)
    lots = np.asarray(getattr(native, "position_lots", ()))
    definitions = {int(row[0]): row for row in metadata.get("instrument_units", ())}
    side_codes = getattr(native, "position_sides", ())
    sides = ("",) * len(lots) if not len(side_codes) else tuple({1: "long", 2: "short"}[int(code)]
                                                               for code in side_codes)
    for (account, instrument), count, side in zip(position_keys, lots, sides, strict=True):
        account, instrument = int(account), int(instrument)
        definition = definitions.get(instrument)
        quantum = None
        if definition is not None and metadata.get("unit_mapping_status") == "QUALIFIED_EFFECTIVE_ASOF":
            quantum = Decimal(str(definition[2]))
            if not quantum.is_finite() or quantum <= 0:
                raise ValueError("invalid declared instrument quantity quantum")
        unit = f"instrument[{instrument}] quantity" if quantum is not None else f"instrument[{instrument}] raw native lots"
        key = f"position:{account}:{instrument}"
        label = f"Account {account} / instrument {instrument}"
        if side:
            key += f":{side}"
            label += f" / {side}"
        panels.append(_counts_panel(key, label, ("Actual position",), (count,), unit, quantum))
    if not len(position_keys):
        panels.append(unavailable("positions", "Native positions", "No retained position rows"))
    packages = summary.get("packages", {})
    for row in packages.get("packages", ()):
        key = str(row["package_id"])
        names = ("target_units", "actual_matched_units", "known_matched_units", "quantity_complete",
                 "lifecycle_complete", "sweep_complete", "reason", "trace_dropped")
        panels.append(DomainPanel("package:" + key, "Package " + key + " completion", "declared package units",
            facts=tuple((name, str(row[name])) for name in names if name in row)
            + (("Detail status", str(packages.get("detail_status", "UNAVAILABLE"))),)))
    algorithms = summary.get("algorithms", {})
    for index, row in enumerate(algorithms.get("tasks", ())):
        facts = tuple((name, str(row.get(name, "UNAVAILABLE"))) for name in
            ("actual_original_completion", "actor_known_status", "actual_entry_task_status", "reason", "trace_dropped"))
        panels.append(DomainPanel(f"task:{index}", "Parent task completion", str(row["quantity_unit"]),
            facts=facts + tuple((name, str(value)) for name, value in row.get("counts", {}).items())))
    if not packages and not algorithms:
        panels.append(unavailable("completion", "Execution / package completion", "No retained completion witness"))
    from .domain_financial_detail import financial_detail_panels

    panels.extend(financial_detail_panels(summary, native))
    return panels
