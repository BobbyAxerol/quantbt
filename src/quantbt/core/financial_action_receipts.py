"""Join native action completion evidence to its physical owner."""
from dataclasses import dataclass, field, fields, replace
from hashlib import sha256

from .financial_actual_clock import FinancialClockBindingV2, METADATA_KEY, generated_spot_dispatch, require
from .financial_action_cash import validate_spot_fill_cash
from .financial_action_funding_clock import (
    funding_discharge_clocks, funding_payment_owners, terminal_with_funding_discharges,
)
from .financial_action_transfers import transfer_receipt_owners
from .financial_execution_binding import _sha
from .financial_imported_product_receipts import capture_product_receipts, validate_pending_product_receipts
from .financial_imported_product_lifecycle import (
    ProductLifecycleHandoff, SEED_ROLE as PRODUCT_LIFECYCLE_SEED, read_product_lifecycle, verify_product_lifecycle,
)
from .financial_imported_cash_receipts import (
    PendingCashReceipt, capture_cash_receipts, closes_lots, match_imported_receipts, raw_position_fills,
    validate_pending_cash_receipts,
)
from .financial_imported_order_receipts import (
    TerminalOrderFeedback, match_imported_order_receipts, read_order_feedback, validate_pending_order_receipts,
)
from .financial_imported_funding import (
    FundingHandoff, imported_entitlement_ids, imported_payment_ids, read_funding_handoff, verify_funding_handoff,
)
from .financial_outcome_pages import _cell, _encode
from .outcome_source import OutcomeUnavailable

CAPABILITY = 'financial_action_receipt_frontier_v1'
MODELED_CAPABILITY = 'financial_modeled_action_receipts_v1'
SCHEMA = 'quantbt.financial-action-receipt-frontier.v1'
_COLUMNS = ('event_id', 'source_event_id', 'report_id', 'order_id', 'account', 'received_at', 'dispatch_ordinal')
_MAX_ROWS = 4096
RECEIPT_HISTORY_KEY = 'financial_action_receipt_history_v1'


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
    pending: tuple
    terminal: tuple
    exit_accounts: frozenset
    unknown_pending: int
    funding_discharges: tuple[tuple[int, int, int, int], ...] = ()
    product_payments: tuple = ()
    cash_payments: tuple = ()
    terminal_order_feedback: TerminalOrderFeedback | None = None
    funding_handoff: FundingHandoff | None = None
    product_lifecycle: ProductLifecycleHandoff | None = None

    def __setstate__(self, state):
        if len(state) in (5, 6, 7, 8):  # Older sealed prefixes omit optional sidecars.
            state = (*state, *((),) * (8 - len(state)), None)
        if len(state) == 9:
            state = (*state, None)
        if len(state) == 10:
            state = (*state, None)
        for member, value in zip(fields(self), state, strict=True):
            object.__setattr__(self, member.name, value)

    def for_accounts(self, accounts):
        pending = [f'client-receipt:{event_id}' for account, events in self.pending if account in accounts
                   for event_id in events]
        if self.unknown_pending:
            pending.append('carry:unassigned-future-events')
        if self.terminal_order_feedback is not None:
            events = dict.fromkeys(event for event, _, account in self.terminal_order_feedback.scheduled
                                   if account in accounts)
            pending.extend(f'order:pending-event:{event}' for event in events)
        if self.funding_handoff is not None:
            pending.extend(f'funding:pending-event:{event}' for event, owner in self.funding_handoff.scheduled
                           if owner in accounts)
        if self.product_lifecycle is not None:
            pending.extend(f'product:pending-event:{event}' for event, owners in self.product_lifecycle.scheduled
                           if any(owner in accounts for owner in owners))
        terminal = max(((at, sequence) for account, at, sequence in self.terminal if account in accounts), default=None)
        if self.exit_accounts.isdisjoint(accounts):
            pending.append('orders:no-received-monetary-exit')
        return pending, terminal

    def history_payload(self):
        payload = [self.identity, self.pending, self.terminal, sorted(self.exit_accounts), self.unknown_pending]
        if self.funding_discharges:
            payload.append(self.funding_discharges)
        if self.product_payments:
            payload.append({'product_payments': [row.wire() for row in self.product_payments]})
        if self.cash_payments:
            payload.append({'cash_payments': [row.wire() for row in self.cash_payments]})
        if self.terminal_order_feedback is not None:
            payload.append({'terminal_order_feedback': self.terminal_order_feedback.history_payload()})
        if self.funding_handoff is not None:
            payload.append({'funding_handoff_v1': self.funding_handoff.digest()})
        if self.product_lifecycle is not None:
            payload.append({'product_lifecycle_handoff_v1': self.product_lifecycle.digest()})
        return payload


@dataclass(frozen=True, slots=True, kw_only=True)
class ImportedActionReceiptsV1:
    rows: tuple[tuple[str, ActionReceipts], ...]
    identity: str = field(init=False)

    def __post_init__(self):
        require(type(self.rows) is tuple and 1 <= len(self.rows) <= 63
                and all(type(row) is tuple and len(row) == 2 and type(row[0]) is str
                        and type(row[1]) is ActionReceipts for row in self.rows),
                'immutable native receipt prefix required')
        object.__setattr__(self, 'identity', self._digest())

    def _digest(self):
        return sha256(_encode([(segment, receipts.history_payload()) for segment, receipts in self.rows])).hexdigest()


def imported_receipts(metadata, segments):
    """Validate the received prefix against the same immutable account segments."""
    from .financial_action_fx import FX_PREFIX_KEY

    prefix = metadata.get(RECEIPT_HISTORY_KEY)
    if prefix is None:
        raise OutcomeUnavailable('complete prior V6 receipt history is required for imported actions')
    require(type(prefix) is ImportedActionReceiptsV1 and len(prefix.rows) == len(segments)
            and prefix.identity == prefix._digest(), 'invalid imported native receipt history')
    predecessor_products = predecessor_cash = ()
    previous_orders = previous_funding = previous_lifecycle = None
    sources = metadata.get(FX_PREFIX_KEY)
    for index, (segment, (identity, receipts)) in enumerate(zip(segments, prefix.rows, strict=True)):
        require(segment.identity == identity, 'receipt history differs from the original account segment')
        _sha(receipts.identity, 'native receipt frontier')
        accounts = set(segment.binding.plan.accounts)
        opening, closing = segment.binding.executed.request.opening_ns, segment.binding.executed.request.closing_ns
        require(type(receipts.pending) is tuple and type(receipts.terminal) is tuple
                and type(receipts.exit_accounts) is frozenset and type(receipts.unknown_pending) is int
                and receipts.unknown_pending >= 0, 'invalid prior V6 receipt frontier shape')
        require(tuple(a for a, _ in receipts.pending) == tuple(sorted(accounts))
                and all(type(events) is tuple for _, events in receipts.pending), 'invalid prior V6 receipt owners')
        terminal = set()
        for account, at, dispatch in receipts.terminal:
            require(type(account) is int and account in accounts and account not in terminal
                    and type(at) is int and opening <= at <= closing
                    and type(dispatch) is int and 0 < dispatch < 1 << 32, 'invalid prior V6 terminal receipt')
            terminal.add(account)
        frontier, = segment.pages.rows('carry.frontier')
        terminal_orders = receipts.terminal_order_feedback
        scheduled = {row[0] for row in terminal_orders.scheduled} if terminal_orders is not None else set()
        funding = receipts.funding_handoff
        funding_scheduled = {row[0] for row in funding.scheduled} if funding is not None else set()
        require(scheduled.isdisjoint(funding_scheduled), 'order and funding schedules share an event identity')
        scheduled.update(funding_scheduled)
        lifecycle = receipts.product_lifecycle
        product_scheduled = {row[0] for row in lifecycle.scheduled} if lifecycle is not None else set()
        require(scheduled.isdisjoint(product_scheduled), 'product and other schedules share an event identity')
        scheduled.update(product_scheduled)
        pending = len({event for _, events in receipts.pending for event in events}) + receipts.unknown_pending
        pending += len(scheduled)
        require(receipts.exit_accounts <= terminal and pending == frontier['pending_events'],
                'incomplete prior V6 receipt population')
        source = sources[index] if type(sources) is tuple and len(sources) == len(segments) else None
        validate_pending_product_receipts(segment, receipts.product_payments, predecessor_products, source)
        validate_pending_cash_receipts(segment, receipts.cash_payments, predecessor_cash, source,
                                       (earlier.pages for earlier in segments[:index]),
                                       () if previous_funding is None else previous_funding.scheduled)
        verify_funding_handoff(segment, funding, previous_funding, source)
        verify_product_lifecycle(segment, lifecycle, previous_lifecycle, source)
        order_ids = set(validate_pending_order_receipts(segment, terminal_orders, previous_orders, source))
        product_ids = {(row.account, row.event_id) for row in receipts.product_payments}
        cash_ids = {(owner, row.event_id) for row in receipts.cash_payments for owner in row.affected}
        receipt_ids = [row.event_id for row in (*receipts.product_payments, *receipts.cash_payments)]
        receipt_ids.extend(event for _, event in order_ids)
        pending_ids = {(account, event) for account, events in receipts.pending for event in events}
        supported = product_ids | cash_ids | order_ids
        require(len(receipt_ids) == len(set(receipt_ids)) and supported <= pending_ids
                and scheduled.isdisjoint({event for _, event in pending_ids}),
                'receipt is outside its sealed pending owner roster')
        if pending and (receipts.unknown_pending or supported != pending_ids):
            raise OutcomeUnavailable('unrestored client receipt authority at action history boundary; use full-state durable restore')
        predecessor_products, predecessor_cash = receipts.product_payments, receipts.cash_payments
        previous_orders = terminal_orders
        previous_funding = funding
        previous_lifecycle = lifecycle
    return prefix


def qualified_imported_receipts(metadata, segments):
    """Read prior funding dispatches without changing the sealed restore input."""
    from .financial_action_fx import FX_PREFIX_KEY
    from .financial_fx_source import FinancialActionFxSourceV1

    prefix = imported_receipts(metadata, segments)
    sources = metadata.get(FX_PREFIX_KEY)
    qualified = []
    for index, (segment, (_, receipts)) in enumerate(zip(segments, prefix.rows, strict=True)):
        previous = prefix.rows[index-1][1].funding_handoff if index else None
        prior_pages = segments[index-1].pages if index else None
        _, unposted = funding_payment_owners(segment.pages, segment.binding.plan.accounts,
                                             imported_payment_ids(previous, prior_pages))
        discharges = receipts.funding_discharges
        if discharges:
            opening = segment.binding.executed.request.opening_ns
            closing = segment.binding.executed.request.closing_ns
            require(type(discharges) is tuple and all(type(row) is tuple and len(row) == 4
                    and all(type(cell) is int for cell in row)
                    and opening <= row[2] <= closing and 0 < row[3] < 1 << 32 for row in discharges)
                    and tuple((identity, owner) for identity, owner, _, _ in discharges)
                    == tuple((identity, owner) for identity, (owner, _) in sorted(unposted.items()))
                    and terminal_with_funding_discharges(receipts.terminal, discharges) == receipts.terminal,
                    'prior funding discharge evidence differs from its sealed account or terminal clock')
        elif unposted:
            source = sources[index] if type(sources) is tuple and len(sources) == len(segments) else None
            if type(source) is not FinancialActionFxSourceV1 or source.clock_binding is None:
                raise OutcomeUnavailable('original funding discharge clock is required for the imported action')
            source.validate()
            require(source.segment == segment, 'funding discharge clock belongs to a different prior owner')
            clock = source.clock_binding.clock
            events = {row['event_id']: row for row in clock.events()}
            discharges = funding_discharge_clocks(unposted, events, imported_entitlement_ids(previous, prior_pages))
            identity = sha256(_encode([receipts.identity, clock.identity, discharges])).hexdigest()
            receipts = replace(receipts, identity=identity, funding_discharges=discharges,
                terminal=terminal_with_funding_discharges(receipts.terminal, discharges))
        qualified.append(receipts)
    return tuple(qualified)


def combine_action_receipts(segments):
    """Carry completion evidence across independently dispatched clocks."""
    last = segments[-1]
    terminal = {}
    for index, segment in enumerate(segments):
        for account, received_at, dispatch in segment.terminal:
            # Native clocks restart their ordinal in each owner. Preserve their
            # local order and disambiguate dispatches at adjacent boundaries.
            require(dispatch < 1 << 32, 'native receipt dispatch exceeds imported clock range')
            value = received_at, (index << 32) + dispatch
            terminal[account] = max(terminal.get(account, value), value)
    return ActionReceipts(sha256(_encode([r.history_payload() for r in segments])).hexdigest(),
        last.pending, tuple((a, *value) for a, value in sorted(terminal.items())),
        frozenset().union(*(r.exit_accounts for r in segments)), last.unknown_pending,
        terminal_order_feedback=last.terminal_order_feedback, funding_handoff=last.funding_handoff,
        product_lifecycle=last.product_lifecycle)


def _recorded_roots(pages, clock, detached=None):
    operations = pages.rows('account.operations')
    by_id = {row['operation_id']: row for row in operations if row['parent_row'] is None}
    linked = {}
    for row in pages.rows('carry.execution_links'):
        identity = row['operation_id']
        if identity is None:
            continue
        fact = by_id.get(identity)
        # The link's source_id is the original fill operation, never the
        # source_event_id of the fact. A fill is its own root.
        require(fact is not None and identity not in linked
                and row['source_id'] == (fact['target'] if fact['kind'] == 'Correction' else identity),
                'recorded monetary operation lacks its original unique order link')
        linked[identity] = row['order_id']
    recorded = {root['operation_id']: root for root in clock.roots() if root['binding'] == 'RECORDED_REPORT'}
    require(linked.keys() == recorded.keys(), 'native order links and recorded causal roots differ')
    owners = {}
    explicit_causes = set()
    event_owners = {}
    for identity, root in recorded.items():
        fact = by_id[identity]
        order_id = linked[identity]
        account = fact.get('account')
        if fact['kind'] == 'Correction':
            target = fact['target']
            link = (detached or {}).get(identity)
            if link is not None:
                earlier = [row for row in link.original_pages.rows('carry.execution_links')
                           if row['operation_id'] == target]
                require(len(earlier) == 1 and earlier[0]['order_id'] == order_id
                        and earlier[0]['source_id'] == target == link.original['operation_id'],
                        'native record correction changed its detached original order fill')
                original = link.original
            else:
                require(target in recorded and recorded[target]['kind'] == 'PositionFill'
                        and recorded[target]['dispatch_ordinal'] < root['dispatch_ordinal']
                        and linked[target] == order_id and fact['replacement_row'] < len(operations),
                        'native recorded correction lacks its earlier original order fill')
                original = by_id[target]
            replacement = operations[fact['replacement_row']]
            account = original['account']
            require(fact['source_event_id'] == original['source_event_id'],
                    'native recorded correction changed the source of its original fill')
            require(replacement['parent_row'] == fact['row'] and replacement['kind'] == 'PositionFill'
                    and replacement['operation_id'] == target and replacement['account'] == account
                    and replacement['instrument'] == original['instrument'],
                    'recorded correction replacement has different physical ownership')
        event_id = root['event_id']
        owner = order_id, account, fact['kind']
        if event_id in event_owners:
            require(event_owners[event_id] == fact['kind'] == 'Correction'
                    and event_id in explicit_causes and fact['causation_id'] == event_id,
                    'recorded event has ambiguous monetary roots')
        key = event_id, order_id
        require(key not in owners or owners[key] == owner, 'recorded order has ambiguous monetary roots')
        if fact['causation_id'] == event_id:
            explicit_causes.add(event_id)
        event_owners[event_id] = fact['kind']
        owners[key] = owner
    return owners


def _modeled_roots(pages, clock):
    """Bind each generated fill to its own native report, even on a shared match."""
    roots = {row['operation_id']: row for row in clock.roots()}
    events = {row['event_id']: row for row in clock.events()}
    fills = {row['operation_id']: row for row in pages.rows('account.operations')
             if row['parent_row'] is None and row['kind'] in ('PositionFill', 'SpotFill')}
    positions = {operation for operation, row in fills.items() if row['kind'] == 'PositionFill'}
    require(roots.keys() == positions, 'modeled action requires native linear fill roots')
    spot_fills = {operation: row for operation, row in fills.items() if row['kind'] == 'SpotFill'}
    if spot_fills:
        validate_spot_fill_cash(pages, spot_fills)
    postings = {}
    for row in pages.rows('account.position_postings'):
        if row['operation_id'] in positions:
            require(row['operation_id'] not in postings, 'modeled fill has duplicate position postings')
            postings[row['operation_id']] = row
    require(postings.keys() == positions, 'modeled fill has no exact position posting')
    linked = set()
    receipts = {}
    for row in pages.rows('carry.execution_links'):
        operation = row['operation_id']
        require(operation in fills and operation not in linked,
                'modeled order fills require a unique native execution link')
        fill = fills[operation]
        order = row['order_id']
        require(row['source_id'] == fill['source_event_id'] == operation and fill['correlation_id'] == order,
                'modeled fill disagrees with its original order link')
        if operation in positions:
            root, posting = roots[operation], postings[operation]
            cause = events.get(root['event_id'])
            require(root['binding'] == 'GENERATED_CAUSE' and cause is not None
                    and cause['role'] == 'order' and cause['phase'] == 'Execution'
                    and cause['economic_at'] == fill['economic_at'] and fill['causation_id'] == root['event_id']
                    and fill['lots'] and posting['after_lots'] - posting['before_lots'] == fill['lots']
                    and all(posting[name] == fill[name] for name in
                            ('account', 'instrument', 'source_event_id', 'economic_at', 'available_at')),
                    'modeled fill, position, native order and actual dispatch differ')
            closes = closes_lots(posting['before_lots'], posting['after_lots'])
        else:
            cause = generated_spot_dispatch(fill, order, events)
            require(cause is not None, 'modeled spot fill lacks its actual exchange match')
            closes = False
        key = cause['event_id'], order, row['report_id']
        require(key not in receipts, 'modeled fills need distinct original native receipts')
        receipts[key] = fill['account'], closes
        linked.add(operation)
    require(linked == fills.keys(), 'modeled fills lack complete original report links')
    return receipts


def _revised_product_totals(pages, operation_rows, operations, settlements, clock, events, native, raw_claims):
    totals = {identity: (row['payout_count'], row['revision']) for identity, row in settlements.items()}
    revisions = {identity: row for identity, row in operations.items()
                 if row['kind'] == 'ModeledSettlementRevisionV3' and row['settlement_operation_id'] in settlements}
    if not revisions:
        return totals
    recorded = {root['operation_id']: root for root in clock.roots()
                if root['binding'] == 'RECORDED_REPORT' and root['kind'] == 'Correction'}
    postings = {identity: [] for identity in revisions}
    for row in pages.rows('account.cash_postings'):
        if row['operation_id'] in postings:
            postings[row['operation_id']].append(row)
    from .financial_model_restatement import validate_claim_revision
    batch_authorizations = None
    for identity, row in revisions.items():
        target = row['settlement_operation_id']
        if identity in raw_claims:
            totals[target] = row['revised_total'], row['revision']
            continue
        settlement = settlements.get(target)
        correction = operations.get(row['causation_id'])
        root = recorded.get(row['causation_id'])
        require(settlement is not None and correction is not None and root is not None
                and correction['kind'] == 'Correction',
                'native product claim revision lacks its original expiry or recorded fill correction')
        authorization = events.get(correction['causation_id'])
        if correction['causation_id'] == root['event_id']:
            # A shared execution event owns the monetary batch. The separate
            # product trace preserves each original source authorization.
            if batch_authorizations is None:
                batch_authorizations = {}
                for trace in native.product_trace_metadata.reshape(-1, 10):
                    if int(trace[3]) == 9:
                        operation, event = int(trace[4]), int(trace[0])
                        require(operation not in batch_authorizations, 'ambiguous product correction authorization')
                        batch_authorizations[operation] = event
            authorization = events.get(batch_authorizations.get(correction['operation_id']))
        require(authorization is not None and authorization['actor'] == 'Exchange'
                and authorization['phase'] == 'Observation'
                and authorization['available_at'] == correction['available_at']
                and authorization['dispatch_ordinal'] < root['dispatch_ordinal'],
                'native product claim revision lacks observed correction authority')
        require(correction['replacement_row'] < len(operation_rows), 'recorded product correction has no replacement row')
        replacement = operation_rows[correction['replacement_row']]
        prior, revision = totals[target]
        validate_claim_revision(row, correction, replacement, settlement, prior, revision, postings[identity])
        totals[target] = row['revised_total'], row['revision']
    return totals


def _product_close_roots(pages, clock, events, native, raw_claims):
    """Keep actual linear-expiry position reductions as account-level exits."""
    if 'carry.products.claims' not in pages.metadata()['sections']:
        return {}
    operation_rows = pages.rows('account.operations')
    operations = {row['operation_id']: row for row in operation_rows if row['parent_row'] is None}
    settlements = {identity: row for identity, row in operations.items()
                   if row['kind'] == 'PositionSettlement' and row['close']}
    if not settlements:
        return {}
    totals = _revised_product_totals(pages, operation_rows, operations, settlements, clock, events, native, raw_claims)
    claims = {row['claim_id']: row for row in pages.rows('carry.products.claims')}
    profiles = {row['instrument']: row for row in pages.rows('carry.products.profiles') if row['kind'] == 'LinearFuture'}
    closed = {(row['account'], row['instrument']) for row in pages.rows('carry.products.closed')}
    exits = {}
    for posting in pages.rows('account.position_postings'):
        operation = settlements.get(posting['operation_id'])
        if operation is None or not posting['before_lots']:
            continue
        cause = operation['correlation_id']
        owner, instrument = operation['account'], operation['instrument']
        claim, profile, event = claims.get(cause), profiles.get(instrument), events.get(cause)
        total, revision = totals[operation['operation_id']]
        require(cause not in exits and (owner, instrument) in closed
                and (posting['account'], posting['instrument'], posting['after_lots']) == (owner, instrument, 0)
                and posting['source_event_id'] == operation['source_event_id']
                and claim is not None and (claim['account'], claim['instrument'], claim['currency'],
                    claim['amount'], claim['revision']) == (owner, instrument, operation['payout_currency'], total, revision)
                and profile is not None and profile['expires_at'] <= operation['economic_at']
                and event is not None and event['actor'] == 'Exchange'
                and (event['economic_at'], event['available_at']) == (operation['economic_at'], operation['available_at']),
                'native product close lacks its original expiry, position and claim authority')
        exits[cause] = (None, owner, operation['kind'])
    return exits


def _product_order_retirements(orders, pages):
    reasons = orders.report_reasons
    if reasons is None or 'PRODUCT_EXPIRY_RETIREMENT' not in reasons:
        return {}, {}
    expected_kind = dict(next(values for key, values in orders.enum_schema if key == 'report_kind'))
    retirements = {}
    for reason, ids, keys, times, codes in zip(reasons, orders.report_ids.reshape(-1, 6),
            orders.report_keys.reshape(-1, 2), orders.report_times.reshape(-1, 3),
            orders.report_codes.reshape(-1, 2), strict=True):
        if reason == 'PRODUCT_EXPIRY_RETIREMENT':
            require(expected_kind.get(int(codes[0])) == 'Expired' and int(ids[0]) not in retirements,
                    'invalid native product order retirement')
            retirements[int(ids[0])] = int(ids[1]), int(keys[1]), int(times[2])
    causes = {row['correlation_id']: row['account'] for row in pages.rows('account.operations')
              if row['parent_row'] is None and row['kind'] == 'PositionSettlement' and row['close']}
    return retirements, causes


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
    prefix = result.metadata.get(RECEIPT_HISTORY_KEY)
    prior = prefix.rows[-1][1] if type(prefix) is ImportedActionReceiptsV1 else None
    prior_orders = prior.terminal_order_feedback if prior else None
    inherited_report_count = len(prior_orders.pending) if prior_orders is not None else 0
    require(type(rows) is list and len(rows) <= _MAX_ROWS
            and len(rows) == orders.report_count + orders.account_report_count + inherited_report_count,
            'complete native receipt roster required')
    events = {row['event_id']: row for row in clock.clock.events()}
    if prior is not None and prior.product_lifecycle is not None:
        require(any(row['role'] == PRODUCT_LIFECYCLE_SEED for row in events.values()),
                'inherited product lifecycle lacks its native opening dispatch')
    from .financial_correction_history import detached_fill_corrections
    history = result.metadata.get('financial_action_history_v1')
    predecessors = () if history is None else tuple(s.pages for s in history.segments)
    detached = detached_fill_corrections(pages, predecessors)
    modeled = MODELED_CAPABILITY in result.metadata.get('financial_transport_capabilities', ())
    modeled_roots = _modeled_roots(pages, clock.clock) if modeled else {}
    order_roots = {} if modeled else _recorded_roots(pages, clock.clock, detached)
    from .financial_direct_corrections import native_authorizations, raw_position_corrections
    corrections = raw_position_corrections(pages, clock.clock, detached, predecessors,
                                           lambda: native_authorizations(result.native))
    raw_claims = {row['operation_id'] for correction in corrections.values() for row in correction.claims}
    product_roots = _product_close_roots(pages, clock.clock, events, result.native, raw_claims)
    positions = raw_position_fills(pages, clock.clock)
    direct_exits = {cause: (None, fill['account'], 'PositionFill')
                    for cause, (fill, (_, before, after)) in positions.items()
                    if closes_lots(before[0], after[0])}
    order_causes = {cause for cause, _ in order_roots}
    require(order_causes.isdisjoint(product_roots) and order_causes.isdisjoint(direct_exits)
            and product_roots.keys().isdisjoint(direct_exits),
            'native monetary roots share one causal event')
    roots = order_roots | {(cause, None): owner for cause, owner in (product_roots | direct_exits).items()}
    root_causes = order_causes | product_roots.keys() | direct_exits.keys()
    retirements, retirement_causes = _product_order_retirements(orders, pages)
    pending = {account: [] for account in accounts}
    transfers = transfer_receipt_owners(pages, events, pending)
    prior_funding = prior.funding_handoff if prior else None
    prior_pages = predecessors[-1] if predecessors else None
    carried_entitlements = imported_entitlement_ids(prior_funding, prior_pages)
    # Position history alone adds no funding obligation to a post-execution join.
    if prior_funding is not None and (prior_funding.scheduled or carried_entitlements):
        require(any(row['role'] == 'imported_funding' for row in events.values()),
                'inherited funding lacks its native opening dispatch')
    posted_funding, unposted_funding = funding_payment_owners(
        pages, pending, imported_payment_ids(prior_funding, prior_pages))
    imported = match_imported_receipts(rows, events, prior.product_payments if prior else (),
                                       prior.cash_payments if prior else (), terminal=prior_orders is not None,
                                       working=prior_orders is not None and prior_orders.retains_order_history(),
                                       receipt_only=None if prior_orders is None else prior_orders.receipt_only)
    imported_orders = match_imported_order_receipts(rows, events, prior_orders)
    latest = {}
    seen = set()
    report_keys = set()
    received_exits = set()
    seen_monetary = set()
    seen_modeled = set()
    seen_transfers = set()
    seen_funding = set()
    pending_exit_reports = set()
    delivered_account_reports = 0
    for row in rows:
        require(type(row) is tuple and len(row) == len(_COLUMNS), 'exact native receipt row required')
        for key, value, kind in zip(_COLUMNS, row, ('u', 'u', 'u', 'u?', 'u?', 's', 'u?'), strict=True):
            _cell(value, kind, key)
        event_id, cause, report_id, order_id, account, received_at, dispatch = row
        report_key = (order_id is None, report_id)
        require(event_id not in seen and report_key not in report_keys
                and cause in events and events[cause]['actor'] == 'Exchange',
                'action receipt has an ambiguous owner, source or identity')
        transfer = transfers.get(cause)
        carried = imported.get(event_id)
        if type(carried) is PendingCashReceipt:
            affected = carried.affected
            require(all(owner in pending for owner in affected), 'cash receipt has an unknown physical owner')
        elif transfer is None:
            require(account in pending, 'action receipt has an ambiguous physical owner')
            affected = (account,)
        else:
            expected_account, affected = transfer
            require(order_id is None and account == expected_account and cause not in seen_transfers,
                    'action transfer receipt differs from its actual affected owners')
            seen_transfers.add(cause)
        seen.add(event_id)
        report_keys.add(report_key)
        if cause in corrections:
            require(order_id is None and account == corrections[cause].account,
                    'native raw position correction receipt has the wrong physical owner')
        if cause in posted_funding:
            require(order_id is None and account == posted_funding[cause] and cause not in seen_funding,
                    'native funding payment receipt has the wrong physical owner')
            seen_funding.add(cause)
        monetary_key = cause, order_id
        monetary = roots.get(monetary_key)
        modeled_key = cause, order_id, report_id
        modeled_exit = False
        if modeled_key in modeled_roots:
            owner, modeled_exit = modeled_roots[modeled_key]
            require(owner == account and modeled_key not in seen_modeled,
                    'modeled fill receipt changed its original physical owner')
            seen_modeled.add(modeled_key)
        retirement = retirements.pop(report_id, None) if order_id is not None else None
        if retirement is not None:
            require(retirement == (order_id, account, received_at)
                    and (event_id in imported_orders or retirement_causes.get(cause) == account),
                    'product order retirement lacks its actual expiry and physical owner')
        require(cause not in root_causes or monetary is not None or retirement is not None,
                'monetary receipt was generated for a different order')
        if monetary is not None:
            require(monetary_key not in seen_monetary and monetary[:2] == (order_id, account),
                    'monetary receipt does not match its original exit and physical account')
            seen_monetary.add(monetary_key)
        exit_receipt = (modeled_exit or imported_orders.get(event_id, False)
                        or (monetary is not None and monetary[2] in ('PositionFill', 'PositionSettlement'))
                        or (type(carried) is PendingCashReceipt and carried.closes_lots()))
        event = events.get(event_id)
        if dispatch is None:
            require(event is None, 'pending receipt already appears in the dispatched prefix')
            if order_id is not None and exit_receipt:
                pending_exit_reports.add(report_id)
            for owner in affected:
                pending[owner].append(event_id)
            continue
        require(event is not None and event['actor'] == 'Client' and event['phase'] == 'Feedback'
                and event['received_at'] == received_at and event['dispatch_ordinal'] == dispatch
                and dispatch > events[cause]['dispatch_ordinal'], 'receipt differs from the actual client dispatch')
        delivered_account_reports += order_id is None
        stamp = event['at_ns'], dispatch
        for owner in affected:
            latest[owner] = max(latest.get(owner, stamp), stamp)
        if exit_receipt:
            received_exits.add(account)
    require(seen_monetary == roots.keys(), 'monetary root has no actual client receipt')
    require(seen_modeled == modeled_roots.keys(), 'modeled fill has no actual client receipt')
    require(not retirements, 'expired product order has no actual retirement receipt')
    require(seen_transfers == transfers.keys(), 'native transfer has no actual client receipt')
    require(seen_funding == posted_funding.keys(), 'native funding payment has no actual account receipt')
    require(delivered_account_reports == orders.delivered_account_report_count,
            'actual receipt delivery count differs from native order/account output')
    packet = read_order_feedback(result, executed.request, rows)
    pending_events = {event for events in pending.values() for event in events}
    if packet is not None:
        pending_events.update(row[0] for row in packet[3])
    funding_handoff = read_funding_handoff(result.native)
    if funding_handoff is not None:
        scheduled = dict(funding_handoff.scheduled)
        require(pending_events.isdisjoint(scheduled) and scheduled.keys().isdisjoint(events)
                and set(scheduled.values()) <= set(accounts), 'invalid pending funding owners or dispatch state')
        pending_events.update(scheduled)
    lifecycle = read_product_lifecycle(result.native)
    if lifecycle is not None:
        scheduled_products = dict(lifecycle.scheduled)
        require(pending_events.isdisjoint(scheduled_products) and scheduled_products.keys().isdisjoint(events)
                and all(set(owners) <= set(accounts) for owners in scheduled_products.values()),
                'invalid pending product owners or dispatch state')
        pending_events.update(scheduled_products)
    unknown_pending = header['pending_events'] - len(pending_events)
    require(unknown_pending >= 0 and reader() == roster, 'action receipt roster changed or exceeds the pending frontier')
    authority = [clock.identity, roster]
    if direct_exits:
        authority.append(['raw_position_exit_v1', sorted(direct_exits.items())])
    if transfers:
        authority.append(['raw_transfer_receipt_owners_v1', sorted(transfers.items())])
    discharges = funding_discharge_clocks(unposted_funding, events, carried_entitlements)
    if discharges:
        authority.append(['unposted_funding_discharge_v1', [(identity, (account, at, dispatch))
                          for identity, account, at, dispatch in discharges]])
    terminal = tuple((a, *value) for a, value in sorted(latest.items()))
    product_payments = capture_product_receipts(result.native, pages, rows, events, imported)
    from .financial_action_fx import FX_KEY
    cash_payments = capture_cash_receipts(pages, rows, events, imported, transfers, posted_funding,
                                         result.metadata.get(FX_KEY), positions, corrections,
                                         () if prior_funding is None else prior_funding.scheduled, product_roots)
    terminal_orders = None
    if packet is not None:
        body, order_feedback, working, scheduled, correction, receipt_only = packet
        terminal_orders = TerminalOrderFeedback(body, order_feedback,
                                               tuple(row[2] for row in order_feedback if row[2] in pending_exit_reports),
                                               working, scheduled, correction, receipt_only)
        authority.append(['pending_terminal_order_feedback_v1', terminal_orders.history_payload()])
    if product_payments:
        authority.append(['pending_product_payments_v1', [row.wire() for row in product_payments]])
    if cash_payments:
        authority.append(['pending_cash_payments_v1', [row.wire() for row in cash_payments]])
    if funding_handoff is not None:
        authority.append(['funding_handoff_v1', funding_handoff.digest()])
    if lifecycle is not None:
        authority.append(['product_lifecycle_handoff_v1', lifecycle.digest()])
    return ActionReceipts(sha256(_encode(authority)).hexdigest(),
                          tuple((a, tuple(events)) for a, events in sorted(pending.items())),
                          terminal_with_funding_discharges(terminal, discharges) if discharges else terminal,
                          frozenset(received_exits), unknown_pending, discharges, product_payments, cash_payments,
                          terminal_orders, funding_handoff, lifecycle)
