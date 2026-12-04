"""A detached V6 book preserves the order risk rules of the sealed predecessor."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_stream_binding import prepare_financial_stream_before
from quantbt.core.outcome_source import OutcomeInvalid
from quantbt.core.risk import RiskObligation

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner, _values
from .test_physical_action_receipts import _run
from .test_physical_imported_root_restore import _requests, _restore


ERROR = 'recorded risk policy differs from sealed predecessor'


def _with_risk(request, **fields):
    financial = request.financial
    orders = financial.order_bundle
    return replace(request, financial=replace(financial,
        order_bundle=replace(orders, initial_risk=replace(orders.initial_risk, **fields))))


def _with_margin_rate(request):
    profiles = request.financial.order_bundle.initial_risk.profiles
    higher = tuple(replace(row, margin=replace(row.margin, initial_rate=.25, maintenance_rate=.20))
                   for row in profiles)
    return _with_risk(request, profiles=higher)


def _fixture(cross):
    source, (initial, _, terminal), plan = _requests(cross)
    component = initial.financial
    orders = replace(component.order_bundle, scheduled_commands=(), recorded_reports=())
    root = replace(initial, financial=replace(component, as_of=3, order_bundle=orders))
    return source, root, terminal, plan


def _actual_risk(result, *, cross):
    risk = result.native.risk_summary()['actual']
    assert [row['maintenance_margin'] for row in risk['units']] == [10, 10]
    if cross:
        assert risk['margin_pools'][0]['maintenance_margin'] == 20
    else:
        assert 'margin_pools' not in risk
    return risk


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_sealed_risk_policy_guards_root_native_factory_and_restore(cross):
    source, root, terminal, plan = _fixture(cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    prefix = prior.action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    risk = root.financial.order_bundle.initial_risk
    a, b = risk.profiles
    mark, = risk.frame.marks
    quote, foreign = risk.frame.fx
    collateral = replace(a.collateral[0], locked_eligible=True)
    wrong = [
        _with_margin_rate(root),
        _with_risk(root, profiles=(replace(a, revision=a.revision+1), b)),
        _with_risk(root, profiles=(replace(a, maximum_age_ns=a.maximum_age_ns+1), b)),
        _with_risk(root, profiles=(replace(a, collateral=(collateral, *a.collateral[1:])), b)),
        _with_risk(root, frame=replace(risk.frame, marks=(replace(mark, maximum_age_ns=500),))),
        _with_risk(root, frame=replace(risk.frame, fx=(quote, None))),
        _with_risk(root, frame=replace(risk.frame, fx=(quote, replace(foreign, maximum_age_ns=500)))),
        _with_risk(root, horizons=(10,)),
    ]
    if cross:
        wrong.append(_with_risk(root, profiles=(replace(a, pool_id=4), replace(b, pool_id=4))))
    for request in wrong:
        with pytest.raises(OutcomeInvalid, match=ERROR):
            NativeFinancialStreamSessionV2(request, **config)
    haircut = replace(root, financial=replace(root.financial, haircuts=(1., .5)))
    with pytest.raises(OutcomeInvalid, match='valuation collateral policy differs'):
        NativeFinancialStreamSessionV2(haircut, **config)

    altered = wrong[0]
    before = prepare_financial_stream_before(altered, outcome_plan=plan, execution_source='recorded_reports',
                                             action_import_identity=prefix.identity)
    factory = native_financial_module(altered).NativeFeedbackSessionCore.from_financial_stream_v2
    with pytest.raises(OutcomeInvalid, match=ERROR):
        factory(altered, before, prefix)

    # A risk frame's raw price shadows are replaced by committed prices.
    root = _with_risk(root, frame=replace(risk.frame, marks=(replace(mark, value=900.),)))
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        result = owner.result()
        initial_risk = _actual_risk(result, cross=cross)
        initial_balances = result.financial_audit_page('account.terminal_balances',0)['rows']
        initial_positions = result.financial_audit_page('account.terminal_positions',0)['rows']
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with pytest.raises(OutcomeInvalid, match=ERROR):
        _restore(altered, saved, config)
    with _restore(root, saved, config) as owner:
        suffix = replace(root, financial=replace(root.financial, as_of=4))
        state = owner.state()
        before = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='changed immutable observation/risk'):
            owner.append(_with_margin_rate(suffix), expected_generation=0)
        assert owner.state() == state
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == before
        result = owner.result()
        assert _actual_risk(result, cross=cross) == initial_risk
        assert result.financial_audit_page('account.terminal_balances',0)['rows'] == initial_balances
        assert result.financial_audit_page('account.terminal_positions',0)['rows'] == initial_positions
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0

    changed_terminal = _with_margin_rate(terminal)
    report = _run(changed_terminal, plan).with_action_history(prior)
    with pytest.raises(OutcomeInvalid, match=ERROR):
        report.with_action_fx_basis(changed_terminal)
    valid = _run(terminal, plan).with_action_history(prior).with_action_fx_basis(terminal)
    assert _values(valid.closed_outcomes()['closed_action']) == [2, 24, 12, .5]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_risk_handoff_keeps_due_obligations_and_rolls_elapsed_horizons(cross):
    source, root, _, plan = _fixture(cross)
    due = RiskObligation(obligation_id=818,account=0,currency=0,count=7,due_at=10,available_at=0,
                         kind='external_outflow')
    source = _with_risk(source, obligations=(due,), horizons=(1, 2, 10))
    original = _first_owner(source, plan).with_action_fx_basis((source,))
    risk = _actual_risk(original, cross=cross)
    rows = [row for row in risk['units'][0]['liquidity'] if row['currency'] == 0]
    assert [(row['horizon'], row['liquidity_count']) for row in rows] == [(3, 100), (10, 93)]
    prefix = original.action_prefix_for_import()
    orders = root.financial.order_bundle
    frame = replace(orders.initial_risk.frame, as_of=3)
    risk = replace(orders.initial_risk, frame=frame, horizons=(3, 10), obligations=(due,))
    root = replace(root, financial=replace(root.financial,
        order_bundle=replace(orders, started_at=3, initial_risk=risk)))
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    for change in (dict(obligations=()), dict(obligations=(replace(due,count=0),)), dict(horizons=(3, 11))):
        with pytest.raises(OutcomeInvalid, match=ERROR):
            NativeFinancialStreamSessionV2(_with_risk(root, **change), **config)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        risk = _actual_risk(owner.result(), cross=cross)
        rows = [row for row in risk['units'][0]['liquidity'] if row['currency'] == 0]
        assert [(row['horizon'], row['liquidity_count']) for row in rows] == [(3, 100), (10, 93)]
        owner.append(replace(root, financial=replace(root.financial, as_of=4)), expected_generation=0)
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, checkpoint, config) as owner:
        risk = _actual_risk(owner.result(), cross=cross)
        rows = [row for row in risk['units'][0]['liquidity'] if row['currency'] == 0]
        assert [(row['horizon'], row['liquidity_count']) for row in rows] == [(4, 100), (10, 93)]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
