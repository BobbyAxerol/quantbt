"""Bind declared candle and order prices to the instrument's native tick grid."""

from decimal import Decimal


def native_grid_price(instrument, value):
    requested = Decimal(str(value))
    if not requested.is_finite() or requested <= 0:
        raise ValueError("a positive finite price is required")
    native = instrument.make_price(requested)
    if native.raw <= 0 or native.raw % instrument.price_increment.raw:
        raise ValueError("native price must be a positive multiple of the instrument tick")
    return requested, native


def bind_vertex_prices(raw_quotes, raw_books, instruments, *, policy, retain_details):
    """Use one encoded price for the quote, book, risk check and closing mark."""
    decoded = {}
    prices = {}
    changed = set()
    projections = []
    ticks = {symbol: str(instrument.price_increment.as_decimal()) for symbol, instrument in instruments.items()}
    for at, bar, symbol, phase, source in raw_quotes:
        key = symbol, source
        if key not in decoded:
            try:
                requested, native = native_grid_price(instruments[symbol], source)
            except (ArithmeticError, ValueError) as error:
                error.quantbt_preflight_refusal_v1 = {
                    "native_owner_started": False, "reason": "MARKET_PRICE_INVALID_TICK",
                    "bar_index": bar, "symbol": symbol, "phase": phase.removesuffix("_SETTLE"),
                    "source_price": str(source), "tick_size": ticks[symbol],
                }
                raise
            effective = native.as_decimal()
            decoded[key] = requested, effective
            prices[symbol, float(effective)] = native
        requested, effective = decoded[key]
        if requested == effective:
            continue
        vertex = bar, symbol, phase.removesuffix("_SETTLE")
        if vertex in changed:
            continue
        receipt = {
            "bar_index": bar, "symbol": symbol, "phase": vertex[2], "quote_at_ns": at,
            "source_price": str(requested), "effective_price": str(effective), "tick_size": ticks[symbol],
        }
        if policy == "strict":
            error = ValueError(
                f"candle price {requested} for {symbol} bar {bar} {vertex[2]} is off the instrument tick {ticks[symbol]}"
            )
            error.quantbt_preflight_refusal_v1 = {
                "native_owner_started": False, "reason": "MARKET_PRICE_OFF_TICK", **receipt,
            }
            raise error
        changed.add(vertex)
        if retain_details:
            projections.append(receipt)

    quotes = tuple((at, bar, symbol, phase, float(decoded[symbol, source][1]))
                   for at, bar, symbol, phase, source in raw_quotes)
    books = tuple((at, bar, symbol, phase, float(decoded[symbol, source][1]), bid, ask)
                  for at, bar, symbol, phase, source, bid, ask in raw_books)
    return quotes, books, prices, {
        "policy": policy,
        "ticks_by_symbol": ticks,
        "projected_vertex_count": len(changed),
        "projected_vertices": tuple(projections) if retain_details else None,
    }
