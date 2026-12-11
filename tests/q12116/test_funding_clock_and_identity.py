"""Public funding ordering, exact-once booking, and retained attribution."""

from dataclasses import replace
from hashlib import sha256
import pickle
from types import MappingProxyType

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_actual_clock import METADATA_KEY
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_history_segment import capture_segment
from quantbt.core.financial_outcome_history_v2 import FinancialOutcomeHistoryV2, project_history
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)

from quantbt.core.outcome_source import OutcomeUnavailable

from .test_predeclared_funding_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _balances, _client_views, _first_owner, _restore, _rows,
    config, funding_suffix, funding_tape, with_financial,
)


def _tape(horizon, *, fixing_at=5, available=7, anchor=12, extra=(), revised=False):
    first = FinancialOperation(11, 11, 'position_fill', (0, 0, 3), 2, 2, price='100')
    second = FinancialOperation(12, 12, 'position_fill', (0, 0, 2), 5, 5, price='100')
    close = FinancialOperation(13, 13, 'position_fill', (0, 0, -5), 11, 11, price='110')
    correction = FinancialOperation(14, 12, 'correction', (12,), 6, 6, revision=1,
        replacement=replace(second, available_at=6, revision=1, price='101'))
    fixing = CarryEvent(101, 'funding_entitlement', (0, 0, 5), fixing_at, available, 501, 0,
                       reference='100', causes=(anchor,) if anchor is not None else ())
    bill = CarryEvent(102, 'funding_payment', (101,), 8, 8, 501, 1, rate='0.01', causes=(101,))
    events = tuple(row for row in (fixing, bill, *extra) if row.available_at <= horizon)
    operations = (first, second, correction, close) if revised else (first, second, close)
    return FinancialAuditedReplayRequestV2.from_financial(FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency('1'),), instruments=(FinancialInstrument(0, '1'),),
        as_of=horizon, reporting_currency=0, fx=(FinancialPrice(1., 0, 0, maximum_age_ns=100),),
        marks=(FinancialPrice(110., 0, 0, maximum_age_ns=100),),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        operations=operations, carry_bundle=CarryBundle(events), retention='audit',
    ), audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=64, maximum_cash_postings=128,
        maximum_position_postings=128, maximum_state_cells=256, maximum_auxiliary_rows=640))


def _replay(tape):
    return QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit').simulate(
        financial_request=tape)


def _adjustment(at):
    return CarryEvent(105, 'funding_correction', (102,), at, 10, 501, 2,
                      rate='0.02', revision=1, causes=(102,))


@pytest.mark.parametrize(('fixing_at', 'available', 'anchor', 'lots'), (
    (5, 5, 12, 5), (5, 7, 12, 5), (5, 7, None, 3), (6, 7, None, 5),
), ids=('timely-causal', 'late-causal', 'boundary-first', 'after-fill'))
def test_public_funding_outcome_keeps_the_proved_fixing_membership(fixing_at, available, anchor, lots):
    result = _replay(_tape(11, fixing_at=fixing_at, available=available, anchor=anchor))
    assert result.nav == 1050 - lots
    assert result.closed_outcomes()['status'] == 'available'
    source = build_financial_outcome_source(result)
    restored = pickle.loads(pickle.dumps(source))
    assert restored == source
    row, = produce_financial_outcomes(result, restored).ledger.records
    assert (row.gross_pnl, row.allocated_funding_cost, row.net_pnl) == (50, lots, 50 - lots)
    if fixing_at == 5 and anchor is not None:
        assert source.clock is not None
        assert source.clock.funding_anchors == (((101, 12),) if available == 7 else None)


def test_late_causal_funding_projection_survives_cold_restore_and_revised_fills():
    prefix, full = _tape(7, revised=True), _tape(11, revised=True)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        assert _rows(owner.result(), 'carry.funding_payments') == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    cold, caller = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    with cold:
        assert caller == CALLER_BYTES
        cold.append(full, expected_generation=0)
        assert cold.advance_orders() is None
        result = cold.result(finalize=True)
    assert result.nav == 1043
    binding = result.metadata[METADATA_KEY]
    assert binding.clock.funding_anchors == ((101, 12),)
    group = result.closed_outcomes()
    assert group['status'] == 'available', group
    source = pickle.loads(pickle.dumps(build_financial_outcome_source(result)))
    record, = produce_financial_outcomes(result, source).ledger.records
    assert (record.gross_pnl, record.allocated_funding_cost, record.net_pnl) == (48, 5, 43)


def test_same_tick_reopening_with_equal_lots_moves_funding_to_its_actual_episode():
    tape = _tape(11, anchor=15)
    first, _, close = tape.operations
    roll = FinancialOperation(12, 12, 'position_fill', (0, 0, -3), 5, 5, price='110')
    opened = FinancialOperation(15, 15, 'position_fill', (0, 0, 3), 5, 5, price='100')
    replay = replace(tape, operations=(first, roll, opened, replace(close, payload=(0, 0, -3))))
    result = _replay(replay)
    assert result.nav == 1057
    source = build_financial_outcome_source(result)
    first, second = produce_financial_outcomes(result, source).ledger.records
    assert [first.allocated_funding_cost, second.allocated_funding_cost] == [0, 3]
    assert [first.net_pnl, second.net_pnl] == [30, 27]


def test_late_same_tick_funding_without_retained_anchor_is_unavailable():
    result = _replay(_tape(11))
    clock_binding = result.metadata[METADATA_KEY]
    old_clock = replace(clock_binding.clock, funding_anchors=None)
    original_reader = result.native.financial_funding_fixing_anchors_v1
    assert original_reader() is not None
    class LegacyNative:
        financial_funding_fixing_anchors_v1 = None

        def __getattr__(self, name):
            return getattr(result.native, name)

    legacy = replace(result, native=LegacyNative(),
                    metadata=MappingProxyType({**result.metadata, METADATA_KEY: replace(clock_binding, clock=old_clock)}))
    report = legacy.closed_outcomes()
    assert report['status'] == 'unavailable' and 'same-clock fixing proof' in report['reason']


@pytest.mark.parametrize('bad_at', (4, 7))
def test_funding_correction_before_parent_bill_leaves_checkpoint_unchanged(bad_at):
    bad = _tape(11, fixing_at=6, anchor=None, extra=(_adjustment(bad_at),))
    with pytest.raises(ValueError, match='correction economic clock precedes its payment'):
        _replay(bad)
    prefix = _tape(8, fixing_at=6, anchor=None)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        old = owner.state()
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='correction economic clock precedes its payment'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == old
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == packet
    for valid_at in (8, 9):
        cold, _ = NativeFinancialStreamSessionV2.restore(prefix, packet,
            expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
        with cold:
            cold.append(_tape(11, fixing_at=6, anchor=None, extra=(_adjustment(valid_at),)), expected_generation=0)
            assert cold.advance_orders() is None
            result = cold.result(finalize=True)
        assert result.nav == 1040
        postings = [row for row in _rows(result, 'account.operations') if row.get('channel') == 'Funding']
        assert [(row['economic_at'], row['available_at'], row['count']) for row in postings] == [(8, 8, -5), (valid_at, 10, -5)]


def test_net_funding_rejects_new_ids_for_the_same_fixing_but_allows_exact_retry():
    tape = _tape(11)
    fixing, payment = tape.carry_bundle.events
    replayed = replace(tape, carry_bundle=CarryBundle((fixing, payment, fixing, payment)))
    assert len(_rows(_replay(replayed), 'carry.funding_payments')) == 1
    second = replace(fixing, event_id=103, source_sequence=2, available_at=9)
    duplicate = replace(tape, carry_bundle=CarryBundle((fixing, payment, second)))
    with pytest.raises(ValueError, match='duplicate net funding fixing'):
        _replay(duplicate)
    prefix = _tape(8)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    cold, _ = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    with cold:
        before = cold.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='duplicate net funding fixing'):
            cold.append(duplicate, expected_generation=0)
        assert cold.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == before
        cold.append(tape, expected_generation=0)
        assert cold.advance_orders() is None
        assert cold.result(finalize=True).nav == 1045


def test_distinct_same_tick_net_fixing_uses_a_proved_position_change():
    tape = _tape(11, available=5, anchor=None)
    before, pay_before = tape.carry_bundle.events
    after = replace(before, event_id=103, source_sequence=1, available_at=7, causes=(12,))
    pay_before = replace(pay_before, source_sequence=2)
    pay_after = replace(pay_before, event_id=104, source_sequence=3, payload=(103,), causes=(103,))
    result = _replay(replace(tape, carry_bundle=CarryBundle((before, after, pay_before, pay_after))))
    assert [row['lots'] for row in _rows(result, 'carry.entitlements')] == [3, 5]
    assert [row['amount'] for row in _rows(result, 'carry.funding_payments')] == [-3, -5]
    source = build_financial_outcome_source(result)
    record, = produce_financial_outcomes(result, source).ledger.records
    assert (record.allocated_funding_cost, record.net_pnl, result.nav) == (8, 42, 1042)


def test_detached_owner_refuses_reissued_fixing_and_early_correction_before_posting():
    cut = 24
    source, whole, plan = funding_tape(cut, False, predeclared=False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root = funding_suffix(prior, source, cut)
    fixing, _, adjustment = whole.financial.carry_bundle.events
    reissued = replace(fixing, event_id=1050, available_at=25, received_at=25, causes=(), source_id=1050)
    for event, reason in ((reissued, 'duplicate net funding fixing'),
                          (replace(adjustment, economic_at=23), 'correction predates its physical owner')):
        data = replace(whole.financial, carry_bundle=CarryBundle((event,)))
        invalid = funding_suffix(prior, with_financial(whole, data), cut, new_funding=True)
        with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
            _client_views(owner)
            packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with _restore(root, packet, config(prior, plan)) as owner:
            before = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            with pytest.raises(ValueError, match=reason):
                owner.append(invalid, expected_generation=0)
            assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == before
            assert _balances(owner.result()) == _balances(prior)


def _actual_prefix_and_suffix(*, available, anchor, reopened=False):
    tape = _tape(11, available=available, anchor=anchor)
    first, second, close = tape.operations
    if reopened:
        second = FinancialOperation(12, 12, 'position_fill', (0, 0, -3), 5, 5, price='110')
        new_open = FinancialOperation(15, 15, 'position_fill', (0, 0, 3), 5, 5, price='100')
        operations = (first, second, new_open)
        opening_cash, opening_lots, realized = 1027, 3, 30
    else:
        operations = (first, second)
        opening_cash, opening_lots, realized = (997 if anchor is None else 995), 5, 0
    prefix_tape = _tape(8, available=available, anchor=anchor)
    prefix = _replay(replace(prefix_tape, operations=operations))
    suffix = _replay(replace(tape, operations=(replace(close, payload=(0, 0, -opening_lots)),),
        carry_bundle=None, audit_plan=replace(tape.audit_plan, opening_at=8),
        opening_balances=((0, 0, (opening_cash, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, opening_lots, 100.0, realized),)))
    return prefix, suffix


@pytest.mark.parametrize(('available', 'anchor', 'reopened', 'net', 'amounts'), (
    (5, 12, False, 45, {'financial:0:0:11': -5}),
    (7, 12, False, 45, {'financial:0:0:11': -5}),
    (7, None, False, 47, {'financial:0:0:11': -3}),
    (7, 15, True, 27, {'financial:0:0:11': 0, 'financial:0:0:15': -3}),
), ids=('timely-anchor', 'late-anchor', 'boundary-first', 'late-equal-lots-reopen'))
def test_imported_lifetime_keeps_native_funding_fixing(available, anchor, reopened, net, amounts):
    prefix, suffix = _actual_prefix_and_suffix(available=available, anchor=anchor, reopened=reopened)
    result = suffix.with_outcome_history(prefix)
    key = 'financial_outcome_history_v2'
    retained = pickle.loads(pickle.dumps(result.metadata[key]))
    assert retained == result.metadata[key]
    archived = replace(result, metadata=MappingProxyType({**result.metadata, key: retained}))
    outcome = archived.closed_outcomes()
    assert outcome['status'] == 'available', outcome
    metric, = (row for row in outcome['metrics'] if row['metric_id'].endswith('.net_pnl'))
    assert metric['value'] == net
    recon = outcome['provenance']['executed_account_reconciliation']
    assert recon['funding_attribution']['episode_amounts'] == amounts


def test_imported_funding_fixing_without_legacy_anchor_is_unavailable():
    prefix, suffix = _actual_prefix_and_suffix(available=7, anchor=12)
    segment = capture_segment(prefix)
    binding = segment.clock_binding
    legacy_binding = replace(binding, clock=replace(binding.clock, funding_anchors=None))
    legacy_source = replace(segment.source, fixing_clock=legacy_binding)
    legacy_segment = replace(segment, source=legacy_source, clock_binding=legacy_binding)
    history = FinancialOutcomeHistoryV2(segments=(legacy_segment, capture_segment(suffix)))
    with pytest.raises(OutcomeUnavailable, match='same-clock fixing proof'):
        project_history(pickle.loads(pickle.dumps(history)))


def test_imported_history_byte_budget_charges_fixing_anchor_once(monkeypatch):
    from quantbt.core import financial_outcome_history_v2 as history_module
    from quantbt.core.financial_funded_outcome_source import _population
    from quantbt.core.financial_outcome_pages import _encode

    prefix, _ = _actual_prefix_and_suffix(available=7, anchor=12)
    segment = capture_segment(prefix)
    source = segment.source
    clock = segment.clock_binding.clock
    assert source.clock is clock and clock.funding_anchors == ((101, 12),)
    required = (_population(source.pages)[1] + len(_encode(source.chronology._payload()))
                + len(clock.header_json) + sum(map(len, clock.event_rows + clock.root_rows))
                + len(_encode(clock.funding_anchors)))
    monkeypatch.setattr(history_module, '_MAXIMUM_HISTORY_BYTES', required)
    history = FinancialOutcomeHistoryV2(segments=(segment,))
    assert pickle.loads(pickle.dumps(history)) == history
    monkeypatch.setattr(history_module, '_MAXIMUM_HISTORY_BYTES', required - 1)
    with pytest.raises(OutcomeUnavailable, match='exceeds16MiB'):
        FinancialOutcomeHistoryV2(segments=(segment,))
