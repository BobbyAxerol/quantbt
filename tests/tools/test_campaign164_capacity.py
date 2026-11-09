"""Pure hand-count witnesses; no loader, account, native import or saved I/O."""

from dataclasses import FrozenInstanceError, replace

import pytest

from tools.q121_runtime.campaign164_capacity import (
    DAY_NS, HOUR_NS, PUBLIC_MAX_SNAPSHOTS, CapacityClocks, analyze_capacity,
)


H = HOUR_NS
D = DAY_NS


def clocks(**changes):
    return replace(CapacityClocks(
        opening_at_ns=0, horizon_ns=6 * H, configured_at_ns=0,
        first_entry_ns=H, last_exit_ns=4 * H, repay_at_ns=4 * H + 1,
        package_deadline_ns=6 * H, action_times_ns=(H, 4 * H),
        accrual_times_ns=(), grid_times_ns=(0, 3 * H, 6 * H),
        risk_update_times_ns=(H, 4 * H),
    ), **changes)


def bars(stop=6 * H):
    # Includes a source row whose close is past horizon.
    return tuple((at, "10.00", "11.00") for at in range(0, stop + H, H))


def estimate(c=None, *, spot=None, perpetual=None, funding=()):
    return analyze_capacity(bars() if spot is None else spot,
                            bars() if perpetual is None else perpetual,
                            funding, clocks=clocks() if c is None else c)


def components(items):
    return {item.name: item.count for item in items}


def test_small_timeline_counts_typed_events_feedback_and_timer_union_by_hand():
    r = estimate(funding=((2 * H, "0.001"),))
    # 12 closes + 2 funding nodes + 4 action refreshes + terms + config + 2 risk.
    assert r.typed_input_snapshot_lower_bound == 22 + 5
    assert dict(r.source_counts)["base_external_carry_events"] == 18
    assert components(r.conditional_components) == {
        "carry_valuation_feedback": 18,
        "risk_valuation_feedback": 2,
        "distinct_active_client_wakes_including_entry_repay": 5,
    }
    assert r.mandatory_client_wake_times_ns == (H, 2 * H, 3 * H, 4 * H, 4 * H + 1)
    assert r.conditional_snapshot_lower_bound == 52
    assert r.status == "NEEDS_NATIVE_PILOT" and r.actual_snapshot_count is None
    assert r.conditional_exceeds_public_cap is False
    assert all(item.source_refs for item in r.typed_event_components + r.boundary_components
               + r.conditional_components)


def test_same_clock_sources_are_distinct_but_do_not_each_add_a_wake():
    before = estimate()
    after = estimate(funding=((H, "0"), (4 * H, "0")))
    # Two entitlement/payment pairs add four input AND four feedback nodes.
    # Entry/exit clocks already have marks, FX, risk feedback and an entry timer.
    assert after.conditional_snapshot_lower_bound - before.conditional_snapshot_lower_bound == 8
    assert after.mandatory_client_wake_times_ns == before.mandatory_client_wake_times_ns


def test_feedback_before_and_after_active_interval_does_not_add_active_wakes():
    c = clocks(first_entry_ns=2 * H, action_times_ns=(2 * H, 4 * H),
               risk_update_times_ns=(2 * H, 4 * H))
    r = estimate(c, funding=((H, "0"), (5 * H, "0")))
    assert components(r.conditional_components)["carry_valuation_feedback"] == 20
    assert r.mandatory_client_wake_times_ns == (2 * H, 3 * H, 4 * H, 4 * H + 1)
    # Configuration-clock terms are excluded from feedback, not from typed inputs.
    assert components(r.typed_event_components)["borrow_terms"] == 1


def test_horizon_includes_close_and_funding_but_excludes_later_source_rows():
    r = estimate(funding=((6 * H, "0"), (6 * H + 1, "0")))
    assert dict(r.source_counts)["spot_closes"] == 6
    assert dict(r.source_counts)["funding_records"] == 1
    assert components(r.conditional_components)["carry_valuation_feedback"] == 18
    assert components(r.boundary_components) == {
        "opening_boundary": 1, "declared_grid_boundaries": 3, "closing_boundary": 1,
    }
    assert r.missing_close_times_ns == ()


def test_preload_close_at_opening_is_not_a_new_account_event():
    c = clocks(opening_at_ns=H, configured_at_ns=H, first_entry_ns=2 * H,
               action_times_ns=(2 * H, 4 * H), risk_update_times_ns=(2 * H, 4 * H),
               grid_times_ns=(H, 6 * H))
    # The 00:00 candle is only a prior funding reference for H+1, not a close
    # event at opening H. Funding exactly at opening is excluded as well.
    r = estimate(c, funding=((H, "0"), (H + 1, "0")))
    assert dict(r.source_counts)["spot_closes"] == 5
    assert dict(r.source_counts)["funding_records"] == 1
    assert r.typed_input_snapshot_lower_bound == 24
    assert components(r.conditional_components)["carry_valuation_feedback"] == 16
    assert r.mandatory_client_wake_times_ns == (2 * H, 3 * H, 4 * H, 4 * H + 1)
    assert r.conditional_snapshot_lower_bound == 46


def test_horizon_before_repayment_cannot_claim_a_continuous_loan_bound():
    r = estimate(clocks(horizon_ns=4 * H, grid_times_ns=(0, 4 * H)))
    assert r.status == "UNKNOWN"
    assert r.conditional_snapshot_lower_bound is r.conditional_exceeds_public_cap is None
    assert r.conditional_components == r.mandatory_client_wake_times_ns == ()
    assert any("horizon" in reason for reason in r.source_blockers)
    assert dict(r.source_counts)["spot_closes"] == 4


def test_missing_hour_is_not_fabricated_or_treated_as_an_extra_timer():
    one_gap = tuple(row for row in bars() if row[0] != 2 * H)
    r, full = estimate(spot=one_gap), estimate()
    assert r.missing_close_times_ns == (("spot", 3 * H),)
    assert r.status == "NEEDS_NATIVE_PILOT"
    assert r.conditional_snapshot_lower_bound == full.conditional_snapshot_lower_bound - 2
    assert r.mandatory_client_wake_times_ns == full.mandatory_client_wake_times_ns


def test_missing_action_open_and_funding_reference_are_unknown_not_zero_fills():
    missing = tuple(row for row in bars() if row[0] != H)
    r = estimate(perpetual=missing, funding=((2 * H + 7, "0"),))
    assert r.status == "UNKNOWN" and r.conditional_snapshot_lower_bound is None
    assert any("action open" in reason for reason in r.source_blockers)
    assert any("funding reference" in reason for reason in r.source_blockers)
    assert dict(r.source_counts)["action_price_updates"] == 3
    assert r.actual_snapshot_count is None


def test_late_funding_milliseconds_add_only_their_distinct_active_clock():
    r = estimate(funding=((2 * H, "0"), (2 * H + 7_000_000, "0")))
    assert 2 * H + 7_000_000 in r.mandatory_client_wake_times_ns
    assert components(r.conditional_components)["distinct_active_client_wakes_including_entry_repay"] == 6
    assert dict(r.source_counts)["funding_events"] == 4


def test_daily_accrual_is_explicit_noncapitalizing_and_coincident_grid_is_separate():
    c = clocks(horizon_ns=3 * D, last_exit_ns=2 * D + H, repay_at_ns=2 * D + H + 1,
               package_deadline_ns=3 * D, action_times_ns=(H, 2 * D + H),
               accrual_times_ns=(D, 2 * D), grid_times_ns=(D, 2 * D, 3 * D),
               risk_update_times_ns=())
    source = bars(3 * D)
    r = estimate(c, spot=source, perpetual=source)
    assert components(r.typed_event_components)["explicit_daily_accruals"] == 2
    # An explicit accrual adds input+feedback; marks already cause each daily wake.
    assert r.mandatory_client_wake_times_ns.count(D) == 1
    assert components(r.boundary_components)["declared_grid_boundaries"] == 3
    missing = estimate(replace(c, accrual_times_ns=(D,)), spot=source, perpetual=source)
    assert missing.status == "UNKNOWN" and missing.conditional_snapshot_lower_bound is None
    assert any("daily" in reason for reason in missing.source_blockers)


@pytest.mark.parametrize("changes", [
    {"locus": "native"}, {"capitalizing": True}, {"feedback_latency_ns": 1},
    {"submit_latency_ns": 1}, {"package_deadline_ns": 4 * H + 1},
])
def test_unsupported_semantics_do_not_reuse_client_proof(changes):
    r = estimate(clocks(**changes))
    assert r.status == "UNKNOWN" and r.conditional_snapshot_lower_bound is None


@pytest.mark.parametrize("field", [
    "action_times_ns", "risk_update_times_ns", "grid_times_ns", "accrual_times_ns",
])
def test_duplicate_or_reversed_declared_clocks_are_rejected(field):
    for values in ((H, H), (2 * H, H)):
        with pytest.raises(ValueError, match="strictly increasing"):
            estimate(clocks(**{field: values}))


def test_fact_clocks_and_mutable_or_nonliteral_inputs_are_rejected():
    for source in (bars() + (bars()[-1],), tuple(reversed(bars()))):
        with pytest.raises(ValueError, match="strictly increasing"):
            estimate(spot=source)
    with pytest.raises(ValueError, match="duplicate clocks"):
        estimate(funding=((H, "0"), (H, "0")))
    with pytest.raises(ValueError, match="immutable"):
        estimate(spot=list(bars()))
    with pytest.raises(ValueError, match="decimal text"):
        estimate(spot=((0, "NaN", "1"),))
    with pytest.raises(ValueError, match="int64"):
        estimate(clocks(first_entry_ns=True))


def test_accrual_cannot_be_before_draw_or_at_or_after_repayment():
    for at in (0, H, 4 * H + 1, 5 * H):
        with pytest.raises(ValueError, match="after draw and before repayment"):
            estimate(clocks(accrual_times_ns=(at,)))


def test_outputs_are_immutable_and_cap_is_not_a_parameter_or_an_admission():
    c = clocks()
    r = estimate(c)
    assert PUBLIC_MAX_SNAPSHOTS == 100_000
    assert r.actual_snapshot_count is None
    assert any("upper bound" in limit for limit in r.limits)
    with pytest.raises(FrozenInstanceError):
        c.horizon_ns = 0
    with pytest.raises(FrozenInstanceError):
        r.conditional_snapshot_lower_bound = 0
    with pytest.raises(FrozenInstanceError):
        r.typed_event_components[0].count = 0


def test_distinct_modeled_opportunities_require_matches_even_without_orders():
    base=estimate();enabled=estimate(clocks(include_modeled_opportunities=True))
    # Two actions * two symbols * two sides: eight inputs, eight matching nodes.
    assert components(enabled.typed_event_components)["unique_modeled_opportunities"]==8
    assert components(enabled.conditional_components)["mandatory_opportunity_matches"]==8
    assert enabled.typed_input_snapshot_lower_bound==base.typed_input_snapshot_lower_bound+8
    assert enabled.conditional_snapshot_lower_bound==base.conditional_snapshot_lower_bound+16
    assert enabled.mandatory_client_wake_times_ns==base.mandatory_client_wake_times_ns


def test_modeled_opportunity_count_cannot_be_enabled_by_truthy_nonboolean():
    with pytest.raises(ValueError,match="must be boolean"):
        estimate(clocks(include_modeled_opportunities=1))
