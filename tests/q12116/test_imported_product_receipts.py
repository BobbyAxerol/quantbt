"""Detached V6 delays client knowledge for already-booked product payments."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_imported_product_claim_settlement import config
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows
from .test_product_claim_correction_batch import claim_batch


DEBT_CLOCKS = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (61, 62))


def delayed_receipts(horizon, *, cross=False, fee=False):
    template, plan = claim_batch(horizon, cross=cross)
    data = template.financial
    products = tuple(replace(event, received_at=40, fees=((0, 1, 990),) if fee else ())
                     if event.event_id == 2052 else replace(event, received_at=43)
                     if event.event_id == 2053 else event for event in data.product_bundle.events)
    return replace(template, financial=replace(data, product_bundle=replace(data.product_bundle, events=products),
        currencies=(replace(data.currencies[0], principal_limit=10),))), plan


def previous_receipts(*, cross=False, fee=False, horizon=32):
    request, plan = delayed_receipts(horizon, cross=cross, fee=fee)
    result = _first_owner(request, plan).with_action_fx_basis((request,))
    return request, result, plan


def receipt_successor(prior, request, *, opening, horizon, debt=False):
    data = request.financial
    positions = tuple((r['account'], r['instrument'], r['lots'], r['average_entry'], r['realized_native_count'])
                      for r in _rows(prior, 'account.terminal_positions'))
    names = ('available', 'reserved', 'locked', 'principal', 'interest', 'receivable', 'payable')
    balances = tuple((r['account'], r['currency'], tuple(r[key] for key in names))
                     for r in _rows(prior, 'account.terminal_balances'))
    bundle = data.order_bundle
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=opening))
    finance = (FinancialOperation(61, 61, 'borrow', (0, 0, 1), 36, 36),
               FinancialOperation(62, 62, 'repay', (0, 0, 1), 37, 37)) if debt else ()
    current = replace(data, as_of=horizon, audit_plan=replace(data.audit_plan, opening_at=opening),
        opening_positions=positions, opening_balances=balances,
        operations=tuple(op for op in finance if opening < op.available_at <= horizon),
        product_bundle=None, carry_bundle=CarryBundle(()),
        order_bundle=replace(bundle, started_at=opening, initial_risk=risk, scheduled_commands=(), recorded_reports=(),
                             profile=replace(bundle.profile, feedback_latency_ns=0)))
    typed = FinancialExecutionRequestV1(financial=current)
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=tuple(sorted({
        *typed.handshake.required_capabilities, *request.handshake.required_capabilities,
    }))))


def received_balances(owner):
    rows = []
    while (view := owner.advance_orders()) is not None:
        rows.append((int(view.received_at), view.known_balance_count(0, 0, 0), view.known_balance_count(1, 0, 0)))
        owner.submit_orders(())
    return rows


def assert_receipt_outcome(result, horizon, *, fee=False):
    a = 24 - int(fee)
    assert _balances(result) == {(0, 0): (124 - int(fee), 0, 0, 0), (1, 0): (108, 0, 0, 0)}
    actions = tuple(_actions(result).values())
    assert [item['completion']['terminal_at_ns'] for item in actions] == [
        40 if horizon >= 40 else None, 43 if horizon >= 43 else None]
    expected = ([2, a + 8, 4 + int(fee), 4, 1.] if horizon >= 43 else
                [1, a, 4 + int(fee), 2, 1.] if horizon >= 40 else [0, 0, 0, 0, None])
    metrics = _metrics(result)
    assert [metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == expected


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('horizon', (39, 40, 43))
def test_detached_product_receipts_preserve_actual_completion(cross, horizon):
    request, prior, plan = previous_receipts(cross=cross)
    current = receipt_successor(prior, request, opening=32, horizon=horizon)
    with NativeFinancialStreamSessionV2(current, **config(prior, plan)) as owner:
        expected = [] if horizon == 39 else [(40, 124, 102)] if horizon == 40 else [(40, 124, 102), (43, 124, 108)]
        assert received_balances(owner) == expected
        result = owner.result(finalize=True).with_action_fx_basis((current,))
    assert _rows(result, 'account.operations') == []
    assert_receipt_outcome(result, horizon)
    uninterrupted, _ = delayed_receipts(horizon, cross=cross)
    assert _metrics(_run(uninterrupted, plan).with_action_fx_basis(uninterrupted)) == _metrics(result)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_opening_actor_balances_and_fee_receipt_survive_two_restores(cross):
    request, prior, plan = previous_receipts(cross=cross, fee=True)
    root, early, last = (receipt_successor(prior, request, opening=32, horizon=at, debt=True) for at in (32, 40, 44))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(early, financial_clocks=DEBT_CLOCKS, expected_generation=0)
        assert received_balances(owner) == [(36, 127, 102), (37, 126, 102), (40, 123, 102)]
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(last, expected_generation=1)
        assert received_balances(owner) == [(43, 123, 108)]
        result = owner.result(finalize=True).with_action_fx_basis((root, early, last))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
    assert [r['kind'] for r in _rows(result, 'account.operations')] == ['Borrow', 'Repay']
    assert_receipt_outcome(result, 44, fee=True)


def test_an_inherited_receipt_can_be_forwarded_before_delivery():
    request, prior, plan = previous_receipts(cross=True)
    early = receipt_successor(prior, request, opening=32, horizon=40)
    with NativeFinancialStreamSessionV2(early, **config(prior, plan)) as owner:
        assert received_balances(owner) == [(40, 124, 102)]
        second = owner.result(finalize=True).with_action_fx_basis((early,))
        assert_receipt_outcome(second, 40)
    prefix = second.action_prefix_for_import()
    pending, = prefix.product_receipts()
    assert pending.received_at == 43 and pending.account == 1
    last = receipt_successor(second, request, opening=40, horizon=44)
    with NativeFinancialStreamSessionV2(last, **config(second, plan)) as owner:
        assert received_balances(owner) == [(43, 124, 108)]
        result = owner.result(finalize=True).with_action_fx_basis((last,))
    assert_receipt_outcome(result, 44)
    assert len(result.closed_outcomes()['closed_action']['source']['history']['segments']) == 3
    assert _rows(result, 'account.operations') == []


def test_pending_terminal_order_feedback_can_share_product_receipt_handoff():
    request, prior, plan = previous_receipts(horizon=30)
    options = config(prior, plan)
    prefix = options['imported_action_prefix']
    assert any(row[-1] == 31 for row in prefix.terminal_order_receipts().pending)
    assert [row.received_at for row in prefix.product_receipts()] == [40, 43]
    current = receipt_successor(prior, request, opening=30, horizon=44)
    with NativeFinancialStreamSessionV2(current, **options) as owner:
        views = received_balances(owner)
        assert [row[0] for row in views][-2:] == [40, 43]
        result = owner.result(finalize=True).with_action_fx_basis((current,))
    assert result.native.order_execution.original_fill_count == 0
    assert _rows(result, 'account.operations') == []
    assert_receipt_outcome(result, 44)


@pytest.mark.parametrize('change', ('clock', 'effects'))
def test_pending_receipt_requires_original_dispatch_and_accounting(change):
    _, prior, _ = previous_receipts()
    prefix = prior.action_prefix_for_import()
    (identity, original), = prefix.receipts.rows
    first, last = original.product_payments
    if change == 'clock':
        first = replace(first, received_at=first.received_at + 1)
        reason = 'receive clock differs from its sealed original dispatch'
    else:
        (currency, deltas), = first.effects
        first = replace(first, effects=((currency, (deltas[0] - 1, *deltas[1:])),))
        reason = 'does not match its sealed original payment'
    receipts = ImportedActionReceiptsV1(rows=((identity, replace(original, product_payments=(first, last))),))
    with pytest.raises(ValueError, match=reason):
        replace(prefix, receipts=receipts)
