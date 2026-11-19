"""Multi-target ingress and output projection, never a second financial owner."""
from __future__ import annotations

from contextlib import contextmanager
from numbers import Integral

import numpy as np

from ..core.execution_contract import EntryMarginPolicy, IntrabarSameBarPolicy


def multi_tp_request_kwargs(intent, contract, *, qty_step, tick_size):
    if intent.multi_tp is None:
        return {}
    if contract.entry_margin_policy is not EntryMarginPolicy.POST_ENTRY_FEE_V1:
        raise ValueError("multi-TP requires explicit post_entry_fee_v1 margin policy")
    if contract.same_bar_policy not in {IntrabarSameBarPolicy.OHLC_PATH, IntrabarSameBarPolicy.OLHC_PATH}:
        raise ValueError("multi-TP requires explicit modeled OHLC_PATH or OLHC_PATH")
    if any(isinstance(value, bool) or not np.isfinite(value) or value <= 0
           for value in (qty_step, tick_size)):
        raise ValueError("multi-TP requires positive finite qty_step and tick_size")
    return {"multi_tp_targets": intent.multi_tp.as_native()}


def multi_tp_detail_limit(intent, bars):
    if intent.multi_tp is None:
        return max(1, bars * 4 + 4)
    # One carried and one new campaign per bar, each with at most N targets;
    # entry/reversal/protective/terminal fills and ambiguity have extra headroom.
    return max(1, bars * (2 * intent.multi_tp.target_count + 8) + 8)


@contextmanager
def retained_intrabar_output(payload):
    try:
        yield
    except BaseException as error:
        error.quantbt_native_intrabar_output = payload
        error.quantbt_execution_complete = True
        raise


def multi_tp_output_metadata(intent, payload):
    if intent.multi_tp is None:
        if "multi_tp_policy_id" in payload:
            raise RuntimeError("native returned an unrequested multi-TP policy")
        return {}
    if payload.get("multi_tp_policy_id") != "intrabar_multi_tp_v1":
        raise RuntimeError("native multi-TP policy mismatch")
    width = intent.multi_tp.target_count
    terminal = payload["multi_tp_terminal"]
    if terminal is not None:
        if not isinstance(terminal, dict) or type(terminal.get("active")) is not bool:
            raise RuntimeError("invalid native multi-TP terminal state")
        for name in ("initial_lots", "remaining_lots", "runner_initial_lots"):
            value = terminal[name]
            if isinstance(value, bool) or not isinstance(value, Integral) or value < 0:
                raise RuntimeError("invalid native multi-TP lot count")
        terminal = dict(terminal)
        for name in ("unfilled_target_lots", "active_target_lots", "target_prices"):
            values = np.asarray(terminal[name])
            expected = np.dtype("float64" if name == "target_prices" else "int64")
            if values.dtype != expected or values.shape != (width,) or not np.isfinite(values).all():
                raise RuntimeError("invalid native multi-TP target state")
            if (values < 0).any() or (name == "target_prices" and (values <= 0).any()):
                raise RuntimeError("invalid native multi-TP target domain")
            terminal[name] = np.frombuffer(values.tobytes(), dtype=expected)
    fills = np.asarray(payload["fill_bar"])
    campaign = np.asarray(payload["fill_campaign_id"])
    target = np.asarray(payload["fill_target_index"])
    if (campaign.dtype != np.dtype("uint64") or target.dtype != np.dtype("int16")
            or campaign.shape != fills.shape or target.shape != fills.shape
            or (target < -1).any() or (target >= width).any()):
        raise RuntimeError("invalid native multi-TP fill provenance")
    return {"multi_tp_policy_id": payload["multi_tp_policy_id"],
        "multi_tp_terminal": terminal, "multi_tp_liquidation": payload["multi_tp_liquidation"],
        "multi_tp_target_count": width, "multi_tp_schema_version": 1,
        "multi_tp_execution_profile": "modeled_ohlc_full_eligible_single_campaign_v1"}


def add_multi_tp_fill_columns(frame, payload):
    if "multi_tp_policy_id" not in payload:
        return frame
    for name in ("campaign_id", "target_index"):
        values = np.asarray(payload["fill_" + name])
        if len(values) != len(frame):
            raise RuntimeError("native multi-TP fill provenance length mismatch")
        frame[name] = values.copy()
    return frame
