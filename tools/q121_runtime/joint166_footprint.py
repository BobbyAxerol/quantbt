"""Descriptive retained-grid exposures, not new valuation or trade attribution."""
import numpy as np

from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth


def grid_footprint(history):
    b = history.buffers
    out = []
    for index in np.flatnonzero(np.isin(b["kinds"], (0, 4))):
        at = int(b["clocks"][index, 0])
        def part(group, field):
            lo, hi = map(int, b[group+"_offsets"][index:index+2])
            return b[field][lo:hi]
        prices = {tuple(map(int, k)):(tuple(map(int, clocks)), float(v))
            for k, clocks, v in zip(part("price", "price_keys"), part("price", "price_clocks"),
                                    part("price", "price_values"), strict=True)}
        def price(key):
            if key not in prices:
                return None
            (economic, available, age), value = prices[key]
            return value if economic <= available <= at and at-economic <= age and value > 0 else None
        wallets = {tuple(map(int, k)):tuple(map(int, v)) for k, v in zip(
            part("wallet", "wallet_keys"), part("wallet", "wallet_counts"), strict=True)}
        positions = {tuple(map(int, k)):int(v) for k, v in zip(
            part("position", "position_keys"), part("position", "position_lots"), strict=True)}
        if not set(wallets) <= {(0, 0), (0, 1), (0, 2)} or not set(positions) <= {(0, 0), (0, 1)}:
            raise ValueError("qualified single-account ETH/perp/TA footprint scope required")
        eth = sum(v*s for v, s in zip(wallets.get((0, 1), (0,)*7), (1, 1, 1, -1, -1, 1, -1), strict=True))*1e-8
        lots = (positions.get((0, 0), 0), positions.get((0, 1), 0))
        signed = []
        spot_price = price((0, 1))
        signed.append(0. if eth == 0 else None if spot_price is None else eth*spot_price)
        for instrument, quantity in enumerate(lots):
            mark, fx = price((1, instrument)), price((0, 0 if instrument == 0 else 2))
            signed.append(0. if quantity == 0 else None if mark is None or fx is None else quantity*.001*mark*fx)
        nav = float(b["nav"][index]) if b["valid"][index] else None
        gross = sum(abs(v) for v in signed) if all(v is not None for v in signed) else None
        out.append(dict(time_ns=at, valid_nav=bool(b["valid"][index]), nav_usdt=nav,
            spot_eth_quantity=eth, perp_lots=lots[0], ta_lots=lots[1],
            signed_notional_usdt=dict(spot=signed[0], perp=signed[1], ta=signed[2]),
            gross_notional_usdt=gross, signed_net_notional_usdt=sum(signed) if gross is not None else None,
            gross_nav_ratio=gross/nav if gross is not None and nav is not None and nav > 0 else None,
            active=bool(eth or any(lots)),
            basis="REQUESTED_NATIVE_DAILY_GRID_NOT_TIME_WEIGHTED_EXPOSURE; QUANTITY_NOT_PNL"))
    return out


def event_drawdown(history, start, end):
    b = history.buffers
    take = (b["clocks"][:, 0] >= start) & (b["clocks"][:, 0] <= end)
    times, valid, nav = b["clocks"][take, 0], b["valid"][take], b["nav"][take]
    complete = bool(len(times) and int(times[0]) == start and int(times[-1]) == end
                    and valid.all() and np.isfinite(nav).all() and nav[0] > 0)
    return dict(value=scan_ordered_mark_depth(times, nav) if complete else None,
        status="VALID" if complete else "UNAVAILABLE", observations=len(times),
        invalid_observations=int((~valid).sum()),
        reason=None if complete else "COMPLETE_VALID_ORDERED_MARKS_REQUIRED_NO_IMPUTATION",
        basis="WINDOW_RESET_ORDERED_NATIVE_EVENT_MARKS_DUPLICATE_TIMESTAMPS_RETAINED")
