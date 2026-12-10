"""Portfolio native-vs-Nautilus validation helpers."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from ..core.results import BacktestResultV2


def build_portfolio_nautilus_position_report(
    native_result: BacktestResultV2,
    nautilus_result: BacktestResultV2,
) -> pd.DataFrame:
    """Return timestamp/symbol position differences between native and Nautilus."""
    native_pos = _position_frame(native_result)
    nautilus_pos = _position_frame(nautilus_result)
    symbols = sorted(set(native_pos.columns) | set(nautilus_pos.columns))
    idx = native_result.equity.index.union(nautilus_result.equity.index).sort_values()
    native_pos = native_pos.reindex(idx).ffill().fillna(0.0).reindex(columns=symbols, fill_value=0.0)
    nautilus_pos = nautilus_pos.reindex(idx).ffill().fillna(0.0).reindex(columns=symbols, fill_value=0.0)

    rows: List[Dict[str, Any]] = []
    for timestamp in idx:
        for symbol in symbols:
            native_value = float(native_pos.loc[timestamp, symbol])
            nautilus_value = float(nautilus_pos.loc[timestamp, symbol])
            rows.append(
                {
                    "timestamp": timestamp,
                    "symbol": symbol,
                    "native_position": native_value,
                    "nautilus_position": nautilus_value,
                    "position_diff": native_value - nautilus_value,
                }
            )
    return pd.DataFrame(rows)


def build_portfolio_nautilus_validation_report(
    native_result: BacktestResultV2,
    nautilus_result: BacktestResultV2,
    *,
    target_tolerance: float = 1e-9,
    position_tolerance: float = 1e-6,
    equity_tolerance: float = 1e-6,
) -> Dict[str, Any]:
    """
    Summarize portfolio package validation between native and Nautilus results.

    This is an institutional audit summary, not a claim that Nautilus is the
    optimizer path. It checks that the submitted Nautilus package matches the
    native target-unit matrix and, when reports are available, compares
    positions and equity.
    """
    native_target = _frame((native_result.metadata or {}).get("target_units_report"))
    metadata = nautilus_result.metadata or {}
    nautilus_target = _frame(metadata.get("portfolio_target_units"))
    orders_report = _frame((nautilus_result.metadata or {}).get("orders_report", (nautilus_result.metadata or {}).get("order_report")))
    fills_report = _frame((nautilus_result.metadata or {}).get("fills_report"))

    expected_orders = _expected_order_count(native_target)
    nautilus_orders = int(metadata.get("orders_count", len(orders_report)))
    facts = metadata.get("nautilus_execution_facts_v1")
    if facts is not None:
        nautilus_fills = facts.observed_count
        if facts.details_retained:
            nautilus_fills = len(facts.rows) + int(facts.overflow is not None)
    else:
        nautilus_fills = metadata.get("executed_fills_count")
        legacy_without_fills = (
            metadata.get("equity_execution_authority") == "legacy_cumulative_order_report"
            and metadata.get("fills_report") is None
        )
        if nautilus_fills is None and not legacy_without_fills:
            nautilus_fills = metadata.get("fills_count")
        if nautilus_fills is None and (nautilus_result.fills or isinstance(metadata.get("fills_report"), pd.DataFrame)):
            nautilus_fills = len(nautilus_result.fills) or len(fills_report)
    filled_orders = nautilus_fills
    if facts is not None and facts.details_retained and facts.overflow is None:
        filled_orders = len({row.client_order_id for row in facts.rows})
    resolved = metadata.get("resolved_market_targets")

    target_diff = _target_units_diff(native_target, nautilus_target)
    position_report = build_portfolio_nautilus_position_report(native_result, nautilus_result)
    max_position_diff = _max_abs(position_report, "position_diff")
    native_equity, nautilus_equity = native_result.equity, nautilus_result.equity
    nav_available = bool(len(native_equity) and len(nautilus_equity)
                         and np.isfinite(native_equity).all() and np.isfinite(nautilus_equity).all())
    calendars_match = (
        native_equity.index.is_unique and nautilus_equity.index.is_unique
        and native_equity.index.is_monotonic_increasing and nautilus_equity.index.is_monotonic_increasing
        and native_equity.index.equals(nautilus_equity.index)
    )
    native_marks = native_result.closes.sort_index(axis=1)
    nautilus_marks = nautilus_result.closes.sort_index(axis=1)
    marks_available = bool(not native_marks.empty and not nautilus_marks.empty
                           and np.isfinite(native_marks.to_numpy(dtype=float)).all()
                           and np.isfinite(nautilus_marks.to_numpy(dtype=float)).all())
    valuations_match = (
        marks_available and calendars_match
        and native_marks.index.equals(native_equity.index) and nautilus_marks.index.equals(nautilus_equity.index)
        and native_marks.columns.equals(nautilus_marks.columns)
        and np.array_equal(native_marks.to_numpy(dtype=float), nautilus_marks.to_numpy(dtype=float))
    )
    final_equity_diff = float(native_equity.iloc[-1] - nautilus_equity.iloc[-1]) if nav_available else None
    max_equity_difference = None
    first_equity_difference_at = None
    if nav_available and calendars_match:
        absolute_diff = (native_equity - nautilus_equity).abs()
        max_equity_difference = float(absolute_diff.max())
        outside = absolute_diff.index[absolute_diff > float(equity_tolerance)]
        if len(outside):
            first_equity_difference_at = outside[0].isoformat()

    checks = {
        "input_mode_is_portfolio_matrix": (nautilus_result.metadata or {}).get("input_mode") == "portfolio_matrix",
        "target_units_match": target_diff <= float(target_tolerance),
        "order_count_matches_target_transitions": (
            nautilus_orders == expected_orders if resolved is None
            else nautilus_orders == sum(bool(attempt["submitted_signed_qty"]) for attempt in resolved)
        ),
        "fills_do_not_exceed_orders": filled_orders is not None and filled_orders <= nautilus_orders,
        "positions_within_tolerance": max_position_diff <= float(position_tolerance),
        "valuation_calendars_match": calendars_match,
        "valuation_closes_match": valuations_match,
        "equity_path_within_tolerance": max_equity_difference is not None and max_equity_difference <= float(equity_tolerance),
        "final_equity_within_tolerance": final_equity_diff is not None and abs(final_equity_diff) <= float(equity_tolerance),
    }
    passed = all(bool(value) for value in checks.values())
    evidence_available = nav_available and marks_available and nautilus_fills is not None
    return {
        "status": "pass" if passed else "diff" if evidence_available else "unavailable",
        "passed": bool(passed),
        "checks": checks,
        "expected_order_count": int(expected_orders),
        "nautilus_orders": int(nautilus_orders),
        "nautilus_fills": None if nautilus_fills is None else int(nautilus_fills),
        "max_abs_target_units_diff": float(target_diff),
        "max_abs_position_diff": float(max_position_diff),
        "final_equity_diff": final_equity_diff,
        "max_abs_equity_path_diff": max_equity_difference,
        "first_equity_difference_at": first_equity_difference_at,
        "target_tolerance": float(target_tolerance),
        "position_tolerance": float(position_tolerance),
        "equity_tolerance": float(equity_tolerance),
        "native_backend": (native_result.metadata or {}).get("backend"),
        "nautilus_backend": (nautilus_result.metadata or {}).get("backend"),
        "engine": (nautilus_result.metadata or {}).get("engine"),
    }


def _expected_order_count(target_units: pd.DataFrame) -> int:
    if target_units.empty:
        return 0
    prev = target_units.shift(1).fillna(0.0)
    delta = (target_units - prev).abs()
    return int((delta > 1e-12).sum().sum())


def _target_units_diff(native_target: pd.DataFrame, nautilus_target: pd.DataFrame) -> float:
    if native_target.empty or nautilus_target.empty:
        return np.inf
    common_cols = sorted(set(native_target.columns) & set(nautilus_target.columns))
    if not common_cols:
        return np.inf
    idx = native_target.index.union(nautilus_target.index).sort_values()
    left = native_target.reindex(idx).ffill().fillna(0.0).reindex(columns=common_cols)
    right = nautilus_target.reindex(idx).ffill().fillna(0.0).reindex(columns=common_cols)
    arr = (left - right).to_numpy(dtype=float)
    return float(np.nanmax(np.abs(arr))) if arr.size else 0.0


def _position_frame(result: BacktestResultV2) -> pd.DataFrame:
    frame = result.positions.copy()
    frame = frame.rename(columns={col: str(col).replace("Position_", "", 1) for col in frame.columns})
    return frame


def _frame(value) -> pd.DataFrame:
    return value if isinstance(value, pd.DataFrame) else pd.DataFrame()


def _max_abs(frame: pd.DataFrame, column: str) -> float:
    if frame.empty or column not in frame:
        return np.inf
    values = pd.to_numeric(frame[column], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna().abs()
    return float(values.max()) if not values.empty else 0.0
