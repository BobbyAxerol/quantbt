"""Public C1.1 oracles for signal, arrival, native matching and feedback."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MCloseInputsV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row, tapes
from tests.liquidity_q12109.test_public_depth import place, request


C2 = 2 * MINUTE
C3 = 3 * MINUTE
ASSETS = ("ETH", "SYNTH_QUOTE")


def market_inputs(*, close="101", volume="3", participation=1_000_000, assets=ASSETS,
                  clock_role="execution_observation", role="trade_price"):
    parent, past_minutes, span = tapes(2)
    parent["payload"].update(open="110", high="110", low="110", close="110")
    for trade in past_minutes:
        trade["payload"].update(open="100", high="100", low="100", close="100", volume="50")
    suffix = row("trade-2", START+C2, START+C3, START+C3+1, price=close, volume=volume,
                 clock_role=clock_role, role=role)
    return Bar1MCloseInputsV1(parent_source=bundle("parent", ([parent],)),
        parent_minutes=bundle("history", (past_minutes,)),
        execution_minutes=bundle("execution", ([suffix],), assets=assets), parent_interval=span,
        instrument_id="ETH", base_asset_id=ASSETS[0], quote_asset_id=ASSETS[1], clock_origin_ns=START,
        participation_ppm=participation, parent_receipt_ns=START+C2, market_receipt_delay_ns=20)


def spot_request():
    seed = request((), (), decisions=(C2-1, C3+19), balances=20_000, feedback_latency=1)
    orders = replace(seed.order_bundle, profile=replace(seed.order_bundle.profile, submit_latency_ns=1),
                     liquidity_bundle=None)
    return FinancialExecutionRequestV1(financial=audited(replace(seed, as_of=C3+100, order_bundle=orders,
        fx=tuple(replace(price, maximum_age_ns=C3+100) for price in seed.fx))))


def endpoint():
    return QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit",
                                       accounting_backend="native_currency_v1")


class Actor:
    def __init__(self, tif="gtc"):
        self.trace = []
        self.submitted = False
        self.tif = tif

    def on_order_event(self, context):
        signal = context.parent_bar_close("ETH")
        self.trace.append((context.received_at, None if signal is None else signal.selected.value,
                           context.known_balance_count(0, 1)))
        if signal is not None and not self.submitted:
            context.submit(place(30, 0, price=101, lots=3, tif=self.tif).command)
            self.submitted = True


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
@pytest.mark.parametrize("volume,participation,lots", [("3", 1_000_000, 3), ("3", 100_000, 0), ("0", 1_000_000, 0)])
def test_public_parent_close_binds_native_next_minute_and_receipt(feedback_policy, volume, participation, lots):
    actor = Actor()
    outcome = endpoint().simulate(financial_request=spot_request(), strategy=actor,
        feedback_policy=feedback_policy, market_inputs=market_inputs(volume=volume, participation=participation))
    assert [row[:2] for row in actor.trace if row[1] is not None] == [(C2, Decimal("110"))]
    assert next(row for row in actor.trace if row[0] == C2-1)[1] is None
    assert next(row for row in actor.trace if row[0] == C3+19)[2] in (0, None)
    command, = [value for value in commands(outcome) if value["order_id"] == 30]
    assert command["requested_at"] == C2
    accepted, = [value for value in reports(outcome) if value["report_kind"] == 1]
    assert (accepted["economic_at"], accepted["available_at"]) == (C2+1, C2+1)
    fills = [(r["economic_at"], r["received_at"], r["fill_price_ticks"], r["fill_delta_lots"])
             for r in reports(outcome) if r["report_kind"] == 3]
    assert fills == ([(C3, C3+20, 101, lots)] if lots else [])
    assert outcome.nav == 20_000-lots
    assert sum(balances(outcome)[(0, 0)][:3]) == 20_000-101*lots
    assert outcome.metadata["bar1m_close_v1"]["parent_close_utc_ns"] == START+C2
    assert outcome.metadata["execution_plan"]["account_model"] == "native_currency_cash_spot"


@pytest.mark.parametrize("tif", ("ioc", "fok"))
def test_public_short_lived_orders_cannot_use_past_or_future_trade_minute(tif):
    result = endpoint().simulate(financial_request=spot_request(), strategy=Actor(tif),
        market_inputs=market_inputs(), feedback_policy="SEQUENTIAL_FEEDBACK")
    assert result.native.order_execution.original_fill_count == 0
    assert result.nav == 20_000


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_future_execution_revision_cannot_change_received_parent_or_prefix(feedback_policy):
    outputs = []
    for price in ("100", "101"):
        actor = Actor()
        result = endpoint().simulate(financial_request=spot_request(), strategy=actor,
            feedback_policy=feedback_policy, market_inputs=market_inputs(close=price))
        outputs.append((actor.trace, result))
    (first_trace, first), (next_trace, revised) = outputs
    assert [row for row in first_trace if row[0] < C3+20] == [row for row in next_trace if row[0] < C3+20]
    assert first.metadata["information_snapshot_fingerprint"] == revised.metadata["information_snapshot_fingerprint"]
    assert first.metadata["execution_plan"]["plan_fingerprint"] != revised.metadata["execution_plan"]["plan_fingerprint"]
    assert (first.nav, revised.nav) == (20_000, 19_997)


def test_future_parent_revision_is_not_in_callback_information_identity():
    inputs = market_inputs()
    parent, _, _ = tapes(2)
    parent["effective_to_ns"] = START+C3+MINUTE
    identities = []
    for price in ("111", "112"):
        future_close = START+C3+MINUTE
        future = row("future-parent", START+C2, future_close, future_close+1,
                     clock_role="strategy_information", price=price)
        scenario = replace(inputs, parent_source=bundle("parent", ([parent, future],)))
        actor = Actor()
        result = endpoint().simulate(financial_request=spot_request(), strategy=actor,
            feedback_policy="SEALED_BATCH_FEEDBACK", market_inputs=scenario)
        identities.append((actor.trace, result.metadata["information_snapshot_fingerprint"],
                           result.metadata["execution_plan"]["plan_fingerprint"]))
    assert identities[0][:2] == identities[1][:2]
    assert identities[0][2] != identities[1][2]


@pytest.mark.parametrize("options,code", [({"assets": ("BTC", "SYNTH_QUOTE")}, "MARKET_ASSET_MISMATCH"),
    ({"clock_role": "strategy_information"}, "UNSUPPORTED_BAR_CLOSE_AVAILABILITY"),
    ({"role": "mark_price"}, "MINUTE_ROLE_NOT_REQUESTED"), ({"close": "101.5"}, "BAR1M_OFF_GRID")])
def test_public_bar1m_refuses_wrong_asset_role_or_grid_before_native(options, code, monkeypatch):
    def unexpected(_):
        pytest.fail("invalid market inputs reached native")

    monkeypatch.setattr("quantbt.backends.financial_order_adapter.native_financial_module", unexpected)
    with pytest.raises(ContractError, match=code):
        endpoint().simulate(financial_request=spot_request(), strategy=Actor(),
            feedback_policy="SEQUENTIAL_FEEDBACK", market_inputs=market_inputs(**options))


@pytest.mark.parametrize("late,code", ((True, "MINUTE_UNAVAILABLE"), (False, "MINUTE_COVERAGE_GAP")))
def test_execution_observation_must_cover_the_next_minute_at_its_close(late, code):
    close = START+C3 if late else START+C3+MINUTE
    observed = row("next", close-MINUTE, close, close+6, price="101", volume="3")
    observations = [observed]
    if late:
        observed.update(known_ns=close+5, available_ns=close+5, effective_from_ns=close+5)
        observations.insert(0, row("coverage", close-2*MINUTE, close-MINUTE, close+5, volume="0"))
    future = bundle("test-suffix", (observations,), assets=ASSETS)
    with pytest.raises(ContractError, match=code):
        endpoint().simulate(financial_request=spot_request(), strategy=Actor(),
            feedback_policy="SEQUENTIAL_FEEDBACK", market_inputs=replace(market_inputs(), execution_minutes=future))


def test_omitting_market_inputs_preserves_original_financial_route():
    actor = Actor()
    result = endpoint().simulate(financial_request=spot_request(), strategy=actor,
        feedback_policy="SEQUENTIAL_FEEDBACK")
    assert not actor.submitted and result.nav == 20_000
    assert "bar1m_close_v1" not in result.metadata
