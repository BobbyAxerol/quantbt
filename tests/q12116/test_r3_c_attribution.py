"""R3 native-currency and physical-account attribution witnesses."""

from dataclasses import replace
from decimal import Decimal, ROUND_HALF_EVEN

import pytest

from quantbt import OrderSide, QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice
from quantbt.core.risk import MarginParameters
from quantbt.diagnostics.apf.normalization import normalize
from tests.apf_q12113.fixtures import bundle, flow, flow_manifest, plan
from tests.carry_q12105.test_native_carry import DAY, event as carry_event, request as carry_request
from tests.products_q12106.test_public_product_runtime import (
    balances as product_balances,
    event as product_event,
    fixing,
    profile as product_profile,
    request as product_request,
)
from tests.risk_q12107.support import actual, balance, fill, profile, public, request, schedule
from .test_r3_b_chronology import FLAT, _command, _market, _run
from .test_strategy_margin_orchestration import inputs


def _replay(request):
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    return endpoint.simulate(financial_request=request)


def test_ex33_and_34_coherent_gross_margin_and_actual_hedge_removal():
    req = request(
        marks=(130., 130.),
        instruments=(FinancialInstrument(0, "1"), FinancialInstrument(0, "1")),
        opening_balances=(balance(available=200),),
        opening_positions=((0, 0, 4, 100., 0), (0, 1, -4, 100., 0)),
        profiles=(profile(margin=MarginParameters(.05, .01)),),
    )
    before, risk_before = public(req)
    after, risk_after = public(replace(req, operations=(fill(1, 1, 4, at_price=130),)))
    assert before.nav == after.nav == 200.
    hedge, remaining = actual(risk_before), actual(risk_after)
    assert (hedge["gross_exposure"], hedge["maintenance_margin"]) == pytest.approx((1040., 10.4))
    assert (remaining["gross_exposure"], remaining["maintenance_margin"]) == pytest.approx((520., 5.2))
    assert sum(lots for _, lots in hedge["position_lots"]) == 0
    assert sum(lots for _, lots in remaining["position_lots"]) == 4


def test_ex39_haircut_changes_collateral_without_changing_nav():
    result, risk = public(request(
        fx=(1., 100.), opening_balances=(balance(available=100), balance(currency=1, available=2)),
        profiles=(profile(currencies=2, collateral=(schedule(0), schedule(1, .8))),),
    ))
    assert result.nav == actual(risk)["nav"] == 300.
    assert actual(risk)["eligible_collateral"] == 260.
    assert result.native.posting_count == 0


def test_ex40_native_debt_interest_uses_the_available_fx_vintage():
    # One coin of principal with daily interest accrued in that coin.
    events = (
        carry_event(0, "borrow_terms", (0, 1, DAY, 0, 1_000_000, 0, 3 * DAY), 0, rate=".01"),
        carry_event(1, "accrue", (0, 1, 0), DAY),
    )
    req = carry_request(events, as_of=DAY,
        currencies=(FinancialCurrency(".01"), FinancialCurrency(".01", principal_limit=1_000_000)),
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=3 * DAY),
            FinancialPrice(120., DAY - 1, DAY, revision=2, maximum_age_ns=DAY)),
        opening_balances=((0, 1, (0, 0, 0, 100, 0, 0, 0)),))
    result = _replay(req)
    assert product_balances(result.native)[(0, 1)].tolist() == [0, 0, 0, 100, 1, 0, 0]
    assert result.nav == pytest.approx(-121.2)
    earlier = _replay(replace(req, fx=(req.fx[0], FinancialPrice(100., 0, 0, maximum_age_ns=2 * DAY))))
    assert earlier.nav == pytest.approx(-101.)
    assert earlier.native.balance_counts.tolist() == result.native.balance_counts.tolist()


def test_ex41_inverse_variation_posts_one_eleventh_coin_at_the_fixing():
    quantum = Decimal("0.000000000001")
    definition = product_profile("inverse_future", quote_currency=0, settlement_currency=1)
    events = (
        product_event(0, "definition", profile=definition), fixing(),
        product_event(2, "variation", (0, 0, 1001, 0), 10),
    )
    req = product_request(events,
        currencies=(FinancialCurrency(".01"), FinancialCurrency(str(quantum))),
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=100), FinancialPrice(110., 10, 10, maximum_age_ns=100)),
        instruments=(FinancialInstrument(1, "1", multiplier="100", product="inverse"),),
        opening_balances=((0, 1, (10**12, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100., 0),))
    result = _replay(req)
    expected = int((Decimal(1) / 11 / quantum).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    assert product_balances(result.native)[(0, 1)][0] == 10**12 + expected
    assert result.native.position_basis.tolist() == [110.]
    assert result.nav == pytest.approx(120.)


def test_ex42_option_premium_and_expiry_cash_are_separate_postings():
    events = (
        product_event(0, "definition", profile=product_profile("premium_call")),
        fixing(1, 20, "120", True, available=21),
        replace(product_event(2, "expiry", (0, 0, 1001, 1), 20), available_at=21),
        product_event(3, "payment", (1002, 12000), 25),
    )
    entry = FinancialOperation(50, 50, "position_fill", (0, 0, 2), 1, 1, price="10")
    req = product_request(events, as_of=25, operations=(entry,), opening_positions=(),
        instruments=(FinancialInstrument(0, "1", multiplier="3", product="premium", price_domain="nonnegative"),),
        marks=(FinancialPrice(20., 20, 21, maximum_age_ns=100),))
    pending = _replay(replace(req, as_of=21))
    paid = _replay(req)
    assert product_balances(pending.native)[(0, 0)].tolist() == [94000, 0, 0, 0, 0, 12000, 0]
    assert product_balances(paid.native)[(0, 0)].tolist() == [106000, 0, 0, 0, 0, 0, 0]
    assert pending.nav == paid.nav == 1060.
    assert paid.native.position_lots.tolist() == [0]


def test_ex43_borrow_and_repay_principal_leave_nav_and_external_flows_unchanged():
    borrow = FinancialOperation(1, 1, "borrow", (0, 0, 20000), DAY, DAY)
    repay = FinancialOperation(2, 2, "repay", (0, 0, 20000), 2 * DAY, 2 * DAY)
    req = carry_request(as_of=2 * DAY, opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),))
    for operations, cash, debt in (((), 100000, 0), ((borrow,), 120000, 20000),
                                  ((borrow, repay), 100000, 0)):
        result = _replay(replace(req, operations=operations))
        assert result.native.balance_counts.tolist() == [cash, 0, 0, debt, 0, 0, 0]
        assert result.nav == 1000.
        assert result.native.capital_flows.size == 0


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ex44_two_actual_wallets_and_pooled_owner_count_capital_once(backend):
    prototype, margin_plan, frame, commands = inputs()
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=prototype.config.execution_contract, input_mode="orders",
        backend=backend, profile="audit", initial_capital=1000., leverage=10.,
        qty_step=1., slippage_bps=0., fee_rate=0., use_funding=False,
    )
    alpha = frame.copy()
    beta = frame.copy()
    alpha.loc[frame.index[-1], ["open", "high", "low", "close"]] = 140.
    beta.loc[frame.index[-1], ["open", "high", "low", "close"]] = 85.
    beta_entry = replace(commands[0], symbol="B", strategy_id="beta", order_id="beta-entry")
    result = endpoint.simulate(
        data={"A": alpha, "B": beta}, symbols=["A", "B"], strategy_margin_plan=margin_plan,
        order_commands=(*commands, beta_entry),
    )
    assert [account.initial_capital for account in result.accounts] == [250., 750., 1000.]
    panel = result.equity_comparison()
    assert panel.iloc[0].to_dict() == {
        "isolated:alpha": 250., "isolated:beta": 750., "cross": 1000., "isolated_total": 1000.,
    }
    assert panel.iloc[-1].to_dict() == {
        "isolated:alpha": 290., "isolated:beta": 735., "cross": 1025., "isolated_total": 1025.,
    }
    assert [len(account.result.fills) for account in result.accounts] == [1, 1, 2]
    assert result.metadata["actual_physical_account_runs"] == 3
    inventory = result.accounts[2].result.metadata["strategy_inventory_v1"]
    assert inventory["quantity_reconciled"] and inventory["pnl_reconciled"]
    assert {row["strategy_id"]: row["net_pnl"] for row in inventory["rows"]} == {"alpha": 40., "beta": -15.}
    assert inventory["total_net_pnl"] == inventory["account_pnl"] == 25.


def test_ex45_twr_uses_external_flow_once_and_distinguishes_physical_growth():
    deposit = flow(0, 500., 1000., 1500.)
    deposit["sequence"] = 3
    result = normalize(bundle((1000., 1650.), meta=flow_manifest(), cashflows=[deposit]), plan()).data
    assert result["status"] == "SUPPORTED_RETURN"
    assert result["metrics"]["total_return"]["value"] == pytest.approx(.10)
    assert result["metrics"]["physical_funds_growth"]["value"] == pytest.approx(.65)


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_shared_netting_closes_the_command_owners_lots_before_other_owners(backend):
    frame = _market(FLAT, FLAT, (110, 110, 110, 110), (120, 120, 120, 120))
    orders = [
        _command(frame, 1, "alpha-open", strategy_id="alpha", qty=2.),
        _command(frame, 2, "beta-open", strategy_id="beta"),
        _command(frame, 3, "beta-close", strategy_id="beta", side=OrderSide.SELL, qty=2.),
    ]
    result = _run(frame, orders, 4, backend)
    assert [(f.order_id, f.signed_qty, f.price) for f in result.fills] == [
        ("alpha-open", 2., 100.), ("beta-open", 1., 110.), ("beta-close", -2., 120.),
    ]
    assert result.positions["Position_X"].tolist() == [0., 2., 3., 1.]
    inventory = result.metadata["strategy_inventory_v1"]
    assert {row["strategy_id"]: (row["quantity"], row["realized_pnl"], row["net_pnl"])
            for row in inventory["rows"]} == {"alpha": (1., 20., 40.), "beta": (0., 10., 10.)}
    assert inventory["total_net_pnl"] == result.equity.iloc[-1] - 1000. == 50.
