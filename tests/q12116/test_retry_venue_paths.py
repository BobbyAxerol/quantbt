"""Order vs command identity across the three matching contracts."""

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, commands, fills

from . import test_g97_coordinated_orders as g
from . import test_oma_bar1m_lifecycle as m
from .test_oma_risk_recovery import cancel
from .test_r3_b_chronology import FLAT, _command, _market, _run
from .test_retry_modeled_settlement import retry


@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("at", [1, 2, 4])
@pytest.mark.parametrize("qty", [2, 3])
def test_candles_do_not_infer_a_retry_from_order_id(route, backend, version, at, qty):
    frame = _market(*[FLAT] * 6)
    rows = [_command(frame, 1, "A", qty=2), _command(frame, at, "A", qty=qty)]
    with pytest.raises(ValueError, match="unique|duplicate"):
        _run(frame, rows, version, backend, route=route, capacity=(0, 1, 2, 3, 5, 5))


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("scenario", ["partial", "after_effect"])
@pytest.mark.parametrize("at", [6, 8, 9, 11])
@pytest.mark.parametrize("price,size", [(112666, 65), (112674, 47)])
def test_post_only_print_during_retransmitted_cancel(
    feedback, scenario, at, price, size
):
    f = g._request(price, size, 88, scenario, close_extra=False).financial
    book = f.order_bundle
    liquidity = book.liquidity_bundle
    row = cancel(31, g.NEAR, at)

    class Observer:
        def on_order_event(self, ctx):
            return ()

    def execute(extra):
        b = replace(
            book,
            scheduled_commands=(*book.scheduled_commands, row, *extra),
            liquidity_bundle=replace(liquidity, events=liquidity.events[:2]),
        )
        req = FinancialExecutionRequestV1(financial=replace(f, order_bundle=b))
        return g._endpoint(req, Observer(), feedback)

    out = execute((retry(row, 701, at + 1), retry(row, 702, at + 5)))
    single = execute(())
    assert len(commands(out)) == 3
    assert g.reports(out) == g.reports(single)
    assert balances(out) == balances(single)
    qty = (20 if scenario == "partial" else size) if at + 3 > 10 else 0
    assert [
        (
            r["order_id"],
            r["command_id"],
            r["revision_id"],
            r["fill_price_ticks"],
            r["economic_at"],
            r["received_at"],
        )
        for r in fills(out)
    ] == ([(g.NEAR, g.NEAR, 1, price, 10, 12)] if qty else [])
    positions = out.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert sum(r["lots"] for r in positions) == -qty
    # Price tick and quantity lot both .01, fee .0002, cash atom 1e-8.
    # The far 88 lots still require the worst taker fee at the price ceiling.
    held = 88 * 200000 * 5
    assert balances(out)[0, 1][:2] == (10**12 - 2 * price * qty - held, held)


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("volume", [1, 2])
@pytest.mark.parametrize("at", [m.TOUCH, m.TOUCH + 1, m.LATE])
@pytest.mark.parametrize("action", ["amend", "cancel", "invalid"])
def test_sealed_minute_reports_the_command_that_owned_the_touch(
    feedback, volume, at, action
):
    update = (
        cancel(m.UPDATE, m.ORDER, 1).command
        if action == "cancel"
        else m.amend(total=3 if action == "amend" else 1, price=109)
    )
    schedule = m.schedule(update, at, lots=3)
    market = m.lifecycle_market(volume=str(volume), next_open="110")
    out, actor = m.execute(
        m.lifecycle_request(schedule, base=3), market, schedule, feedback
    )
    expected = [(m.ORDER, 1, 108, volume, m.C3)]
    if action == "amend":
        expected.append((m.UPDATE, 2, 110, 1, m.C4))
    if action == "invalid" and volume == 2:
        expected.append((m.ORDER, 1, 110, 1, m.C4))
    actual = fills(out)
    assert [
        (
            r["command_id"],
            r["revision_id"],
            r["fill_price_ticks"],
            r["fill_delta_lots"],
            r["economic_at"],
        )
        for r in actual
    ] == expected
    assert all(
        actor.first_receipt[r["report_id"]] == r["received_at"] == r["economic_at"] + 20
        for r in actual
    )
    assert balances(out)[0, 0][0] == 20000 + sum(
        price * lots for _, _, price, lots, _ in expected
    )
    assert sum(balances(out)[0, 1][:2]) == 3 - sum(row[3] for row in expected)
