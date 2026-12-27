"""Compare physical close capacity with a separate owner's protected inventory."""

from dataclasses import replace

import pytest

from .test_modeled_immediate_match_frontier import _quote
from .test_shared_owned_orders import fills, wallets
from .test_shared_reduction_authority import shared_stress, split_plan


def _book(size, fee):
    root = shared_stress(size, fee)
    body = root.financial
    book = body.order_bundle
    # Give the later order more external depth than remaining exposure.
    book = replace(
        book, opportunities=(*book.opportunities[:-1], _quote(9, 10, -1, 12, 100))
    )
    return replace(root, financial=replace(body, order_bundle=book))


@pytest.mark.parametrize("fee", (1, 3))
@pytest.mark.parametrize("size", (5, 6, 7))
@pytest.mark.parametrize("style", ("named", "pooled"))
def test_single_owner_reduces_only_survivors_of_maintenance(fee, size, style):
    sole = ((0, 0, "a"), (1, 1, "c"))
    roster = ((70, "a"),)
    pooled = (50,) if style == "pooled" else ()
    if not pooled:
        roster += ((50, "a"),)
    out = split_plan(_book(size, fee), roster, (), pooled, sole).simulate()
    forced, manual = fills(out)
    assert forced.forced and not manual.forced
    assert forced.owner == (None if pooled else "a")
    assert manual.owner == "a"
    closed = min(size, 6)
    assert [(r.signed_lots, r.report.fees) for r in (forced, manual)] == [
        (-4, ((1, fee),)),
        (-closed, ((1, fee),)),
    ]
    for row in (forced, manual):
        (part,) = row.portions
        assert (part.owner, part.signed_lots, part.fees) == (
            "a",
            row.signed_lots,
            ((1, fee),),
        )
    assert out.received_lots(8) == {(0, 0, "net", "a"): 6, (1, 1, "net", "c"): -6}
    assert out.received_lots(30) == {
        (0, 0, "net", "a"): 6 - closed,
        (1, 1, "net", "c"): -6,
    }
    assert wallets(out) == {(0, 1): (50 - fee * 2, 0), (1, 1): (10, 0)}


@pytest.mark.parametrize("own", (5, 7, 9))
@pytest.mark.parametrize("other_first", (False, True))
@pytest.mark.parametrize("extra", (0, 1))
def test_distinct_owner_reserves_entire_mandate_against_manual_cap(
    own, other_first, extra
):
    size = own - 4 + extra
    split = ((0, 0, "a", own), (0, 0, "b", 10 - own))
    args = (
        _book(size, 1),
        ((70, "a"),),
        split[::-1] if other_first else split,
        (50,),
        ((1, 1, "c"),),
    )
    if extra:
        with pytest.raises(ValueError, match="overcommit opening exposure"):
            split_plan(*args)
        return
    out = split_plan(*args).simulate()
    forced, manual = fills(out)
    assert (forced.signed_lots, manual.owner, manual.signed_lots) == (-4, "a", -size)
    # The alphabetical prefix gets its truncated share. B gets the remainder.
    debit_a = {5: 2, 7: 2, 9: 3}[own]
    assert out.received_lots(30) == {
        (0, 0, "net", "a"): own - debit_a - size,
        (0, 0, "net", "b"): 10 - own - (4 - debit_a),
        (1, 1, "net", "c"): -6,
    }
    assert wallets(out) == {(0, 1): (48, 0), (1, 1): (10, 0)}
