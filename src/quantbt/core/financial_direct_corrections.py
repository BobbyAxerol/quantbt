"""Bind raw position corrections to their native journal, clock and receipt."""
from dataclasses import dataclass, replace

from .financial_action_cash import require
from .financial_correction_history import _replacement, detached_fill_corrections
from .financial_model_restatement import validate_claim_revision

CAPABILITY = 'financial_imported_position_corrections_v1'
CLAIM_CAPABILITY = 'financial_imported_position_claim_corrections_v1'
_CARRY_BASE = 1 << 62


@dataclass(frozen=True, slots=True)
class RawPositionCorrection:
    operation: dict
    account: int
    instrument: int
    position: tuple | None = None
    claims: tuple = ()

    def receipt_kind(self):
        return 'position_claim_correction' if self.claims else 'position_correction'

    def receipt_operations(self):
        return self.operation, *self.claims


def qualifies(operation):
    replacement = operation.replacement
    return (operation.kind == 'correction' and len(operation.payload) == 1
            and operation.economic_at == operation.available_at
            and replacement is not None and replacement.kind == 'position_fill'
            and len(replacement.payload) == 3 and replacement.operation_id == operation.payload[0]
            and replacement.reservation_id is None and operation.reservation_id is None)


def _authorization_roster(pairs):
    result = {}
    for identity, event in pairs:
        require(identity not in result, 'ambiguous native product correction authorization')
        result[identity] = event
    return result


def native_authorizations(native):
    return _authorization_roster((int(row[4]), int(row[0]))
                                 for row in native.product_trace_metadata.reshape(-1, 10) if int(row[3]) == 9)


def _sealed_authorizations(source):
    products = source.component.product_bundle
    return _authorization_roster((event.payload[0], event.event_id)
                                 for event in (() if products is None else products.events)
                                 if event.kind == 'authorize_fill_restatement_v3')


def _claim_packets(pages, rows, clock, corrections, predecessors, authorizations):
    claims = {row['operation_id']: row for row in rows if row['parent_row'] is None
              and row['kind'] == 'ModeledSettlementRevisionV3' and row['causation_id'] in corrections}
    if not claims:
        return {}
    events = {event['event_id']: event for event in clock.events()}
    approvals = authorizations()
    targets = {row['settlement_operation_id'] for row in claims.values()}
    postings = {identity: [] for identity in claims}
    for posting in pages.rows('account.cash_postings'):
        if posting['operation_id'] in postings:
            postings[posting['operation_id']].append(posting)
    origins = {}
    totals = {}
    packets = {}
    tapes = (*(prefix.rows('account.operations') for prefix in predecessors), rows)
    for tape in tapes:
        for row in tape:
            if row['parent_row'] is not None:
                continue
            identity = row['operation_id']
            if identity in targets:
                require(identity not in origins and row['kind'] == 'PositionSettlement' and row['close'],
                        'raw product correction lacks its original linear expiry')
                origins[identity] = row
                totals[identity] = row['payout_count'], row['revision']
            if row['kind'] != 'ModeledSettlementRevisionV3' or row['settlement_operation_id'] not in targets:
                continue
            target = row['settlement_operation_id']
            require(target in totals, 'raw product correction precedes its original expiry')
            if tape is rows and identity in claims:
                correction = corrections[row['causation_id']].operation
                approval = events.get(approvals.get(correction['operation_id']))
                origin = events.get(correction['operation_id'])
                require(approval is not None and origin is not None and correction['causation_id'] == approval['event_id']
                        and (approval['actor'], approval['phase']) == ('Exchange', 'Observation')
                        and approval['available_at'] == correction['available_at']
                        and approval['dispatch_ordinal'] < origin['dispatch_ordinal']
                        and _CARRY_BASE <= identity < 1 << 63 and identity % 16 == 15,
                        'raw product correction lacks its original dispatched authorization')
                validate_claim_revision(row, correction, rows[correction['replacement_row']], origins[target],
                                        *totals[target], postings[identity])
                packets.setdefault(correction['operation_id'], []).append(row)
            totals[target] = row['revised_total'], row['revision']
    return packets


def raw_position_corrections(pages, clock, detached, predecessors, authorizations):
    """Return correcting roots with their committed position and product claim effects."""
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
            corrections[identity] = RawPositionCorrection(row, replacement['account'], replacement['instrument'])
        previous[target] = rows[row['replacement_row']]
    require(corrections.keys() == identities, 'raw correction clock differs from its native journal')
    for posting in pages.rows('account.position_postings'):
        identity = posting['operation_id']
        if identity not in corrections:
            continue
        correction = corrections[identity]
        before = tuple(posting['before_' + key] for key in ('lots', 'average_entry', 'realized_native_count'))
        after = tuple(posting['after_' + key] for key in ('lots', 'average_entry', 'realized_native_count'))
        require(correction.position is None and before != after
                and (posting['account'], posting['instrument']) == (correction.account, correction.instrument)
                and all(posting[key] == correction.operation[key] for key in ('source_event_id', 'economic_at', 'available_at')),
                'raw position correction differs from its native position effects')
        corrections[identity] = replace(correction, position=(correction.instrument, before, after))
    for identity, claims in _claim_packets(pages, rows, clock, corrections, predecessors, authorizations).items():
        corrections[identity] = replace(corrections[identity], claims=tuple(claims))
    return corrections


def sealed_raw_position_corrections(segment, source, predecessor_pages):
    predecessors = tuple(predecessor_pages)
    detached = detached_fill_corrections(segment.pages, predecessors)
    return raw_position_corrections(segment.pages, source.clock_binding.clock, detached, predecessors,
                                    lambda: _sealed_authorizations(source))
