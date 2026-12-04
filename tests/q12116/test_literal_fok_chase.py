"""Prospective modeled negative controls; the host saves execute() before checks."""
from collections import defaultdict
from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialReplayRequest
from quantbt.core.order_algorithms import AlgorithmChase, BboReference
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import (
    book, request as algorithm_request, task,
)
from tests.liquidity_q12109.test_public_depth import (
    book_event, request as depth_request,
)


CASES = ('FOK_LIMIT', 'CHASE_DEADLINE', 'CHASE_DISTANCE')
_BUCKETS = ('available', 'reserved', 'locked', 'principal', 'interest',
            'receivable', 'payable')
_KWARGS = dict(input_mode='orders', profile='audit', backend='rust',
               accounting_backend='native_currency_v1')


def _chase_request(distance):
    reference = BboReference(same_side=True, level=1, offset_ticks=0,
        maximum_age_ns=1000, resolve='refresh')
    policy = AlgorithmChase(reference=reference, cadence_ns=5,
        max_attempts=3, max_distance_ticks=2 if distance else 20)
    place = OrderExecutionCommand(command_id=100, order_id=100, task_id=77,
        revision_id=1, action='place', account=0, symbol=0, side=1,
        style='limit', price_ticks=100, tif='gtc', demand_unit='lots',
        demand_count=5, reduce_only=False, post_only=True)
    spec = task(policy, place=place, deadline_at=90 if distance else 12)
    books = (book(1, 1, bids=((99, 10),), asks=((101, 10),)),)
    if distance:
        books += (book(2, 6, bids=((104, 10),), asks=((106, 10),)),)
    return replace(algorithm_request(spec, books=books, retention='audit'), as_of=20)


def plans() -> tuple[dict, ...]:
    command = OrderExecutionCommand(command_id=10, order_id=10, task_id=10,
        revision_id=1, action='place', account=0, symbol=0, side=1,
        style='limit', price_ticks=100, tif='fok', demand_unit='lots',
        demand_count=5, reduce_only=False, post_only=False)
    scheduled = OrderExecutionScheduledCommand(command=command, event_id=1010,
        source_id=1010, source_sequence=0, economic_at=2, available_at=2,
        received_at=2)
    fok = replace(depth_request(
        [book_event(1, 1, levels=((-1, 100, 2), (-1, 101, 3)))],
        [scheduled], retention='audit'), as_of=20)
    return (
        dict(name=CASES[0], request=fok, kwargs=dict(_KWARGS), expected=dict(
            order_id=10, task_id=10, price=100, reserve=500, stop_at=2,
            reason='FOK_INSUFFICIENT_ELIGIBLE_QUANTITY',
            commands=((10, 0, 2),), levels=((-1, 100, 2), (-1, 101, 3)))),
        dict(name=CASES[1], request=_chase_request(False), kwargs=dict(_KWARGS),
            expected=dict(order_id=100, task_id=77, price=99, reserve=495,
                stop_at=12, reason='DEADLINE_INCOMPLETE', cause='Deadline',
                deadline=12, commands=((1000, 0, 2), (1001, 1, 12)),
                levels=((1, 99, 10), (-1, 101, 10)))),
        dict(name=CASES[2], request=_chase_request(True), kwargs=dict(_KWARGS),
            expected=dict(order_id=100, task_id=77, price=99, reserve=495,
                stop_at=7, reason='MAXIMUM_DISTANCE', cause='MaximumDistance',
                deadline=90, commands=((1000, 0, 2), (1001, 1, 7)),
                levels=((1, 104, 10), (-1, 106, 10)))),
    )


def execute(row):
    return QuantBTEndpoint.event_driven(**row['kwargs']).simulate(
        financial_request=row['request'])


def _records(owner, *getters):
    schema = {name: (dtype, width, tuple(columns))
              for name, dtype, width, columns in owner.array_schema}
    special_masks = dict(task_times='task_time_valid', trace_ids='trace_id_valid',
                         trace_values='trace_valid')
    result = None
    for getter in getters:
        dtype, width, columns = schema[getter]
        values = getattr(owner, getter)
        assert values is not None, getter
        assert str(values.dtype) == dtype and values.ndim == 1
        assert not values.flags.writeable and len(columns) == width
        assert values.size % width == 0
        rows = values.reshape(-1, width)
        mask_name = special_masks.get(getter, getter + '_valid')
        masks = None
        if mask_name in schema:
            masks = getattr(owner, mask_name).reshape(-1, width)
            assert masks.shape == rows.shape and not masks.flags.writeable
        if result is None:
            result = [{} for _ in rows]
        assert len(result) == len(rows)
        for index, values_row in enumerate(rows):
            assert not set(result[index]).intersection(columns)
            result[index].update({column: value.item() if masks is None or masks[index, offset]
                                  else None
                                  for offset, (column, value) in enumerate(zip(
                                      columns, values_row, strict=True))})
    return result


def _assert_cash_and_postings(result, expected):
    native = result.native
    assert native.status == 'COMPLETE'
    assert result.nav == native.nav == 20000
    assert not native.valuation_issues and not native.risk_discrepancies
    balances = {tuple(map(int, key)): dict(zip(_BUCKETS, map(int, counts), strict=True))
        for key, counts in zip(native.balance_keys.reshape(-1, 2),
                               native.balance_counts.reshape(-1, 7), strict=True)}
    assert balances[(0, 0)] == dict(zip(_BUCKETS, (20000, 0, 0, 0, 0, 0, 0), strict=True))
    assert set(balances) <= {(0, 0), (0, 1)}
    assert all(value == 0 for value in balances.get((0, 1), {}).values())
    assert native.account_ids.tolist() == [0]
    assert native.account_nav_valid.tolist() == [True]
    assert native.account_nav.tolist() == [20000.0]
    for getter in ('position_keys', 'position_lots', 'position_basis',
                   'position_posting_keys', 'position_posting_lots',
                   'position_posting_basis', 'position_realized_counts',
                   'transfer_claims', 'capital_flows', 'reservation_resources'):
        assert getattr(native, getter).size == 0, getter
    assert not native.carry_outstanding
    # These are whole-session scheduler counters, not financing obligations.
    assert type(native.carry_pending_events) is int and native.carry_pending_events >= 0
    assert type(native.carry_visited) is int and native.carry_visited >= 0
    assert native.carry_shortfalls == native.carry_rejected == 0

    # Root posting layout is fixed in financial_output.rs, not order array_schema.
    metadata = native.posting_metadata.reshape(-1, 7)
    counts = native.posting_counts.reshape(-1, 2)
    assert len(metadata) == len(counts) == native.audit_posting_rows == native.posting_count
    assert len(counts) > 0
    deltas = defaultdict(int)
    histories = defaultdict(list)
    reserve = expected['reserve']
    for key, (before, after) in zip(metadata, counts, strict=True):
        operation, source, economic, available, account, currency, bucket = map(int, key)
        before, after = int(before), int(after)
        assert account == currency == 0 and bucket in (0, 1)
        assert economic == available and economic in (2, expected['stop_at'])
        assert before >= 0 and after >= 0
        deltas[(operation, source, economic, available)] += after - before
        histories[bucket].append((before, after))
    assert all(value == 0 for value in deltas.values())
    for bucket, initial, allowed in (
        (0, 20000, {20000, 20000 - reserve}), (1, 0, {0, reserve}),
    ):
        previous = initial
        assert histories[bucket]
        for before, after in histories[bucket]:
            assert before == previous and before in allowed and after in allowed
            previous = after
        assert previous == initial
    assert any(after == reserve for _, after in histories[1])
    assert any(before == reserve and after == 0 for before, after in histories[1])


def _assert_orders_and_liquidity(result, row):
    expected = row['expected']
    owner = result.native.order_execution
    assert owner.schema_version == 1 and owner.reports_available
    assert owner.order_count == 1 and owner.original_fill_count == 0
    assert owner.correction_count == 0 and not owner.callback_failed
    assert result.metadata['callback_invocations'] == 0
    assert result.metadata['matching_certified'] is False
    assert not any(owner.reserve_counts.tolist())
    assert owner.report_fee_counts is not None and owner.report_fee_counts.size == 0
    enums = {name: dict(values) for name, values in owner.enum_schema}
    assert enums['command_kind'] == {0: 'Place', 1: 'Cancel', 2: 'Amend'}
    assert enums['style'] == {0: 'Market', 1: 'Limit'}
    assert enums['report_kind'][3] == 'Filled' and enums['report_kind'][7] == 'Canceled'
    assert enums['lifecycle'][4] == 'Terminal'
    assert enums['terminal_reason'][2] == 'Canceled'
    orders = _records(owner, 'order_ids', 'order_keys', 'order_quantities',
        'order_terms', 'order_times', 'order_codes', 'order_sides', 'order_flags')
    assert len(orders) == 1
    order = orders[0]
    targets = dict(order_id=expected['order_id'], task_id=expected['task_id'],
        revision_id=1, account=0, symbol=0, side=1, demand_count=5,
        price_ticks=expected['price'], original_total=5, accepted_total=5,
        filled=0, leaves=5, working=0, pending_submission=0,
        terminal_remainder=5, actual_fill_lots=0, demand_unit=0, style=1,
        tif=2 if row['name'] == 'FOK_LIMIT' else 0, lifecycle=4,
        pending_action=0, terminal_reason=2, reduce_only=False,
        post_only=row['name'] != 'FOK_LIMIT')
    assert {key: order[key] for key in targets} == targets
    assert order['pending_command_id'] is None and order['reservation_id'] is None
    assert [order[key] for key in ('terminal_economic_at', 'terminal_available_at',
                                 'terminal_received_at')] == [expected['stop_at']] * 3
    commands = _records(owner, 'command_ids', 'command_times', 'command_counts',
        'command_codes', 'command_sides', 'command_flags')
    assert owner.command_count == len(commands) == len(expected['commands'])
    assert [(r['command_id'], r['command_kind'], r['requested_at']) for r in commands
            ] == list(expected['commands'])
    assert all(r['order_id'] == expected['order_id'] for r in commands)
    places = [r for r in commands if r['command_kind'] == 0]
    assert len(places) == 1
    assert places[0]['style'] == 1 and places[0]['side'] == 1
    assert places[0]['price_ticks'] == expected['price']
    assert places[0]['demand_count'] == 5
    assert places[0]['post_only'] is (row['name'] != 'FOK_LIMIT')
    reports = _records(owner, 'report_ids', 'report_times', 'report_quantities', 'report_codes')
    assert all(r['report_kind'] != 3 and r['filled_count'] == 0 for r in reports)
    canceled = [r for r in reports if r['report_kind'] == 7]
    assert len(canceled) == 1 and canceled[0]['terminal_unfilled_count'] == 5
    assert canceled[0]['working_count'] == 0
    if row['name'] == 'FOK_LIMIT':
        reasons = dict(zip((r['report_id'] for r in reports), owner.report_reasons, strict=True))
        assert reasons[canceled[0]['report_id']] == expected['reason']
        assert owner.algorithms is None

    liquidity = owner.liquidity
    assert liquidity.schema_version == 1 and liquidity.fidelity == 'synthetic'
    counters = dict(zip(liquidity.counter_names, liquidity.counters, strict=True))
    assert counters['consumptions'] == counters['lots_consumed'] == counters['gaps'] == 0
    levels = _records(liquidity, 'level_keys', 'level_sides', 'level_values', 'level_valid')
    assert sorted((r['side'], r['price_ticks'], r['displayed_lots']) for r in levels if r['valid']
                  ) == sorted(expected['levels'])
    events = row['request'].order_bundle.liquidity_bundle.events
    seen = {(level.side, level.price_ticks) for event in events for level in event.levels}
    active = {(side, price) for side, price, _ in expected['levels']}
    assert {(r['side'], r['price_ticks']) for r in levels} == seen
    assert {(r['side'], r['price_ticks']) for r in levels if not r['valid']} == seen - active
    for level in levels:
        assert level['symbol'] == 0 and level['epoch'] == 1
        assert level['sequence'] == events[-1].sequence and level['known_at'] == events[-1].available_at
        assert level['consumed_lots'] == 0
        assert level['available_lots'] == level['displayed_lots']
        assert level['valid'] == (level['displayed_lots'] > 0)
        if not level['valid']:
            assert level['displayed_lots'] == level['available_lots'] == 0


def _assert_chase_task(result, expected):
    owner = result.native.order_execution.algorithms
    assert owner is not None and owner.schema_version == 1 and owner.audit_available
    assert owner.policy_kind == ['chase'] and owner.locus == ['client']
    assert owner.quantity_unit == ['lots']
    assert owner.known_status == ['Incomplete']
    assert owner.actual_status == ['INCOMPLETE']
    assert owner.reasons == [expected['reason']] and owner.trace_dropped == [0]
    rows = _records(owner, 'task_ids', 'task_times', 'task_values')
    assert len(rows) == 1
    task_row = rows[0]
    targets = dict(policy_id=1, profile_revision=1, task_id=77, order_id_base=100,
        command_id_base=1000, target_revision=1, starts_at=2, submit_at=2,
        deadline_at=expected['deadline'], as_of=20, original_target_count=5,
        known_filled_count=0, actual_filled_count=0, known_entry_fill_lots=0,
        actual_entry_fill_lots=0, known_working_count=0, actual_working_count=0,
        known_pending_count=0, actual_pending_count=0, known_unreleased_count=0,
        actual_unreleased_count=0, known_terminal_unfilled_count=5,
        actual_terminal_unfilled_count=5, action_count=2)
    assert {key: task_row[key] for key in targets} == targets
    assert expected['stop_at'] <= task_row['known_at'] <= 20
    children = _records(owner, 'child_ids', 'child_values')
    assert len(children) == 1 and owner.child_roles == ['Entry']
    assert children[0] == dict(policy_id=1, order_id=100, accepted_count=5,
        filled_count=0, actual_fill_lots=0, working_count=0, committed_count=0)
    traces = _records(owner, 'trace_ids', 'trace_values')
    aligned = list(zip(traces, owner.trace_kinds, owner.trace_descriptions, strict=True))
    stopped = [(r, description) for r, kind, description in aligned if kind == 'stopped']
    assert len(stopped) == 1
    assert stopped[0][0]['at'] == expected['stop_at']
    assert stopped[0][0]['policy_id'] == 1 and expected['reason'] in stopped[0][1]
    assert any(kind == 'cancel_request' and r['at'] == expected['stop_at']
               and expected['cause'] in description for r, kind, description in aligned)
    if expected['reason'] == 'MAXIMUM_DISTANCE':
        assert expected['stop_at'] < 20 < expected['deadline']
        assert any(kind == 'reference' and r['at'] == 7 and r['price_ticks'] == 104
                   and r['source_known_at'] == 6 for r, kind, _ in aligned)


def test_literal_fok_chase_inputs_are_pure_and_independently_feasible(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('input planning must not construct an endpoint or execute')

    monkeypatch.setattr(QuantBTEndpoint, 'event_driven', forbidden)
    monkeypatch.setitem(globals(), 'execute', forbidden)
    rows = plans()
    assert type(rows) is tuple and tuple(r['name'] for r in rows) == CASES
    for row in rows:
        request = row['request']
        assert type(request) is FinancialReplayRequest and request.as_of == 20
        assert row['kwargs'] == _KWARGS and request.retention == 'audit'
        assert request.admission == 'model_proposal' and request.operations == ()
        assert request.accounts == (0,) and request.reporting_currency == 0
        assert request.carry_bundle is request.product_bundle is request.risk_request is None
        assert request.observation_plan is None
        assert request.opening_positions == () and request.instruments == ()
        assert [p.value for p in request.fx] == [1.0, 100.0]
        assert all(p.economic_at == p.available_at == 0 and p.maximum_age_ns == 1000
                   for p in request.fx)
        assert [c.quantum for c in request.currencies] == ['1', '1']
        assert request.opening_balances[0] == (0, 0, (20000, 0, 0, 0, 0, 0, 0))
        bundle = request.order_bundle
        assert type(bundle) is OrderExecutionBundle
        assert bundle.opportunities == () and bundle.decision_times == ()
        assert bundle.initial_risk is bundle.package_bundle is bundle.business_response_plan is None
        assert bundle.fee_profiles == ()
        assert all(getattr(bundle.profile, name + '_latency_ns') == 0
                   for name in ('submit', 'cancel', 'amend', 'feedback'))
        instrument, = bundle.instruments
        assert instrument.symbol == instrument.quote == 0 and instrument.base == 1
        assert instrument.price_quantum == instrument.quantity_quantum == '1'
        assert instrument.maker_fees == instrument.taker_fees == ()
        events = bundle.liquidity_bundle.events
        for event in events:
            assert type(event.economic_at) is type(event.available_at) is type(event.received_at) is int
            assert event.economic_at == event.available_at == event.received_at
            assert 0 <= event.economic_at < request.as_of
            assert all(type(level.price_ticks) is type(level.lots) is int
                       and level.price_ticks > 0 and level.lots > 0 for level in event.levels)
        if row['name'] == 'FOK_LIMIT':
            submitted, = bundle.scheduled_commands
            command = submitted.command
            assert type(command) is OrderExecutionCommand
            assert command.style == 'limit' and command.tif == 'fok'
            assert command.side == 1 and command.demand_count == 5 and command.price_ticks == 100
            assert submitted.economic_at == submitted.available_at == submitted.received_at == 2
            assert sum(level.lots for level in events[0].levels) == 5
            assert sum(level.lots for level in events[0].levels
                       if level.price_ticks <= command.price_ticks) == 2
            assert bundle.algorithm_bundle is None
        else:
            assert bundle.scheduled_commands == ()
            spec, = bundle.algorithm_bundle.tasks
            assert type(spec.policy) is AlgorithmChase and type(spec.policy.reference) is BboReference
            assert spec.template.post_only and spec.template.demand_count == 5
            assert spec.starts_at == spec.submit_at == 2 and spec.locus == 'client'
            assert spec.policy.cadence_ns == 5 and spec.policy.max_attempts == 3
            assert spec.policy.reference.same_side and spec.policy.reference.resolve == 'refresh'
            assert 5 * 99 == row['expected']['reserve']
            if row['name'] == 'CHASE_DEADLINE':
                assert len(events) == 1 and spec.deadline_at == 12 < request.as_of
                assert spec.policy.max_distance_ticks == 20
                assert 2 + 2 * spec.policy.cadence_ns == spec.deadline_at
            else:
                assert [e.economic_at for e in events] == [1, 6]
                bids = [next(level.price_ticks for level in e.levels if level.side == 1)
                        for e in events]
                assert bids == [99, 104] and abs(bids[1] - bids[0]) == 5
                assert 5 > spec.policy.max_distance_ticks == 2
                assert 6 < 2 + spec.policy.cadence_ns == 7 < request.as_of < spec.deadline_at == 90


@pytest.mark.parametrize('name', CASES)
def test_actual_literal_fok_chase(name):
    row = next(row for row in plans() if row['name'] == name)
    result = execute(row)
    _assert_cash_and_postings(result, row['expected'])
    _assert_orders_and_liquidity(result, row)
    if name != 'FOK_LIMIT':
        _assert_chase_task(result, row['expected'])
