"""Client feedback inversion on a single native order book, with one fee per fill."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_algorithms import AlgorithmChase, AlgorithmSlicing
from quantbt.core.order_business import (
    OrderBusinessResponse as Response,
    OrderBusinessResponsePlan as Plan,
)
from tests.algorithms_q12110.test_q12110_public import (
    book,
    commands,
    orders,
    reference,
    reports,
    request,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import book_event, fills

from .test_algorithm_depth_age import cash
from .test_depth_definition_epoch import _audited
from .test_literal_fok_chase import _records
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import charged
from .test_order_funding_collisions import restart
from .test_physical_action_durable_receipts import _advance


def chasing(ack, accept, locus, print_lots=2):
    policy = AlgorithmChase(
        reference=reference(same_side=True),
        cadence_ns=4,
        max_attempts=4,
        max_distance_ticks=10,
    )
    spec = task(policy, locus=locus, place=template(post_only=True), deadline_at=12)
    px = 100 if accept else 99

    def tr(i, t, n):
        return book_event(
            i,
            t,
            kind="trade",
            trade_id=i,
            previous=i - 1,
            aggressor_side=-1,
            price_ticks=px,
            lots=n,
        )

    events = (
        book(1, 1, bids=((99, 1),), asks=((102, 5),)),
        book(2, 5, bids=((100, 1), (99, 1)), asks=((102, 5),)),
        tr(3, 8, print_lots),
    )
    events += (tr(4, 17, 1),)
    raw = charged(request(spec, books=events, cancel_latency=2), 1)
    reply = Response(
        event_id=600,
        source_id=600,
        source_sequence=1,
        economic_at=6,
        effective_at=7,
        available_at=7,
        received_at=ack,
        command_id=1001,
        order_id=100,
        revision_id=3,
        outcome="amend_accepted" if accept else "amend_rejected",
    )
    return replace(
        raw,
        order_bundle=replace(
            raw.order_bundle, business_response_plan=Plan(responses=(reply,))
        ),
    )


def slicing(
    ack, outcome="cancel_rejected", locus="client", extra=1, mode="incremental"
):
    pol = AlgorithmSlicing(
        child_count=3, minimum_child_count=1, cadence_ns=4, twap=True
    )
    spec = task(pol, locus=locus, place=template(post_only=True), deadline_at=15)
    place = outcome == "place_accepted"

    def tr(i, t, q):
        return book_event(
            i,
            t,
            kind="trade",
            trade_id=i,
            previous=i - 1,
            aggressor_side=-1,
            price_ticks=100,
            lots=q,
        )

    events = (
        book(1, 1, bids=((100, 1),), asks=((101, 4),)),
        tr(2, 5, 2),
        tr(3, 8, extra),
    )
    raw = charged(request(spec, books=events, cancel_latency=0), 1)
    t = 4 if place else 7
    reply = Response(
        event_id=600,
        source_id=600,
        source_sequence=1,
        economic_at=t - 1,
        effective_at=t,
        available_at=t,
        received_at=ack,
        command_id=1000 if place else 1001,
        order_id=100,
        revision_id=1,
        outcome=outcome,
    )
    b = raw.order_bundle
    return replace(
        raw,
        order_bundle=replace(
            b,
            profile=replace(b.profile, report_mode=mode),
            business_response_plan=Plan(responses=(reply,)),
        ),
    )


def counts(out, actor):
    (row,) = _records(out.native.order_execution.algorithms, "task_values")
    values = tuple(
        row[f"{actor}_{field}_count"]
        for field in ("filled", "working", "pending", "unreleased", "terminal_unfilled")
    )
    assert sum(values) == 5
    return values


def replay(raw, cut):
    full = _audited(raw, 21)
    batch = _simulate(full)
    with NativeFinancialStreamSessionV2(full) as session:
        _advance(session)
        warm = session.result(finalize=True)
    cold = restart(_audited(raw, cut), full)
    assert commands(cold) == commands(warm) == commands(batch)
    assert reports(cold) == reports(warm) == reports(batch)
    assert orders(cold) == orders(warm)
    # The stream dispatches extra feedback events. Compare local ordinals
    # across stream runs and all clocks and economic fields across routes.
    for row, static in zip(orders(cold), orders(batch), strict=True):
        assert row == dict(
            static, terminal_economic_ordinal=row["terminal_economic_ordinal"]
        )
    for field in ("order_times", "order_times_valid"):
        assert (
            getattr(cold.native.order_execution, field).tolist()
            == getattr(batch.native.order_execution, field).tolist()
        )
    a, b = (out.native.order_execution.algorithms for out in (warm, cold))
    assert a.reasons == b.reasons and a.actual_status == b.actual_status
    for cols in (("trace_ids", "trace_values"), ("task_values",), ("child_values",)):
        assert _records(a, *cols) == _records(b, *cols)
    return warm, cold, batch


def ledger(out, expected, held):
    assert fills(out) == expected
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(expected)
    paid = sum(q * px + 1 for _, px, q in expected)
    assert cash(out) == [
        (20000 - paid - held, held),
        (sum(q for _, _, q in expected), 0),
    ]


def actions(out):
    return [(c["command_kind"], c["requested_at"]) for c in commands(out)]


@pytest.mark.parametrize("cut", [6, 7, 8, 9, 12, 13, 15, 17])
@pytest.mark.parametrize("ack", [7, 8, 9, 10, 11, 12, 13, 14])
@pytest.mark.parametrize("accept", [True, False])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_chase_ack_does_not_lose_deadline_or_replay_fill(cut, ack, accept, locus):
    # The print at 8 first takes one visible lot ahead. The print at 17
    # must find no child, even if feedback arrived after the deadline.
    seen = ack if locus == "client" else 7
    cancel = max(12, seen)
    retry = not accept and seen < 12
    expected = [(0, 2), (2, 6)]
    if retry:
        expected.append((2, max(10, seen)))
    expected.append((1, cancel))
    for out in replay(chasing(ack, accept, locus), cut):
        assert actions(out) == expected
        assert [
            (r["economic_at"], r["revision_id"])
            for r in reports(out)
            if r["report_kind"] == 7
        ] == [
            (
                cancel + (2 if locus == "client" else 0),
                3 if accept else 4 if retry else 1,
            )
        ]
        ledger(out, [(100, 100 if accept else 99, 1)], 0)
        assert counts(out, "known") == counts(out, "actual") == (1, 0, 0, 0, 4)
        assert out.native.order_execution.algorithms.actual_status == ["INCOMPLETE"]


@pytest.mark.parametrize("ack", [9, 11, 14])
@pytest.mark.parametrize("accept", [True, False])
def test_chase_terminal_fill_preempts_late_ack(ack, accept):
    for out in replay(chasing(ack, accept, "client", 6), 8):
        assert actions(out) == [(0, 2), (2, 6)]
        ledger(out, [(100, 100 if accept else 99, 5)], 0)
        assert counts(out, "known") == counts(out, "actual") == (5, 0, 0, 0, 0)


@pytest.mark.parametrize("cut", [6, 7, 8, 9, 14, 16])
@pytest.mark.parametrize("ack", [7, 8, 9, 11, 14, 16])
@pytest.mark.parametrize("locus", ["client", "native"])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_twap_rejection_preserves_working_balance(cut, ack, locus, mode):
    raw = slicing(ack, locus=locus, mode=mode)
    for out in replay(raw, cut):
        assert actions(out) == [(0, 2), (1, 6)]
        ledger(out, [(100, 100, 1)] * 2, 101)
        assert counts(out, "actual") == counts(out, "known") == (2, 1, 0, 0, 2)
        owner = out.native.order_execution.algorithms
        assert owner.actual_status == ["CENSORED_OR_WORKING"]
        assert owner.reasons == [
            "DEADLINE_INCOMPLETE"
            if locus == "client" and ack > 15
            else "KNOWN_CANCEL_REJECTED"
        ]


@pytest.mark.parametrize("ack", [9, 11, 14])
def test_twap_before_cancel_rejection_receipt(ack):
    with NativeFinancialStreamSessionV2(_audited(slicing(ack), 8)) as session:
        _advance(session)
        out = session.result(finalize=False)
    ledger(out, [(100, 100, 1)] * 2, 101)
    assert counts(out, "known") == (2, 0, 1, 2, 0)
    assert counts(out, "actual") == (2, 1, 0, 2, 0)


@pytest.mark.parametrize("ack", [7, 8, 9, 11, 14, 16])
@pytest.mark.parametrize("outcome", ["place_accepted", "cancel_accepted"])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_twap_release_on_confirmation_only(ack, outcome, locus):
    # First fill is evidence of acceptance. A pending cancel alone
    # does not prove the remaining quantity can be reused.
    release = 6 if outcome == "place_accepted" else ack if locus == "client" else 7
    for out in replay(slicing(ack, outcome, locus), 8):
        places = [t for kind, t in actions(out) if kind == 0]
        assert places == [2] + ([release] if release < 15 else []) + [
            t for t in (10, 14) if t > release
        ]
        ledger(out, [(100, 100, 1)], 0)
        assert counts(out, "known") == counts(out, "actual") == (1, 0, 0, 0, 4)
