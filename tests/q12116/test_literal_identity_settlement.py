"""Paired original guide clauses, not independent examples relabeled as pairs."""
from dataclasses import replace
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.order_execution import OrderExecutionScheduledCommand
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile
from tests.families_q12112.support import command, family_spec, opportunity, price, request, spot


def identity_plan(renamed):
    definitions = (spot(0, 1, 0), spot(1, 2, 0),
        replace(spot(2, 1, 2), price_quantum="0.01"))
    commands = (command(0, 0, 1, 10, price=100), command(1, 1, 1, 20, price=200),
        command(2, 2, -1, 10, price=50))
    base = request((), definitions, (opportunity(0, 0, 1, 2, 100, 10),
        opportunity(1, 1, 1, 4, 200, 20), opportunity(2, 2, -1, 6, 50, 10)),
        cash=2_000_000, fx=(price(1), price(100), price(200)))
    scheduled = tuple(OrderExecutionScheduledCommand(command=value,
        event_id=100 + index, source_id=1, source_sequence=index,
        economic_at=2 * index + 1, available_at=2 * index + 1, received_at=2 * index + 1)
        for index, value in enumerate(commands))
    base = replace(base, order_bundle=replace(base.order_bundle, scheduled_commands=scheduled))
    family = family_spec(base)
    if renamed:
        family = replace(family,
            assets=tuple(replace(row, identity=replace(row.identity,
                issuer="renamed-issuer", network="renamed-network", native_asset_id=f"NEW-ASSET-{row.currency}"))
                for row in family.assets),
            accounts=tuple(replace(row, identity=replace(row.identity, venue="renamed-venue",
                legal_entity="renamed-entity", account="renamed-wallet", subaccount="renamed-sub"))
                for row in family.accounts),
            instruments=tuple(replace(row, alias=f"NEW-ALIAS-{row.definition.symbol}",
                identity=replace(row.identity, venue="renamed-venue", legal_entity="renamed-entity",
                    product_id=f"NEW-PRODUCT-{row.definition.symbol}")) for row in family.instruments))
    return dict(name="identity-renamed" if renamed else "identity-original", request=base,
        factory="portfolio", kwargs=dict(financial_family=family, backend="rust", input_mode="orders",
            accounting_backend="native_currency_v1", report_level="audit"))


def settlement_plan(inverse):
    settlement = int(inverse)
    quantum = "0.000000000001" if inverse else "0.01"
    profile = ProductProfile(0, "inverse_future" if inverse else "linear_future", 0,
        settlement, 19, 20, 20, 20, 25)
    products = (ProductEvent(1000, "definition", (), 0, 0, 1, 0, profile=profile),
        ProductEvent(1001, "fixing", (0, 10, 10, 0), 10, 10, 1, 1, value="110"),
        ProductEvent(1002, "variation", (0, 0, 1001, 0), 10, 10, 1, 2))
    observations = (CarryEvent(9000, "fx", (1, 100), 10, 10, 9, 0, reference="110", received_at=10),
        CarryEvent(9001, "mark", (0, 100), 10, 10, 9, 1, reference="110", received_at=10))
    base = FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.000000000001")),
        operations=(), as_of=10, reporting_currency=0, fx=(price(1), price(100)),
        instruments=(FinancialInstrument(settlement, "1", multiplier="100" if inverse else "1",
            product="inverse" if inverse else "linear"),),
        opening_balances=((0, settlement, (10_000_000_000_000 if inverse else 100_000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100., 0),), marks=(price(100),),
        carry_bundle=CarryBundle(observations), product_bundle=ProductBundle(products), retention="audit")
    return dict(name="settlement-inverse" if inverse else "settlement-linear", request=base,
        factory="fill_replay", kwargs=dict(accounting_backend="native_currency_v1", report_level="audit"))


def plans():
    return [identity_plan(False), identity_plan(True), settlement_plan(False), settlement_plan(True)]


def execute(plan):
    endpoint = getattr(QuantBTEndpoint, plan["factory"])(**plan["kwargs"])
    return endpoint.simulate(financial_request=plan["request"])


def balances(result):
    return {tuple(map(int, key)): tuple(map(int, value)) for key, value in zip(
        result.native.balance_keys.reshape(-1, 2), result.native.balance_counts.reshape(-1, 7), strict=True)}


def normalized_native(native):
    from tools.q121_runtime.night168_consumer import full_value
    tree = full_value(native)
    assert not tree["native_capture_errors"]
    work = tree["native_fields"]["actual_work"]["native_fields"]
    # This counter names a process-local owner, not money, rules or execution.
    provenance = work.pop("account_owner")
    assert type(provenance) is int and provenance > 0
    return tree, provenance


def test_all_identity_domains_rename_without_economic_trace_change():
    first, second = identity_plan(False), identity_plan(True)
    assert first["request"] == second["request"]
    assert first["kwargs"]["financial_family"].fingerprint != second["kwargs"]["financial_family"].fingerprint
    a, b = execute(first), execute(second)
    for result in (a, b):
        assert result.nav == 20000
        assert balances(result)[(0, 0)][0] == 1_995_000
        assert balances(result)[(0, 1)][0] == 0
        assert balances(result)[(0, 2)][0] == 25
        assert result.native.order_execution.original_fill_count == 3
    left, owner_left = normalized_native(a.native)
    right, owner_right = normalized_native(b.native)
    assert owner_left != owner_right
    assert left == right
    assert a.metadata["family_spec_digest"] != b.metadata["family_spec_digest"]


def test_same_move_linear_and_inverse_settle_in_respective_currencies():
    linear, inverse = [execute(settlement_plan(value)) for value in (False, True)]
    inverse_cash_pnl = Fraction(100) * (Fraction(1, 100) - Fraction(1, 110))
    count = int((Decimal(inverse_cash_pnl.numerator) / Decimal(inverse_cash_pnl.denominator)
        / Decimal("0.000000000001")).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    assert count == 90_909_090_909
    assert balances(linear)[(0, 0)][0] == 101_000
    assert balances(inverse)[(0, 1)][0] == 10_000_000_000_000 + count
    assert linear.nav == 1010
    assert inverse.nav == pytest.approx(1110, abs=1e-8)
    for result in (linear, inverse):
        assert result.native.status == "COMPLETE"
        assert result.native.position_lots.tolist() == [1]
        assert result.native.position_basis.tolist() == [110]
        assert result.native.product_trade_basis.tolist() == [100]
    assert float(inverse_cash_pnl * 110) == 10
    assert inverse.nav - 1000 - 10 == pytest.approx(100, abs=1e-8)


def test_fixture_preflight_is_not_an_execution():
    roster = plans()
    assert len(roster) == len({row["name"] for row in roster}) == 4
    a, b, linear, inverse = roster
    assert a["request"] == b["request"]
    assert [row.definition for row in a["kwargs"]["financial_family"].instruments] == [
        row.definition for row in b["kwargs"]["financial_family"].instruments]
    assert all(getattr(a["kwargs"]["financial_family"], domain) != getattr(b["kwargs"]["financial_family"], domain)
        for domain in ("assets", "accounts", "instruments"))
    assert linear["request"].instruments[0].product == "linear"
    assert inverse["request"].instruments[0].product == "inverse"
    assert linear["request"].instruments[0].settlement != inverse["request"].instruments[0].settlement
    assert all(event.available_at <= row["request"].as_of for row in (linear, inverse)
        for event in row["request"].carry_bundle.events)
    assert all(np.isfinite(value) for value in (1., 100., 110., 200.))
