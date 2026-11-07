"""Domain panels project existing tables, never inferred fills or leg PnL."""

import numpy as np

from .domain_data import (clock_ns, frame_panel, metadata_of, series_panel, source_frame,
                          unavailable, unit_for)
from .domain_types import DomainPanel, DomainSeries


def exposure_panels(result):
    import pandas as pd

    actual, metadata = getattr(result, "positions", None), metadata_of(result)
    target = metadata.get("target_units_report")
    panels = []
    if isinstance(actual, pd.DataFrame):
        for column in actual:
            symbol = str(column).removeprefix("Position_")
            unit = f"{symbol} contract units"
            series = [DomainSeries("actual", "Actual accepted", clock_ns(actual.index),
                                   actual[column].to_numpy(), unit, role="entity", entity=symbol)]
            if isinstance(target, pd.DataFrame) and symbol in target:
                series.append(DomainSeries("desired", "Desired target", clock_ns(target.index),
                    target[symbol].to_numpy(), unit, role="comparison", projected=True))
            panels.append(series_panel(f"exposure:{symbol}", f"{symbol} quantity", unit, series))
    if not isinstance(target, pd.DataFrame) or target.empty:
        panels.append(unavailable("desired", "Desired exposure", "Canonical desired contract-unit path not retained"))
    return panels


def cost_panels(result):
    import pandas as pd

    unit, series = unit_for(result), []
    for name in ("fees", "funding"):
        value = getattr(result, name, None)
        if isinstance(value, pd.Series) and len(value):
            series.append(DomainSeries(name, name.title() + " (posted sign)", clock_ns(value.index),
                                       value.to_numpy(), unit, role="cost"))
    margin = getattr(result, "margin", None)
    timeline = source_frame(result, "margin_timeline_report")
    if isinstance(timeline, pd.DataFrame) and not timeline.empty:
        margin = timeline
    return [series_panel("costs", "Recorded fees / funding", unit, series),
            frame_panel("margin", "Recorded margin", margin, unit=unit,
                        columns=("initial_margin", "maintenance_margin"), role="pending")]


def execution_panels(result):
    import pandas as pd
    from ..core.orders import Fill

    frame = source_frame(result, "fills_report")
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        retained = getattr(result, "fills", ())
        if retained and all(isinstance(fill, Fill) for fill in retained):
            frame = pd.DataFrame([dict(timestamp=fill.timestamp, symbol=fill.symbol,
                qty=fill.qty, price=fill.price) for fill in retained])
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        return [unavailable("fills", "Actual fills", "Fill detail not retained; no fills inferred from targets")]
    key = next((name for name in ("symbol", "instrument_id") if name in frame), None)
    groups = frame.groupby(key, sort=False) if key else (("instrument", frame),)
    panels = []
    for symbol, rows in groups:
        for column, unit in (("qty", f"{symbol} quantity"), ("price", f"{symbol} execution price")):
            if column in rows:
                panels.append(frame_panel(f"fill:{symbol}:{column}", f"{symbol} actual fill {column}", rows,
                                          unit=unit, columns=(column,), kind="scatter", role="comparison"))
    if not panels:
        panels.append(unavailable("fills", "Actual fills", "Retained fill table lacks canonical quantity/price fields"))
    return panels


def intrabar_panels(result):
    import pandas as pd

    frame = getattr(result, "diagnostics", None)
    positions = getattr(result, "positions", None)
    columns = ("active_stop", "active_take_profit", "average_entry")
    if (isinstance(frame, pd.DataFrame) and isinstance(positions, pd.DataFrame)
            and positions.shape[1] == 1 and frame.index.equals(positions.index)):
        frame = frame.copy(deep=True)
        flat = positions.iloc[:, 0].eq(0.)
        for column in columns:
            if column in frame:
                # Intrabar producers encode an inactive level as zero.
                frame.loc[flat & frame[column].eq(0.), column] = np.nan
    encoded = 0
    if isinstance(frame, pd.DataFrame):
        frame = frame.copy(deep=True)
        for column in ("active_stop", "active_take_profit"):
            if column in frame:
                zero = frame[column].eq(0.)
                encoded += int(zero.sum())
                frame.loc[zero, column] = np.nan
    levels = frame_panel("levels", "Recorded active stop / take-profit", frame,
        unit="instrument price", columns=columns, role="pending")
    if encoded and levels.series:
        levels = DomainPanel(levels.key, levels.title, levels.unit, levels.series,
            status="PARTIAL", reason="Producer zero encodes inactive levels without an active-validity mask; "
            "zero-valued stop/TP observations are not certified price levels",
            facts=(("Encoded zero slots not plotted", str(encoded)),))
    return [levels]


def rejection_panel(result, preset):
    import pandas as pd

    frame = getattr(result, "diagnostics", None)
    if preset == "intrabar" and isinstance(frame, pd.DataFrame) and "event_flags" in frame:
        from ..core.intrabar_reference import IntrabarEventFlag

        flag = ((frame["event_flags"].to_numpy(dtype=np.int64) & int(IntrabarEventFlag.REJECTED)) != 0).astype(float)
        series = DomainSeries("rejected_flag", "Rejected entry flag", clock_ns(frame.index), flag,
            "boolean producer flag", role="pending", kind="scatter")
        total = metadata_of(result).get("rejected_count")
        return DomainPanel("rejections", "Recorded rejected entries", series.unit, (series,),
            facts=(("Original rejected_count", "UNAVAILABLE" if total is None else str(total)),
                   ("Scope", "Per-bar flag, not reconstructed order count")))
    return frame_panel("rejections", "Recorded rejected / canceled actions", frame,
        unit="count or producer rejection flag", columns=("rejected_orders", "rejected_rebalances", "canceled_orders"),
        role="pending", kind="scatter")


def arbitrage_panels(result):
    import pandas as pd

    metadata, panels = metadata_of(result), []
    spread = metadata.get("spread_report")
    if isinstance(spread, pd.DataFrame):
        for column in spread.select_dtypes(include=[np.number]):
            if column not in {"timestamp_ns", "timestamp"}:
                panels.append(frame_panel(f"spread:{column}", f"Retained {column}", spread,
                    unit=f"{column} (producer units)", columns=(column,)))
    legs = metadata.get("leg_pnl_report")
    if isinstance(legs, pd.DataFrame) and "symbol" in legs:
        for symbol, frame in legs.groupby("symbol", sort=False):
            panels.append(frame_panel(f"pnl:{symbol}", f"{symbol} recorded net PnL", frame,
                unit=unit_for(result), columns=("total_pnl",), role="primary"))
    if not panels:
        panels.append(unavailable("arbitrage", "Arbitrage attribution", "Canonical spread/leg PnL reports not retained"))
    return panels


def option_panels(result):
    import pandas as pd

    panels = []
    for name in ("marks_report", "greeks_report"):
        frame = source_frame(result, name)
        if not isinstance(frame, pd.DataFrame) or frame.empty or "instrument_id" not in frame:
            panels.append(unavailable(name, name.replace("_", " ").title(), "Canonical option table not retained"))
            continue
        columns = ("bid_price", "ask_price", "mark_price") if name == "marks_report" else ("delta", "gamma", "vega", "theta")
        for symbol, rows in frame.groupby("instrument_id", sort=False):
            for column in columns:
                if column in rows:
                    panels.append(frame_panel(f"option:{symbol}:{column}", f"{symbol} {column}", rows,
                        unit=f"{symbol} quoted {column} (producer convention)", columns=(column,)))
    cash = source_frame(result, "cash_report")
    if isinstance(cash, pd.DataFrame):
        for currency in cash:
            panels.append(frame_panel(f"cash:{currency}", f"Cash {currency}", cash,
                                      unit=str(currency), columns=(currency,)))
    settlements = source_frame(result, "settlements_report")
    if isinstance(settlements, pd.DataFrame) and "settlement_currency" in settlements:
        for currency, rows in settlements.groupby("settlement_currency", sort=False):
            panels.append(frame_panel(f"settlement:{currency}", f"Settlement cashflow {currency}", rows,
                                      unit=str(currency), columns=("cashflow",), kind="scatter"))
    else:
        panels.append(unavailable("settlements", "Settlements", "Settlement detail not retained"))
    panels.append(frame_panel("hedge_delta", "Recorded option delta", source_frame(result, "hedge_report"),
        unit="delta (declared hedge convention)", columns=("net_option_delta",)))
    return panels


def retained_panels(result, preset):
    panels = []
    if preset in {"target", "portfolio", "arbitrage", "options", "intrabar", "event", "reactive"}:
        panels.extend(exposure_panels(result))
        panels.extend(cost_panels(result))
    if preset in {"event", "intrabar", "reactive", "arbitrage", "options", "replay"}:
        panels.extend(execution_panels(result))
    if preset == "intrabar":
        panels.extend(intrabar_panels(result))
    if preset == "arbitrage":
        panels.extend(arbitrage_panels(result))
    if preset == "portfolio":
        import pandas as pd

        pnl = metadata_of(result).get("symbol_pnl_report")
        if isinstance(pnl, pd.DataFrame) and "symbol" in pnl:
            for symbol, rows in pnl.groupby("symbol", sort=False):
                panels.append(frame_panel(f"portfolio_pnl:{symbol}", f"{symbol} recorded net PnL", rows,
                    unit=unit_for(result), columns=("total_pnl",), role="entity"))
        else:
            panels.append(unavailable("portfolio_pnl", "Recorded attribution", "Canonical portfolio PnL omitted by retention"))
    if preset in {"target", "portfolio", "event", "reactive", "intrabar"}:
        panels.append(rejection_panel(result, preset))
    if preset == "options":
        panels.extend(option_panels(result))
    if preset == "reactive":
        panels.append(unavailable("policy", "Reactive decision / wake timeline",
            "Typed callback/wake projection unavailable; retained accounting is not a policy replay"))
    return panels
