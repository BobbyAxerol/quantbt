"""Literal risk, carry and partial recovery on the public financial owner."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import MarginParameters

from .test_modeled_immediate_match_frontier import _event, _fills, _quote
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


def long_request(horizon, mark, *, funding_rate=None, depth=0, attempt_close=False,
                 cash=200, margin=MarginParameters(.2, .01)):
    fee = OrderExecutionFee(currency=1, basis='quote_notional', rate='0', minimum_count=2)
    quotes = (_quote(1,7,-1,depth,76),) if depth and horizon >= 7 else ()
    financial = gross((), quotes, opening_lots=10, horizon=horizon, fees=(fee,)).financial
    orders = financial.order_bundle
    risk = orders.initial_risk
    profile, = risk.profiles
    profile = replace(profile, margin=margin)
    opening_risk = replace(risk, profiles=(profile,))
    observed = replace(financial.marks[0], value=float(mark), economic_at=3, available_at=3)
    reporting_risk = replace(opening_risk, frame=replace(opening_risk.frame, as_of=horizon, marks=(observed,)))
    events = [_event(100,3,'mark',(0,1000),reference=str(mark))]
    if funding_rate is not None:
        events.extend((
            _event(101,4,'funding_entitlement',(0,0,10),reference='100'),
            _event(102, 5, 'funding_payment', (101,), rate=funding_rate, received=8, causes=(101,)),
        ))
    if attempt_close:
        events.append(maintenance_check(event_id=103,source_id=1_000_103,source_sequence=0,at=5,
            account=0,symbol=0,order_id=300,task_id=300,command_id=300,maximum_lots=10,limit_ticks=76,
            causes=(100,)))
    financial = replace(financial,
        opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
        risk_request=reporting_risk,order_bundle=replace(orders,initial_risk=opening_risk),
        carry_bundle=replace(financial.carry_bundle,events=tuple(row for row in events if row.available_at <= horizon)))
    return FinancialExecutionRequestV1(financial=financial)


def actual_health(result):
    unit, = result.native.risk_summary()['actual']['units']
    return unit['nav'], unit['maintenance_margin'], unit['maintenance_shortfall']


@pytest.mark.parametrize('mark,nav,requirement,gap',((81,10,8.1,0),(80,0,8.,8.)))
def test_threshold_and_mark_risk_stay_independent_of_matching(mark,nav,requirement,gap):
    threshold = Fraction(8000,99)
    assert 200 + 10 * (threshold-100) - threshold/10 == 0
    result = _simulate(long_request(6,mark))
    assert actual_health(result) == pytest.approx((nav,requirement,gap))
    assert _fills(result) == []
    assert result.native.posting_count == 0


def test_due_funding_crosses_maintenance_at_the_same_mark_once():
    before = _simulate(long_request(4, 81, funding_rate='0.002'))
    after = _simulate(long_request(8, 81, funding_rate='0.002'))
    assert actual_health(before) == pytest.approx((10,8.1,0))
    assert actual_health(after) == pytest.approx((8,8.1,.1))
    assert after.financial_audit_page('carry.funding_payments',0)['rows'] == [
        {'payment_id':102,'entitlement':101,'amount':-2,'revision':0},
    ]
    assert _fills(before) == _fills(after) == []


def test_funding_reduces_equity_below_the_unchanged_native_requirement():
    settings = dict(cash=1000, margin=MarginParameters(1., .97), funding_rate='0.05')
    before = _simulate(long_request(4, 100, **settings))
    after = _simulate(long_request(8, 100, **settings))
    assert actual_health(before) == pytest.approx((1000, 970, 0))
    assert actual_health(after) == pytest.approx((950, 970, 20))
    payment, = after.financial_audit_page('carry.funding_payments', 0)['rows']
    assert payment['entitlement'] == 101 and payment['amount'] == -50
    assert _fills(before) == _fills(after) == []


def test_gap_partial_recovery_uses_actual_depth_and_leaves_negative_equity():
    before = _simulate(long_request(6,75,depth=4,attempt_close=True))
    after = _simulate(long_request(9,75,depth=4,attempt_close=True))
    assert actual_health(before) == pytest.approx((-50,7.5,57.5))
    assert _fills(before) == []
    assert _fills(after) == [(300,0,7,-4,'76')]
    assert _order_state(after,300)[:3] == (4,0,'Terminal')
    terminal, = after.financial_audit_page('account.terminal_positions',0)['rows']
    assert (terminal['lots'],terminal['realized_native_count']) == (6,-96)
    fee, = after.financial_audit_page('account.fees',0)['rows']
    assert (fee['currency'],fee['count']) == (1,2)
    assert actual_health(after) == pytest.approx((-48,4.5,52.5))


def test_missing_depth_cannot_erase_the_deficit_or_open_position():
    result = _simulate(long_request(9,75,attempt_close=True))
    assert _fills(result) == []
    assert _order_state(result,300)[:3] == (0,0,'Terminal')
    assert result.financial_audit_page('account.fees',0)['rows'] == []
    terminal, = result.financial_audit_page('account.terminal_positions',0)['rows']
    assert terminal['lots'] == 10
    assert actual_health(result) == pytest.approx((-50,7.5,57.5))


def test_unfunded_actual_close_preserves_cash_position_and_fees():
    result = _simulate(long_request(9, 75, depth=10, attempt_close=True))
    assert _fills(result) == []
    assert _order_state(result, 300)[:3] == (0, 0, 'Terminal')
    assert 'INSUFFICIENT_NATIVE_CURRENCY' in result.native.order_execution.report_reasons
    assert result.financial_audit_page('account.fees', 0)['rows'] == []
    terminal, = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert (terminal['available'], terminal['reserved']) == (200, 0)
    position, = result.financial_audit_page('account.terminal_positions', 0)['rows']
    assert position['lots'] == 10
    assert actual_health(result) == pytest.approx((-50, 7.5, 57.5))


@pytest.mark.parametrize('horizon', (6, 9), ids=('before-arrival', 'after-partial-before-receipt'))
def test_partial_maintenance_preserves_fill_and_pending_receipt_after_cold_restore(horizon):
    root = long_request(horizon, 75, depth=4, attempt_close=True)
    final_request = long_request(12, 75, depth=4, attempt_close=True)
    schema = 'oma.risk-actions.maintenance.v1'
    with NativeFinancialStreamSessionV2(root) as session:
        _advance(session)
        checkpoint = session.checkpoint(caller_schema=schema, caller_state=b'partial')
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema,
    )
    with restored:
        assert caller == b'partial'
        restored.append(final_request, expected_generation=0)
        _advance(restored)
        replay = restored.result(finalize=True)
        inherited = restored.continuation_work()['inherited_nonzero_fills']
        suffix = restored.continuation_work()['physical_suffix'].original_nonzero_fills
        assert (inherited, suffix) == ((0, 1) if horizon == 6 else (1, 0))
    fresh = _simulate(final_request)
    assert _fills(replay) == _fills(fresh) == [(300, 0, 7, -4, '76')]
    for page in ('account.terminal_balances', 'account.terminal_positions', 'account.fees'):
        assert replay.financial_audit_page(page, 0)['rows'] == fresh.financial_audit_page(page, 0)['rows']
    assert actual_health(replay) == pytest.approx(actual_health(fresh))
