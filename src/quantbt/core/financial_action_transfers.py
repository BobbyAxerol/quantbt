"""Native transfer claim and receipt ownership for physical actions."""

from collections import defaultdict

from .financial_action_cash import require


_TRANSFER_OPERATIONS = {
    'transfer_pending': 5, 'settle_transfer': 2, 'return_transfer': 2,
}
_TRANSFER_ROOTS = {'TransferPending', 'SettleTransfer', 'ReturnTransfer'}


def qualified_transfer_operation(operation):
    width = _TRANSFER_OPERATIONS.get(operation.kind)
    return (width is not None and len(operation.payload) == width
            and not operation.resources and operation.reservation_id is None)


def opening_claim_receivables(component):
    receivables = {}
    for claim in component.opening_transfer_claims:
        key = claim.source_account, claim.currency
        receivables[key] = receivables.get(key, 0) + claim.count
    return receivables


def _claim_rows(pages, section):
    rows = pages.rows('account.' + section + '_transfer_claims')
    claims = {row['claim_id']: (row['from'], row['to'], row['currency'], row['count']) for row in rows}
    require(len(claims) == len(rows), 'duplicate native action transfer claim')
    return claims


def validate_imported_claims(pages, component):
    claims = {claim.claim_id: (claim.source_account, claim.destination_account, claim.currency, claim.count)
              for claim in component.opening_transfer_claims}
    require(len(claims) == len(component.opening_transfer_claims)
            and claims == _claim_rows(pages, 'terminal'),
            'imported action history transfer claim identity mismatch')


def transfer_receipt_owners(pages, events, accounts):
    """Attribute a shared receipt through the exact raw operation and its postings."""
    roots = {row['operation_id']: row for row in pages.rows('account.operations')
             if row['parent_row'] is None and row['kind'] in _TRANSFER_ROOTS}
    if not roots:
        return {}
    claims = _claim_rows(pages, 'opening')
    postings = {identity: [] for identity in roots}
    flows = {identity: [] for identity in roots}
    fees = {operation['row']: defaultdict(int) for operation in roots.values()}
    for row in pages.rows('account.cash_postings'):
        if row['operation_id'] in postings:
            postings[row['operation_id']].append(row)
    for row in pages.rows('account.capital_flows'):
        if row['operation_id'] in flows:
            flows[row['operation_id']].append(row)
    for row in pages.rows('account.fees'):
        if row['operation_row'] in fees:
            fees[row['operation_row']][row['currency']] += row['count']
    receipts = {}
    for identity, operation in roots.items():
        event = events.get(identity)
        require(event is not None and (event['actor'], event['phase'], event['role']) ==
                ('Exchange', 'Execution', 'raw_financial')
                and all(event[key] == operation[key] for key in ('economic_at', 'available_at')),
                'native transfer lacks its original financial dispatch')
        claim, count, kind = operation['claim_id'], operation['count'], operation['kind']
        if kind == 'TransferPending':
            require(claim not in claims and count > 0, 'invalid native pending action transfer')
            sender, recipient, currency = (operation[key] for key in ('from', 'to', 'currency'))
            claims[claim] = sender, recipient, currency, count
            expected = [(sender, currency, 'Available', -count), (sender, currency, 'Receivable', count)]
        else:
            require(claim in claims, 'native transfer resolution lacks its original claim')
            sender, recipient, currency, remaining = claims[claim]
            require(0 < count <= remaining, 'native transfer exceeds its remaining claim')
            if count == remaining:
                del claims[claim]
            else:
                claims[claim] = sender, recipient, currency, remaining - count
            credited = recipient if kind == 'SettleTransfer' else sender
            expected = [(sender, currency, 'Receivable', -count), (credited, currency, 'Available', count)]
        require(sender != recipient and sender in accounts and recipient in accounts,
                'native transfer has unknown action ownership')
        actual = postings[identity]
        require([(row['account'], row['currency'], row['bucket'], row['after_count'] - row['before_count'])
                 for row in actual[:2]] == expected, 'native transfer receipt postings differ from the claim')
        fee_deltas = defaultdict(int)
        for row in actual[2:]:
            require((row['account'], row['bucket']) == (sender, 'Available'),
                    'native transfer fee was not booked on the sender')
            fee_deltas[row['currency']] += row['after_count'] - row['before_count']
        require({c: n for c, n in fee_deltas.items() if n} ==
                {c: -n for c, n in fees[operation['row']].items() if n},
                'native transfer fee postings differ from the committed charges')
        expected_flows = [(sender, recipient, currency, count)] if kind == 'SettleTransfer' else []
        require([(row['from'], row['to'], row['currency'], row['count']) for row in flows[identity]]
                == expected_flows, 'native transfer capital flow differs from the resolved claim')
        # The native V1 account column is null on effects spanning both owners.
        # Initiation and return only post to the sender, but resolve the shared claim.
        receipts[identity] = (None if kind == 'SettleTransfer' else sender, tuple(sorted((sender, recipient))))
    require(claims == _claim_rows(pages, 'terminal'), 'native action transfer claims do not reconcile')
    return receipts
