"""Verify raw modeled claim revisions against physical books and received state."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from quantbt.core.financial_direct_corrections import CAPABILITY
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_replay import FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile
from .test_imported_action_transfer_fx_fees import _currency_scope
from .test_imported_cash_receipt_fx import _views as foreign_views
from .test_imported_product_claim_settlement import config
from .test_imported_working_order_handoff import working_successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _inputs, _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _claim, _rows


def claim_request(horizon, cross, *, overpaid, payment_received=30, authorize=True):
    request, plan = _inputs(horizon, cross=cross, with_fees=True)
    original = request.financial
    entry = original.operations[0]
    replacement = replace(entry, revision=1, available_at=22, price='108')
    revision = FinancialOperation(33, entry.source_event_id, 'correction', (entry.operation_id,),
                                  22, 22, definition_revision=1, revision=1,
                                  causation_id=2050 if authorize else None, replacement=replacement)

    def product(identity, kind, payload, at, **kwargs):
        return ProductEvent(identity, kind, payload, at, at, identity, 0, **kwargs)

    products = (product(2001, 'definition', (), 0, profile=ProductProfile(0, 'linear_future', 0, 0, 15, 16, 16, 16, 16)),
                product(2002, 'fixing', (0, 16, 16, 1), 16, value='116'),
                product(2003, 'expiry', (0, 0, 2002, 1), 16, received_at=18),
                product(2004, 'payment', (2003, 16 if overpaid else 5), 19, received_at=21))
    if authorize:
        products += (product(2050, 'authorize_fill_restatement_v3', (33,), 22),)
    products += (product(2051, 'payment', (2003, 8 if overpaid else 3), 25, received_at=payment_received),)
    carry = (CarryEvent(1001, 'funding_entitlement', (0, 0, 1), 3, 3, 1001, 0, reference='100'),
             CarryEvent(1002, 'funding_payment', (1001,), 7, 7, 1002, 0, received_at=13, rate='0.02', causes=(1001,)))
    orders = original.order_bundle
    data = replace(original, operations=(*original.operations, *((revision,) if horizon >= 22 else ())),
                   product_bundle=ProductBundle(tuple(row for row in products if row.available_at <= horizon)),
                   order_bundle=replace(orders,
                       scheduled_commands=tuple(row for row in orders.scheduled_commands if row.command.order_id == 20),
                       recorded_reports=tuple(row for row in orders.recorded_reports if row.order_id == 20
                                              and row.available_at <= horizon)),
                   carry_bundle=replace(original.carry_bundle, events=tuple(row for row in carry if row.available_at <= horizon)))
    typed = FinancialExecutionRequestV1(financial=data)
    capabilities = tuple(sorted({*typed.handshake.required_capabilities, *request.handshake.required_capabilities}))
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=capabilities)), plan


def claim_successor(prior, request, cut):
    root = working_successor(prior, request, cut)
    data = root.financial
    original = request.financial
    payments = tuple(row for row in original.product_bundle.events if row.available_at > cut)
    carries = tuple(row for row in original.carry_bundle.events if row.available_at > cut)
    operations = tuple(row for row in original.operations if row.available_at > cut)
    capabilities = tuple(sorted({*root.handshake.required_capabilities, CAPABILITY}))
    return replace(root, handshake=replace(root.handshake, required_capabilities=capabilities),
        financial=replace(data, operations=operations, product_bundle=ProductBundle(payments) if payments else None,
                          carry_bundle=replace(data.carry_bundle, events=carries)))


def client_books(owner, *, after=0):
    rows = {}
    while (view := owner.advance_orders()) is not None:
        at = int(view.received_at)
        if at > after:
            rows[at] = tuple(view.known_balance_count(account, 0, bucket)
                             for account in (0, 1) for bucket in (0, 5, 6))
        owner.submit_orders(())
    return rows


def continuous(request, plan, *, overpaid, payment_received=30):
    with NativeFinancialStreamSessionV2(request, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = client_books(owner)
        result = owner.result(finalize=True).with_action_fx_basis((request,))
    assert views[21][:3] == ((114, 0, 0) if overpaid else (103, 11, 0))
    at_correction = ((114, 0, 8) if overpaid else (103, 3, 0)) if payment_received > 28 else (106, 0, 0)
    assert views[28][:3] == at_correction
    assert views[max(28, payment_received)][:3] == (106, 0, 0)
    assert _claim(result) == (8, 0, 1)
    assert _balances(result) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')) == (
        2, -2, 3, 2, .5)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [max(28, payment_received), 31]
    return views, result


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('overpaid', (False, True), ids=('receivable', 'payable'))
@pytest.mark.parametrize('cut', (21, 23), ids=('before-correction', 'before-correction-receipt'))
def test_direct_claim_correction_keeps_its_signed_payment_and_receipt(cross, overpaid, cut):
    whole, plan = claim_request(35, cross, overpaid=overpaid)
    views, expected = continuous(whole, plan, overpaid=overpaid)
    first, _ = claim_request(cut, cross, overpaid=overpaid)
    prior = _first_owner(first, plan).with_action_fx_basis((first,))
    options = config(prior, plan)
    assert _claim(prior) == ((16, 0 if overpaid else 11, 0) if cut == 21 else (8, -8 if overpaid else 3, 1))
    prefix = options['imported_action_prefix']
    if cut == 21:
        assert prefix.correction_history() is not None
    else:
        receipt, = prefix.cash_receipts()
        assert (receipt.kind, receipt.operations[0], receipt.received_at, len(receipt.operations)) == (
            'position_claim_correction', 33, 28, 2)
    root = claim_successor(prior, first, cut)
    middle = claim_successor(prior, claim_request(26, cross, overpaid=overpaid)[0], cut)
    tail = claim_successor(prior, whole, cut)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert client_books(owner) == {}
        assert _claim(owner.result()) == _claim(prior)
        clocks = (FinancialInputClockV2(operation_id=33, source_id=33, source_sequence=0),) if cut == 21 else ()
        owner.append(middle, expected_generation=0, financial_clocks=clocks)
        assert client_books(owner, after=cut) == {at: row for at, row in views.items() if cut < at <= 26}
        assert _claim(owner.result()) == (8, 0, 1)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        interim = owner.result(finalize=True).with_action_fx_basis((root, middle))
    assert _metrics(interim)['closed_count'] == 0
    assert sorted(row.received_at for row in interim.action_prefix_for_import().cash_receipts()) == [28]
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1)
        assert client_books(owner, after=26) == {at: row for at, row in views.items() if at > 26}
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert _claim(result) == (8, 0, 1)
    journal = [row for row in _rows(result, 'account.operations') if row['parent_row'] is None]
    assert [row['count'] for row in journal if row['kind'] == ('SettlePayable' if overpaid else 'SettleReceivable')] == [
        8 if overpaid else 3]
    assert not any(row['kind'] in ('PositionFill', 'PositionSettlement') for row in journal)
    assert sum(row['kind'] == 'ModeledSettlementRevisionV3' for row in journal) == int(cut == 21)


def test_payment_receipt_before_correction_keeps_the_same_client_book_after_two_cuts():
    whole, plan = claim_request(35, True, overpaid=True, payment_received=27)
    views, expected = continuous(whole, plan, overpaid=True, payment_received=27)
    assert views[27][:3] == (106, 0, -8)
    first, _ = claim_request(23, True, overpaid=True, payment_received=27)
    prior = _first_owner(first, plan).with_action_fx_basis((first,))
    middle = claim_successor(prior, claim_request(26, True, overpaid=True, payment_received=27)[0], 23)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        client_books(owner)
        interim = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert _claim(interim) == (8, 0, 1)
    pending = interim.action_prefix_for_import()
    assert [row.received_at for row in pending.product_receipts()] == [27]
    assert [row.received_at for row in pending.cash_receipts()] == [28]
    tail = claim_successor(interim, whole, 26)
    with NativeFinancialStreamSessionV2(tail, **config(interim, plan)) as owner:
        assert client_books(owner, after=26) == {at: row for at, row in views.items() if at > 26}
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert _rows(result, 'account.operations') == []


def test_direct_claim_correction_requires_its_native_authorization():
    first, plan = claim_request(21, False, overpaid=True)
    original = _first_owner(first, plan)
    rejected, _ = claim_request(23, False, overpaid=True, authorize=False)
    with pytest.raises(ValueError, match='UnsupportedCorrection') as failure:
        _first_owner(rejected, plan)
    partial = failure.value.quantbt_financial_partial
    assert partial.balance_counts.tolist() == original.native.balance_counts.tolist()
    assert partial.position_lots.tolist() == original.native.position_lots.tolist()
    assert partial.posting_counts.tolist() == original.native.posting_counts.tolist()
    assert partial.product_trace_metadata.tolist() == original.native.product_trace_metadata.tolist()


def test_sealed_claim_correction_rejects_a_missing_native_revision_root():
    request, plan = claim_request(23, False, overpaid=True)
    result = _first_owner(request, plan).with_action_fx_basis((request,))
    prefix = result.action_prefix_for_import()
    (identity, receipts), = prefix.receipts.rows
    receipt, = receipts.cash_payments
    forged = ImportedActionReceiptsV1(rows=((identity, replace(receipts, cash_payments=(
        replace(receipt, operations=(33,)),))),))
    with pytest.raises(ValueError, match='sealed original postings'):
        replace(prefix, receipts=forged)


def foreign_claim_request(horizon, cross):
    request, plan = claim_request(horizon, cross, overpaid=True)
    data = request.financial
    quote = CarryEvent(1003, 'fx', (1, 100), 14, 14, 1003, 0, reference='3', revision=2)
    requests = (*data.carry_bundle.events, *((quote,) if quote.available_at <= horizon else ()))
    request = _currency_scope(request, 0, FinancialPrice(2., 0, 0, revision=1, maximum_age_ns=100),
                              ((100, 0), (100, 0)), requests)
    data = request.financial
    products = data.product_bundle
    events = tuple(replace(row, profile=replace(row.profile, quote_currency=1, settlement_currency=1))
                   if row.kind == 'definition' else row for row in products.events)
    conversions = tuple(FinancialOperation(identity, identity, 'spot_fill', (account, 1, 0, -amount),
                                26, 26, price='3', definition_revision=1)
                        for identity, account, amount in ((50, 0, 106), (51, 1, 95)))
    operations = (*data.operations, *(op for op in conversions if op.available_at <= horizon))
    instrument, = data.instruments
    return replace(request, financial=replace(data, instruments=(replace(instrument, settlement=1),),
        operations=operations, product_bundle=replace(products, events=events))), plan


def foreign_successor(prior, request, cut):
    root = claim_successor(prior, request, cut)
    data = root.financial
    fx = data.fx[0], FinancialPrice(3., 14, 14, revision=2, maximum_age_ns=100)
    orders = data.order_bundle
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, fx=fx))
    return replace(root, financial=replace(data, fx=fx, order_bundle=replace(orders, initial_risk=risk)))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_foreign_raw_expiry_correction_preserves_funding_fixing_and_conversion(cross):
    whole, plan = foreign_claim_request(35, cross)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = foreign_views(owner)
        expected = owner.result(finalize=True).with_action_fx_basis((whole,))
    first, _ = foreign_claim_request(23, cross)
    prior = _first_owner(first, plan).with_action_fx_basis((first,))
    assert _claim(prior) == (8, -8, 1)
    options = config(prior, plan)
    receipt, = options['imported_action_prefix'].cash_receipts()
    assert receipt.effects == ((0, 1, (0, 0, 0, 0, 0, 0, 8)),)
    root, tail = (foreign_successor(prior, request, 23) for request in (first, whole))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(tail, financial_clocks=clocks, expected_generation=0)
        assert foreign_views(owner) == [row for row in views if row[0] > 23]
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _balances(result) == _balances(expected) == {
        (0, 0): (418, 0, 0, 0), (0, 1): (0, 0, 0, 0), (1, 0): (382, 0, 0, 0), (1, 1): (0, 0, 0, 0),
    }
    assert _metrics(result) == _metrics(expected)
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')) == (
        2, 200, 3, 4, 1.)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [32, 32]
