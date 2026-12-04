"""Authored native observations and contracts; no account or matching work."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt import FinancialActionPlanV2, FinancialActionPlanV3, FinancialActionScopeV1
from quantbt.core.financial_package_actions import package_obligations
from quantbt.core.financial_action_orders import order_obligations
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from quantbt.core.package_observation import PACKAGE_V1
from .test_financial_action_order_authority import fixture as order_fixture


def plan():
    return FinancialActionPlanV3(actions=(FinancialActionScopeV1(
        action_id='strategy-a', accounts=(7,), strategy_id='a', package_id=91),), reporting_currency=0)


def fixture():
    result = order_fixture()
    result.metadata['financial_execution_binding_v1'] = NS(request=NS(closing_ns=100))
    output = NS(schema_version=1, audit_available=True, policies=('sequential',), loci=('client',),
                reasons=(None,), adverse_status=('UNAVAILABLE',), leg_dispositions=('FILLED',),
                leg_units=('lots',), trace_kinds=(), trace_reasons=())
    output.array_schema = tuple((n, d, len(c.split()), tuple(c.split())) for n, (d, c) in PACKAGE_V1.items())
    groups = ('package_', 'mandate_', 'leg_', 'balance_')
    for name, dtype, width, columns in output.array_schema:
        array = np.zeros(width if name.startswith(groups) else 0, dtype=dtype)
        if name == 'package_ids': array[:] = (91, 1, 7)
        if name == 'package_values': array[columns.index('as_of')] = 100
        if name == 'package_flags':
            for key in ('quantity_complete', 'lifecycle_complete', 'sweep_complete', 'sweep_specified'):
                array[columns.index(key)] = True
        if name == 'leg_ids': array[:] = (91, 1)
        array.flags.writeable = False
        setattr(output, name, array)
    result.native.order_execution.packages = output
    audit = {
        'package.headers': [dict(package_row=0, package_id=91, profile_revision=1, account=7,
            as_of=100, stopped=False, failed=False, pending_atomic=False)],
        'package.nodes': [dict(package_row=0, node_id=1, disposition='FILLED', last_at=99)],
        'package.orders': [dict(package_row=0, node_id=1, ordinal=0, id=17)],
        'package.events': [], 'package.received_reports': [], 'package.received_account_reports': []}
    pages = NS(metadata=lambda: dict(sections={k: len(v) for k, v in audit.items()}),
               rows=lambda n: deepcopy(audit[n]))
    return result, output, audit, pages


def change(output, name, column, value):
    columns = next(r[3] for r in output.array_schema if r[0] == name)
    array = getattr(output, name).copy(); array[columns.index(column)] = value
    array.flags.writeable = False; setattr(output, name, array)


def test_v3_identity_is_distinct_from_labels_and_covers_strategy():
    p = plan()
    assert p.identity != FinancialActionPlanV2(actions=p.actions, reporting_currency=0).identity
    assert p.identity != replace(p, actions=(replace(p.actions[0], strategy_id='b'),)).identity


@pytest.mark.parametrize('changes', [dict(package_id=None), dict(accounts=(7, 8))])
def test_v3_requires_explicit_single_physical_package_owner(changes):
    with pytest.raises(OutcomeInvalid): replace(plan(), actions=(replace(plan().actions[0], **changes),))


def test_v3_does_not_allow_shared_accounts_or_package_ids():
    p = plan(); scope = replace(p.actions[0], action_id='other')
    with pytest.raises(OutcomeInvalid): replace(p, actions=(*p.actions, scope))
    with pytest.raises(OutcomeInvalid): replace(p, actions=(*p.actions, replace(scope, accounts=(8,))))


def test_actual_terminal_package_authority_augments_common_order_identity():
    result, _, _, pages = fixture()
    with pytest.raises(OutcomeUnavailable): order_obligations(result, 7)
    pending, identity = order_obligations(result, (7,), all_accounts=(7,), package_plan=plan(), pages=pages)
    assert pending == [] and len(identity) == 64


@pytest.mark.parametrize('field', ['quantity_complete', 'lifecycle_complete', 'sweep_complete', 'sweep_specified'])
def test_partial_or_unswept_native_package_remains_open(field):
    result, output, _, pages = fixture(); change(output, 'package_flags', field, False)
    assert order_obligations(result, (7,), package_plan=plan(), pages=pages)[0]


def test_physical_completion_cannot_replace_missing_client_terminal_report():
    result, _, audit, pages = fixture(); audit['package.nodes'][0]['disposition'] = 'WORKING'
    assert order_obligations(result, (7,), package_plan=plan(), pages=pages)[0] == ['package:91:actor-node:1']


def test_deadline_after_success_is_not_an_outstanding_financial_obligation():
    result, output, audit, pages = fixture(); change(output, 'package_flags', 'stopped', True)
    audit['package.headers'][0].update(stopped=True, reason='PACKAGE_DEADLINE')
    assert order_obligations(result, (7,), package_plan=plan(), pages=pages)[0] == []


@pytest.mark.parametrize('field', ['failed', 'stopped', 'pending_atomic'])
def test_failed_or_pending_package_is_not_qualified_by_flat_money(field):
    result, output, audit, pages = fixture(); change(output, 'package_flags', field, True)
    audit['package.headers'][0][field] = True
    assert order_obligations(result, (7,), package_plan=plan(), pages=pages)[0]


@pytest.mark.parametrize('fault', ['owner', 'package', 'profile', 'horizon', 'flag', 'node', 'order', 'extra-order',
    'future-knowledge', 'event', 'account-report', 'writeable', 'dtype', 'policy', 'locus'])
def test_mismatched_or_ambiguous_native_authority_refuses(fault):
    result, output, audit, pages = fixture()
    if fault == 'owner': audit['package.headers'][0]['account'] = 8
    elif fault == 'package': change(output, 'package_ids', 'package_id', 92)
    elif fault == 'profile': audit['package.headers'][0]['profile_revision'] = 2
    elif fault == 'horizon': change(output, 'package_values', 'as_of', 101)
    elif fault == 'flag': audit['package.headers'][0]['failed'] = True
    elif fault == 'node': audit['package.nodes'].append(dict(audit['package.nodes'][0]))
    elif fault == 'order': audit['package.orders'][0]['id'] = 18
    elif fault == 'extra-order': audit['package.orders'].append(dict(audit['package.orders'][0]))
    elif fault == 'future-knowledge': audit['package.nodes'][0]['last_at'] = 101
    elif fault == 'event': audit['package.events'].append(dict(package_row=0, node_id=1, id=23))
    elif fault == 'account-report': audit['package.received_account_reports'].append(dict(package_row=0, node_id=1, id=23))
    elif fault == 'writeable': output.package_ids = output.package_ids.copy()
    elif fault == 'dtype': output.package_values = output.package_values.astype('float64')
    elif fault == 'policy': output.policies = ('concurrent',)
    elif fault == 'locus': output.loci = ('native',)
    with pytest.raises(OutcomeInvalid): order_obligations(result, (7,), package_plan=plan(), pages=pages)


def test_received_knowledge_is_in_the_action_identity():
    result, _, audit, pages = fixture()
    first = order_obligations(result, (7,), package_plan=plan(), pages=pages)[1]
    audit['package.received_reports'].append(dict(package_row=0, node_id=1, ordinal=0, id=77))
    assert order_obligations(result, (7,), package_plan=plan(), pages=pages)[1] != first


def test_missing_retention_does_not_become_an_empty_package_population():
    result, output, _, pages = fixture(); output.audit_available = False
    with pytest.raises(OutcomeUnavailable): order_obligations(result, (7,), package_plan=plan(), pages=pages)


@pytest.mark.parametrize('schema', [None, True, 2, '1'])
def test_missing_or_nonexact_order_schema_cannot_bypass_package_authority(schema):
    result, _, _, pages = fixture(); result.metadata['order_schema'] = schema
    with pytest.raises(OutcomeUnavailable):
        order_obligations(result, (7,), package_plan=plan(), pages=pages)
