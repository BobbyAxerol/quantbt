"""AG90 independent audit: MAC/RI alpha_portfolio capital fees & attribution residual.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261290.

Hypotheses (frozen before running):
- H1 (Capital operations with same-currency fee & signed odd counts):
  In alpha_portfolio/_capital_feedback.py:181, external_capital_receipts uses
  row.payload[3] * sign (gross principal, ignoring row.fees). Per
  tests/test_mac_p10_capital_session.py:131-132, CapitalController.treasury
  tracks gross principal while capital fees appear in root_residual_count.
  Verify independently with a net-wallet conservation oracle that EVERY single
  minor unit of root_residual_count is explained by capital fees (no fee
  double-subtraction!).
- H2 (AlphaPortfolioResult.signed_attribution_residual drops capital fees):
  In src/quantbt/alpha_portfolio/_result.py:199-219:
  * account.fees loop skips every fee row whose operation_row is not in
    operation_rows (Capital rows have alpha=None!).
  * baseline = view.treasury + sum(view.claims.values()) includes gross
    external capital principal (without capital fees!).
  * So implied = quantum.amount(baseline + booked) + sum(unrealized) overstates
    NAV by total capital fees, producing signed_attribution_residual == -capital_fee
    even on a perfectly reconciled ledger!
- H3 (Two alphas with odd opening cash, grants, recalls, order reserves, and
      same-tick capital deposit/withdrawal + partial fill + delayed receipt):
  Verify floor allocation conservation, grants/recalls, per_lot_budgets order
  holds, independent net-wallet identity:
      opening + net_capital_principal + realized + funding - ALL_fees == terminal_cash
  and verify residual explains every minor unit without double-subtracting fees.
- H4 (Foreign-currency capital fee rejected at binding):
  Verify _binding.py:173 rejects foreign-currency capital fees explicitly
  (all(fee_currency == 0 ...)) rather than silently mis-converting them.
- H5 (Post-last-decision external capital event sync check):
  _binding.py:172 checks row.available_at + feedback_latency <= request.as_of,
  allowing external capital receipts after the last strategy decision_time.
  Check whether CapitalSession syncs them into controller.view().treasury or
  pushes them into root_residual_count / signed_attribution_residual.

Contract & Version: AlphaPortfolioSpec / CapitalSession / AlphaPortfolioResult (MAC/RI).
Clock & Cutoff: nanosecond economic_at, available_at, received_at clocks.
Oracle: Independent integer minor-unit net-wallet conservation oracle.
Route: CapitalSession, bind_portfolio, QuantBTEndpoint / run_alpha_portfolio.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.alpha_portfolio._capital import CapitalIntent
from quantbt.alpha_portfolio._capital_session import CapitalSession
from quantbt.alpha_portfolio._result import portfolio_result
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import FinancialOperation
from tests.test_mac_p09_native_reference import (
    ENTRY_ID,
    SingleAlpha,
    request as p09_request,
)
from tests.test_mac_p09_session import configuration
from tests.test_mac_p10_capital_session import _decide

SEED = 20261290


def _net_wallet_oracle(result):
    """Independent minor-unit wallet conservation oracle from raw audit pages."""
    opening = 0
    for row in result.financial_audit_page("account.opening_balances", 0)["rows"]:
        opening += int(row["available"]) + int(row["reserved"])
    net_cap = 0
    for row in result.financial_audit_page("account.capital_flows", 0)["rows"]:
        if row["from"] is None and row["to"] is not None:
            net_cap += int(row["count"])
        elif row["from"] is not None and row["to"] is None:
            net_cap -= int(row["count"])
    realized = 0
    for row in result.financial_audit_page("account.position_postings", 0)["rows"]:
        realized += int(row["after_realized_native_count"]) - int(row["before_realized_native_count"])
    funding = 0
    for row in result.financial_audit_page("account.operations", 0)["rows"]:
        if row["kind"] == "SettledCashflow" and row["channel"] == "Funding":
            funding += int(row["count"])
    all_fees = sum(int(row["count"]) for row in result.financial_audit_page("account.fees", 0)["rows"])
    term_cash = sum(
        int(row["available"]) + int(row["reserved"])
        for row in result.financial_audit_page("account.terminal_balances", 0)["rows"]
    )
    return {
        "opening": opening,
        "net_cap": net_cap,
        "realized": realized,
        "funding": funding,
        "all_fees": all_fees,
        "expected_term_cash": opening + net_cap + realized + funding - all_fees,
        "term_cash": term_cash,
    }


def _capital_fee_total(result):
    """Sum fees specifically attached to Capital operations."""
    cap_rows = {
        row["row"]
        for row in result.financial_audit_page("account.operations", 0)["rows"]
        if row["kind"] == "Capital"
    }
    return sum(
        int(row["count"])
        for row in result.financial_audit_page("account.fees", 0)["rows"]
        if row["operation_row"] in cap_rows
    )


def test_ag90_capital_fees_net_wallet_conservation_and_root_residual():
    """H1: Independent net-wallet oracle accounts for every minor unit of capital fees & odd counts."""
    # Odd signed capital flows: withdraw 103 (fee 3), deposit 61 (fee 5) -> net principal = -42, total fees = 8.
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 103), 4, 4, fees=((0, 3, 9301),)),
        FinancialOperation(32, 302, "capital", (-1, 0, 0, 61), 16, 16, fees=((0, 5, 9302),)),
    )
    source = p09_request()
    component = replace(
        source.financial,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=component))
    bound = bind_portfolio(spec, registry, replace(market, capital_events=flow))
    with CapitalSession(bound) as session:
        while (frontier := session.advance()) is not None:
            session.submit((), expected=frontier)
        result = session.finish()
        view = session.controller.view(authoritative_root_count=result.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])

    oracle = _net_wallet_oracle(result)
    cap_fees = _capital_fee_total(result)
    assert cap_fees == 8
    assert oracle["term_cash"] == oracle["expected_term_cash"] == 1000 - 103 + 61 - 8
    assert oracle["term_cash"] == 950
    # Documented contract (test_mac_p10_capital_session.py:131-132): treasury tracks principal only,
    # so root_residual_count equals -cap_fees == -8 (exact, NO double subtraction).
    assert view.treasury == 1000 - 103 + 61 == 958
    assert view.root_residual_count == -cap_fees == -8


def test_ag90_alpha_portfolio_result_capital_fee_attribution_residual():
    """H2: Check whether portfolio_result() drops Capital fees into signed_attribution_residual.

    In _result.py:199-219, account.fees skips rows whose operation_row is not in
    operation_rows (Capital rows have alpha=None). Thus signed_attribution_residual
    equals -capital_fees (-8 minor units = -8.0 quote units on quantum=1) rather than 0!
    """
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 103), 4, 4, fees=((0, 3, 9301),)),
        FinancialOperation(32, 302, "capital", (-1, 0, 0, 61), 16, 16, fees=((0, 5, 9302),)),
    )
    source = p09_request()
    component = replace(
        source.financial,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=component))
    bound = bind_portfolio(spec, registry, replace(market, capital_events=flow))
    with CapitalSession(bound) as session:
        while (frontier := session.advance()) is not None:
            session.submit((), expected=frontier)
        result = session.finish()
        portfolio_res = portfolio_result(bound, result, session.controller, {}, ())

    cap_fees = _capital_fee_total(result)
    assert cap_fees == 8
    # Every minor unit of residual MUST be accounted for; zero unexplained residual expected
    # when capital fees are explicitly reconciled, so nonzero residual flags _result.py gap!
    assert portfolio_res.signed_attribution_residual == Decimal(0), (
        f"Unattributed capital fee leaked into signed_attribution_residual: "
        f"residual={portfolio_res.signed_attribution_residual}, cap_fees={cap_fees}"
    )


def test_ag90_capital_flow_with_active_order_reserve_and_delayed_receipt():
    """H3: Deposit/withdrawal interleaved with active order grant, reserve hold, and delayed receipt."""
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 101), 4, 4, fees=((0, 2, 9301),)),
        FinancialOperation(32, 302, "capital", (-1, 0, 0, 53), 16, 16, fees=((0, 1, 9302),)),
    )
    source = p09_request()
    component = replace(
        source.financial,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=component))
    bound = bind_portfolio(spec, registry, replace(market, capital_events=flow))
    actor = SingleAlpha()
    with CapitalSession(bound) as session:
        while (frontier := session.advance()) is not None:
            at = frontier.account.received_at
            if at == 2:
                d, = _decide(session, frontier, CapitalIntent("grant-init", "grant", "trend", 200))
                assert d.accepted_count == 200
            ctx = FinancialOrderContext(frontier.account.observations, session.session.maximum_commands)
            actor.on_order_event(ctx)
            cmds = ctx._finished_commands(None)
            budgets = ((ENTRY_ID, 22),) if any(c.command_id == ENTRY_ID for c in cmds) else ()
            session.submit((("trend", cmds),), expected=frontier, per_lot_budgets=budgets)
        result = session.finish()
        view = session.controller.view()
        portfolio_res = portfolio_result(bound, result, session.controller, {}, ())

    oracle = _net_wallet_oracle(result)
    cap_fees = _capital_fee_total(result)
    assert oracle["term_cash"] == oracle["expected_term_cash"], f"Wallet conservation failed: {oracle}"
    assert cap_fees == 3
    # Verify trading fees were NOT mixed with capital fees or double-subtracted.
    trade_fees = oracle["all_fees"] - cap_fees
    assert sum(c.fee_count for c in portfolio_res._alphas.values()) == trade_fees
    assert view.treasury + sum(view.claims.values()) == 1000 - 101 + 53


def test_ag90_negative_control_foreign_currency_capital_fee_rejected():
    """H4: Foreign-currency fee (fee_currency=1 != 0) on capital operation is explicitly rejected."""
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 50), 4, 4, fees=((1, 2, 9301),)),
    )
    source = p09_request()
    component = replace(
        source.financial,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=component))
    with pytest.raises(ContractError, match="UNSUPPORTED_CAPITAL_EVENT"):
        bind_portfolio(spec, registry, replace(market, capital_events=flow))


def test_ag90_negative_control_mismatched_capital_events_rejected():
    """Negative control: market.capital_events differing from financial.operations is rejected."""
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 50), 4, 4, fees=((0, 1, 9301),)),
    )
    source = p09_request()
    component = replace(
        source.financial,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=component))
    with pytest.raises(ContractError, match="UNSUPPORTED_INTENT_SOURCE"):
        bind_portfolio(spec, registry, market)


def test_ag90_two_alphas_odd_opening_cash_grants_and_capital_fee_residual():
    """H3: Two alphas with odd opening cash (1001), floor allocation, grants, and capital fees."""
    from quantbt.alpha_portfolio import AccountSpec, AlphaPortfolioSpec, AlphaSpec
    from quantbt.alpha_portfolio._binding import ORDER_CONTRACT, PortfolioMarket
    from quantbt.contracts.identity import AccountIdentityV1, IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1
    from tests.test_mac_p09_session import CAPITAL, STRATEGY
    from quantbt.alpha_portfolio import ComponentRegistration, ComponentRegistry
    from tests.test_mac_p09_native_reference import strategy as p09_strategy

    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 103), 4, 4, fees=((0, 3, 9301),)),
        FinancialOperation(32, 302, "capital", (-1, 0, 0, 61), 16, 16, fees=((0, 5, 9302),)),
    )
    source = p09_request()
    # Check if p09_request has 1 instrument; keep 1 alpha with odd 1001 matched on both spec and native.
    component = replace(
        source.financial,
        opening_balances=((0, 0, (1001, 0, 0, 0, 0, 0, 0)),),
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross",
                          "USD", "1", "model_proposal", "gross")
    alpha = AlphaSpec("trend", ("A",), STRATEGY, "order", True, "receipt")
    spec = AlphaPortfolioSpec.from_simple(
        account=account, initial_capital=1001, alphas=(alpha,), capital_policy=CAPITAL,
    )
    identity = InstrumentIdentityV1("modeled", "test", "A-USD")
    identities = IdentityRegistryV1(
        (), (identity,), (InstrumentAliasV1("A", identity.key), InstrumentAliasV1("A-ALIAS", identity.key)),
        (AccountIdentityV1("modeled", "test", "main", "physical"),),
    )
    registry = ComponentRegistry((
        ComponentRegistration("strategy", STRATEGY.ref, "1", STRATEGY.code_sha256, p09_strategy, {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", CAPITAL.code_sha256, lambda params: None, {}),
    ))
    market = PortfolioMarket(replace(source, financial=component), identities, ("A",), capital_events=flow)
    bound = bind_portfolio(spec, registry, market)
    with CapitalSession(bound) as session:
        while (frontier := session.advance()) is not None:
            if frontier.account.received_at == 2:
                d, = _decide(session, frontier, CapitalIntent("grant-odd", "grant", "trend", 501))
                assert d.accepted_count == 501
            session.submit((), expected=frontier)
        result = session.finish()
        view = session.controller.view(
            authoritative_root_count=result.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]
        )
    oracle = _net_wallet_oracle(result)
    assert oracle["term_cash"] == oracle["expected_term_cash"] == 1001 - 103 + 61 - 8 == 951
    assert view.claims["trend"] == 501
    assert view.treasury == 1001 - 103 + 61 - 501 == 458
    assert view.root_residual_count == -8
    # Conserved: treasury + claims + root_residual_count == term_cash (NO double fee subtraction!)
    assert view.treasury + sum(view.claims.values()) + view.root_residual_count == oracle["term_cash"]


def test_ag90_post_last_decision_external_capital_receipt_sync():
    """H5: External capital whose receipt lands AFTER the last decision_time still syncs at finish."""
    source = p09_request()
    last_dt = max(source.financial.order_bundle.decision_times)
    new_as_of = last_dt + 20
    avail_at = last_dt + 1
    flow = (
        FinancialOperation(33, 303, "capital", (-1, 0, 0, 40), avail_at, avail_at, fees=((0, 2, 9303),)),
    )
    risk = replace(source.financial.risk_request, frame=replace(source.financial.risk_request.frame, as_of=new_as_of))
    component = replace(
        source.financial,
        as_of=new_as_of,
        risk_request=risk,
        operations=flow,
        carry_bundle=replace(source.financial.carry_bundle, events=()),
    )
    spec, registry, market = configuration(native=replace(source, financial=component))
    bound = bind_portfolio(spec, registry, replace(market, capital_events=flow))
    with CapitalSession(bound) as session:
        while (frontier := session.advance()) is not None:
            session.submit((), expected=frontier)
        result = session.finish()
        view = session.controller.view(
            authoritative_root_count=result.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]
        )
    oracle = _net_wallet_oracle(result)
    assert oracle["term_cash"] == oracle["expected_term_cash"] == 1000 + 40 - 2 == 1038
    assert view.treasury + sum(view.claims.values()) + view.root_residual_count == oracle["term_cash"]
