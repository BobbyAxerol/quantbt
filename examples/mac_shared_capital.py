"""Run with the installed QuantBT core and companion native wheel on synthetic data."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import (
    AccountSpec, AlphaSpec, CapitalIntent, ComponentRef, ComponentRegistration, ComponentRegistry, PortfolioMarket,
)
from quantbt.contracts.identity import AccountIdentityV1, IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile,
)
from quantbt.core.order_risk_observations import OrderRiskObservationPlanV2
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest


SYMBOLS = ("A", "B")
ALPHAS = ("trend", "reversion")
DECISIONS = (2, 12)


class OneOrder:
    def __init__(self, symbol):
        self.symbol = symbol
        self.submitted = False

    def on_order_event(self, context):
        if self.submitted or context.received_at != DECISIONS[self.symbol]:
            return
        order_id = 100 + self.symbol
        context.submit(OrderExecutionCommand(
            command_id=order_id, order_id=order_id, task_id=order_id, action="place",
            revision_id=1, account=0, symbol=self.symbol, side=(1, -1)[self.symbol],
            style="limit", price_ticks=100, tif="gtc", demand_unit="lots", demand_count=(2, 1)[self.symbol],
            reduce_only=False, post_only=False,
        ))
        self.submitted = True


class CapitalPolicy:
    def on_capital_frontier(self, context):
        if context.received_at == 2 and context.capital.claims["trend"] == 0:
            return (
                CapitalIntent("fund-trend", "grant", "trend", 360),
                CapitalIntent("excess-request", "grant", "reversion", 1001),
            )
        if (context.received_at == 12 and context.capital.claims["reversion"] == 0
                and context.resources.available_headroom >= 240):
            return (CapitalIntent("fund-reversion", "grant", "reversion", 240),)
        return ()


def market_inputs():
    age = 100
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=age),) * 2
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=age),)
    risk = RiskRequest(
        frame=RiskFrame(0, 0, fx, marks),
        profiles=(RiskProfile(
            account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=age,
            method="gross", collateral=(CollateralSchedule(0, (CollateralTier(None, 1.0),)),),
            margin=MarginParameters(0.2, 0.05),
        ),),
    )
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=2)
    orders = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=16, maximum_reports_per_order=32, maximum_commands_per_callback=4,
            submit_latency_ns=2, cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=3,
        ),
        instruments=tuple(OrderExecutionInstrument(
            symbol=symbol, definition_revision=1, kind="position", instrument=symbol,
            price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=10,
            minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=120,
            maker_fees=(fee,), taker_fees=(fee,),
        ) for symbol in range(2)),
        opportunities=tuple(OrderExecutionOpportunity(
            event_id=symbol + 1, source_id=10 + symbol, source_sequence=0, economic_at=at, available_at=at,
            received_at=at, liquidity_id=symbol + 1, symbol=symbol, side=side, price_ticks=100, lots=lots,
            role="taker", maximum_age_ns=0,
        ) for symbol, at, side, lots in ((0, 7, 1, 2), (1, 17, -1, 1))),
        decision_times=DECISIONS, initial_risk=risk, risk_observation_plan=OrderRiskObservationPlanV2(),
    )
    carry = CarryBundle((
        CarryEvent(31, "mark", (0, age), 22, 22, 41, 0, reference="110"),
        CarryEvent(32, "mark", (1, age), 22, 22, 42, 0, reference="90"),
    ))
    replay = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("1"),), instruments=(FinancialInstrument(0, "1"),) * 2,
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),), operations=(), as_of=30,
        reporting_currency=0, fx=fx, marks=marks, risk_request=replace(risk, frame=replace(risk.frame, as_of=30)),
        order_bundle=orders, carry_bundle=carry, retention="audit", admission="model_proposal",
        maximum_operations=128, observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(), capture_events=True),
    )
    audit = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=128, maximum_cash_postings=512, maximum_position_postings=512,
        maximum_state_cells=512, maximum_auxiliary_rows=2048,
    )
    envelope = FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(replay, audit_plan=audit))
    capabilities = tuple(sorted({*envelope.handshake.required_capabilities, "financial_stream_committed_risk_report_v1"}))
    envelope = replace(envelope, handshake=replace(envelope.handshake, required_capabilities=capabilities))
    instruments = tuple(InstrumentIdentityV1("modeled", "example", f"{symbol}-USD") for symbol in SYMBOLS)
    aliases = tuple(InstrumentAliasV1(symbol, instrument.key) for symbol, instrument in zip(SYMBOLS, instruments, strict=True))
    identities = IdentityRegistryV1((), instruments, aliases, (AccountIdentityV1("modeled", "example", "main", "physical"),))
    return PortfolioMarket(envelope, identities, SYMBOLS, decision_times_by_alpha=tuple(
        (alpha, (at,)) for alpha, at in zip(ALPHAS, DECISIONS, strict=True)
    ))


def main():
    digest = sha256(Path(__file__).read_bytes()).hexdigest()
    strategies = tuple(ComponentRef(f"example.{alpha}", "1", digest, {}) for alpha in ALPHAS)
    policy = ComponentRef("example.capital", "1", digest, {})
    registry = ComponentRegistry(tuple(
        ComponentRegistration("strategy", ref.ref, "1", digest, lambda params, n=n: OneOrder(n), {}, ("order", True, "receipt"))
        for n, ref in enumerate(strategies)
    ) + (ComponentRegistration("capital", policy.ref, "1", digest, lambda params: CapitalPolicy(), {}),))
    account = AccountSpec(
        "main", "rust", "native_currency_order_events_v1", "linear", "shared_cross", "USD", "1", "model_proposal", "gross",
    )
    alphas = tuple(AlphaSpec(alpha, (symbol,), ref, "order", True, "receipt")
                   for alpha, symbol, ref in zip(ALPHAS, SYMBOLS, strategies, strict=True))
    result = QuantBTEndpoint.alpha_portfolio(
        registry=registry, market=market_inputs(), account=account, initial_capital=1000,
        alphas=alphas, capital_policy=policy,
    ).backtest()
    balance, = result.native_result.financial_audit_page("account.terminal_balances", 0)["rows"]
    decisions = {row.action_key: row.status for row in result.capital_decisions}
    assert decisions["excess-request"] == "REJECTED"
    assert (balance["available"], balance["reserved"], result.nav) == (996, 0, 1026)
    assert result.capital.claims == {"trend": 360, "reversion": 240}
    assert result.capital.treasury == 400 and result.signed_attribution_residual == 0
    owners = {}
    for alpha, expected in zip(ALPHAS, ((-2, 20, 378), (-2, 10, 248)), strict=True):
        row = result.alpha(alpha)
        cash_pnl = row.realized_count - row.fee_count + row.funding_count
        attributed_nav = row.funded_claim_count + cash_pnl + row.unrealized
        assert (cash_pnl, row.unrealized, attributed_nav) == expected
        owners[alpha] = dict(claim_count=row.funded_claim_count, cash_pnl_count=cash_pnl, attributed_nav=attributed_nav)
    print(json.dumps(dict(cash_count=balance["available"], nav=result.nav, treasury_count=result.capital.treasury,
                          excess_request=decisions["excess-request"], alphas=owners), sort_keys=True))


if __name__ == "__main__":
    main()
