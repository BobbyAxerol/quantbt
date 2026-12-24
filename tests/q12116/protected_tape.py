"""One trailing mandate on a two-sided synthetic book, for rights and halt tests.

Long view; Short mirrors every price around 100. The parent buys five lots at
100 with a five-tick trailing exit. Last trades at 100 (t5), 122 (t9) and 117
(t12), so the exit triggers at t12. Fee 1 per lot. Submit latency 2, feedback 3:
a Native mandate fills at t2 and exits at t12; a Client one at t4 and t14.
"""

from dataclasses import replace
from hashlib import sha256

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionProfile
from quantbt.core.order_algorithms import AlgorithmTrailing, ExecutionAlgorithmBundle, TrailingDistance
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, commands, observation, reports, task, template
from tests.liquidity_q12109.test_public_depth import book_event, place
from tests.q12116.test_native_maintenance_price_grid import _simulate as run
from tests.q12116.test_oma_ordinary_margin import gross

__all__ = ("ENTRY_AT", "EXIT_AT", "attempts", "book_event", "external", "money", "replace", "reports", "restart", "run", "tape", "view", "with_latency")

ENTRY_AT = {"native": 2, "client": 4}
EXIT_AT = {"native": 12, "client": 14}


def external(identity, arrival, lots, side, *, close):
    row = place(identity, arrival - 2, lots=lots, side=-side if close else side)
    return replace(row, command=replace(row.command, reduce_only=close))


def tape(side, locus, extra=(), *, books=None, cut=60, budget=8, upper=200):
    """Default book: 1000 lots to enter at 100 and 1000 to leave one tick worse."""
    if books is None:
        books = (book_event(1, 1, levels=((-side, 100, 1000), (side, 100 - side, 1000))),)
    seen = tuple(observation(i, at, 100 + side * d) for i, (at, d) in enumerate(((5, 0), (9, 22), (12, 17), (30, 10)), 1))
    parent = template(side=side, style="market", price_ticks=None, demand_count=5)
    mandate = task(AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5)),
                   place=parent, locus=locus, maximum_actions=budget, deadline_at=90)
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
    raw = gross((), horizon=cut, fees=(fee,)).financial
    book = raw.order_bundle
    book = replace(
        book,
        liquidity_bundle=LiquidityExecutionBundle(
            profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=1000, maximum_levels=10),
            events=tuple(row for row in books if row.available_at <= cut)),
        opportunities=(),
        scheduled_commands=tuple(sorted((row for row in extra if row.available_at <= cut), key=lambda row: row.available_at)),
        instruments=(replace(book.instruments[0], upper_price_ticks=upper),),
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(mandate,), observations=tuple(o for o in seen if o.available_at <= cut)),
    )
    return FinancialExecutionRequestV1(financial=replace(raw, order_bundle=book))


def with_latency(request, submit, feedback, *, budget=None, feed_lag=0):
    """Same tape with other order latencies and, for the Client, a later market feed."""
    book = request.financial.order_bundle
    depth, tasks = book.liquidity_bundle, book.algorithm_bundle
    if budget is not None:
        tasks = replace(tasks, tasks=tuple(replace(row, maximum_actions=budget) for row in tasks.tasks))
    depth = replace(depth, events=tuple(replace(row, received_at=row.available_at + feed_lag) for row in depth.events))
    profile = replace(book.profile, submit_latency_ns=submit, feedback_latency_ns=feedback, maximum_orders=512)
    book = replace(book, profile=profile, liquidity_bundle=depth, algorithm_bundle=tasks)
    return replace(request, financial=replace(request.financial, order_bundle=book))


def money(side, fills):
    """fills = [(time, lots, closing)] at the default book; one tick and one fee lost per closed lot."""
    rows = sorted(fills, key=lambda row: row[0])
    out = [[at, (-side if closing else side) * lots, 100 - side if closing else 100] for at, lots, closing in rows]
    cash = 20_000 - sum(row[1] for row in rows) - sum(row[1] for row in rows if row[2])
    return {"fills": out, "position": [sum(row[1] for row in out)], "cash": cash}


def view(result):
    return {"fills": [[row["economic_at"], row["fill_delta_lots"] * row["side"], row["fill_price_ticks"]]
                      for row in reports(result) if row["fill_delta_lots"]],
            "position": [int(lots) for lots in result.native.position_lots.tolist()],
            "cash": int(sum(balances(result)[0, 1][:2]))}


def attempts(result):
    return sorted(row["requested_at"] for row in commands(result) if row["reduce_only"] and row["order_id"] < 500)


def drain(session):
    while session.advance_orders() is not None:
        session.submit_orders(())


def restart(prefix, full):
    with NativeFinancialStreamSessionV2(prefix) as session:
        drain(session)
        packet = session.checkpoint(caller_schema="qbt.test.v1", caller_state=b"v1")
    cold, state = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema="qbt.test.v1")
    assert state == b"v1"
    with cold:
        cold.append(full, expected_generation=0)
        drain(cold)
        return cold.result(finalize=True), packet
