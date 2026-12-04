"""Join due funding, maintenance and eligible quote execution on the native owner."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from tests.algorithms_q12110.test_q12110_public import commands, fills, reports
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_risk_actions import actual_health, long_request
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state


MARK, MARK_EVENT = 81, 100
ENTITLEMENT, PAYMENT = 101, 102
MAINTENANCE, ORDER = 103, 300
MAINTENANCE_AT, PAYMENT_RECEIPT = 5, 8
QUOTE, ARRIVAL, FILL_RECEIPT = 82, 7, 10
TERMINAL = 12
CALLER_SCHEMA = "quantbt.test.oma.joint-funding-risk.v1"
CALLER_STATE = b"same-mark-funding-and-native-maintenance"


def joint_request(horizon, *, funded, depth):
    request = long_request(horizon, MARK, funding_rate="0.002" if funded else None)
    component = request.financial
    carry = component.carry_bundle
    events = carry.events
    if horizon >= MAINTENANCE_AT:
        events += (maintenance_check(
            event_id=MAINTENANCE, source_id=1_000_103, source_sequence=0, at=MAINTENANCE_AT,
            account=0, symbol=0, order_id=ORDER, task_id=ORDER, command_id=ORDER,
            maximum_lots=10, limit_ticks=QUOTE, causes=(PAYMENT if funded else MARK_EVENT,),
        ),)
    opportunities = (_quote(1, ARRIVAL, -1, depth, QUOTE),) if depth and horizon >= ARRIVAL else ()
    return FinancialExecutionRequestV1(financial=replace(component,
        carry_bundle=replace(carry, events=events),
        order_bundle=replace(component.order_bundle, opportunities=opportunities),
    ))


def _rows(result, name):
    return result.financial_audit_page(name, 0)["rows"]


def _clock_events(result):
    limits = result.financial_audit_metadata()["page_limits"]
    page = result.native.financial_actual_clock_page_v2(
        "events", 0, limits["page_rows"], limits["maximum_page_cells"])
    assert page["next_start"] is None
    rows = page["rows"]
    keyed = {row["event_id"]: row for row in rows}
    assert len(keyed) == len(rows)
    return keyed


def _clock(row):
    return (row["economic_at"], row["available_at"], row["received_at"])


def _assert_funding(result, funded):
    clocks = _clock_events(result)
    assert _clock(clocks[MARK_EVENT]) == (3, 3, 3)
    assert _clock(clocks[MAINTENANCE]) == (MAINTENANCE_AT,) * 3
    assert clocks[MARK_EVENT]["dispatch_ordinal"] < clocks[MAINTENANCE]["dispatch_ordinal"]
    if funded:
        assert _rows(result, "carry.funding_payments") == [
            {"payment_id": PAYMENT, "entitlement": ENTITLEMENT, "amount": -2, "revision": 0},
        ]
        entitlement, = _rows(result, "carry.entitlements")
        assert (entitlement["entitlement_id"], entitlement["lots"], entitlement["paid"]) == (ENTITLEMENT, 10, True)
        assert _clock(clocks[ENTITLEMENT]) == (4, 4, 4)
        assert _clock(clocks[PAYMENT]) == (MAINTENANCE_AT, MAINTENANCE_AT, PAYMENT_RECEIPT)
        assert clocks[ENTITLEMENT]["dispatch_ordinal"] < clocks[PAYMENT]["dispatch_ordinal"]
        assert clocks[PAYMENT]["dispatch_ordinal"] < clocks[MAINTENANCE]["dispatch_ordinal"]
        funding_cash, = [row for row in _rows(result, "account.cash_postings")
                         if row["economic_at"] == MAINTENANCE_AT]
        assert (funding_cash["available_at"], funding_cash["currency"],
                funding_cash["before_count"], funding_cash["after_count"]) == (MAINTENANCE_AT, 1, 200, 198)
    else:
        assert ENTITLEMENT not in clocks and PAYMENT not in clocks
        assert _rows(result, "carry.entitlements") == _rows(result, "carry.funding_payments") == []


def _assert_terminal(result, *, funded, depth):
    _assert_funding(result, funded)
    position, = _rows(result, "account.terminal_positions")
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    assert cash["reserved"] == 0
    if not funded:
        assert commands(result) == reports(result) == _rows(result, "account.fees") == []
        assert (position["lots"], position["realized_native_count"], cash["available"]) == (10, 0, 200)
        assert actual_health(result) == pytest.approx((10, 8.1, 0))
        return

    command, = commands(result)
    assert (command["command_id"], command["order_id"], command["requested_at"],
            command["price_ticks"], command["demand_count"], command["reduce_only"]) == (
                ORDER, ORDER, MAINTENANCE_AT, QUOTE, 10, True)
    assert _order_state(result, ORDER)[:3] == (depth, 0, "Terminal")
    actual_fills = fills(result)
    if depth:
        fill, = actual_fills
        assert (fill["order_id"], fill["side"], fill["fill_price_ticks"], fill["fill_delta_lots"]) == (ORDER, -1, QUOTE, 4)
        assert _clock(fill) == (ARRIVAL, ARRIVAL, FILL_RECEIPT)
        fee, = _rows(result, "account.fees")
        assert (fee["currency"], fee["count"]) == (1, 2)
        # Liquidating four at 82 against basis 100 settles −72 with fee 2.
        # The remaining six are marked at 81, so 124 + 6 * (81 − 100) == 10.
        assert (position["lots"], position["realized_native_count"], cash["available"]) == (6, -72, 124)
        assert actual_health(result) == pytest.approx((10, 4.86, 0))
    else:
        assert actual_fills == _rows(result, "account.fees") == []
        assert (position["lots"], position["realized_native_count"], cash["available"]) == (10, 0, 198)
        assert actual_health(result) == pytest.approx((8, 8.1, .1))


@pytest.mark.parametrize("funded,depth", [(False, 4), (True, 4), (True, 0)],
                         ids=("healthy-with-depth", "funded-partial", "funded-zero-depth"))
def test_same_mark_funding_drives_maintenance_only_with_a_deficit(funded, depth):
    result = _simulate(joint_request(TERMINAL, funded=funded, depth=depth))
    _assert_terminal(result, funded=funded, depth=depth)


@pytest.mark.parametrize("cutoff,inherited", [(6, 0), (9, 1)],
                         ids=("before-arrival", "after-fill-before-receipt"))
def test_same_mark_funding_and_partial_maintenance_survive_restore(cutoff, inherited):
    root = joint_request(cutoff, funded=True, depth=4)
    with NativeFinancialStreamSessionV2(root) as owner:
        assert FILL_RECEIPT not in _advance(owner)
        assert len(fills(owner.result())) == inherited
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_STATE)

    final = joint_request(TERMINAL, funded=True, depth=4)
    owner, caller = NativeFinancialStreamSessionV2.restore(
        root, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA,
    )
    with owner:
        assert caller == CALLER_STATE
        owner.append(final, expected_generation=0)
        assert FILL_RECEIPT in _advance(owner)
        result = owner.result(finalize=True)
        work = owner.continuation_work()
        assert work["restored"] and work["inherited_nonzero_fills"] == inherited
        assert work["physical_suffix"].original_nonzero_fills == 1-inherited
    _assert_terminal(result, funded=True, depth=4)

    whole = _simulate(final)
    for page in ("account.terminal_balances", "account.terminal_positions", "account.fees", "carry.funding_payments"):
        assert _rows(result, page) == _rows(whole, page)
    assert fills(result) == fills(whole)
