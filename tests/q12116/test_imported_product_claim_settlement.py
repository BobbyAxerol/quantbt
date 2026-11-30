"""Complete native expiry claims carried from a real prior physical owner."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeUnavailable
from quantbt.core.product_lifecycle import ProductBundle

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows
from .test_product_claim_correction_batch import claims
from .test_product_claim_correction_fx import assert_foreign_outcomes, foreign_claim_batch


FX_CLOCKS = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))


def delayed_claims(horizon, *, cross=False, hedged=False):
    original, plan = foreign_claim_batch(56, cross=cross, hedged=hedged, conversion_delay=20)
    data = original.financial
    first, second = data.product_bundle.events[-2:]
    assert (first.event_id, second.event_id) == (2052, 2053)
    products = (*data.product_bundle.events[:-2],
        replace(first, economic_at=35, available_at=35, received_at=41),
        replace(second, payload=(2003, 4), economic_at=36, available_at=36, received_at=42),
        replace(second, event_id=2054, source_id=2054, payload=(2003, 2), economic_at=44, available_at=44, received_at=50))
    return replace(original, financial=replace(data, as_of=horizon,
        operations=tuple(row for row in data.operations if row.available_at <= horizon),
        carry_bundle=replace(data.carry_bundle, events=tuple(row for row in data.carry_bundle.events
                                                            if row.available_at <= horizon)),
        product_bundle=replace(data.product_bundle, events=tuple(row for row in products
                                                                 if row.available_at <= horizon)),
        order_bundle=replace(data.order_bundle, recorded_reports=tuple(row for row in data.order_bundle.recorded_reports
                                                                       if row.available_at <= horizon)))), plan


def successor(prior, complete, *, opening, horizon):
    data = complete.financial
    positions = tuple((r['account'], r['instrument'], r['lots'], r['average_entry'], r['realized_native_count'])
                      for r in _rows(prior, 'account.terminal_positions'))
    names = ('available', 'reserved', 'locked', 'principal', 'interest', 'receivable', 'payable')
    balances = tuple((row['account'], row['currency'], tuple(row[name] for name in names))
                     for row in _rows(prior, 'account.terminal_balances'))
    fx = data.fx[0], FinancialPrice(3., 13, 13, revision=3, maximum_age_ns=100)
    bundle = data.order_bundle
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=opening, fx=fx))
    payments = tuple(row for row in data.product_bundle.events if opening < row.available_at <= horizon)
    current = replace(data, as_of=horizon, fx=fx, audit_plan=replace(data.audit_plan, opening_at=opening),
        opening_positions=positions, opening_balances=balances,
        operations=tuple(row for row in data.operations if opening < row.available_at <= horizon),
        carry_bundle=CarryBundle(tuple(row for row in data.carry_bundle.events if opening < row.available_at <= horizon)),
        product_bundle=ProductBundle(payments) if payments else None,
        order_bundle=replace(bundle, started_at=opening, initial_risk=risk, scheduled_commands=(), recorded_reports=()))
    request = FinancialExecutionRequestV1(financial=current)
    return replace(request, handshake=replace(request.handshake, required_capabilities=tuple(sorted({
        *request.handshake.required_capabilities, *complete.handshake.required_capabilities,
    }))))


def predecessor(cross, hedged=False):
    source, plan = delayed_claims(32, cross=cross, hedged=hedged)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    beta = (-10, -6, 1) if hedged else (10, 6, 1)
    assert claims(prior) == {2002: (0, -2, 1), 2003: beta}
    assert [row['completion']['status'] for row in _actions(prior).values()] == ['open', 'open']
    return prior, plan


def config(prior, plan):
    return dict(execution_source='recorded_reports', outcome_plan=plan,
                imported_action_prefix=prior.action_prefix_for_import())


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('hedged', (False, True), ids=('same-side', 'opposite-side'))
def test_imported_pending_claims_restore_and_settle_once(cross, hedged):
    prior, plan = predecessor(cross, hedged)
    complete, _ = delayed_claims(56, cross=cross, hedged=hedged)
    root, partial, terminal = (successor(prior, complete, opening=32, horizon=at) for at in (32, 38, 56))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        initial = owner.result()
        assert claims(initial) == claims(prior)
        assert _balances(initial) == _balances(prior)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(partial, expected_generation=0)
        assert _advance(owner) == []
        result = owner.result()
        assert claims(result) == {2002: (0, 0, 1), 2003: (-10, -2, 1) if hedged else (10, 2, 1)}
        assert _balances(result)[0, 1] == (124, 0, 0, 0)
        assert _balances(result)[1, 1] == ((94, 0, 0, 2) if hedged else (106, 0, 2, 0))
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        owner.append(partial, expected_generation=0)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == packet
    with _restore(root, packet, options) as owner:
        owner.append(terminal, financial_clocks=FX_CLOCKS, expected_generation=1)
        received = _advance(owner)
        assert all(at in received for at in (41, 42, 50, 53, 55))
        work = owner.continuation_work()
        assert (work['inherited_nonzero_fills'], work['physical_suffix'].original_nonzero_fills) == (0, 2)
        result = owner.result(finalize=True).with_action_fx_basis((root, partial, terminal))
    assert claims(result) == {2002: (0, 0, 1), 2003: (-10 if hedged else 10, 0, 1)}
    payments = [row for row in _rows(result, 'account.operations')
                if row['kind'] in ('SettleReceivable', 'SettlePayable')]
    beta_kind = 'SettlePayable' if hedged else 'SettleReceivable'
    assert [(r['correlation_id'], r['account'], r['currency'], r['kind'], r['count']) for r in payments] == [
        (2052, 0, 1, 'SettlePayable', 2), (2053, 1, 1, beta_kind, 4), (2054, 1, 1, beta_kind, 2)]
    assert_foreign_outcomes(result, horizon=56, conversion_delay=20, hedged=hedged)
    direct = _run(complete, plan).with_action_fx_basis(complete)
    assert _metrics(result) == _metrics(direct)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_second_detached_owner_carries_only_the_unpaid_remainder(cross):
    prior, plan = predecessor(cross)
    complete, _ = delayed_claims(56, cross=cross)
    waiting, middle = (successor(prior, complete, opening=32, horizon=at) for at in (41, 42))
    with NativeFinancialStreamSessionV2(waiting, **config(prior, plan)) as owner:
        assert _advance(owner) == [41]
        before = owner.result(finalize=True).with_action_fx_basis((waiting,))
        with pytest.raises(OutcomeUnavailable, match='unrestored client receipt authority'):
            before.action_prefix_for_import()
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        assert _advance(owner) == [41, 42]
        current = owner.result(finalize=True).with_action_fx_basis((middle,))
        assert _metrics(current)['closed_count'] == 0
        pending, = current.action_prefix_for_import().product_claims()
        assert pending == (2003, 1, 0, 1, 2, 10, 16, 1)
    last = successor(current, complete, opening=42, horizon=56)
    with NativeFinancialStreamSessionV2(last, **config(current, plan)) as owner:
        assert _advance(owner)[-3:] == [50, 53, 55]
        result = owner.result(finalize=True).with_action_fx_basis((last,))
    assert claims(result) == {2003: (10, 0, 1)}
    assert_foreign_outcomes(result, horizon=56, conversion_delay=20)
    assert len(result.closed_outcomes()['closed_action']['source']['history']['segments']) == 3


@pytest.mark.parametrize('payment', (0, 2), ids=('single-payable', 'aggregate-receivable'))
def test_imported_overpayment_refuses_root_and_append_before_mutation(payment):
    prior, plan = predecessor(True)
    complete, _ = delayed_claims(56, cross=True)
    root, terminal = (successor(prior, complete, opening=32, horizon=at) for at in (32, 56))
    product = terminal.financial.product_bundle
    events = list(product.events)
    claim, count = events[payment].payload
    events[payment] = replace(events[payment], payload=(claim, count + 1))
    invalid = replace(terminal, financial=replace(terminal.financial, product_bundle=replace(product,
        events=tuple(events))))
    options = config(prior, plan)
    with pytest.raises(ValueError, match='imported product settlement overpayment'):
        NativeFinancialStreamSessionV2(invalid, **options)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='imported product settlement overpayment'):
            owner.append(invalid, financial_clocks=FX_CLOCKS, expected_generation=0)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == packet
        assert claims(owner.result()) == claims(prior)


def test_forged_opening_settlement_bucket_cannot_replace_sealed_claims():
    prior, plan = predecessor(False)
    complete, _ = delayed_claims(56)
    root = successor(prior, complete, opening=32, horizon=32)
    data = root.financial
    rows = tuple((account, currency, (*counts[:5], counts[5] - 1, counts[6]))
                 if (account, currency) == (1, 1) else (account, currency, counts)
                 for account, currency, counts in data.opening_balances)
    wrong = replace(root, financial=replace(data, opening_balances=rows))
    with pytest.raises(ValueError, match='seven-bucket opening continuity mismatch'):
        NativeFinancialStreamSessionV2(wrong, **config(prior, plan))
