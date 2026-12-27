"""Keep the streaming score-v1 contract distinct from additive cold reports."""

import math

import numpy as np

SCORE_REPORT_KEYS = frozenset((
    "initial_capital", "final_equity", "total_return_pct", "cagr_pct", "sharpe",
    "sortino", "calmar", "omega", "max_drawdown_pct", "avg_drawdown_pct",
    "max_dd_duration_days", "avg_dd_duration_days", "profit_factor",
    "long_hitrate_pct", "short_hitrate_pct", "avg_win_pct", "avg_loss_pct",
    "expectancy_pct", "num_trades", "liquidated",
))
COLD_REPORT_KEYS = frozenset(("period_expected_return_pct", "position_state_count", "metric_population"))
MODELED_EVENT_V2_REPORT_KEYS = frozenset(("closed_outcomes_v1", "ohlcv_execution_assumptions_v1"))


def assert_scalar_report_parity(metrics, audit, *, atol, modeled_event_v2=False):
    report = audit.full_report()
    expected_keys = SCORE_REPORT_KEYS | COLD_REPORT_KEYS
    if modeled_event_v2:
        expected_keys |= MODELED_EVENT_V2_REPORT_KEYS
        assert MODELED_EVENT_V2_REPORT_KEYS.isdisjoint(metrics)
        assumptions = dict(report["ohlcv_execution_assumptions_v1"])
        assert assumptions.pop("summary").startswith("RETIRED for new strategies. Unordered OHLCV:")
        assert assumptions == {
            "schema": "quantbt.ohlcv.execution-assumptions.v1",
            "contract_id": "event_lifecycle_v2_next_bar_close",
            "certification_scope": "DECLARED_MODEL_ONLY",
            "sequence_basis": "UNORDERED_BAR_RANGE",
            "path": None,
            "observed_intrabar_order": False,
            "joint_sequence_certified": False,
            "individual_fill_ambiguity_is_joint_sequence_proof": False,
            "pnl_bounds_established": False,
            "lifecycle_status": "RETIRED",
            "supports_limit_entry": True,
        }
        assert report["closed_outcomes_v1"] == {
            "version": "quantbt.closed-outcomes-report.v1",
            "status": "unavailable",
            "reason": "typed executed-outcome source authority unavailable",
            "population": "closed_position_episode",
            "metrics": [],
            "source": None,
            "source_identity": None,
            "contract": None,
            "contract_identity": None,
            "result_identity": None,
            "input_identity": None,
            "currency": None,
            "provenance": {},
            "closed_action": {
                "status": "unavailable",
                "reason": "native authoritative action roster and closed_action contract unavailable",
                "metrics": [],
            },
        }
    assert set(report) == expected_keys
    assert SCORE_REPORT_KEYS <= metrics.keys()
    for key in SCORE_REPORT_KEYS:
        expected, actual = report[key], metrics[key]
        if isinstance(expected, (float, int, np.floating, np.integer)) and not isinstance(expected, bool):
            if math.isinf(float(expected)):
                assert math.isinf(float(actual)) and (float(actual) > 0.0) == (float(expected) > 0.0)
            else:
                np.testing.assert_allclose(actual, expected, rtol=0.0, atol=atol)
        else:
            assert actual == expected
    # These are post-execution report fields, not retained streaming-score paths.
    assert report["position_state_count"] == metrics["num_trades"]
    daily = audit.equity.resample("1D").last().dropna().to_numpy(dtype=np.float64)
    if len(daily) >= 2:
        base = daily[:-1]
        values = np.divide(daily[1:] - base, base, out=np.zeros(len(base)), where=base != 0.0)
        population = "observed_daily_equity_returns"
    else:
        values = audit.returns.to_numpy(dtype=np.float64)
        population = "finite_bar_returns"
    values = values[np.isfinite(values)]
    np.testing.assert_allclose(report["period_expected_return_pct"], np.mean(values) * 100.0,
                               rtol=0.0, atol=atol)
    for key in ("sharpe", "sortino", "omega", "profit_factor", "period_expected_return_pct"):
        assert report["metric_population"][key]["population"] == population
        assert report["metric_population"][key]["sample_count"] == len(values)
