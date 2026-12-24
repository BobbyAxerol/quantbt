"""A trailing exit closes only lots its own parent acquired and still can hold.

Another order may close those lots first. Whatever is opened afterwards belongs
to someone else, even though the account keeps a single net position.
"""

from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_algorithms import AlgorithmBracket, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, opportunity
from tests.q12116.protected_tape import (
    ENTRY_AT, EXIT_AT, book_event, drain, external, money, replace, reports, restart, run, tape, view, with_latency,
)

LOCI = pytest.mark.parametrize("locus", ["native", "client"])
SIDES = pytest.mark.parametrize("side", [1, -1])


def request(side, locus, outside, reopened, at, cut=60):
    """outside lots leave at t6; `reopened` new lots arrive at `at`."""
    rows = [external(500, 6, outside, side, close=True)] if outside else []
    if reopened:
        rows.append(external(501, at, reopened, side, close=False))
    return tape(side, locus, rows, cut=cut)


def hand(side, locus, outside, reopened, at, *, left_at=6):
    rows = [(ENTRY_AT[locus], 5, False)]
    rows += [(left_at, outside, True)] if outside else []
    rows += [(at, reopened, False)] if reopened else []
    rows += [(EXIT_AT[locus], 5 - outside, True)] if outside < 5 else []
    return money(side, rows)


@pytest.mark.parametrize("at", [7, 11])
@pytest.mark.parametrize("reopened", [1, 3, 5, 7])
@pytest.mark.parametrize("outside", [2, 5])
@LOCI
@SIDES
def test_an_outside_close_ends_the_right_to_those_lots(side, locus, outside, reopened, at):
    result = run(request(side, locus, outside, reopened, at))
    assert view(result) == hand(side, locus, outside, reopened, at)


@pytest.mark.parametrize("at", [13, 16, 18])
@SIDES
def test_a_client_retry_never_takes_a_later_position(side, at):
    result = run(request(side, "client", 5, 7, at))
    assert view(result) == hand(side, "client", 5, 7, at)


@pytest.mark.parametrize("reopened", [0, 3, 7])
@LOCI
@SIDES
def test_without_an_outside_close_all_five_lots_stay_protected(side, locus, reopened):
    result = run(request(side, locus, 0, reopened, 7))
    assert view(result) == hand(side, locus, 0, reopened, 7)


@pytest.mark.parametrize("reopened", [3, 5, 7])
@pytest.mark.parametrize("outside", [2, 5])
@LOCI
@SIDES
def test_close_and_reopening_in_one_nanosecond(side, locus, outside, reopened):
    """The position never looks smaller between two events, only between two fills."""
    rows = [external(500, 8, outside, side, close=True), external(501, 8, reopened, side, close=False)]
    assert view(run(tape(side, locus, rows))) == hand(side, locus, outside, reopened, 8, left_at=8)


@LOCI
@SIDES
def test_a_reopening_filled_before_the_close_keeps_the_right(side, locus):
    """Seven bought first, five sold second: the position never falls below the five."""
    rows = [external(500, 8, 7, side, close=False), external(501, 8, 5, side, close=True)]
    fills = [(ENTRY_AT[locus], 5, False), (8, 7, False), (8, 5, True), (EXIT_AT[locus], 5, True)]
    assert view(run(tape(side, locus, rows))) == money(side, fills)


@LOCI
@SIDES
def test_a_reversal_ends_the_whole_right(side, locus):
    """Eight lots sold against five leave three the other way; eleven bought leave eight."""
    result = run(tape(side, locus, [external(500, 6, 8, -side, close=False), external(501, 8, 11, side, close=False)]))
    fills = [[ENTRY_AT[locus], 5 * side, 100], [6, -8 * side, 100 - side], [8, 11 * side, 100]]
    # five lots lose one tick; the reversed three opened one tick worse and close at 100
    assert view(result) == {"fills": fills, "position": [8 * side], "cash": 20_000 - 24 - 5 - 3}


@LOCI
@SIDES
def test_the_native_mandate_stops_asking_once_it_owns_nothing(side, locus):
    result = run(request(side, locus, 5, 7, 7))
    refused = [row["reason"] for row in reports(result) if row["order_id"] < 500 and row["reason"]]
    # A Client cannot know of the outside close; its one refused exit says so.
    assert refused == ([] if locus == "native" else ["PROTECTED_LOTS_CLOSED"])


@pytest.mark.parametrize("latency", [(0, 0), (1, 0), (2, 3)])
@pytest.mark.parametrize("reopened", [0, 7])
@pytest.mark.parametrize("budget", [4, 8, 22, 32, 256])
@SIDES
def test_a_client_asks_once_for_lots_that_are_gone(side, budget, reopened, latency):
    raw = request(side, "client", 5, reopened, 8)
    raw = with_latency(raw, *latency, budget=budget)
    result = run(raw)
    refused = [row["reason"] for row in reports(result) if row["order_id"] < 500 and row["reason"]]
    task, = result.summary(include_completion=True)["algorithms"]["tasks"]
    assert refused == [task["reason"]] == ["PROTECTED_LOTS_CLOSED"]
    assert view(result)["position"] == [reopened * side]


@pytest.mark.parametrize("cut", [5, 6, 8, 11, 12])
@pytest.mark.parametrize("outside", [2, 5])
@LOCI
@SIDES
def test_restore_keeps_the_released_right(side, locus, outside, cut):
    full = request(side, locus, outside, 7, 8)
    result, packet = restart(request(side, locus, outside, 7, 8, cut=cut), full)
    assert view(result) == hand(side, locus, outside, 7, 8)
    # Packets without a released right keep their published layout.
    assert packet[:8] == (b"QBTFC002" if cut == 5 else b"QBTFR002")


@SIDES
def test_a_changed_released_right_is_refused(side):
    prefix = request(side, "native", 2, 7, 8, cut=8)
    with NativeFinancialStreamSessionV2(prefix) as session:
        drain(session)
        packet = session.checkpoint(caller_schema="qbt.test.v1", caller_state=b"v1")

    def sealed(body):
        body = bytes(body)
        return body + sha256(body).digest()

    def restore(data):
        cold, _ = NativeFinancialStreamSessionV2.restore(
            prefix, data, expected_sha256=sha256(data).hexdigest(), caller_schema="qbt.test.v1")
        cold.close()

    body = bytearray(packet[:-32])
    assert sealed(body) == packet and body[-8:] == (2).to_bytes(8, "little")
    restore(packet)
    for lots in (0, 6, -1):  # none released, more than the five entered, negative
        changed = bytearray(body)
        changed[-8:] = lots.to_bytes(8, "little", signed=True)
        with pytest.raises(Exception, match="released protection rights|checkpoint"):
            restore(sealed(changed))
    relabelled = bytearray(body)
    relabelled[:8] = b"QBTFC002"  # the old layout cannot carry the extra section
    with pytest.raises(Exception, match="checkpoint"):
        restore(sealed(relabelled))


def split_entry(side, locus, later, cut=60):
    """Two of five lots fill at t5, another order sells them at 105 (t7) and `later` more fill at t11.

    Last prints 110 at t9. The Client's target for the two sold lots reaches the venue at t11 and is
    refused before that nanosecond's fill. A buyer at 111 comes at t20.
    """
    price = lambda ticks: 100 + side * ticks
    sale = external(500, 6, 2, side, close=True)
    sale = replace(sale, command=replace(sale.command, style="limit", price_ticks=price(5)))
    raw = tape(side, locus, [sale], cut=cut)
    book = raw.financial.order_bundle
    market = [opportunity(1, 5, 2, side=side), opportunity(2, 7, 2, side=-side, price=price(5)),
              opportunity(4, 20, 10, side=-side, price=price(11))]
    if later:
        market.insert(2, opportunity(3, 11, later, side=side))
    book = replace(book, liquidity_bundle=None, opportunities=tuple(row for row in market if row.available_at <= cut))
    policy = AlgorithmBracket(activation="incremental", oco="fill", source="last", stop_ticks=price(-20),
                              take_profits=(ProfitTarget(trigger_ticks=price(10), limit_ticks=price(11), lots=5),))
    mandate, = book.algorithm_bundle.tasks
    mandate = replace(mandate, policy=policy, template=replace(mandate.template, style="limit", price_ticks=100))
    seen = (observation(1, 9, price(10)),)
    bundle = replace(book.algorithm_bundle, tasks=(mandate,), observations=tuple(row for row in seen if row.available_at <= cut))
    return replace(raw, financial=replace(raw.financial, order_bundle=replace(book, algorithm_bundle=bundle)))


@pytest.mark.parametrize("cut", [None, 9, 10, 11, 14, 16])
@pytest.mark.parametrize("later", [0, 3])
@LOCI
@SIDES
def test_lots_bought_in_the_refusal_nanosecond_are_protected(side, locus, later, cut):
    full = split_entry(side, locus, later)
    result = run(full) if cut is None else restart(split_entry(side, locus, later, cut=cut), full)[0]
    fills = [[5, 2 * side, 100], [7, -2 * side, 100 + 5 * side]]
    cash = 20_000 + 2 * 5 - 4
    if later:
        fills += [[11, 3 * side, 100], [20, -3 * side, 100 + 11 * side]]
        cash += 3 * 11 - 6
    assert view(result) == {"fills": fills, "position": [0], "cash": cash}
    refused = [row["economic_at"] for row in reports(result) if row["reason"] == "PROTECTED_LOTS_CLOSED"]
    # The Client asks for the sold lots once, and once more after it sold the new ones.
    assert refused == ([] if locus == "native" else [11, 25] if later else [11])
