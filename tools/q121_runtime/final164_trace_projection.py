"""Actual captured-output projection only; no expected values or row sorting."""
from collections.abc import Mapping

from .final164_trace_schema import RISK_FIELDS


def _get(obj, key):
    return obj[key] if isinstance(obj, Mapping) else getattr(obj, key)


def project_u07(result):
    """Lossless field projection, not expected-value generation; never sort rows."""
    from types import SimpleNamespace
    from .pilot164.oracle import _rows, _schema, _LAYOUTS

    n = _get(result, "native")
    order = _get(n, "order_execution")
    # The decoder produces namespaces; allow independent mapping fixtures too.
    ns = lambda obj: SimpleNamespace(**obj) if isinstance(obj, Mapping) else obj
    n, order = ns(n), ns(order)
    layouts = dict(_LAYOUTS)
    for name in ("report_ids", "report_keys", "report_quantities", "report_codes", "report_sides"):
        layouts[name + "_valid"] = ("bool", layouts[name][1])
    layouts["report_fill_price_valid"] = ("bool", ("fill_price_ticks",))
    arrays = _schema(order, layouts)
    stream = dict(reports=[], postings=[], positions=[], fees=[], checkpoints=[], terminal=[])
    fee_rows = list(zip(arrays["report_fee_report_ids"], arrays["report_fee_currencies"],
                        arrays["report_fee_counts"], strict=True))
    for rid, currency, count in fee_rows:
        stream["fees"].append(dict(report_id=rid[0], currency=currency[0], count=count[0],
                                   raw_ids=dict(report_id=rid[0])))
    reasons = _get(order, "report_reasons")
    for i, ids in enumerate(arrays["report_ids"]):
        row = dict(raw_ids=dict(zip(layouts["report_ids"][1], ids, strict=True)))
        for name in ("report_times", "report_ids", "report_keys", "report_quantities", "report_codes", "report_sides"):
            row.update(zip(layouts[name][1], arrays[name][i], strict=True))
            if name + "_valid" in layouts:
                row.update((key + ".valid", value) for key, value in
                           zip(layouts[name][1], arrays[name + "_valid"][i], strict=True))
        joined = [(rid[0], c[0], v[0]) for rid, c, v in fee_rows if rid[0] == ids[0]]
        row.update(fill_delta_lots=arrays["report_fill_delta_lots"][i][0],
            fill_price_ticks=arrays["report_fill_price_ticks"][i][0], reason=reasons[i],
            fee_report_ids=tuple(r[0] for r in joined), fee_currencies=tuple(r[1] for r in joined),
            fee_counts=tuple(r[2] for r in joined))
        row["fill_price_ticks.valid"] = arrays["report_fill_price_valid"][i][0]
        stream["reports"].append(row)
    operations = {}
    for meta, pair in zip(_rows(n, "posting_metadata", 7), _rows(n, "posting_counts", 2), strict=True):
        op, source, economic, available, account, currency, bucket = meta
        index = operations.setdefault(op, len(operations))
        stream["postings"].append(dict(operation_index=index, source_matches_operation=source == op,
            economic_at=economic, available_at=available, account=account, currency=currency,
            bucket=bucket, before_count=pair[0], after_count=pair[1],
            raw_ids=dict(operation_id=op, source_event_id=source)))
    for meta, lots, basis in zip(_rows(n, "position_posting_keys", 6),
            _rows(n, "position_posting_lots", 2), _rows(n, "position_posting_basis", 2, "float64"), strict=True):
        op, source, economic, available, account, instrument = meta
        stream["positions"].append(dict(operation_index=operations.get(op, -1),
            source_matches_operation=source == op, economic_at=economic, available_at=available,
            account=account, instrument=instrument, before_lots=lots[0], after_lots=lots[1],
            before_basis=basis[0], after_basis=basis[1], raw_ids=dict(operation_id=op, source_event_id=source)))
    history = _get(result, "observation_history")
    b = ns(_get(history, "buffers"))
    h = _get(history, "header")
    clocks = _rows(b, "clocks", 4)
    kinds = _rows(b, "kinds", 1, "uint8")
    ids = _rows(b, "identities", 3, "uint64")
    history_fields = {
        "wallet": (("wallet_keys", 2, "uint32"), ("wallet_counts", 7, "int64")),
        "position": (("position_keys", 2, "uint32"), ("position_lots", 1, "int64"),
            ("position_basis", 1, "float64"), ("position_value", 1, "float64"), ("position_valid", 1, "bool")),
        "account": (("account_ids", 1, "uint32"), ("account_nav", 1, "float64"), ("account_valid", 1, "bool")),
        "price": (("price_keys", 2, "uint32"), ("price_clocks", 3, "int64"),
            ("price_values", 1, "float64"), ("price_revisions", 1, "uint64")),
    }
    offsets = {name: _rows(b, name + "_offsets") for name in history_fields}
    cells = {name: _rows(b, name, width, dtype) for specs in history_fields.values() for name, width, dtype in specs}
    for i, (clock, kind, identity) in enumerate(zip(clocks, kinds, ids, strict=True)):
        if kind[0] == 1:
            continue  # Every event snapshot is still checked by the unchanged oracle.
        row = dict(zip(("sampled_at", "economic_at", "available_at", "received_at"), clock, strict=True))
        row.update(kind=kind[0], identity=identity, raw_ids=dict(event_id=identity[0], source_id=identity[1]),
            valid=_rows(b, "valid", 1, "bool")[i][0], issues=tuple(h["issues"][i]),
            flow_counts=_rows(b, "flow_counts", 1, "uint64")[i][0], nav=_rows(b, "nav", 1, "float64")[i][0])
        for label, specs in history_fields.items():
            lo, hi = offsets[label][i][0], offsets[label][i + 1][0]
            for name, width, _ in specs:
                row[name] = tuple(v[0] if width == 1 else v for v in cells[name][lo:hi])
        stream["checkpoints"].append(row)
    terminal = {name: _get(n, name) for name in ("schema_version", "status", "nav", "collateral_adjusted_value")}
    for name in ("valuation_issues", "risk_discrepancies"):
        terminal[name] = tuple(_get(n, name))
    for name, width, dtype in (("balance_keys", 2, "uint32"), ("balance_counts", 7, "int64"),
        ("position_keys", 2, "uint32"), ("position_lots", 1, "int64"), ("position_basis", 1, "float64"),
        ("position_realized_counts", 1, "int64"), ("account_ids", 1, "uint32"),
        ("account_nav", 1, "float64"), ("account_nav_valid", 1, "bool")):
        terminal[name] = tuple(row[0] if width == 1 else row for row in _rows(n, name, width, dtype))
    terminal["last_operation_index"] = operations.get(_get(n, "last_committed_operation"), -1)
    for key, name, width, dtype in (("reservation_count", "reservation_metadata_u64", 4, "uint64"),
        ("reservation_resource_count", "reservation_resources", 3, "int64"),
        ("capital_flow_count", "capital_flows", 6, "int64"), ("transfer_claim_count", "transfer_claims", 5, "int64")):
        terminal[key] = len(_rows(n, name, width, dtype))
    risk = _get(n, "risk_summary")
    actual = risk["actual"]
    unit = actual["units"][0]
    terminal.update({"risk.schema_version": risk["schema_version"], "risk.as_of": risk["as_of"],
        "risk.currency": risk["risk_currency"], "risk.status": actual["status"],
        "risk.unavailable": actual["flags"]["unavailable"], "risk.unit_count": len(actual["units"]),
        "risk.account": unit["account"], "risk.unit_status": unit["status"],
        "risk.profile_id": unit["profile_id"], "risk.profile_revision": unit["profile_revision"],
        "risk.method": unit["method"], "risk.issues": tuple(unit["issues"]), "risk.scenarios": tuple(unit["scenarios"]),
        "risk.keys": tuple(v[0] for v in _rows(n, "risk_unit_keys", 1, "uint32")),
        "risk.valid": tuple(v[0] for v in _rows(n, "risk_unit_valid", 1, "bool")),
        "risk.execution_integration_pending": risk["execution_integration_pending"],
        "risk.planner_status": risk["planner"]["status"]})
    risk_values = _rows(n, "risk_unit_values", 8, "float64")
    if len(risk_values) != 1:
        raise ValueError("one bounded risk buffer row required")
    for name, value in zip(RISK_FIELDS, risk_values[0], strict=True):
        terminal["risk." + name] = unit[name]
        terminal["risk.buffer." + name] = value
    stream["terminal"].append(terminal)
    counts = {key: len(value) for key, value in stream.items()}
    counts.update({name: _get(order, name) for name in ("report_count", "original_fill_count",
        "rejected_count", "correction_count", "reports_available", "callback_failed")})
    counts.update({name: _get(n, name) for name in ("posting_count", "audit_posting_rows")})
    stream["counts"] = [counts]
    return stream
