"""
quantbt.backends.native_portfolio
---------------------------------
Native portfolio backend.

Phase 11B keeps the proven `_engine_portfolio` accounting kernel as the
compatibility oracle path, but moves portfolio preparation, mode transforms, and
report construction behind an explicit backend.  This lets the native portfolio
route evolve independently from `MultiSymbolPortfolio` without changing legacy
endpoint defaults.
"""

from __future__ import annotations

from dataclasses import MISSING, dataclass, field, replace
from typing import Dict, List, Optional, Sequence, Union

import numpy as np
import pandas as pd

from ..core.capital_returns import POSITIVE_CAPITAL_PREFIX, capital_prefix_returns
from ..core.funding_clock import LEGACY_PORTFOLIO_FUNDING_RATE
from ..core.engine import _engine_portfolio, _engine_portfolio_equity_sizing
from ..core.constraints import QuantityConstraints, build_quantity_constraints, quantize_target_units_matrix
from ..core.portfolio_validation import validate_portfolio_configuration
from ..core.portfolio import (
    NATIVE_PORTFOLIO_SUPPORTED_SIZING_MODES,
    PortfolioDomainSpec,
    normalize_portfolio_mode,
    normalize_portfolio_sizing_mode,
    validate_portfolio_result_contract,
)
from ..core.preprocessor import (
    PreparedMarketArrays,
    align_portfolio_prices,
    align_series,
    build_market_arrays,
    build_tradable_matrix,
    build_signal_matrix,
    market_data_signature,
    prepare_funding,
    validate_datetime,
)
from ..core.results import BacktestResultV2, BacktestScalarScoreResult
from ..core.schema import AccountConfig
from ..core.schema import ExecutionConfig, InstrumentSpec
from ..sizing.fast import scale_signal_notional_matrix
from . import portfolio_reports as _portfolio_reports
from .numba_portfolio_observation import observe_numba_portfolio_backend, activate_numba_portfolio


@dataclass(frozen=True)
class NativePortfolioConfig:
    account: AccountConfig
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)
    fee_rate: float = 0.0
    use_funding: bool = True
    report_level: str = "full"

    def __post_init__(self) -> None:
        if not np.isfinite(self.fee_rate) or float(self.fee_rate) < 0.0:
            raise ValueError("fee_rate must be >= 0")
        validate_portfolio_configuration(self.account, self.execution)
        object.__setattr__(self, "report_level", _normalize_report_level(self.report_level))


class NativePortfolioBackend:
    """
    Explicit native portfolio backend for multi-symbol position matrices.

    `fee_rate` is interpreted as a canonical one-way rate inside this backend.
    Legacy round-trip `fee` compatibility is handled only at facade boundaries.
    """

    def __init__(self, config: NativePortfolioConfig):
        self.config = config

    @observe_numba_portfolio_backend
    def run_signals(
        self,
        positions: Optional[Dict[str, pd.Series]],
        closes: Optional[Dict[str, pd.Series]],
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        *,
        mode: str = "longshort",
        alloc_per_trade: Union[float, Dict[str, float]] = 100_000.0,
        contract_size: Union[float, Dict[str, float], None] = 1.0,
        hedge_type: str = "signal_notional",
        funding_rate: Union[float, Dict[str, float], pd.Series, None] = MISSING,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        maintenance_ratio: Optional[float] = None,
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        symbols: Optional[Sequence[str]] = None,
        use_pyramiding: bool = True,
        asset_type: str = "crypto",
        betas: Optional[Union[float, Dict[str, float]]] = None,
        risk_lookback: int = 60,
        market_arrays: Optional[PreparedMarketArrays] = None,
        raw_signal_matrix: Optional[np.ndarray] = None,
        instruments: Optional[Union[Dict[str, InstrumentSpec], List[InstrumentSpec]]] = None,
        qty_step: Optional[Union[float, Dict[str, float]]] = None,
        lot_size: Optional[Union[float, Dict[str, float]]] = None,
        slot_size: Optional[Union[float, Dict[str, float]]] = None,
        min_qty: Optional[Union[float, Dict[str, float]]] = None,
        min_notional: Optional[Union[float, Dict[str, float]]] = None,
        report_level: Optional[str] = None,
        _scalar_score_trading_days: Optional[int] = None,
    ) -> Union[BacktestResultV2, BacktestScalarScoreResult]:
        portfolio_work = activate_numba_portfolio()
        idx = validate_datetime(datetime_index)
        if positions is None and raw_signal_matrix is None:
            raise ValueError("positions or raw_signal_matrix is required")
        if closes is None and market_arrays is None:
            raise ValueError("closes or prepared portfolio market arrays are required")
        if symbols is None:
            symbols = positions if positions is not None else closes if closes is not None else market_arrays.symbols
        symbol_list = list(symbols)
        if positions is not None and set(symbol_list) != set(positions):
            raise ValueError("symbols and positions must contain the same keys")
        if closes is not None and set(symbol_list) != set(closes):
            raise ValueError("symbols and closes must contain the same keys")

        portfolio_mode = normalize_portfolio_mode(mode)
        sizing_mode = normalize_portfolio_sizing_mode(hedge_type)
        if sizing_mode not in NATIVE_PORTFOLIO_SUPPORTED_SIZING_MODES:
            raise NotImplementedError(
                f"native_portfolio does not yet support equity-dependent sizing mode {hedge_type!r}"
            )

        if market_arrays is None:
            market = self.prepare_market_arrays(
                datetime_index=idx,
                closes=closes,
                highs=highs,
                lows=lows,
                funding_rate=0.0 if funding_rate is MISSING else funding_rate,
                symbols=symbol_list,
            )
        else:
            market = self._bound_market_arrays(market_arrays, idx, symbol_list, closes, highs, lows, funding_rate)

        if raw_signal_matrix is None:
            pos_dict = align_series(positions, symbol_list, idx, fill_val=0.0)
            raw_signals = build_signal_matrix(symbol_list, idx, pos_dict)
        else:
            raw_signals = np.ascontiguousarray(raw_signal_matrix, dtype=np.float64)
            if raw_signals.shape != market.closes.shape:
                raise ValueError("raw_signal_matrix shape does not match prepared market arrays")
        if not np.isfinite(raw_signals).all():
            if np.isinf(raw_signals).any():
                raise ValueError("portfolio positions must be finite")
            raw_signals = np.where(np.isnan(raw_signals), 0., raw_signals)

        if contract_size is None:
            contract_size = 1.0 if asset_type.lower() == "crypto" else 100.0
        cs_arr = self._per_symbol_array(contract_size, symbol_list, default=1.0)
        constraints = build_quantity_constraints(
            symbol_list,
            instruments=instruments,
            qty_step=qty_step,
            lot_size=lot_size,
            slot_size=slot_size,
            min_qty=min_qty,
            min_notional=min_notional,
        )
        constraints = QuantityConstraints(
            constraints.symbols, constraints.qty_step, constraints.min_qty,
            np.maximum(constraints.min_notional, self.config.execution.min_order_notional),
        )
        lev_arr = self._per_symbol_array(
            self.config.account.leverage if leverage is None else leverage,
            symbol_list,
            default=self.config.account.leverage,
        )
        alloc_arr = self._per_symbol_array(alloc_per_trade, symbol_list, default=100_000.0)
        maint_ratio = self.config.account.maintenance_ratio if maintenance_ratio is None else float(maintenance_ratio)
        if np.any(cs_arr <= 0.0) or np.any(lev_arr <= 0.0) or np.any(alloc_arr < 0.0):
            raise ValueError("contract_size/leverage must be positive and allocation nonnegative")
        if not np.isfinite(maint_ratio) or maint_ratio < 0.0:
            raise ValueError("maintenance_ratio must be finite and nonnegative")

        beta_arr = self._per_symbol_array(betas, symbol_list, default=1.0)
        tradable_mask = market.portfolio_tradable
        risk_vol = self._risk_volatility_matrix(market.closes, lookback=int(risk_lookback))
        inv_vol = np.divide(1.0, risk_vol, out=np.zeros_like(risk_vol), where=risk_vol > 0.0)
        equity_aware = sizing_mode in {"%_equity", "target_weight", "gross_exposure", "net_exposure"}
        slippage_rate = float(self.config.execution.slippage_rate)
        level = _normalize_report_level(self.config.report_level if report_level is None else report_level)
        funding_paid = np.zeros(len(idx), dtype=np.float64) if _scalar_score_trading_days is None else None
        attribution = (np.zeros((len(idx), len(symbol_list), 4), dtype=np.float64)
                       if _scalar_score_trading_days is None and level in {"full", "standard"} else None)
        rebalance_reasons = (np.empty(len(idx), dtype=np.int8)
                             if _scalar_score_trading_days is None and level == "full" else None)
        if portfolio_work is not None:
            portfolio_work.configure(timestamps_ns=idx.as_unit('ns').asi8, symbols=tuple(symbol_list),
                output_kind='full_result' if _scalar_score_trading_days is None else 'scalar_score',
                trading_days=_scalar_score_trading_days, base_currency=self.config.account.base_currency,
                report_level=level, asset_type=asset_type, sizing_mode=sizing_mode,
                portfolio_mode=portfolio_mode, caller_contract='native_portfolio_v1')

        if equity_aware:
            kernel = (_engine_portfolio_equity_sizing if portfolio_work is None else
                      portfolio_work.kernel(_engine_portfolio_equity_sizing, kind='equity'))
            (
                equity_arr,
                target_units,
                pos_arr,
                sym_pnl_arr,
                fee_arr,
                slippage_arr,
                turnover_arr,
                liq_flag,
                liq_idx,
            ) = kernel(
                n_bars=len(idx),
                n_syms=len(symbol_list),
                highs=market.highs,
                lows=market.lows,
                closes=market.closes,
                raw_signals=raw_signals,
                funding_rates=market.funding,
                is_funding_bar=market.is_funding_bar,
                init_capital=self.config.account.initial_capital,
                leverages=lev_arr,
                maint_ratio=maint_ratio,
                fee_rate=float(self.config.fee_rate),
                slippage_rate=slippage_rate,
                contract_sizes=cs_arr,
                use_funding=bool(self.config.use_funding),
                allocs=alloc_arr,
                sizing_mode_id=self._sizing_mode_id(sizing_mode),
                portfolio_mode_id=self._portfolio_mode_id(portfolio_mode),
                use_pyramiding=bool(use_pyramiding),
                exposure_scalar=float(np.mean(alloc_arr)) if len(alloc_arr) else 1.0,
                beta=beta_arr,
                inv_vol=inv_vol,
                qty_steps=constraints.qty_step,
                min_qtys=constraints.min_qty,
                min_notionals=constraints.min_notional,
                tradable=tradable_mask,
                funding_paid=funding_paid,
                attribution=attribution,
                rebalance_reasons=rebalance_reasons,
            )
        else:
            target_units = self._scale_target_units(
                sizing_mode=sizing_mode,
                raw_signals=raw_signals,
                closes=market.closes,
                alloc_arr=alloc_arr,
                contract_sizes=cs_arr,
                use_pyramiding=use_pyramiding,
                tradable=tradable_mask,
            )
            target_units = self._apply_mode(
                mode=portfolio_mode,
                target_units=target_units,
                closes=market.closes,
                contract_sizes=cs_arr,
                betas=beta_arr,
                risk_vol=risk_vol,
            )
            target_units = quantize_target_units_matrix(target_units, market.closes, cs_arr, constraints, check_minima=False)
            kernel = (_engine_portfolio if portfolio_work is None else
                      portfolio_work.kernel(_engine_portfolio, kind='fixed'))

            (
                equity_arr,
                pos_arr,
                sym_pnl_arr,
                fee_arr,
                slippage_arr,
                turnover_arr,
                liq_flag,
                liq_idx,
            ) = kernel(
                n_bars=len(idx),
                n_syms=len(symbol_list),
                highs=market.highs,
                lows=market.lows,
                closes=market.closes,
                target_pos=target_units,
                funding_rates=market.funding,
                is_funding_bar=market.is_funding_bar,
                init_capital=self.config.account.initial_capital,
                leverages=lev_arr,
                maint_ratio=maint_ratio,
                fee_rate=float(self.config.fee_rate),
                slippage_rate=slippage_rate,
                contract_sizes=cs_arr,
                use_funding=bool(self.config.use_funding),
                tradable=tradable_mask,
                market_neutral=portfolio_mode == "market_neutral",
                qty_steps=constraints.qty_step,
                min_qtys=constraints.min_qty,
                min_notionals=constraints.min_notional,
                funding_paid=funding_paid,
                attribution=attribution,
                rebalance_reasons=rebalance_reasons,
            )

        if _scalar_score_trading_days is not None:
            from ..metrics.performance import compute_performance_metrics

            metrics = compute_performance_metrics(
                timestamps=idx,
                equity=equity_arr,
                returns=capital_prefix_returns(equity_arr),
                positions=pos_arr,
                symbols=symbol_list,
                initial_capital=float(self.config.account.initial_capital),
                liquidated=bool(liq_flag),
                trading_days=int(_scalar_score_trading_days),
                return_contract=POSITIVE_CAPITAL_PREFIX,
            )
            final_positions = (
                np.asarray(pos_arr[-1], dtype=np.float64).copy()
                if len(pos_arr)
                else np.zeros(len(symbol_list), dtype=np.float64)
            )
            return BacktestScalarScoreResult(
                final_equity=float(equity_arr[-1]),
                final_positions=final_positions,
                metrics=metrics,
                liquidated=bool(liq_flag),
                liquidation_bar=int(liq_idx),
                metadata={
                    "backend": "native_portfolio",
                    "planning_authority": "python_portfolio_planner_v1",
                    "execution_authority": "numba_native_portfolio_v1",
                    "rust_shared_portfolio_route": "not_requested",
                    "score_scalar": True,
                    "score_pandas_materialized": False,
                    "trading_days": int(_scalar_score_trading_days),
                    "return_contract": POSITIVE_CAPITAL_PREFIX,
                    **({'allocation_contract':'beta_neutral_two_sided_v2'} if portfolio_mode=='beta_neutral' else {}),
                },
            )

        result = self._build_result(
            idx=idx,
            symbol_list=symbol_list,
            closes_m=market.closes,
            target_m=target_units,
            pos_arr=pos_arr,
            sym_pnl_arr=sym_pnl_arr,
            funding_m=market.funding,
            is_funding_bar=market.is_funding_bar,
            equity_arr=equity_arr,
            fee_arr=fee_arr,
            slippage_arr=slippage_arr,
            turnover_arr=turnover_arr,
            contract_sizes=cs_arr,
            leverages=lev_arr,
            betas=beta_arr,
            risk_vol=risk_vol,
            mode=portfolio_mode,
            hedge_type=sizing_mode,
            asset_type=asset_type,
            maintenance_ratio=maint_ratio,
            liquidated=bool(liq_flag),
            liquidation_bar=int(liq_idx),
            quantity_constraints=constraints.as_dict(),
            tradable_mask=tradable_mask,
            report_level=self.config.report_level if report_level is None else report_level,
            funding_paid=funding_paid,
            attribution=attribution,
            rebalance_reasons=rebalance_reasons,
        )
        spec = PortfolioDomainSpec(mode=portfolio_mode, sizing_mode=sizing_mode)
        if result.metadata.get("report_level") == "minimal":
            result.metadata["portfolio_contract_report"] = {
                "status": "skipped",
                "passed": None,
                "reason": "report_level='minimal' omits heavy audit reports; rerun with report_level='full' for contract validation",
                "spec": {"mode": portfolio_mode, "sizing_mode": sizing_mode},
            }
        else:
            result.metadata["portfolio_contract_report"] = validate_portfolio_result_contract(result, spec, tolerance=1e-8)
        return result

    def score_signals(self, *, trading_days: int = 365, **kwargs) -> BacktestScalarScoreResult:
        """Run the portfolio accounting kernel and retain scalar metrics only."""
        result = self.run_signals(
            **kwargs,
            _scalar_score_trading_days=int(trading_days),
        )
        if not isinstance(result, BacktestScalarScoreResult):  # pragma: no cover - guarded above
            raise RuntimeError("native_portfolio scalar score unexpectedly materialized a public result")
        return result

    def prepare_market_arrays(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Union[float, Dict[str, float], pd.Series, None] = 0.0,
        symbols: Optional[Sequence[str]] = None,
    ) -> PreparedMarketArrays:
        """
        Normalize portfolio market data once for WFO/service loops.

        The snapshot owns prices, funding and permissions to trade. It can be
        reused on its exact calendar with `closes=None` in `run_signals`.
        """
        idx = validate_datetime(datetime_index).copy(deep=True)
        symbol_list = list(symbols) if symbols is not None else list(closes.keys())
        close_dict, high_dict, low_dict, observed = align_portfolio_prices(closes, highs, lows, symbol_list, idx)
        policy = self._market_policy()
        if funding_rate is None:
            funding_rate = LEGACY_PORTFOLIO_FUNDING_RATE
        funding_dict = prepare_funding(funding_rate if policy[0] else 0.0, symbol_list, idx)
        market = build_market_arrays(symbol_list, idx, close_dict, high_dict, low_dict, funding_dict)
        tradable = self._tradable_matrix(
            closes=observed, idx=idx, symbols=symbol_list, market=market, max_stale_bars=policy[1],
        )
        tradable.setflags(write=False)
        return replace(market, portfolio_tradable=tradable, portfolio_policy=policy)

    def _market_policy(self) -> tuple[bool, int]:
        max_stale_bars = int(self.config.account.metadata.get("portfolio_max_stale_bars", 0))
        return bool(self.config.use_funding), max(0, max_stale_bars)

    def _bound_market_arrays(self, market, idx, symbols, closes, highs, lows, funding_rate):
        if market.signature != market_data_signature(idx, symbols) or not market.idx.equals(idx):
            raise ValueError("prepared market arrays do not match datetime_index/symbols")
        if market.portfolio_tradable is None or market.portfolio_policy != self._market_policy():
            raise ValueError("prepared portfolio market arrays do not match the funding/tradability policy")
        if closes is None:
            if highs is not None or lows is not None or funding_rate is not MISSING:
                raise ValueError("raw market inputs require closes alongside the prepared portfolio snapshot")
            return market

        current = self.prepare_market_arrays(
            idx, closes, highs, lows, 0.0 if funding_rate is MISSING else funding_rate, symbols,
        )
        comparisons = ["closes", "portfolio_tradable"]
        if highs is not None:
            comparisons.append("highs")
        if lows is not None:
            comparisons.append("lows")
        if funding_rate is not MISSING:
            comparisons.append("funding")
        for name in comparisons:
            if not np.array_equal(getattr(market, name), getattr(current, name), equal_nan=True):
                raise ValueError(f"prepared market arrays do not match supplied {name}")
        return market

    @staticmethod
    def prepare_signal_matrix(
        positions: Dict[str, pd.Series],
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        symbols: Sequence[str],
    ) -> np.ndarray:
        """
        Normalize a portfolio signal matrix once when replaying prepared data.
        """
        idx = validate_datetime(datetime_index)
        symbol_list = list(symbols)
        if set(symbol_list) != set(positions.keys()):
            raise ValueError("symbols and positions must contain the same keys")
        pos_dict = align_series(positions, symbol_list, idx, fill_val=0.0)
        return build_signal_matrix(symbol_list, idx, pos_dict)

    @staticmethod
    def _scale_target_units(
        *,
        sizing_mode: str,
        raw_signals: np.ndarray,
        closes: np.ndarray,
        alloc_arr: np.ndarray,
        contract_sizes: np.ndarray,
        use_pyramiding: bool,
        tradable: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        if sizing_mode in ("signal_notional", "signal"):
            return scale_signal_notional_matrix(
                raw_signals, closes, alloc_arr,
                use_pyramiding=use_pyramiding, contract_sizes=contract_sizes, tradable=tradable,
                first_executable_bar=1,
            )

        sig = raw_signals if use_pyramiding else np.sign(raw_signals)
        denom = closes * contract_sizes.reshape(1, -1)

        if sizing_mode == "notional":
            notionals = sig * alloc_arr.reshape(1, -1)
            return np.ascontiguousarray(
                np.divide(notionals, denom, out=np.zeros_like(raw_signals, dtype=np.float64), where=denom != 0.0),
                dtype=np.float64,
            )

        if sizing_mode == "unit":
            eligible = np.isfinite(denom) & (denom > 0.)
            if tradable is not None:
                eligible &= tradable
            first = eligible.argmax(axis=0)
            first_denom = denom[first, np.arange(denom.shape[1])]
            scale = np.divide(
                alloc_arr,
                first_denom,
                out=np.zeros_like(alloc_arr),
                where=eligible.any(axis=0),
            )
            anchored = np.arange(len(sig))[:, None] >= first
            return np.ascontiguousarray(np.where(anchored, sig * scale, 0.), dtype=np.float64)

        if sizing_mode == "target_units":
            return np.ascontiguousarray(raw_signals, dtype=np.float64)

        if sizing_mode == "target_notional":
            return np.ascontiguousarray(
                np.divide(raw_signals, denom, out=np.zeros_like(raw_signals, dtype=np.float64), where=denom != 0.0),
                dtype=np.float64,
            )

        if sizing_mode == "fixed_notional":
            notionals = sig * alloc_arr.reshape(1, -1)
            return np.ascontiguousarray(
                np.divide(notionals, denom, out=np.zeros_like(raw_signals, dtype=np.float64), where=denom != 0.0),
                dtype=np.float64,
            )

        raise NotImplementedError(f"native_portfolio sizing mode {sizing_mode!r} is not vectorized")

    @staticmethod
    def _apply_mode(
        *,
        mode: str,
        target_units: np.ndarray,
        closes: np.ndarray,
        contract_sizes: np.ndarray,
        betas: np.ndarray,
        risk_vol: np.ndarray,
    ) -> np.ndarray:
        out = np.array(target_units, dtype=np.float64, copy=True, order="C")
        notional = out * closes * contract_sizes.reshape(1, -1)

        if mode == "market_neutral":
            long_sum = np.where(notional > 0.0, notional, 0.0).sum(axis=1)
            short_sum = np.where(notional < 0.0, -notional, 0.0).sum(axis=1)
            target = (long_sum + short_sum) / 2.0
            valid = (long_sum > 0.0) & (short_sum > 0.0)
            long_scale = np.divide(target, long_sum, out=np.zeros_like(target), where=valid)
            short_scale = np.divide(target, short_sum, out=np.zeros_like(target), where=valid)
            out = np.where(
                notional > 0.0,
                out * long_scale.reshape(-1, 1),
                np.where(notional < 0.0, out * short_scale.reshape(-1, 1), 0.0),
            )
        elif mode == "directional":
            dominant = np.abs(notional).argmax(axis=1)
            mask = np.zeros_like(out, dtype=bool)
            mask[np.arange(out.shape[0]), dominant] = True
            out = np.where(mask, out, 0.0)
            out = np.where(np.abs(notional).sum(axis=1).reshape(-1, 1) > 0.0, out, 0.0)
        elif mode == "equal_weight":
            active = (notional != 0.0).sum(axis=1)
            gross = np.abs(notional).sum(axis=1)
            target_abs = np.divide(gross, active, out=np.zeros_like(gross), where=active != 0)
            denom = closes * contract_sizes.reshape(1, -1)
            out = np.sign(notional) * np.divide(
                target_abs.reshape(-1, 1),
                denom,
                out=np.zeros_like(out),
                where=denom != 0.0,
            )
        elif mode == "risk_parity":
            gross = np.abs(notional).sum(axis=1)
            inv_vol = np.divide(1.0, risk_vol, out=np.zeros_like(risk_vol), where=risk_vol > 0.0)
            active_inv = np.where(notional != 0.0, inv_vol, 0.0)
            denom_inv = active_inv.sum(axis=1)
            target_abs = np.divide(gross.reshape(-1, 1) * active_inv, denom_inv.reshape(-1, 1), out=np.zeros_like(out), where=denom_inv.reshape(-1, 1) != 0.0)
            denom = closes * contract_sizes.reshape(1, -1)
            out = np.sign(notional) * np.divide(target_abs, denom, out=np.zeros_like(out), where=denom != 0.0)
        elif mode == "beta_neutral":
            beta_notional = notional * betas.reshape(1, -1)
            long_beta = np.where(beta_notional > 0.0, beta_notional, 0.0).sum(axis=1)
            short_beta = np.where(beta_notional < 0.0, -beta_notional, 0.0).sum(axis=1)
            target = (long_beta + short_beta) / 2.0
            valid = (long_beta > 0.0) & (short_beta > 0.0)
            long_scale = np.divide(target, long_beta, out=np.zeros_like(target), where=valid)
            short_scale = np.divide(target, short_beta, out=np.zeros_like(target), where=valid)
            out = np.where(
                beta_notional > 0.0,
                out * long_scale.reshape(-1, 1),
                np.where(beta_notional < 0.0, out * short_scale.reshape(-1, 1), out),
            )
            # Match the equity-sizing kernel's existing two-pole rule. A
            # zero-beta leg is retained only when that rebalance is feasible.
            out = np.where(valid.reshape(-1,1),out,0.0)

        return np.ascontiguousarray(out, dtype=np.float64)

    def _build_result(
        self,
        *,
        idx: pd.DatetimeIndex,
        symbol_list: List[str],
        closes_m: np.ndarray,
        target_m: np.ndarray,
        pos_arr: np.ndarray,
        sym_pnl_arr: np.ndarray,
        funding_m: np.ndarray,
        is_funding_bar: np.ndarray,
        equity_arr: np.ndarray,
        fee_arr: np.ndarray,
        slippage_arr: np.ndarray,
        turnover_arr: np.ndarray,
        contract_sizes: np.ndarray,
        leverages: np.ndarray,
        betas: np.ndarray,
        risk_vol: np.ndarray,
        mode: str,
        hedge_type: str,
        asset_type: str,
        maintenance_ratio: float,
        liquidated: bool,
        liquidation_bar: int,
        quantity_constraints: Dict[str, Dict[str, float]],
        tradable_mask: np.ndarray,
        report_level: str,
        funding_paid: np.ndarray,
        attribution: Optional[np.ndarray] = None,
        rebalance_reasons: Optional[np.ndarray] = None,
    ) -> BacktestResultV2:
        level = _normalize_report_level(report_level)
        equity = pd.Series(equity_arr, index=idx, name="equity")
        target_units_report = pd.DataFrame(target_m, index=idx, columns=symbol_list, copy=False)
        accepted_units_report = pd.DataFrame(pos_arr, index=idx, columns=symbol_list, copy=False)
        cs_row = contract_sizes.reshape(1, -1)
        target_notional_arr = target_m * closes_m * cs_row
        accepted_notional_arr = pos_arr * closes_m * cs_row
        target_notional = pd.DataFrame(target_notional_arr, index=idx, columns=symbol_list, copy=False)
        accepted_notional = pd.DataFrame(accepted_notional_arr, index=idx, columns=symbol_list, copy=False)

        positions = pd.DataFrame(pos_arr, index=idx, columns=[f"Position_{s}" for s in symbol_list], copy=False)
        closes = pd.DataFrame(closes_m, index=idx, columns=[f"Close_{s}" for s in symbol_list], copy=False)
        fees = pd.Series(fee_arr, index=idx, name="fees")
        slippage = pd.Series(slippage_arr, index=idx, name="slippage")
        turnover = pd.Series(turnover_arr, index=idx, name="turnover")
        funding_cost_arr = funding_paid
        abs_accepted = np.abs(accepted_notional_arr)
        margin = pd.DataFrame(
            {
                "initial_margin": (abs_accepted / leverages.reshape(1, -1)).sum(axis=1),
                "maintenance_margin": abs_accepted.sum(axis=1) * float(maintenance_ratio),
            },
            index=idx,
        )
        diagnostics = pd.DataFrame(
            {
                "turnover": turnover_arr,
                "slippage": slippage_arr,
                "rejected_rebalances": np.abs(target_m - pos_arr).sum(axis=1) > 1e-10,
            },
            index=idx,
        )
        returns_arr = capital_prefix_returns(equity_arr)

        metadata = {
            "backend": "native_portfolio",
            "planning_authority": "python_portfolio_planner_v1",
            "execution_authority": "numba_native_portfolio_v1",
            "rust_shared_portfolio_route": "not_requested",
            "mode": mode,
            "asset_type": asset_type,
            "hedge_type": hedge_type,
            "engine": "native_portfolio_v1",
            "report_level": level,
            "return_contract": POSITIVE_CAPITAL_PREFIX,
            "initial_buying_power": (self.config.account.initial_capital * float(leverages[0])
                                     if np.all(leverages == leverages[0]) else None),
            "funding_rate_unit": "per_event_or_carried_interval_sum",
            "funding_calendar": "utc_8h_events_close_proxy_interval_settlement_v2",
            "account_contract": "linear_gross_cross_netting_close_v2",
            "liquidation_contract": "simultaneous_adverse_ohlc_zero_equity_legacy",
            **_portfolio_reports._insolvency_metadata(equity_arr, maintenance_ratio),
            "position_mode": "netting",
            "margin_mode": "cross",
            "leverage_by_symbol": dict(zip(symbol_list, leverages.tolist())),
            "quantity_minimum_policy": "increasing_delta_order_reduce_exempt_v2",
            "target_units_report": target_units_report,
            "accepted_units_report": accepted_units_report,
            "beta": {s: float(betas[j]) for j, s in enumerate(symbol_list)},
            **({'allocation_contract':'beta_neutral_two_sided_v2'} if mode=='beta_neutral' else {}),
            "fee_series": fees,
            "turnover_series": turnover,
            "slippage_series": slippage,
            "fee_total": float(np.sum(fee_arr)),
            "slippage_total": float(np.sum(slippage_arr)),
            "turnover_total": float(np.sum(turnover_arr)),
            "fee_rate_oneway": float(self.config.fee_rate),
            "canonical_one_way_fee_rate": float(self.config.fee_rate),
            "slippage_bps": float(self.config.execution.slippage_bps),
            "contract_size": {s: float(contract_sizes[j]) for j, s in enumerate(symbol_list)},
            "quantity_constraints": quantity_constraints,
        }
        omitted = []
        if level in {"full", "standard"}:
            funding_rates = pd.DataFrame(funding_m, index=idx, columns=symbol_list, copy=False)
            exposure_report = self._build_exposure_report(
                accepted_notional_arr=accepted_notional_arr,
                target_notional_arr=target_notional_arr,
                equity_arr=equity_arr,
                idx=idx,
                leverages=leverages,
                maintenance_ratio=maintenance_ratio,
                betas=betas,
            )
            symbol_pnl_report = self._build_symbol_pnl_report(
                idx=idx,
                symbols=symbol_list,
                accepted_units_arr=pos_arr,
                closes_arr=closes_m,
                funding_rates_arr=funding_m,
                is_funding_bar=is_funding_bar,
                contract_sizes=contract_sizes,
                fee_arr=fee_arr,
                slippage_arr=slippage_arr,
                attribution=attribution,
            )
            metadata.update(
                {
                    "target_notional_report": target_notional,
                    "accepted_notional_report": accepted_notional,
                    "exposure_report": exposure_report,
                    "funding_rates_report": funding_rates,
                    "symbol_pnl_report": symbol_pnl_report,
                }
            )
            if level == "full":
                risk_vol_report = pd.DataFrame(risk_vol, index=idx, columns=symbol_list, copy=False)
                risk_contribution_report = pd.DataFrame(np.abs(accepted_notional_arr) * risk_vol, index=idx, columns=symbol_list, copy=False)
                exposure_report.attrs["risk_contribution_report"] = risk_contribution_report
                rebalance_report = self._build_rebalance_report(
                    idx=idx,
                    symbols=symbol_list,
                    target_units_arr=target_m,
                    accepted_units_arr=pos_arr,
                    closes_arr=closes_m,
                    contract_sizes=contract_sizes,
                    rebalance_reasons=rebalance_reasons,
                )
                reconciliation_report = self._build_reconciliation_report(
                    initial_capital=float(self.config.account.initial_capital),
                    equity_arr=equity_arr,
                    fee_arr=fee_arr,
                    slippage_arr=slippage_arr,
                    turnover_arr=turnover_arr,
                    positions=positions,
                    target_units_report=target_units_report,
                    accepted_units_report=accepted_units_report,
                    symbol_pnl_report=symbol_pnl_report,
                )
                metadata.update(
                    {
                        "risk_volatility_report": risk_vol_report,
                        "risk_contribution_report": risk_contribution_report,
                        "kernel_symbol_pnl": pd.DataFrame(sym_pnl_arr, index=idx, columns=symbol_list, copy=False),
                        "rebalance_report": rebalance_report,
                        "portfolio_reconciliation_report": reconciliation_report,
                    }
                )
            else:
                omitted.extend(["risk_volatility_report", "risk_contribution_report", "kernel_symbol_pnl", "rebalance_report", "portfolio_reconciliation_report"])
        else:
            omitted.extend(
                [
                    "target_notional_report",
                    "accepted_notional_report",
                    "exposure_report",
                    "funding_rates_report",
                    "risk_volatility_report",
                    "risk_contribution_report",
                    "symbol_pnl_report",
                    "kernel_symbol_pnl",
                    "rebalance_report",
                    "portfolio_reconciliation_report",
                ]
            )
        metadata["reports_omitted"] = tuple(omitted)

        return BacktestResultV2(
            equity=equity,
            returns=pd.Series(returns_arr, index=idx, name="returns"),
            positions=positions,
            closes=closes,
            symbols=symbol_list,
            initial_capital=self.config.account.initial_capital,
            leverage=float(np.mean(leverages)),
            liquidated=liquidated,
            liquidation_bar=liquidation_bar,
            fees=fees,
            funding=pd.Series(funding_cost_arr, index=idx, name="funding"),
            margin=margin,
            diagnostics=diagnostics,
            metadata=metadata,
        )

    _build_symbol_pnl_report = staticmethod(_portfolio_reports._build_symbol_pnl_report)
    _build_exposure_report = staticmethod(_portfolio_reports._build_exposure_report)
    _build_rebalance_report = staticmethod(_portfolio_reports._build_rebalance_report)
    _build_reconciliation_report = staticmethod(_portfolio_reports._build_reconciliation_report)

    @staticmethod
    def _per_symbol_array(value, symbols: List[str], default: float) -> np.ndarray:
        if value is None:
            out = np.full(len(symbols), float(default), dtype=np.float64)
        elif isinstance(value, dict):
            out = np.array([float(value.get(symbol, default)) for symbol in symbols], dtype=np.float64)
        else:
            out = np.full(len(symbols), float(value), dtype=np.float64)
        if not np.isfinite(out).all():
            raise ValueError("per-symbol financial configuration must be finite")
        return out

    @staticmethod
    def _risk_volatility_matrix(closes: np.ndarray, lookback: int) -> np.ndarray:
        frame = pd.DataFrame(closes).where(lambda x: x > 0.0)
        returns = np.log(frame).diff()
        window = max(2, int(lookback))
        vol = returns.rolling(window, min_periods=window).std()
        arr = vol.to_numpy(dtype=np.float64)
        arr[~np.isfinite(arr)] = 0.0
        arr[arr <= 0.0] = 0.0
        return np.ascontiguousarray(arr, dtype=np.float64)

    @staticmethod
    def _tradable_matrix(
        *,
        closes: Dict[str, pd.Series],
        idx: pd.DatetimeIndex,
        symbols: Sequence[str],
        market: PreparedMarketArrays,
        max_stale_bars: int = 0,
    ) -> np.ndarray:
        return build_tradable_matrix(closes, idx, symbols, market.closes, max_stale_bars=max_stale_bars)

    @staticmethod
    def _sizing_mode_id(sizing_mode: str) -> int:
        mapping = {"%_equity": 0, "target_weight": 1, "gross_exposure": 2, "net_exposure": 3}
        return mapping[sizing_mode]

    @staticmethod
    def _portfolio_mode_id(mode: str) -> int:
        mapping = {
            "longshort": 0,
            "market_neutral": 1,
            "directional": 2,
            "equal_weight": 3,
            "risk_parity": 4,
            "beta_neutral": 5,
        }
        return mapping[mode]


def _normalize_report_level(report_level: str) -> str:
    level = str(report_level or "full").lower().strip()
    aliases = {
        "audit": "full",
        "complete": "full",
        "default": "full",
        "lite": "standard",
        "light": "minimal",
        "optimizer": "minimal",
        "scoring": "minimal",
    }
    level = aliases.get(level, level)
    if level not in {"full", "standard", "minimal"}:
        raise ValueError("report_level must be one of 'full', 'standard', or 'minimal'")
    return level
