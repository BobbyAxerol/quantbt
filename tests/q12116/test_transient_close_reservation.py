"""An accepted order is not cancelled for a path in which a peer cannot pay.

Orders arrive in one nanosecond: sell five of five, buy three, sell three. In
turn they cost what each has reserved. The risk check also asks what happens if
only some of them fill; in one such path the last sale closes the first five
lots at a floor price and its own reserve is short. That says nothing against
the first sale, which was accepted and stands first in the queue.
"""

import pytest

from tests.q12116.protected_tape import ENTRY_AT, EXIT_AT, external, money, reports, restart, run, tape, view

LOCI = pytest.mark.parametrize("locus", ["native", "client"])
SIDES = pytest.mark.parametrize("side", [1, -1])


def request(side, locus, lots, *, together=True, reduce_only=False, cut=60, upper=200):
    rows = [external(500 + i, 8 if together else 6 + i, abs(n), side if n > 0 or reduce_only else -side,
                     close=reduce_only and n < 0) for i, n in enumerate(lots)]
    return tape(side, locus, rows, cut=cut, upper=upper)


def hand(side, locus, lots, *, together=True):
    rows = [(ENTRY_AT[locus], 5, False)] + [(8 if together else 6 + i, abs(n), n < 0) for i, n in enumerate(lots)]
    # The mandate keeps only lots that never left: the lowest position on the way.
    position = right = 5
    for lot in lots:
        position += lot
        right = min(right, position)
    return money(side, rows + ([(EXIT_AT[locus], right, True)] if right else []))


def refusals(result):
    return [[row["order_id"], row["reason"]] for row in reports(result) if row["order_id"] >= 500 and row["reason"]]


@pytest.mark.parametrize("lots", [(-5, 3), (-5, 3, -3), (-5, 3, -1, -2), (-5, 3, -2, -1), (-5, 3, -3, 2, -2)], ids=str)
@LOCI
@SIDES
def test_every_order_fills_in_turn(side, locus, lots):
    result = run(request(side, locus, lots))
    assert view(result) == hand(side, locus, lots) and not refusals(result)


@pytest.mark.parametrize("lots", [(-5, 3, -3), (-5, 3, -1, -2), (-5, 3, -3, 2, -2)], ids=str)
@pytest.mark.parametrize("reduce_only", [False, True])
@LOCI
@SIDES
def test_the_same_orders_one_nanosecond_apart(side, locus, reduce_only, lots):
    result = run(request(side, locus, lots, together=False, reduce_only=reduce_only))
    assert view(result) == hand(side, locus, lots, together=False)


@LOCI
@SIDES
def test_a_second_reduce_only_close_is_refused_on_arrival(side, locus):
    """Its size depends on whether the buy between them fills. The first close is not affected."""
    result = run(request(side, locus, (-5, 3, -3), reduce_only=True))
    assert refusals(result)[0] == [502, "pending reduce-only completion requires path-dependent sizing"]
    assert [8, -5 * side, 100 - side] in view(result)["fills"]


@pytest.mark.parametrize("cut", [7, 8, 9])
@LOCI
def test_restore_around_the_crowded_nanosecond(locus, cut):
    full = request(1, locus, (-5, 3, -3))
    result, _ = restart(request(1, locus, (-5, 3, -3), cut=cut), full)
    assert view(result) == view(run(full)) and refusals(result) == refusals(run(full))
