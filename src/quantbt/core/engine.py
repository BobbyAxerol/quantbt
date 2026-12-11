"""
quantbt.core.engine
-------------------
Numba-compiled simulation kernels.

Kernel entry points
~~~~~~~~~~~~~~~~~~~
_engine_units       signals are pre-scaled target units (notional / unit / signal_notional)
_engine_pct_equity  signals are raw weight fractions; units derived from live equity each bar
_engine_dca_ladder  structural DCA/grid level with High/Low limit fills
_engine_portfolio   multi-symbol portfolio loop with cross-margin buying-power gate

Simulation contract
~~~~~~~~~~~~~~~~~~~
equity              realised + unrealised MTM, updated close-to-close every bar
liquidation         intrabar worst-case: Low for longs, High for shorts
maintenance_margin  abs(pos) × price × cs × mm_rate        (Binance notional-based formula)
funding             fires once per is_funding_bar=True bar  (caller marks the FIRST bar of each 8h window)
fee_rate            ONE-WAY rate; caller passes fee/2 if fee is round-trip
slippage            fraction applied at execution price; always a cost
"""

import numpy as np
from numba import njit

from . import numba_portfolio_work as _portfolio_work


@njit(cache=True)
def _quantize_signed_qty(qty: float, price: float, contract_size: float, qty_step: float, min_qty: float, min_notional: float) -> float:
    if qty == 0.0:
        return 0.0
    sign = 1.0
    if qty < 0.0:
        sign = -1.0
    q = abs(qty)
    if qty_step > 0.0:
        q = np.floor((q / qty_step) + 1e-12) * qty_step
    if q <= 0.0:
        return 0.0
    if min_qty > 0.0 and q + 1e-12 < min_qty:
        return 0.0
    if min_notional > 0.0 and q * price * contract_size + 1e-12 < min_notional:
        return 0.0
    return sign * q


_PORTFOLIO_ACCEPTED = 0
_PORTFOLIO_INVALID_TARGET = 1
_PORTFOLIO_NON_TRADABLE = 2
_PORTFOLIO_STALE_PRICE = 3
_PORTFOLIO_MIN_QTY = 4
_PORTFOLIO_MIN_NOTIONAL = 5
_PORTFOLIO_UNBALANCED = 6
_PORTFOLIO_POST_COST_MARGIN = 7
_PORTFOLIO_INSOLVENT = 8
_PORTFOLIO_LIQUIDATED = 9
_PORTFOLIO_INITIAL_SNAPSHOT = 10
PORTFOLIO_REBALANCE_REASONS = (
    "ACCEPTED", "INVALID_TARGET", "NON_TRADABLE", "STALE_PRICE", "MIN_QTY",
    "MIN_NOTIONAL", "MARKET_NEUTRAL_ONE_SIDED", "POST_COST_MARGIN",
    "INSOLVENT_REDUCE_ONLY", "LIQUIDATED", "INITIAL_SNAPSHOT",
)


@njit(cache=True)
def _delta_order_reject_reason(current, target, price, contract_size, min_qty, min_notional):
    if not np.isfinite(target):
        return _PORTFOLIO_INVALID_TARGET
    if not np.isfinite(price) or price <= 0.0:
        return _PORTFOLIO_NON_TRADABLE
    reduction = current * target >= 0.0 and abs(target) <= abs(current)
    if reduction:
        return _PORTFOLIO_ACCEPTED
    delta = abs(target - current)
    if delta + 1e-12 < min_qty:
        return _PORTFOLIO_MIN_QTY
    if delta * price * contract_size + 1e-12 < min_notional:
        return _PORTFOLIO_MIN_NOTIONAL
    return _PORTFOLIO_ACCEPTED


@njit(cache=True)
def _delta_order_allowed(current, target, price, contract_size, min_qty, min_notional):
    return _delta_order_reject_reason(current, target, price, contract_size, min_qty, min_notional) == _PORTFOLIO_ACCEPTED


@njit(cache=True)
def _engine_units(
    n_bars:          int,
    n_syms:          int,
    highs:           np.ndarray,   # (n_bars, n_syms) float64
    lows:            np.ndarray,   # (n_bars, n_syms) float64
    closes:          np.ndarray,   # (n_bars, n_syms) float64
    signals:         np.ndarray,   # (n_bars, n_syms) float64  pre-scaled target units
    funding_rates:   np.ndarray,   # (n_bars, n_syms) float64
    is_funding_bar:  np.ndarray,   # (n_bars,)        bool
    init_capital:    float,
    leverage:        float,
    maint_ratio:     float,
    fee_rate:        float,
    contract_sizes:  np.ndarray,   # (n_syms,)        float64
    slippage:        float,
    accepted_positions=None,
    qty_steps=None,
    min_qtys=None,
    min_notionals=None,
    tradable=None,
):
    equity_curve = np.zeros(n_bars, dtype=np.float64)
    equity       = init_capital
    current_pos  = np.zeros(n_syms, dtype=np.float64)
    liq_flag     = False
    liq_idx      = -1

    equity_curve[0] = equity

    for i in range(1, n_bars):
        if liq_flag:
            equity_curve[i] = 0.0
            continue

        # 1 ── Mark-to-market (close-to-close) ───────────────────────────
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                equity += p * (closes[i, s] - closes[i - 1, s]) * contract_sizes[s]

        # 2 ── Intrabar liquidation check ─────────────────────────────────
        worst_equity = equity
        maint_req    = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p == 0.0:
                continue
            worst_p = lows[i, s] if p > 0.0 else highs[i, s]
            worst_equity += p * (worst_p - closes[i, s]) * contract_sizes[s]
            # Binance: maintenance_margin = notional × mm_rate
            maint_req += abs(p) * worst_p * contract_sizes[s] * maint_ratio

        if maint_req > 0.0 and worst_equity <= maint_req:
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
            equity_curve[i] = 0.0
            continue

        # 3 ── Funding fee ─────────────────────────────────────────────────
        if is_funding_bar[i]:
            for s in range(n_syms):
                p = current_pos[s]
                if p != 0.0:
                    # Long pays positive rate; short earns positive rate
                    equity -= p * closes[i, s] * contract_sizes[s] * funding_rates[i, s]

        # Funding can push equity below maintenance before new orders.
        close_maint_req = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_maint_req += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_maint_req > 0.0 and equity <= close_maint_req:
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
            equity_curve[i] = 0.0
            continue

        # 4 ── Execute signal changes ──────────────────────────────────────
        cur_im = 0.0
        for s in range(n_syms):
            cur_im += abs(current_pos[s]) * closes[i, s] * contract_sizes[s] / leverage

        avail = equity - cur_im
        if avail < 0.0:
            avail = 0.0

        for s in range(n_syms):
            target = signals[i, s]
            if qty_steps is not None:
                target = _quantize_signed_qty(target, closes[i, s], contract_sizes[s], qty_steps[s], 0.0, 0.0)
            if abs(target - current_pos[s]) < 1e-12:
                continue
            if not np.isfinite(target) or closes[i, s] <= 0.0 or not np.isfinite(closes[i, s]):
                continue
            if tradable is not None and not tradable[i, s]:
                continue

            delta  = target - current_pos[s]
            exec_p = closes[i, s] * (1.0 + slippage if delta > 0.0 else 1.0 - slippage)
            if min_qtys is not None and min_notionals is not None:
                if not _delta_order_allowed(current_pos[s], target, closes[i, s], contract_sizes[s], min_qtys[s], min_notionals[s]):
                    continue

            fee_cost   = abs(delta) * exec_p * contract_sizes[s] * fee_rate
            # equity already marked to close; exec_p deviates → always a cost
            slip_cost  = abs(delta) * abs(exec_p - closes[i, s]) * contract_sizes[s]

            old_im = abs(current_pos[s]) * closes[i, s] * contract_sizes[s] / leverage
            new_im = abs(target) * exec_p * contract_sizes[s] / leverage
            required = (new_im - old_im) + fee_cost + slip_cost

            reduction = current_pos[s] * target >= 0.0 and abs(target) <= abs(current_pos[s])
            if (not reduction and required > avail) or equity < fee_cost + slip_cost:
                continue  # order rejected: insufficient margin

            equity -= fee_cost + slip_cost
            current_pos[s] = target
            avail -= required
            if reduction:
                cur_im = 0.0
                for k in range(n_syms):
                    cur_im += abs(current_pos[k]) * closes[i, k] * contract_sizes[k] / leverage
                avail = max(0.0, equity - cur_im)

        equity_curve[i] = equity
        if accepted_positions is not None:
            for s in range(n_syms):
                accepted_positions[i, s] = current_pos[s]

    return equity_curve, liq_flag, liq_idx


@njit(cache=True)
def _engine_pct_equity(
    n_bars:          int,
    n_syms:          int,
    highs:           np.ndarray,
    lows:            np.ndarray,
    closes:          np.ndarray,
    signals:         np.ndarray,   # (n_bars, n_syms) raw weight  e.g. 1.0 / -0.5 / 0.0
    funding_rates:   np.ndarray,
    is_funding_bar:  np.ndarray,
    init_capital:    float,
    leverage:        float,
    maint_ratio:     float,
    fee_rate:        float,
    contract_sizes:  np.ndarray,
    slippage:        float,
    alloc_pct:       np.ndarray,   # (n_syms,) fraction of equity, in (0, 1]
    qty_steps:       np.ndarray,
    min_qtys:        np.ndarray,
    min_notionals:   np.ndarray,
    accepted_positions=None,
    tradable=None,
):
    """
    Target units = equity × alloc_pct[s] × weight[i,s] / (close[i,s] × cs[s])
    Recalculated only when weight changes; no drift-rebalancing between bars.
    """
    equity_curve = np.zeros(n_bars, dtype=np.float64)
    equity       = init_capital
    current_pos  = np.zeros(n_syms, dtype=np.float64)
    liq_flag     = False
    liq_idx      = -1

    equity_curve[0] = equity

    for i in range(1, n_bars):
        if liq_flag:
            equity_curve[i] = 0.0
            continue

        # MTM
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                equity += p * (closes[i, s] - closes[i - 1, s]) * contract_sizes[s]

        # Liquidation
        worst_equity = equity
        maint_req    = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p == 0.0:
                continue
            worst_p = lows[i, s] if p > 0.0 else highs[i, s]
            worst_equity += p * (worst_p - closes[i, s]) * contract_sizes[s]
            maint_req += abs(p) * worst_p * contract_sizes[s] * maint_ratio

        if maint_req > 0.0 and worst_equity <= maint_req:
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
            equity_curve[i] = 0.0
            continue

        # Funding
        if is_funding_bar[i]:
            for s in range(n_syms):
                p = current_pos[s]
                if p != 0.0:
                    equity -= p * closes[i, s] * contract_sizes[s] * funding_rates[i, s]

        close_maint_req = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_maint_req += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_maint_req > 0.0 and equity <= close_maint_req:
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
            equity_curve[i] = 0.0
            continue

        # Execute on weight-change only
        cur_im = 0.0
        for s in range(n_syms):
            cur_im += abs(current_pos[s]) * closes[i, s] * contract_sizes[s] / leverage

        avail = equity - cur_im
        if avail < 0.0:
            avail = 0.0

        for s in range(n_syms):
            if signals[i, s] == signals[i - 1, s]:
                continue

            denom = closes[i, s] * contract_sizes[s]
            if denom == 0.0:
                continue

            target = (equity * alloc_pct[s] * signals[i, s]) / denom
            target = _quantize_signed_qty(
                target, closes[i, s], contract_sizes[s], qty_steps[s], 0.0, 0.0
            )

            if abs(target - current_pos[s]) < 1e-12:
                continue
            if tradable is not None and not tradable[i, s]:
                continue

            delta  = target - current_pos[s]
            exec_p = closes[i, s] * (1.0 + slippage if delta > 0.0 else 1.0 - slippage)
            if not _delta_order_allowed(current_pos[s], target, closes[i, s], contract_sizes[s], min_qtys[s], min_notionals[s]):
                continue

            fee_cost  = abs(delta) * exec_p * contract_sizes[s] * fee_rate
            slip_cost = abs(delta) * abs(exec_p - closes[i, s]) * contract_sizes[s]

            old_im = abs(current_pos[s]) * closes[i, s] * contract_sizes[s] / leverage
            new_im = abs(target) * exec_p * contract_sizes[s] / leverage
            required = (new_im - old_im) + fee_cost + slip_cost

            reduction = current_pos[s] * target >= 0.0 and abs(target) <= abs(current_pos[s])
            if (not reduction and required > avail) or equity < fee_cost + slip_cost:
                continue

            equity -= fee_cost + slip_cost
            current_pos[s] = target
            avail -= required
            if reduction:
                cur_im = 0.0
                for k in range(n_syms):
                    cur_im += abs(current_pos[k]) * closes[i, k] * contract_sizes[k] / leverage
                avail = max(0.0, equity - cur_im)

        equity_curve[i] = equity
        if accepted_positions is not None:
            for s in range(n_syms):
                accepted_positions[i, s] = current_pos[s]

    return equity_curve, liq_flag, liq_idx


@njit(cache=True)
def _dca_check_liquidation(
    n_syms:         int,
    i:              int,
    equity:         float,
    current_pos:    np.ndarray,
    highs:          np.ndarray,
    lows:           np.ndarray,
    closes:         np.ndarray,
    contract_sizes: np.ndarray,
    maint_ratio:    float,
):
    worst_equity = equity
    maint_req    = 0.0
    for s in range(n_syms):
        p = current_pos[s]
        if p == 0.0:
            continue
        worst_p = lows[i, s] if p > 0.0 else highs[i, s]
        worst_equity += p * (worst_p - closes[i, s]) * contract_sizes[s]
        maint_req += abs(p) * worst_p * contract_sizes[s] * maint_ratio

    return maint_req > 0.0 and worst_equity <= maint_req


@njit(cache=True)
def _engine_dca_ladder(
    n_bars:              int,
    n_syms:              int,
    highs:               np.ndarray,
    lows:                np.ndarray,
    closes:              np.ndarray,
    signals:             np.ndarray,   # signed desired structural level
    tradable:            np.ndarray,
    funding_rates:       np.ndarray,
    is_funding_bar:      np.ndarray,
    init_capital:        float,
    leverage:            float,
    maint_ratio:         float,
    fee_rate:            float,
    contract_sizes:      np.ndarray,
    market_slippage:     float,
    base_notional:       np.ndarray,
    safety_notional:     np.ndarray,
    step_pct:            np.ndarray,
    step_scale:          np.ndarray,
    volume_scale:        np.ndarray,
    max_safety_orders:   int,
    take_profit_pct:     np.ndarray,
    allow_same_bar_exit: bool,
    qty_steps:           np.ndarray,
    min_qtys:            np.ndarray,
    min_notionals:       np.ndarray,
):
    """
    DCA ladder execution model.

    signals are structural caps, not target units:
        +N enables a long ladder up to level N, -N enables a short ladder.
        level 1 is the base order; levels 2..N are safety orders.

    Base orders and signal-zero exits execute as market-at-close with
    market_slippage. Safety orders and take-profit exits are limit fills at
    their trigger prices when High/Low touches them after they are enabled.
    A close instruction cannot activate an order against the range already seen.
    """
    equity_curve = np.zeros(n_bars, dtype=np.float64)
    pos_out      = np.zeros((n_bars, n_syms), dtype=np.float64)
    level_out    = np.zeros((n_bars, n_syms), dtype=np.float64)

    equity       = init_capital
    current_pos  = np.zeros(n_syms, dtype=np.float64)
    current_side = np.zeros(n_syms, dtype=np.int64)
    current_lvl  = np.zeros(n_syms, dtype=np.int64)
    anchor_price = np.zeros(n_syms, dtype=np.float64)
    avg_entry    = np.zeros(n_syms, dtype=np.float64)
    standing_signals = np.zeros(n_syms, dtype=np.float64)

    liq_flag = False
    liq_idx  = -1

    equity_curve[0] = equity

    for i in range(1, n_bars):
        if liq_flag:
            equity_curve[i] = 0.0
            for s in range(n_syms):
                pos_out[i, s] = 0.0
                level_out[i, s] = 0.0
            continue

        # 1. Mark existing positions to current close.
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                equity += p * (closes[i, s] - closes[i - 1, s]) * contract_sizes[s]

        # 2. Existing-book liquidation before any new ladder orders.
        if _dca_check_liquidation(
            n_syms, i, equity, current_pos, highs, lows, closes,
            contract_sizes, maint_ratio
        ):
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                current_side[s] = 0
                current_lvl[s] = 0
                pos_out[i, s] = 0.0
                level_out[i, s] = 0.0
            equity_curve[i] = 0.0
            continue

        # 3. Funding on the position carried into the funding timestamp.
        if is_funding_bar[i]:
            for s in range(n_syms):
                p = current_pos[s]
                if p != 0.0:
                    equity -= p * closes[i, s] * contract_sizes[s] * funding_rates[i, s]

        close_maint_req = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_maint_req += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_maint_req > 0.0 and equity <= close_maint_req:
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                current_side[s] = 0
                current_lvl[s] = 0
                pos_out[i, s] = 0.0
                level_out[i, s] = 0.0
            equity_curve[i] = 0.0
            continue

        # 4. Work the ladder and cap already in force during the range.
        for s in range(n_syms):
            if not tradable[i, s]:
                continue
            c  = closes[i, s]
            hi = highs[i, s]
            lo = lows[i, s]
            cs = contract_sizes[s]

            if c <= 0.0 or cs <= 0.0:
                continue

            # Existing ladder TP has priority over a later close/flip signal.
            if current_lvl[s] > 0 and take_profit_pct[s] > 0.0:
                tp = avg_entry[s] * (
                    1.0 + take_profit_pct[s] if current_side[s] > 0
                    else 1.0 - take_profit_pct[s]
                )
                hit_tp = False
                if current_side[s] > 0 and hi >= tp:
                    hit_tp = True
                elif current_side[s] < 0 and lo <= tp:
                    hit_tp = True

                if hit_tp:
                    delta = -current_pos[s]
                    fee_cost = abs(delta) * tp * cs * fee_rate
                    equity += delta * (c - tp) * cs - fee_cost
                    current_pos[s] = 0.0
                    current_side[s] = 0
                    current_lvl[s] = 0
                    anchor_price[s] = 0.0
                    avg_entry[s] = 0.0

            prior_signal = standing_signals[s]
            if current_lvl[s] == 0 or prior_signal * current_side[s] <= 0.0:
                continue
            standing_level = int(min(abs(prior_signal), max_safety_orders + 1))
            filled_this_bar = False

            # Safety orders: limit fills at the structural grid prices.
            while current_lvl[s] > 0 and current_lvl[s] < standing_level:
                next_level = current_lvl[s] + 1
                ao_idx = next_level - 2

                dev = 0.0
                step = step_pct[s]
                for k in range(ao_idx + 1):
                    dev += step
                    step *= step_scale[s]

                trigger = anchor_price[s] * (1.0 - dev if current_side[s] > 0 else 1.0 + dev)
                if trigger <= 0.0:
                    break

                touched = False
                if current_side[s] > 0 and lo <= trigger:
                    touched = True
                elif current_side[s] < 0 and hi >= trigger:
                    touched = True

                if not touched:
                    break

                notional = safety_notional[s]
                mult = 1.0
                for k in range(ao_idx):
                    mult *= volume_scale[s]
                notional *= mult

                delta = current_side[s] * notional / (trigger * cs)
                delta = _quantize_signed_qty(delta, trigger, cs, qty_steps[s], min_qtys[s], min_notionals[s])
                if delta == 0.0:
                    break

                current_gross = 0.0
                for k in range(n_syms):
                    current_gross += abs(current_pos[k]) * closes[i, k] * contract_sizes[k]
                trigger_gross = current_gross + abs(current_pos[s]) * (trigger - c) * cs
                trigger_equity = equity + current_pos[s] * (trigger - c) * cs
                avail = trigger_equity - trigger_gross / leverage
                im_needed = abs(delta) * trigger * cs / leverage
                fee_cost = abs(delta) * trigger * cs * fee_rate
                projected_equity = trigger_equity - fee_cost
                projected_mm = (trigger_gross + abs(delta) * trigger * cs) * maint_ratio

                if im_needed + fee_cost > avail or projected_equity <= projected_mm:
                    break

                old_abs = abs(current_pos[s])
                add_abs = abs(delta)
                equity += delta * (c - trigger) * cs - fee_cost
                current_pos[s] += delta
                avg_entry[s] = ((avg_entry[s] * old_abs) + (trigger * add_abs)) / (old_abs + add_abs)
                current_lvl[s] = next_level
                filled_this_bar = True

            # Opt-in policy for TP after a standing safety fill in this range.
            if (
                current_lvl[s] > 0
                and take_profit_pct[s] > 0.0
                and allow_same_bar_exit and filled_this_bar
            ):
                tp = avg_entry[s] * (
                    1.0 + take_profit_pct[s] if current_side[s] > 0
                    else 1.0 - take_profit_pct[s]
                )
                hit_tp = False
                if current_side[s] > 0 and hi >= tp:
                    hit_tp = True
                elif current_side[s] < 0 and lo <= tp:
                    hit_tp = True

                if hit_tp:
                    delta = -current_pos[s]
                    fee_cost = abs(delta) * tp * cs * fee_rate
                    equity += delta * (c - tp) * cs - fee_cost
                    current_pos[s] = 0.0
                    current_side[s] = 0
                    current_lvl[s] = 0
                    anchor_price[s] = 0.0
                    avg_entry[s] = 0.0

        # Stress standing fills before admitting instructions at the close.
        if _dca_check_liquidation(
            n_syms, i, equity, current_pos, highs, lows, closes,
            contract_sizes, maint_ratio
        ):
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                current_side[s] = 0
                current_lvl[s] = 0
                pos_out[i, s] = 0.0
                level_out[i, s] = 0.0
            equity_curve[i] = 0.0
            continue

        # 5. Apply the current close instruction after the intrabar range.
        for s in range(n_syms):
            if not tradable[i, s]:
                continue
            c = closes[i, s]
            cs = contract_sizes[s]
            if c <= 0.0 or cs <= 0.0:
                continue

            raw_sig = signals[i, s]
            standing_signals[s] = raw_sig
            desired_side = 0
            if raw_sig > 0.0:
                desired_side = 1
            elif raw_sig < 0.0:
                desired_side = -1

            desired_level = int(abs(raw_sig))
            max_level = max_safety_orders + 1
            if desired_level > max_level:
                desired_level = max_level

            # Signal-side change or signal flat closes the existing ladder.
            if current_lvl[s] > 0 and desired_side != current_side[s]:
                delta = -current_pos[s]
                exec_p = c
                if delta > 0.0:
                    exec_p = c * (1.0 + market_slippage)
                elif delta < 0.0:
                    exec_p = c * (1.0 - market_slippage)
                fee_cost = abs(delta) * exec_p * cs * fee_rate
                equity += delta * (c - exec_p) * cs - fee_cost
                current_pos[s] = 0.0
                current_side[s] = 0
                current_lvl[s] = 0
                anchor_price[s] = 0.0
                avg_entry[s] = 0.0

            if desired_side == 0 or desired_level == 0:
                continue

            # Base order: market-at-close when a cycle starts.
            if current_lvl[s] == 0:
                delta = desired_side * base_notional[s] / (c * cs)
                exec_p = c * (1.0 + market_slippage if delta > 0.0 else 1.0 - market_slippage)
                delta = _quantize_signed_qty(delta, exec_p, cs, qty_steps[s], min_qtys[s], min_notionals[s])
                if delta == 0.0:
                    continue

                current_gross = 0.0
                for k in range(n_syms):
                    current_gross += abs(current_pos[k]) * closes[i, k] * contract_sizes[k]
                avail = equity - current_gross / leverage
                im_needed = abs(delta) * exec_p * cs / leverage

                fee_cost = abs(delta) * exec_p * cs * fee_rate
                slip_cost = abs(delta) * abs(exec_p - c) * cs

                projected_equity = equity - fee_cost - slip_cost
                projected_mm = (current_gross + abs(delta) * c * cs) * maint_ratio
                if im_needed + fee_cost + slip_cost <= avail and projected_equity > projected_mm:
                    equity = projected_equity
                    current_pos[s] = delta
                    current_side[s] = desired_side
                    current_lvl[s] = 1
                    anchor_price[s] = exec_p
                    avg_entry[s] = exec_p

        # Revalue the remaining book at close after posting close fills.
        close_maint_req = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_maint_req += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_maint_req > 0.0 and equity <= close_maint_req:
            liq_flag = True
            liq_idx  = i
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                current_side[s] = 0
                current_lvl[s] = 0
                pos_out[i, s] = 0.0
                level_out[i, s] = 0.0
            equity_curve[i] = 0.0
            continue

        for s in range(n_syms):
            pos_out[i, s] = current_pos[s]
            level_out[i, s] = current_side[s] * current_lvl[s]

        equity_curve[i] = equity

    return equity_curve, pos_out, level_out, liq_flag, liq_idx


@njit(cache=True)
def _allocate_portfolio_liquidation(equity, current_pos, closes, contract_sizes, current_pnl, attribution, bar):
    gross = 0.0
    for s in range(len(current_pos)):
        gross += abs(current_pos[s]) * closes[s] * contract_sizes[s]
    if gross > 0.0:
        for s in range(len(current_pos)):
            adjustment = equity * abs(current_pos[s]) * closes[s] * contract_sizes[s] / gross
            current_pnl[s] -= adjustment
            if attribution is not None:
                attribution[bar, s, 3] += adjustment


@njit(cache=True)
def _portfolio_admits_rebalance(
    post_trade_equity, target_im, target_mm, invalid_target, pure_reduction, insolvent,
):
    if invalid_target or not np.isfinite(post_trade_equity):
        return False
    if insolvent:
        # Preserve any deficit and permit eligible closes of existing exposure.
        return pure_reduction
    if post_trade_equity < 0.0 or post_trade_equity < target_mm:
        return False
    if pure_reduction:
        return True
    # An increase must survive the maintenance check immediately after posting.
    return post_trade_equity >= target_im and (target_mm == 0.0 or post_trade_equity > target_mm)


@njit(cache=True)
def _portfolio_rebalance_leaves_one_side(current, targets):
    has_long = False
    has_short = False
    for s in range(len(current)):
        # Match the quantity that the posting loop would actually keep.
        projected = targets[s] if abs(targets[s] - current[s]) > 1e-12 else current[s]
        has_long = has_long or projected > 0.0
        has_short = has_short or projected < 0.0
        if has_long and has_short:
            return False
    return has_long != has_short


@njit(cache=True)
def _portfolio_rebalance_reason(admitted, validation_reason, insolvent):
    if admitted or validation_reason != _PORTFOLIO_ACCEPTED:
        return validation_reason
    return _PORTFOLIO_INSOLVENT if insolvent else _PORTFOLIO_POST_COST_MARGIN


@njit(cache=True)
def _engine_portfolio(
    n_bars:          int,
    n_syms:          int,
    highs:           np.ndarray,
    lows:            np.ndarray,
    closes:          np.ndarray,
    target_pos:      np.ndarray,
    funding_rates:   np.ndarray,
    is_funding_bar:  np.ndarray,
    init_capital:    float,
    leverages:       np.ndarray,
    maint_ratio:     float,
    fee_rate:        float,
    slippage_rate:   float,
    contract_sizes:  np.ndarray,
    use_funding:     bool,
    tradable:         np.ndarray,
    qty_steps=None,
    min_qtys=None,
    min_notionals=None,
    funding_paid=None,
    attribution=None,
    work=None,
    market_neutral=False,
    rebalance_reasons=None,
):
    """
    Numba portfolio simulation kernel.

    target_pos is a pre-built units matrix after portfolio allocation mode.
    The kernel applies cross-margin buying-power gates and returns the actual
    accepted positions, equity, per-symbol cumulative PnL, fees, and turnover.
    """
    _portfolio_work.begin(work)
    equity_curve = np.zeros(n_bars, dtype=np.float64)
    pos_out      = np.zeros((n_bars, n_syms), dtype=np.float64)
    sym_pnl      = np.zeros((n_bars, n_syms), dtype=np.float64)
    fee_arr      = np.zeros(n_bars, dtype=np.float64)
    slip_arr     = np.zeros(n_bars, dtype=np.float64)
    turn_arr     = np.zeros(n_bars, dtype=np.float64)

    current_pos  = np.zeros(n_syms, dtype=np.float64)
    current_pnl  = np.zeros(n_syms, dtype=np.float64)
    equity       = init_capital
    liq_flag     = False
    liq_idx      = -1
    insolvent    = False

    _portfolio_work.started(work)
    equity_curve[0] = equity
    if rebalance_reasons is not None:
        rebalance_reasons[0] = _PORTFOLIO_INITIAL_SNAPSHOT
    _portfolio_work.opening(work)

    for i in range(1, n_bars):
        _portfolio_work.enter(work, i)
        if rebalance_reasons is not None:
            rebalance_reasons[i] = _PORTFOLIO_LIQUIDATED
        if liq_flag:
            equity_curve[i] = 0.0
            for s in range(n_syms):
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.TAIL_STEPS)
            _portfolio_work.complete(work, i)
            continue

        # 1. Mark carried positions to close.
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                pnl = p * (closes[i, s] - closes[i - 1, s]) * contract_sizes[s]
                equity += pnl
                current_pnl[s] += pnl

        # 2. Intrabar liquidation using worst price.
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
            liq_idx  = i
            _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes, current_pnl, attribution, i)
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            equity_curve[i] = 0.0
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.LIQUIDATIONS)
            _portfolio_work.complete(work, i)
            continue

        # 3. Funding on carried positions. Funding rates are per event.
        if is_funding_bar[i] and use_funding:
            for s in range(n_syms):
                p = current_pos[s]
                if p != 0.0:
                    fc = p * closes[i, s] * contract_sizes[s] * funding_rates[i, s]
                    equity -= fc
                    current_pnl[s] -= fc
                    if funding_paid is not None:
                        funding_paid[i] += fc
                    if attribution is not None:
                        attribution[i, s, 2] += fc

        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_mm += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            liq_flag = True
            liq_idx  = i
            _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes, current_pnl, attribution, i)
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            equity_curve[i] = 0.0
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.LIQUIDATIONS)
            _portfolio_work.complete(work, i)
            continue

        insolvent = insolvent or (maint_ratio == 0.0 and equity < 0.0)

        # 4. Cross-margin buying-power gate for target portfolio.
        if work is not None:
            _portfolio_work.bump(work, _portfolio_work.REBALANCES)
        cur_im = 0.0
        target_im = 0.0
        target_mm = 0.0
        fee_est = 0.0
        slip_est = 0.0
        invalid_reason = _PORTFOLIO_ACCEPTED
        pure_reduction = True
        for s in range(n_syms):
            c = closes[i, s]
            cs = contract_sizes[s]
            lev = leverages[s]
            cur_im += abs(current_pos[s]) * c * cs / lev
            target_im += abs(target_pos[i, s]) * c * cs / lev
            target_mm += abs(target_pos[i, s]) * c * cs * maint_ratio

            delta = target_pos[i, s] - current_pos[s]
            _portfolio_work.submitted(work, target_pos[i, s], current_pos[s], delta)
            if not np.isfinite(target_pos[i, s]) and invalid_reason == _PORTFOLIO_ACCEPTED:
                invalid_reason = _PORTFOLIO_INVALID_TARGET
            if current_pos[s] * target_pos[i, s] < 0.0 or abs(target_pos[i, s]) > abs(current_pos[s]) + 1e-12:
                pure_reduction = False
            if abs(delta) > 1e-12:
                if not tradable[i, s] or c <= 0.0 or not np.isfinite(c):
                    if invalid_reason == _PORTFOLIO_ACCEPTED:
                        invalid_reason = _PORTFOLIO_NON_TRADABLE if c <= 0.0 or not np.isfinite(c) else _PORTFOLIO_STALE_PRICE
                    continue
                exec_price = c * (1.0 + slippage_rate) if delta > 0.0 else c * (1.0 - slippage_rate)
                if min_qtys is not None and min_notionals is not None:
                    if invalid_reason == _PORTFOLIO_ACCEPTED:
                        invalid_reason = _delta_order_reject_reason(current_pos[s], target_pos[i, s], c, cs, min_qtys[s], min_notionals[s])
                trade_notional = abs(delta) * exec_price * cs
                fee_est += trade_notional * fee_rate
                slip_est += abs(delta) * c * cs * slippage_rate

        if (market_neutral and invalid_reason == _PORTFOLIO_ACCEPTED and not pure_reduction
                and _portfolio_rebalance_leaves_one_side(current_pos, target_pos[i])):
            invalid_reason = _PORTFOLIO_UNBALANCED
        can_rebalance = _portfolio_admits_rebalance(
            equity - fee_est - slip_est, target_im, target_mm, invalid_reason != _PORTFOLIO_ACCEPTED, pure_reduction, insolvent,
        )
        if rebalance_reasons is not None:
            rebalance_reasons[i] = _portfolio_rebalance_reason(can_rebalance, invalid_reason, insolvent)

        # 5. Execute accepted target at close.
        if can_rebalance:
            for s in range(n_syms):
                c = closes[i, s]
                cs = contract_sizes[s]
                delta = target_pos[i, s] - current_pos[s]
                if abs(delta) > 1e-12:
                    exec_price = c * (1.0 + slippage_rate) if delta > 0.0 else c * (1.0 - slippage_rate)
                    tv = abs(delta) * exec_price * cs
                    fee = tv * fee_rate
                    slip = abs(delta) * c * cs * slippage_rate
                    equity -= fee + slip
                    current_pnl[s] -= fee + slip
                    fee_arr[i] += fee
                    slip_arr[i] += slip
                    if attribution is not None:
                        attribution[i, s, 0] += fee
                        attribution[i, s, 1] += slip

                    turn_arr[i] += tv
                    current_pos[s] = target_pos[i, s]
                    if work is not None:
                        _portfolio_work.bump(work, _portfolio_work.EXECUTED_LEGS)

        # 6. Post-fee maintenance check.
        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_mm += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            if rebalance_reasons is not None:
                rebalance_reasons[i] = _PORTFOLIO_LIQUIDATED
            liq_flag = True
            liq_idx  = i
            _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes, current_pnl, attribution, i)
            equity   = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            equity_curve[i] = 0.0
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.LIQUIDATIONS)
            _portfolio_work.complete(work, i)
            continue

        for s in range(n_syms):
            pos_out[i, s] = current_pos[s]
            sym_pnl[i, s] = current_pnl[s]

        equity_curve[i] = equity

        _portfolio_work.complete(work, i)

    _portfolio_work.returned(work)
    return equity_curve, pos_out, sym_pnl, fee_arr, slip_arr, turn_arr, liq_flag, liq_idx


@njit(cache=True)
def _engine_portfolio_equity_sizing(
    n_bars: int,
    n_syms: int,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    raw_signals: np.ndarray,
    funding_rates: np.ndarray,
    is_funding_bar: np.ndarray,
    init_capital: float,
    leverages: np.ndarray,
    maint_ratio: float,
    fee_rate: float,
    slippage_rate: float,
    contract_sizes: np.ndarray,
    use_funding: bool,
    allocs: np.ndarray,
    sizing_mode_id: int,
    portfolio_mode_id: int,
    use_pyramiding: bool,
    exposure_scalar: float,
    beta: np.ndarray,
    inv_vol: np.ndarray,
    qty_steps: np.ndarray,
    min_qtys: np.ndarray,
    min_notionals: np.ndarray,
    tradable: np.ndarray,
    funding_paid=None,
    attribution=None,
    work=None,
    rebalance_reasons=None,
):
    """
    Portfolio kernel for sizing modes which depend on live equity.

    sizing_mode_id:
      0 = %_equity, signal * alloc[s] * equity
      1 = target_weight, signal * equity
      2 = gross_exposure, normalized signed signal with target gross equity * scalar
      3 = net_exposure, normalized signed signal with target net equity * scalar

    portfolio_mode_id:
      0 = longshort, 1 = market_neutral, 2 = directional, 3 = equal_weight,
      4 = risk_parity, 5 = beta_neutral.
    """
    _portfolio_work.begin(work)
    equity_curve = np.zeros(n_bars, dtype=np.float64)
    target_out = np.zeros((n_bars, n_syms), dtype=np.float64)
    pos_out = np.zeros((n_bars, n_syms), dtype=np.float64)
    sym_pnl = np.zeros((n_bars, n_syms), dtype=np.float64)
    fee_arr = np.zeros(n_bars, dtype=np.float64)
    slip_arr = np.zeros(n_bars, dtype=np.float64)
    turn_arr = np.zeros(n_bars, dtype=np.float64)

    current_pos = np.zeros(n_syms, dtype=np.float64)
    current_pnl = np.zeros(n_syms, dtype=np.float64)
    target_notional = np.zeros(n_syms, dtype=np.float64)
    target_units = np.zeros(n_syms, dtype=np.float64)
    equity = init_capital
    liq_flag = False
    liq_idx = -1
    insolvent = False
    _portfolio_work.started(work)
    equity_curve[0] = equity
    if rebalance_reasons is not None:
        rebalance_reasons[0] = _PORTFOLIO_INITIAL_SNAPSHOT
    _portfolio_work.opening(work)

    for i in range(1, n_bars):
        _portfolio_work.enter(work, i)
        if rebalance_reasons is not None:
            rebalance_reasons[i] = _PORTFOLIO_LIQUIDATED
        if liq_flag:
            equity_curve[i] = 0.0
            for s in range(n_syms):
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.TAIL_STEPS)
            _portfolio_work.complete(work, i)
            continue

        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                pnl = p * (closes[i, s] - closes[i - 1, s]) * contract_sizes[s]
                equity += pnl
                current_pnl[s] += pnl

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
            _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes, current_pnl, attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            equity_curve[i] = 0.0
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.LIQUIDATIONS)
            _portfolio_work.complete(work, i)
            continue

        if is_funding_bar[i] and use_funding:
            for s in range(n_syms):
                p = current_pos[s]
                if p != 0.0:
                    fc = p * closes[i, s] * contract_sizes[s] * funding_rates[i, s]
                    equity -= fc
                    current_pnl[s] -= fc
                    if funding_paid is not None:
                        funding_paid[i] += fc
                    if attribution is not None:
                        attribution[i, s, 2] += fc

        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_mm += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            liq_flag = True
            liq_idx = i
            _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes, current_pnl, attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            equity_curve[i] = 0.0
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.LIQUIDATIONS)
            _portfolio_work.complete(work, i)
            continue

        insolvent = insolvent or (maint_ratio == 0.0 and equity < 0.0)
        max_abs_sig = 0.0
        for s in range(n_syms):
            sig = raw_signals[i, s]
            if not use_pyramiding:
                if sig > 0.0:
                    sig = 1.0
                elif sig < 0.0:
                    sig = -1.0
                else:
                    sig = 0.0
            max_abs_sig = max(max_abs_sig, abs(sig))
            target_notional[s] = sig

        sum_abs_sig = 0.0
        sum_sig = 0.0
        if sizing_mode_id >= 2 and max_abs_sig > 0.0:
            # Normalize before summing so finite signals at a large or small
            # common scale keep the same gross and signed-net proportions.
            for s in range(n_syms):
                scaled = target_notional[s] / max_abs_sig
                target_notional[s] = scaled
                sum_abs_sig += abs(scaled)
                sum_sig += scaled

        for s in range(n_syms):
            sig = target_notional[s]
            if sizing_mode_id == 0:
                target_notional[s] = sig * allocs[s] * equity
            elif sizing_mode_id == 1:
                target_notional[s] = sig * equity
            elif sizing_mode_id == 2:
                if sum_abs_sig > 0.0:
                    target_notional[s] = sig / sum_abs_sig * equity * exposure_scalar
                else:
                    target_notional[s] = 0.0
            else:
                if abs(sum_sig) > 1e-12 * sum_abs_sig:
                    target_notional[s] = sig / sum_sig * equity * exposure_scalar
                else:
                    target_notional[s] = 0.0

        _apply_portfolio_notional_mode(i, n_syms, portfolio_mode_id, target_notional, beta, inv_vol)

        for s in range(n_syms):
            denom = closes[i, s] * contract_sizes[s]
            # A carried mark can size an intent for comparison with inventory.
            # Only a fresh close can authorize a nonzero order delta below.
            if denom > 0.0:
                target_units[s] = target_notional[s] / denom
            else:
                target_units[s] = 0.0
            target_units[s] = _quantize_signed_qty(
                target_units[s], closes[i, s], contract_sizes[s], qty_steps[s], 0.0, 0.0
            )
            target_out[i, s] = target_units[s]

        cur_im = 0.0
        target_im = 0.0
        target_mm = 0.0
        fee_est = 0.0
        slip_est = 0.0
        invalid_reason = _PORTFOLIO_ACCEPTED
        pure_reduction = True
        if work is not None:
            _portfolio_work.bump(work, _portfolio_work.REBALANCES)
        for s in range(n_syms):
            c = closes[i, s]
            cs = contract_sizes[s]
            lev = leverages[s]
            cur_im += abs(current_pos[s]) * c * cs / lev
            target_im += abs(target_units[s]) * c * cs / lev
            target_mm += abs(target_units[s]) * c * cs * maint_ratio
            delta = target_units[s] - current_pos[s]
            _portfolio_work.submitted(work, target_units[s], current_pos[s], delta)
            if not np.isfinite(target_units[s]) and invalid_reason == _PORTFOLIO_ACCEPTED:
                invalid_reason = _PORTFOLIO_INVALID_TARGET
            if current_pos[s] * target_units[s] < 0.0 or abs(target_units[s]) > abs(current_pos[s]) + 1e-12:
                pure_reduction = False
            if abs(delta) > 1e-12:
                if not tradable[i, s] or c <= 0.0 or not np.isfinite(c):
                    if invalid_reason == _PORTFOLIO_ACCEPTED:
                        invalid_reason = _PORTFOLIO_NON_TRADABLE if c <= 0.0 or not np.isfinite(c) else _PORTFOLIO_STALE_PRICE
                    continue
                exec_price = c * (1.0 + slippage_rate) if delta > 0.0 else c * (1.0 - slippage_rate)
                if invalid_reason == _PORTFOLIO_ACCEPTED:
                    invalid_reason = _delta_order_reject_reason(current_pos[s], target_units[s], c, cs, min_qtys[s], min_notionals[s])
                trade_notional = abs(delta) * exec_price * cs
                fee_est += trade_notional * fee_rate
                slip_est += abs(delta) * c * cs * slippage_rate

        if (portfolio_mode_id == 1 and invalid_reason == _PORTFOLIO_ACCEPTED and not pure_reduction
                and _portfolio_rebalance_leaves_one_side(current_pos, target_units)):
            invalid_reason = _PORTFOLIO_UNBALANCED
        can_rebalance = _portfolio_admits_rebalance(
            equity - fee_est - slip_est, target_im, target_mm, invalid_reason != _PORTFOLIO_ACCEPTED, pure_reduction, insolvent,
        )
        if rebalance_reasons is not None:
            rebalance_reasons[i] = _portfolio_rebalance_reason(can_rebalance, invalid_reason, insolvent)

        if can_rebalance:
            for s in range(n_syms):
                c = closes[i, s]
                cs = contract_sizes[s]
                delta = target_units[s] - current_pos[s]
                if abs(delta) > 1e-12:
                    exec_price = c * (1.0 + slippage_rate) if delta > 0.0 else c * (1.0 - slippage_rate)
                    tv = abs(delta) * exec_price * cs
                    fee = tv * fee_rate
                    slip = abs(delta) * c * cs * slippage_rate
                    equity -= fee + slip
                    current_pnl[s] -= fee + slip
                    fee_arr[i] += fee
                    slip_arr[i] += slip
                    if attribution is not None:
                        attribution[i, s, 0] += fee
                        attribution[i, s, 1] += slip
                    turn_arr[i] += tv
                    current_pos[s] = target_units[s]
                    if work is not None:
                        _portfolio_work.bump(work, _portfolio_work.EXECUTED_LEGS)

        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_mm += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            if rebalance_reasons is not None:
                rebalance_reasons[i] = _PORTFOLIO_LIQUIDATED
            liq_flag = True
            liq_idx = i
            _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes, current_pnl, attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
                sym_pnl[i, s] = current_pnl[s]
            equity_curve[i] = 0.0
            if work is not None:
                _portfolio_work.bump(work, _portfolio_work.LIQUIDATIONS)
            _portfolio_work.complete(work, i)
            continue

        for s in range(n_syms):
            pos_out[i, s] = current_pos[s]
            sym_pnl[i, s] = current_pnl[s]
        equity_curve[i] = equity

        _portfolio_work.complete(work, i)

    _portfolio_work.returned(work)
    return equity_curve, target_out, pos_out, sym_pnl, fee_arr, slip_arr, turn_arr, liq_flag, liq_idx


@njit(cache=True)
def _apply_portfolio_notional_mode(
    i: int,
    n_syms: int,
    mode_id: int,
    target_notional: np.ndarray,
    beta: np.ndarray,
    inv_vol: np.ndarray,
):
    if mode_id == 1:
        long_sum = 0.0
        short_sum = 0.0
        for s in range(n_syms):
            v = target_notional[s]
            if v > 0.0:
                long_sum += v
            elif v < 0.0:
                short_sum += -v
        if long_sum == 0.0 or short_sum == 0.0:
            for s in range(n_syms):
                target_notional[s] = 0.0
            return
        target = (long_sum + short_sum) / 2.0
        long_scale = target / long_sum
        short_scale = target / short_sum
        for s in range(n_syms):
            if target_notional[s] > 0.0:
                target_notional[s] *= long_scale
            elif target_notional[s] < 0.0:
                target_notional[s] *= short_scale
    elif mode_id == 2:
        max_abs = 0.0
        dominant = -1
        for s in range(n_syms):
            v = abs(target_notional[s])
            if v > max_abs:
                max_abs = v
                dominant = s
        for s in range(n_syms):
            if s != dominant:
                target_notional[s] = 0.0
    elif mode_id == 3:
        active = 0
        gross = 0.0
        for s in range(n_syms):
            if target_notional[s] != 0.0:
                active += 1
                gross += abs(target_notional[s])
        if active == 0:
            return
        target_abs = gross / active
        for s in range(n_syms):
            if target_notional[s] > 0.0:
                target_notional[s] = target_abs
            elif target_notional[s] < 0.0:
                target_notional[s] = -target_abs
    elif mode_id == 4:
        gross = 0.0
        inv_sum = 0.0
        for s in range(n_syms):
            if target_notional[s] != 0.0:
                gross += abs(target_notional[s])
                inv_sum += inv_vol[i, s]
        if gross == 0.0:
            return
        if inv_sum == 0.0:
            for s in range(n_syms):
                target_notional[s] = 0.0
            return
        for s in range(n_syms):
            if target_notional[s] > 0.0:
                target_notional[s] = gross * inv_vol[i, s] / inv_sum
            elif target_notional[s] < 0.0:
                target_notional[s] = -gross * inv_vol[i, s] / inv_sum
    elif mode_id == 5:
        long_beta = 0.0
        short_beta = 0.0
        for s in range(n_syms):
            b = beta[s]
            v = target_notional[s] * b
            if v > 0.0:
                long_beta += v
            elif v < 0.0:
                short_beta += -v
        if long_beta == 0.0 or short_beta == 0.0:
            for s in range(n_syms):
                target_notional[s] = 0.0
            return
        target_beta = (long_beta + short_beta) / 2.0
        long_scale = target_beta / long_beta
        short_scale = target_beta / short_beta
        for s in range(n_syms):
            v = target_notional[s] * beta[s]
            if v > 0.0:
                target_notional[s] *= long_scale
            elif v < 0.0:
                target_notional[s] *= short_scale
