"""Immediate native orders resolve only at their own arrival match."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from tests.liquidity_q12109.test_public_depth import fills, place, request

from .test_modeled_immediate_match_frontier import _fills, _quote, _request
from .test_modeled_opportunity_eligibility import _assert_books, _audited, _simulate
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


def spot_request(tif, replacement_price, *, horizon=12, declared_ack=False):
    submission = place(10, 2 if declared_ack else 4, price=100, tif=tif, lots=1)
    original = request((), (submission,))
    acknowledgment = None
    if declared_ack:
        response = OrderBusinessResponse(event_id=60, source_id=60, source_sequence=0, economic_at=3,
            effective_at=4, available_at=4, received_at=7, microstep=1,
            command_id=10, order_id=10, revision_id=1, outcome="place_accepted")
        acknowledgment = OrderBusinessResponsePlan(responses=(response,))
    replacement = () if replacement_price is None else (
        _quote(2, 4, 1, 1, replacement_price, microstep=2),
    )
    bundle = replace(original.order_bundle, liquidity_bundle=None, business_response_plan=acknowledgment,
        opportunities=(_quote(1, 4, 1, 1, 100), *replacement))
    return _audited(replace(original, order_bundle=bundle, accounts=(0, 1),
        opening_balances=(*original.opening_balances, (1, 0, (20000, 0, 0, 0, 0, 0, 0)))), horizon)


@pytest.mark.parametrize("tif", ["ioc", "fok"])
@pytest.mark.parametrize("replacement", [None, 101, 99], ids=["original", "withdrawal", "better"])
@pytest.mark.parametrize("declared_ack", [False, True], ids=["ordinary", "declared-ack"])
def test_spot_immediate_order_observes_replacement_at_its_own_match(tif, replacement, declared_ack):
    result = _simulate(spot_request(tif, replacement, declared_ack=declared_ack))
    if replacement == 99:
        assert fills(result) == [(10, 99, 1)]
        balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
        assert {(row["account"], row["currency"]): row["available"] for row in balances} == {
            (0, 0): 19901, (0, 1): 1, (1, 0): 20000,
        }
    else:
        _assert_books(result, [] if replacement == 101 else [(10, 0, 1)], 0)
    assert _order_state(result, 10)[1:3] == (0, "Terminal")
    if declared_ack:
        output = result.native.order_execution
        receipts = [(int(code[0]), *map(int, times)) for code, times in zip(
            output.report_codes.reshape(-1, 2), output.report_times.reshape(-1, 3), strict=True)
            if int(code[0]) in (1, 3, 7)]
        assert receipts == [(1, 4, 4, 7), (7 if replacement == 101 else 3, 4, 4, 7)]


def test_standing_order_books_at_exchange_time_with_later_client_receipt():
    data = spot_request("gtc", None).financial
    quote, = data.order_bundle.opportunities
    place_order, = data.order_bundle.scheduled_commands
    bundle = replace(data.order_bundle, opportunities=(replace(quote, received_at=7),),
        scheduled_commands=(replace(place_order, economic_at=2, available_at=2, received_at=2),))
    result = _simulate(FinancialExecutionRequestV1(financial=replace(data, order_bundle=bundle)))
    _assert_books(result, [(10, 0, 1)], 0)
    output = result.native.order_execution
    receipt = [tuple(map(int, times)) for code, times in zip(
        output.report_codes.reshape(-1, 2), output.report_times.reshape(-1, 3), strict=True)
        if int(code[0]) == 3]
    assert receipt == [(4, 4, 7)]


def hedge_request(cross, replacement_price, *, horizon=18):
    original = _request(cross, None, horizon=horizon)
    financial = original.financial
    profile = replace(financial.order_bundle.profile, submit_latency_ns=0)
    quotes = (_quote(1, 5, 1, 4, 100), _quote(2, 7, -1, 1, 100),
              _quote(4, 9, -1, 1, 50), _quote(5, 12, 1, 1, 60))
    if replacement_price is not None:
        quotes += (_quote(91, 9, -1, 1, replacement_price, microstep=2),)
    bundle = replace(financial.order_bundle, profile=profile,
                     opportunities=tuple(q for q in quotes if q.available_at <= horizon))
    return FinancialExecutionRequestV1(financial=replace(financial, order_bundle=bundle))


def assert_hedge_book(result, cross, replacement):
    expected = [(101, 0, 5, 4, "100"), (102, 1, 7, -1, "100")]
    price = 50 if replacement is None else replacement
    if price >= 48:
        expected.append((103, 0, 9, -1, str(price)))
    if cross:
        expected.append((104, 1, 12, 1, "60"))
    assert _fills(result) == expected
    assert _order_state(result, 103) == (int(price >= 48), 0, "Terminal", "None")
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert {(row["account"], row["currency"]): (row["available"], row["reserved"]) for row in balances} == {
        (0, 1): (177 if price < 48 else 76 + price, 0), (1, 0): (10, 0),
        (1, 1): (95 if cross else 56, 0),
    }
    positions = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert [(row["lots"], row["realized_native_count"]) for row in positions] == [
        (4, 0) if price < 48 else (3, price - 100), (0, 40) if cross else (-1, 0),
    ]
    fees = result.financial_audit_page("account.fees", 0)["rows"]
    assert [(row["currency"], row["count"]) for row in fees] == [(1, 1)] * len(expected)


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("replacement", [None, 45, 49], ids=["original", "withdrawal", "eligible"])
def test_maintenance_match_uses_the_quote_at_its_own_execution(cross, replacement):
    with NativeFinancialStreamSessionV2(hedge_request(cross, replacement)) as owner:
        _advance(owner)
        assert_hedge_book(owner.result(finalize=True), cross, replacement)
