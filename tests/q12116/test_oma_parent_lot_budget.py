"""Public native sliced entry retains actual lots while a cancel is in flight."""
from dataclasses import replace

from quantbt.core.order_algorithms import AlgorithmSlicing
from tests.algorithms_q12110.test_q12110_public import (
    assert_finances, balances, commands, fills, opportunity, request, run, task, template,
)


def test_sliced_parent_100_reserves_30_live_and_releases_only_its_real_remainder():
    slicing = AlgorithmSlicing(child_count=70, minimum_child_count=1, cadence_ns=5, twap=True)
    spec = task(slicing, deadline_at=24, place=template(demand_count=100))
    early = opportunity(1, 3, 40)
    value = request(spec, opportunities=(early,), cancel_latency=5, feedback_latency=2)
    prefix = run(replace(value, as_of=8))
    counts = prefix.summary()["algorithms"]["tasks"][0]["counts"]
    assert (counts["original_target_count"], counts["actual_filled_count"]) == (100, 40)
    assert (counts["actual_pending_count"], counts["actual_unreleased_count"]) == (30, 30)
    assert balances(prefix)[(0, 0)][:2] == (13000, 3000)
    issued = commands(prefix)
    assert [(row["order_id"], row["demand_count"]) for row in issued if row["command_kind"] == 0] == [(100, 70)]
    assert [row["requested_at"] for row in issued if row["command_kind"] == 1] == [7]

    # All 30 of the old child's remaining lots fill before the cancel can
    # take effect at 12. They count once against the original 100.
    late = opportunity(2, 10, 30)
    later = opportunity(3, 19, 20)
    suffix = replace(value, order_bundle=replace(value.order_bundle, opportunities=(early, late, later)))
    result = run(suffix)
    assert [(row["economic_at"], row["order_id"], row["fill_delta_lots"]) for row in fills(result)] == [
        (3, 100, 40), (10, 100, 30), (19, 101, 20),
    ]
    replacement, = [row for row in commands(result) if row["command_kind"] == 0 and row["order_id"] != 100]
    assert replacement["requested_at"] >= 12 and replacement["demand_count"] == 30
    counts = result.summary()["algorithms"]["tasks"][0]["counts"]
    assert (counts["actual_filled_count"], counts["actual_terminal_unfilled_count"]) == (90, 10)
    assert_finances(result, quote=11000, base=90)
