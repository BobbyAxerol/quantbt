"""Independent tiny expected source inventories, never actual-source acceptance."""
from copy import deepcopy
from dataclasses import replace

import pytest

from test_checkpoint_reader import pack
from tools.q121_runtime.limited165.checkpoint_reader import decode_bootstrap, decode_checkpoint
from tools.q121_runtime.limited165 import checkpoint_scan as scanner
from tools.q121_runtime.limited165.source import Row
from tools.q121_runtime.limited165.units import MS


def case(*, scenario="BASE", offsets=(10, 20)):
    return dict(case_id="W0-"+scenario, window_id="W0", scenario=scenario,
        probe_slots=[dict(slot=i, probe_id=i, order_id=i, command_id=i, decision_offset_ms=at,
                         reference_level=1, quote_fee_inclusive_cap_usdt="1")
                     for i, at in enumerate(offsets, 1)])


def scanned(item=None, **kwargs):
    item = pack() if item is None else item
    return scanner.scan_checkpoint(decode_checkpoint(item.encoded, item.plan),
                                   decode_bootstrap(item.boot_raw, item.plan), case(**kwargs))


def test_tied_groups_tombstones_and_arrival_prefix_numeric_oracle():
    result = scanned()
    assert (result["rows"], result["timestamp_groups"], result["maximum_source_rows_per_timestamp"]) == (5, 4, 2)
    assert result["source_retained_key_union_upper"] == 4 and result["zero_updates"] == 2
    assert result["maximum_lowered_retained_keys_including_tombstones"] == 4
    assert result["terminal_lowered_retained_keys"] == 4 and result["terminal_zero_or_tombstone_keys"] == 2
    assert (result["source_events"], result["fx_events"], result["projected_input_and_command_clock_density_max"]) == (6, 5, 4)
    assert result["invalidation_dependencies"] == [
        dict(event_id=100004, at=270*MS+1, reason_code=2, causes=(10005, 100003))]
    a, b = result["arrivals"]
    assert (a["at"], a["closed_source_prefix"], a["source_row"]) == (11*MS, 4, 3)
    assert a["eligible_displayed_levels"] == [[10000, 2_000_000, 10*MS, 3]]
    assert (a["fill_depth_upper"], a["displayed_lots_upper"]) == (1, 2_000_000)
    assert b["eligible_displayed_levels"] == [[10001, 1_000_000, 20*MS, 4]]
    assert b["closed_source_prefix"] == 5
    assert all(a["shared_consumption"] == "NOT_SIMULATED_NOT_ADDITIVE" for a in (a, b))
    assert result["full_output_bound"] == "UNKNOWN_HOLD" and result["shifted_internal_scheduler_fanout"] is None
    assert result["actual_getter_counts_and_encoded_bytes"] is None and not result["actual_source_certified"]
    assert result["financial_execution"] == "NOT_RUN"


def test_arrival_closes_whole_equal_timestamp_group_and_observes_deletion():
    item = pack(rows=(Row(1, 0, "snapshot", ((1, 9900, 4_000_000), (-1, 10000, 4_000_000)), "synthetic.data"),
                      Row(2, 11*MS, "absolute", ((-1, 10000, 0),), "synthetic.data")))
    result = scanned(item, offsets=(10,))
    arrival, = result["arrivals"]
    assert arrival["closed_source_prefix"] == 3 and arrival["source_row"] == 2
    assert arrival["fill_depth_upper"] == arrival["displayed_lots_upper"] == 0
    invalid = result["invalidation_dependencies"][0]
    assert invalid == dict(event_id=100001, at=11*MS, reason_code=1, causes=(10002,))


def test_competition_is_shared_upper_not_invented_double_fills():
    result = scanned(scenario="COMPETE", offsets=(10, 10))
    a, b = result["arrivals"]
    assert a["eligible_displayed_levels"] == b["eligible_displayed_levels"]
    assert a["shared_consumption"] == b["shared_consumption"] == "NOT_SIMULATED_NOT_ADDITIVE"
    assert "fills" not in result and "equity" not in result


def test_labeled_gap_holds_all_post_gap_commands_and_preserves_causes():
    result = scanned(scenario="GAP", offsets=(500, 600))
    assert not result["arrivals"] and all(s["disposition"] == "BLOCKED" for s in result["slots"])
    assert any(e["at"] == 500*MS and e["reason_code"] == 3 for e in result["invalidation_dependencies"])


def test_bootstrap_age_unknown_is_not_freshened_by_tail():
    rows = (Row(1, 0, "absolute", ((1, 9900, 4_000_000),), "synthetic.data"),)
    result = scanned(pack(rows=rows, missing=False), offsets=(10,))
    assert result["bootstrap_individual_ages"] == "UNKNOWN_NOT_REFRESHED"
    assert not result["bootstrap_missing"]
    assert result["source_retained_key_union_upper"] == 2
    assert result["arrivals"] == [] and result["slots"][0]["disposition"] == "BLOCKED"


def test_global_age_equality_at_decision_does_not_freshen_arrival():
    opening = pack().value["rows"][0]
    item = pack(rows=(Row(opening[0], opening[1], opening[2], opening[3], opening[4]),))
    result = scanned(item, offsets=(250,))
    arrival, = result["arrivals"]
    assert arrival["unavailable_reason"] == "GLOBAL_BOOK_STALE"
    assert arrival["fill_depth_upper"] == arrival["displayed_lots_upper"] == 0


def test_depth_is_ranked_before_stale_filter_not_promoted_from_401():
    levels = ((1, 9900, 4_000_000),) + tuple((-1, p, 1_000_000) for p in range(10001, 10401))
    item = pack(rows=(Row(1, 0, "snapshot", levels, "synthetic.data"),
                      Row(2, 249*MS, "absolute", ((1, 9900, 4_000_000), (-1, 10400, 1_000_000)), "synthetic.data"),
                      Row(3, 251*MS, "absolute", ((-1, 10000, 1_000_000),), "synthetic.data")))
    c = case(offsets=(250,)); c["probe_slots"][0]["reference_level"] = 400
    result = scanner.scan_checkpoint(decode_checkpoint(item.encoded, item.plan), decode_bootstrap(item.boot_raw, item.plan), c)
    assert result["slots"][0]["price_ticks"] == 10400
    arrival, = result["arrivals"]
    assert arrival["eligible_displayed_levels"] == [[10000, 1_000_000, 251*MS, 3]]
    assert arrival["fill_depth_upper"] == 1  # Fresh10400 is rank401, not promoted over stale rows.


def test_oversized_tied_group_is_held_not_sampled():
    opening = pack().value["rows"][0]
    rows = (Row(opening[0], opening[1], opening[2], opening[3], opening[4]),) + tuple(
        Row(i, 0, "absolute", (), "synthetic.data") for i in range(2, 130))
    with pytest.raises(ValueError, match="SOURCE_TIMESTAMP_DENSITY_CAP"): scanned(pack(rows=rows))


def test_future_mutation_cannot_change_earlier_slot_or_arrival_inventory():
    original = pack()
    rows = tuple(Row(*r[:3], tuple(tuple(v) for v in r[3]), r[4]) for r in original.value["rows"])
    altered = rows[:-1] + (replace(rows[-1], levels=((-1, 10003, 999),)),)
    a, b = scanned(original), scanned(pack(rows=altered))
    assert a["slots"] == b["slots"] and a["arrivals"] == b["arrivals"]
    assert a["source_key_sha256"] != b["source_key_sha256"]


def test_repeat_is_deterministic_detached_and_input_immutable():
    item = pack(); before = deepcopy(item.value)
    a, b = scanned(item), scanned(item)
    assert a == b and item.value == before
    a["arrivals"][0]["eligible_displayed_levels"].clear()
    assert b["arrivals"][0]["fill_depth_upper"] == 1


def test_wrong_bootstrap_identity_rejects_before_lowering(monkeypatch):
    item = pack(); decoded = decode_checkpoint(item.encoded, item.plan)
    opening = decode_bootstrap(item.boot_raw, item.plan)
    def forbidden(*args, **kwargs): raise AssertionError("identity checked too late")
    monkeypatch.setattr(scanner, "lower", forbidden)
    with pytest.raises(ValueError, match="BOOTSTRAP_IDENTITY"):
        scanner.scan_checkpoint(decoded, replace(opening, plan_sha256="f"*64), case())


@pytest.mark.parametrize("damage,error", [("window", "SCAN_CASE"), ("scenario", "SCAN_CASE"),
    ("count", "SCAN_CASE"), ("offset", "SCAN_SLOT"), ("bool", "SCAN_SLOT"), ("duplicate", "DUPLICATE_SLOT")])
def test_case_and_slot_bounds_before_lower(damage, error, monkeypatch):
    item = pack(); c = case()
    if damage == "window": c["window_id"] = "W1"
    elif damage == "scenario": c["scenario"] = "UNKNOWN"
    elif damage == "count": c["probe_slots"] *= 3
    elif damage == "offset": c["probe_slots"][0]["decision_offset_ms"] = 1000
    elif damage == "bool": c["probe_slots"][0]["probe_id"] = True
    elif damage == "duplicate": c["probe_slots"][1]["probe_id"] = 1
    def forbidden(*args, **kwargs): raise AssertionError("case checked too late")
    monkeypatch.setattr(scanner, "lower", forbidden)
    with pytest.raises(ValueError, match=error):
        scanner.scan_checkpoint(decode_checkpoint(item.encoded, item.plan), decode_bootstrap(item.boot_raw, item.plan), c)


def test_huge_quote_exponent_is_rejected_before_lowering(monkeypatch):
    item = pack(); c = case(); c["probe_slots"][0]["quote_fee_inclusive_cap_usdt"] = "1e1000000000"
    def forbidden(*args, **kwargs): raise AssertionError("unsafe quote reached sizing")
    monkeypatch.setattr(scanner, "lower", forbidden)
    with pytest.raises(ValueError, match="DECIMAL_BOUND"):
        scanner.scan_checkpoint(decode_checkpoint(item.encoded, item.plan), decode_bootstrap(item.boot_raw, item.plan), c)


def test_key_and_output_caps_fail_closed_without_truncation(monkeypatch):
    monkeypatch.setattr(scanner, "KEY_CAP", 3)
    with pytest.raises(ValueError, match="SCAN_KEY_BOUND"): scanned()
    monkeypatch.setattr(scanner, "KEY_CAP", 65_536)
    monkeypatch.setattr(scanner, "OUTPUT_CAP", 1)
    with pytest.raises(ValueError, match="SCAN_OUTPUT_BOUND"): scanned()
