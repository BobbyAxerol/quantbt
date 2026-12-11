"""
NautilusTrader backend adapter.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_DOWN
from math import isfinite
from typing import Dict, List, Optional, Sequence

import pandas as pd

from ...core.orders import OrderIntent
from ...core.preprocessor import reindex_series_asof
from ...core.results import BacktestResultV2
from ...core.schema import OrderSide, OrderType, TimeInForce
from ...core.structured_orders import oco_scope, validate_structured_oco_entries
from ._dependency import require_nautilus
from .instruments import ensure_utc_ohlcv, make_binance_perpetual, require_distinct_binance_perpetuals, timeframe_to_nautilus
from .package_admission import (
    NativeImmediateDepth, bind_legacy_bracket_parents, prepare_package_quantities,
    projected_conditional_immediate, require_best_effort_arbitrage_policy, require_legacy_bracket_clock,
)
from .reports import result_from_nautilus_reports
from .execution_facts import NautilusExecutionRecorder,attach_error_prefix,finish_native_engine


@dataclass(frozen=True)
class NautilusBackendConfig:
    instrument_id: str = "BTCUSDT-PERP.BINANCE"
    timeframe: str = "1h"
    starting_balance: float = 10_000.0
    trade_notional: float = 1_000.0
    sizing_mode: str = "signal_notional"
    use_pyramiding: bool = True
    strategy_id: str = "QuantBT-001"
    trader_id: str = "BACKTESTER-001"
    log_level: str = "ERROR"
    bypass_logging: bool = True
    bypass_risk: bool = False
    close_positions_on_stop: bool = False
    force_flat_on_stop: Optional[bool] = None
    use_test_instrument: bool = True
    metadata: Dict = field(default_factory=dict)
    execution_profile: object = None
    leverage: float = 1.

    def __post_init__(self) -> None:
        if self.execution_profile is not None:
            from ...core.nautilus_liquidity import is_native_candle_profile
            if not is_native_candle_profile(self.execution_profile):raise TypeError('typed native candle profile required')
            if self.close_positions_on_stop or self.force_flat_on_stop:
                raise ValueError('native candle profile retains open inventory at data end; forced post-data close is unsupported')
            import math
            if not math.isfinite(self.leverage) or self.leverage<1.:
                raise ValueError('positive native leverage at least1 required')
        if self.force_flat_on_stop is not None:
            object.__setattr__(self, "close_positions_on_stop", bool(self.force_flat_on_stop))
        if self.starting_balance <= 0.0:
            raise ValueError("starting_balance must be > 0")
        if self.trade_notional < 0.0:
            raise ValueError("trade_notional must be >= 0")
        sizing = self.sizing_mode.lower().strip()
        if sizing in ("dca_ladder", "dca"):
            raise NotImplementedError(
                "Use QuantBTEndpoint.nautilus_dca_grid(...) for DCA/grid structured-order validation; "
                "NautilusBackendConfig.sizing_mode is only for signal-series sizing."
            )
        if sizing not in {"signal_notional", "signal", "notional", "unit", "%_equity", "pct_equity"}:
            raise ValueError("sizing_mode must be one of signal_notional, notional, unit, or %_equity")
        if "-" not in self.strategy_id:
            raise ValueError("strategy_id must contain '-' for Nautilus order_id_tag extraction")
        if "-" not in self.trader_id:
            raise ValueError("trader_id must contain '-'")


class NautilusBacktestEngine:
    """
    Optional high-fidelity backend powered by NautilusTrader.

    This adapter is intended as a validation/reference backend. It accepts a
    precomputed scalar signal series and submits market delta orders to reach a
    target notional. Research-scale optimizer runs should prefer native quantbt
    backends.
    """

    def __init__(self, config: NautilusBackendConfig):
        self.config = config

    @staticmethod
    def check_available() -> bool:
        require_nautilus()
        return True

    def run_signal_series(
        self,
        data: pd.DataFrame,
        signal: pd.Series,
        params: Optional[Dict] = None,
    ) -> BacktestResultV2:
        nt = require_nautilus()
        df = ensure_utc_ohlcv(data)
        sig = self._align_signal(signal, df.index)

        engine = nt.BacktestEngine(
            config=nt.BacktestEngineConfig(
                trader_id=nt.TraderId(self.config.trader_id),
                logging=nt.LoggingConfig(
                    log_level=self.config.log_level,
                    bypass_logging=self.config.bypass_logging,
                ),
                risk_engine=nt.RiskEngineConfig(bypass=self.config.bypass_risk),
            )
        )

        instrument = self._make_instrument(nt)
        engine.add_venue(
            venue=nt.BINANCE_VENUE,
            oms_type=nt.OmsType.NETTING,
            account_type=nt.AccountType.MARGIN,
            base_currency=nt.USDT,
            starting_balances=[nt.Money(self.config.starting_balance, nt.USDT)],
            fee_model=nt.MakerTakerFeeModel(),
            bar_execution=True,
        )
        engine.add_instrument(instrument)

        bar_type = nt.BarType.from_str(
            f"{instrument.id}-{timeframe_to_nautilus(self.config.timeframe)}-LAST-EXTERNAL"
        )
        wrangler = nt.BarDataWrangler(bar_type=bar_type, instrument=instrument)
        bars = wrangler.process(df)
        engine.add_data(bars)

        strategy_cls, config_cls = self._make_signal_strategy_classes(nt)
        strategy = strategy_cls(
            config=config_cls(
                strategy_id=self.config.strategy_id,
                instrument_id=str(instrument.id),
                bar_type=str(bar_type),
                trade_notional=Decimal(str(self.config.trade_notional)),
                starting_balance=Decimal(str(self.config.starting_balance)),
                sizing_mode=self.config.sizing_mode,
                use_pyramiding=self.config.use_pyramiding,
                signals={int(ts.value): float(v) for ts, v in sig.items()},
                close_positions_on_stop=self.config.close_positions_on_stop,
                order_id_tag=self.config.strategy_id.rsplit("-", 1)[-1],
            )
        )
        primary_error=None;completed_result=None
        try:
            engine.add_strategy(strategy=strategy)
            engine.run()

            account_report = engine.trader.generate_account_report(nt.BINANCE_VENUE)
            orders_report = engine.trader.generate_orders_report()
            positions_report = engine.trader.generate_positions_report()
            fills_report = None
            if hasattr(engine.trader, "generate_order_fills_report"):
                fills_report = engine.trader.generate_order_fills_report()

            completed_result=result_from_nautilus_reports(
                account_report=account_report,
                orders_report=orders_report,
                fills_report=fills_report,
                positions_report=positions_report,
                symbols=[str(instrument.id)],
                initial_capital=self.config.starting_balance,
                closes={str(instrument.id): df["close"]},
                execution_facts=strategy.execution_recorder.freeze(),
                metadata={
                    "instrument_id": str(instrument.id),
                    "bar_type": str(bar_type),
                    "sizing_mode": self.config.sizing_mode,
                    "trade_notional": self.config.trade_notional,
                    "use_pyramiding": self.config.use_pyramiding,
                    "close_positions_on_stop": self.config.close_positions_on_stop,
                    **self._instrument_constraint_metadata(instrument),
                    **self.config.metadata,
                    **(params or {}),
                    "nautilus_instrument_fees": self._instrument_fee_schedule((instrument,)),
                },
            )
            self.result=completed_result
            return completed_result
        except BaseException as error:
            primary_error=error
            attach_error_prefix(error,engine,strategy,nt.BINANCE_VENUE)
            raise
        finally:
            finish_native_engine(engine,primary_error=primary_error,completed_result=completed_result)

    def run_order_packages(
        self,
        data: Dict[str, pd.DataFrame],
        orders: Sequence[OrderIntent],
        symbols: Optional[Sequence[str]] = None,
        params: Optional[Dict] = None,
        *,
        _valuation_closes: Optional[Dict[str, pd.Series]] = None,
        _resolve_market_targets: bool = False,
        _target_constraints: Optional[Dict[str, Dict[str, float]]] = None,
    ) -> BacktestResultV2:
        """
        Run explicit component package orders through NautilusTrader.

        Explicit orders keep their type and TIF at the declared submission
        timestamps. The returned result exposes raw Nautilus reports plus a
        stable `package_order_map` linking quantbt package intents to symbols,
        target units, and original package metadata.
        """
        symbol_list = list(symbols or data)
        if not symbol_list:
            raise ValueError("symbols are required")
        require_distinct_binance_perpetuals(symbol_list)
        for order in orders:
            policy = order.metadata.get("package_policy")
            if policy is not None:
                require_best_effort_arbitrage_policy(policy)
        if self.config.execution_profile is not None:
            from .owned_candle import run_owned_candle
            self.result=run_owned_candle(self.config,data,orders,symbol_list,params)
            return self.result
        if not orders:
            raise ValueError("run_order_packages requires at least one OrderIntent")
        require_legacy_bracket_clock(orders)
        if any(order.tif is TimeInForce.GTD for order in orders):
            raise NotImplementedError("GTD requires an explicit expiry clock on the native candle route")
        validate_structured_oco_entries(orders)
        legacy_parents = bind_legacy_bracket_parents(orders)
        nt = require_nautilus()
        missing = sorted(set(symbol_list) - set(data.keys()))
        if missing:
            raise ValueError(f"missing Nautilus data for symbols: {missing}")

        frames = {symbol: ensure_utc_ohlcv(data[symbol]) for symbol in symbol_list}
        instruments = {symbol: make_binance_perpetual(symbol, nt) for symbol in symbol_list}
        instrument_ids = {symbol: str(instrument.id) for symbol, instrument in instruments.items()}
        if len(set(instrument_ids.values())) != len(symbol_list):
            raise ValueError("duplicate canonical Nautilus instrument after native resolution")
        if any(order.symbol not in instruments for order in orders):
            raise ValueError("Nautilus package order requires a declared instrument")
        target_constraints = {}
        for symbol, rules in (_target_constraints or {}).items():
            native_step = instruments[symbol].size_increment.as_decimal()
            requested_step = Decimal(str(rules["qty_step"]))
            step = max(native_step, requested_step)
            if requested_step and step % min(native_step, requested_step):
                raise ValueError(f"Nautilus portfolio quantity grid for {symbol!r} is incompatible with the native increment")
            target_constraints[symbol] = (step, Decimal(str(rules["min_qty"])), Decimal(str(rules["min_notional"])))
        quantities = None
        if _resolve_market_targets:
            for order in orders:
                target = order.metadata.get("target_units")
                if (order.order_type is not OrderType.MARKET or order.tif is not TimeInForce.IOC
                        or target is None or not isfinite(float(target))):
                    raise ValueError("close targets require finite units and market IOC intents")
        else:
            quantities = prepare_package_quantities(orders, frames, instruments)
        depth_admission = None
        if any("_native_immediate_depth" in order.metadata or "_native_depth_binding" in order.metadata
               for order in orders):
            depth_admission = NativeImmediateDepth(tuple(orders), frames, instrument_ids)
        package_orders = _orders_payload(
            orders, instrument_ids=instrument_ids, native_quantities=quantities, legacy_parents=legacy_parents,
        )
        bars_by_instrument = {instrument_ids[symbol]: frame.index for symbol, frame in frames.items()}
        for ts_event, payload in package_orders.items():
            timestamp = pd.Timestamp(ts_event, unit="ns", tz="UTC")
            for item in payload:
                calendar = bars_by_instrument.get(item["instrument_id"])
                if calendar is None or timestamp not in calendar:
                    raise ValueError(f"Nautilus order for {item['symbol']!r} needs an observed bar at {timestamp}")
        engine = nt.BacktestEngine(
            config=nt.BacktestEngineConfig(
                trader_id=nt.TraderId(self.config.trader_id),
                logging=nt.LoggingConfig(
                    log_level=self.config.log_level,
                    bypass_logging=self.config.bypass_logging,
                ),
                risk_engine=nt.RiskEngineConfig(bypass=self.config.bypass_risk),
            )
        )

        portfolio_admission = None
        if _resolve_market_targets:
            bar_counts = Counter(
                int(timestamp) for calendar in bars_by_instrument.values()
                for timestamp in calendar.as_unit("ns").asi8 if int(timestamp) in package_orders
            )
            portfolio_admission = (
                bar_counts,
                (params or {}).get("portfolio_mode") == "market_neutral",
                Decimal(str(self.config.leverage)),
                Decimal(str((params or {}).get("portfolio_close_admission", {}).get("maintenance_ratio", 0.0))),
            )
        package_order_map = build_nautilus_package_order_table(orders, instrument_ids=instrument_ids)
        if quantities is not None:
            package_order_map["native_lot_quantity"] = [str(quantity) for quantity in quantities]
        engine.add_venue(
            venue=nt.BINANCE_VENUE,
            oms_type=nt.OmsType.NETTING,
            account_type=nt.AccountType.MARGIN,
            base_currency=nt.USDT,
            starting_balances=[nt.Money(self.config.starting_balance, nt.USDT)],
            fee_model=nt.MakerTakerFeeModel(),
            bar_execution=True,
            **({"default_leverage": Decimal(str(self.config.leverage))} if _resolve_market_targets else {}),
            # A reduction must settle before the portfolio can use the released margin.
            use_message_queue=not _resolve_market_targets and not legacy_parents and depth_admission is None and not any(
                order.metadata.get("depth_status") == "native_lifecycle"
                or (order.reduce_only and order.tif is TimeInForce.FOK)
                or projected_conditional_immediate(order)
                for order in orders
            ),
        )
        for instrument in instruments.values():
            engine.add_instrument(instrument)

        bar_types = {}
        for symbol, instrument in instruments.items():
            bar_type = nt.BarType.from_str(
                f"{instrument.id}-{timeframe_to_nautilus(self.config.timeframe)}-LAST-EXTERNAL"
            )
            wrangler = nt.BarDataWrangler(bar_type=bar_type, instrument=instrument)
            if not frames[symbol].empty:
                engine.add_data(wrangler.process(frames[symbol]))
            bar_types[symbol] = str(bar_type)

        strategy_cls, config_cls = self._make_package_strategy_classes(nt)
        strategy = strategy_cls(
            config=config_cls(
                strategy_id=self.config.strategy_id,
                instrument_ids=[str(instruments[symbol].id) for symbol in symbol_list],
                bar_types=bar_types,
                package_orders=package_orders,
                close_positions_on_stop=self.config.close_positions_on_stop,
                resolve_market_targets=_resolve_market_targets,
            ),
            depth_admission=depth_admission,
            target_constraints=target_constraints,
            portfolio_admission=portfolio_admission,
        )
        primary_error=None;completed_result=None
        try:
            engine.add_strategy(strategy=strategy)
            engine.run()

            if "depth_order_index" in package_order_map:
                submitted = {
                    item["depth_order_index"]: client_id
                    for client_id, item in strategy.order_sources.items() if item["depth_order_index"] is not None
                }
                package_order_map["client_order_id"] = package_order_map["depth_order_index"].map(submitted)
            elif legacy_parents:
                submitted = {
                    item["package_order_index"]: client_id for client_id, item in strategy.order_sources.items()
                }
                package_order_map["client_order_id"] = package_order_map["package_order_index"].map(submitted)
            if legacy_parents or depth_admission is not None:
                submitted_qty = {
                    item["package_order_index"]: item["native_quantity"] for item in strategy.order_sources.values()
                }
                package_order_map["native_submitted_quantity"] = package_order_map["package_order_index"].map(submitted_qty)
            account_report = engine.trader.generate_account_report(nt.BINANCE_VENUE)
            orders_report = engine.trader.generate_orders_report()
            positions_report = engine.trader.generate_positions_report()
            fills_report = None
            if hasattr(engine.trader, "generate_order_fills_report"):
                fills_report = engine.trader.generate_order_fills_report()

            instrument_symbols = [str(instruments[symbol].id) for symbol in symbol_list]
            close_map = {
                instrument_ids[symbol]: frames[symbol]["close"] if _valuation_closes is None else _valuation_closes[symbol]
                for symbol in symbol_list
            }
            completed_result=result_from_nautilus_reports(
                account_report=account_report,
                orders_report=orders_report,
                fills_report=fills_report,
                positions_report=positions_report,
                symbols=instrument_symbols,
                initial_capital=self.config.starting_balance,
                leverage=self.config.leverage if _resolve_market_targets else 1.,
                closes=close_map,
                execution_facts=strategy.execution_recorder.freeze(),
                metadata={
                    "backend": "nautilus",
                    "engine": "nautilus_package_orders",
                    "input_mode": "order_packages",
                    "instrument_id": instrument_symbols[0] if len(instrument_symbols) == 1 else None,
                    "instrument_ids": instrument_symbols,
                    "bar_types": bar_types,
                    "sizing_mode": self.config.sizing_mode,
                    "trade_notional": self.config.trade_notional,
                    "use_pyramiding": self.config.use_pyramiding,
                    "package_order_map": package_order_map,
                    "package_orders_count": int(len(package_order_map)),
                    "oco_cancellation_policy": "cancel_sibling_on_first_exit_fill",
                    "oco_cancellations": list(getattr(strategy, "canceled_siblings", [])),
                    "oco_cancel_errors":list(strategy.cancel_errors),
                    "oco_cancel_acknowledgments":list(strategy.cancel_acknowledgments),
                    "close_positions_on_stop": self.config.close_positions_on_stop,
                    **({"resolved_market_targets": tuple(strategy.resolved_market_targets)}
                       if _resolve_market_targets else {}),
                    **self.config.metadata,
                    **(params or {}),
                    "nautilus_instrument_fees": self._instrument_fee_schedule(instruments.values()),
                    "nautilus_order_refusals": list(strategy.order_refusals),
                },
            )
            self.result=completed_result
            return completed_result
        except BaseException as error:
            primary_error=error
            attach_error_prefix(error,engine,strategy,nt.BINANCE_VENUE)
            raise
        finally:
            finish_native_engine(engine,primary_error=primary_error,completed_result=completed_result)

    def _make_instrument(self, nt):
        if not self.config.use_test_instrument:
            raise NotImplementedError("custom Nautilus instruments are not wired yet")
        return make_binance_perpetual(self.config.instrument_id, nt)

    @staticmethod
    def _instrument_fee_schedule(instruments):
        return {str(instrument.id): {"maker": float(instrument.maker_fee), "taker": float(instrument.taker_fee)}
                for instrument in instruments}

    @staticmethod
    def _instrument_constraint_metadata(instrument) -> Dict:
        size_increment = getattr(instrument, "size_increment", None)
        min_quantity = getattr(instrument, "min_quantity", None)
        min_notional = getattr(instrument, "min_notional", None)
        price_increment = getattr(instrument, "price_increment", None)
        return {
            "qty_step": None if size_increment is None else str(size_increment),
            "lot_size": None if size_increment is None else str(size_increment),
            "min_qty": None if min_quantity is None else str(min_quantity),
            "min_notional": None if min_notional is None else str(min_notional),
            "price_increment": None if price_increment is None else str(price_increment),
            "quantity_constraint_note": "lot_size/qty_step controls fractional crypto order acceptance; contract_size remains multiplier",
        }

    @staticmethod
    def _align_signal(signal: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
        sig = signal.copy()
        if sig.index.tz is None:
            sig.index = sig.index.tz_localize("UTC")
        else:
            sig.index = sig.index.tz_convert("UTC")
        return reindex_series_asof(sig, idx).fillna(0.0)

    @staticmethod
    def _make_signal_strategy_classes(nt):
        class QuantBTSignalConfig(nt.StrategyConfig, frozen=True):
            instrument_id: str
            bar_type: str
            trade_notional: Decimal
            starting_balance: Decimal
            signals: Dict[int, float]
            sizing_mode: str = "signal_notional"
            use_pyramiding: bool = True
            close_positions_on_stop: bool = False

        class QuantBTSignalStrategy(nt.Strategy):
            def __init__(self, config: QuantBTSignalConfig):
                super().__init__(config)
                self.instrument_id = nt.InstrumentId.from_str(config.instrument_id)
                self.bar_type = nt.BarType.from_str(config.bar_type)
                self.trade_notional = config.trade_notional
                self.starting_balance = config.starting_balance
                self.sizing_mode = config.sizing_mode.lower().strip()
                self.use_pyramiding = bool(config.use_pyramiding)
                self.signals = config.signals
                self.instrument = None
                self.current_signal = 0.0
                self.first_price = 0.0
                self.execution_recorder=NautilusExecutionRecorder()

            def on_start(self):
                self.instrument = self.cache.instrument(self.instrument_id)
                if self.instrument is None:
                    self.stop()
                    return
                self.subscribe_bars(self.bar_type)

            def on_bar(self, bar):
                raw_signal = float(self.signals.get(int(bar.ts_event), self.current_signal))
                signal = raw_signal if self.use_pyramiding else self._sign(raw_signal)
                signal_changed = signal != self.current_signal
                if self.sizing_mode not in ("notional",) and not signal_changed:
                    return
                price = self.cache.price(self.instrument_id, nt.PriceType.LAST)
                if price is None:
                    return
                price_value = float(price)
                if self.first_price <= 0.0:
                    self.first_price = price_value
                current_qty = self._current_qty()
                target_qty = self._target_qty(signal=signal, price=price_value)
                delta = target_qty - current_qty
                if abs(delta) < float(self.instrument.size_increment):
                    self.current_signal = signal
                    return
                side = nt.OrderSide.BUY if delta > 0.0 else nt.OrderSide.SELL
                order = self.order_factory.market(
                    instrument_id=self.instrument_id,
                    order_side=side,
                    quantity=self.instrument.make_qty(abs(delta)),
                    time_in_force=nt.TimeInForce.IOC,
                )
                self.submit_order(order)
                self.current_signal = signal

            def _target_qty(self, signal: float, price: float) -> float:
                if signal == 0.0 or price <= 0.0:
                    return 0.0
                sizing = self.sizing_mode
                allocation = float(self.trade_notional)
                if sizing in ("signal_notional", "signal", "notional"):
                    return allocation * signal / price
                if sizing == "unit":
                    return 0.0 if self.first_price <= 0.0 else allocation * signal / self.first_price
                if sizing in ("%_equity", "pct_equity"):
                    alloc_pct = allocation / 100.0 if allocation > 1.0 else allocation
                    return self._equity() * alloc_pct * signal / price
                raise RuntimeError(f"unsupported Nautilus sizing_mode={self.sizing_mode!r}")

            def _equity(self) -> float:
                equity = self.portfolio.equity(venue=self.instrument_id.venue)
                if equity is None:
                    return float(self.starting_balance)
                if isinstance(equity, dict):
                    if not equity:
                        return float(self.starting_balance)
                    equity = next(iter(equity.values()))
                try:
                    return float(equity)
                except (TypeError, ValueError):
                    text = str(equity).replace(",", "").strip()
                    return float(text.split()[0])

            @staticmethod
            def _sign(value: float) -> float:
                if value > 0.0:
                    return 1.0
                if value < 0.0:
                    return -1.0
                return 0.0

            def _current_qty(self) -> float:
                positions = self.cache.positions_open(instrument_id=self.instrument_id)
                if not positions:
                    return 0.0
                pos = positions[0]
                if pos.side == nt.PositionSide.LONG:
                    return float(pos.quantity)
                if pos.side == nt.PositionSide.SHORT:
                    return -float(pos.quantity)
                return 0.0

            def on_order_filled(self,event):
                self.execution_recorder.capture(event)

            def on_stop(self):
                self.cancel_all_orders(self.instrument_id)
                if self.config.close_positions_on_stop:
                    self.close_all_positions(self.instrument_id)

        return QuantBTSignalStrategy, QuantBTSignalConfig

    @staticmethod
    def _make_package_strategy_classes(nt):
        class QuantBTPackageConfig(nt.StrategyConfig, frozen=True):
            instrument_ids: List[str]
            bar_types: Dict[str, str]
            package_orders: Dict[int, List[Dict]]
            close_positions_on_stop: bool = False
            resolve_market_targets: bool = False

        class QuantBTPackageStrategy(nt.Strategy):
            def __init__(self, config: QuantBTPackageConfig, *, depth_admission=None, target_constraints=None,
                         portfolio_admission=None):
                super().__init__(config)
                self.depth_admission = depth_admission
                self.target_constraints = target_constraints or {}
                self.portfolio_admission = portfolio_admission
                self.latest_closes = {}
                self.close_targets = []
                self.instrument_ids = [nt.InstrumentId.from_str(value) for value in config.instrument_ids]
                self.bar_types = [nt.BarType.from_str(value) for value in config.bar_types.values()]
                self.package_orders = {}
                for timestamp, payload in config.package_orders.items():
                    for item in payload:
                        key = (timestamp, item["instrument_id"])
                        self.package_orders.setdefault(key, []).append(item)
                self.instruments = {}
                self.order_groups = {}
                self.client_to_group = {}
                self.client_to_role = {}
                self.canceled_siblings = []
                self.parent_fills = {}
                self.parent_keys = {
                    item["parent_key"] for items in self.package_orders.values() for item in items
                    if item["parent_key"] is not None
                }
                self.waiting_for_parent = {}
                self.filled_exit_groups = set()
                self.order_refusals = []
                self.execution_recorder=NautilusExecutionRecorder()
                self.order_sources={}
                self.cancel_errors=[]
                self.cancel_acknowledgments=[]
                self.resolved_market_targets = []

            def on_start(self):
                for instrument_id in self.instrument_ids:
                    instrument = self.cache.instrument(instrument_id)
                    if instrument is None:
                        self.stop()
                        return
                    self.instruments[str(instrument_id)] = instrument
                for bar_type in self.bar_types:
                    self.subscribe_bars(bar_type)

            def on_bar(self, bar):
                key = (int(bar.ts_event), str(bar.bar_type.instrument_id))
                if self.config.resolve_market_targets:
                    self._on_target_close(key, bar.close.as_decimal())
                    return
                for item in self.package_orders.pop(key, ()):
                    self._submit_package_order(item)

            def _on_target_close(self, key, close):
                timestamp, instrument_id = key
                self.latest_closes[instrument_id] = close
                remaining, neutral, leverage, maintenance = self.portfolio_admission
                if timestamp not in remaining:
                    return
                self.close_targets.extend(self.package_orders.pop(key, ()))
                remaining[timestamp] -= 1
                if remaining[timestamp]:
                    return
                del remaining[timestamp]
                growth = []
                for item in self.close_targets:
                    instrument = self.instruments[item["instrument_id"]]
                    order = self._resolve_market_target(timestamp, item, instrument, self.latest_closes[item["instrument_id"]])
                    if order is None:
                        continue
                    if order["reduce_only"]:
                        self._submit_package_order(order)
                    else:
                        growth.append((order, self.resolved_market_targets[-1]))
                self.close_targets.clear()
                if not growth:
                    return
                reason = self._portfolio_growth_refusal(growth, neutral, leverage, maintenance)
                for order, receipt in growth:
                    if reason is None:
                        self._submit_package_order(order)
                    else:
                        receipt.update(submitted_signed_qty=0., refusal=reason)
                        self._refuse_order(order, reason, "portfolio_close_admission")

            def _portfolio_growth_refusal(self, growth, neutral, leverage, maintenance):
                account = self.portfolio.account(nt.BINANCE_VENUE)
                equity = account.balance_total(nt.USDT).as_decimal()
                positions = {}
                for key, instrument in self.instruments.items():
                    active = self.cache.positions_open(instrument_id=instrument.id)
                    positions[key] = sum(
                        (p.quantity.as_decimal() if p.side == nt.PositionSide.LONG else -p.quantity.as_decimal()
                         for p in active), Decimal(0),
                    )
                    for position in active:
                        mark = instrument.make_price(self.latest_closes[key])
                        equity += position.unrealized_pnl(mark).as_decimal()
                fees = Decimal(0)
                gross_before = dict(positions)
                for order, _ in growth:
                    key = order["instrument_id"]
                    quantity = Decimal(order["qty"])
                    positions[key] += quantity if order["side"] == "buy" else -quantity
                    fees += quantity * self.latest_closes[key] * self.instruments[key].taker_fee
                if neutral and not (min(positions.values()) < 0 < max(positions.values())):
                    return "market_neutral_requires_both_sides"
                gross = sum(max(abs(quantity), abs(gross_before[key])) * self.latest_closes[key]
                            for key, quantity in positions.items() if quantity or gross_before[key])
                if equity - fees < gross / leverage:
                    return "insufficient_initial_margin"
                if equity - fees <= gross * maintenance:
                    return "insufficient_maintenance_margin"
                return None

            def _submit_package_order(self, item):
                parent = item["parent_key"]
                if item["depth_native_lifecycle"] or parent is not None:
                    group = oco_scope(item["instrument_id"], item)
                    if item["leg_role"] in {"take_profit", "stop_loss"} and group in self.filled_exit_groups:
                        return
                    if parent is not None and parent not in self.parent_fills:
                        if parent[1] is not None and item["tif"] == TimeInForce.GTC.value:
                            self.waiting_for_parent.setdefault(parent, []).append(item)
                        else:
                            self._refuse_order(
                                item, "parent_entry_not_filled", "native_parent_fill_before_submission",
                            )
                        return
                instrument = self.instruments[item["instrument_id"]]
                side = nt.OrderSide.BUY if item["side"] == "buy" else nt.OrderSide.SELL
                tif = item["tif"]
                requested = Decimal(item["native_quantity"] or str(item["qty"]))
                is_bracket = parent is not None and parent[0] == "package"
                immediate = tif in (TimeInForce.IOC.value, TimeInForce.FOK.value)
                eligible = requested
                if is_bracket:
                    parent_quantity = self.parent_fills[parent]
                    if tif == TimeInForce.FOK.value and parent_quantity < requested:
                        self._refuse_order(
                            item, "fok_requires_full_parent_position", "native_parent_fill_before_submission",
                            requested_quantity=str(requested), eligible_quantity=str(parent_quantity),
                        )
                        return
                    eligible = min(eligible, parent_quantity)
                check_position = (is_bracket and immediate) or (
                    item["reduce_only"] and (tif == TimeInForce.FOK.value or item["depth_immediate"])
                )
                if check_position:
                    current = self._current_position_qty(instrument)
                    current = max(Decimal(0), current if side == nt.OrderSide.SELL else -current)
                    eligible = min(eligible, current)
                    if tif == TimeInForce.FOK.value and eligible < requested:
                        self._refuse_order(
                            item, "fok_requires_full_reduce_only_position", "native_position_before_submission",
                            requested_quantity=str(requested), eligible_quantity=str(eligible),
                        )
                        return
                if not eligible:
                    self._refuse_order(
                        item, "no_eligible_exit_quantity", "native_position_before_submission",
                        requested_quantity=str(requested), eligible_quantity=str(eligible),
                    )
                    return
                if item["depth_immediate"]:
                    eligible, reason = self.depth_admission.authorize(
                        item, self.clock.timestamp_ns(), eligible, instrument.size_increment.as_decimal(),
                    )
                    if reason:
                        self._refuse_order(item, reason, "modeled_depth_at_native_submission")
                        return
                if eligible != requested:
                    item = {**item, "native_quantity": str(eligible)}
                order = self._make_order(item, instrument.id, instrument, side)
                self._register_group_order(item, order)
                self.submit_order(order)
                clock_bound = (item["depth_immediate"] or item["projected_conditional_immediate"]
                               or is_bracket and immediate)
                if clock_bound and not order.is_closed:
                    self.cancel_order(order)
                    if not order.is_closed:
                        raise RuntimeError("native immediate order has no terminal acknowledgment at submission")

            def _refuse_order(self, item, reason, authority, **detail):
                identity = {
                    name: item[name] for name in (
                        "package_order_index", "depth_order_index", "instrument_id", "order_id", "tag", "side",
                    )
                }
                self.order_refusals.append(dict(
                    identity, timestamp_ns=self.clock.timestamp_ns(), status="REJECTED",
                    reason=reason, authority=authority, **detail,
                ))

            def _current_position_qty(self, instrument):
                return sum(
                    (pos.quantity.as_decimal() if pos.side == nt.PositionSide.LONG else -pos.quantity.as_decimal()
                     for pos in self.cache.positions_open(instrument_id=instrument.id)),
                    Decimal(0),
                )

            def _resolve_market_target(self, timestamp, item, instrument, close):
                increment = instrument.size_increment.as_decimal()
                step, min_qty, min_notional = self.target_constraints.get(
                    item["symbol"], (increment, Decimal(0), Decimal(0)),
                )
                desired = Decimal(str(item["target_units"]))
                desired = (desired / step).to_integral_value(rounding=ROUND_DOWN) * step
                current = self._current_position_qty(instrument)
                delta = desired - current
                if item["depth_bounded"] and delta:
                    if (delta > 0) != (item["side"] == "buy"):
                        delta = Decimal(0)
                    else:
                        delta = min(abs(delta), Decimal(str(item["qty"]))).copy_sign(delta)
                reduction = delta * current < 0 and abs(delta) <= abs(current)
                increment = increment if reduction else step
                qty = (abs(delta) / increment).to_integral_value(rounding=ROUND_DOWN) * increment
                if qty and not reduction:
                    reason = "min_qty" if qty < min_qty else "min_notional" if qty * close < min_notional else None
                    if reason is not None:
                        self._refuse_order(item, reason, "portfolio_target_quantity_constraints", eligible_quantity=str(qty))
                        qty = Decimal(0)
                self.resolved_market_targets.append({
                    "timestamp_ns": timestamp, "instrument_id": str(instrument.id),
                    "target_units": float(desired), "actual_units": float(current),
                    "submitted_signed_qty": float(qty.copy_sign(delta)),
                })
                if not qty:
                    return None
                return {
                    **item, "side": "buy" if delta > 0 else "sell", "qty": str(qty),
                    "reduce_only": delta * current < 0 and qty <= abs(current),
                }

            def _register_group_order(self, item, order):
                self.order_sources[str(order.client_order_id)]=item
                group = oco_scope(item["instrument_id"], item)
                role = item.get("leg_role")
                if group is None:
                    return
                client_order_id = str(order.client_order_id)
                self.order_groups.setdefault(group, {})[client_order_id] = order
                self.client_to_group[client_order_id] = group
                self.client_to_role[client_order_id] = role

            def on_order_filled(self, event):
                client_order_id = str(event.client_order_id)
                source = self.order_sources.get(client_order_id)
                self.execution_recorder.capture(event, source=source)
                if source is not None:
                    quantity = event.last_qty.as_decimal()
                    if self.depth_admission is not None:
                        self.depth_admission.record_fill(source, int(event.ts_event), quantity)
                    parent = source["parent_key"]
                    if parent is not None and parent[0] == "package":
                        remaining = self.parent_fills[parent] - quantity
                        if remaining < 0:
                            raise RuntimeError("native bracket exit exceeded its actual parent fill")
                        self.parent_fills[parent] = remaining
                    for key in (("package", source["package_order_index"]), ("depth", source["depth_order_index"])):
                        if key in self.parent_keys:
                            self.parent_fills[key] = self.parent_fills.get(key, Decimal(0)) + quantity
                            for child in self.waiting_for_parent.pop(key, ()):
                                self._submit_package_order(child)
                role = self.client_to_role.get(client_order_id)
                if role not in {"take_profit", "stop_loss"}:
                    return
                group = self.client_to_group.get(client_order_id)
                if group is None:
                    return
                self.filled_exit_groups.add(group)
                for sibling_id, sibling_order in list(self.order_groups.get(group, {}).items()):
                    if sibling_id == client_order_id or sibling_order.is_closed:
                        continue
                    sibling_role = self.client_to_role.get(sibling_id)
                    if sibling_role not in {"take_profit", "stop_loss"}:
                        continue
                    try:
                        self.cancel_order(sibling_order)
                        self.canceled_siblings.append(
                            {
                                "oco_group_id": source["oco_group_id"],
                                "filled_client_order_id": client_order_id,
                                "canceled_client_order_id": sibling_id,
                            }
                        )
                    except Exception as error:
                        self.cancel_errors.append(dict(client_order_id=sibling_id,error=repr(error)))

            def on_order_canceled(self,event):
                self.cancel_acknowledgments.append(dict(client_order_id=str(event.client_order_id),
                    timestamp_ns=int(event.ts_event),status='ACK_CANCELED'))

            def on_order_cancel_rejected(self,event):
                self.cancel_errors.append(dict(client_order_id=str(event.client_order_id),
                    timestamp_ns=int(event.ts_event),status='REJECTED',reason=str(event.reason)))

            def _make_order(self, item, instrument_id, instrument, side):
                quantity = instrument.make_qty(Decimal(item["native_quantity"] or str(item["qty"])))
                tif = self._time_in_force(item.get("tif", "gtc"))
                order_type = str(item.get("order_type", "market")).lower().strip()
                kwargs = {
                    "instrument_id": instrument_id,
                    "order_side": side,
                    "quantity": quantity,
                    "time_in_force": tif,
                    "reduce_only": bool(item.get("reduce_only", False)),
                    "tags": [item["tag"]] if item.get("tag") else None,
                }
                if order_type == "market":
                    return self.order_factory.market(**kwargs)
                if order_type == "limit":
                    return self.order_factory.limit(
                        price=instrument.make_price(Decimal(str(item["price"]))),
                        **kwargs,
                    )
                if order_type == "stop_market":
                    return self.order_factory.stop_market(
                        trigger_price=instrument.make_price(Decimal(str(item["trigger_price"]))),
                        **kwargs,
                    )
                if order_type == "stop_limit":
                    return self.order_factory.stop_limit(
                        price=instrument.make_price(Decimal(str(item["price"]))),
                        trigger_price=instrument.make_price(Decimal(str(item["trigger_price"]))),
                        **kwargs,
                    )
                raise NotImplementedError(f"unsupported Nautilus explicit order_type={order_type!r}")

            @staticmethod
            def _time_in_force(value):
                key = str(value).upper().strip()
                if key in {"GOOD_TIL_CANCEL", "GOOD_TILL_CANCEL"}:
                    key = "GTC"
                try:
                    return getattr(nt.TimeInForce, key)
                except AttributeError as exc:
                    raise NotImplementedError(f"unsupported Nautilus time_in_force={value!r}") from exc

            def on_stop(self):
                for instrument_id in self.instrument_ids:
                    self.cancel_all_orders(instrument_id)
                    if self.config.close_positions_on_stop:
                        self.close_all_positions(instrument_id)

        return QuantBTPackageStrategy, QuantBTPackageConfig


def build_nautilus_package_order_table(
    orders: Sequence[OrderIntent],
    instrument_ids: Optional[Dict[str, str]] = None,
) -> pd.DataFrame:
    rows = []
    for idx, order in enumerate(orders):
        timestamp = pd.Timestamp(order.timestamp)
        if timestamp.tz is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")
        instrument_id = (instrument_ids or {}).get(order.symbol, order.symbol)
        rows.append(
            {
                "package_order_index": idx,
                "timestamp": timestamp,
                "symbol": order.symbol,
                "instrument_id": instrument_id,
                "side": order.side.value if isinstance(order.side, OrderSide) else str(order.side),
                "qty": float(order.qty),
                "order_type": getattr(order.order_type, "value", str(order.order_type)),
                "price": order.price,
                "trigger_price": order.trigger_price,
                "tif": getattr(order.tif, "value", str(order.tif)),
                "reduce_only": bool(order.reduce_only),
                "order_id": order.order_id,
                "tag": order.tag,
                "arb_id": order.metadata.get("arb_id"),
                "arb_type": order.metadata.get("arb_type"),
                "package_policy": order.metadata.get("package_policy"),
                "package_id": order.metadata.get("package_id"),
                "package_type": order.metadata.get("package_type"),
                "structured_type": order.metadata.get("structured_type"),
                "leg_role": order.metadata.get("leg_role"),
                "oco_group_id": order.metadata.get("oco_group_id"),
                "parent_tag": order.metadata.get("parent_tag"),
                "ladder_level": order.metadata.get("ladder_level"),
                "target_units": order.metadata.get("target_units"),
                "previous_units": order.metadata.get("previous_units"),
            }
        )
        if "depth_order_index" in order.metadata:
            rows[-1]["depth_order_index"] = order.metadata["depth_order_index"]
    return pd.DataFrame(rows)


def _orders_payload(
    orders: Sequence[OrderIntent],
    instrument_ids: Optional[Dict[str, str]] = None,
    *,
    native_quantities: Optional[Sequence[Decimal]] = None,
    legacy_parents: Optional[Dict[int, int | None]] = None,
) -> Dict[int, List[Dict]]:
    payload: Dict[int, List[Dict]] = {}
    legacy_parents = legacy_parents or {}
    for order_index, order in enumerate(orders):
        timestamp = pd.Timestamp(order.timestamp)
        if timestamp.tz is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")
        side = order.side.value if isinstance(order.side, OrderSide) else str(order.side)
        depth_parent = order.metadata.get("depth_parent_index")
        parent_key = None
        if order_index in legacy_parents:
            parent_key = ("package", legacy_parents[order_index])
        elif depth_parent is not None:
            parent_key = ("depth", depth_parent)
        item = {
            "symbol": order.symbol,
            "instrument_id": (instrument_ids or {}).get(order.symbol, order.symbol),
            "side": side,
            "qty": float(order.qty),
            "package_order_index": order_index,
            "native_quantity": None if native_quantities is None else str(native_quantities[order_index]),
            "order_type": getattr(order.order_type, "value", str(order.order_type)),
            "price": order.price,
            "trigger_price": order.trigger_price,
            "tif": getattr(order.tif, "value", str(order.tif)),
            "reduce_only": bool(order.reduce_only),
            "order_id": order.order_id,
            "tag": order.tag,
            "package_id": order.metadata.get("package_id"),
            "package_type": order.metadata.get("package_type"),
            "structured_type": order.metadata.get("structured_type"),
            "leg_role": order.metadata.get("leg_role"),
            "oco_group_id": order.metadata.get("oco_group_id"),
            "parent_tag": order.metadata.get("parent_tag"),
            "target_units": order.metadata.get("target_units"),
            "depth_bounded": "depth_original_qty" in order.metadata,
            "depth_order_index": order.metadata.get("depth_order_index"),
            "depth_native_lifecycle": order.metadata.get("depth_status") == "native_lifecycle",
            "depth_immediate": "_native_immediate_depth" in order.metadata,
            "projected_conditional_immediate": projected_conditional_immediate(order),
            "parent_key": parent_key,
        }
        payload.setdefault(int(timestamp.value), []).append(item)
    return payload
