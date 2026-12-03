"""An imported native V6 book keeps the monetary knowledge of its predecessor."""
from dataclasses import replace
import pickle

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, native_financial_module
from quantbt.core.financial_stream_binding import FinancialInputClockV2, prepare_financial_stream_before
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.fx_invalidation import CAPABILITY as FX_INVALIDATION
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

from .test_imported_product_preflight import CLOCKS, SUCCESSOR_FILL_OPERATION_ID, cases
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _values
from .test_physical_action_receipts import _actions, _inputs, _run
from .test_physical_imported_root_restore import _restore


def _foreign_fee(request):
    component = request.financial
    orders = component.order_bundle
    exit_report, = orders.recorded_reports
    fill = replace(exit_report.operation, fees=((1, 1, 9010),))
    operations = tuple(replace(row, payload=(0, 1, 0, -59)) if row.operation_id == 72 else row
                       for row in component.operations)
    return replace(request, financial=replace(component, operations=operations,
        order_bundle=replace(orders, recorded_reports=(replace(exit_report, operation=fill),))))


def _opening_fx(request, quote):
    component = request.financial
    fx = (component.fx[0], quote)
    orders = component.order_bundle
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, fx=fx))
    return replace(request, financial=replace(component, fx=fx, order_bundle=replace(orders, initial_risk=risk)))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_sealed_opening_quote_is_checked_before_sdk_native_and_restore_admission(cross):
    source, (root, _, _, terminal), plan = cases(cross)
    original = _run(source, plan)
    prior = original.with_action_fx_basis(source)
    prefix = prior.action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    terminal = _foreign_fee(terminal)
    quote = terminal.financial.fx[1]
    for bad_quote in (replace(quote, value=10.), replace(quote, economic_at=26),
                      replace(quote, available_at=28), replace(quote, revision=5),
                      replace(quote, maximum_age_ns=200), None):
        wrong = _opening_fx(terminal, bad_quote)
        with pytest.raises(OutcomeInvalid, match='opening FX differs from sealed predecessor'):
            NativeFinancialStreamSessionV2(wrong, **config)

    wrong = _opening_fx(terminal, replace(quote, value=10.))
    before = prepare_financial_stream_before(wrong, outcome_plan=plan, execution_source='recorded_reports',
                                             action_import_identity=prefix.identity)
    native = native_financial_module(wrong)
    with pytest.raises(OutcomeInvalid, match='opening FX differs from sealed predecessor'):
        native.NativeFeedbackSessionCore.from_financial_stream_v2(wrong, before, prefix)
    with pytest.raises(OutcomeInvalid, match='opening FX differs from sealed predecessor'):
        _restore(_opening_fx(root, replace(quote, value=10.)), saved, config)
    with pytest.raises(OutcomeUnavailable, match='pending order receipts require a sealed native stream handoff'):
        _run(wrong, plan).with_action_history(prior)

    with pytest.raises(OutcomeUnavailable, match='terminal order feedback requires the sealed original dispatch clock'):
        original.action_prefix_for_import()
    with pytest.raises(OutcomeUnavailable, match='foreign opening capital requires explicit historical'):
        prefix.history.reconcile()


def test_unfunded_foreign_currency_still_requires_an_original_fx_source():
    source, plan = _inputs(35, cross=False, with_fees=True)
    component = source.financial
    fx = (*component.fx, FinancialPrice(2., 0, 0, revision=1, maximum_age_ns=100))
    orders = component.order_bundle
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, fx=fx))
    source = replace(source, financial=replace(component, currencies=(*component.currencies, FinancialCurrency('1')),
        fx=fx, order_bundle=replace(orders, initial_risk=risk)))
    original = _run(source, plan)
    rows = original.financial_audit_page('account.terminal_balances', 0)['rows']
    balances = tuple((row['account'], row['currency'], (row['available'], 0, 0, 0, 0, 0, 0)) for row in rows)
    rows = original.financial_audit_page('account.terminal_positions', 0)['rows']
    positions = tuple((row['account'], row['instrument'], 0, 0., row['realized_native_count']) for row in rows)
    current = source.financial
    root = replace(source, financial=replace(current, as_of=36, opening_balances=balances, opening_positions=positions,
        audit_plan=replace(current.audit_plan, opening_at=35), operations=(),
        order_bundle=replace(current.order_bundle, started_at=35, scheduled_commands=(), recorded_reports=(),
            initial_risk=replace(risk, frame=replace(risk.frame, as_of=35)))))
    with pytest.raises(OutcomeUnavailable, match='opening requires sealed predecessor FX sources'):
        NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan,
                                        imported_action_prefix=original.action_prefix_for_import())
    prefix = original.with_action_fx_basis(source).action_prefix_for_import()
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan,
                                        imported_action_prefix=prefix) as owner:
        _advance(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_sealed_fx_invalidation_survives_import_and_only_original_source_can_recover(cross):
    source, (root, _, _, terminal), plan = cases(cross)
    component = source.financial
    events = tuple(replace(row, source_id=766, source_sequence=i) if row.kind == 'fx' else row
                   for i, row in enumerate(component.carry_bundle.events))
    invalidation = CarryEvent(766, 'fx_invalidate', (1, 1), 34, 34, 766, len(events), revision=5)
    carry = replace(component.carry_bundle, events=(*events, invalidation))
    handshake = replace(source.handshake, required_capabilities=tuple(sorted({
        *source.handshake.required_capabilities, FX_INVALIDATION})))
    source = FinancialExecutionRequestV1(financial=replace(component, carry_bundle=carry), handshake=handshake)
    prefix = _run(source, plan).with_action_fx_basis(source).action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    with pytest.raises(OutcomeInvalid, match='invalidated FX must remain absent'):
        NativeFinancialStreamSessionV2(root, **config)

    component = root.financial
    root = replace(root, financial=replace(component, as_of=component.audit_plan.opening_at,
                                           fx=(component.fx[0], None), operations=()))
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        opening = owner.result()
        assert opening.native.fx_validity_ids.tolist() == [1, 766, 766, len(events)]
        assert opening.native.fx_validity_metadata.tolist() == [34, 34, 34, 5, 1]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    terminal = _foreign_fee(terminal)
    component = terminal.financial
    recovery = CarryEvent(767, 'fx', (1, 100), 35, 38, 766, len(events)+1, reference='2', revision=6)
    clocks = (FinancialInputClockV2(operation_id=71, source_id=71, source_sequence=0), *CLOCKS)
    def request(event):
        return replace(terminal, financial=replace(component, fx=(component.fx[0], None),
            carry_bundle=replace(component.carry_bundle, events=(event,))))

    valid = request(recovery)
    with _restore(root, checkpoint, config) as owner:
        unchanged = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        for wrong in (replace(recovery, source_id=999), replace(recovery, economic_at=34)):
            with pytest.raises(ValueError, match='retrograde/conflicting FX witness'):
                owner.append(request(wrong), financial_clocks=clocks, expected_generation=0)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == unchanged
        owner.append(valid, financial_clocks=clocks, expected_generation=0)
        pending = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    with _restore(root, pending, config) as owner:
        _advance(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, valid))
        assert result.native.fx_validity_ids.tolist() == [1, 767, 766, len(events)+1]
        assert result.native.fx_validity_metadata.tolist() == [35, 38, 38, 6, 0]
        group = result.closed_outcomes()['closed_action']
        assert _values(group) == [2, -27, 14, .5]
        fee, = (row for row in group['source']['fx_basis']['fixings']
                if row['kind']=='CURRENT_FEE' and row['operation_id']==SUCCESSOR_FILL_OPERATION_ID)
        assert (fee['fixing_at_ns'], fee['reporting_count'], fee['quote_event_id']) == (40, 2, 767)
        cash = result.financial_audit_page('account.terminal_balances', 0)['rows']
        assert [row['available'] for row in cash] == [1269, 0, 1104, 0]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('observe', (False, True), ids=('inherited-quote', 'later-observation'))
def test_opening_fx_through_durable_restore_and_later_native_observation(cross, observe):
    source, (root, _, _, terminal), plan = cases(cross)
    prior = _run(source, plan).with_action_fx_basis(source)
    prefix = pickle.loads(pickle.dumps(prior.action_prefix_for_import(), protocol=5))
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    terminal = _foreign_fee(terminal)
    if observe:
        fx = CarryEvent(766, 'fx', (1, 100), 39, 39, 766, 0, reference='2', revision=5)
        carry = replace(terminal.financial.carry_bundle, events=(fx,))
        terminal = replace(terminal, financial=replace(terminal.financial, carry_bundle=carry))

    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, saved, config) as owner:
        component = terminal.financial
        wrong_fx = (component.fx[0], replace(component.fx[1], value=10.))
        wrong = replace(terminal, financial=replace(component, fx=wrong_fx))
        before = owner.state()
        before_checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='changed immutable execution configuration'):
            owner.append(wrong, financial_clocks=CLOCKS, expected_generation=0)
        assert owner.state() == before
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == before_checkpoint
        owner.append(terminal, financial_clocks=CLOCKS, expected_generation=0)
        _advance(owner)
        work = owner.continuation_work()
        assert work['inherited_nonzero_fills'] == 1
        assert work['physical_suffix'].original_nonzero_fills == 3
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))

    group = result.closed_outcomes()['closed_action']
    assert _values(group) == [2, -27, 14 if observe else 13, .5]
    assert next(row['value'] for row in group['metrics'] if row['metric_id'].endswith('.allocated_funding_cost')) == 14
    fixings = [row for row in group['source']['fx_basis']['fixings']
               if row['kind'] == 'CURRENT_FEE' and row['operation_id'] == SUCCESSOR_FILL_OPERATION_ID]
    assert [(row['fixing_at_ns'], row['reporting_count'], row['quote_economic_at'], row['quote_revision'])
            for row in fixings] == [(40, 2, 39, 5) if observe else (40, 1, 27, 4)]
    assert result.closed_outcomes(start_ns=37, end_ns=55)['closed_action']['contract']['baseline_equity'] == 2364
    cash_before_exit = [row for row in result.financial_audit_page('account.cash_postings', 0)['rows']
                        if row['currency'] == 1 and row['bucket'] == 'Available' and row['available_at'] < 40]
    assert [(row['available_at'], row['after_count']) for row in cash_before_exit] == [(36, 50), (38, 45)]
    assert result.closed_outcomes(start_ns=40, end_ns=55)['closed_action']['contract']['baseline_equity'] == (
        2404 if observe else 2359)
    assert [(a['reporting_net_count'], a['completion']['terminal_at_ns']) for a in _actions(result).values()] == [
        (69, 49), (-96, 33)]
    cash = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [row['available'] for row in cash] == [1269, 0, 1104, 0]
