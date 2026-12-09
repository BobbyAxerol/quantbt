"""Reconcile Nautilus package preflight with actual execution receipts."""

from collections import Counter, defaultdict
from fractions import Fraction
from math import fsum, isfinite

import numpy as np
import pandas as pd


DEPTH_EXECUTION_COLUMNS = [
    "row", "timestamp", "symbol", "side", "depth_status", "depth_filled_qty",
    "nautilus_filled_qty", "filled_qty_diff", "depth_fill_price", "nautilus_fill_price",
    "fill_price_diff", "depth_order_index", "client_order_id", "receipt_count",
    "comparison_status",
]


def reconcile_depth_orders(depth: pd.DataFrame, submitted: pd.DataFrame, receipts: pd.DataFrame | None) -> pd.DataFrame:
    projected = depth
    if not depth.empty:
        statuses = depth["status"].astype(str).str.lower()
        projected = depth.loc[statuses.isin({"filled", "partial", "native_lifecycle"})].assign(status=statuses)
        projected = projected.assign(
            filled_qty=pd.to_numeric(projected["filled_qty"], errors="coerce"),
            fill_price=pd.to_numeric(projected["fill_price"], errors="coerce"),
        )
    identified = "depth_order_index" in depth and {"depth_order_index", "client_order_id", "instrument_id"}.issubset(submitted)
    bindings = {}
    if identified:
        bound = submitted.dropna(subset=["depth_order_index"])
        if bound["depth_order_index"].duplicated().any() or bound["client_order_id"].dropna().duplicated().any():
            receipts = None
        bindings = {row["depth_order_index"]: row for row in bound.to_dict("records")}
        if receipts is not None and not receipts.empty and receipts["client_order_id"].isna().any():
            receipts = None

    # Archive rows predate the native-ID join. They can only support a unique
    # symbol, side and effective-clock match.
    def legacy_key(row):
        timestamp = row.get("effective_timestamp", row["timestamp"])
        return pd.to_datetime(timestamp, utc=True, errors="coerce"), row["symbol"], str(row["side"]).lower()

    expected = projected.to_dict("records")
    legacy_counts = Counter(legacy_key(row) for row in expected) if not identified else {}
    actual = defaultdict(list)
    if receipts is not None:
        for receipt in receipts.to_dict("records"):
            actual[receipt["client_order_id"] if identified else legacy_key(receipt)].append(receipt)

    rows = []
    for order in expected:
        index = order.get("depth_order_index")
        binding = bindings.get(index)
        symbol = binding["instrument_id"] if binding is not None else order["symbol"]
        client_id = binding["client_order_id"] if binding is not None else None
        key = client_id if identified else legacy_key(order)
        fills = actual.pop(key, ()) if not identified or pd.notna(client_id) else ()
        ambiguous = not identified and legacy_counts[key] != 1
        if ambiguous:
            fills = ()
        status = _comparison_status(order, symbol, fills, receipts is None or ambiguous, binding)
        rows.append(_comparison_row(len(rows), order, symbol, client_id, fills, status))
    for fills in actual.values():
        first = fills[0]
        rows.append(_comparison_row(
            len(rows), None, first["symbol"], first["client_order_id"], fills, "unexpected_fill",
        ))
    return pd.DataFrame(rows, columns=DEPTH_EXECUTION_COLUMNS)


def _comparison_status(order, symbol, fills, unavailable, binding):
    delegated = order["status"] == "native_lifecycle"
    if unavailable:
        return "insufficient_evidence"
    if not fills:
        return "native_lifecycle" if delegated else "missing_fill"
    expected_clock = pd.to_datetime(order.get("effective_timestamp", order["timestamp"]), utc=True, errors="coerce")
    if pd.isna(expected_clock):
        return "insufficient_evidence"
    if any(fill["symbol"] != symbol or fill["side"] != str(order["side"]).lower() for fill in fills):
        return "identity_diff"
    order_type = order.get("order_type") if binding is None else binding.get("order_type", order.get("order_type"))
    immediate = order_type == "market" or (binding is not None and binding.get("tif") in {"ioc", "fok"})
    must_match_clock = not delegated or immediate
    if any(fill["timestamp"] < expected_clock or (must_match_clock and fill["timestamp"] != expected_clock)
           for fill in fills):
        return "clock_diff"
    quantity_status = _submitted_quantity_status(binding, fills)
    if quantity_status is not None:
        return quantity_status
    if delegated:
        return "native_lifecycle"
    if not all(isfinite(float(order[field])) and float(order[field]) > 0. for field in ("filled_qty", "fill_price")):
        return "insufficient_evidence"
    return "matched"


def _submitted_quantity_status(binding, fills):
    if binding is None:
        return None
    fok = str(binding.get("tif")).lower() == "fok"
    submitted = binding.get("native_submitted_quantity")
    if fok and pd.isna(submitted):
        # In older reports an admitted FOK's prepared lots are its full request.
        submitted = binding.get("native_lot_quantity")
    if pd.isna(submitted):
        return None
    try:
        requested = Fraction(str(submitted))
        filled = sum(Fraction(str(fill["qty"])) for fill in fills)
    except (ValueError, ZeroDivisionError):
        return "insufficient_evidence"
    if requested <= 0:
        return "insufficient_evidence"
    if filled > requested or (fok and filled != requested):
        return "quantity_diff"
    return None


def _comparison_row(number, order, symbol, client_id, fills, status):
    has_projection = order is not None and order["status"] in {"filled", "partial"}
    depth_qty = float(order["filled_qty"]) if has_projection else np.nan
    depth_price = float(order["fill_price"]) if has_projection else np.nan
    actual_qty = fsum(fill["qty"] for fill in fills) if fills or status == "missing_fill" else np.nan
    actual_price = fsum(fill["qty"] * fill["price"] for fill in fills) / actual_qty if fills else np.nan
    return {
        "row": number,
        "timestamp": min(fill["timestamp"] for fill in fills) if fills else
        order.get("effective_timestamp", order["timestamp"]),
        "symbol": symbol,
        "side": fills[0]["side"] if order is None else order["side"],
        "depth_status": None if order is None else order["status"],
        "depth_filled_qty": depth_qty,
        "nautilus_filled_qty": actual_qty,
        "filled_qty_diff": actual_qty - depth_qty,
        "depth_fill_price": depth_price,
        "nautilus_fill_price": actual_price,
        "fill_price_diff": actual_price - depth_price,
        "depth_order_index": None if order is None else order.get("depth_order_index"),
        "client_order_id": client_id,
        "receipt_count": len(fills),
        "comparison_status": status,
    }
