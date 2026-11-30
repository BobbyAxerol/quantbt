"""Reconcile each currency’s principal and interest from actual native postings."""

from .financial_action_cash import require


_RAW_DEBT = ('borrow', 'repay', 'accrue_interest', 'pay_interest')
_DEBT_POSTINGS = {
    'Borrow': ('borrowed_principal_count', {'Available': 1, 'Principal': 1}),
    'Repay': ('repaid_principal_count', {'Available': -1, 'Principal': -1}),
    'AccrueInterest': ('accrued_interest_count', {'Interest': 1}),
    'PayInterest': ('paid_interest_count', {'Available': -1, 'Interest': -1}),
}


def qualified_opening_balance(counts, *, transfer_receivable=0, imported=False, allow_reserved=False):
    if len(counts) != 7 or counts[0] < 0:
        return False
    _, reserve, locked, principal, interest, receivable, payable = counts
    return ((reserve >= 0 if allow_reserved else reserve == 0) and not locked
            and principal >= 0 and interest >= 0 and transfer_receivable >= 0
            and (receivable >= transfer_receivable and payable >= 0 if imported
                 else receivable == transfer_receivable and payable == 0))


def qualified_raw_operation(operation):
    if operation.kind in ('position_fill', 'spot_fill'):
        return True
    return (operation.kind in _RAW_DEBT and len(operation.payload) == 3
            and not operation.fees
            and operation.reservation_id is None)


def native_debt_counts(sources, accounts, currencies):
    """Read one exact liability/cash pair for each original debt operation."""
    totals = {}
    for source in sources:
        operations = {row['operation_id']: row for row in source.rows('account.operations')
                      if row['parent_row'] is None and row['kind'] in _DEBT_POSTINGS}
        if not operations:
            continue
        facts = {identity: [] for identity in operations}
        for row in source.rows('account.cash_postings'):
            if row['operation_id'] in facts:
                facts[row['operation_id']].append(row)
        for identity, operation in operations.items():
            account, currency, count = operation['account'], operation['currency'], operation['count']
            label, deltas = _DEBT_POSTINGS[operation['kind']]
            rows = facts[identity]
            require(account in accounts and currency in currencies and count > 0
                    and len(rows) == len(deltas)
                    and all((row['account'], row['currency']) == (account, currency) for row in rows)
                    and {row['bucket']: row['after_count'] - row['before_count'] for row in rows}
                        == {bucket: count * sign for bucket, sign in deltas.items()},
                    'native debt posting differs from its original principal/interest operation')
            key = (account, currency)
            if key not in totals:
                totals[key] = dict.fromkeys((name for name, _ in _DEBT_POSTINGS.values()), 0)
            totals[key][label] += count
    return totals


def opening_reporting_debt(pages, reporting_currency, *, before=None):
    debt = sum(row['principal'] + row['interest'] for row in pages.rows('account.opening_balances')
               if row['currency'] == reporting_currency)
    if before is not None:
        debt += sum(row['after_count'] - row['before_count'] for row in pages.rows('account.cash_postings')
                    if row['currency'] == reporting_currency and row['bucket'] in ('Principal', 'Interest')
                    and row['available_at'] < before)
    return debt
