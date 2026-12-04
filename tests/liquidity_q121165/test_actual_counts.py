"""Pure input arithmetic, not source/native financial qualification."""
from copy import deepcopy
from dataclasses import FrozenInstanceError

import pytest

from tools.q121_runtime.limited165.actual_counts import derive


def inventory(depths=(1, 1, 5)):
    return dict(schema="quantbt.q121165.checkpoint_scan.v1",
        status="SOURCE_INVENTORY_ONLY_NOT_EXECUTION", financial_execution="NOT_RUN",
        slots=[dict(probe_id=i, disposition="COMMAND_PREPARED_NOT_RUN" if i < len(depths)
                    else "BLOCKED") for i in range(4)],
        arrivals=[dict(probe_id=i, fill_depth_upper=d,
                       eligible_displayed_levels=[[j, 1, 0, 0] for j in range(d)])
                  for i, d in enumerate(depths)],
        source_events=10630, fx_events=8035,
        projected_input_and_command_clock_density_max=2,
        source_retained_key_union_upper=2048,
        maximum_lowered_retained_keys_including_tombstones=2048)


def test_fx_trace_and_tombstones_are_not_reduced_to_order_counts():
    raw = inventory()
    before = deepcopy(raw)
    c = derive(raw)
    assert (c.commands, c.fills, c.reports, c.operations, c.postings) == (3, 7, 10, 13, 33)
    assert (c.carry_rows, c.retained_levels, c.staging_operations) == (8035, 2048, 6)
    assert c.scheduler_total == 39952 and c.scheduler_per_clock == 33
    assert raw == before
    with pytest.raises(FrozenInstanceError):
        c.fills = 0


def test_gap_has_zero_orders_not_zero_source_or_audit_work():
    raw = inventory(())
    raw.update(source_events=46, fx_events=45)
    c = derive(raw)
    assert (c.commands, c.fills, c.reports, c.operations, c.postings) == (0, 0, 0, 0, 0)
    assert c.carry_rows == 45 and c.scheduler_total == 191


def test_competing_arrival_bounds_are_upper_bounds_not_additive_liquidity():
    c = derive(inventory((1, 1, 1, 1)))
    assert c.fills == 4 and c.reports == 8
    assert "filled_lots" not in c.record() and "native_authorized" not in c.record()


@pytest.mark.parametrize("key,value", [
    ("schema", "forged"), ("status", "PASS"), ("financial_execution", "PASS"),
    ("source_events", 100001), ("source_events", True), ("fx_events", -1),
    ("projected_input_and_command_clock_density_max", 129),
    ("source_retained_key_union_upper", 10),
])
def test_wrong_domain_is_not_a_certificate(key, value):
    raw = inventory(); raw[key] = value
    with pytest.raises(ValueError):
        derive(raw)


def test_duplicate_arrival_cannot_reduce_upper_bound():
    raw = inventory()
    raw["arrivals"].append(raw["arrivals"][0])
    with pytest.raises(ValueError):
        derive(raw)


def test_depth_count_must_match_unique_prices():
    raw = inventory()
    raw["arrivals"][0]["eligible_displayed_levels"] = []
    with pytest.raises(ValueError):
        derive(raw)


def test_staging_bound_rejects_more_than_61_prices():
    with pytest.raises(ValueError):
        derive(inventory((62,)))
