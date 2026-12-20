"""Dual hedge inventory uses one minute of capacity and separate exit authorizations."""

from dataclasses import replace
import pytest

from tests.q12116 import test_hedge_bar1m_extension as h
from tests.q12116.test_oma_bar1m_multi_close import C4


def _case(first, second, path):
    root, market = h.bracket_case(path)
    bars = [row.to_dict() for row in market.execution_minutes.rows]
    bars[0]["payload"].update(
        open="100", high="125", low="60", close="100", volume=str(first)
    )
    bars[1]["payload"].update(
        open="100", high="100", low="100", close="100", volume=str(second)
    )
    return root, replace(
        market,
        execution_minutes=h.derivative_bundle(
            "shared-minute", (bars,), assets=h.ASSETS
        ),
    )


def _expected(path, first, second):
    # One-tick visits. A child cannot reuse its trigger cursor.
    e, s = h.ENTRY, h.SHORT_PARENT
    trades = [(e, 10, 100, h.C3)]
    if path == "OHLC":
        trades.extend([(e + 1, -4, 107, h.C3), (s, -5, 110, h.C3)])
        bought = min(first - 19, 5)
        sold = min(max(first - 24, 0), 6)
        if bought:
            trades.append((s + 1, bought, 119, h.C3))
        if sold:
            trades.append((e + 2, -sold, 79, h.C3))
        # At the next open the short stop (trigger 118) is older than
        # the long stop (80), even though it carries the larger ID.
        for order, side, left in ((s + 1, 1, 5 - bought), (e + 2, -1, 6 - sold)):
            take = min(second, left)
            if take:
                trades.append((order, take * side, 100, C4))
                second -= take
    else:
        trades.append((e + 1, -10, 79, h.C3))
        opened = min(5, first - 20)
        if opened:
            trades.append((s, -opened, 110, h.C3))
        if opened == 5:
            bought = min(5, first - 25)
            if bought:
                trades.append((s + 1, bought, 119, h.C3))
            if bought < 5:
                trades.append((s + 1, min(second, 5 - bought), 100, C4))
    return trades


@pytest.mark.parametrize("feedback", h.FEEDBACK_POLICIES)
@pytest.mark.parametrize("first", [20, 21, 24, 25, 29, 30])
@pytest.mark.parametrize("second", [1, 5, 10])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_independent_exits_compete_in_trigger_order(feedback, first, second, path):
    req, market = _case(first, second, path)
    plan = h.prepare_bar1m_close(req, market, feedback_policy=feedback)
    assert (
        h.BAR1M_DUAL_BRACKET_CAPABILITY in plan.request.handshake.required_capabilities
    )
    cut = h.C3 + 19
    with h.Bar1MCloseStreamV1(plan, horizon=cut) as warm:
        warm.drain(h.ObserveOnly())
        pkt = warm.checkpoint(caller_schema=h.CALLER, caller_state=b"both")
        warm.append(h.END, expected_generation=0)
        warm.drain(h.ObserveOnly())
        live = warm.result(finalize=True)
    cold, state = h.Bar1MCloseStreamV1.restore(
        plan,
        h.Bar1MCloseCheckpointV1.from_manifest(pkt.manifest(), pkt.packet),
        expected_sha256=pkt.fingerprint,
        caller_schema=h.CALLER,
    )
    assert state == b"both"
    with cold:
        cold.append(h.END, expected_generation=0)
        cold.drain(h.ObserveOnly())
        out = cold.result(finalize=True)
    assert h.facts(out) == h.facts(live)
    modeled = out.native.modeled_bar_path_fills_v1()
    assert modeled == live.native.modeled_bar_path_fills_v1()
    rows = h.fills(out)
    expected = _expected(path, first, second)
    assert [
        (
            r["order_id"],
            r["side"] * r["fill_delta_lots"],
            r["fill_price_ticks"],
            r["economic_at"],
        )
        for r in rows
    ] == expected
    assert all(r["received_at"] == r["economic_at"] + 20 for r in rows)
    parents = {
        r["order_id"]: r["report_id"]
        for r in rows
        if r["order_id"] in (h.ENTRY, h.SHORT_PARENT)
    }
    auth = {
        r["report_id"]: r["protection"]["authorization_report_id"]
        for r in modeled["rows"]
        if "protection" in r
    }
    inventory = {}  # No position record for a parent that never filled.
    cash = 1000
    for r, (oid, qty, price, _) in zip(rows, expected, strict=True):
        short = oid >= h.SHORT_PARENT
        parent = h.SHORT_PARENT if short else h.ENTRY
        if oid != parent:
            assert auth[r["report_id"]] == parents[parent]
            cash -= qty * (price - (110 if short else 100))
        cash -= 2
        leg = "short" if short else "long"
        inventory[leg] = inventory.get(leg, 0) + qty
    assert {
        r["position_side"]: r["lots"]
        for r in h._rows(out, "account.terminal_positions")
    } == inventory
    assert [r["count"] for r in h._rows(out, "account.fees")] == [2] * len(expected)
    assert (
        sum(
            r["available"] + r["reserved"]
            for r in h._rows(out, "account.terminal_balances")
        )
        == cash
    )
    # Both marks are 100. Each quote unit is worth two reporting units.
    assert out.nav == 2 * (cash - 10 * inventory.get("short", 0))


@pytest.mark.parametrize("side", [-1, 1])
def test_dual_bracket_requires_distinct_physical_sides(side):
    req, market = _case(30, 10, "OHLC")
    b = req.financial.order_bundle
    tasks = tuple(
        replace(t, template=replace(t.template, side=side))
        for t in b.algorithm_bundle.tasks
    )
    setup = h.hedge_order_sides(
        account=0,
        symbol=0,
        started_at=b.started_at,
        sides=(
            *(
                (t.template.order_id + i, "long" if side == 1 else "short")
                for t in tasks
                for i in range(t.maximum_actions)
            ),
            (h.REDUCTION, "long"),
        ),
    )
    body = replace(
        req.financial,
        carry_bundle=h.CarryBundle((setup,)),
        order_bundle=replace(
            b, algorithm_bundle=replace(b.algorithm_bundle, tasks=tasks)
        ),
    )
    with pytest.raises(
        ValueError,
        match="BAR1M bracket parent and child order IDs must bind their physical leg",
    ):
        bad = h.FinancialExecutionRequestV1(financial=body)
        h.prepare_bar1m_close(bad, market, feedback_policy=h.FEEDBACK_POLICIES[0])
