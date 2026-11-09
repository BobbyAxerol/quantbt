"""Literal NAV/reservation values and explicit stale/future observation failures."""
from dataclasses import replace
from fractions import Fraction

import pytest

from tools.q121_runtime.spot164_math import Currency
from tools.q121_runtime.spot164_valuation import Fx, Wallet, nav


def test_basket_149_20_literal_includes_reserved_cash_exactly_once():
    cash, a, b = (Currency(n, ".01") for n in ("CASH", "A", "B"))
    wallets = (Wallet(cash, (2880, 4040, 0, 0, 0, 0, 0)),
               Wallet(a, (400, 0, 0, 0, 0, 0, 0)), Wallet(b, (200, 0, 0, 0, 0, 0, 0)))
    prices = tuple(Fx(c, str(v), 10, 11, 10) for c, v in ((cash, 1), (a, 10), (b, 20)))
    assert nav(wallets, prices, as_of=12) == Fraction("149.20")
    assert wallets[0].net_count == 6920  # Reservation isn't lost equity or fresh buying power.


def test_debt_claim_and_expense_are_signed_once_not_added_as_income():
    coin = Currency("C", ".01")
    wallet = Wallet(coin, (100, 20, 30, 40, 5, 7, 3))
    assert wallet.net_count == 109
    assert nav((wallet,), (Fx(coin, "2", 10, 10, 5),), as_of=12) == Fraction("2.18")


@pytest.mark.parametrize("economic,available,age,at", [(10, 11, 2, 10), (10, 10, 2, 13), (10, 10, 2, 9)])
def test_stale_future_or_not_yet_available_is_not_forward_filled(economic, available, age, at):
    coin = Currency("C", 1)
    with pytest.raises(ValueError, match="stale or future"):
        nav((Wallet(coin, (1, 0, 0, 0, 0, 0, 0)),), (Fx(coin, 1, economic, available, age),), as_of=at)


def test_missing_duplicate_or_conflicting_price_is_never_zero_or_peg():
    coin = Currency("C", ".01")
    wallet = Wallet(coin, (1, 0, 0, 0, 0, 0, 0))
    price = Fx(coin, "2", 10, 10, 2)
    for wallets, prices in (((wallet,), ()), ((wallet, wallet), (price,)),
                            ((wallet,), (price, price)), ((wallet,), (replace(price, currency=Currency("C", ".1")),))):
        with pytest.raises(ValueError):
            nav(wallets, prices, as_of=10)


@pytest.mark.parametrize("buckets", [(1,)*6, (-1, 0, 0, 0, 0, 0, 0), (True, 0, 0, 0, 0, 0, 0)])
def test_invalid_wallet_counts_are_not_coerced(buckets):
    with pytest.raises((ValueError, TypeError)):
        Wallet(Currency("C", 1), buckets)
