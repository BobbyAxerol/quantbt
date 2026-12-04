"""Synthetic algebraic controls; execution belongs to the main runtime owner."""

import json
import math

import numpy as np
import pytest

from quantbt.diagnostics.apf.dependence import (
    metric, mutual_information, pair_diagnostics, pearson, spearman,
)
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.recipes import APFRecipe


def recipe(**kwargs):
    return APFRecipe(0, 1000, "dependence-synthetic-v1", **kwargs)


def test_metric_finite_json_contract():
    assert metric(.25, n=16) == dict(value=.25, reason=None, n=16, unit="ratio", status="VALID")
    for value in (None, math.nan, math.inf, -math.inf, 10**1000):
        result = metric(value, n=4)
        assert result["value"] is None and result["reason"] and result["status"] == "UNDEFINED"
        json.dumps(result, allow_nan=False)
    assert metric(1., "WITHHELD", 2)["value"] is None
    with pytest.raises(EvidenceError):
        metric(1., n=-1)


def test_exact_clone_and_signed_negative_hedge_have_same_mi_ln_two():
    x = np.tile([-1., 1.], 32)
    for sign in (1., -1.):
        panel = pair_diagnostics(x, sign * x, recipe())
        plain = panel["unconditional"]
        assert plain["pearson_simple"]["value"] == pytest.approx(sign)
        assert plain["spearman"]["value"] == pytest.approx(sign)
        assert plain["mutual_information"]["value"] == pytest.approx(math.log(2))
        assert plain["mutual_information"]["unit"] == "nats"
        assert plain["mutual_information"]["estimator"] == "exact_discrete_plugin"
        assert panel["co_loss"]["n"] == (32 if sign == 1 else 0)
        assert panel["finite_quantile_coexceedance"]["probability"]["value"] == (1. if sign == 1 else 0.)


def test_zero_pearson_can_hide_shared_tail_losses():
    # Four shared -3s and 36 balanced, opposite ordinary moves.
    x = np.array([-3.] * 4 + [1., -1.] * 18)
    y = np.array([-3.] * 4 + [-1., 1.] * 18)
    # Centered cross-product = 36 - 36*a*a - 3.6, zero at a=sqrt(.9).
    amplitude = math.sqrt(.9)
    x[4:] *= amplitude
    y[4:] *= amplitude
    panel = pair_diagnostics(x, y, recipe())
    assert panel["unconditional"]["pearson_simple"]["value"] == pytest.approx(0., abs=1e-14)
    assert panel["finite_quantile_coexceedance"]["left_n"] == 4
    assert panel["finite_quantile_coexceedance"]["joint_n"] == 4
    assert panel["finite_quantile_coexceedance"]["probability"]["value"] == 1.
    assert panel["co_loss"]["n"] == 4
    assert panel["co_loss"]["severity_left"]["value"] == 3.
    assert panel["co_loss"]["severity_right"]["value"] == 3.


def test_spearman_uses_average_tied_ranks():
    # Ranks: [1.5,1.5,3,4], [1,2.5,2.5,4]; centered dot=3.75,
    # each squared norm=4.5, giving rho=5/6, not the untied shortcut.
    x, y = [1., 1., 2., 3.], [1., 2., 2., 3.]
    assert spearman(x, y, min_n=4)["value"] == pytest.approx(5 / 6)
    assert pearson(x, y, min_n=4)["value"] != pytest.approx(5 / 6)


@pytest.mark.parametrize("function", [pearson, spearman])
def test_constants_and_small_samples_are_not_zero_correlation(function):
    result = function(np.zeros(32), np.arange(32.))
    assert result["value"] is None and result["reason"] == "CONSTANT_SERIES"
    assert result["status"] == "UNDEFINED" and result["n"] == 32
    result = function([1., 2.], [2., 1.])
    assert result["value"] is None and result["status"] == "INSUFFICIENT"
    assert result["n"] == 2


def test_constant_discrete_mi_is_zero_not_a_correlation_substitute():
    assert mutual_information(np.zeros(32), np.tile([-1., 1.], 16), recipe())["value"] == 0.


def test_exact_discrete_independence_and_inclusive_state_bound():
    x = np.tile([0., 0., 1., 1.], 8)
    y = np.tile([0., 1., 0., 1.], 8)
    assert mutual_information(x, y, recipe())["value"] == pytest.approx(0., abs=1e-15)
    sixteen = np.tile(np.arange(16.), 2)
    supported = mutual_information(sixteen, sixteen, recipe())
    assert supported["value"] == pytest.approx(math.log(16))
    assert supported["states_left"] == 16
    seventeen = np.tile(np.arange(17.), 2)
    assert mutual_information(seventeen, seventeen, recipe())["reason"] == "FIXED_MI_BINS_REQUIRED"


def test_sparse_active_only_panel_is_distinct_from_all_rows():
    x = np.r_[np.zeros(48), np.tile([1., 2.], 8)]
    y = np.r_[np.zeros(48), np.tile([2., 1.], 8)]
    flags = np.r_[np.zeros(48, dtype=bool), np.ones(16, dtype=bool)]
    panel = pair_diagnostics(x, y, recipe(), active_left=flags, active_right=flags)
    assert panel["unconditional"]["pearson_simple"]["value"] == pytest.approx(23 / 31)
    active = panel["active_only"]
    assert active["pearson_simple"]["value"] == pytest.approx(-1.)
    assert active["n"] == active["left_active_n"] == active["either_active_n"] == 16
    assert active["overlap"]["value"] == 1.
    assert active["joint_frequency"]["value"] == .25
    assert active["activity_mi"]["value"] == pytest.approx(-.25 * math.log(.25) - .75 * math.log(.75))
    assert active["mutual_information"]["value"] == pytest.approx(math.log(2))


def test_missing_activity_not_inferred_from_nonzero_returns():
    x = np.tile([-1., 1.], 32)
    for kwargs in ({}, dict(active_left=np.ones(64, dtype=bool))):
        panel = pair_diagnostics(x, x, recipe(), **kwargs)
        assert panel["active_only"]["status"] == "UNAVAILABLE"
        assert panel["active_only"]["pearson_simple"]["value"] is None
        assert panel["unconditional"]["pearson_simple"]["value"] == pytest.approx(1.)


def test_active_intersection_and_no_active_observations():
    x = np.tile([-1., 1.], 32)
    left, right = np.arange(64) < 32, np.arange(64) >= 16
    active = pair_diagnostics(x, x, recipe(), active_left=left, active_right=right)["active_only"]
    assert active["n"] == 16 and active["either_active_n"] == 64
    assert active["overlap"]["value"] == .25
    empty = pair_diagnostics(x, x, recipe(), active_left=left, active_right=~left)["active_only"]
    assert empty["n"] == 0 and empty["pearson_simple"]["status"] == "INSUFFICIENT"
    assert empty["overlap"]["value"] == 0.


def test_insufficient_tail_mass_not_rescued_by_ties():
    x = np.tile([-1., 1.], 16)
    panel = pair_diagnostics(x, x, recipe())
    assert panel["own_tail"]["effective_tail_n"] == pytest.approx(3.2)
    assert panel["own_tail"]["es_left"]["status"] == "INSUFFICIENT"
    coexceedance = panel["finite_quantile_coexceedance"]
    assert coexceedance["left_n"] == 16
    assert coexceedance["probability"]["value"] is None
    assert coexceedance["probability"]["reason"] == "BELOW_MIN_TAIL_MASS"


def test_fractional_tail_es_delegates_to_canonical_owner(monkeypatch):
    import quantbt.diagnostics.apf.dependence as dependence

    calls = []
    canonical = dependence.expected_shortfall

    def traced(losses, confidence, **kwargs):
        calls.append((losses.copy(), confidence, kwargs))
        return canonical(losses, confidence, **kwargs)

    monkeypatch.setattr(dependence, "expected_shortfall", traced)
    x = -np.arange(1., 46.)
    panel = pair_diagnostics(x, x[::-1], recipe())
    # Worst 4.5 observations: losses 45,44,43,42 and half of 41.
    expected = (45 + 44 + 43 + 42 + .5 * 41) / 4.5
    assert panel["own_tail"]["effective_tail_n"] == 4.5
    assert panel["own_tail"]["es_left"]["value"] == pytest.approx(expected)
    assert panel["own_tail"]["es_right"]["value"] == pytest.approx(expected)
    assert len(calls) == 2
    np.testing.assert_array_equal(calls[0][0], -x)
    assert calls[0][1] == .9
    assert calls[0][2] == dict(unit="decimal_return")


def test_baseline_loss_and_own_tail_are_not_the_same_condition():
    x = np.r_[np.full(20, -1.), np.full(20, 1.)]
    y = -2 * x
    panel = pair_diagnostics(x, y, recipe())
    stress = panel["baseline_loss"]
    assert stress["n"] == 20
    assert stress["mean_right"]["value"] == 2.
    assert stress["right_loss_probability"]["value"] == 0.
    assert panel["own_tail"]["es_right"]["value"] == pytest.approx(2.)
    assert panel["co_loss"]["frequency"]["value"] == 0.
    assert panel["co_loss"]["severity_right"]["value"] is None


def test_fixed_bin_boundary_semantics_match_finite_histogram_edges():
    # The interior edge 0 belongs to the right bin, as does final edge 1.
    x = np.tile([-1., 0., 1., -1.], 4)
    y = np.tile([-1., 1., 0., -1.], 4)
    result = mutual_information(x, y, recipe(mi_bins=(-1., 0., 1.)))
    assert result["value"] == pytest.approx(math.log(2))
    assert result["states_left"] == result["states_right"] == 2
    assert result["bins"] == [-1., 0., 1.]
    assert result["estimator"] == "fixed_bin_plugin" and result["n"] == 16
    # Without the fixed recipe these are three distinct empirical states.
    discrete = mutual_information(x, y, recipe())
    assert discrete["value"] == pytest.approx(1.5 * math.log(2))
    for outside in (-1.01, 1.01):
        bad = x.copy()
        bad[0] = outside
        unavailable = mutual_information(bad, y, recipe(mi_bins=(-1., 0., 1.)))
        assert unavailable["reason"] == "OUTSIDE_FIXED_MI_BINS"
        assert unavailable["value"] is None and unavailable["n"] == 16


def test_many_unique_values_require_explicit_bins_without_jitter():
    x = np.arange(40.)
    result = mutual_information(x, x**2, recipe())
    assert result["status"] == "UNAVAILABLE" and result["reason"] == "FIXED_MI_BINS_REQUIRED"
    binned = mutual_information(x, x, recipe(mi_bins=(0., 20., 40.)))
    assert binned["value"] == pytest.approx(math.log(2))
    assert mutual_information(np.tile([0., 1.], 20), np.tile([0., 1.], 20), recipe())["value"] == pytest.approx(math.log(2))


def test_explicit_logs_are_separate_and_missing_logs_stay_missing():
    x = np.tile([-.5, .1, .5, 2.], 16)
    y = np.tile([.3, -.2, 1., .4], 16)
    left, right = np.log1p(x), np.log1p(y)
    panel = pair_diagnostics(x, y, recipe(), log_left=left, log_right=right)
    assert panel["unconditional"]["pearson_log"] == pearson(left, right)
    assert panel["unconditional"]["pearson_simple"] == pearson(x, y)
    positive_lag = panel["lags"][3]
    assert positive_lag["lag"] == 1
    assert positive_lag["pearson_log"] == pearson(left[:-1], right[1:])
    assert panel["rolling"]["windows"][0]["pearson_log"] == pearson(left[:32], right[:32])
    missing = pair_diagnostics(x, y, recipe())["unconditional"]["pearson_log"]
    assert missing["value"] is None and missing["status"] == "UNAVAILABLE"
    left[0] = np.nan
    invalid = pair_diagnostics(x, y, recipe(), log_left=left, log_right=right)
    assert invalid["unconditional"]["pearson_log"]["status"] == "INVALID"
    assert invalid["unconditional"]["pearson_simple"]["n"] == 64


def test_registered_signed_lags_and_complete_rolling_window_counts():
    x = np.array([0., 3., -2., 1., 7., -4., 2., 8., -3., 5., 4., -1., 6., -5., 9., -6., 10., -7., 11., -8.])
    y = np.r_[99., x[:-1]]
    panel = pair_diagnostics(x, y, recipe(min_pair=2, rolling_window=4))
    assert [entry["lag"] for entry in panel["lags"]] == [-2, -1, 0, 1, 2]
    for entry in panel["lags"]:
        lag = entry["lag"]
        a, b = (x[:-lag], y[lag:]) if lag > 0 else ((x[-lag:], y[:lag]) if lag < 0 else (x, y))
        assert entry["n"] == len(x) - abs(lag)
        assert entry["pearson_simple"] == pearson(a, b, 2)
    assert panel["lags"][3]["pearson_simple"]["value"] == pytest.approx(1.)
    rolling = panel["rolling"]
    assert rolling["window"] == 4 and len(rolling["windows"]) == 17
    for start, window in enumerate(rolling["windows"]):
        assert (window["start"], window["stop"], window["n"]) == (start, start + 4, 4)
        assert window["pearson_simple"] == pearson(x[start:start + 4], y[start:start + 4], 2)


def test_nonfinite_rows_do_not_compress_lag_or_window_clocks():
    x, y = np.arange(40.), np.arange(40.)
    x[10] = np.nan
    panel = pair_diagnostics(x, y, recipe())
    assert panel["n"] == 40 and panel["finite_pair_n"] == 39
    assert panel["unconditional"]["pearson_simple"]["status"] == "INVALID"
    assert panel["unconditional"]["pearson_simple"]["n"] == 40
    assert panel["lags"][0]["n"] == 38
    assert len(panel["rolling"]["windows"]) == 9
    assert panel["own_tail"]["es_left"]["status"] == "INVALID"
    json.dumps(panel, allow_nan=False)


def test_empty_and_short_arrays_have_explicit_counts():
    panel = pair_diagnostics([], [], recipe())
    assert panel["n"] == panel["finite_pair_n"] == 0
    assert panel["baseline_loss"]["n"] == panel["co_loss"]["n"] == 0
    assert panel["baseline_loss"]["mean_right"]["n"] == 0
    assert panel["rolling"]["windows"] == []
    assert all(entry["n"] == 0 for entry in panel["lags"])
    assert panel["unconditional"]["pearson_simple"]["status"] == "INSUFFICIENT"
    short = pair_diagnostics([1., 2.], [2., 1.], recipe(min_pair=2, lags=(-2, 0, 2)))
    assert [entry["n"] for entry in short["lags"]] == [0, 2, 0]


def test_shape_and_activity_contracts_and_input_immutability():
    with pytest.raises(EvidenceError):
        pearson([1., 2.], [1.])
    with pytest.raises(EvidenceError):
        pearson([[1., 2.]], [[1., 2.]])
    x = np.tile([-1., 1.], 32)
    saved = x.copy()
    with pytest.raises(EvidenceError):
        pair_diagnostics(x, x, recipe(), log_left=x[:-1], log_right=x[:-1])
    with pytest.raises(EvidenceError):
        pair_diagnostics(x, x, recipe(), active_left=np.ones(64), active_right=np.ones(64))
    x.setflags(write=False)
    panel = pair_diagnostics(x, x, recipe())
    np.testing.assert_array_equal(x, saved)
    json.dumps(panel, allow_nan=False)


def test_pearson_stays_finite_at_large_and_small_numeric_scales():
    for scale in (1e308, 1e-308):
        x = np.tile([-scale, scale], 16)
        assert pearson(x, -x)["value"] == pytest.approx(-1.)
    adjacent = np.tile([1., np.nextafter(1., 2.)], 16)
    assert pearson(adjacent, adjacent[::-1])["value"] == pytest.approx(-1.)
