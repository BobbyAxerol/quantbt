"""Margin preflight for modeled linear packages on the close clock."""

from __future__ import annotations

from typing import Dict, List, Optional

from fractions import Fraction

import numpy as np
import pandas as pd

from ..core.arbitrage import ArbitragePlan, ArbitrageSpec, LinearPackageArbSpec, PackageExecutionKind, PackageRejection
from ..core.funding_clock import funding_mask
from ..core.orders import OrderIntent
from ..core.schema import OrderSide


# Only the package route may select aggregate admission in the account kernels.
_ATOMIC_ADMISSION = object()


def apply_package_margin_policy(
    idx: pd.DatetimeIndex,
    plan: ArbitragePlan,
    closes: Dict[str, pd.Series],
    contract_sizes: Dict[str, float],
    fee_rates: Dict[str, float],
    leverages: Dict[str, float],
    initial_capital: float,
    slippage: float,
    funding_rates: Optional[Dict[str, pd.Series]] = None,
    observed_closes: Optional[Dict[str, pd.Series]] = None,
    *,
    maintenance_ratio: float,
) -> ArbitragePlan:
    spec = plan.spec
    if spec.execution_policy.kind not in (PackageExecutionKind.ATOMIC_ALL_OR_NONE, PackageExecutionKind.BEST_EFFORT):
        return plan

    symbols = [leg.symbol for leg in spec.legs]
    current_units = {symbol: 0.0 for symbol in symbols}
    target_rows = []
    orders = []
    rejections = list(plan.rejections)
    custom = isinstance(spec, LinearPackageArbSpec)
    # Binary drift must not admit a package at its exact maintenance limit:
    # the kernel would liquidate it on the same bar.
    number = _decimal if custom else float
    equity = number(initial_capital)
    submissions = set(plan.metadata["ioc_submissions"]) if custom else None
    accepted = []
    settlement = funding_mask(idx) if funding_rates is not None else None
    observed = (None if observed_closes is None else pd.DataFrame(observed_closes, index=idx))
    if observed is not None:
        observed = (np.isfinite(observed) & (observed > 0.)).all(axis=1).to_numpy()

    for i, ts in enumerate(idx):
        if i > 0:
            prev_ts = idx[i - 1]
            for symbol in symbols:
                units = current_units[symbol]
                if units != 0.0:
                    equity += number(units) * (
                        number(float(closes[symbol].loc[ts])) - number(float(closes[symbol].loc[prev_ts]))
                    ) * number(contract_sizes[symbol])

        if settlement is not None and settlement[i]:
            for symbol in symbols:
                units = current_units[symbol]
                if units != 0.0:
                    equity -= (number(units) * number(float(closes[symbol].loc[ts])) * number(contract_sizes[symbol])
                               * number(float(funding_rates[symbol].iloc[i])))

        original_desired = {symbol: float(plan.target_units.loc[ts, symbol]) for symbol in symbols}
        changed_symbols = [
            symbol for symbol in symbols
            if abs(original_desired[symbol] - current_units[symbol]) > (0.0 if custom else 1e-12)
        ]
        # Missing closes defer submission. A submitted IOC never retries on
        # a cheaper mark unless a new signal explicitly requests another trade.
        if submissions is not None and i not in submissions:
            changed_symbols = []
        if changed_symbols and (observed is None or observed[i]):
            if spec.execution_policy.kind is PackageExecutionKind.ATOMIC_ALL_OR_NONE:
                if isinstance(spec, LinearPackageArbSpec):
                    failed = _leg_constraints(spec, ts, closes, contract_sizes, current_units, original_desired)
                    if failed:
                        rejections.append(PackageRejection(
                            timestamp=ts, arb_id=spec.arb_id, reason="atomic_leg_constraint",
                            failed_legs=tuple(failed), metadata={"details": failed},
                        ))
                        target_rows.append(dict(current_units))
                        continue
                    allowed, exact_cost, details = _linear_package_budget(
                        ts, symbols, current_units, original_desired, closes, contract_sizes,
                        fee_rates, leverages, equity, slippage, maintenance_ratio, spec,
                    )
                else:
                    allowed, details = _atomic_package_has_margin(
                        ts=ts, symbols=symbols, current_units=current_units,
                        desired_units=original_desired, closes=closes, contract_sizes=contract_sizes,
                        fee_rates=fee_rates, leverages=leverages, equity=equity,
                        slippage=slippage, maintenance_ratio=maintenance_ratio,
                    )
                if not allowed:
                    rejections.append(
                        PackageRejection(
                            timestamp=ts,
                            arb_id=spec.arb_id,
                            reason="atomic_risk_limit" if details.get("violations") else "insufficient_margin_atomic",
                            failed_legs=tuple(changed_symbols),
                            metadata={"details": details, "policy": spec.execution_policy.kind.value},
                        )
                    )
                else:
                    _append_package_orders(orders, ts, spec, symbols, current_units, original_desired)
                    equity -= exact_cost if custom else float(details.get("cost", 0.0))
                    current_units = original_desired
                    if custom:
                        accepted.append(i)
            else:
                for symbol in symbols:
                    if abs(original_desired[symbol] - current_units[symbol]) <= 1e-12:
                        continue
                    candidate_units = dict(current_units)
                    candidate_units[symbol] = original_desired[symbol]
                    allowed, details = _atomic_package_has_margin(
                        ts=ts,
                        symbols=symbols,
                        current_units=current_units,
                        desired_units=candidate_units,
                        closes=closes,
                        contract_sizes=contract_sizes,
                        fee_rates=fee_rates,
                        leverages=leverages,
                        equity=equity,
                        slippage=slippage,
                        maintenance_ratio=maintenance_ratio,
                    )
                    if not allowed:
                        rejections.append(
                            PackageRejection(
                                timestamp=ts,
                                arb_id=spec.arb_id,
                                reason="insufficient_margin_best_effort",
                                failed_legs=(symbol,),
                                metadata={"details": details, "policy": spec.execution_policy.kind.value},
                            )
                        )
                        continue
                    _append_package_orders(orders, ts, spec, [symbol], current_units, candidate_units)
                    equity -= float(details.get("cost", 0.0))
                    current_units = candidate_units

        target_rows.append({symbol: current_units[symbol] for symbol in symbols})

    ratios = plan.entry_ratios
    if custom:
        rejections.sort(key=lambda row: row.timestamp)
        ratios = ratios.copy()
        ratios.iloc[~np.isin(np.arange(len(idx)), accepted)] = np.nan
        ratios = ratios.ffill()
        ratios.loc[[not any(row.values()) for row in target_rows]] = np.nan

    return ArbitragePlan(
        spec=spec,
        orders=tuple(orders),
        target_units=pd.DataFrame(target_rows, index=idx),
        signals=plan.signals,
        entry_ratios=ratios,
        rejections=tuple(rejections),
        metadata={**plan.metadata, "execution_margin_policy": "package_preflight"},
    )

def _append_package_orders(
    orders: List[OrderIntent],
    ts,
    spec: ArbitrageSpec,
    symbols: List[str],
    current_units: Dict[str, float],
    desired_units: Dict[str, float],
) -> None:
    for symbol in symbols:
        delta = desired_units[symbol] - current_units[symbol]
        if abs(delta) <= 1e-12:
            continue
        side = OrderSide.BUY if delta > 0.0 else OrderSide.SELL
        previous = current_units[symbol]
        desired = desired_units[symbol]
        orders.append(
            OrderIntent(
                timestamp=ts,
                symbol=symbol,
                side=side,
                order_type=spec.execution_policy.order_type,
                qty=abs(delta),
                tif=spec.execution_policy.tif,
                reduce_only=previous * desired >= 0.0 and abs(desired) < abs(previous),
                tag=spec.arb_id,
                metadata={
                    "arb_id": spec.arb_id,
                    "arb_type": spec.arb_type.value,
                    "package_policy": spec.execution_policy.kind.value,
                    "hedge_policy": spec.hedge_policy.kind.value,
                    "sizing_policy": spec.sizing_policy.kind.value,
                    "target_units": desired_units[symbol],
                    "previous_units": current_units[symbol],
                },
            )
        )

def _atomic_package_has_margin(
    ts,
    symbols: List[str],
    current_units: Dict[str, float],
    desired_units: Dict[str, float],
    closes: Dict[str, pd.Series],
    contract_sizes: Dict[str, float],
    fee_rates: Dict[str, float],
    leverages: Dict[str, float],
    equity: float,
    slippage: float,
    maintenance_ratio: float,
) -> tuple[bool, Dict[str, float]]:
    cur_im = 0.0
    target_mm = 0.0
    margin_delta_sum = 0.0
    cost_sum = 0.0
    only_reductions = True
    for symbol in symbols:
        close_price = float(closes[symbol].loc[ts])
        cs = float(contract_sizes[symbol])
        lev = float(leverages[symbol])
        current = float(current_units[symbol])
        target = float(desired_units[symbol])
        cur_im += abs(current) * close_price * cs / lev
        target_mm += abs(target) * close_price * cs * maintenance_ratio
        delta = target - current
        if abs(delta) <= 1e-12:
            continue
        only_reductions &= current * target >= 0.0 and abs(target) <= abs(current)
        exec_price = close_price * (1.0 + slippage if delta > 0.0 else 1.0 - slippage)
        old_im = abs(current) * close_price * cs / lev
        new_im = abs(target) * exec_price * cs / lev
        margin_delta_sum += new_im - old_im
        cost_sum += abs(delta) * exec_price * cs * float(fee_rates[symbol])
        cost_sum += abs(delta) * abs(exec_price - close_price) * cs

    available = float(equity) if only_reductions else max(0.0, float(equity) - cur_im)
    required = cost_sum if only_reductions else cost_sum + max(0.0, margin_delta_sum)
    deficit_close = maintenance_ratio == 0.0 and equity <= 0.0 and only_reductions
    survives = only_reductions or (equity > 0.0 and equity - cost_sum > target_mm)
    allowed = deficit_close or (equity >= 0.0 and survives and required <= available + 1e-12)
    return allowed, {
        "available": available,
        "required": required,
        "current_initial_margin": cur_im,
        "margin_delta": margin_delta_sum,
        "projected_maintenance_margin": target_mm,
        "cost": cost_sum,
    }


def _decimal(value):
    """The declared decimal input, not its binary expansion."""
    return Fraction(str(value))


def _leg_constraints(spec, ts, closes, sizes, current, desired):
    """Apply minimums to submitted deltas, even after a prior refusal."""
    failed = {}
    for leg in spec.legs:
        s = leg.symbol
        if current[s] == desired[s]:
            continue
        qty = abs(Fraction(str(desired[s])) - Fraction(str(current[s])))
        mark = Fraction(str(float(closes[s].loc[ts])))
        # A previously rejected plan can differ from the actual account.
        # Recheck the smallest executable change against the latter.
        # A decimal delta exactly at the floor can round up on binary
        # subtraction. The execution kernel must also see a tradable change.
        if qty <= Fraction(1, 10**12) or abs(desired[s] - current[s]) <= 1e-12:
            failed[s] = {"delta_below_package_quantum": float(qty)}
        elif leg.tick_size and mark % Fraction(str(leg.tick_size)):
            failed[s] = {"tick_size": leg.tick_size}
        elif desired[s] and (
            qty < Fraction(str(leg.min_qty)) or
            qty * mark * Fraction(str(sizes[s])) < Fraction(str(leg.min_notional))
        ):
            failed[s] = {"delta_below_minimum": float(qty)}
    return failed


def _linear_package_budget(ts, symbols, current, desired, closes, sizes,
                           fees, leverage, equity, slippage, maintenance, spec):
    """Compare gross post-fill IM and MM without per-leg rounding or cash credits."""
    exact = _decimal
    gross = im = mm = cost = Fraction(0)
    reducing = True
    for s in symbols:
        q, prev = exact(desired[s]), exact(current[s])
        delta = q - prev
        mark = exact(float(closes[s].loc[ts]))
        multiplier = exact(sizes[s])
        price = mark * (1 + (exact(slippage) if delta > 0 else -exact(slippage))) if delta else mark
        gross += abs(q) * mark * multiplier
        im += abs(q) * mark * multiplier / exact(leverage[s])
        mm += abs(q) * mark * multiplier * exact(maintenance)
        cost += abs(delta) * multiplier * (price * exact(fees[s]) + abs(price - mark))
        reducing &= q * prev >= 0 and abs(q) <= abs(prev)
    after = equity - cost
    if reducing:
        # A full exit with MM disabled can realize a deficit even when
        # equity is positive but smaller than the remaining exit costs.
        allowed = after >= 0 or (maintenance == 0 and (equity <= 0 or gross == 0))
    else:
        allowed = after >= im and after > mm
    # Limits govern admission only. They cannot trap an owner in a book
    # whose legs are all unchanged or reduced without crossing zero.
    violations = []
    if not reducing:
        if spec.max_gross_notional is not None and gross > exact(spec.max_gross_notional):
            violations.append("max_gross_notional")
        if spec.min_free_equity and after - im < exact(spec.min_free_equity):
            violations.append("min_free_equity")
    return allowed and not violations, cost, dict(
        cost=float(cost), required=float(cost + im), available=float(equity),
        projected_maintenance_margin=float(mm), gross_notional=float(gross),
        free_after_im=float(after - im), violations=tuple(violations),
    )
