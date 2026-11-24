"""Public received-fact/RNG tapes; synthetic books, never observed-venue claims."""
import base64
from dataclasses import asdict, replace
from hashlib import sha256
import random

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialInstrument, FinancialPrice
from quantbt.core.liquidity_execution import LiquidityExecutionLevel
from quantbt.core.order_algorithms import AlgorithmBbo, ExecutionAlgorithmBundle
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest,
)
from tests.liquidity_q12109.test_public_depth import book_event, place, request
from tests.algorithms_q12110 import test_q12110_public as algorithms

CASES = ('prefix-base', 'prefix-append', 'prefix-scramble', 'two-leg-quote', 'native-client-split')
CUTOFF = 30


def prefix_request(name):
    tail = ((1, 104, 100), (-1, 105, 100))
    if name == 'prefix-scramble':
        tail = ((1, 89, 99), (-1, 90, 99))
    events = (book_event(1, 1, levels=((1, 99, 100), (-1, 100, 100))),
              book_event(2, 40, levels=tail, previous=1))
    clocks = (0, 10, 11, 12, 20, 30, 50, 70)
    if name == 'prefix-append':
        events += (book_event(3, 80, levels=((1, 119, 100), (-1, 120, 100)), previous=2),)
        clocks += (90,)
    return request(events, (), decisions=clocks, feedback_latency=2)


def quote_request():
    first = book_event(1, 1, levels=((-1, 100, 5),))
    second = replace(book_event(2, 40, levels=((1, 99, 5),)), symbol=1, source_id=72)
    value = request((first,), (), decisions=(39, 41))
    return replace(value, order_bundle=replace(value.order_bundle,
        instruments=(*value.order_bundle.instruments, replace(value.order_bundle.instruments[0], symbol=1)),
        liquidity_bundle=replace(value.order_bundle.liquidity_bundle, events=(first, second))))


def native_request():
    policy = algorithms.task(AlgorithmBbo(reference=algorithms.reference(resolve='arrival')),
        locus='native', starts_at=10, submit_at=10, maximum_actions=4,
        place=algorithms.template(demand_count=1))
    value = algorithms.request(policy, books=(algorithms.book(1, 1, received_at=20),),
        decisions=(11, 12, 21), feedback_latency=2)
    binding = replace(value.order_bundle.instruments[0], kind='position', base=None, quote=None, instrument=0,
        taker_fees=(OrderExecutionFee(currency=0, basis='native_per_lot', rate='0', minimum_count=1),))
    marks = (FinancialPrice(100., 0, 0, maximum_age_ns=1000),)
    risk = RiskRequest(frame=RiskFrame(0, 0, value.fx, marks), profiles=(RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=1000,
        method='gross', collateral=tuple(CollateralSchedule(currency, (CollateralTier(None, 1.),)) for currency in (0, 1)),
        margin=MarginParameters(.1, .005)),))
    return replace(value, instruments=(FinancialInstrument(0, '1'),), marks=marks,
        order_bundle=replace(value.order_bundle, instruments=(binding,), initial_risk=risk,
            algorithm_bundle=ExecutionAlgorithmBundle(tasks=(policy,))))


def plans():
    requests = (*(prefix_request(name) for name in CASES[:3]), quote_request(), native_request())
    return tuple(dict(name=name, factory='event_driven', kwargs=dict(input_mode='strategy',
        backend='rust', accounting_backend='native_currency_v1', profile='audit'), request=value)
        for name, value in zip(CASES, requests, strict=True))


def buffer(value):
    assert value is not None and not value.flags.writeable
    raw = value.tobytes()
    return dict(dtype=value.dtype.str, shape=list(value.shape), sha256=sha256(raw).hexdigest(),
                bytes_base64=base64.b64encode(raw).decode('ascii'), readonly=True)


class Recorder:
    def __init__(self, trading):
        self.trading = trading
        self.rng = random.Random(731)
        self.rows, self.sent = [], set()

    def on_order_event(self, context):
        view = context.observations
        row = dict(received_at=int(context.received_at), decision_id=int(view.decision_id),
            event_id=int(view.event_id), schema_version=int(view.schema_version),
            delivered_financial_reports=int(view.delivered_financial_reports),
            received_report_count=int(view.received_report_count),
            array_schema=[list(item[:3]) + [list(item[3])] for item in view.array_schema],
            arrays={name: buffer(getattr(view, name)) for name, *_ in view.array_schema},
            received_report_reasons=list(view.received_report_reasons),
            known_balances=[[context.known_balance_count(0, currency, bucket) for bucket in range(7)]
                            for currency in (0, 1)],
            known_position=context.known_position_count(0, 0), rng_before=self.rng.getstate(), commands=[])
        clock = int(context.received_at)
        trading = (10, 20, 30, 50, 70, 90)
        if self.trading and clock in trading and clock not in self.sent:
            lots = self.rng.randrange(1, 3)
            command = place(10000 + clock, clock, lots=lots, tif='ioc').command
            context.submit(command)
            self.sent.add(clock)
            row['commands'].append(asdict(command))
        row['rng_after'] = self.rng.getstate()
        self.rows.append(row)


def execute(plan):
    actor = Recorder(plan['name'].startswith('prefix-'))
    endpoint = getattr(QuantBTEndpoint, plan['factory'])(**plan['kwargs'])
    try:
        result = endpoint.simulate(financial_request=plan['request'], strategy=actor)
    except BaseException as error:
        error.quantbt_actor_trace = actor.rows
        raise
    return result, actor


def fill_rows(result):
    owner = result.native.order_execution
    return [(list(map(int, ids)), list(map(int, times)), int(price), int(lots))
        for ids, times, codes, price, lots in zip(owner.report_ids.reshape(-1, 6),
            owner.report_times.reshape(-1, 3), owner.report_codes.reshape(-1, 2),
            owner.report_fill_price_ticks, owner.report_fill_delta_lots, strict=True) if codes[0] == 3]


def test_typed_fixture_contains_no_forward_selection_or_terminal_close():
    rows = plans()
    assert tuple(row['name'] for row in rows) == CASES
    assert all(row['request'].as_of == 100 and row['request'].retention == 'audit' for row in rows)
    assert all(not row['request'].operations for row in rows)
    a, b, c = (row['request'] for row in rows[:3])
    assert a.order_bundle.liquidity_bundle.events[0] == b.order_bundle.liquidity_bundle.events[0] == c.order_bundle.liquidity_bundle.events[0]
    assert [t for t in a.order_bundle.decision_times if t <= CUTOFF] == [t for t in b.order_bundle.decision_times if t <= CUTOFF]
    assert a.order_bundle.liquidity_bundle.events[-1].economic_at > CUTOFF
    assert rows[-1]['request'].order_bundle.algorithm_bundle.tasks[0].locus == 'native'


@pytest.mark.parametrize('case', CASES)
def test_actual_public_causal_tape(case):
    plan = next(row for row in plans() if row['name'] == case)
    result, actor = execute(plan)
    assert actor.rows and result.metadata['matching_certified'] is False
    if case.startswith('prefix-'):
        commands = [command for row in actor.rows for command in row['commands']]
        assert len(commands) == (6 if case == 'prefix-append' else 5)
        assert all(command['action'] == 'place' and command['side'] == 1 for command in commands)
        assert len(fill_rows(result)) == len(commands)
        assert [row['received_at'] for row in actor.rows if row['commands'] and row['received_at'] <= CUTOFF] == [10, 20, 30]
    elif case == 'two-leg-quote':
        import numpy as np
        earlier = next(row for row in actor.rows if row['received_at'] == 39)
        later = next(row for row in actor.rows if row['received_at'] == 41)
        read = lambda row: np.frombuffer(base64.b64decode(row['arrays']['known_liquidity_keys']['bytes_base64']), dtype='<u8').reshape(-1, 3)[:, 0].tolist()
        assert read(earlier) == [0] and read(later) == [0, 1]
        assert fill_rows(result) == [] and result.nav == 20000.
    else:
        early = next(row for row in actor.rows if row['received_at'] == 11)
        received = [row for row in actor.rows if row['received_at'] == 12][-1]
        quote = next(row for row in actor.rows if row['received_at'] == 21)
        assert early['known_position'] == 0 and early['known_balances'][0][0] == 20000
        assert received['known_position'] == 1 and received['known_balances'][0][0] == 19999
        assert early['arrays']['known_liquidity_keys']['shape'] == [0]
        assert received['arrays']['known_liquidity_keys']['shape'] == [0]
        assert quote['arrays']['known_liquidity_keys']['shape'] != [0]
        fills = fill_rows(result)
        assert len(fills) == 1 and fills[0][1] == [10, 10, 12] and fills[0][2:] == (100, 1)
        assert result.native.position_lots.tolist() == [1] and result.nav == 19999.
