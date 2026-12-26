"""Firm package quotes bind execution prices, not a loan against later proceeds."""
from dataclasses import replace

import pytest

from quantbt.core.package_events import PackageQuote
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from tests.packages_q12111.test_public_packages import balances, command, instrument, request, rows, run


@pytest.mark.parametrize("policy", ["modeled_native_spread", "modeled_rfq"])
@pytest.mark.parametrize("sell_first", [False, True])
@pytest.mark.parametrize("units", [1, 2])
@pytest.mark.parametrize("funding", ["short", "exact", "inventory_short", "sale_funded"])
def test_firm_spot_quote_funds_whole_declared_prefix(policy, sell_first, units, funding):
    # The sell needs existing inventory. A two-unit parent must reserve
    # the full buy, even if a single unit would finance the next one.
    cash = {"short": 20 * units - 1, "exact": 20 * units,
            "inventory_short": 20 * units, "sale_funded": 1}[funding]
    stock = 3 * units - int(funding == "inventory_short")
    buy = PackageTrade(node_id=7, command=command(0, 0, 1, 2, price=10, tif="fok"))
    sell = PackageTrade(node_id=2, command=command(1, 1, -1, 3, price=8, tif="fok"))
    plan = PackagePlan(
        package_id=1, profile_revision=1, account=0, starts_at=10, deadline_at=90,
        policy=policy, locus="native", nodes=(sell, buy) if sell_first else (buy, sell),
        target_units=units, net_limit_count=-4, net_currency=0, fees_included=True,
    )
    quote = PackageQuote(
        event_id=80001, source_id=80001, source_sequence=0, economic_at=5,
        available_at=5, received_at=5, quote_id=77, profile_revision=1, account=0,
        package_id=1, firm=True, revoked=False, valid_until=80,
        minimum_units=units, maximum_units=units, net_currency=0, net_price_count=-4,
        fees_included=True, ratios=(-3, 2) if sell_first else (2, -3),
        prices=(8, 10) if sell_first else (10, 8), parent_fok=True,
    )
    zeros = (0,) * 6
    opening = ((0, 0, (cash, *zeros)), (0, 2, (stock, *zeros)))
    req = request((plan,), (instrument(0, 1, 0, ()), instrument(1, 2, 0, ())), (),
                  balances=opening, as_of=40)
    bundle = PackageExecutionBundle(plans=(plan,), quotes=(quote,))
    out = run(replace(req, order_bundle=replace(req.order_bundle, package_bundle=bundle)))
    expected = units if stock >= 3 * units and (sell_first or cash >= 20 * units) else 0
    parent, = rows(out.native.order_execution.packages, "package_values")
    assert parent["actual_matched_units"] == expected
    wallet = balances(out)
    assert wallet[(0, 0)][:2] == (cash + 4 * expected, 0)
    assert wallet.get((0, 1), (0, 0))[:2] == (2 * expected, 0)
    assert wallet[(0, 2)][:2] == (stock - 3 * expected, 0)
