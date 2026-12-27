"""Retransmission while fills, fees and a funding fixing cross a pending edit."""

from dataclasses import replace
import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports

from .test_modeled_immediate_match_frontier import _command, _quote, _event
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_order_funding_collisions import restart


def retry(row, identity, at):
    return replace(
        row,
        event_id=identity,
        source_id=1000 + identity,
        economic_at=at,
        available_at=at,
        received_at=at,
    )


def book(side, clip, action, cut=40, *, repeat=True):
    order = _command(10, 1, 0, side, 5, 100)
    update = cancel(30, 10, 7)
    if action != "cancel":
        update = replace(
            update,
            command=OrderExecutionCommand(
                command_id=30,
                action="amend",
                order_id=10,
                revision_id=2,
                demand_unit="lots",
                demand_count=4 if action == "amend" else 1,
                price_ticks=100,
            ),
        )
    rows = (
        (
            order,
            retry(order, 50, 2),
            update,
            retry(update, 51, 8),
            retry(update, 52, 16),
        )
        if repeat
        else (order, update)
    )
    quotes = (
        _quote(1, 6, side, 1, 100),
        _quote(2, 9, side, clip, 100),
        _quote(3, 17, side, 5, 100),
    )
    events = (
        _event(501, 10, "funding_entitlement", (0, 0, 1 + clip), reference="100"),
        _event(
            502, 13, "funding_payment", (501,), rate="0.01", received=23, causes=(501,)
        ),
    )

    def prefix(seq):
        return tuple(row for row in seq if row.available_at <= cut)

    f = gross(
        prefix(rows),
        prefix(quotes),
        horizon=cut,
        fees=(
            OrderExecutionFee(
                currency=1, basis="quote_notional", rate="0.01", minimum_count=0
            ),
        ),
    ).financial
    b = f.order_bundle
    b = replace(
        b,
        profile=replace(
            b.profile,
            submit_latency_ns=3,
            amend_latency_ns=5,
            cancel_latency_ns=5,
            feedback_latency_ns=6,
        ),
    )
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=b, carry_bundle=CarryBundle(prefix(events)))
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("clip", [1, 2])
@pytest.mark.parametrize("action", ["cancel", "amend", "below_filled"])
@pytest.mark.parametrize("cut", [2, 5, 8, 11, 12, 15, 18, 22])
def test_retries_cannot_redirect_fills_or_reprice_funding(side, clip, action, cut):
    args = side, clip, action
    single = _simulate(book(*args, repeat=False))
    out = restart(book(*args, cut=cut), book(*args))
    assert reports(out) == reports(single)
    assert len(commands(out)) == 2
    fills = [row for row in reports(out) if row["report_kind"] == 3]
    fixing = 1 + clip
    total = {"cancel": fixing, "amend": 4, "below_filled": 5}[action]
    expected = [(6, 12, 10, 1), (9, 15, 10, 1)]
    if total > fixing:
        expected.append((17, 23, 30, 2) if action == "amend" else (17, 23, 10, 1))
    assert [
        (r["economic_at"], r["received_at"], r["command_id"], r["revision_id"])
        for r in fills
    ] == expected
    assert sum(out.native.order_execution.report_fee_counts.tolist()) == total
    (unit,) = out.native.risk_summary()["actual"]["units"]
    assert unit["position_lots"] == [[0, side * total]]
    assert unit["initial_margin"] == 20 * total
    assert balances(out)[0, 1][:2] == (20000 - total - side * fixing, 0)
    assert out.nav == 20000 - total - side * fixing
