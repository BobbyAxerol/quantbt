"""Exact economic compositions from recorded facts, never a Python ledger."""
from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile

DAY = 86_400_000_000_000
CASES = ('dated-funding', 'offbar-stale', 'premium-long', 'premium-short', 'partial-funding')


def carry(index, kind, payload, at, **changes):
    return CarryEvent(100000 + index, kind, tuple(payload), at, at, 1, index, **changes)


def product(index, kind, payload=(), at=0, **changes):
    return ProductEvent(200000 + index, kind, tuple(payload), at, at, 2, index, **changes)


def base(*, horizon, operations=(), carry_events=(), product_events=(), lots=(),
         cash=100000, principal=0, mark=100., product_kind='linear', fx_age=3 * DAY):
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency('.01', principal_limit=1000000),),
        operations=tuple(operations), as_of=horizon, reporting_currency=0,
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=fx_age),),
        instruments=(FinancialInstrument(0, '1', product=product_kind,
            price_domain='nonnegative' if product_kind == 'premium' else 'positive'),),
        opening_balances=((0, 0, (cash, 0, 0, principal, 0, 0, 0)),),
        opening_positions=tuple(lots), marks=(FinancialPrice(mark, 0, 0, maximum_age_ns=3 * DAY),),
        carry_bundle=CarryBundle(tuple(carry_events)) if carry_events else None,
        product_bundle=ProductBundle(tuple(product_events)) if product_events else None,
        retention='audit', admission='recorded_fact')


def dated(*, stale=False):
    end = 2 * DAY
    definition = ProductProfile(0, 'linear_future', 0, 0, end - 1, end, end, end, end + 1)
    products = (product(0, 'definition', profile=definition),
        product(1, 'fixing', (0, end, end, 1), end, value='110'),
        product(2, 'expiry', (0, 0, 200001, 1), end),
        product(3, 'payment', (200002, 1000), end + 1))
    funding = (carry(0, 'funding_entitlement', (0, 0, 99), DAY, reference='100'),
               carry(1, 'funding_payment', (100000,), DAY, rate='.01'))
    if stale:
        terms = carry(2, 'borrow_terms', (0, 0, DAY, 0, 1000000, 0, 3 * DAY), 0, rate='.01')
        accrual = carry(3, 'accrue', (0, 0, 0), end)
        # Source sequence must follow its own event tape, independently of numeric ID.
        funding = (replace(terms, source_sequence=0), replace(funding[0], source_sequence=1),
            replace(funding[1], source_sequence=2), replace(accrual, source_sequence=3))
    return base(horizon=end + 1, carry_events=funding, product_events=products,
        lots=((0, 0, 1, 100., 0),), principal=10000 if stale else 0,
        fx_age=DAY if stale else 3 * DAY)


def premium(side):
    definition = ProductProfile(0, 'premium_call', 0, 0, 999, 1000, 1000, 1000, 1001, strike='100')
    fill = FinancialOperation(10, 20, 'position_fill', (0, 0, side), 10, 10,
        price='6', fees=((0, 100, 1),))
    return base(horizon=20, operations=(fill,), mark=6., product_kind='premium',
        product_events=(product(0, 'definition', profile=definition),))


def partial_funding():
    fills = (FinancialOperation(10, 20, 'position_fill', (0, 0, 1), 100, 100, price='100'),
        FinancialOperation(11, 21, 'position_fill', (0, 0, 2), 200, 200, price='100'))
    events = []
    for index, at in enumerate((150, 200, 300)):
        events += [carry(2 * index, 'funding_entitlement', (0, 0, 3), at, reference='100'),
                   carry(2 * index + 1, 'funding_payment', (100000 + 2 * index,), at, rate='.01')]
    return base(horizon=300, operations=fills, carry_events=events)


def plans():
    requests = (dated(), dated(stale=True), premium(1), premium(-1), partial_funding())
    return tuple(dict(name=name, factory='fill_replay',
        kwargs=dict(accounting_backend='native_currency_v1', report_level='audit'), request=request)
        for name, request in zip(CASES, requests, strict=True))


def execute(plan):
    endpoint = getattr(QuantBTEndpoint, plan['factory'])(**plan['kwargs'])
    return endpoint.simulate(financial_request=plan['request'])


def balances(result):
    return dict(zip(map(tuple, result.native.balance_keys.reshape(-1, 2)),
        result.native.balance_counts.reshape(-1, 7), strict=True))


def test_fixture_preflight_never_executes_an_account():
    rows = plans()
    assert tuple(row['name'] for row in rows) == CASES
    assert all(row['request'].admission == 'recorded_fact' and row['request'].order_bundle is None for row in rows)
    assert rows[0]['request'].product_bundle.events[-1].payload == (200002, 1000)
    assert rows[1]['request'].fx[0].maximum_age_ns == DAY
    assert [row.payload[-1] for row in rows[-1]['request'].operations] == [1, 2]
    assert [row.economic_at for row in rows[-1]['request'].operations] == [100, 200]


@pytest.mark.parametrize('case', CASES)
def test_literal_carry_and_product_composition(case):
    row = next(row for row in plans() if row['name'] == case)
    result = execute(row)
    balance = balances(result)[(0, 0)].tolist()
    if case in ('dated-funding', 'offbar-stale'):
        assert balance == [100900, 0, 0, 10000 if case == 'offbar-stale' else 0,
                           200 if case == 'offbar-stale' else 0, 0, 0]
        assert result.native.position_lots.tolist() == [0]
        assert result.native.product_pending_claims.reshape(-1, 8)[:, 5].tolist() == [0]
        if case == 'dated-funding':
            assert result.nav == pytest.approx(1009.)
        else:
            assert result.nav is None and result.native.status == 'UNPRICEABLE'
            assert 'StaleFx' in str(result.native.valuation_issues)
            assert result.native.lifecycle_status == 'OUTSTANDING_OR_CENSORED'
    elif case.startswith('premium-'):
        side = 1 if case == 'premium-long' else -1
        assert balance == [99300 if side == 1 else 100500, 0, 0, 0, 0, 0, 0]
        assert result.native.position_lots.tolist() == [side]
        assert result.native.position_basis.tolist() == [6.]
        assert result.nav == pytest.approx(999.)
        changes = result.native.posting_counts.reshape(-1, 2)
        deltas = [int(after - before) for before, after in changes]
        assert sorted(deltas) == ([-600, -100] if side == 1 else [-100, 600])
    else:
        trace = result.native.carry_trace.reshape(-1, 9)
        assert trace[::2, 5].tolist() == [1, 1, 3]
        assert trace[1::2, 6].tolist() == [-100, -100, -300]
        assert balance == [99500, 0, 0, 0, 0, 0, 0]
        assert result.native.position_lots.tolist() == [3]
        assert result.nav == pytest.approx(995.)
    summary = result.summary()
    assert summary['performance_status'] == 'UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL'
    assert result.metadata['matching_certified'] is False
