"""Exact closed linear expiry claims at a detached V6 owner boundary."""
from collections import defaultdict

from .financial_action_cash import require

CAPABILITY = 'financial_imported_product_claims_v1'
_CLAIMS = 'carry.products.claims'
_FIELDS = ('account', 'instrument', 'currency', 'remaining', 'amount', 'earliest_payment', 'revision')


def imported_product_claims(pages, *, include_settled=False):
    if _CLAIMS not in pages.metadata()['sections']:
        return ()
    closed = {(row['account'], row['instrument']) for row in pages.rows('carry.products.closed')}
    rows = tuple(row for row in pages.rows(_CLAIMS)
                 if row['remaining'] or include_settled and (row['account'], row['instrument']) in closed)
    if not rows:
        return ()
    profiles = {row['instrument']: row for row in pages.rows('carry.products.profiles')}
    require(len({row['claim_id'] for row in rows}) == len(rows), 'duplicate imported product claim')
    liabilities = defaultdict(lambda: [0, 0])
    for row in rows:
        owner, instrument, currency, remaining, _, due, _ = (row[k] for k in _FIELDS)
        profile = profiles.get(instrument)
        require((owner, instrument) in closed and profile is not None and profile['kind'] == 'LinearFuture'
                and (profile['settlement'], profile['earliest_payment']) == (currency, due),
                'imported product claim requires a closed linear expiry and its original settlement terms')
        if remaining:
            liabilities[owner, currency][int(remaining < 0)] += abs(remaining)
    for row in pages.rows('account.terminal_transfer_claims'):
        liabilities[row['from'], row['currency']][0] += row['count']
    observed = {(row['account'], row['currency']): [row['receivable'], row['payable']]
                for row in pages.rows('account.terminal_balances') if row['receivable'] or row['payable']}
    require(dict(liabilities) == observed, 'imported product claims do not reconcile to native settlement buckets')
    return tuple((row['claim_id'], *(row[k] for k in _FIELDS)) for row in rows)


def validate_product_claim_transition(prior, segment, *, detached=None, predecessors=()):
    inherited = imported_product_claims(prior, include_settled=bool(detached))
    if not inherited and not detached:
        return False
    pages = segment.pages
    has_claims = _CLAIMS in pages.metadata()['sections']
    terminal = {row['claim_id']: row for row in pages.rows(_CLAIMS)} if has_claims else {}
    revisions = defaultdict(list)
    for row in pages.rows('account.operations'):
        if row['parent_row'] is None and row['kind'] == 'ModeledSettlementRevisionV3':
            revisions[row['settlement_id']].append(row)
    missing = revisions.keys() - {row[0] for row in inherited}
    for earlier in reversed(predecessors):
        if not missing:
            break
        for row in imported_product_claims(earlier, include_settled=True):
            if row[0] in missing:
                require(not row[4], 'a revised archived product claim must have been fully paid at handoff')
                inherited += (row,)
                missing.remove(row[0])
    inherited = tuple(row for row in inherited if row[4] or row[0] in terminal or row[0] in revisions)
    if not inherited:
        return False
    request = segment.binding.executed.request
    root_import = getattr(request, 'action_import_identity', None)
    require(callable(root_import) and root_import() is not None,
            'outstanding product claims require a sealed native stream handoff')
    require(has_claims, 'imported native product claim rows are missing')
    for identity, owner, instrument, currency, initial, total, due, revision in inherited:
        for change in revisions.get(identity, ()):
            link = (detached or {}).get(change['causation_id'])
            require(link is not None and (link.original['account'], link.original['instrument']) == (owner, instrument),
                    'imported expiry revision lacks its recorded predecessor fill')
            origins = [row for prefix in predecessors for row in prefix.rows('account.operations')
                       if row['parent_row'] is None and row['operation_id'] == change['settlement_operation_id']]
            require(len(origins) == 1 and origins[0]['kind'] == 'PositionSettlement'
                    and (origins[0]['account'], origins[0]['instrument'], origins[0]['payout_currency'],
                         origins[0]['correlation_id']) == (owner, instrument, currency, identity),
                    'imported expiry revision changed the original settlement')
            remaining = change['previous_remaining']
            require((change['account'], change['instrument'], change['currency'], change['previous_total'],
                     change['revision']) == (owner, instrument, currency, total, revision + 1)
                    and min(initial, 0) <= remaining <= max(initial, 0)
                    and change['revised_total'] - change['revised_remaining'] == total - remaining,
                    'imported expiry revision changes physical identity or previously paid cash')
            total, initial, revision = change['revised_total'], change['revised_remaining'], change['revision']
        row = terminal.get(identity)
        require(row is not None and (row['account'], row['instrument'], row['currency'], row['amount'],
                row['earliest_payment'], row['revision']) == (owner, instrument, currency, total, due, revision)
                and min(initial, 0) <= row['remaining'] <= max(initial, 0),
                'imported native product claim identity or outstanding amount changed')
    return True
