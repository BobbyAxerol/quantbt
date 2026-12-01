"""Identify original funding payment effects and their native discharge clocks."""
from .financial_actual_clock import require

_CARRY_OPERATION_BASE = 1 << 62


def funding_payment_owners(pages, accounts, carried=()):
    """Separate original payment events with and without an account operation."""
    if 'carry.funding_payments' not in pages.metadata()['sections']:
        return {}, {}
    payments = {row['payment_id']: row for row in pages.rows('carry.funding_payments')}
    if not payments:
        return {}, {}
    entitlements = {row['entitlement_id']: row for row in pages.rows('carry.entitlements')}
    effects = {}
    for row in pages.rows('account.operations'):
        identity = row['correlation_id']
        if row['parent_row'] is not None or identity not in payments:
            continue
        # CarrySession::operation reserves sixteen operation IDs per event.
        # An account input may independently reuse the same correlation ID.
        slot = row['operation_id'] - (_CARRY_OPERATION_BASE + identity * 16)
        if ((slot == 0 and row['kind'] == 'SettledCashflow' and row['channel'] == 'Funding' and row['count'])
                or (slot == 14 and row['kind'] == 'Fee')):
            effects.setdefault(identity, set()).add(row['account'])
    posted, unposted = {}, {}
    for identity, payment in payments.items():
        if identity in carried:
            continue
        entitlement_id = payment['entitlement']
        entitlement = entitlements.get(entitlement_id)
        require(entitlement is not None and entitlement['paid'] and entitlement['account'] in accounts,
                'funding payment lacks a paid entitlement for its physical owner')
        owner = entitlement['account']
        if identity in effects:
            require(effects[identity] == {owner}, 'funding payment operations disagree on the physical owner')
            posted[identity] = owner
        else:
            # The payment row is the current vintage. A later correction has
            # its own event ID even when it is the first funding cash posting.
            require(payment['amount'] == 0 or payment['revision'] > 0,
                    'nonzero original funding payment lacks its native account operation')
            unposted[identity] = owner, entitlement_id
    return posted, unposted


def funding_discharge_clocks(unposted, events, carried=()):
    """Use the original exchange dispatch for a payment with no account effect."""
    discharges = []
    seed = next((row for row in events.values() if row['role'] == 'imported_funding'), None)
    for identity, (owner, entitlement_id) in sorted(unposted.items()):
        event, boundary = events.get(identity), events.get(entitlement_id)
        if boundary is None and entitlement_id in carried:
            boundary = seed
        require(boundary is not None and boundary['role'] in ('funding_entitlement', 'imported_funding')
                and event is not None and (event['actor'], event['phase'], event['role']) == ('Exchange', 'Scheduled', 'other')
                and boundary['dispatch_ordinal'] < event['dispatch_ordinal'],
                'funding discharge lacks its original entitlement and actual exchange dispatch')
        discharges.append((identity, owner, event['at_ns'], event['dispatch_ordinal']))
    return tuple(discharges)


def terminal_with_funding_discharges(terminal, discharges):
    latest = {owner: (at, dispatch) for owner, at, dispatch in terminal}
    for _, owner, at, dispatch in discharges:
        stamp = at, dispatch
        latest[owner] = max(latest.get(owner, stamp), stamp)
    return tuple((owner, *stamp) for owner, stamp in sorted(latest.items()))
