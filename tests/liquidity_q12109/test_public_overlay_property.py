"""Seeded independent D/C/A arithmetic, not a second financial simulator."""
from dataclasses import replace

import numpy as np
import pytest

from test_public_depth import book_event, fills, place, request, run


@pytest.mark.parametrize("seed", [731, 1729, 9001])
def test_absolute_delta_snapshot_randomized_shared_budget_matches_integer_oracle(seed):
    rng = np.random.default_rng(seed)
    events, commands, expected = [], [], []
    displayed = consumed = total = 0
    for index in range(128):
        kind = "snapshot" if index == 0 else ("absolute", "delta", "snapshot")[int(rng.integers(0, 3))]
        new_displayed = int(rng.integers(0, 15))
        raw = new_displayed - displayed if kind == "delta" else new_displayed
        displayed = new_displayed
        consumed = min(consumed, displayed)
        demand = int(rng.integers(1, 6))
        grant = min(demand, displayed - consumed)
        consumed += grant
        total += grant
        at = index * 3 + 1
        events.append(book_event(index + 1, at, kind=kind, levels=((-1, 100, raw),),
            previous=None if index == 0 else index))
        commands.append(place(1000 + index, at + 1, lots=demand, tif="ioc"))
        if grant: expected.append((1000 + index, 100, grant))
    value = request(events, commands, balances=200000, age=1000)
    value = replace(value, as_of=400, order_bundle=replace(value.order_bundle,
        profile=replace(value.order_bundle.profile, maximum_orders=256)))
    result = run(value)
    assert fills(result) == expected
    assert result.nav == 200000
    native = result.native.order_execution.liquidity
    assert native.counters[3] == total
    assert native.level_values.reshape(-1, 5)[0][:4].tolist() == [100, displayed, consumed, displayed - consumed]
