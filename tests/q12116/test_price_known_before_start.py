"""Protection reads the latest known price even when it arrived before the task started.

The only print is at t1 and the task starts at t2. A Native entry fills at t2 at
100. Long view: a print of 90 is already through a stop at 95, so the exit goes
out with the fill. Short mirrors every price around 100.
"""

import pytest

from quantbt.core.order_algorithms import AlgorithmBracket, AlgorithmTrailing, ExecutionAlgorithmBundle, ProfitTarget, TrailingDistance
from tests.algorithms_q12110.test_q12110_public import observation
from tests.q12116.protected_tape import ENTRY_AT, money, replace, restart, run, tape, view

SIDES = pytest.mark.parametrize("side", [1, -1])
LOCI = pytest.mark.parametrize("locus", ["native", "client"])
# A client hears the t2/t4 fill three later and needs two to submit.
EXIT = {"native": 2, "client": 9}


def request(side, locus, prints, *, kind="stop", source="last", starts_at=2, cut=60):
    mirror = lambda price: 100 + side * (price - 100)
    if kind == "trailing":  # activates at 110, then trails by five ticks
        policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5), activation_ticks=mirror(110))
    else:
        policy = AlgorithmBracket(activation="incremental", oco="fill", source="last", stop_ticks=mirror(95),
                                  take_profits=(ProfitTarget(trigger_ticks=mirror(120), limit_ticks=mirror(99), lots=5),))
    raw = tape(side, locus, cut=cut)
    book = raw.financial.order_bundle
    mandate = replace(book.algorithm_bundle.tasks[0], policy=policy, starts_at=starts_at)
    rows = tuple(observation(i, at, mirror(price), source=feed) for i, (at, price, feed) in enumerate(prints, 1) if at <= cut)
    book = replace(book, algorithm_bundle=ExecutionAlgorithmBundle(tasks=(mandate,), observations=rows))
    return replace(raw, financial=replace(raw.financial, order_bundle=book))


def expected(side, locus, exit_at):
    fills = [(ENTRY_AT[locus], 5, False)]
    return money(side, fills + ([(exit_at, 5, True)] if exit_at else []))


@pytest.mark.parametrize("first,starts_at", [(1, 2), (2, 2), (1, 1)])
@pytest.mark.parametrize("kind,prints", [("stop", ((90, "last"),)), ("stop", ((125, "last"),))], ids=["stop", "target"])
@LOCI
@SIDES
def test_a_known_crossed_price_exits_with_the_fill(side, locus, kind, prints, first, starts_at):
    rows = tuple((first, price, feed) for price, feed in prints)
    assert view(run(request(side, locus, rows, kind=kind, starts_at=starts_at))) == expected(side, locus, EXIT[locus])


@SIDES
def test_a_trailing_stop_activates_on_the_known_price(side):
    # 125 activates at the fill; 119 at t10 is through 120.
    seen = view(run(request(side, "native", ((1, 125, "last"), (10, 119, "last")), kind="trailing")))
    assert seen == expected(side, "native", 10)


@pytest.mark.parametrize("prints", [
    ((1, 90, "mark"),),                      # another feed never stands in for Last
    ((1, 97, "last"),),                      # not through the stop
    ((0, 90, "last"), (1, 97, "last")),      # only the latest price counts
], ids=["mark", "calm", "replaced"])
@LOCI
@SIDES
def test_nothing_exits_without_a_crossed_latest_price(side, locus, prints):
    assert view(run(request(side, locus, prints))) == expected(side, locus, None)


@pytest.mark.parametrize("cut", [2, 3, 5])
@SIDES
def test_restore_keeps_the_early_price(side, cut):
    full = request(side, "client", ((1, 90, "last"),))
    result, _ = restart(request(side, "client", ((1, 90, "last"),), cut=cut), full)
    assert view(result) == view(run(full)) == expected(side, "client", EXIT["client"])
