"""A triggered exit waits out a market halt instead of spending its order budget.

The halt starts at t10 and the trigger falls at t12. The market reopens with a
new book that pays seven ticks below the entry.
"""

import pytest

from tests.q12116.protected_tape import (
    ENTRY_AT, attempts, book_event, external, reports, restart, run, tape, view, with_latency,
)

LOCI = pytest.mark.parametrize("locus", ["native", "client"])
SIDES = pytest.mark.parametrize("side", [1, -1])


def request(side, locus, reopen, *, budget=8, cut=60, extra=()):
    books = [book_event(1, 1, levels=((-side, 100, 5),)), book_event(2, 10, previous=1, kind="market_halt")]
    if reopen:
        books.append(book_event(3, reopen, epoch=2, reset=True, levels=((side, 100 - 7 * side, 10),)))
    return tape(side, locus, extra, books=tuple(books), cut=cut, budget=budget)


@pytest.mark.parametrize("budget", [4, 8, 32])
@pytest.mark.parametrize("reopen", [13, 20, 45])
@LOCI
@SIDES
def test_the_whole_position_leaves_at_the_first_reopened_book(side, locus, reopen, budget):
    result = run(request(side, locus, reopen, budget=budget))
    seen = view(result)
    entry, exit_ = seen["fills"]
    assert entry == [ENTRY_AT[locus], 5 * side, 100]
    assert exit_[1:] == [-5 * side, 100 - 7 * side]
    # Native acts on the reopening itself. A client hears it after 3 and needs 2 to submit.
    assert exit_[0] == reopen if locus == "native" else reopen < exit_[0] <= reopen + 5
    assert seen["position"] == [0] and seen["cash"] == 20_000 - 10 - 35


@LOCI
@SIDES
def test_nothing_is_sent_while_the_actor_knows_the_market_is_halted(side, locus):
    result = run(request(side, locus, 40, budget=32))
    sent = attempts(result)
    assert not [at for at in sent if 13 <= at < 40]
    assert len(sent) <= 2


@LOCI
@SIDES
def test_a_market_that_never_reopens_leaves_the_position_open(side, locus):
    seen = view(run(request(side, locus, None)))
    assert seen["fills"] == [[ENTRY_AT[locus], 5 * side, 100]]
    assert seen["position"] == [5 * side] and seen["cash"] == 19_995


@pytest.mark.parametrize("cut", [11, 12, 19])
@LOCI
@SIDES
def test_restore_during_the_halt(side, locus, cut):
    full = request(side, locus, 20)
    result, _ = restart(request(side, locus, 20, cut=cut), full)
    whole = run(full)
    assert view(result) == view(whole) and attempts(result) == attempts(whole)


@LOCI
@SIDES
def test_an_ordinary_order_is_still_refused_during_the_halt(side, locus):
    result = run(request(side, locus, 20, extra=(external(500, 15, 2, side, close=True),)))
    seen = view(result)
    assert seen["position"] == [0]
    assert not [row for row in seen["fills"] if 10 <= row[0] < 20]


@pytest.mark.parametrize("budget", [4, 8, 32, 256])
@pytest.mark.parametrize("latency", [(0, 0), (1, 0), (2, 3)])
@pytest.mark.parametrize("lag", [0, 3, 12])
@SIDES
def test_a_client_whose_feed_is_slower_than_its_receipts_asks_once(side, lag, latency, budget):
    """Its own refusal names the halt first. It waits for a book newer than that refusal."""
    result = run(with_latency(request(side, "client", 40), *latency, budget=budget, feed_lag=lag))
    refused = [[row["economic_at"], row["reason"]] for row in reports(result) if row["reason"]]
    submit, _ = latency
    told_first = 12 < 10 + lag
    assert refused == ([[12 + submit, "ORDER_MARKET_HALTED"]] if told_first else [])
    assert view(result)["fills"][1:] == [[40 + lag + submit, -5 * side, 100 - 7 * side]]
    assert view(result)["position"] == [0]
