"""Independent regressions for AG89's immediate mandate and AG90's capital fees."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.alpha_portfolio._capital_session import CapitalSession
from quantbt.alpha_portfolio._result import portfolio_result
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_hedge_cross_pool import _wallets, pooled
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.test_mac_p09_native_reference import request
from tests.test_mac_p09_session import configuration


@pytest.mark.parametrize("cash", [(500,), (200, 300)])
def test_immediate_mandate_and_gtc_consume_only_two_lots(cash):
    base = _maintenance_case(
        "long",
        -1,
        65,
        60,
        at=14,
        horizon=40,
        feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    fin = pooled(base.financial, donor=cash[0])
    orders = fin.order_bundle

    def profiles(risk):
        root = risk.profiles[0]
        return replace(risk, profiles=tuple(replace(root, account=i) for i in accounts))

    accounts = (0, *range(7, 7 + len(cash)))
    donors = dict(zip(accounts[1:], cash, strict=True))
    opening = (
        fin.opening_balances[0],
        *((i, 0, (v, 0, 0, 0, 0, 0, 0)) for i, v in donors.items()),
    )
    orders = replace(
        orders,
        initial_risk=profiles(orders.initial_risk),
        profile=replace(orders.profile, submit_latency_ns=0),
    )
    result = run_hedge(
        FinancialExecutionRequestV1(
            financial=replace(
                fin,
                accounts=accounts,
                opening_balances=opening,
                risk_request=profiles(fin.risk_request),
                order_bundle=orders,
            )
        )
    )
    assert all(_wallets(result)[i] == value for i, value in donors.items())
    assert {301, 401} <= {row["order_id"] for row in reports(result)}
    assert [
        (row["order_id"], row["fill_delta_lots"], row["fill_price_ticks"])
        for row in fills(result)
        if row["economic_at"] == 14
    ] == [(401, 1, 65), (301, 1, 65)]
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["gross_exposure"] == 14 * 60
    assert pool["nav"] == 105 - 4 - 400 + 300 + 2 * (65 - 60)


@pytest.mark.parametrize(("deposit_fee", "withdrawal_fee"), [(3, 5), (3, 0), (0, 5)])
def test_capital_fee_is_booked_once_outside_alpha(deposit_fee, withdrawal_fee):
    flow = (
        FinancialOperation(
            31,
            301,
            "capital",
            (0, -1, 0, 103),
            4,
            4,
            fees=((0, deposit_fee, 9301),) if deposit_fee else (),
        ),
        FinancialOperation(
            32,
            302,
            "capital",
            (-1, 0, 0, 61),
            16,
            16,
            fees=((0, withdrawal_fee, 9302),) if withdrawal_fee else (),
        ),
    )
    source = request()
    financial = replace(
        source.financial,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=financial))
    bound = bind_portfolio(spec, registry, replace(market, capital_events=flow))
    with CapitalSession(bound) as session:
        while (frontier := session.advance()) is not None:
            session.submit((), expected=frontier)
        result = session.finish()
        view = portfolio_result(bound, result, session.controller, {}, ())
    fees = result.financial_audit_page("account.fees", 0)["rows"]
    assert sum(int(r["count"]) for r in fees) == deposit_fee + withdrawal_fee
    assert view.signed_attribution_residual == Decimal(0)
