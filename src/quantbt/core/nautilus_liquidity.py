"""Immutable exogenous vertex liquidity for the existing optional native owner."""
from dataclasses import dataclass
import hashlib
import json
import math

from .nautilus_candle import NautilusCandleExecutionV1, plan_vertex_quotes


@dataclass(frozen=True, kw_only=True)
class NautilusVertexLiquidityV1:
    sizes: tuple[tuple[float, float], ...]

    def __post_init__(self):
        if (type(self.sizes) is not tuple or not 1 <= len(self.sizes) <= 16384
                or any(type(pair) is not tuple or len(pair) != 2
                       or any(type(q) not in (int, float) or not math.isfinite(q) or q < 0 for q in pair)
                       for pair in self.sizes)):
            raise ValueError('one to16384 immutable nonnegative finite bid/ask vertex quantities required')

    @property
    def identity(self):
        self.__post_init__()
        return hashlib.sha256(json.dumps(self.sizes, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True, kw_only=True)
class NautilusCandleExecutionV2(NautilusCandleExecutionV1):
    liquidity: NautilusVertexLiquidityV1

    def __post_init__(self):
        NautilusCandleExecutionV1.__post_init__(self)
        if type(self.liquidity) is not NautilusVertexLiquidityV1:
            raise TypeError('typed predeclared vertex liquidity required')
        self.liquidity.__post_init__()
        if self.quote_size != 1000.:
            raise ValueError('V2 uses vertex liquidity; the V1 quote_size option must keep its unused default')

    def to_metadata(self):
        result = NautilusCandleExecutionV1.to_metadata(self)
        result.pop('quote_size')
        result.update(schema='nautilus-candle-liquidity-v2',
            quantity_model='native_partial_declared_per_side_vertex_capacity',
            liquidity_identity=self.liquidity.identity, liquidity_vertices=len(self.liquidity.sizes),
            book_type='L2_MBP', book_model='single_level_depth10_snapshot_flag32',
            replenishment='once_per_vertex_snapshot_not_settlement_quote_pulse',
            opening_quote_offset_ns='2+pulse_index*symbol_count+symbol_rank',
            opening_book_offset_ns='1+symbol_rank',
            opening_book_before_quote=True, native_message_queue=False)
        return result


def is_native_candle_profile(value):
    return type(value) in (NautilusCandleExecutionV1, NautilusCandleExecutionV2)


def validate_partial_command(command, profile):
    if type(profile) is not NautilusCandleExecutionV2:
        return
    from .schema import OrderType, TimeInForce
    if command.order_type is OrderType.MARKET and command.tif not in (TimeInForce.IOC, TimeInForce.FOK):
        error = NotImplementedError('partial native market entry requires explicit IOC/FOK')
        error.quantbt_preflight_refusal_v1 = dict(native_owner_started=False, contract='nautilus_candle_liquidity_v2')
        raise error


def plan_liquid_vertices(data, symbols, profile):
    """Declare a snapshot before each vertex; quote pulses never refresh it."""
    if type(profile) is not NautilusCandleExecutionV2:
        raise TypeError('exact native partial-liquidity profile required')
    profile.__post_init__()
    index, original = plan_vertex_quotes(data, symbols, profile)
    quotes = tuple((ts + int(phase.startswith('OPEN')), bar, symbol, phase, price)
                   for ts, bar, symbol, phase, price in original)
    seen, books, sizes = set(), [], iter(profile.liquidity.sizes)
    for ts, bar, symbol, phase, price in quotes:
        key = bar, symbol, phase.split('_')[0]
        if key in seen:
            continue
        seen.add(key)
        try:
            bid, ask = next(sizes)
        except StopIteration as error:
            raise ValueError('vertex liquidity must cover every symbol/vertex exactly') from error
        books.append((ts - 1, bar, symbol, key[2], price, bid, ask))
    if next(sizes, None) is not None:
        raise ValueError('vertex liquidity has extra unconsumed vertices')
    if len(quotes) + len(books) > profile.max_vertices:
        raise ValueError('whole book-plus-quote forecast exceeds max_vertices')
    if any(ts < 0 for ts, *_ in books):
        raise ValueError('native unsigned book clock cannot precede epoch zero')
    return index, quotes, tuple(books)
