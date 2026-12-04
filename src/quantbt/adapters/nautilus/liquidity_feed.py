"""Native feed construction; no matching, cash or capacity replenishment here."""
from decimal import Decimal

from ...core.nautilus_liquidity import NautilusCandleExecutionV2


def native_feed(engine, nt, instruments, plan, profile, books=()):
    sizes = {(bar, s, phase): (bid, ask) for _, bar, s, phase, _, bid, ask in books}
    if type(profile) is NautilusCandleExecutionV2:
        snapshots = []
        for sequence, (ts, bar, s, phase, price, bid, ask) in enumerate(books):
            instrument = instruments[s]
            p = instrument.make_price(Decimal(str(price)))
            snapshots.append(nt.OrderBookDepth10(instrument_id=instrument.id,
                bids=[nt.BookOrder(nt.OrderSide.BUY, p, instrument.make_qty(Decimal(str(bid))), 1)],
                asks=[nt.BookOrder(nt.OrderSide.SELL, p, instrument.make_qty(Decimal(str(ask))), 2)],
                bid_counts=[int(bid > 0)], ask_counts=[int(ask > 0)], flags=32,
                sequence=sequence+1, ts_event=ts, ts_init=ts))
        engine.add_data(snapshots)
    ticks = []
    for ts, bar, s, phase, price in plan:
        instrument = instruments[s]
        p = instrument.make_price(Decimal(str(price)))
        bid, ask = sizes.get((bar, s, phase.split('_')[0]), (profile.quote_size, profile.quote_size))
        ticks.append(nt.QuoteTick(instrument_id=instrument.id, bid_price=p, ask_price=p,
            bid_size=instrument.make_qty(Decimal(str(bid))), ask_size=instrument.make_qty(Decimal(str(ask))),
            ts_event=ts, ts_init=ts))
    engine.add_data(ticks)
