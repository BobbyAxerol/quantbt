"""Two-sided spot depth with replenishment, exact FOK edges and delayed reports."""

from dataclasses import replace
from random import Random
from hashlib import sha256

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)


def generate(seed):
    rng = Random(seed)
    display, used = {}, {}
    events, orders, expected = [], [], []
    balance = [100000, 1000]
    prices = {1: [101, 102, 104], -1: [99, 98, 96]}
    for i in range(24):
        t = 1 + i * 3
        kind = rng.choice(("delta", "absolute", "snapshot")) if i else "snapshot"
        update = []
        for side in (1, -1):
            for px in prices[side]:
                if kind != "snapshot" and rng.random() < 0.55:
                    continue
                n = rng.randint(1, 8)
                update.append((-side, px, n - display[px] if kind == "delta" else n))
                used[px] = min(n, used.get(px, 0))
                display[px] = n
        if not update:
            kind = "absolute"
            update = [(-1, 101, display[101])]
        events.append(
            book_event(i + 1, t, levels=tuple(update), kind=kind, previous=i or None)
        )
        side = rng.choice((1, -1))
        ladder = prices[side][: rng.randint(1, 3)]
        available = sum(display[p] - used[p] for p in ladder)
        tif = rng.choice(("fok", "ioc"))
        count = max(1, available + rng.choice((-2, -1, 0, 1, 2)))
        orders.append(
            place(100 + i, t + 1, side=side, lots=count, price=ladder[-1], tif=tif)
        )
        if tif == "fok" and count > available:
            continue
        for px in ladder:
            taken = min(count, display[px] - used[px])
            if taken:
                expected.append((100 + i, px, taken))
                balance[0] -= side * taken * px + 1
                balance[1] += side * taken
                used[px] += taken
                count -= taken
    return events, orders, expected, balance


def tape(events, orders, seed, horizon=100):
    req = request(
        [e for e in events if e.available_at <= horizon],
        [o for o in orders if o.available_at <= horizon],
        fidelity="observed_l2",
        balances=100000,
        feedback_latency=7,
    )
    book = req.order_bundle
    fee = OrderExecutionFee(
        currency=0, basis="quote_notional", rate="0", minimum_count=1
    )
    term = replace(book.instruments[0], taker_fees=(fee,))
    profile = replace(
        book.profile, report_mode="cumulative" if seed % 2 else "incremental"
    )
    return audited(
        replace(
            req,
            as_of=horizon,
            carry_bundle=CarryBundle(()),
            opening_balances=(*req.opening_balances, (0, 1, (1000, 0, 0, 0, 0, 0, 0))),
            order_bundle=replace(book, profile=profile, instruments=(term,)),
        )
    )


def replay(events, orders, seed, full):
    # Repeatedly discard the process state, including between a depth
    # update and its IOC. The callback receives reports seven ticks late.
    rng = Random(seed)
    cuts = [rng.randint(t, t + 6) for t in (7, 22, 38, 55, 70)]
    stages = [tape(events, orders, seed, t) for t in cuts] + [full]
    requests = [FinancialExecutionRequestV1(financial=r) for r in stages]
    schema = "qbt.spot-ladder.v1"
    packet = None
    for index, stage in enumerate(requests):
        if index == 0:
            session = NativeFinancialStreamSessionV2(stage)
        else:
            session, state = NativeFinancialStreamSessionV2.restore(
                requests[0],
                packet,
                expected_sha256=sha256(packet).hexdigest(),
                caller_schema=schema,
            )
            assert state == bytes([index - 1])
        with session:
            if index:
                session.append(stage, expected_generation=index - 1)
            for _ in range(256):
                if session.advance_orders() is None:
                    break
                session.submit_orders(())
            else:
                pytest.fail("feedback exceeded 24 orders with three levels each")
            if index == len(cuts):
                return session.result(finalize=True)
            packet = session.checkpoint(
                caller_schema=schema, caller_state=bytes([index])
            )


@pytest.mark.parametrize("seed", range(740, 756))
def test_random_replenishment_conserves_both_wallets_and_inflight_fills(seed):
    events, orders, expected, balance = generate(seed)
    full = tape(events, orders, seed)
    result = run(full)
    assert fills(result) == expected
    restored = replay(events, orders, seed, full)
    for actual in (result, restored):
        assert fills(actual) == expected
        assert actual.nav == balance[0] + 100 * balance[1]
        assert actual.native.order_execution.report_fee_counts.tolist() == [1] * len(
            expected
        )
        wallets = actual.financial_audit_page("account.terminal_balances", 0)["rows"]
        assert {w["currency"]: (w["available"], w["reserved"]) for w in wallets} == {
            0: (balance[0], 0),
            1: (balance[1], 0),
        }
    for field in ("report_times", "report_ids", "report_reasons", "report_quantities"):
        assert list(getattr(result.native.order_execution, field)) == list(
            getattr(restored.native.order_execution, field)
        )
