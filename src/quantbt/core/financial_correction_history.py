"""Join a late recorded correction to its original audited fill."""
from dataclasses import dataclass

from .financial_action_cash import require


@dataclass(frozen=True, slots=True)
class DetachedFillCorrection:
    original_pages: object
    original: dict
    prior_pages: object
    prior: dict
    replacement: dict


def detached_fill_corrections(pages, predecessors):
    operations = pages.rows('account.operations')
    local = {row['operation_id'] for row in operations if row['parent_row'] is None}
    detached = [row for row in operations if row['parent_row'] is None
                and row['kind'] == 'Correction' and row['target'] not in local]
    if not detached:
        return {}
    targets = {row['target'] for row in detached}
    originals, current = {}, {}
    for prefix in predecessors:
        rows = prefix.rows('account.operations')
        for row in rows:
            if row['parent_row'] is not None:
                continue
            identity = row['operation_id']
            if identity in targets:
                require(row['kind'] == 'PositionFill' and identity not in originals,
                        'detached correction target is ambiguous or lacks its original position fill')
                originals[identity] = current[identity] = (prefix, row)
            if row['kind'] == 'Correction' and row['target'] in targets:
                target = row['target']
                require(target in originals, 'detached correction target lacks its original audited fill')
                current[target] = (prefix, _replacement(row, rows, originals[target][1], current[target][1]))
    links = {}
    for row in detached:
        target = row['target']
        require(target in originals, 'detached correction target lacks its original audited fill')
        original_pages, original = originals[target]
        prior_pages, prior = current[target]
        replacement = _replacement(row, operations, original, prior)
        links[row['operation_id']] = DetachedFillCorrection(original_pages, original, prior_pages, prior, replacement)
        current[target] = (pages, replacement)
    return links


def _replacement(correction, rows, original, prior):
    index = correction['replacement_row']
    require(type(index) is int and 0 <= index < len(rows), 'detached correction lacks its replacement row')
    value = rows[index]
    require(value['kind'] == 'PositionFill' and value['parent_row'] == correction['row']
            and all(value[key] == original[key] for key in ('operation_id', 'source_event_id',
                'economic_at', 'account', 'instrument', 'definition_revision'))
            and value['revision'] == prior['revision'] + 1
            and value['available_at'] == correction['available_at'] >= prior['available_at'],
            'detached correction changes the original fill identity, scope or revision')
    return value
