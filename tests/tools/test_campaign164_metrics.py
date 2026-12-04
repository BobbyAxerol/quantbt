"""Literal actual-fill counts and daily boundaries, without financial execution."""
from fractions import Fraction
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.campaign164_metrics import (
    DAY, Q, account_report, activity, daily_indices, economics, fee_control,
)
from tools.q121_runtime.family164_oracle import _Fill


def fill(at, quantity, symbol=1, price=100, fee=0):
    return _Fill(at, at, symbol, quantity, Fraction(price), fee)


def slots():
    return tuple(NS(identifier=i+1, entry=(1+7*i)*DAY, exit=(8+7*i)*DAY) for i in range(3))


def counts(fills, boundaries=(), start=0, stop=22*DAY):
    return activity(fills, slots(), boundaries, start=start, stop=stop)


def test_empty_fills_are_inactive_without_invented_campaigns():
    report = counts([])
    assert (report["fills"], report["closed_campaigns"], report["carry_boundaries"]) == (0, 0, 0)
    assert report["inactive_slots"] == 3 and report["campaigns"] == []
    assert all(v["status"] == "INSUFFICIENT" for v in report["support"].values())


def test_partial_exits_across_multiple_weeks_close_one_campaign():
    report = counts([fill(DAY, 10), fill(8*DAY, -4), fill(15*DAY, -6)])
    assert report["fills"] == 3 and report["closed_campaigns"] == 1
    assert report["open_campaigns_at_end"] == 0
    assert report["campaigns"] == [dict(opened_at=DAY, closed_at=15*DAY, fills=3)]


def test_unclosed_partial_is_not_a_closed_campaign_or_an_inactive_week():
    report = counts([fill(DAY, 10), fill(8*DAY, -4)])
    assert report["closed_campaigns"] == 0 and report["open_campaigns_at_end"] == 1
    assert report["weekly_slots"][-1]["fills"] == 0
    assert report["weekly_slots"][-1]["active"] is True
    assert report["inactive_slots"] == 0


def test_spot_and_hedge_must_both_be_flat_to_close():
    fills = [fill(DAY, 10, 0), fill(DAY, -10), fill(8*DAY, -10, 0), fill(15*DAY, 10)]
    report = counts(fills, [DAY, 2*DAY, 8*DAY, 15*DAY, 16*DAY])
    assert report["closed_campaigns"] == 1 and report["carry_boundaries"] == 3
    assert report["campaigns"][0]["closed_at"] == 15*DAY


def test_exit_and_reentry_at_one_frontier_are_two_actual_episodes():
    report = counts([fill(DAY, 10), fill(8*DAY, -10), fill(8*DAY, -7), fill(15*DAY, 7)])
    assert report["closed_campaigns"] == 2
    assert [c["fills"] for c in report["campaigns"]] == [2, 2]


def test_carry_uses_strict_pre_boundary_lots_not_same_clock_entry():
    report = counts([fill(DAY, 10), fill(8*DAY, -10)], [DAY, 2*DAY, 8*DAY, 9*DAY])
    assert report["carry_boundaries"] == 2
    assert report["inactive_slots"] == 1


def test_calendar_split_preserves_the_campaign_and_overlapping_week():
    fills = [fill(DAY, 10), fill(15*DAY, -10)]
    before, after = counts(fills, stop=10*DAY), counts(fills, start=10*DAY)
    assert before["closed_campaigns"] == 0 and before["open_campaigns_at_end"] == 1
    assert after["closed_campaigns"] == 1 and after["open_campaigns_at_end"] == 0
    assert after["campaigns"][0]["opened_at"] == DAY
    assert after["weekly_slots"][0]["slot"] == 2
    assert after["weekly_slots"][0]["active"] is True


@pytest.mark.parametrize("fills", [[fill(2*DAY, 1)], [fill(DAY, -1, 0)],
    [fill(8*DAY, 1), fill(DAY, -1)], [fill(DAY, 2), fill(8*DAY, -3)]])
def test_unregistered_or_unsupported_actual_paths_reject(fills):
    with pytest.raises(ValueError):
        counts(fills)


def boundary_buffers():
    times = [0, 0, DAY, DAY, 2*DAY, 2*DAY]
    return dict(clocks=np.array([[t]*4 for t in times], dtype=np.int64),
        kinds=np.array([0, 1, 1, 4, 4, 5]), nav=np.array([100., 999., 999., 110., 99., 99.]),
        valid=np.ones(6, dtype=bool))


def test_daily_selection_ignores_events_and_deduplicates_grid_closing():
    buffers = boundary_buffers()
    assert daily_indices(buffers, 0, 2*DAY) == [0, 3, 5]
    assert daily_indices(buffers, DAY, 2*DAY) == [3, 5]


def test_conflicting_grid_closing_or_missing_daily_mark_cannot_be_hidden():
    buffers = boundary_buffers()
    buffers["nav"][-1] += 1
    with pytest.raises(AssertionError, match="shared boundary"):
        daily_indices(buffers, 0, 2*DAY)
    buffers = boundary_buffers()
    buffers["kinds"][3] = 1
    with pytest.raises(ValueError, match="complete exact"):
        daily_indices(buffers, 0, 2*DAY)


def test_daily_reducer_has_two_returns_not_an_opening_zero_return():
    points = [dict(at=t, nav=v, account_opening_at=0) for t, v in ((0, 100.), (DAY, 110.), (2*DAY, 99.))]
    report = account_report(points, "literal-two-days")
    metrics = {m["metric_id"]: m for m in report["metrics"]}
    assert metrics["reporting.period.count"]["value"] == 2
    assert metrics["reporting.period.mean_arithmetic"]["value"] == pytest.approx(0., abs=1e-15)
    assert metrics["reporting.account.total_return"]["value"] == pytest.approx(-.01)
    assert report["provenance"]["partial_periods"] == 0
    json.dumps(report, allow_nan=False)


def test_undefined_returns_are_null_with_status_not_nan_or_infinity():
    points = [dict(at=t, nav=v, account_opening_at=0) for t, v in ((0, 100.), (DAY, 0.), (2*DAY, 0.))]
    report = account_report(points, "literal-bankruptcy")
    metric = next(m for m in report["metrics"] if m["metric_id"] == "reporting.period.sharpe")
    assert metric["value"] is None and metric["status"] == "undefined"
    assert account_report(points[1:], "nonpositive-baseline")["status"] == "undefined"
    json.dumps(report, allow_nan=False)


def test_hand_encoded_spot_wallet_exposes_spendable_and_continuous_pnl_bridge():
    b = dict(clocks=np.array([[t]*4 for t in (0, DAY, 2*DAY)], dtype=np.int64),
        kinds=np.array([0, 4, 5]), nav=np.array([20000., 19999.96, 20009.96]), valid=np.ones(3, dtype=bool),
        wallet_offsets=np.array([0, 2, 4, 6]), wallet_keys=np.array([[0, 0], [0, 1]]*3),
        wallet_counts=np.array([[20000*Q, 0, 0, 0, 0, 0, 0], [0]*7,
            [1_989_496_000_000, 500_000_000, 0, 0, 0, 0, 0], [Q, 0, 0, 0, 0, 0, 0],
            [1_989_996_000_000, 0, 0, 0, 0, 0, 0], [Q, 0, 0, 0, 0, 0, 0]]),
        position_offsets=np.zeros(4, dtype=np.int64), position_lots=np.array([], dtype=np.int64),
        position_value=np.array([], dtype=float), position_valid=np.array([], dtype=bool),
        price_offsets=np.array([0, 3, 6, 9]), price_keys=np.array([[0, 0], [0, 1], [1, 0]]*3),
        price_values=np.array([1., 100., 100., 1., 100., 100., 1., 110., 100.]))
    result = NS(observation_history=NS(buffers=b), native=NS(carry_trace=np.empty((0, 9), dtype=np.int64)))
    request = NS(observation_plan=NS(opening_at=0), as_of=2*DAY, carry_bundle=NS(events=()),
                 order_bundle=NS(package_bundle=None))
    points = economics(result, request, [fill(DAY, 10000, 0, fee=4_000_000)], dict(fees_quote_count=4_000_000))
    assert points[1]["cash_quote_count"] == 1_989_996_000_000
    assert points[1]["spendable_quote_count"] == 1_989_496_000_000
    assert points[-1]["spot_count"] == Q and points[-1]["perp_lots"] == 0
    assert points[-1]["pnl_since_open_quote"] == pytest.approx(9.96)
    assert abs(points[-1]["pnl_bridge_residual_quote"]) < 1e-8
    json.dumps(points, allow_nan=False)


def test_fee_comparison_first_checks_actual_fills_before_any_identity():
    report = fee_control([fill(DAY, 2)], [fill(DAY, 3)], {}, {})
    assert report["status"] == "REACTIVE_POLICY_DIFFERENCE"
    assert report["fixed_fill_identity"] == "NOT_APPLICABLE"


def test_equal_fill_double_rate_identity_discloses_per_fill_rounding():
    # 1 lot at 0.13: 0.52 counts rounds to 1; doubled rate 1.04 also rounds to 1.
    fills = [fill(DAY, 1, price=Fraction(13, 100), fee=1)]
    base = dict(fees_quote_count=1, terminal_quote_count=20000*Q-1, terminal_nav=20000.-1/Q)
    report = fee_control(fills, fills, base, dict(base))
    assert report["status"] == "PASS_EQUAL_FILL_DOUBLE_RATE_ACCOUNTING"
    assert report["double_fee_rounding_residual_quote_count"] == -1
    wrong = dict(base, terminal_quote_count=base["terminal_quote_count"]-1)
    with pytest.raises(AssertionError, match="double-rate"):
        fee_control(fills, fills, base, wrong)
