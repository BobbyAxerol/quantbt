"""A later decision in one sealed minute cannot block an earlier IOC."""
from dataclasses import replace

import pytest

from . import test_oma_bar1m_active_maintenance as m
from .test_bar1m_pooled_composition import cold_result


def at_cursor(delta):
    at = m.MANDATE_AT + delta

    class Actor(m.RiskActor):
        def __init__(self, views=None):
            super().__init__()
            self.views = [] if views is None else views

        def on_order_event(self, context):
            self.views.append([context.received_at, context.known_position_count(0, 0)])
            if context.received_at == at:
                context.submit(m.place(30, 0, price=59, lots=1).command)
            else:
                super().on_order_event(context)

    request = m.active_request()
    orders = replace(request.financial.order_bundle, decision_times=(at, m.PRE_RECEIPT))
    return replace(request, financial=replace(request.financial, order_bundle=orders)), Actor


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta", [-1, 0, 1, 10 * m.SECOND, 10 * m.SECOND + 1])
@pytest.mark.parametrize("retry_minute,mark,extra", [(0, "65", 2), (1, "65", 2), (1, "80", 0)])
@pytest.mark.parametrize("cut", [m.C3 - 1, m.PRE_RECEIPT])
def test_later_place_does_not_rewrite_first_close(feedback, delta, retry_minute, mark, extra, cut):
    req, actor_type = at_cursor(delta)
    inputs = m.repeated_inputs(minute_offset=retry_minute, future_mark=mark)
    prepared = m.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    out = m.endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor_type(),
                                feedback_policy=feedback)
    cold = cold_result(prepared, actor_type, cut, m.END)
    assert m.reports(out) == m.reports(cold)
    expected = [(100, 100, 10), (300, 66, 4)] + ([(301, 67, extra)] if extra else [])
    assert [(r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in m.fills(out)] == expected
    reply, = [r for r in m.reports(out) if r["order_id"] == 30]
    assert (reply["report_kind"], reply["working_count"]) == (2, 0)
    assert m._clock(reply) == (m.C3, m.C3, m.RECEIPT)
    first = m.fills(out)[1]
    assert (first["report_id"] < reply["report_id"]) == (delta > 0)
    assert m._clock(first) == (m.C3, m.C3, m.RECEIPT)
    if extra:
        assert m.fills(out)[-1]["received_at"] == m.RECEIPT + retry_minute * m.MINUTE
    fees = [row["count"] for row in m._rows(out, "account.fees")]
    assert fees == [2] * len(expected)
    pnl = -34 * 4 - 33 * extra
    position, = m._rows(out, "account.terminal_positions")
    assert (position["lots"], position["realized_native_count"]) == (6 - extra, pnl)
    cash, = [row for row in m._rows(out, "account.terminal_balances") if row["currency"] == 1]
    assert (cash["available"], cash["reserved"]) == (300 + pnl - sum(fees), 0)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert m._rows(out, page) == m._rows(cold, page)
