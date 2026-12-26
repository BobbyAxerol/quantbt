"""
quantbt.core.vectorized
-----------------------
Numba kernels for the V2 native vectorized backend.
"""

from __future__ import annotations

import numpy as np
from numba import njit
from .engine import _allocate_portfolio_liquidation
from .numba_units_work import (
    UINT64_MAX,
    WORK_ENTERED, WORK_STARTED, WORK_OPENING_ENTERED, WORK_OPENING_COMPLETED,
    WORK_EXECUTABLE_ENTERED, WORK_EXECUTABLE_COMPLETED, WORK_LIQUIDATION_COMPLETED,
    WORK_TAIL_ENTERED, WORK_TAIL_COMPLETED, WORK_SUBMITTED_COMMANDS,
    WORK_COMMITTED_FILLS, WORK_UNRESOLVED_TARGET_REJECTS,
    WORK_LAST_ENTERED_BAR_PLUS_ONE, WORK_LAST_COMPLETED_BAR_PLUS_ONE,
    WORK_STAGE, WORK_LIQUIDATION_REASON, WORK_RETURNED,
    WORK_OVERFLOW_MASK, WORK_INTEGRITY_MASK,
    STAGE_ENTERED, STAGE_STARTED, STAGE_OPENING, STAGE_OPENING_COMPLETED,
    STAGE_EXECUTABLE, STAGE_LIQUIDATION_TAIL, STAGE_LIQUIDATION_TRANSITION,
    STAGE_EXECUTABLE_COMPLETED, STAGE_RETURNED,
)


REJECT_NONE = 0
REJECT_INSUFFICIENT_MARGIN = 1
REJECT_INVALID_TARGET = 2
REJECT_NON_TRADABLE = 3
REJECT_MIN_QTY = 7
REJECT_MIN_NOTIONAL = 8

LIQ_NONE = 0
LIQ_INTRABAR = 1
LIQ_AFTER_FUNDING = 2
LIQ_AFTER_REBALANCE = 3


@njit(cache=True, inline="always")
def _numba_units_work_bump(work, slot):
    if work[slot] == np.uint64(UINT64_MAX):
        work[WORK_OVERFLOW_MASK] |= np.uint64(1) << np.uint64(slot)
    else:
        work[slot] = work[slot] + np.uint64(1)


@njit(cache=True, inline="always")
def _numba_units_work_command(work, target, position, delta):
    if np.isfinite(target):
        if not np.isfinite(position) or not np.isfinite(delta):
            work[WORK_INTEGRITY_MASK] |= np.uint64(1) << np.uint64(WORK_SUBMITTED_COMMANDS)
        elif abs(delta) >= 1e-12:
            _numba_units_work_bump(work, WORK_SUBMITTED_COMMANDS)


@njit(cache=True, inline="always")
def _numba_units_work_fill(work, target, delta):
    if np.isfinite(target) and np.isfinite(delta) and abs(delta) >= 1e-12:
        _numba_units_work_bump(work, WORK_COMMITTED_FILLS)
    else:
        work[WORK_INTEGRITY_MASK] |= np.uint64(1) << np.uint64(WORK_COMMITTED_FILLS)


@njit(cache=True)
def _engine_units_v2(
    n_bars:          int,
    n_syms:          int,
    highs:           np.ndarray,
    lows:            np.ndarray,
    closes:          np.ndarray,
    target_units:    np.ndarray,
    funding_rates:   np.ndarray,
    is_funding_bar:  np.ndarray,
    init_capital:    float,
    leverages:       np.ndarray,
    maint_ratio:     float,
    fee_rates:       np.ndarray,
    contract_sizes:  np.ndarray,
    slippage:        float,
    use_funding:     bool,
    min_qtys=None,
    min_notionals=None,
    tradable=None,
    attribution=None,
    work=None,
    package_prechecked=False,
):
    if work is not None:
        _numba_units_work_bump(work, WORK_ENTERED)
        work[WORK_STAGE] = STAGE_ENTERED
    equity_curve = np.zeros(n_bars, dtype=np.float64)
    pos_out      = np.zeros((n_bars, n_syms), dtype=np.float64)
    fee_arr      = np.zeros(n_bars, dtype=np.float64)
    turnover_arr = np.zeros(n_bars, dtype=np.float64)
    funding_arr  = np.zeros(n_bars, dtype=np.float64)
    init_margin  = np.zeros(n_bars, dtype=np.float64)
    maint_margin = np.zeros(n_bars, dtype=np.float64)
    rejected     = np.zeros(n_bars, dtype=np.int64)
    reject_code  = np.zeros(n_bars, dtype=np.int64)

    current_pos = np.zeros(n_syms, dtype=np.float64)
    equity      = init_capital
    liq_flag    = False
    liq_idx     = -1
    liq_reason  = LIQ_NONE

    if work is not None:
        _numba_units_work_bump(work, WORK_STARTED)
        work[WORK_STAGE] = STAGE_STARTED
    if work is not None:
        _numba_units_work_bump(work, WORK_OPENING_ENTERED)
        work[WORK_STAGE] = STAGE_OPENING
    equity_curve[0] = equity
    if work is not None:
        _numba_units_work_bump(work, WORK_OPENING_COMPLETED)
        work[WORK_STAGE] = STAGE_OPENING_COMPLETED

    # Original NumPy allocations must succeed before this loop is reachable:
    # 1 <= i < n_bars <= np.iinfo(np.intp).max, so uint64(i) + 1 cannot wrap.
    for i in range(1, n_bars):
        if work is not None:
            _numba_units_work_bump(work, WORK_EXECUTABLE_ENTERED)
            work[WORK_LAST_ENTERED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
            work[WORK_STAGE] = STAGE_EXECUTABLE
        if liq_flag:
            if work is not None:
                _numba_units_work_bump(work, WORK_TAIL_ENTERED)
                work[WORK_STAGE] = STAGE_LIQUIDATION_TAIL
            equity_curve[i] = 0.0
            for s in range(n_syms):
                pos_out[i, s] = 0.0
            if work is not None:
                _numba_units_work_bump(work, WORK_TAIL_COMPLETED)
                _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
                work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
                work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED
            continue

        # Mark carried positions close-to-close.
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                equity += p * (closes[i, s] - closes[i - 1, s]) * contract_sizes[s]

        # Intrabar liquidation before funding and new orders.
        worst_equity = equity
        worst_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p == 0.0:
                continue
            worst_p = lows[i, s] if p > 0.0 else highs[i, s]
            worst_equity += p * (worst_p - closes[i, s]) * contract_sizes[s]
            worst_mm += abs(p) * worst_p * contract_sizes[s] * maint_ratio

        if worst_mm > 0.0 and worst_equity <= worst_mm:
            liq_flag = True
            liq_idx = i
            liq_reason = LIQ_INTRABAR
            if work is not None:
                work[WORK_LIQUIDATION_REASON] = LIQ_INTRABAR
                work[WORK_STAGE] = STAGE_LIQUIDATION_TRANSITION
            if attribution is not None:
                _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes,
                                                np.zeros(n_syms), attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
            equity_curve[i] = 0.0
            if work is not None:
                _numba_units_work_bump(work, WORK_LIQUIDATION_COMPLETED)
                _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
                work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
                work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED
            continue

        # Funding on carried positions. Positive value is a cost paid.
        if is_funding_bar[i] and use_funding:
            for s in range(n_syms):
                p = current_pos[s]
                if p != 0.0:
                    cost = p * closes[i, s] * contract_sizes[s] * funding_rates[i, s]
                    equity -= cost
                    funding_arr[i] += cost
                    if attribution is not None:
                        attribution[i, s, 2] += cost

        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_mm += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            liq_flag = True
            liq_idx = i
            liq_reason = LIQ_AFTER_FUNDING
            if work is not None:
                work[WORK_LIQUIDATION_REASON] = LIQ_AFTER_FUNDING
                work[WORK_STAGE] = STAGE_LIQUIDATION_TRANSITION
            if attribution is not None:
                _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes,
                                                np.zeros(n_syms), attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
            equity_curve[i] = 0.0
            if work is not None:
                _numba_units_work_bump(work, WORK_LIQUIDATION_COMPLETED)
                _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
                work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
                work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED
            continue

        cur_im = 0.0
        for s in range(n_syms):
            cur_im += abs(current_pos[s]) * closes[i, s] * contract_sizes[s] / leverages[s]

        avail = equity - cur_im
        if avail < 0.0:
            avail = 0.0

        # Execute target-unit changes at close with optional slippage.
        for s in range(n_syms):
            target = target_units[i, s]
            delta = target - current_pos[s]
            if abs(delta) < 1e-12:
                continue

            if work is not None:
                _numba_units_work_command(work, target, current_pos[s], delta)
            c = closes[i, s]
            if not np.isfinite(target) or not np.isfinite(c) or c <= 0.0:
                rejected[i] += 1
                reject_code[i] = REJECT_INVALID_TARGET
                if work is not None:
                    if not np.isfinite(target):
                        _numba_units_work_bump(work, WORK_UNRESOLVED_TARGET_REJECTS)
                continue
            if tradable is not None and not tradable[i, s]:
                rejected[i] += 1
                reject_code[i] = REJECT_NON_TRADABLE
                continue

            cs = contract_sizes[s]
            reduction = current_pos[s] * target >= 0.0 and abs(target) <= abs(current_pos[s])
            if not reduction:
                if min_qtys is not None and abs(delta) + 1e-12 < min_qtys[s]:
                    rejected[i] += 1
                    reject_code[i] = REJECT_MIN_QTY
                    continue
                if min_notionals is not None and abs(delta) * c * cs + 1e-12 < min_notionals[s]:
                    rejected[i] += 1
                    reject_code[i] = REJECT_MIN_NOTIONAL
                    continue

            exec_p = c * (1.0 + slippage if delta > 0.0 else 1.0 - slippage)
            trade_notional = abs(delta) * exec_p * cs
            fee_cost = trade_notional * fee_rates[s]
            slip_cost = abs(delta) * abs(exec_p - c) * cs

            old_im = abs(current_pos[s]) * c * cs / leverages[s]
            new_im = abs(target) * exec_p * cs / leverages[s]
            margin_delta = new_im - old_im
            required = fee_cost + slip_cost
            if margin_delta > 0.0:
                required += margin_delta

            projected_mm = max(0.0, close_mm + (abs(target) - abs(current_pos[s])) * c * cs * maint_ratio)
            deficit_close = maint_ratio == 0.0 and reduction and equity <= 0.0
            maintenance_breach = projected_mm > 0.0 and equity - fee_cost - slip_cost <= projected_mm
            # Atomic admission covers the final book, independent of column order.
            # Keep the exact admission decision at floating-point boundaries.
            increase_unfunded = not reduction and (
                equity <= 0.0 or required > avail or maintenance_breach
            )
            costs_unfunded = fee_cost + slip_cost > equity + 1e-12
            if not package_prechecked and (increase_unfunded or (costs_unfunded and not deficit_close)):
                rejected[i] += 1
                reject_code[i] = REJECT_INSUFFICIENT_MARGIN
                continue

            equity -= fee_cost + slip_cost
            current_pos[s] = target
            if work is not None:
                _numba_units_work_fill(work, target, delta)
            close_mm = projected_mm
            fee_arr[i] += fee_cost
            if attribution is not None:
                attribution[i, s, 0] += fee_cost
                attribution[i, s, 1] += slip_cost
            turnover_arr[i] += trade_notional
            if reduction:
                # Clipped pre-fill availability omits any carried IM deficit.
                cur_im = 0.0
                for k in range(n_syms):
                    cur_im += abs(current_pos[k]) * closes[i, k] * contract_sizes[k] / leverages[k]
                avail = max(0.0, equity - cur_im)
            else:
                avail -= fee_cost + slip_cost + margin_delta
                if avail < 0.0:
                    avail = 0.0

        close_im = 0.0
        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                notional = abs(p) * closes[i, s] * contract_sizes[s]
                close_im += notional / leverages[s]
                close_mm += notional * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            liq_flag = True
            liq_idx = i
            liq_reason = LIQ_AFTER_REBALANCE
            if work is not None:
                work[WORK_LIQUIDATION_REASON] = LIQ_AFTER_REBALANCE
                work[WORK_STAGE] = STAGE_LIQUIDATION_TRANSITION
            if attribution is not None:
                _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes,
                                                np.zeros(n_syms), attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
            equity_curve[i] = 0.0
            init_margin[i] = 0.0
            maint_margin[i] = 0.0
            if work is not None:
                _numba_units_work_bump(work, WORK_LIQUIDATION_COMPLETED)
                _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
                work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
                work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED
            continue

        for s in range(n_syms):
            pos_out[i, s] = current_pos[s]

        init_margin[i] = close_im
        maint_margin[i] = close_mm
        equity_curve[i] = equity
        if work is not None:
            _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
            work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
            work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED

    _economic_result = (
        equity_curve,
        pos_out,
        fee_arr,
        turnover_arr,
        funding_arr,
        init_margin,
        maint_margin,
        rejected,
        reject_code,
        liq_flag,
        liq_idx,
        liq_reason,
    )
    if work is not None:
        _numba_units_work_bump(work, WORK_RETURNED)
        work[WORK_STAGE] = STAGE_RETURNED
    return _economic_result
