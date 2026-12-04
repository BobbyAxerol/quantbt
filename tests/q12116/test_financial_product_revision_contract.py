"""Cold descriptor/admission controls; no native or financial account execution."""
from dataclasses import asdict, replace
from types import SimpleNamespace
import sys

import pytest

from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.contracts._shared import ContractError
from quantbt.core import financial_product_revision as products
from quantbt.core import order_financial_revision as orders
from quantbt.core.financial_replay import (
    FinancialReplayRequest, FinancialCurrency, FinancialInstrument, FinancialPrice,
    FinancialOperation, native_financial_module, run_financial_replay)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionProfile, OrderExecutionInstrument, OrderExecutionBundle
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile


def request(*, product=True, correction=True, order=False, recorded=False):
    original = FinancialOperation(1, 1, 'position_fill', (0, 0, 2), 1, 1, price='100', definition_revision=1)
    revised = replace(original, available_at=2, revision=1, price='90', payload=(0, 0, 1))
    correction_op = FinancialOperation(2, 2, 'correction', (1,), 2, 2, revision=1,
                                       definition_revision=1, replacement=revised)
    bundle = None
    if order or recorded:
        bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=16,
            maximum_reports_per_order=32, maximum_commands_per_callback=8, submit_latency_ns=0,
            cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=5),
            instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind='position',
                instrument=0, price_quantum='1', quantity_quantum='1', minimum_lots=1,
                maximum_lots=100, minimum_quote_notional_count=0),))
    if recorded:
        report = OrderExecutionRecordedReport(event_id=100, source_id=200, source_sequence=0,
            economic_at=1, available_at=2, received_at=3, order_id=7, report_id=2,
            order_revision_id=1, mode='incremental', quantity_lots=1, report_revision=1,
            fill_id=1, price_ticks=90, previous_report_id=1,
            operation=replace(correction_op, economic_at=1))
        bundle = replace(bundle, recorded_reports=(report,))
    definitions = None if not product else ProductBundle(events=(ProductEvent(10, 'definition', (), 0, 0, 10, 0,
        profile=ProductProfile(0, 'linear_future', 0, 0, 99, 100, 100, 100, 100)),))
    price = FinancialPrice(1., 0, 0, maximum_age_ns=1000)
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency('1'),),
        operations=() if recorded else ((original, correction_op) if correction else (original,)),
        as_of=20, reporting_currency=0, fx=(price,), instruments=(FinancialInstrument(0, '1'),),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        marks=(replace(price, value=100.),), product_bundle=definitions, order_bundle=bundle,
        profile_revision=1)


@pytest.mark.parametrize('feature', [products, orders])
def test_exact_versioned_descriptor_is_accepted_without_an_account(feature):
    name = 'financial_product_fill_revision_descriptor_v1' if feature is products else 'order_financial_correction_authority_descriptor_v1'
    feature.validate_native_descriptor(SimpleNamespace(**{name: feature.expected_descriptor}))


@pytest.mark.parametrize('feature', [products, orders])
@pytest.mark.parametrize('mutation', ['missing', 'extra', 'schema', 'version-bool', 'true-int', 'false-int', 'scope'])
def test_missing_wrong_or_truthy_descriptor_does_not_grant_financial_authority(feature, mutation):
    value = feature.expected_descriptor()
    true_key = next(k for k, v in value.items() if v is True)
    false_key = next(k for k, v in value.items() if v is False)
    if mutation == 'missing': value.pop(true_key)
    elif mutation == 'extra': value['unknown'] = True
    elif mutation == 'schema': value['schema'] = 'other'
    elif mutation == 'version-bool': value['schema_version'] = True
    elif mutation == 'true-int': value[true_key] = 1
    elif mutation == 'false-int': value[false_key] = 0
    else: value[false_key] = True
    name = 'financial_product_fill_revision_descriptor_v1' if feature is products else 'order_financial_correction_authority_descriptor_v1'
    with pytest.raises(RuntimeError):
        feature.validate_native_descriptor(SimpleNamespace(**{name: lambda: value}))


@pytest.mark.parametrize('feature', [products, orders])
def test_absent_native_descriptor_is_explicit(feature):
    with pytest.raises(RuntimeError):
        feature.validate_native_descriptor(SimpleNamespace())


def test_independent_plain_or_uncorrected_requests_do_not_require_new_profiles():
    assert products.required_capabilities(request(product=False)) == ()
    assert products.required_capabilities(request(correction=False)) == ()
    assert orders.required_capabilities(request(order=False)) == ()
    assert orders.required_capabilities(request(order=True, correction=False)) == ()


def test_raw_product_recorded_product_and_order_raw_combinations_require_exact_caps():
    assert products.required_capabilities(request()) == (products.CAPABILITY,)
    assert products.required_capabilities(request(recorded=True)) == (products.CAPABILITY,)
    assert orders.required_capabilities(request(order=True)) == (orders.CAPABILITY,)
    assert orders.required_capabilities(request(recorded=True)) == ()
    typed = FinancialExecutionRequestV1(financial=request(order=True))
    assert {products.CAPABILITY, orders.CAPABILITY} <= set(typed.handshake.required_capabilities)


def test_envelope_cannot_erase_product_or_raw_order_authority_requirements():
    typed = FinancialExecutionRequestV1(financial=request(order=True))
    for missing in (products.CAPABILITY, orders.CAPABILITY):
        handshake = replace(typed.handshake, required_capabilities=tuple(
            c for c in typed.handshake.required_capabilities if c != missing))
        with pytest.raises(ContractError, match='MISSING_REQUIRED_CAPABILITY'):
            FinancialExecutionRequestV1(financial=typed.financial, handshake=handshake)


@pytest.mark.parametrize('product,order', [(True, False), (False, True), (True, True)])
def test_old_native_refuses_before_any_financial_delegate(monkeypatch, product, order):
    calls = []
    fake = SimpleNamespace(q121_boundary_descriptor=lambda: asdict(BoundaryHandshakeV1()),
        run_financial_account_v1=lambda *a: calls.append(a), FINANCIAL_PRODUCT_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    with pytest.raises(ContractError, match='MISSING_NATIVE_CAPABILITY'):
        run_financial_replay(request(product=product, order=order))
    assert calls == []


def test_product_capability_without_its_scope_descriptor_cannot_execute(monkeypatch):
    calls = []
    fake = SimpleNamespace(q121_boundary_descriptor=lambda: asdict(BoundaryHandshakeV1(
        required_capabilities=(products.CAPABILITY,))),
        run_financial_account_v1=lambda *a: calls.append(a), FINANCIAL_PRODUCT_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    with pytest.raises(RuntimeError, match='descriptor'):
        run_financial_replay(request())
    assert calls == []


def test_valid_product_descriptor_query_has_no_financial_side_effect(monkeypatch):
    calls = []
    fake = SimpleNamespace(q121_boundary_descriptor=lambda: asdict(BoundaryHandshakeV1(
        required_capabilities=(products.CAPABILITY,))),
        financial_product_fill_revision_descriptor_v1=products.expected_descriptor,
        run_financial_account_v1=lambda *a: calls.append(a), FINANCIAL_PRODUCT_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    assert native_financial_module(request()) is fake
    assert calls == []


@pytest.mark.parametrize('product', [False, True])
def test_legacy_uncorrected_profile_does_not_probe_new_descriptors(monkeypatch, product):
    def forbidden():
        pytest.fail('new profile was not requested')
    fake = SimpleNamespace(run_financial_account_v1=forbidden, FINANCIAL_PRODUCT_SCHEMA_VERSION=1,
        financial_product_fill_revision_descriptor_v1=forbidden,
        order_financial_correction_authority_descriptor_v1=forbidden)
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    assert native_financial_module(request(product=product, correction=False)) is fake
