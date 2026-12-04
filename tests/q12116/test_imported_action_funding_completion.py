"""Keep native funding completion across sealed physical owners and restore."""
from dataclasses import replace
import pickle

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_action_fx import FX_PREFIX_KEY
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1, RECEIPT_HISTORY_KEY

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_funding_completion import _funding_request, _scoped
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _run
from .test_physical_imported_root_restore import _restore


def _owners(cross, *, rate='0.004', payment_fee=0):
    template, plan = _funding_request(35, cross=cross, rate=rate)
    data = template.financial
    bundle = data.order_bundle
    alpha, beta = bundle.scheduled_commands
    alpha_report, beta_report = bundle.recorded_reports
    first = replace(data, order_bundle=replace(bundle, scheduled_commands=(alpha,),
                                               recorded_reports=(alpha_report,)))
    if payment_fee:
        entitlement, payment = first.carry_bundle.events
        first = replace(first, carry_bundle=replace(first.carry_bundle,
            events=(entitlement, replace(payment, fees=((0, payment_fee, 702),)))))

    beta = replace(beta, economic_at=36, available_at=36, received_at=36)
    beta_report = replace(beta_report, economic_at=40, available_at=40, received_at=49,
                          operation=replace(beta_report.operation, economic_at=40, available_at=40))
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=35))
    second_bundle = replace(bundle, started_at=35, initial_risk=risk, scheduled_commands=(beta,),
                            recorded_reports=(beta_report,))
    available = (108 if rate == '0.004' else 107) - payment_fee
    second = replace(data, as_of=45, opening_positions=((0, 0, 0, 0., 10), (1, 0, 1, 100., 0)),
                     opening_balances=((0, 0, (available, 0, 0, 0, 0, 0, 0)), data.opening_balances[1]),
                     operations=(), audit_plan=replace(data.audit_plan, opening_at=35), order_bundle=second_bundle,
                     carry_bundle=replace(data.carry_bundle, events=()))
    return (replace(template, financial=first), replace(template, financial=second),
            replace(template, financial=replace(second, as_of=50)), plan)


def _as_legacy(prefix, prior):
    (identity, receipts), = prefix.receipts.rows
    witness = next(row for row in prior.native.financial_action_receipt_frontier_v1()['rows'] if row[5] == 14)
    assert witness[4] == 0
    terminal = tuple((account, 14, witness[6]) if account == 0 else (account, at, ordinal)
                     for account, at, ordinal in receipts.terminal)
    # Model only the older discharge fields while preserving the native handoff.
    legacy = replace(receipts, terminal=terminal, funding_discharges=())
    return replace(prefix, receipts=ImportedActionReceiptsV1(rows=((identity, legacy),)))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_legacy_funding_prefix_restores_and_reports_from_its_original_exchange_clock(cross):
    first, second, final, plan = _owners(cross)
    prior = _first_owner(first, plan).with_action_fx_basis((first,))
    sealed = _as_legacy(prior.action_prefix_for_import(), prior)
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=sealed)
    with NativeFinancialStreamSessionV2(second, **config) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    sealed_identity = sealed.identity
    config['imported_action_prefix'] = pickle.loads(pickle.dumps(sealed, protocol=5))
    with _restore(second, saved, config) as owner:
        owner.append(final, expected_generation=0)
        assert _advance(owner) == [49]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True)
    assert config['imported_action_prefix'].identity == sealed_identity
    assert result.metadata[RECEIPT_HISTORY_KEY].identity == sealed.receipts.identity
    assert [a['completion']['terminal_at_ns'] for a in _actions(result).values()] == [24, 49]
    assert _scoped(result, 24, 50) == (2, 0, 5, .5)
    assert _scoped(result, 25, 50) == (1, -8, 3, 0.)
    fx_result = result.with_action_fx_basis((second, final))
    assert _scoped(fx_result, 24, 50) == (2, 0, 5, .5)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('rate,fee,net,at', (('0.004', 0, 0, 24), ('0.01', 0, -1, 30), ('0.004', 1, -1, 30)),
                         ids=('unposted', 'funding-cash', 'fee-only'))
def test_imported_funding_current_prefix_keeps_its_original_completion_without_fx(cross, rate, fee, net, at):
    first, _, final, plan = _owners(cross, rate=rate, payment_fee=fee)
    prior = _run(first, plan)
    result = _run(final, plan).with_action_history(prior)
    assert [a['completion']['terminal_at_ns'] for a in _actions(result).values()] == [at, 49]
    assert _scoped(result, at, 50) == (2, net, 5 + fee, .5)
    assert _scoped(result, at + 1, 50) == (1, -8, 3, 0.)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_detached_legacy_zero_funding_without_its_clock_has_no_closed_metrics(cross):
    first, _, final, plan = _owners(cross)
    prior = _first_owner(first, plan).with_action_fx_basis((first,))
    prefix = _as_legacy(prior.action_prefix_for_import(), prior)
    with NativeFinancialStreamSessionV2(final, execution_source='recorded_reports', outcome_plan=plan,
                                        imported_action_prefix=prefix) as owner:
        _advance(owner)
        view = owner.result(finalize=True)
    metadata = dict(view.metadata)
    del metadata[FX_PREFIX_KEY]
    view = replace(view, metadata=metadata)
    for group in (view.closed_outcomes(), view.closed_outcomes(start_ns=24, end_ns=50)):
        assert group['closed_action']['status'] == 'unavailable', group['closed_action']
        assert 'original funding discharge clock' in group['closed_action']['reason']
        assert group['closed_action']['metrics'] == []
