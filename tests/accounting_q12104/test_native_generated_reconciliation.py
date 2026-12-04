"""Fixed-seed financial sequences; no strategy, optimizer or shadow account."""
from dataclasses import replace
from decimal import Decimal
import random

import numpy as np
import pytest

from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest, run_financial_replay,
)


def price(value):
    return FinancialPrice(float(value), 0, 0, maximum_age_ns=1000)


def request(operations=(), **changes):
    base = FinancialReplayRequest((0,), (FinancialCurrency("0.01", principal_limit=100_000),),
        tuple(operations), 1000, 0, (price(1),),
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),), retention="audit")
    return replace(base, **changes)


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_fixed_seed_cash_debt_claim_prefixes_reconcile_exactly(retention):
    rng = random.Random(731)
    counts = [100_000, 0, 0, 0, 0, 0, 0]
    operations = []
    for step in range(1, 65):
        kind = rng.choice(("borrow", "repay", "accrue_interest", "pay_interest",
                           "accrue_receivable", "settle_receivable", "accrue_payable", "settle_payable"))
        amount = rng.randint(1, 99)
        liability = {"repay": 3, "pay_interest": 4, "settle_receivable": 5, "settle_payable": 6}.get(kind)
        if liability is not None:
            amount = min(amount, counts[liability])
            if not amount:
                kind, amount = "borrow", 1
        if kind == "borrow":
            counts[0] += amount
            counts[3] += amount
        elif kind in ("repay", "pay_interest", "settle_payable"):
            counts[0] -= amount
            counts[{"repay": 3, "pay_interest": 4, "settle_payable": 6}[kind]] -= amount
        elif kind == "settle_receivable":
            counts[0] += amount
            counts[5] -= amount
        else:
            counts[{"accrue_interest": 4, "accrue_receivable": 5, "accrue_payable": 6}[kind]] += amount
        operations.append(FinancialOperation(step, step, kind, (0, 0, amount), step, step))
        result = run_financial_replay(request(operations, retention=retention, admission="model_proposal"))
        assert result.balance_counts.tolist() == counts
        net = sum(Decimal(counts[i]) for i in (0, 1, 2, 5)) - sum(Decimal(counts[i]) for i in (3, 4, 6))
        assert result.nav == pytest.approx(float(net * Decimal("0.01")), abs=1e-9, rel=1e-12)
        assert result.last_committed_operation == step
        assert not result.risk_discrepancies
        if retention == "score":
            assert result.audit_posting_rows == 0


def test_quote_liability_is_not_base_delta_and_fx_is_an_independent_factor():
    base = request(currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        opening_balances=((0, 0, (0, 0, 0, 100, 0, 0, 0)), (0, 1, (1, 0, 0, 0, 0, 0, 0))),
        fx=(price(1), price(100)))
    assert run_financial_replay(base).nav == 0
    low = run_financial_replay(replace(base, fx=(price(1), price(99)))).nav
    high = run_financial_replay(replace(base, fx=(price(1), price(101)))).nav
    assert (high-low)/2 == 1
    cash = request(opening_balances=((0, 0, (10, 0, 0, 0, 0, 0, 0)),),
        reporting_currency=1, currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        fx=(price(2), price(1)))
    before = run_financial_replay(cash)
    after = run_financial_replay(replace(cash, fx=(price(3), price(1))))
    assert after.nav-before.nav == 10


def test_one_mixed_packet_has_no_second_capital_premium_or_claim_income():
    operations = (
        FinancialOperation(1, 1, "borrow", (0, 0, 10_000), 1, 1),
        FinancialOperation(2, 2, "spot_fill", (0, 1, 0, 200), 2, 2, price="100"),
        FinancialOperation(3, 3, "position_fill", (0, 0, -2), 3, 3, price="100"),
        FinancialOperation(4, 4, "position_fill", (0, 1, 2), 4, 4, price="5"),
        FinancialOperation(5, 5, "accrue_receivable", (0, 0, 500), 5, 5),
        FinancialOperation(6, 6, "settle_receivable", (0, 0, 500), 6, 6),
        FinancialOperation(7, 7, "fee", (0,), 7, 7, fees=((0, 100, 7),)),
    )
    base = request(currencies=(FinancialCurrency("0.01", principal_limit=10_000), FinancialCurrency("0.01")),
        instruments=(FinancialInstrument(0, "1"), FinancialInstrument(0, "1", product="premium")),
        fx=(price(1), price(100)), marks=(price(100), price(5)))
    expected = [1000, 1000, 1000, 1000, 1005, 1005, 1004]
    for length, nav in enumerate(expected, 1):
        result = run_financial_replay(replace(base, operations=operations[:length]))
        assert result.nav == nav
        assert result.capital_flows.size == 0
    stressed = run_financial_replay(replace(base, operations=operations, fx=(price(1), price(110)), marks=(price(110), price(5))))
    assert stressed.nav == 1004  # Spot +20 and actual linear hedge -20.
    np.testing.assert_array_equal(stressed.position_lots, [-2, 2])
