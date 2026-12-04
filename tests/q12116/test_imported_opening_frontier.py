"""A detached V6 book must leave the predecessor's last money timestamp intact."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_stream_binding import FinancialInputClockV2, prepare_financial_stream_before

from .test_imported_product_preflight import CLOCKS, cases
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _values
from .test_physical_action_receipts import _actions, _run
from .test_physical_imported_root_restore import _restore


FRONTIER = 35
ERROR = 'financial activity must follow its sealed predecessor frontier'
SPOT_CLOCK = FinancialInputClockV2(operation_id=71, source_id=71, source_sequence=0)


def _fixture(cross):
    source, (initial, _, _, terminal), plan = cases(cross)
    root = replace(initial, financial=replace(initial.financial, as_of=FRONTIER, operations=()))
    return source, root, terminal, plan


def _spot_at(request, at):
    spot, *rest = request.financial.operations
    return replace(request, financial=replace(request.financial,
        operations=(replace(spot, economic_at=at, available_at=at), *rest)))


def _available(result):
    return [row['available'] for row in result.financial_audit_page('account.terminal_balances', 0)['rows']]


def _money(result):
    assert _values(result.closed_outcomes()['closed_action']) == [2, -27, 13, .5]
    assert _available(result) == [1269, 0, 1104, 0]
    assert [(row['reporting_net_count'], row['completion']['terminal_at_ns'])
            for row in _actions(result).values()] == [(69, 49), (-96, 33)]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_sealed_opening_frontier_refuses_raw_cash_before_native_or_append(cross):
    source, root, terminal, plan = _fixture(cross)
    prior = _run(source, plan).with_action_fx_basis(source)
    prefix = prior.action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    invalid = ((_spot_at(terminal, FRONTIER - 1), 'at/after started_at'),
               (_spot_at(terminal, FRONTIER), ERROR))
    for request, reason in invalid:
        with pytest.raises(ValueError, match=reason):
            NativeFinancialStreamSessionV2(request, **config)
    same_time, _ = invalid[-1]
    before = prepare_financial_stream_before(same_time, outcome_plan=plan, execution_source='recorded_reports',
                                             action_import_identity=prefix.identity)
    native = native_financial_module(same_time)
    with pytest.raises(ValueError, match=ERROR):
        native.NativeFeedbackSessionCore.from_financial_stream_v2(same_time, before, prefix)

    with NativeFinancialStreamSessionV2(root, **config) as owner:
        state = owner.state()
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        for request, reason in invalid:
            with pytest.raises(ValueError, match=reason):
                owner.append(request, financial_clocks=(SPOT_CLOCK, *CLOCKS), expected_generation=0)
        assert owner.state() == state
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == checkpoint
        _advance(owner)
        assert _available(owner.result()) == [1260, 0, 1104, 0]
        receipt = owner.append(terminal, financial_clocks=(SPOT_CLOCK, *CLOCKS), expected_generation=0)
        assert receipt['generation'] == 1
        pending = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    with _restore(root, pending, config) as owner:
        _advance(owner)
        work = owner.continuation_work()
        assert work['inherited_nonzero_fills'] == 0 and work['physical_suffix'].original_nonzero_fills == 4
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))
        _money(result)
        spot = next(row for row in result.financial_audit_page('account.operations', 0)['rows']
                    if row['operation_id']==71 and row['parent_row'] is None)
        assert spot['available_at'] == FRONTIER + 1


def test_same_timestamp_checks_native_ingress_and_allows_market_observations():
    source, root, terminal, plan = _fixture(False)
    prefix = _run(source, plan).with_action_fx_basis(source).action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    component = terminal.financial
    orders = component.order_bundle
    submit, = orders.scheduled_commands
    report, = orders.recorded_reports
    same_submit = replace(submit, economic_at=FRONTIER, available_at=FRONTIER, received_at=FRONTIER)
    same_fill = replace(report, economic_at=FRONTIER, available_at=FRONTIER,
                       operation=replace(report.operation, economic_at=FRONTIER, available_at=FRONTIER))
    for order_bundle in (replace(orders, scheduled_commands=(same_submit,)),
                         replace(orders, recorded_reports=(same_fill,))):
        request = replace(terminal, financial=replace(component, order_bundle=order_bundle))
        with pytest.raises(ValueError, match=ERROR):
            NativeFinancialStreamSessionV2(request, **config)

    funding = next(row for row in source.financial.carry_bundle.events if row.kind == 'funding_payment')
    funding = replace(funding, economic_at=FRONTIER, available_at=FRONTIER, received_at=FRONTIER, causes=())
    request = replace(root, financial=replace(root.financial,
        carry_bundle=replace(root.financial.carry_bundle, events=(funding,))))
    with pytest.raises(ValueError, match=ERROR):
        NativeFinancialStreamSessionV2(request, **config)

    mark = CarryEvent(818, 'mark', (1, 100), FRONTIER, FRONTIER, 818, 0, reference='101', revision=1)
    request = replace(root, financial=replace(root.financial,
        carry_bundle=replace(root.financial.carry_bundle, events=(mark,))))
    with NativeFinancialStreamSessionV2(request, **config) as owner:
        _advance(owner)
        result = owner.result()
        assert _available(result) == [1260, 0, 1104, 0]
        assert not result.financial_audit_page('account.operations', 0)['rows']
