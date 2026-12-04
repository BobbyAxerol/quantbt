"""Modeled minute-close capacity and client receipt isolation on the native route."""
from dataclasses import replace

from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run


MINUTE = 60_000_000_000


class ObservePrivateFillBoundary:
    def __init__(self):
        self.prefix = []
        self.responses = {}
        self.submitted = False

    def on_order_event(self, context):
        observations = context.observations
        ids = observations.received_report_ids.reshape(-1, 6)
        codes = observations.received_report_codes.reshape(-1, 2)
        decisions = tuple((int(record[1]), int(code[0])) for record, code in zip(ids, codes, strict=True))
        for order_id, code in decisions:
            if order_id == 20 and code in (1, 2):
                self.responses.setdefault(code, context.received_at)
        if context.received_at < MINUTE + 20:
            native_base = tuple(context.known_balance_count(0, 1, bucket) for bucket in range(3))
            self.prefix.append((context.received_at, native_base, decisions,
                                tuple(observations.known_liquidity_values.tolist())))
        if context.received_at == MINUTE + 2 and not self.submitted:
            before = context.known_balance_count(0, 1)
            assert context.submit(place(20, 0, side=-1, price=100, lots=5).command) is None
            assert context.known_balance_count(0, 1) == before
            self.submitted = True


def minute_request(first_volume):
    events = (
        book_event(1, MINUTE, kind="bar", price_ticks=100, lots=first_volume,
                   bar_open_at=0, received=MINUTE + 20),
        book_event(2, 2 * MINUTE, kind="bar", price_ticks=100, lots=50,
                   bar_open_at=MINUTE, received=2 * MINUTE + 20, previous=1),
    )
    raw = request(events, (place(10, 1, price=100, lots=10),), fidelity="bar_conditional",
        participation=100000, balances=20000, feedback_latency=20,
        decisions=(MINUTE - 1, MINUTE + 2, MINUTE + 19))
    return replace(raw, as_of=2 * MINUTE + 100,
                   fx=tuple(replace(price, maximum_age_ns=3 * MINUTE) for price in raw.fx))


def test_private_bar_change_cannot_leak_through_admission_or_use_closed_minute_capacity():
    actual, control = ObservePrivateFillBoundary(), ObservePrivateFillBoundary()
    result = run(minute_request(100), actual)
    changed = run(minute_request(0), control)
    assert actual.submitted and control.submitted
    assert actual.prefix == control.prefix
    assert actual.responses == {1: MINUTE + 22}
    assert control.responses == {2: MINUTE + 22}
    assert fills(result) == [(10, 100, 10), (20, 100, 5)]
    assert fills(changed) == [(10, 100, 5)]
    native = result.native.order_execution
    child, = [(int(times[0]), int(times[2])) for ids, times, codes in zip(
        native.report_ids.reshape(-1, 6), native.report_times.reshape(-1, 3),
        native.report_codes.reshape(-1, 2), strict=True) if ids[1] == 20 and codes[0] == 3]
    assert child == (2 * MINUTE, 2 * MINUTE + 20)
