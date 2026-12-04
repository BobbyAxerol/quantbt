"""Full native position-posting continuity for financial action completion."""
from .outcome_source import OutcomeInvalid


def _require(value, message):
    if not value:
        raise OutcomeInvalid(message)


def reconcile_action_positions(pages, accounts, operations):
    instruments = {r['instrument'] for r in pages.rows('account.plan_instruments')}
    known = {(a, i) for a in accounts for i in instruments}
    zero = (0, float(0.).hex(), 0)
    def state(rows):
        result = {}
        for row in rows:
            key = row['account'], row['instrument']
            _require(key in known and key not in result, 'unknown or duplicate native action position owner')
            result[key] = row['lots'], float(row['average_entry']).hex(), row['realized_native_count']
        return result
    current = state(pages.rows('account.opening_positions'))
    terminal = state(pages.rows('account.terminal_positions'))
    for row in pages.rows('account.position_postings'):
        key = row['account'], row['instrument']
        op = operations.get(row['operation_id'])
        _require(key in known and op is not None, 'position posting lacks a native action owner/operation')
        _require(all(row[k] == op[k] for k in ('source_event_id', 'economic_at', 'available_at')),
                 'native action position operation clock/identity mismatch')
        before = row['before_lots'], float(row['before_average_entry']).hex(), row['before_realized_native_count']
        after = row['after_lots'], float(row['after_average_entry']).hex(), row['after_realized_native_count']
        _require(current.get(key, zero) == before, 'native action position posting continuity mismatch')
        current[key] = after
    _require(all(current.get(key, zero) == terminal.get(key, zero) for key in known),
             'native action terminal positions do not reconcile')
