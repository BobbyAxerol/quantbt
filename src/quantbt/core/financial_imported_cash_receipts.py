"""Origin and effects of already-booked account feedback."""
from dataclasses import astuple, dataclass, fields, replace

from .financial_action_cash import SIGNS, require
from .financial_action_transfers import transfer_receipt_owners
from .financial_imported_product_receipts import SEED_ROLE, _ledger, ordered_product_receipts
from .financial_imported_order_receipts import SEED_ROLE as ORDER_SEED_ROLE, WORKING_SEED_ROLE
from .outcome_source import OutcomeUnavailable

CAPABILITY = 'financial_imported_cash_receipts_v1'
POSITION_CAPABILITY = 'financial_imported_position_receipts_v1'
CASH_SEED_ROLE = 'imported_cash_receipts'
_FUNDING = ('funding_payment', 'funding_correction')
_CARRY_BASE = 1 << 62


@dataclass(frozen=True, slots=True)
class PendingCashReceipt:
    event_id: int
    original_event: int
    source_event: int
    kind: str
    account: int | None
    affected: tuple
    economic_at: int
    available_at: int
    received_at: int
    operations: tuple
    effects: tuple
    position: tuple | None = None

    def __setstate__(self, state):
        if len(state) == 11:
            state = (*state, None)
        for member, value in zip(fields(self), state, strict=True):
            object.__setattr__(self, member.name, value)

    def wire(self):
        values = astuple(self)
        return values[:-1] if self.position is None else values

    def original(self):
        return self.wire()[1:]

    def closes_lots(self):
        if self.kind not in ('position', 'product_expiry'):
            return False
        _, before, after = self.position
        return closes_lots(before[0], after[0])


def unified_receipt_wire(receipt):
    """Lower a mixed roster in its original delivery order."""
    if type(receipt) is PendingCashReceipt:
        return receipt.wire()[:11]
    event, original, source, owner, economic, available, received, operations, effects = receipt.wire()
    return (event, original, source, 'product', owner, (owner,), economic, available, received, operations,
            tuple((owner, currency, counts) for currency, counts in effects))


def match_imported_receipts(roster, events, products, cash, *, terminal=False, working=False, receipt_only=None):
    inherited = ordered_product_receipts((*products, *cash))
    expected_role = WORKING_SEED_ROLE if working else ORDER_SEED_ROLE if terminal else CASH_SEED_ROLE if cash else SEED_ROLE
    seeded = [row for row in roster if row[3] is None
              and events.get(row[1], {}).get('role') in (SEED_ROLE, CASH_SEED_ROLE, ORDER_SEED_ROLE, WORKING_SEED_ROLE)]
    require(len(seeded) == len(inherited), 'native receipt seed differs from sealed predecessor')
    if seeded and working and receipt_only is not None:
        fallback_role = ORDER_SEED_ROLE if receipt_only else CASH_SEED_ROLE
        if events[seeded[0][1]]['role'] == fallback_role:
            expected_role = fallback_role
    matched = {}
    for row, receipt in zip(seeded, inherited, strict=True):
        event, cause, _, order, owner, received, dispatch = row
        require(events[cause]['role'] == expected_role and order is None
                and (owner, received) == (receipt.account, receipt.received_at),
                'native inherited receipt owner or receive clock changed')
        if dispatch is not None:
            observed = events[event]
            require((observed['economic_at'], observed['available_at']) == (receipt.economic_at, receipt.available_at),
                    'native inherited receipt economic or availability clock changed')
        matched[event] = receipt
    return matched


def _funding_rows(operations, source, owner):
    base = _CARRY_BASE + source * 16
    root, fee = operations.get(base), operations.get(base + 14)
    require((root is not None or fee is not None)
            and (root is None or root['kind'] == 'SettledCashflow' and root['channel'] == 'Funding'
                 and root['count'] != 0 and (root['account'], root['correlation_id']) == (owner, source))
            and (fee is None or (fee['kind'], fee['account'], fee['correlation_id']) == ('Fee', owner, source)),
            'pending funding receipt lacks its original funding journal')
    return tuple(row for row in (root, fee) if row is not None)


def _effects(cash, rows, affected, *, position=False):
    buckets = {name: index for index, name in enumerate(SIGNS)}
    changes = {}
    for operation in rows:
        for row in cash.get(operation['operation_id'], ()):
            require(row['account'] in affected and row['bucket'] in buckets,
                    'pending cash receipt has unrelated native posting')
            cells = changes.setdefault((row['account'], row['currency']), [0] * len(buckets))
            cells[buckets[row['bucket']]] += row['after_count'] - row['before_count']
    values = tuple((account, currency, tuple(cells)) for (account, currency), cells in sorted(changes.items()) if any(cells))
    cash_neutral_funding = (len(rows) == 2 and rows[0]['kind'] == 'SettledCashflow'
                            and rows[0]['channel'] == 'Funding' and rows[1]['kind'] == 'Fee' and bool(changes))
    require(values or cash_neutral_funding or position, 'pending cash receipt has no native effects or offsetting funding postings')
    return values


def closes_lots(before, after):
    return before != 0 and (after - before > 0) != (before > 0)


def raw_position_fills(pages, clock):
    """Bind original raw position facts to their one actual native position posting."""
    direct = {root['operation_id']: root['event_id'] for root in clock.roots()
              if root['binding'] == 'RAW_INPUT' and root['kind'] == 'PositionFill'}
    if not direct:
        return {}
    fills = {row['operation_id']: row for row in pages.rows('account.operations')
             if row['parent_row'] is None and row['operation_id'] in direct and row['lots']}
    positions = {}
    for posting in pages.rows('account.position_postings'):
        identity = posting['operation_id']
        fill = fills.get(identity)
        if fill is None:
            continue
        cause = direct[identity]
        before = tuple(posting['before_' + key] for key in ('lots', 'average_entry', 'realized_native_count'))
        after = tuple(posting['after_' + key] for key in ('lots', 'average_entry', 'realized_native_count'))
        require(cause == identity and cause not in positions and after[0] - before[0] == fill['lots']
                and all(posting[key] == fill[key] for key in (
                    'source_event_id', 'account', 'instrument', 'economic_at', 'available_at')),
                'direct position fill differs from its original native posting')
        positions[cause] = fill, (fill['instrument'], before, after)
    require(positions.keys() == fills.keys(), 'direct position fills lack complete native postings')
    return positions


def _booked_expiry(pages, operations, source):
    base = _CARRY_BASE + source * 16
    settlement = operations.get(base)
    require(settlement is not None and settlement['kind'] == 'PositionSettlement' and settlement['close']
            and settlement['correlation_id'] == source and settlement['source_event_id'] == base,
            'pending expiry lacks its original settlement operation')
    owner, instrument = settlement['account'], settlement['instrument']
    from .financial_imported_product_lifecycle import product_rows

    require(any((row['account'], row['instrument']) == (owner, instrument) for row in product_rows(pages, 'closed'))
            and any(row['instrument'] == instrument and row['kind'] == 'LinearFuture'
                    and row['expires_at'] <= settlement['economic_at'] for row in product_rows(pages, 'profiles'))
            and any((row['claim_id'], row['account'], row['instrument'], row['currency']) ==
                    (source, owner, instrument, settlement['payout_currency']) for row in product_rows(pages, 'claims')),
            'pending expiry lacks its native closure or claim')
    position = [row for row in pages.rows('account.position_postings') if row['operation_id'] == base]
    require(len(position) == 1, 'pending expiry requires its exact position posting')
    cell = position[0]
    require(all(cell[key] == settlement[key] for key in
                ('account', 'instrument', 'source_event_id', 'economic_at', 'available_at'))
            and cell['before_lots'] and cell['after_lots'] == 0, 'pending expiry position posting changed')
    before, after = (tuple(cell[side + '_' + key] for key in ('lots', 'average_entry', 'realized_native_count'))
                     for side in ('before', 'after'))
    fee = operations.get(base + 14)
    require(fee is None or (fee['kind'], fee['account'], fee['correlation_id']) == ('Fee', owner, source),
            'pending expiry fee differs from its original settlement')
    releases = sorted((row for row in operations.values() if row['kind'] == 'Release' and row['causation_id'] == base),
                      key=lambda row: row['operation_id'])
    require(all(row['economic_at'] == row['available_at'] == settlement['available_at']
                and row['correlation_id'] == source and 1 << 61 <= row['operation_id'] < _CARRY_BASE for row in releases),
            'pending expiry release differs from its original transaction')
    booked = (settlement, *(() if fee is None else (fee,)), *releases)
    return owner, (instrument, before, after), booked


def _declared_funding_owners(source, pages):
    events = () if source is None or source.component.carry_bundle is None else source.component.carry_bundle.events
    relevant = [event for event in events if event.kind in _FUNDING]
    if not relevant or 'carry.funding_payments' not in pages.metadata()['sections']:
        return {}
    payments = {row['payment_id']: row['entitlement'] for row in pages.rows('carry.funding_payments')}
    accounts = {row['entitlement_id']: row['account'] for row in pages.rows('carry.entitlements') if row['paid']}
    owners = {}
    for event in relevant:
        payment = event.event_id if event.kind == 'funding_payment' else event.payload[0]
        owner = accounts.get(payments.get(payment))
        if owner is not None:
            owners[event.event_id] = owner
    return owners


def capture_cash_receipts(pages, roster, events, imported, transfers, posted_funding, fx_source, positions, corrections,
                          inherited_funding=(), product_exits=()):
    candidates = [row for row in roster if row[3] is None and row[-1] is None]
    if not candidates:
        return ()
    operations, cash = _ledger(pages)
    funding = {**dict(inherited_funding), **posted_funding, **_declared_funding_owners(fx_source, pages)}
    pending = []
    for event, cause, _report, _, account, received, _ in candidates:
        inherited = imported.get(event)
        if inherited is not None:
            if type(inherited) is PendingCashReceipt:
                pending.append(replace(inherited, event_id=event))
            continue
        position = None
        if cause in positions:
            fill, position = positions[cause]
            expected = fill['account']
            affected = (expected,)
            rows = (fill,)
            kind = 'position'
        elif cause in corrections:
            correction = corrections[cause]
            expected, position = correction.account, correction.position
            affected = (expected,)
            rows = correction.receipt_operations()
            kind = correction.receipt_kind()
        elif cause in product_exits:
            expected, position, rows = _booked_expiry(pages, operations, cause)
            affected = (expected,)
            kind = 'product_expiry'
        elif cause in transfers:
            expected, affected = transfers[cause]
            rows = (operations[cause],)
            kind = 'transfer'
        else:
            root = operations.get(_CARRY_BASE + cause * 16)
            if cause not in funding and (root is None or root['kind'] != 'SettledCashflow' or root['channel'] != 'Funding'):
                continue
            expected = funding[cause] if cause in funding else root['account']
            affected = (expected,)
            rows = _funding_rows(operations, cause, expected)
            kind = 'funding'
        require(account == expected, 'pending cash receipt differs from its original owner')
        origin = events[cause]
        ids = tuple(row['operation_id'] for row in rows)
        pending.append(PendingCashReceipt(event, event, cause, kind, account, affected,
            origin['economic_at'], origin['available_at'], received, ids,
            _effects(cash, rows, affected, position=position is not None), position))
    return ordered_product_receipts(pending)


def validate_pending_cash_receipts(segment, rows, predecessor, source, predecessor_pages, inherited_funding=()):
    if not rows:
        require(type(rows) is tuple, 'invalid sealed pending cash receipt roster')
        return
    require(type(rows) is tuple and all(type(row) is PendingCashReceipt for row in rows)
            and rows == ordered_product_receipts(rows), 'invalid sealed pending cash receipt roster')
    opening = segment.binding.executed.request.opening_ns
    closing = segment.binding.executed.request.closing_ns
    previous = {row.original() for row in predecessor}
    origins = set()
    events = None
    positions = corrections = None
    for row in rows:
        require(row.kind in ('funding', 'transfer', 'position', 'position_correction', 'position_claim_correction', 'product_expiry')
                and (row.kind in ('position_correction', 'position_claim_correction')
                     or (row.kind in ('position', 'product_expiry')) == (row.position is not None))
                and row.economic_at <= row.available_at <= closing < row.received_at
                and row.original() not in origins, 'invalid original pending cash receipt')
        origins.add(row.original())
        if row.original() in previous:
            require(row.available_at <= opening, 'inherited cash receipt became a new local booking')
            continue
        root = getattr(segment.binding.executed.request, 'action_import_identity', None)
        require(not callable(root) or root() is None or row.available_at > opening,
                'pending cash receipt lacks its sealed predecessor')
        if events is None:
            from .financial_fx_source import FinancialActionFxSourceV1
            if type(source) is not FinancialActionFxSourceV1 or source.clock_binding is None:
                raise OutcomeUnavailable('pending cash receipt requires the sealed original dispatch clock')
            source.validate()
            require(source.segment == segment, 'cash receipt clock belongs to a different prior owner')
            events = {entry['event_id']: entry for entry in source.clock_binding.clock.events()}
            operations, cash = _ledger(segment.pages)
            transfers = transfer_receipt_owners(segment.pages, events, segment.binding.plan.accounts)
            funding = {**dict(inherited_funding), **_declared_funding_owners(source, segment.pages)}
        origin = events.get(row.source_event)
        require(origin is not None and row.original_event == row.event_id and row.event_id not in events
                and (origin['actor'], origin['economic_at'], origin['available_at']) ==
                    ('Exchange', row.economic_at, row.available_at), 'pending cash receipt lacks its original dispatch')
        if row.kind == 'position':
            if positions is None:
                positions = raw_position_fills(segment.pages, source.clock_binding.clock)
            fill, position = positions.get(row.source_event, (None, None))
            require(fill is not None and position == row.position and (row.account, row.affected) ==
                    (fill['account'], (fill['account'],))
                    and (origin['phase'], origin['role']) == ('Execution', 'raw_financial'),
                    'pending position receipt differs from its sealed native fill')
            booked = (fill,)
            receive_at = row.available_at + source.component.order_bundle.profile.feedback_latency_ns
        elif row.kind in ('position_correction', 'position_claim_correction'):
            if corrections is None:
                from .financial_direct_corrections import sealed_raw_position_corrections
                corrections = sealed_raw_position_corrections(segment, source, predecessor_pages)
            correction = corrections.get(row.source_event)
            require(correction is not None and correction.receipt_kind() == row.kind and correction.position == row.position
                    and (row.account, row.affected) == (correction.account, (correction.account,))
                    and (origin['phase'], origin['role']) == ('Execution', 'raw_financial'),
                    'pending position correction differs from its sealed native effects')
            booked = correction.receipt_operations()
            receive_at = row.available_at + source.component.order_bundle.profile.feedback_latency_ns
        elif row.kind == 'product_expiry':
            owner, position, booked = _booked_expiry(segment.pages, operations, row.source_event)
            require((row.account, row.affected, row.position) == (owner, (owner,), position)
                    and (origin['phase'], origin['role']) == ('Scheduled', 'other')
                    and (booked[0]['economic_at'], booked[0]['available_at']) == (row.economic_at, row.available_at),
                    'pending expiry differs from its sealed native settlement')
            receive_at = origin['received_at']
        elif row.kind == 'transfer':
            expected = transfers.get(row.source_event)
            require(expected == (row.account, row.affected), 'pending transfer receipt ownership changed')
            booked = (operations[row.source_event],)
            receive_at = row.available_at + source.component.order_bundle.profile.feedback_latency_ns
        else:
            require(row.source_event in funding and (row.account, row.affected) ==
                    (funding[row.source_event], (funding[row.source_event],))
                    and (origin['phase'], origin['role']) == ('Scheduled', 'other'),
                    'pending funding receipt ownership or phase changed')
            booked = _funding_rows(operations, row.source_event, row.account)
            receive_at = origin['received_at']
        require(row.received_at == receive_at, 'pending cash receive clock differs from the sealed original')
        require((row.operations, row.effects) == (tuple(op['operation_id'] for op in booked),
                _effects(cash, booked, row.affected, position=row.position is not None)),
                'pending cash receipt differs from its sealed original postings')
