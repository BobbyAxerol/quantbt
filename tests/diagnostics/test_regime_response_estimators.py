"""Calibrated state probabilities and economic response have separate estimands."""

from dataclasses import replace

import pytest

from quantbt.diagnostics.decisions.response_estimators import (
    LatentResponseComponentsV1, describe_probability_estimands,
)


def test_exact_probability_counterexample_preserves_descriptive_mass():
    # Two equal ten-observation groups with exactly two and eight successes.
    samples = tuple((p,float(i < hits)) for p,hits in ((.2,2),(.8,8)) for i in range(10))
    components = LatentResponseComponentsV1("binary-latent-model", "a"*64,
        "Observed binary target equals the registered latent state in this control.", "toy_binary", 0., 1.)
    report = describe_probability_estimands(samples, forecast_probability=.8, unit="toy_binary",
                                             conditional_components=components)
    attribution = report["fractional_attribution"]
    assert attribution["present_mean"] == pytest.approx(.68)
    assert attribution["absent_mean"] == pytest.approx(.32)
    assert sum(attribution["weighted_contributions"]) == pytest.approx(.5)
    assert attribution["naive_mixture_control"] == pytest.approx(.608)
    assert attribution["naive_mixture_scope"] == "UNQUALIFIED_ECONOMIC_RESPONSE"
    assert report["direct_response"]["conditional_mean"] == pytest.approx(.8)
    assert report["latent_response"]["expected_value"] == pytest.approx(.8)
    assert report["latent_response"]["status"] == "ASSUMPTION_SCOPED"
    with pytest.raises(ValueError, match="same target units"):
        describe_probability_estimands(samples, forecast_probability=.8, unit="toy_binary",
                                        conditional_components=replace(components, unit="decimal_return"))


def test_narrow_support_leaves_other_estimands_available():
    result = describe_probability_estimands(((0.,.25),(0.,.5)), forecast_probability=0., unit="decimal_return")
    assert result["fractional_attribution"]["present_mean"] is None
    assert result["fractional_attribution"]["absent_mean"] == pytest.approx(.375)
    assert result["direct_response"]["conditional_mean"] == pytest.approx(.375)
    assert result["latent_response"]["status"] == "EXPLICIT_CONDITIONAL_COMPONENTS_REQUIRED"
    with pytest.raises(ValueError, match="must lie"):
        describe_probability_estimands(((1.1,0.),), forecast_probability=.8, unit="decimal_return")
