"""Family names certify an explicit supplied contract, not automatic strategies."""
from dataclasses import replace
import json

import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import ContractError
from .funding_calendar import calendar_expiry, carry_round_trip, partial_basket, stat_pair, PrefixRatioPolicy
from .receipt_options import option_request, receipt_request
from .support import balances, command, family_spec, run


@pytest.mark.parametrize("family,builder,nav,fills,facade", (
    ("basis", lambda: carry_round_trip(rate="0"), 991.8, 4, None),
    ("funding", carry_round_trip, 992.0, 4, None),
    ("spot_perp_cash_carry", lambda: carry_round_trip(financed=True), 988.0, 4, None),
    ("calendar_spread", lambda: calendar_expiry(roll=True, as_of=44), 1007.0, 4, None),
    ("index_basket", partial_basket, 149.2, 2, None),
    ("receipt_debt_hedge", lambda: receipt_request(pilot=True), 1045.846, 5, None),
    ("european_options_hedge", lambda: option_request(pilot=True), 999.8, 2, "options"),
))
def test_existing_facades_execute_declared_family_on_same_financial_owner(family, builder, nav, fills, facade):
    value = builder()
    result = run(value, family=family, facade=facade)
    baseline = run(value)
    assert result.nav == pytest.approx(nav, abs=1e-9)
    assert result.native.order_execution.original_fill_count == fills
    assert balances(result) == balances(baseline) and result.nav == baseline.nav
    assert result.summary()["family"]["family"] == family
    json.dumps(result.summary(), allow_nan=False)
    assert result.summary()["performance_status"] == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"


def test_stat_pair_public_facade_preserves_strategy_owned_prefix_ratio():
    policy = PrefixRatioPolicy()
    result = run(stat_pair(), family="stat_arb_pair", strategy=policy)
    assert result.nav == 997 and result.native.position_lots.tolist() == [3, -6]
    assert policy.selected == (4, 7, 8, -2)


@pytest.mark.parametrize("facade,extra", (("portfolio", {"initial_capital":1000}),
    ("options", {"settle_expired":True}), ("arbitrage", {"fee_rate":0})))
def test_family_factory_cannot_ignore_legacy_economics(facade, extra):
    value = option_request() if facade == "options" else carry_round_trip()
    spec = family_spec(value, "european_options_hedge" if facade == "options" else "funding")
    kwargs = dict(accounting_backend="native_currency_v1", backend="rust", **extra)
    with pytest.raises(ContractError, match="FAMILY_LEGACY_OVERRIDE"):
        if facade == "arbitrage":
            QuantBTEndpoint.arbitrage("funding", spec, **kwargs)
        else:
            getattr(QuantBTEndpoint, facade)(financial_family=spec, **kwargs)


def test_unknown_extra_funding_alias_is_not_dropped():
    from tests.test_q12105_funding_clock import _funding_package
    for backend in ("native_event", "native_vectorized"):
        with pytest.raises(KeyError, match="unknown symbol"):
            _funding_package(backend, {"CARRY-RENAMED":0.0, "TYPO":0.01})


@pytest.mark.parametrize("backend", ("native_event", "native_vectorized", "nautilus"))
def test_legacy_spot_credit_cannot_be_run_as_linear_pnl(backend):
    from tools.q121_baseline.repros import spec
    from quantbt.backends.linear_arbitrage_validation import validate_linear_arbitrage_spec
    with pytest.raises(ContractError, match="ARBITRAGE_NATIVE_CURRENCY_REQUIRED"):
        validate_linear_arbitrage_spec(spec("spot_short", borrow_rate=.365))
    endpoint = QuantBTEndpoint.arbitrage("spot_perp_cash_carry", spec("spot_short"), backend=backend)
    with pytest.raises(ContractError, match="ARBITRAGE_NATIVE_CURRENCY_REQUIRED"):
        endpoint.simulate(signal=[0, 1])


def test_callback_partition_guard_stops_before_submission():
    value = stat_pair()
    spec = family_spec(value)
    second = replace(spec.accounts[0], account=1,
        identity=replace(spec.accounts[0].identity, account="other"))
    spec = replace(spec, accounts=(*spec.accounts, second))
    value = replace(value, accounts=(0, 1))

    class BadPolicy:
        def on_order_event(self, context):
            context.submit(command(0, 0, 1, 1, account=1))

    endpoint = QuantBTEndpoint.portfolio(financial_family=spec, accounting_backend="native_currency_v1",
                                        input_mode="strategy", report_level="audit", backend="rust")
    with pytest.raises(ContractError, match="FAMILY_PARTITION") as failure:
        endpoint.simulate(financial_request=value, strategy=BadPolicy())
    assert failure.value.quantbt_financial_partial.order_execution.original_fill_count == 0
