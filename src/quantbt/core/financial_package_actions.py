"""Native package membership and received knowledge, without account execution."""
import hashlib

from .financial_action_cash import require
from .financial_action_plan import FinancialActionPlanV3, FinancialActionPlanV4, FinancialActionPlanV5
from .financial_execution_binding import executed_financial_binding
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeInvalid, OutcomeUnavailable
from .package_observation import validate_package_layout


def package_obligations(result, plan, pages, order_facts, order_schema):
    """Join the actual package buffers to the original native audit population.

    Physical completion and client knowledge are separate gates. Cash, costs
    and all non-package obligations still come from the common action reducer.
    """
    require(type(plan) in (FinancialActionPlanV3, FinancialActionPlanV4, FinancialActionPlanV5) and pages is not None,
            'native package actions require typed before-execution authority')
    by_package = type(plan) in (FinancialActionPlanV4, FinancialActionPlanV5)
    plan.identity
    output = result.native.order_execution.packages
    if output is None or not output.audit_available:
        raise OutcomeUnavailable('complete native package audit is not retained')
    try:
        validate_package_layout(output)
    except (ValueError, TypeError, AttributeError) as error:
        raise OutcomeInvalid('invalid native package action layout: ' + str(error)) from error
    layout = {n: (width, columns) for n, _, width, columns in output.array_schema}
    for name in layout:
        array = getattr(output, name)
        require(array is None or not array.flags.writeable,
                'readonly native package action buffers required')

    def rows(name):
        width, columns = layout[name]
        return [dict(zip(columns, (v.item() for v in row), strict=True))
                for row in getattr(output, name).reshape(-1, width)]

    sections = pages.metadata()['sections']
    names = ('package.headers', 'package.nodes', 'package.orders', 'package.events',
             'package.received_reports', 'package.received_account_reports')
    require(all(name in sections for name in names), 'complete native package audit sections required')
    audit = {name: list(pages.rows(name)) for name in names}
    identities, values, flags = rows('package_ids'), rows('package_values'), rows('package_flags')
    headers = audit['package.headers']
    require(len(headers) == len(identities) == len(plan.actions),
            'complete before-bound native package population required')
    expected = {a.package_id: a.accounts[0] for a in plan.actions}
    require(len({r['package_id'] for r in identities}) == len(identities)
            and {r['package_id']: r['account'] for r in identities} == expected,
            'native package IDs or physical owners differ from the action plan')
    pending = {package: [] for package in expected}
    node_keys, order_members, received_members = set(), {}, {}
    header_map = {}
    for index, (identity, value, flag, header) in enumerate(zip(identities, values, flags, headers, strict=True)):
        package, account = identity['package_id'], identity['account']
        require(header['package_row'] == index and all(header[n] == identity[n]
                for n in ('package_id', 'profile_revision', 'account')),
                'native package output and original audit membership disagree')
        require(value['as_of'] == header['as_of'] == executed_financial_binding(result.metadata).request.closing_ns,
                'native package action horizon mismatch')
        require(output.policies[index] == 'sequential' and output.loci[index] == 'client',
                'native package execution differs from supported policy/locus')
        require(all(header[n] == flag[n] for n in ('failed', 'stopped', 'pending_atomic')),
                'native package terminal flags disagree with original audit')
        header_map[index] = (package, account)
        prefix = 'package:' + str(package)
        if not flag['quantity_complete'] or (not by_package and not flag['lifecycle_complete']):
            pending[package].append(prefix + ':native-lifecycle')
        if not flag['sweep_specified'] or (not by_package and not flag['sweep_complete']):
            pending[package].append(prefix + ':currency-sweep')
        # A fully discharged package can reach its declared deadline after
        # success. That timer stops scheduling; it is not another obligation.
        stopped_pending = flag['stopped'] and not (
            header.get('reason') == 'PACKAGE_DEADLINE'
            and flag['quantity_complete' if by_package else 'lifecycle_complete'])
        if flag['failed'] or stopped_pending or flag['pending_atomic']:
            pending[package].append(prefix + ':unqualified-terminal-state')
        for node in audit['package.nodes']:
            if node['package_row'] != index:
                continue
            key = (index, node['node_id'])
            require(key not in node_keys, 'duplicate native package node')
            node_keys.add(key)
            # Client-locus FILLED requires receipt of the terminal report. A
            # physical fill or quantity-complete flag cannot manufacture it.
            if node['disposition'] != 'FILLED':
                pending[package].append(prefix + ':actor-node:' + str(node['node_id']))
            if node['last_at'] is not None:
                require(node['last_at'] <= header['as_of'], 'future package actor knowledge')
    require(all(r['package_row'] in header_map for r in audit['package.nodes']),
            'package node has no native parent')
    leg_keys = {(next(i for i, h in enumerate(headers) if h['package_id'] == r['package_id']), r['node_id'])
                for r in rows('leg_ids') if r['package_id'] in expected}
    require(len(leg_keys) == len(rows('leg_ids')) and leg_keys == node_keys
            and all(any(k[0] == i for k in node_keys) for i in header_map),
            'package leg and original audit node populations differ')
    require(not audit['package.events'] and not audit['package.received_account_reports'],
            'financial package nodes need separate action authority')
    for row in audit['package.orders']:
        key = (row['package_row'], row['node_id'])
        require(key in node_keys and row['id'] not in order_members,
                'ambiguous native package order membership')
        order_members[row['id']] = (*header_map[key[0]], key[1])
    for row in audit['package.received_reports']:
        key = row['package_row'], row['node_id']
        require(key in node_keys and row['id'] not in received_members,
                'received package report lacks a unique original node')
        received_members[row['id']] = (*header_map[key[0]], key[1])
    ids = order_schema['order_ids'][2]
    owners = order_schema['order_keys'][2]
    actual_orders = {}
    for identity, keys in zip(order_facts['order_ids'], order_facts['order_keys'], strict=True):
        order = dict(zip(ids, identity, strict=True))['order_id']
        account = dict(zip(owners, keys, strict=True))['account']
        require(order not in actual_orders, 'duplicate native order in package action')
        actual_orders[order] = account
    require(actual_orders == {order: account for order, (_, account, _) in order_members.items()},
            'unassigned or mismatched native package order owner')
    witness = [plan.identity, audit, identities, values, flags,
               rows('leg_ids'), rows('leg_values'), output.policies, output.loci]
    return pending, hashlib.sha256(_encode(witness)).hexdigest(), order_members, received_members
