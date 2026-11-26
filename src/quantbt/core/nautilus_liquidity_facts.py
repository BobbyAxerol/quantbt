"""Capacity conservation over actual native executions, never a fill matcher."""
from bisect import bisect_right
from decimal import Decimal
import hashlib
import json


def _lots(quantity, step):
    quantum = Decimal(str(step))
    if not quantum.is_finite() or quantum <= 0:
        raise ValueError('positive finite native instrument lot quantum required')
    ratio = Decimal(str(quantity)) / quantum
    if not ratio.is_finite() or ratio < 0 or ratio != ratio.to_integral_value():
        raise ValueError('native liquidity/fill quantity must lie exactly on the instrument lot lattice')
    return int(ratio)


class NautilusLiquidityObserverV1:
    def __init__(self, books, aliases, steps, horizon_ns):
        if len(books) > 16384:
            raise ValueError('native liquidity observation vertex cap exceeded')
        self.aliases = dict(aliases)
        self.steps = {aliases[s]: str(steps[s]) for s in aliases}
        self.horizon_ns = int(horizon_ns)
        self.books = tuple((int(ts), int(bar), aliases[s], phase, float(price),
                            _lots(bid, steps[s]), _lots(ask, steps[s]))
                           for ts, bar, s, phase, price, bid, ask in books)
        self._indices = {}
        for i, row in enumerate(self.books):
            self._indices.setdefault(row[2], []).append(i)
        self._times = {s: [self.books[i][0] for i in indices] for s, indices in self._indices.items()}
        if any(any(a >= b for a, b in zip(times, times[1:])) for times in self._times.values()):
            raise ValueError('strict native per-symbol book clock required')
        self.used = [[0, 0] for _ in self.books]
        self.fill_count = 0

    def _index(self, symbol, timestamp_ns):
        symbol = self.aliases.get(symbol, symbol)
        if symbol not in self._times or timestamp_ns > self.horizon_ns:
            raise ValueError('execution/capacity lookup outside the declared native feed')
        index = bisect_right(self._times[symbol], timestamp_ns) - 1
        if index < 0:
            raise ValueError('execution precedes its first native book snapshot')
        return self._indices[symbol][index]

    def consume(self, *, instrument_id, timestamp_ns, signed_quantity):
        index = self._index(instrument_id, timestamp_ns)
        side = 1 if Decimal(str(signed_quantity)) > 0 else 0
        quantity = _lots(abs(Decimal(str(signed_quantity))), self.steps[instrument_id])
        if not quantity:
            raise ValueError('nonzero actual native fill required')
        self.used[index][side] += quantity
        self.fill_count += 1
        if self.used[index][side] > self.books[index][5 + side]:
            raise ValueError('actual native fills exceed declared per-side vertex liquidity')

    def remaining(self, symbol, side, timestamp_ns):
        index = self._index(symbol, timestamp_ns)
        column = 1 if side > 0 else 0
        return self.books[index][5 + column] - self.used[index][column]

    def proof(self):
        values = dict(schema='nautilus-native-liquidity-facts-v1', books=self.books,
                      steps=self.steps, used=tuple(tuple(row) for row in self.used),
                      fill_count=self.fill_count, horizon_ns=self.horizon_ns)
        values['identity'] = hashlib.sha256(json.dumps(values, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        return values


def verify_native_liquidity(proof, facts):
    if type(proof) is not dict or proof.get('schema') != 'nautilus-native-liquidity-facts-v1':
        raise ValueError('typed native liquidity proof required')
    values = {k: v for k, v in proof.items() if k != 'identity'}
    identity = hashlib.sha256(json.dumps(values, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if identity != proof.get('identity') or len(facts) != proof['fill_count']:
        raise ValueError('native liquidity proof identity/fill count mismatch')
    steps = proof['steps']
    books = tuple((ts, bar, s, phase, price, Decimal(bid) * Decimal(steps[s]),
                   Decimal(ask) * Decimal(steps[s])) for ts, bar, s, phase, price, bid, ask in proof['books'])
    observer = NautilusLiquidityObserverV1(books, {s: s for s in steps}, steps, proof['horizon_ns'])
    for fact in facts:
        observer.consume(instrument_id=fact.instrument_id, timestamp_ns=fact.timestamp_ns,
                         signed_quantity=fact.signed_quantity)
    if observer.proof() != proof:
        raise ValueError('native liquidity counters differ from actual committed fills')
