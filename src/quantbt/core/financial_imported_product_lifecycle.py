"""Bind native linear futures state and pending events to their original owner."""

from dataclasses import dataclass
from hashlib import sha256

from .financial_actual_clock import require
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeUnavailable

CAPABILITY = 'financial_imported_product_lifecycle_v1'
EXPIRY_HANDOFF_CAPABILITY = 'financial_expiry_boundary_handoff_v1'
SEED_ROLE = 'imported_product_lifecycle'
_EXPIRIES = ('expiry', 'expiry_retire_orders_v1')
_KINDS = frozenset(('definition', 'fixing', 'payment', *_EXPIRIES))


@dataclass(frozen=True, slots=True)
class ProductLifecycleHandoff:
    body: bytes
    scheduled: tuple[tuple[int, tuple[int, ...]], ...]

    def digest(self):
        return sha256(_encode((sha256(self.body).hexdigest(), self.scheduled))).hexdigest()


def _validate(packet):
    require(type(packet) is ProductLifecycleHandoff and type(packet.body) is bytes
            and 0 < len(packet.body) <= 2 * 1024**2 and type(packet.scheduled) is tuple
            and len(packet.scheduled) <= 4096, 'invalid native product lifecycle handoff')
    seen = set()
    for identity, owners in packet.scheduled:
        require(type(identity) is int and 0 <= identity < 1 << 56 and identity not in seen
                and type(owners) is tuple and owners and all(type(n) is int and 0 <= n < 1 << 32 for n in owners)
                and tuple(sorted(set(owners))) == owners, 'invalid scheduled native product owners')
        seen.add(identity)


def read_product_lifecycle(native):
    reader = getattr(native, 'financial_imported_product_lifecycle_v1', None)
    packet = reader() if callable(reader) else None
    if packet is None:
        return None
    require(type(packet) is tuple and len(packet) == 2 and type(packet[1]) is list,
            'exact native product lifecycle handoff required')
    value = ProductLifecycleHandoff(packet[0], tuple((identity, tuple(owners)) for identity, owners in packet[1]))
    _validate(value)
    return value


def product_rows(pages, section):
    name = 'carry.products.' + section
    return pages.rows(name) if name in pages.metadata()['sections'] else ()


def validate_product_lifecycle_transition(previous, current):
    for section, keys in (('profiles', ('instrument',)), ('fixings', ('fixing_id',)), ('closed', ('account', 'instrument'))):
        completed = {tuple(row[k] for k in keys): row for row in product_rows(current, section)}
        require(all(completed.get(tuple(row[k] for k in keys)) == row for row in product_rows(previous, section)),
                'sealed product definition, fixing or closure changed across the native boundary')


def verify_product_lifecycle(segment, packet, previous, source):
    if segment.pages.metadata()['financial_status'] == 'UNPRICEABLE':
        from .financial_fx_source import FinancialActionFxSourceV1
        require(packet is not None and type(source) is FinancialActionFxSourceV1 and source.clock_binding is not None
                and source.segment == segment and source.clock_binding.clock.metadata().get('expiry_state_only') is True,
                'unpriced predecessor requires audited native expiry state')
    if packet is None:
        require(segment.product_lifecycle_digest is None, 'sealed product lifecycle handoff was removed')
        return
    _validate(packet)
    require(packet.digest() == segment.product_lifecycle_digest, 'product lifecycle differs from its native segment')
    if not packet.scheduled:
        return
    from .financial_execution_binding import _component
    from .financial_fx_source import FinancialActionFxSourceV1

    if type(source) is not FinancialActionFxSourceV1 or source.clock_binding is None:
        raise OutcomeUnavailable('scheduled products require the sealed original dispatch clock')
    source.validate()
    require(source.segment == segment, 'product clock belongs to a different prior owner')
    actual = {row['event_id'] for row in source.clock_binding.clock.events()}
    declared = {}
    closing = segment.binding.executed.request.closing_ns
    requests = source.request if type(source.request) is tuple else (source.request,)
    for request in requests:
        bundle = _component(request)[0].product_bundle
        if bundle is not None:
            for row in bundle.events:
                if row.kind in _KINDS and row.available_at > closing:
                    require(declared.setdefault(row.event_id, row) == row, 'scheduled product input changed')
    known = dict(previous.scheduled) if previous is not None else {}
    claims = {row['claim_id']: row['account'] for row in product_rows(segment.pages, 'claims')}
    instrument_owners = {}
    for row in segment.pages.rows('account.terminal_positions'):
        if row['lots']:
            instrument_owners.setdefault(row['instrument'], set()).add(row['account'])
    for identity, row in declared.items():
        if row.kind in _EXPIRIES:
            account, instrument = row.payload[:2]
            claims[identity] = account
            instrument_owners.setdefault(instrument, set()).add(account)
    for identity, owners in packet.scheduled:
        require(identity not in actual and set(owners) <= set(segment.binding.plan.accounts),
                'pending product has a foreign owner or already dispatched')
        if identity in known:
            require(owners == known[identity], 'pending product changed its inherited owner')
            continue
        row = declared.get(identity)
        require(row is not None, 'pending product lacks its sealed original input')
        if row.kind in _EXPIRIES:
            expected = (row.payload[0],)
        elif row.kind == 'payment':
            expected = (claims.get(row.payload[0]),)
        else:
            instrument = row.profile.instrument if row.kind == 'definition' else row.payload[0]
            expected = tuple(sorted(instrument_owners.get(instrument, ())))
        require(expected == owners, 'pending product differs from its original account roster')
