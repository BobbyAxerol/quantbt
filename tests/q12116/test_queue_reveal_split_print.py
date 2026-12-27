"""After a book gap, trade age is relative to the revealed level, not just the epoch."""

import pytest

from . import test_hedge_pool_queue_resync as queue


@pytest.mark.parametrize("first", queue.PEER)
@pytest.mark.parametrize("cut", [27, 28, 29, 30])
@pytest.mark.parametrize("edit", [None, "cancel"])
@pytest.mark.parametrize("economic", [26, 27, 28])
@pytest.mark.parametrize("split", [False, True])
def test_trade_before_level_or_on_reveal(first, cut, edit, economic, split):
    # At 27 the reset only shows 62 on the ask. The two external lots
    # at 61 first become visible at 28. The delayed trade arrives at 29.
    reveal = queue.book_event(10, 28, epoch=2, previous=9, levels=queue.LEVELS)
    events = [reveal, queue.trade(11, 29, 2, economic=economic)]
    volumes = (1, 3) if split else (4,)
    for i, n in enumerate(volumes, 12):
        events.append(queue.trade(i, 30 + i - 12, n))

    # The first owner has one lot left after the two pre-gap fills.
    # Only a print at or after the level's reveal can spend the queue.
    ahead = 0 if economic >= 28 else 2
    waiting = [[queue.PEER[first], 3]]
    if edit is None:
        waiting.insert(0, [first, 1])
    grants = []
    for tick, n in enumerate(volumes, 30):
        spent = min(n, ahead)
        ahead -= spent
        n -= spent
        for order in waiting:
            use = min(n, order[1])
            if use:
                grants.append((order[0], tick, use))
                order[1] -= use
                n -= use
    queue.audit(first, cut, tuple(events), grants, 2, edit=edit, truncated=True)
