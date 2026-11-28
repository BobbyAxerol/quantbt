"""Attribute original reporting-currency spot cash by native package membership."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
import hashlib

from ..contracts._shared import ContractError
from ..contracts.numeric import RoundingMode, _rounded
from .financial_action_cash import reconcile_action_cash, require
from .financial_action_orders import _array_rows, order_obligations
from .financial_action_plan import FinancialActionPlanV5
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeInvalid, OutcomeUnavailable


@dataclass(slots=True)
class OwnedSpotPackageCash:
    opening: dict
    quantums: dict
    net: dict
    fees: dict
    pending: dict
    receipts: dict
    order_identity: str


_ROUNDING = {mode.name.title().replace('_', ''): mode for mode in RoundingMode}

_REPORT_FIELDS = (
    'report_ids', 'report_ids_valid', 'report_times', 'report_codes',
    'report_codes_valid', 'report_fill_delta_lots',
)


def _order_reports(orders, members):
    if not orders.reports_available:
        raise OutcomeUnavailable('complete original package order reports are required')
    schema = {name: (dtype, width, tuple(columns)) for name, dtype, width, columns in orders.array_schema}
    arrays = {name: _array_rows(orders, schema, name) for name in _REPORT_FIELDS}
    require(all(len(rows) == orders.report_count for rows in arrays.values()),
            'incomplete native package order report population')
    kinds = dict(dict(orders.enum_schema)['report_kind'])
    reports = {}
    for index in range(orders.report_count):
        fields = {name: dict(zip(schema[name][2], arrays[name][index], strict=True))
                  for name in _REPORT_FIELDS}
        ids, valid_ids = fields['report_ids'], fields['report_ids_valid']
        report, order = ids['report_id'], ids['order_id']
        clock = fields['report_times']
        kind = kinds.get(fields['report_codes']['report_kind'])
        lots = fields['report_fill_delta_lots']['fill_delta_lots']
        require(valid_ids['report_id'] and valid_ids['order_id'] and report not in reports
                and order in members and fields['report_codes_valid']['report_kind'] and kind is not None
                and clock['economic_at'] <= clock['available_at'] <= clock['received_at']
                and (lots > 0 if kind == 'Filled' else lots == 0),
                'invalid original native package report identity, clock or quantity')
        reports[report] = (order, kind, clock)
    return reports


def _join_terminal_reservations(pages, terminal, reserves, members):
    owned = {}
    for (order, currency), (reservation, count) in reserves.items():
        key = reservation, currency
        require(key not in owned, 'ambiguous terminal order reservation')
        owned[key] = members[order][1], count
    headers = {r['reservation_id']: (r['account'], r['remaining_count'])
               for r in pages.rows('account.terminal_reservations')}
    observed = set()
    resources_by_reservation = defaultdict(int)
    by_owner = defaultdict(int)
    for r in pages.rows('account.terminal_reservation_resources'):
        token = r['reservation_id']
        key = token, r['currency']
        header = headers.get(token)
        require(key in owned and key not in observed and header is not None
                and owned[key] == (header[0], r['count']),
                'terminal cash reservation lacks a unique original package order')
        observed.add(key)
        resources_by_reservation[token] += 1
        by_owner[header[0], r['currency']] += r['count']
    require(observed == set(owned)
            and all(count == resources_by_reservation[token] for token, (_, count) in headers.items())
            and all(state['Reserved'] == by_owner[key] for key, state in terminal.items()),
            'terminal native reservation counts do not reconcile')


def _operation_cash(pages, roots):
    postings = defaultdict(lambda: defaultdict(int))
    for row in pages.rows('account.cash_postings'):
        identity = row['operation_id']
        kind = roots[identity]['kind']
        if row['bucket'] not in ('Available', 'Reserved'):
            raise OutcomeUnavailable('package cash lacks ownership for native liabilities or locks')
        if kind == 'SpotFill':
            require(row['account'] == roots[identity]['account'],
                    'native package fill posting has a different physical owner')
        postings[identity][row['account'], row['currency']] += row['after_count'] - row['before_count']
    return postings


def _fill_links(pages, roots, reports):
    links, report_keys = {}, set()
    for row in pages.rows('carry.execution_links'):
        key = row['order_id'], row['report_id']
        identity = row['operation_id']
        if identity is None and row['source_id'] is None:
            continue
        root = roots.get(identity)
        report = reports.get(key[1])
        require(root is not None and root['kind'] == 'SpotFill' and row['source_id'] == identity
                and root['correlation_id'] == key[0] and identity not in links and key[1] not in report_keys
                and report is not None and report[:2] == (key[0], 'Filled')
                and all(root[n] == report[2][n] for n in ('economic_at', 'available_at')),
                'native spot root must have a unique original order fill report and execution clock')
        links[identity] = key
        report_keys.add(key[1])
    require(report_keys == {key for key, record in reports.items() if record[1] == 'Filled'}
            and set(links) == {key for key, root in roots.items() if root['kind'] == 'SpotFill'},
            'native package filled reports and financial roots do not reconcile')
    header = pages.metadata()
    require(len(links) == header['original_nonzero_fill_count'],
            'native package physical fill count differs from its original financial audit')
    return links


def _quote_notional(operation, quantum, rounding):
    try:
        price = Fraction(operation['price'])
        amount = -operation['base_count'] * price * quantum[operation['base']] / quantum[operation['quote']]
        gross = _rounded(amount.numerator, amount.denominator, rounding)
    except (ContractError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:
        raise OutcomeInvalid('invalid exact math in original native spot fill') from error
    require(price > 0 and gross != 0, 'native spot fill must have a positive price and nonzero gross cash')
    return gross


def owned_spot_package_cash(result, plan, pages):
    """Read one actual journal without valuing open inventory or replaying it."""
    opening, terminal, changes, capital, fee_totals, quantums = reconcile_action_cash(pages, plan)
    if any(capital.values()) or pages.rows('account.terminal_transfer_claims'):
        raise OutcomeUnavailable('shared package attribution requires exact external capital and claim authority')
    pending, order_identity, members, received, reserves = order_obligations(
        result, plan.accounts, all_accounts=plan.accounts, package_plan=plan, pages=pages)
    _join_terminal_reservations(pages, terminal, reserves, members)
    orders = result.native.order_execution
    reports = _order_reports(orders, members)
    horizon = pages.metadata()['requested_as_of']
    for report, member in received.items():
        require(report in reports and members[reports[report][0]] == member
                and reports[report][2]['received_at'] <= horizon,
                'package receipt is future, absent or attached to another original package node')

    operations = pages.rows('account.operations')
    if any(r['parent_row'] is not None or r['kind'] not in ('Reserve', 'Release', 'SpotFill') for r in operations):
        raise OutcomeUnavailable('unknown native cash operation cannot be attributed to an original spot package')
    roots = {r['operation_id']: r for r in operations}
    links = _fill_links(pages, roots, reports)
    require(len(links) == orders.original_fill_count, 'native package original order fill count mismatch')
    postings = _operation_cash(pages, roots)
    reporting = plan.reporting_currency
    intermediate = type(plan) is FinancialActionPlanV5
    rounding = {row['currency']: _ROUNDING.get(row['rounding'])
                for row in pages.rows('account.plan_currencies')}
    require(all(mode is not None for mode in rounding.values()), 'original native currency rounding is unknown')
    by_row = {r['row']: r for r in operations}
    fee_by_root = defaultdict(int)
    for row in pages.rows('account.fees'):
        root = by_row.get(row['operation_row'])
        require(root is not None and root['operation_id'] in links and row['currency'] == reporting,
                'native package fee lacks a unique original reporting-currency fill owner')
        fee_by_root[root['operation_id']] += row['count']

    groups = {scope.package_id: scope.accounts[0] for scope in plan.actions}
    net = {package: dict.fromkeys(quantums, 0) for package in groups}
    costs = dict.fromkeys(groups, 0)
    receipts = dict.fromkeys(groups)
    account_net, account_fees = dict.fromkeys(changes, 0), dict.fromkeys(fee_totals, 0)
    for operation in operations:
        identity = operation['operation_id']
        changes_here = postings[identity]
        if operation['kind'] != 'SpotFill':
            require(not any(changes_here.values()), 'order reservation has nonzero economic cash effect')
            continue
        order, report = links[identity]
        package, account, _ = members[order]
        base, quote = operation['base'], operation['quote']
        require(operation['account'] == account and base != quote and base in quantums and quote in quantums
                and (intermediate or quote == reporting),
                'owned package spot root has another owner or unsupported currencies')
        gross = _quote_notional(operation, quantums, rounding[quote])
        expected = {(account, base): operation['base_count'], (account, quote): gross}
        fee_key = account, reporting
        expected[fee_key] = expected.get(fee_key, 0) - fee_by_root[identity]
        require(set(changes_here) <= set(expected)
                and all(changes_here.get(key, 0) == count for key, count in expected.items()),
                'owned package spot fill disagrees with its native base, quote or fee postings')
        for (_, c), change in changes_here.items():
            net[package][c] += change
            account_net[account, c] += change
        if any(count < 0 for c, count in net[package].items() if c != reporting):
            reason = ('package spent another action’s currency before acquiring its own' if intermediate
                      else 'package sold another action’s spot inventory before acquiring its own')
            raise OutcomeUnavailable(reason)
        costs[package] += fee_by_root[identity]
        account_fees[account, reporting] += fee_by_root[identity]
        if report in received:
            receipt = reports[report][2]['received_at'], report
            previous = receipts[package]
            receipts[package] = receipt if previous is None else max(previous, receipt)
        else:
            pending[package].append('fill-receipt:' + str(report))

    require(account_net == changes and account_fees == fee_totals,
            'package net attribution does not reconcile the actual physical cash and fees once')
    for package, delta in net.items():
        pending[package].extend(f'package-inventory:{c}' for c, count in delta.items() if c != reporting and count)
        require(pending[package] or receipts[package] is not None,
                'completed native spot package is missing actual fill receipts')
    witness = hashlib.sha256(_encode([order_identity, reports, links])).hexdigest()
    return OwnedSpotPackageCash(opening, quantums, net, costs, pending, receipts, witness)
