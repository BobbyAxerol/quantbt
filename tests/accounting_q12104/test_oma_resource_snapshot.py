from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import MarginParameters
from tests.accounting_q12104.test_public_observation_history import request as priced_account
from tests.q12116.test_recorded_gross_margin_native import request as risk_request, simulate as simulate_risk


def endpoint():
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")


def snapshot_at(result, account, time):
    history = result.observation_history
    index, = (i for i, kind in enumerate(history.buffers["kinds"])
              if kind == 4 and history.buffers["clocks"][i, 0] == time)
    return result.resource_snapshot(account=account, observation=index)


def test_cash_hold_and_release_are_nav_neutral_and_scoped_to_the_owner(monkeypatch):
    request = FinancialReplayRequest((0, 51), (FinancialCurrency("1"),), (
        FinancialOperation(1, 1, "reserve", (0, 90, 10, 0), 1, 1, resources=((0, 5000),)),
        FinancialOperation(2, 2, "release", (90,), 3, 4),
    ), 5, 0, (FinancialPrice(1., 0, 0, maximum_age_ns=10),),
        opening_balances=((0, 0, (20000, 0, 0, 0, 0, 0, 0)), (51, 0, (5000, 0, 1000, 0, 0, 0, 0))),
        retention="audit", observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(0, 2, 3, 4)))
    result = endpoint().simulate(financial_request=request)
    def unexpected_replay(*args):
        pytest.fail("resource projection must read the original committed result")
    import quantbt.backends.financial_replay_adapter as adapter
    monkeypatch.setattr(adapter, "run_financial_replay", unexpected_replay)
    owner = [snapshot_at(result, 0, t) for t in (0, 2, 3, 4)]
    assert [(x.e_econ, x.wallets[0].available, x.wallets[0].reserved) for x in owner] == [
        (20000, 20000, 0), (20000, 15000, 5000), (20000, 15000, 5000), (20000, 20000, 0),
    ]
    assert len({x.fingerprint for x in owner}) == 4
    assert all(x.reporting_numeraire == "currency:0" and x.history_complete for x in owner)
    other = result.resource_snapshot(account=51)
    assert (other.account, other.e_econ, other.wallets[0].available, other.wallets[0].locked) == (51, 6000, 5000, 1000)
    assert other.withdrawable_status == "UNAVAILABLE_WITHOUT_QUALIFIED_WITHDRAWAL_POLICY"
    with pytest.raises(ContractError, match="RESOURCE_ACCOUNT_MISSING"):
        result.resource_snapshot(account=2)


def test_borrow_principal_accrual_and_payment_keep_exact_currency_lineage():
    ops = tuple(FinancialOperation(i, i, kind, (0, 1, count), i, i) for i, kind, count in (
        (1, "borrow", 100), (2, "accrue_interest", 5), (3, "pay_interest", 5),
    ))
    request = FinancialReplayRequest((0,), (FinancialCurrency("1"), FinancialCurrency("1", principal_limit=100)),
        ops, 4, 0, (FinancialPrice(1., 0, 0, maximum_age_ns=10), FinancialPrice(2., 0, 0, maximum_age_ns=10)),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),), retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(0, 1, 2, 3)))
    result = endpoint().simulate(financial_request=request)
    states = [snapshot_at(result, 0, time) for time in (0, 1, 2, 3)]
    assert [state.e_econ for state in states] == [1000, 1000, 990, 990]
    base = [next(row for row in state.wallets if row.currency == 1) for state in states[1:]]
    assert [(row.available, row.principal, row.interest) for row in base] == [(100, 100, 0), (100, 100, 5), (95, 100, 0)]
    assert [row.quantum for row in base] == ["1"] * 3
    assert all(state.potential_credit_status == "UNAVAILABLE_WITHOUT_QUALIFIED_CREDIT_POLICY" for state in states)


@pytest.mark.parametrize("haircut,collateral", [(0.8, 800.), (0.5, 500.)])
def test_haircut_changes_native_eligibility_without_cash_or_pnl(haircut, collateral):
    request = FinancialReplayRequest((0,), (FinancialCurrency("1"), FinancialCurrency("1")),
        (), 1, 0, (FinancialPrice(1., 0, 0, maximum_age_ns=10), FinancialPrice(10., 0, 0, maximum_age_ns=10)),
        haircuts=(1., haircut), opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)),),
        retention="audit", observation_plan=FinancialObservationPlan(opening_at=0))
    result = endpoint().simulate(financial_request=request)
    snapshot = result.resource_snapshot(account=0)
    assert snapshot.e_econ == 1000.
    assert result.native.collateral_adjusted_value == collateral
    assert snapshot.wallets[0].available == 100 and result.native.posting_count == 0


def test_unavailable_mark_negative_equity_and_absent_history_are_separate():
    request = replace(priced_account(), operations=(), carry_bundle=None,
                      marks=(FinancialPrice(100., 0, 0, maximum_age_ns=5),))
    result = endpoint().simulate(financial_request=request).resource_snapshot(account=0)
    assert (result.e_econ, result.e_econ_status, result.wallets[0].available) == (None, "UNAVAILABLE", 1000)
    assert any("StaleMark" in issue for issue in result.valuation_issues)
    negative = replace(request, marks=(FinancialPrice(100., 0, 0, maximum_age_ns=100),),
                       opening_balances=((0, 0, (-200, 0, 0, 0, 0, 0, 0)),))
    snapshot = endpoint().simulate(financial_request=negative).resource_snapshot(account=0)
    assert (snapshot.e_econ, snapshot.e_econ_status, snapshot.wallets[0].available) == (-200., "NEGATIVE", -200)
    with pytest.raises(ContractError, match="RESOURCE_HISTORY_REQUIRED"):
        endpoint().simulate(financial_request=replace(negative, observation_plan=None)).resource_snapshot(account=0)


@pytest.mark.parametrize("law,stale,expected", [("isolated", False, "QUALIFIED_PHYSICAL_GROSS"),
    ("cross", False, "POOL_REQUIREMENTS_ARE_SEPARATE"), ("isolated", True, "ACTUAL_GROSS_RISK_UNAVAILABLE")])
def test_terminal_resource_risk_uses_actual_native_scope_and_price_clock(law, stale, expected):
    component = risk_request(law, 2, stale=stale).financial
    request = FinancialExecutionRequestV1(financial=replace(component,
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(5, 10))))
    result = simulate_risk(request)
    early = result.resource_snapshot(account=0, observation=0, include_risk=True)
    last = result.resource_snapshot(account=0, include_risk=True)
    assert early.risk.status == "TERMINAL_ACTUAL_RISK_REQUIRED" and early.risk.e_liq is None
    assert last.risk.status == expected and last.risk.profile_revision == 1
    assert last.wallets[0].available == 128 and last.wallets[0].currency == 1
    if law == "cross":
        assert last.risk.margin_pool == 77 and last.risk.e_collateral == -36
        assert last.risk.e_admit is None and last.risk.liquidation_headroom is None
    elif stale:
        assert last.risk.e_liq is None and last.risk.liquidation_ratio is None
    else:
        assert last.e_econ == -36 and last.risk.e_collateral == -36
        assert (last.risk.e_admit, last.risk.e_liq, last.risk.initial_requirement,
                last.risk.maintenance_requirement, last.risk.liquidation_headroom) == (-36, -36, 18, 9, -45)
        assert last.risk.liquidation_ratio == -4 and last.risk.ratio_status == "VALID"


def test_zero_maintenance_is_a_distinct_ratio_case():
    component = risk_request("isolated", 2, stale=False).financial
    risk = component.order_bundle.initial_risk
    profiles = tuple(replace(item, margin=MarginParameters(0., 0.)) for item in risk.profiles)
    orders = replace(component.order_bundle, initial_risk=replace(risk, profiles=profiles))
    request = FinancialExecutionRequestV1(financial=replace(component, order_bundle=orders,
        observation_plan=FinancialObservationPlan(opening_at=0)))
    values = simulate_risk(request).resource_snapshot(account=1, include_risk=True).risk
    assert (values.e_liq, values.maintenance_requirement, values.liquidation_headroom) == (510, 0, 510)
    assert values.liquidation_ratio is None and values.ratio_status == "ZERO_REQUIREMENT"
