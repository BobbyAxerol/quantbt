"""Bind an audited funding schedule to its original native owner."""

from dataclasses import dataclass
from hashlib import sha256

from .financial_actual_clock import require
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeUnavailable

CAPABILITY = 'financial_imported_funding_handoff_v1'
SEED_ROLE = 'imported_funding'
FUNDING_KINDS = frozenset(('funding_entitlement', 'funding_payment', 'funding_correction'))


@dataclass(frozen=True, slots=True)
class FundingHandoff:
    body: bytes
    scheduled: tuple[tuple[int, int], ...]

    def digest(self):
        return sha256(_encode((sha256(self.body).hexdigest(), self.scheduled))).hexdigest()


def _row(row):
    return (type(row) is tuple and len(row) == 2 and type(row[0]) is int and 0 <= row[0] < 1 << 56
            and type(row[1]) is int and 0 <= row[1] < 1 << 32)


def _validate(packet):
    require(type(packet) is FundingHandoff and type(packet.body) is bytes
            and 0 < len(packet.body) <= 2 * 1024**2 and type(packet.scheduled) is tuple
            and len(packet.scheduled) <= 4096 and all(_row(row) for row in packet.scheduled)
            and len(dict(packet.scheduled)) == len(packet.scheduled),
            'invalid native funding handoff')


def read_funding_handoff(native):
    reader = getattr(native, 'financial_imported_funding_handoff_v1', None)
    packet = reader() if callable(reader) else None
    if packet is None:
        return None
    require(type(packet) is tuple and len(packet) == 2 and type(packet[1]) is list,
            'exact native funding handoff required')
    result = FundingHandoff(packet[0], tuple(packet[1]))
    _validate(result)
    return result


def funding_inputs(source):
    from .financial_execution_binding import _component

    requests = source.request if type(source.request) is tuple else (source.request,)
    inputs = {}
    for request in requests:
        bundle = _component(request)[0].carry_bundle
        if bundle is None:
            continue
        for row in bundle.events:
            if row.kind in FUNDING_KINDS:
                require(inputs.setdefault(row.event_id, row) == row, 'funding source event changed in the stream')
    return inputs


def funding_rows(pages, section):
    return pages.rows(section) if section in pages.metadata()['sections'] else ()


def imported_payment_ids(previous, pages):
    if previous is None or pages is None:
        return ()
    return tuple(row['payment_id'] for row in funding_rows(pages, 'carry.funding_payments'))


def imported_entitlement_ids(previous, pages):
    if previous is None or pages is None:
        return ()
    return tuple(row['entitlement_id'] for row in funding_rows(pages, 'carry.entitlements'))


def validate_funding_transition(prior, current):
    entitlements = {row['entitlement_id']: row for row in funding_rows(current, 'carry.entitlements')}
    payments = {row['payment_id']: row for row in funding_rows(current, 'carry.funding_payments')}
    for old in funding_rows(prior, 'carry.entitlements'):
        new = entitlements.get(old['entitlement_id'])
        require(new is not None and all(new[key] == old[key] for key in old if key != 'paid')
                and (not old['paid'] or new['paid']), 'funding entitlement changed across the native boundary')
    for old in funding_rows(prior, 'carry.funding_payments'):
        new = payments.get(old['payment_id'])
        require(new is not None and new['entitlement'] == old['entitlement'] and new['revision'] >= old['revision']
                and (new['revision'] > old['revision'] or new['amount'] == old['amount']),
                'funding payment changed without its original revision lineage')


def verify_funding_handoff(segment, packet, previous, source):
    if packet is None:
        require(segment.funding_handoff_digest is None, 'sealed funding handoff was removed')
        return
    _validate(packet)
    require(packet.digest() == segment.funding_handoff_digest, 'funding handoff differs from its native segment')
    if not packet.scheduled:
        return
    from .financial_fx_source import FinancialActionFxSourceV1
    if type(source) is not FinancialActionFxSourceV1 or source.clock_binding is None:
        raise OutcomeUnavailable('funding handoff requires the sealed original dispatch clock')
    source.validate()
    require(source.segment == segment, 'funding clock belongs to a different prior owner')
    actual = {row['event_id'] for row in source.clock_binding.clock.events()}
    inherited = dict(previous.scheduled) if previous is not None else {}
    closing = segment.binding.executed.request.closing_ns
    inputs = {identity: row for identity, row in funding_inputs(source).items() if row.available_at > closing}
    owners = {row['entitlement_id']: row['account'] for row in funding_rows(segment.pages, 'carry.entitlements')}
    payments = {row['payment_id']: row['entitlement'] for row in funding_rows(segment.pages, 'carry.funding_payments')}
    for identity, row in inputs.items():
        if row.kind == 'funding_entitlement':
            owners[identity] = row.payload[0]
        elif row.kind == 'funding_payment':
            payments[identity] = row.payload[0]
    for identity, owner in packet.scheduled:
        require(identity not in actual and owner in segment.binding.plan.accounts,
                'pending funding has a foreign owner or already dispatched')
        if identity in inherited:
            require(owner == inherited[identity], 'pending funding changed its inherited owner')
            continue
        row = inputs.get(identity)
        require(row is not None, 'pending funding lacks its sealed original input')
        if row.kind == 'funding_entitlement':
            expected = row.payload[0]
        elif row.kind == 'funding_payment':
            expected = owners.get(row.payload[0])
        else:
            expected = owners.get(payments.get(row.payload[0]))
        require(expected == owner, 'pending funding differs from its original account')
