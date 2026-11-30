"""Bind native terminal order report context to its original executed segment."""
from dataclasses import dataclass
from hashlib import sha256

from .financial_actual_clock import require
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeUnavailable

CAPABILITY = 'financial_imported_terminal_order_receipts_v1'
SEED_ROLE = 'imported_terminal_order_receipts'


def feedback_digest(body, pending):
    return sha256(_encode([sha256(body).hexdigest(), pending])).hexdigest()


@dataclass(frozen=True, slots=True)
class TerminalOrderFeedback:
    body: bytes
    pending: tuple
    monetary_exit_reports: tuple

    def digest(self):
        return feedback_digest(self.body, self.pending)

    def history_payload(self):
        return self.digest(), self.monetary_exit_reports


def read_terminal_order_feedback(native, roster=None):
    reader = getattr(native, 'financial_terminal_order_feedback_v1', None)
    packet = reader() if callable(reader) else None
    if packet is None:
        return None
    require(type(packet) is tuple and len(packet) == 2, 'exact native terminal order feedback required')
    body, ids = packet
    require(type(body) is bytes and 0 < len(body) <= 2 * 1024**2 and type(ids) is list
            and 0 < len(ids) <= 4096 and all(type(event) is int for event in ids)
            and len(set(ids)) == len(ids), 'invalid native terminal order feedback envelope')
    if roster is None:
        roster = native.financial_action_receipt_frontier_v1()['rows']
    expected = set(ids)
    pending = tuple(row[:6] for row in roster if row[0] in expected and row[3] is not None and row[-1] is None)
    require(tuple(row[0] for row in pending) == tuple(ids) and reader() == packet,
            'terminal feedback differs from the native pending order roster')
    return body, pending


def match_imported_order_receipts(roster, events, previous):
    pending = previous.pending if previous is not None else ()
    inherited = {row[2]: row for row in pending}
    actual = [row for row in roster if row[3] is not None and events.get(row[1], {}).get('role') == SEED_ROLE]
    require(len(actual) == len(inherited), 'terminal order receipt seed differs from the predecessor')
    expected_exits = previous.monetary_exit_reports if previous is not None else ()
    exits = set(expected_exits)
    matched = {}
    for event, _, report, order, account, at, _ in actual:
        row = inherited.pop(report, None)
        require(row is not None and row[3:] == (order, account, at),
                'native inherited order receipt changed identity, owner or time')
        matched[event] = report in exits
    return matched


def validate_pending_order_receipts(segment, packet, predecessor, source):
    expected = segment.terminal_feedback_digest
    if packet is None:
        require(expected is None, 'sealed terminal order feedback was removed')
        return ()
    require(type(packet) is TerminalOrderFeedback and type(packet.body) is bytes
            and 0 < len(packet.body) <= 2 * 1024**2 and type(packet.pending) is tuple
            and 0 < len(packet.pending) <= 4096 and all(type(row) is tuple and len(row) == 6
                and all(type(cell) is int for cell in row) for row in packet.pending)
            and packet.digest() == expected, 'terminal order feedback differs from the original native segment')
    from .financial_fx_source import FinancialActionFxSourceV1
    if type(source) is not FinancialActionFxSourceV1 or source.clock_binding is None:
        raise OutcomeUnavailable('terminal order feedback requires the sealed original dispatch clock')
    source.validate()
    require(source.segment == segment, 'terminal order clock belongs to a different prior owner')
    clock = source.clock_binding.clock
    closing = segment.binding.executed.request.closing_ns
    accounts = segment.binding.plan.accounts
    events = {row['event_id']: row for row in clock.events()}
    order_ids = {row['operation_id']: row['order_id'] for row in segment.pages.rows('carry.execution_links')
                 if row['operation_id'] is not None}
    exits = {(row['event_id'], order_ids[row['operation_id']]) for row in clock.roots()
             if row['binding'] == 'RECORDED_REPORT' and row['kind'] == 'PositionFill'
             and row['operation_id'] in order_ids}
    earlier = {row[2]: row for row in predecessor.pending} if predecessor is not None else {}
    earlier_exits = set(predecessor.monetary_exit_reports) if predecessor is not None else set()
    expected_exits = []
    report_ids = set()
    for event, cause, report, order, account, at in packet.pending:
        origin = events.get(cause)
        require(origin is not None and origin['actor'] == 'Exchange' and event not in events
                and report not in report_ids and account in accounts and at > closing,
                'invalid sealed pending terminal order clock or ownership')
        report_ids.add(report)
        if origin['role'] == SEED_ROLE:
            original = earlier.get(report)
            require(original is not None and original[3:] == (order, account, at),
                    'terminal order receipt lacks its sealed predecessor')
            if report in earlier_exits:
                expected_exits.append(report)
        elif (cause, order) in exits:
            expected_exits.append(report)
    require(packet.monetary_exit_reports == tuple(expected_exits), 'terminal order receipt monetary exit lineage changed')
    return tuple((account, event) for event, _, _, _, account, _ in packet.pending)
