"""Sealed native settlement payment effects with a future client receipt."""
from dataclasses import astuple, dataclass, replace

from .financial_action_cash import SIGNS, require
from .outcome_source import OutcomeUnavailable


CAPABILITY = 'financial_imported_product_receipts_v1'
SEED_ROLE = 'imported_product_receipts'
_CARRY_BASE = 1 << 62
_PAYMENT_KINDS = ('SettleReceivable', 'SettlePayable')


@dataclass(frozen=True, slots=True)
class PendingProductReceipt:
    event_id: int
    original_event: int
    source_event: int
    account: int
    economic_at: int
    available_at: int
    received_at: int
    operations: tuple
    effects: tuple

    def wire(self):
        return astuple(self)

    def original(self):
        return self.wire()[1:]


def ordered_product_receipts(receipts):
    return tuple(sorted(receipts, key=lambda receipt: (receipt.received_at, receipt.event_id)))


def _payment_effects(operations, cash, source, owner):
    base = _CARRY_BASE + source * 16
    payment = operations.get(base)
    fee = operations.get(base + 14)
    require(payment is not None and payment['kind'] in _PAYMENT_KINDS and payment['count'] > 0
            and payment['account'] == owner and payment['correlation_id'] == source
            and (fee is None or (fee['kind'], fee['account'], fee['correlation_id']) == ('Fee', owner, source)),
            'pending product receipt lacks its original payment journal')
    ids = (base,) if fee is None else (base, base + 14)
    buckets = {name: index for index, name in enumerate(SIGNS)}
    amounts = {}
    for identity in ids:
        for row in cash.get(identity, ()):
            require(row['account'] == owner and row['bucket'] in buckets,
                    'pending product receipt has an unrelated native posting')
            cells = amounts.setdefault(row['currency'], [0] * len(buckets))
            cells[buckets[row['bucket']]] += row['after_count'] - row['before_count']
    effects = tuple((currency, tuple(values)) for currency, values in sorted(amounts.items()) if any(values))
    require(effects, 'pending product payment has no native balance effects')
    return ids, effects, payment


def _ledger(pages):
    operations = {row['operation_id']: row for row in pages.rows('account.operations') if row['parent_row'] is None}
    cash = {}
    for row in pages.rows('account.cash_postings'):
        cash.setdefault(row['operation_id'], []).append(row)
    return operations, cash


def capture_product_receipts(native, pages, roster, events, inherited):
    carried = [row for row in roster if events.get(row[1], {}).get('role') == SEED_ROLE]
    require(len(carried) == len(inherited), 'native receipt seed differs from sealed predecessor')
    pending = []
    for row, receipt in zip(carried, inherited, strict=True):
        event, _, _, order, owner, received, dispatch = row
        require(order is None and (owner, received) == (receipt.account, receipt.received_at),
                'native inherited receipt owner or receive clock changed')
        if dispatch is not None:
            observed = events[event]
            require((observed['economic_at'], observed['available_at']) == (receipt.economic_at, receipt.available_at),
                    'native inherited receipt economic or availability clock changed')
        else:
            pending.append(replace(receipt, event_id=event))
    trace = {int(row[0]): int(row[1]) for row in native.product_trace_metadata.reshape(-1, 10) if row[3] == 4}
    local = [row for row in roster if row[1] in trace and row[3] is None and row[-1] is None]
    if local:
        operations, cash = _ledger(pages)
        for event, source, _report, _, owner, received, _ in local:
            require(trace[source] == owner, 'pending product receipt disagrees with its actual native owner')
            origin = events[source]
            ids, effects, payment = _payment_effects(operations, cash, source, owner)
            require((origin['economic_at'], origin['available_at'], origin['received_at']) ==
                    (payment['economic_at'], payment['available_at'], received), 'pending product receipt clocks differ')
            pending.append(PendingProductReceipt(event, event, source, owner, origin['economic_at'],
                                                 origin['available_at'], received, ids, effects))
    return ordered_product_receipts(pending)


def validate_pending_product_receipts(segment, rows, predecessor, source):
    opening = segment.binding.executed.request.opening_ns
    closing = segment.binding.executed.request.closing_ns
    require(type(rows) is tuple and all(type(row) is PendingProductReceipt for row in rows)
            and rows == ordered_product_receipts(rows), 'invalid sealed pending product receipt roster')
    if not rows:
        return
    previous = {row.original() for row in predecessor}
    origins = set()
    operations = cash = events = None
    for row in rows:
        require(all(type(value) is int for value in row.wire()[:7])
                and row.economic_at <= row.available_at <= closing < row.received_at
                and row.original() not in origins, 'invalid original pending product receipt')
        origins.add(row.original())
        if row.original() in previous:
            require(row.available_at <= opening, 'inherited receipt became a new local payment')
        else:
            if events is None:
                from .financial_fx_source import FinancialActionFxSourceV1
                if type(source) is not FinancialActionFxSourceV1 or source.clock_binding is None:
                    raise OutcomeUnavailable('pending product receipt requires the sealed original dispatch clock')
                source.validate()
                require(source.segment == segment, 'product receipt clock belongs to a different prior owner')
                events = {event['event_id']: event for event in source.clock_binding.clock.events()}
                operations, cash = _ledger(segment.pages)
            identity = getattr(segment.binding.executed.request, 'action_import_identity', None)
            if callable(identity) and identity() is not None:
                require(row.available_at > opening, 'pending product receipt lacks its sealed predecessor')
            ids, effects, operation = _payment_effects(operations, cash, row.source_event, row.account)
            require(row.original_event == row.event_id and (ids, effects, operation['economic_at'], operation['available_at'])
                    == (row.operations, row.effects, row.economic_at, row.available_at),
                    'pending product receipt does not match its sealed original payment')
            origin = events.get(row.source_event)
            require(origin is not None and row.event_id not in events and (origin['actor'], origin['phase'],
                    origin['economic_at'], origin['available_at'], origin['received_at']) ==
                    ('Exchange', 'Scheduled', row.economic_at, row.available_at, row.received_at),
                    'pending product receive clock differs from its sealed original dispatch')
