"""Synthetic N04 reducer controls; no runtime, engine or fixture custody."""

import json
import math

import numpy as np
import pytest

from tools.q121_runtime import night167_statistics as statistics
from tools.q121_runtime.night167_statistics import matched_summary


def _linear(values, q):
    """Independent sorted-order-statistic oracle, along the last axis."""
    ordered = np.sort(values, axis=-1)
    position = (ordered.shape[-1] - 1) * q
    lower, upper = math.floor(position), math.ceil(position)
    weight = position - lower
    return ordered[..., lower] * (1 - weight) + ordered[..., upper] * weight


def test_exact_proportional_pairs_share_indices_and_linear_quantiles():
    baseline = np.arange(1.0, 21.0)
    result = matched_summary(baseline, baseline / 2, baseline_rss=200,
                             candidate_rss=100, work_qualified=True)
    assert result["baseline_seconds"] == pytest.approx({"p50": 10.5, "p95": 19.05})
    assert result["candidate_seconds"] == pytest.approx({"p50": 5.25, "p95": 9.525})
    assert result["ratios"] == {"p50": 0.5, "p95": 0.5, "rss": 0.5}
    assert result["ratio_intervals"] == {"p50": [0.5, 0.5], "p95": [0.5, 0.5]}
    assert result["gate"] == result["latency_gate"] == "PASS"
    assert result["reasons"] == []
    assert result["sample_pairs"] == 20
    assert result["block_pairs"] == 4
    assert result["bootstrap_draws"] == 16_384
    assert result["seed"] == 731
    assert result["rng"] == "PCG64"
    assert result["confidence"] == 0.95
    assert result["quantile_method"] == "linear"
    assert result["resampling"] == "paired_nonwrapping_moving_blocks"
    assert result["scope"] == "N04_WARM_TIMING_ONLY_PER_CELL_NOT_ECONOMIC_OR_FAMILY"
    assert result["rss"]["statistic"] == "observed_maximum_no_ci"


def test_nonwrapping_overlapping_blocks_have_exact_fixed_seed_and_draw_count():
    indices = statistics._paired_block_indices()
    blocks = indices.reshape(16_384, 5, 4)
    assert indices.shape == (16_384, 20)
    assert indices.dtype.kind in "iu"
    assert indices.min() == 0
    assert indices.max() == 19
    assert np.all(np.diff(blocks, axis=2) == 1)
    assert np.all((blocks[:, :, 0] >= 0) & (blocks[:, :, 0] <= 16))
    assert np.any(blocks[:, :, 0] % 4 != 0)
    rng = np.random.Generator(np.random.PCG64(731))
    starts = rng.integers(0, 17, size=(16_384, 5))
    np.testing.assert_array_equal(blocks[:, :, 0], starts)
    np.testing.assert_array_equal(indices, statistics._paired_block_indices())


def test_nonproportional_ratios_and_intervals_match_independent_oracle():
    baseline = np.arange(1.0, 21.0) ** 2
    candidate = baseline[::-1] + np.linspace(0.1, 10.0, 20)
    result = matched_summary(baseline, candidate)
    rng = np.random.Generator(np.random.PCG64(731))
    starts = rng.integers(0, 17, size=(16_384, 5))
    indices = np.concatenate([starts[:, i, None] + np.arange(4) for i in range(5)], axis=1)
    for name, q in (("p50", 0.5), ("p95", 0.95)):
        point = _linear(candidate, q) / _linear(baseline, q)
        draws = _linear(candidate[indices], q) / _linear(baseline[indices], q)
        expected = [_linear(draws, 0.025), _linear(draws, 0.975)]
        assert result["ratios"][name] == pytest.approx(point, rel=0, abs=1e-14)
        np.testing.assert_allclose(result["ratio_intervals"][name], expected, rtol=0, atol=1e-14)
    assert result["ratios"]["p50"] != pytest.approx(_linear(candidate / baseline, 0.5))


def test_reproduction_is_json_safe_nonmutating_and_independent_of_global_rng():
    baseline = np.arange(1.0, 21.0)
    candidate = baseline[::-1] + 0.25
    original_baseline, original_candidate = baseline.copy(), candidate.copy()
    state = np.random.get_state()
    first = matched_summary(baseline, candidate)
    second = matched_summary(baseline, candidate)
    assert json.dumps(first, sort_keys=True, allow_nan=False) == json.dumps(
        second, sort_keys=True, allow_nan=False)
    np.testing.assert_array_equal(baseline, original_baseline)
    np.testing.assert_array_equal(candidate, original_candidate)
    after = np.random.get_state()
    assert state[0] == after[0]
    np.testing.assert_array_equal(state[1], after[1])
    assert state[2:] == after[2:]


@pytest.mark.parametrize("candidate", ([105.0] * 20, [100.0] * 18 + [110.0] * 2))
def test_fixed_p50_p95_and_rss_limits_are_inclusive(candidate):
    result = matched_summary([100.0] * 20, candidate, baseline_rss=100,
                             candidate_rss=110, work_qualified=True)
    assert result["limits"] == {"p50": 1.05, "p95": 1.10, "rss": 1.10}
    assert result["gate"] == "PASS"
    assert result["ratios"]["rss"] == 1.10
    result["limits"]["p50"] = 100
    assert statistics._LIMITS["p50"] == 1.05


@pytest.mark.parametrize("candidate, candidate_rss", (([106.0] * 20, 100), ([50.0] * 20, 111)))
def test_supported_timing_or_rss_regression_cannot_pass(candidate, candidate_rss):
    result = matched_summary([100.0] * 20, candidate, baseline_rss=100,
                             candidate_rss=candidate_rss, work_qualified=True)
    assert result["gate"] == "REGRESSION"


def test_slow_tail_is_untrimmed_and_uncertain_not_an_automatic_regression():
    result = matched_summary([1.0] * 20, [1.0] * 16 + [2.0] * 4,
                             baseline_rss=100, candidate_rss=100, work_qualified=True)
    assert result["candidate_seconds"] == {"p50": 1.0, "p95": 2.0}
    assert result["ratios"]["p95"] == 2.0
    assert result["ratio_intervals"]["p95"] == [1.0, 2.0]
    assert result["gate"] == "INCONCLUSIVE"
    assert "TIMING_UNCERTAINTY" in result["reasons"]


@pytest.mark.parametrize("candidate", ([0.5] * 20, [2.0] * 20, [1.0] * 16 + [2.0] * 4))
def test_outcome_never_adds_draws(candidate, monkeypatch):
    original = statistics._paired_block_indices
    calls = []

    def once():
        calls.append(True)
        return original()

    monkeypatch.setattr(statistics, "_paired_block_indices", once)
    matched_summary([1.0] * 20, candidate, baseline_rss=100,
                    candidate_rss=100, work_qualified=True)
    assert calls == [True]


@pytest.mark.parametrize("work", (False, None))
@pytest.mark.parametrize("candidate", ([0.5] * 20, [2.0] * 20))
def test_missing_work_counters_override_supported_timing_verdict(work, candidate):
    result = matched_summary([1.0] * 20, candidate, baseline_rss=100,
                             candidate_rss=100, work_qualified=work)
    assert result["gate"] == "INCONCLUSIVE"
    assert result["latency_gate"] in ("PASS", "REGRESSION")
    assert result["work_qualified"] is False
    assert result["reasons"] == ["WORK_COUNTER_SUPPORT_MISSING"]
    assert result["ratios"]["p50"] in (0.5, 2.0)


def test_default_work_qualification_is_not_a_full_work_certificate():
    result = matched_summary([1.0] * 20, [0.5] * 20, baseline_rss=100, candidate_rss=100)
    assert result["work_qualified"] is False
    assert result["gate"] == "INCONCLUSIVE"
    assert result["reasons"] == ["WORK_COUNTER_SUPPORT_MISSING"]


@pytest.mark.parametrize("rss", ({}, {"baseline_rss": 100}, {"candidate_rss": 100}))
def test_missing_rss_is_none_not_zero_and_cannot_pass(rss):
    result = matched_summary([1.0] * 20, [0.5] * 20, work_qualified=True, **rss)
    assert result["gate"] == "INCONCLUSIVE"
    assert result["latency_gate"] == "PASS"
    assert result["ratios"]["rss"] is None
    assert result["reasons"] == ["RSS_SUPPORT_MISSING"]


def test_rss_vectors_use_all_twenty_observed_samples_and_arm_maxima():
    result = matched_summary([1.0] * 20, [0.5] * 20,
                             baseline_rss=[200] + [100] * 19,
                             candidate_rss=[50] * 19 + [220], work_qualified=True)
    assert result["rss"]["baseline_max"] == 200
    assert result["rss"]["candidate_max"] == 220
    assert result["ratios"]["rss"] == 1.1
    assert result["gate"] == "PASS"


@pytest.mark.parametrize("arm", ("baseline_seconds", "candidate_seconds"))
@pytest.mark.parametrize("invalid", (
    [], [1.0] * 19, [1.0] * 21, np.ones((2, 10)), 1.0,
    [1.0] * 19 + [0.0], [1.0] * 19 + [-1.0],
    [1.0] * 19 + [np.nan], [1.0] * 19 + [np.inf], [1.0] * 19 + [-np.inf],
    [True] * 20, [1.0] * 19 + [True], ["1"] * 20, [1j] * 20, [None] * 20,
    np.ma.array(np.ones(20), mask=[True] + [False] * 19),
))
def test_invalid_timing_pairs_are_rejected_before_sampling(arm, invalid, monkeypatch):
    def forbidden():
        raise AssertionError("invalid inputs must not generate any draws")

    monkeypatch.setattr(statistics, "_paired_block_indices", forbidden)
    arguments = {"baseline_seconds": [1.0] * 20, "candidate_seconds": [1.0] * 20}
    arguments[arm] = invalid
    with pytest.raises(ValueError, match="N04_"):
        matched_summary(**arguments)


@pytest.mark.parametrize("arm", ("baseline_rss", "candidate_rss"))
@pytest.mark.parametrize("invalid", (
    0, -1, np.nan, np.inf, True, "100", [], [100] * 19, [100] * 21,
    np.ones((20, 1)), [100] * 19 + [0], [100] * 19 + [True],
    np.ma.array([100] * 20, mask=True),
))
def test_present_but_invalid_rss_is_not_missing_or_zero_cost(arm, invalid):
    with pytest.raises(ValueError, match="N04_"):
        matched_summary([1.0] * 20, [1.0] * 20, **{arm: invalid})


@pytest.mark.parametrize("invalid", (1, 0, "yes", {}, []))
def test_work_qualification_does_not_accept_truthy_nonbooleans(invalid):
    with pytest.raises(ValueError, match="N04_WORK_QUALIFICATION"):
        matched_summary([1.0] * 20, [1.0] * 20, work_qualified=invalid)


@pytest.mark.parametrize("baseline, candidate", ((1e-308, 1e308), (1e308, 1e-308)))
def test_unrepresentable_ratios_raise_without_discarding_observations(baseline, candidate):
    with pytest.raises(ValueError, match="N04_RATIO_FINITE_POSITIVE"):
        matched_summary([baseline] * 20, [candidate] * 20)
