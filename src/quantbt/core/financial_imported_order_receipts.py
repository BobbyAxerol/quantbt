"""Bind native terminal order report context to its original executed segment."""
from dataclasses import dataclass, fields
from hashlib import sha256

from .financial_actual_clock import require
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeUnavailable

CAPABILITY = 'financial_imported_terminal_order_receipts_v1'
MODELED_TERMINAL_CAPABILITY = 'financial_imported_modeled_terminal_receipts_v1'
MODELED_WORKING_CAPABILITY = 'financial_imported_modeled_working_orders_v1'
SEED_ROLE = 'imported_terminal_order_receipts'
WORKING_CAPABILITY = 'financial_imported_working_orders_v1'
CUMULATIVE_CAPABILITY = 'financial_imported_cumulative_order_history_v1'
CORRECTION_CAPABILITY = 'financial_imported_correction_history_v1'
COMPLETED_CORRECTION_CAPABILITY = 'financial_imported_completed_correction_v1'
WORKING_SEED_ROLE = 'imported_working_orders'


def feedback_digest(body, pending, working=(), scheduled=(), correction=None):
    payload = [sha256(body).hexdigest(), pending]
    if working or scheduled:
        payload.extend((working, scheduled))
    if correction is not None:
        payload.append(sha256(correction).hexdigest())
    return sha256(_encode(payload)).hexdigest()


def modeled_terminal_authority(request):
    return _modeled_authority(request, MODELED_TERMINAL_CAPABILITY)


def modeled_working_authority(request):
    return _modeled_authority(request, MODELED_WORKING_CAPABILITY)


def _modeled_authority(request, capability):
    from .financial_stream_binding import FinancialStreamRequestBindingV2

    return (type(request) is FinancialStreamRequestBindingV2
            and capability in request._root().context()[0].get('financial_transport_capabilities', ()))


@dataclass(frozen=True, slots=True)
class TerminalOrderFeedback:
    body: bytes
    pending: tuple
    monetary_exit_reports: tuple
    working: tuple = ()
    scheduled: tuple = ()
    correction: bytes | None = None

    def __setstate__(self, state):
        if len(state) == 3:
            state = (*state, (), ())
        if len(state) == 5:
            state = (*state, None)
        for member, value in zip(fields(self), state, strict=True):
            object.__setattr__(self, member.name, value)

    def digest(self):
        return feedback_digest(self.body, self.pending, self.working, self.scheduled, self.correction)

    def history_payload(self):
        return self.digest(), self.monetary_exit_reports

    def retains_order_history(self):
        return bool(self.working or self.scheduled) or self.correction is not None


def _scheduled_row(row):
    return (type(row) is tuple and len(row) == 3 and type(row[0]) is int
            and ((row[1] is None and row[2] is None) or (type(row[1]) is int and type(row[2]) is int)))


def _scheduled_recorded_reports(bundle, closing):
    from .order_recorded import OrderExecutionRecordedReport, OrderExecutionRecordedRestatementV2

    owners = {}
    for row in bundle.recorded_reports:
        if type(row) not in (OrderExecutionRecordedReport, OrderExecutionRecordedRestatementV2) or row.available_at <= closing:
            continue
        fact = row.operation
        if fact is None and row.mode == 'cumulative':
            owners[row.event_id] = row.order_id, None
        else:
            if fact is not None and fact.kind == 'correction':
                fact = fact.replacement
            if fact is not None and fact.kind == 'position_fill':
                owners[row.event_id] = row.order_id, fact.payload[0]
    return owners


def read_order_feedback(result, request, roster=None):
    native = result.native
    reader = getattr(native, 'financial_working_order_handoff_v1', None)
    packet = reader() if callable(reader) else None
    correction_reader = getattr(native, 'financial_imported_correction_handoff_v1', None)
    correction = None
    if packet is None:
        from .financial_stream_binding import FinancialStreamRequestBindingV2
        context = request._root().context()[0] if type(request) is FinancialStreamRequestBindingV2 else result.metadata
        terminal_history = (native.order_execution.report_mode != 'Cumulative'
                            or CUMULATIVE_CAPABILITY in context.get('financial_transport_capabilities', ()))
        if terminal_history and callable(correction_reader):
            reader = getattr(native, 'financial_terminal_correction_orders_v1', None)
            packet = reader() if callable(reader) else None
            correction = correction_reader() if packet is not None else None
        if correction is None:
            reader = getattr(native, 'financial_terminal_order_feedback_v1', None)
            packet = reader() if callable(reader) else None
        if packet is None:
            return None
        require(type(packet) is tuple and len(packet) == 2, 'exact native terminal order feedback required')
        body, ids = packet
        working = scheduled = ()
    else:
        require(type(packet) is tuple and len(packet) == 4, 'exact native working order handoff required')
        body, ids, working, scheduled = packet
        require(type(working) is list and len(working) <= 4096 and all(type(order) is int for order in working)
                and len(set(working)) == len(working) and type(scheduled) is list and len(scheduled) <= 4096
                and (working or scheduled) and all(_scheduled_row(row) for row in scheduled),
                'invalid native working order roster')
        working, scheduled = tuple(sorted(working)), tuple(scheduled)
        correction = correction_reader() if callable(correction_reader) else None
    retain_delivered = MODELED_TERMINAL_CAPABILITY in result.metadata.get('financial_transport_capabilities', ())
    require(type(body) is bytes and 0 < len(body) <= 2 * 1024**2 and type(ids) is list
            and (working or scheduled or ids or correction is not None or retain_delivered)
            and len(ids) <= 4096 and all(type(event) is int for event in ids)
            and len(set(ids)) == len(ids), 'invalid native terminal order feedback envelope')
    if roster is None:
        roster = native.financial_action_receipt_frontier_v1()['rows']
    expected = set(ids)
    pending = tuple(row[:6] for row in roster if row[0] in expected and row[3] is not None and row[-1] is None)
    require(tuple(row[0] for row in pending) == tuple(ids) and reader() == packet,
            'terminal feedback differs from the native pending order roster')
    require(correction is None or type(correction) is bytes and 0 < len(correction) <= 2 * 1024**2
            and correction_reader() == correction, 'invalid native correction handoff')
    return body, pending, working, scheduled, correction


def match_imported_order_receipts(roster, events, previous):
    pending = previous.pending if previous is not None else ()
    inherited = {row[2]: row for row in pending}
    actual = [row for row in roster if row[3] is not None and events.get(row[1], {}).get('role') in (SEED_ROLE, WORKING_SEED_ROLE)]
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
    request = segment.binding.executed.request
    modeled = modeled_terminal_authority(request)
    require(type(packet) is TerminalOrderFeedback and type(packet.body) is bytes
            and 0 < len(packet.body) <= 2 * 1024**2 and type(packet.pending) is tuple
            and (packet.pending or packet.retains_order_history() or modeled) and len(packet.pending) <= 4096
            and (not modeled or not packet.retains_order_history()
                 or modeled_working_authority(request) and (packet.working or packet.scheduled) and packet.correction is None)
            and type(packet.working) is tuple and packet.working == segment.working_order_ids
            and type(packet.scheduled) is tuple and len(packet.scheduled) <= 4096
            and all(_scheduled_row(row) for row in packet.scheduled)
            and (packet.correction is None or type(packet.correction) is bytes
                 and 0 < len(packet.correction) <= 2 * 1024**2)
            and all(type(row) is tuple and len(row) == 6 and all(type(cell) is int for cell in row) for row in packet.pending)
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
    scheduled = {row[0] for row in packet.scheduled}
    require(len(scheduled) == len(packet.scheduled) and scheduled.isdisjoint(events)
            and all((modeled and order is None and account is None)
                    or (order in packet.working and account in accounts) for _, order, account in packet.scheduled),
            'working order scheduled actions changed owner or dispatch state')
    prior_scheduled = set(predecessor.scheduled) if predecessor is not None else set()
    market = {event for event, order, _ in packet.scheduled if order is None}
    if market:
        original_quotes = {row.event_id for row in source.component.order_bundle.opportunities
                           if row.available_at > closing}
        require(market <= original_quotes | {event for event, order, _ in prior_scheduled if order is None},
                'pending opportunity lacks its sealed original market input')
    if segment.predeclared_order_ids:
        original = {row.event_id: row.command for row in source.component.order_bundle.scheduled_commands
                    if row.received_at > closing}
        recorded = _scheduled_recorded_reports(source.component.order_bundle, closing)
        owners = set()
        for event, order, account in packet.scheduled:
            if event >= 1 << 56:
                continue
            command = original.get(event)
            if ((event, order, account) in prior_scheduled or recorded.get(event) in ((order, account), (order, None))
                    or command is not None and command.order_id == order
                    and (command.action != 'place' or command.account == account)):
                owners.add(order)
        require(set(segment.predeclared_order_ids) <= owners,
                'predeclared order lacks its sealed original input')
    order_ids = {row['operation_id']: row['order_id'] for row in segment.pages.rows('carry.execution_links')
                 if row['operation_id'] is not None}
    exits = {(row['event_id'], order_ids[row['operation_id']]) for row in clock.roots()
             if row['binding'] == 'RECORDED_REPORT' and row['kind'] == 'PositionFill'
             and row['operation_id'] in order_ids}
    modeled_exits = {}
    if modeled:
        from .financial_action_receipts import _modeled_roots

        modeled_exits = _modeled_roots(segment.pages, clock)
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
        if origin['role'] in (SEED_ROLE, WORKING_SEED_ROLE):
            original = earlier.get(report)
            require(original is not None and original[3:] == (order, account, at),
                    'terminal order receipt lacks its sealed predecessor')
            if report in earlier_exits:
                expected_exits.append(report)
        elif (cause, order) in exits:
            expected_exits.append(report)
        elif (cause, order, report) in modeled_exits:
            owner, closes = modeled_exits[cause, order, report]
            require(owner == account, 'modeled pending fill differs from its original physical owner')
            if closes:
                expected_exits.append(report)
    require(packet.monetary_exit_reports == tuple(expected_exits), 'terminal order receipt monetary exit lineage changed')
    return tuple((account, event) for event, _, _, _, account, _ in packet.pending)
