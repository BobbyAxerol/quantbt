"""Bind raw position corrections to their native journal, clock and receipt."""
from .financial_action_cash import require
from .financial_correction_history import _replacement, detached_fill_corrections

CAPABILITY = 'financial_imported_position_corrections_v1'


def qualifies(operation):
    replacement = operation.replacement
    return (operation.kind == 'correction' and len(operation.payload) == 1
            and operation.economic_at == operation.available_at
            and replacement is not None and replacement.kind == 'position_fill'
            and len(replacement.payload) == 3 and replacement.operation_id == operation.payload[0]
            and replacement.reservation_id is None and operation.reservation_id is None)


def raw_position_corrections(pages, clock, detached):
    """Return the exact correcting root and its optional position effect."""
    identities = {row['operation_id'] for row in clock.roots()
                  if row['binding'] == 'RAW_INPUT' and row['kind'] == 'Correction'}
    if not identities:
        return {}
    rows = pages.rows('account.operations')
    roots = {row['operation_id']: row for row in rows if row['parent_row'] is None}
    corrections = {}
    previous = {}
    for row in rows:
        if row['parent_row'] is not None or row['kind'] != 'Correction':
            continue
        identity, target = row['operation_id'], row['target']
        if identity in identities:
            link = detached.get(identity)
            original = roots.get(target) if link is None else link.original
            require(original is not None and original['kind'] == 'PositionFill'
                    and row['source_event_id'] == original['source_event_id'],
                    'raw position correction lacks its original audited fill')
            prior = previous.get(target, original)
            replacement = _replacement(row, rows, original, prior) if link is None else link.replacement
            corrections[identity] = (row, replacement['account'], replacement['instrument'], None)
        previous[target] = rows[row['replacement_row']]
    require(corrections.keys() == identities, 'raw correction clock differs from its native journal')
    for posting in pages.rows('account.position_postings'):
        identity = posting['operation_id']
        if identity not in corrections:
            continue
        operation, account, instrument, position = corrections[identity]
        before = tuple(posting['before_' + key] for key in ('lots', 'average_entry', 'realized_native_count'))
        after = tuple(posting['after_' + key] for key in ('lots', 'average_entry', 'realized_native_count'))
        require(position is None and before != after
                and (posting['account'], posting['instrument']) == (account, instrument)
                and all(posting[key] == operation[key] for key in ('source_event_id', 'economic_at', 'available_at')),
                'raw position correction differs from its native position effects')
        corrections[identity] = (operation, account, instrument, (instrument, before, after))
    return corrections


def sealed_raw_position_corrections(segment, clock, predecessor_pages):
    detached = detached_fill_corrections(segment.pages, predecessor_pages)
    return raw_position_corrections(segment.pages, clock, detached)
