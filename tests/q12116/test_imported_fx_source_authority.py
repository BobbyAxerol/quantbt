"""A detached book inherits the same FX source rules as a continuous owner."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialPrice, native_financial_module
from quantbt.core.financial_stream_binding import prepare_financial_stream_before
from quantbt.core.fx_invalidation import CAPABILITY
from quantbt.core.outcome_source import OutcomeUnavailable

from .test_imported_fx_opening_continuity import _foreign_fee, _opening_fx
from .test_imported_product_preflight import CLOCKS, SUCCESSOR_FILL_OPERATION_ID, cases
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _values
from .test_physical_action_receipts import _run
from .test_physical_imported_root_restore import _restore


CONFLICT = 'retrograde/conflicting FX witness'


def _inputs(cross):
    source, (root, _, _, terminal), plan = cases(cross)
    component = source.financial
    events = tuple(replace(row, source_id=801, source_sequence=i) if row.kind == 'fx' else row
                   for i, row in enumerate(component.carry_bundle.events))
    invalidated = CarryEvent(801, 'fx_invalidate', (1, 1), 29, 29, 801, 8, revision=5)
    recovered = CarryEvent(802, 'fx', (1, 100), 31, 31, 801, 9, reference='1', revision=6)
    bundle = replace(component.carry_bundle, events=(*events, invalidated, recovered))
    handshake = replace(source.handshake, required_capabilities=tuple(sorted({
        *source.handshake.required_capabilities, CAPABILITY})))
    source = replace(source, financial=replace(component, carry_bundle=bundle), handshake=handshake)
    quote = FinancialPrice(1., 31, 31, revision=6, maximum_age_ns=100)
    return source, _opening_fx(root, quote), _foreign_fee(_opening_fx(terminal, quote)), plan


def _events(request, *events):
    component = request.financial
    return replace(request, financial=replace(component,
        carry_bundle=replace(component.carry_bundle, events=events)))


def _checkpoint(owner):
    return owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)


def _money(result):
    group = result.closed_outcomes()['closed_action']
    assert _values(group) == [2, -27, 14, .5]
    fee, = (row for row in group['source']['fx_basis']['fixings']
            if row['kind'] == 'CURRENT_FEE' and row['operation_id'] == SUCCESSOR_FILL_OPERATION_ID)
    assert (fee['fixing_at_ns'], fee['reporting_count'], fee['quote_event_id'], fee['quote_revision']) == (40, 2, 804, 7)
    balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [row['available'] for row in balances] == [1269, 0, 1104, 0]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_import_preserves_native_fx_source_through_admission_and_durable_restore(cross):
    source, root, terminal, plan = _inputs(cross)
    prior = _run(source, plan).with_action_fx_basis(source)
    prefix = prior.action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    valid = CarryEvent(804, 'fx', (1, 100), 39, 39, 801, 10, reference='2', revision=7)
    invalid = (replace(valid, source_id=999, reference='10'), replace(valid, revision=3),
               replace(valid, source_sequence=9), replace(valid, economic_at=30))
    terminal_good = _events(terminal, valid)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        assert owner.result().native.fx_validity_ids.tolist() == [1, 802, 801, 9]
        saved = _checkpoint(owner)

    for event in invalid:
        with pytest.raises(ValueError, match=CONFLICT):
            NativeFinancialStreamSessionV2(_events(terminal, event), **config)
    wrong = _events(terminal, invalid[0])
    before = prepare_financial_stream_before(wrong, outcome_plan=plan, execution_source='recorded_reports',
                                             action_import_identity=prefix.identity)
    with pytest.raises(ValueError, match=CONFLICT):
        native_financial_module(wrong).NativeFeedbackSessionCore.from_financial_stream_v2(wrong, before, prefix)
    with pytest.raises(OutcomeUnavailable, match='pending order receipts require a sealed native stream handoff'):
        _run(wrong, plan).with_action_history(prior)

    with _restore(root, saved, config) as owner:
        state = owner.state()
        checkpoint = _checkpoint(owner)
        for event in invalid:
            with pytest.raises(ValueError, match=CONFLICT):
                owner.append(_events(terminal, event), financial_clocks=CLOCKS, expected_generation=0)
        assert owner.state() == state and _checkpoint(owner) == checkpoint
        owner.append(terminal_good, financial_clocks=CLOCKS, expected_generation=0)
        pending = _checkpoint(owner)
    with _restore(root, pending, config) as owner:
        assert owner.state()['generation'] == 1
        _advance(owner)
        work = owner.continuation_work()
        assert work['inherited_nonzero_fills'] == 1
        assert work['physical_suffix'].original_nonzero_fills == 3
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal_good))
        _money(result)
        assert result.native.fx_validity_ids.tolist() == [1, 804, 801, 10]
        processed = _checkpoint(owner)
    with _restore(root, processed, config) as owner:
        with pytest.raises(RuntimeError, match='complete or failed; no replay/retry'):
            owner.advance_orders()
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        _money(owner.result().with_action_fx_basis((root, terminal_good)))


def test_imported_fx_source_survives_intermediate_owner_without_fx_dispatch():
    source, root, terminal, plan = _inputs(False)
    prior = _run(source, plan).with_action_fx_basis(source)
    bridge = replace(root, financial=replace(root.financial, operations=()))
    with NativeFinancialStreamSessionV2(bridge, execution_source='recorded_reports', outcome_plan=plan,
                                        imported_action_prefix=prior.action_prefix_for_import()) as owner:
        _advance(owner)
        prefix = owner.result(finalize=True).with_action_fx_basis((bridge,)).action_prefix_for_import()
    component = terminal.financial
    orders = component.order_bundle
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, as_of=36))
    first, *rest = component.operations
    operations = (replace(first, economic_at=37, available_at=37), *rest)
    successor = replace(terminal, financial=replace(component, audit_plan=replace(component.audit_plan, opening_at=36),
                        order_bundle=replace(orders, started_at=36, initial_risk=risk), operations=operations))
    valid = CarryEvent(804, 'fx', (1, 100), 39, 39, 801, 10, reference='2', revision=7)
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    with pytest.raises(ValueError, match=CONFLICT):
        NativeFinancialStreamSessionV2(_events(successor, replace(valid, source_id=999)), **config)
    request = _events(successor, valid)
    with NativeFinancialStreamSessionV2(request, **config) as owner:
        _advance(owner)
        _money(owner.result(finalize=True).with_action_fx_basis((request,)))
