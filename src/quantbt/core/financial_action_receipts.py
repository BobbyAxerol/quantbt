"""Join actual client receipt dispatch to the native action's physical owner."""
from dataclasses import dataclass
from hashlib import sha256

from .financial_actual_clock import FinancialClockBindingV2, METADATA_KEY, require
from .financial_outcome_pages import _cell, _encode
from .outcome_source import OutcomeUnavailable

CAPABILITY = 'financial_action_receipt_frontier_v1'
SCHEMA = 'quantbt.financial-action-receipt-frontier.v1'
_COLUMNS = ('event_id', 'source_event_id', 'report_id', 'order_id', 'account', 'received_at', 'dispatch_ordinal')
_MAX_ROWS = 4096


def validate_native_descriptor(native):
    reader = getattr(native, 'financial_action_receipt_descriptor_v1', None)
    expected = dict(schema=SCHEMA, authority='CausalClock+OrderExecutionStateV1',
                    columns=list(_COLUMNS), maximum_rows=_MAX_ROWS)
    got = reader() if callable(reader) else None
    if (type(got) is not dict or got.keys() != expected.keys()
            or any(type(got[key]) is not type(value) or got[key] != value for key, value in expected.items())):
        raise RuntimeError('native wheel lacks the exact financial action receipt frontier V1 descriptor')


@dataclass(frozen=True, slots=True)
class ActionReceipts:
    identity: str
    pending: dict
    terminal: dict
    exit_accounts: frozenset
    unknown_pending: int

    def for_accounts(self, accounts):
        pending = [f'client-receipt:{event_id}' for account in accounts for event_id in self.pending[account]]
        if self.unknown_pending:
            pending.append('carry:unassigned-future-events')
        terminal = max((self.terminal[a] for a in accounts if a in self.terminal), default=None)
        if self.exit_accounts.isdisjoint(accounts):
            pending.append('orders:no-received-monetary-exit')
        return pending, terminal


def _recorded_roots(pages, clock):
    operations = pages.rows('account.operations')
    by_id = {row['operation_id']: row for row in operations if row['parent_row'] is None}
    linked = {}
    for row in pages.rows('carry.execution_links'):
        identity = row['operation_id']
        if identity is None:
            continue
        require(identity in by_id and identity not in linked
                and row['source_id'] == by_id[identity]['source_event_id'],
                'recorded monetary operation lacks its original unique order link')
        linked[identity] = row['order_id']
    recorded = {root['operation_id']: root for root in clock.roots() if root['binding'] == 'RECORDED_REPORT'}
    require(linked.keys() == recorded.keys(), 'native order links and recorded causal roots differ')
    owners = {}
    for identity, root in recorded.items():
        fact = by_id[identity]
        order_id = linked[identity]
        account = fact.get('account')
        if fact['kind'] == 'Correction':
            target = fact['target']
            require(target in recorded and recorded[target]['kind'] == 'PositionFill'
                    and recorded[target]['dispatch_ordinal'] < root['dispatch_ordinal']
                    and linked[target] == order_id and fact['replacement_row'] < len(operations),
                    'native recorded correction lacks its earlier original order fill')
            original = by_id[target]
            replacement = operations[fact['replacement_row']]
            account = original['account']
            require(replacement['parent_row'] == fact['row'] and replacement['kind'] == 'PositionFill'
                    and replacement['operation_id'] == target and replacement['account'] == account
                    and replacement['instrument'] == original['instrument'],
                    'recorded correction replacement has different physical ownership')
        event_id = root['event_id']
        require(event_id not in owners, 'recorded event has ambiguous monetary roots')
        owners[event_id] = (order_id, account, fact['kind'])
    return owners


def collect_action_receipts(result, executed, pages, accounts):
    reader = getattr(result.native, 'financial_action_receipt_frontier_v1', None)
    clock = result.metadata.get(METADATA_KEY)
    if not callable(reader) or type(clock) is not FinancialClockBindingV2:
        raise OutcomeUnavailable('exact native action receipt frontier and actual clock required')
    require(clock.executed == executed, 'native action receipt execution binding mismatch')
    clock.validate_native(result.native)
    clock.clock.bind_pages(pages)
    roster = reader()
    if roster is None:
        raise OutcomeUnavailable('native action receipt frontier was not captured within the audit budget')
    require(type(roster) is dict and roster.keys() == {
        'schema', 'account_owner', 'account_generation', 'observed_at', 'pending_events', 'rows'
    } and type(roster['schema']) is str and roster['schema'] == SCHEMA,
        'native action receipt frontier schema mismatch')
    header = clock.clock.metadata()
    for key in ('account_owner', 'account_generation', 'observed_at', 'pending_events'):
        require(type(roster[key]) is int and roster[key] == header[key], 'action receipt frontier owner or boundary mismatch')
    frontier = pages.rows('carry.frontier')
    require(len(frontier) == 1 and frontier[0]['pending_events'] == header['pending_events'],
            'native receipt and carry pending populations differ')
    orders = result.native.order_execution
    rows = roster['rows']
    require(type(rows) is list and len(rows) <= _MAX_ROWS
            and len(rows) == orders.report_count + orders.account_report_count,
            'complete native receipt roster required')
    events = {row['event_id']: row for row in clock.clock.events()}
    recorded = _recorded_roots(pages, clock.clock)
    pending = {account: [] for account in accounts}
    latest = {}
    seen = set()
    report_keys = set()
    received_exits = set()
    seen_monetary = set()
    delivered_account_reports = 0
    for row in rows:
        require(type(row) is tuple and len(row) == len(_COLUMNS), 'exact native receipt row required')
        for key, value, kind in zip(_COLUMNS, row, ('u', 'u', 'u', 'u?', 'u?', 's', 'u?'), strict=True):
            _cell(value, kind, key)
        event_id, cause, report_id, order_id, account, received_at, dispatch = row
        report_key = (order_id is None, report_id)
        require(event_id not in seen and report_key not in report_keys and account in pending
                and cause in events and events[cause]['actor'] == 'Exchange',
                'action receipt has an ambiguous owner, source or identity')
        seen.add(event_id)
        report_keys.add(report_key)
        monetary = recorded.get(cause)
        if monetary is not None:
            require(cause not in seen_monetary and monetary[:2] == (order_id, account),
                    'recorded monetary receipt does not match its order and physical account')
            seen_monetary.add(cause)
        event = events.get(event_id)
        if dispatch is None:
            require(event is None, 'pending receipt already appears in the dispatched prefix')
            pending[account].append(event_id)
            continue
        require(event is not None and event['actor'] == 'Client' and event['phase'] == 'Feedback'
                and event['received_at'] == received_at and event['dispatch_ordinal'] == dispatch
                and dispatch > events[cause]['dispatch_ordinal'], 'receipt differs from the actual client dispatch')
        delivered_account_reports += order_id is None
        latest[account] = max(latest.get(account, (event['at_ns'], dispatch)), (event['at_ns'], dispatch))
        if monetary is not None and monetary[2] == 'PositionFill':
            received_exits.add(account)
    require(seen_monetary == recorded.keys(), 'recorded monetary root has no actual client receipt')
    require(delivered_account_reports == orders.delivered_account_report_count,
            'actual receipt delivery count differs from native order/account output')
    unknown_pending = header['pending_events'] - sum(map(len, pending.values()))
    require(unknown_pending >= 0 and reader() == roster, 'action receipt roster changed or exceeds the pending frontier')
    return ActionReceipts(sha256(_encode([clock.identity, roster])).hexdigest(), pending, latest,
                          frozenset(received_exits), unknown_pending)
