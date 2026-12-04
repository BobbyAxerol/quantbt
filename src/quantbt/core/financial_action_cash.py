"""Reconcile actual native cash vectors; never value foreign cash by assumption."""
from fractions import Fraction

from ..contracts._shared import ContractError
from ..contracts.numeric import RoundingMode, _rounded
from .outcome_source import OutcomeInvalid, OutcomeUnavailable

SIGNS = dict(Available=1, Reserved=1, Locked=1, Principal=-1,
             Interest=-1, Receivable=1, Payable=-1)
NATIVE_ROUNDING = {mode.name.title().replace('_', ''): mode for mode in RoundingMode}


def require(condition, message):
    if not condition:
        raise OutcomeInvalid(message)


def _unique(rows, key, label):
    result = {key(row): row for row in rows}
    require(len(result) == len(rows), 'duplicate native ' + label)
    return result


def spot_quote_cash_count(operation, quantum, rounding):
    try:
        price = Fraction(operation['price'])
        amount = -operation['base_count'] * price * quantum[operation['base']] / quantum[operation['quote']]
        gross = _rounded(amount.numerator, amount.denominator, rounding)
    except (ContractError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:
        raise OutcomeInvalid('invalid exact math in original native spot fill') from error
    require(price > 0 and gross != 0, 'native spot fill must have a positive price and nonzero gross cash')
    return gross


def validate_spot_fill_cash(pages, fills):
    """Reconcile the two currency legs and each native fee of every spot fill."""
    currencies = pages.rows('account.plan_currencies')
    quantum = {row['currency']: Fraction(row['quantum']) for row in currencies}
    rounding = {row['currency']: NATIVE_ROUNDING.get(row['rounding']) for row in currencies}
    require(all(mode is not None for mode in rounding.values()), 'original native currency rounding is unknown')
    expected = {}
    by_row = {}
    for operation, fill in fills.items():
        base, quote = fill['base'], fill['quote']
        require(base != quote and base in quantum and quote in quantum and fill['base_count'],
                'modeled spot fill has invalid native currencies or quantity')
        expected[operation] = {base: fill['base_count'], quote: spot_quote_cash_count(fill, quantum, rounding[quote])}
        by_row[fill['row']] = operation
    for fee in pages.rows('account.fees'):
        operation = by_row.get(fee['operation_row'])
        if operation is not None:
            currency, amounts = fee['currency'], expected[operation]
            require(currency in quantum, 'modeled spot fee has an unknown native currency')
            amounts[currency] = amounts.get(currency, 0) - fee['count']
    actual = {operation: {} for operation in fills}
    for row in pages.rows('account.cash_postings'):
        operation = row['operation_id']
        if operation not in fills:
            continue
        require(row['account'] == fills[operation]['account'] and row['bucket'] in ('Available', 'Reserved'),
                'modeled spot fill has unsupported cash ownership or bucket')
        currency, amounts = row['currency'], actual[operation]
        amounts[currency] = amounts.get(currency, 0) + row['after_count'] - row['before_count']
    require(all({currency: count for currency, count in actual[operation].items() if count}
                == {currency: count for currency, count in amounts.items() if count}
                for operation, amounts in expected.items()),
            'modeled spot fill disagrees with native base, quote or fee postings')


def _effective_operations(pages, detached=None):
    """Existing current native vintage, shared by descriptive cost projections."""
    operations = pages.rows('account.operations')
    roots = {row['operation_id']: row for row in operations if row['parent_row'] is None}
    effective = {key: row for key, row in roots.items() if row['kind'] != 'Correction'}
    for row in operations:
        if row['parent_row'] is None and row['kind'] == 'Correction':
            require((row['target'] in effective or row['operation_id'] in (detached or {}))
                    and 0 <= row['replacement_row'] < len(operations),
                    'action correction has no original operation owner')
            replacement = operations[row['replacement_row']]
            require(replacement['operation_id'] == row['target'], 'action replacement identity mismatch')
            effective[row['target']] = replacement
    return operations, effective


def _fee_vectors(pages, accounts, currencies, detached):
    operations, effective = _effective_operations(pages, detached)
    by_row = {row['row']: row for row in effective.values()}
    claims = {row['claim_id']: row['from'] for row in operations if row['kind'] == 'TransferPending'}
    claims.update({row['claim_id']: row['from'] for row in pages.rows('account.opening_transfer_claims')})
    fees = {(a, c): 0 for a in accounts for c in currencies}
    for fee in pages.rows('account.fees'):
        require(0 <= fee['operation_row'] < len(operations), 'fee refers to an unknown native operation')
        op = by_row.get(fee['operation_row'])
        if op is None:
            continue  # superseded fee remains in the original journal, not the current cost vintage
        owner = _fee_owner(op,claims)
        require((owner, fee['currency']) in fees, 'fee lacks a declared physical account/currency owner')
        fees[owner, fee['currency']] += fee['count']
    previous_targets = set()
    for link in detached.values():
        target = link.original['operation_id']
        if target in previous_targets:
            continue
        previous_targets.add(target)
        for fee in link.prior_pages.rows('account.fees'):
            if fee['operation_row'] == link.prior['row']:
                owner = link.prior['account']
                require((owner, fee['currency']) in fees, 'detached fee revision lacks a native payer')
                fees[owner, fee['currency']] -= fee['count']
    return fees


def _fee_owner(op,claims):
    """The existing native fee payer law, shared with activity provenance."""
    owner = op.get('account')
    if owner is None and op['kind'] in ('Capital', 'TransferPending'):
        owner = op['from'] if op['from'] is not None else op['to']
    if owner is None and op['kind'] in ('SettleTransfer', 'ReturnTransfer'):
        owner = claims.get(op['claim_id'])
    return owner


def reconcile_action_cash(pages, plan, *, _allow_imported=False, _allow_foreign_opening=False,
                          _detached_corrections=None):
    """Exact per-account/currency delta and capital conservation before grouping."""
    require(type(_allow_foreign_opening) is bool,'exact qualified foreign opening flag required')
    accounts = tuple(row['account'] for row in pages.rows('account.plan_accounts'))
    require(len(accounts) == len(set(accounts)) and set(accounts) == set(plan.accounts),
            'actual native accounts differ from the predeclared action partition')
    definitions = _unique(pages.rows('account.plan_currencies'), lambda r: r['currency'], 'currency definition')
    require(plan.reporting_currency in definitions, 'reporting currency is absent from native definitions')
    quantum = {}
    for currency, row in definitions.items():
        try:
            quantum[currency] = Fraction(row['quantum'])
        except (ValueError, ZeroDivisionError) as error:
            raise OutcomeInvalid('invalid exact native currency quantum') from error
        require(quantum[currency] > 0, 'positive native currency quantum required')
    expected = {(a, c) for a in accounts for c in definitions}
    balances = []
    for side in ('opening', 'terminal'):
        rows = _unique(pages.rows('account.' + side + '_balances'),
                       lambda r: (r['account'], r['currency']), side + ' balance')
        require(set(rows) <= expected, 'native balance has an unknown account/currency')
        balances.append({key: {bucket: rows.get(key, {}).get(bucket.lower(), 0) for bucket in SIGNS}
                         for key in expected})
    opening, terminal = balances
    if not _allow_imported:
        if any(value for state in opening.values() for bucket, value in state.items() if bucket != 'Available'):
            raise OutcomeUnavailable('imported opening obligations require complete prior action history')
        if any(row['lots'] or row['realized_native_count'] for row in pages.rows('account.opening_positions')):
            raise OutcomeUnavailable('imported opening positions require complete prior action history')
        if not _allow_foreign_opening and any(state['Available'] for (a, c), state in opening.items() if c != plan.reporting_currency):
            raise OutcomeUnavailable('foreign opening capital requires explicit historical conversion/valuation authority')
        for section in ('reservations', 'transfer_claims'):
            if pages.rows('account.opening_' + section):
                raise OutcomeUnavailable('imported opening resources require complete prior action history')
    operations = _unique(tuple(row for row in pages.rows('account.operations') if row['parent_row'] is None),
                         lambda r: r['operation_id'], 'root operation identity')
    detached = _detached_corrections or {}
    header = pages.metadata()
    require(all(row['economic_at'] <= row['available_at'] <= header['requested_as_of']
                and header['declared_opening_at'] <= row['available_at']
                and (header['declared_opening_at'] <= row['economic_at'] or identity in detached)
                for identity, row in operations.items()),
            'native action operation is outside its declared lifetime/knowledge horizon')
    from .financial_action_positions import reconcile_action_positions
    reconcile_action_positions(pages, accounts, operations)
    current = {key: dict(state) for key, state in opening.items()}
    changes = dict.fromkeys(expected, 0)
    for row in pages.rows('account.cash_postings'):
        key = row['account'], row['currency']
        op = operations.get(row['operation_id'])
        require(key in current and row['bucket'] in SIGNS and op is not None,
                'cash posting lacks a declared account/currency/operation/bucket')
        require(all(row[k] == op[k] for k in ('source_event_id', 'economic_at', 'available_at', 'definition_revision')),
                'native action cash operation clock/identity mismatch')
        require(current[key][row['bucket']] == row['before_count'], 'native action cash continuity mismatch')
        current[key][row['bucket']] = row['after_count']
        changes[key] += SIGNS[row['bucket']] * (row['after_count'] - row['before_count'])
    require(current == terminal, 'native action terminal cash buckets do not reconcile')
    capital = dict.fromkeys(expected, 0)
    for row in pages.rows('account.capital_flows'):
        op = operations.get(row['operation_id'])
        require(op is not None and row['currency'] in definitions
                and row['economic_at'] == op['economic_at'], 'invalid native capital operation/currency/clock')
        for field, sign in (('from', -1), ('to', 1)):
            if row[field] is not None:
                key = row[field], row['currency']
                require(key in capital, 'capital flow has an unknown physical owner')
                capital[key] += sign * row['count']
    for key in expected:
        delta = sum(sign * (terminal[key][b] - opening[key][b]) for b, sign in SIGNS.items())
        require(delta == changes[key], 'native action signed-bucket conservation mismatch')
    return opening, terminal, changes, capital, _fee_vectors(pages, accounts, definitions, detached), quantum
