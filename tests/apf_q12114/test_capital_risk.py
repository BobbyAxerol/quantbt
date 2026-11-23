from dataclasses import replace
import gzip
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np
import pytest

from .fixtures import DAY, execute, study


def _capture(label, result):
    root = os.environ.get("Q121_CAPITAL_RISK_CAPTURE")
    if root is None:
        return
    payload = result.to_json().encode()
    path = Path(root)
    path.mkdir(parents=True, exist_ok=True)
    with (path / (label + ".json.gz")).open("xb") as stream:
        stream.write(gzip.compress(payload, mtime=0))
    with (path / (label + ".identity.json")).open("x") as stream:
        json.dump(dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(),
                       result_id=result.identity), stream, sort_keys=True, allow_nan=False)
    assert len(payload) <= 2 * 1024 ** 2


def test_capital_scale_is_visible_in_public_dossier_and_preserves_fit():
    options, _ = study(end=256, sizes=(0.,))
    scaled, _ = study(end=256, sizes=(0.,), scale=200000.)
    first, second = execute(options), execute(scaled)
    _capture("capital-20000", first)
    _capture("capital-200000", second)
    a, b = (r.to_dict()["analysis"] for r in (first, second))
    ar, br = a["allocator"]["capital_risk"], b["allocator"]["capital_risk"]
    assert ar["status"] == br["status"] == "VALID"
    assert ar["currency"] == br["currency"] == "USD"
    assert ar["capital"] == 20000. and br["capital"] == 200000.
    assert ar["interval_ns"] == br["interval_ns"] == DAY
    assert ar["capital_basis"] == "FIXED_OPENING_MODEL_CAPITAL_NOT_CURRENT_NAV"
    assert ar["units"] == dict(variance="USD^2", variance_components="USD^2",
                               volatility="USD", volatility_components="USD")
    assert br["variance"] == pytest.approx(100 * ar["variance"], rel=1e-12)
    assert br["volatility"] == pytest.approx(10 * ar["volatility"], rel=1e-12)
    assert br["variance_components"] == pytest.approx(np.asarray(ar["variance_components"]) * 100, rel=1e-12)
    assert br["volatility_components"] == pytest.approx(np.asarray(ar["volatility_components"]) * 10, rel=1e-12)
    assert sum(ar["variance_components"]) == pytest.approx(ar["variance"], rel=1e-12)
    assert sum(ar["volatility_components"]) == pytest.approx(ar["volatility"], rel=1e-12)
    aw, bw = a["allocator"]["fit"]["weights"], b["allocator"]["fit"]["weights"]
    assert aw["weights"] == pytest.approx(bw["weights"], rel=1e-12, abs=1e-15)
    assert aw["cash_weight"] == pytest.approx(bw["cash_weight"], abs=1e-15)
    for key in ("policy", "cap", "groups", "status", "constraint_policy", "grouping"):
        assert aw[key] == bw[key]
    assert a["allocator"]["fit"]["covariance"]["matrix"] == pytest.approx(np.asarray(b["allocator"]["fit"]["covariance"]["matrix"]), rel=1e-12, abs=1e-18)
    assert a["aggregate_dependence"]["unconditional"]["pearson_simple"]["value"] == pytest.approx(
        b["aggregate_dependence"]["unconditional"]["pearson_simple"]["value"], abs=1e-12)
    assert "Fixed-Capital Model Risk" in first.markdown()
    assert "USD^2" in first.markdown()
    assert "not realized PnL" in first.markdown()


def _risk(matrix=((.0004, -.0001), (-.0001, .0001)), weights=(1., .5), **changes):
    from quantbt.diagnostics.apf.capital_risk import capital_risk
    from quantbt.diagnostics.apf.models import risk_components
    options = dict(capital=20000., currency="USD", reporting_currency="USD", interval_ns=DAY)
    return capital_risk(risk_components(matrix, weights), **(options | changes))


def test_literal_signed_dollar_risk_oracle_and_input_ownership():
    matrix = np.array([[.0004, -.0001], [-.0001, .0001]])
    weights = np.array([1., .5])
    before_matrix, before_weights = matrix.copy(), weights.copy()
    risk = _risk(matrix, weights)
    # Hand-authored dollar variance components: +140000 and -10000.
    assert risk["status"] == "VALID"
    assert risk["variance"] == pytest.approx(130000., rel=1e-14)
    assert risk["variance_components"] == pytest.approx([140000., -10000.], rel=1e-14)
    assert risk["volatility"] == pytest.approx(math.sqrt(130000.), rel=1e-14)
    assert risk["volatility_components"] == pytest.approx(
        [140000. / math.sqrt(130000.), -10000. / math.sqrt(130000.)], rel=1e-14)
    assert risk["annualized"] is False
    np.testing.assert_array_equal(matrix, before_matrix)
    np.testing.assert_array_equal(weights, before_weights)
    json.dumps(risk, allow_nan=False)


@pytest.mark.parametrize("capital,expected", [(None, "EXPLICIT_CAPITAL_MANDATE_REQUIRED")])
def test_missing_capital_is_not_defaulted_to_one_or_account_nav(capital, expected):
    risk = _risk(capital=capital)
    assert risk["status"] == "UNAVAILABLE" and risk["reason"] == expected
    assert all(risk[k] is None for k in ("capital", "variance", "volatility", "variance_components", "volatility_components"))


def test_risk_numeraire_mismatch_never_uses_display_currency_as_a_peg():
    risk = _risk(currency="USDT")
    assert risk["status"] == "UNAVAILABLE"
    assert risk["reason"] == "QUALIFIED_RISK_NUMERAIRE_RETURN_PANEL_REQUIRED"
    assert risk["currency"] == "USDT" and risk["return_currency"] == "USD"
    assert risk["variance"] is risk["volatility"] is None
    json.dumps(risk, allow_nan=False)


def test_missing_interval_does_not_turn_an_existing_irregular_panel_into_an_error():
    risk = _risk(interval_ns=None)
    assert risk["status"] == "UNAVAILABLE"
    assert risk["reason"] == "EXPLICIT_MODEL_RISK_INTERVAL_REQUIRED"
    assert risk["interval_ns"] is risk["variance"] is risk["volatility"] is None


def test_exact_hedge_zero_variance_does_not_report_defined_volatility_components():
    risk = _risk(matrix=[[1., -1.], [-1., 1.]], weights=[1., 1.])
    assert risk["status"] == "UNDEFINED_ZERO_VARIANCE"
    assert risk["variance"] == 0 and risk["variance_components"] == [0., 0.]
    assert risk["volatility"] is risk["volatility_components"] is None
    assert risk["reason"] == "NONPOSITIVE_MODEL_VARIANCE_VOLATILITY_UNDEFINED"
    json.dumps(risk, allow_nan=False)


@pytest.mark.parametrize("capital,status,reason", [
    (1e200, "INVALID_NUMERIC_OVERFLOW", "MODEL_RISK_CANNOT_BE_REPRESENTED_FINITE"),
    (1e-200, "INVALID_NUMERIC_UNDERFLOW", "NONZERO_MODEL_RISK_ROUNDED_TO_ZERO"),
])
def test_unrepresentable_scaled_model_risk_has_null_values_not_zero_or_infinity(capital, status, reason):
    risk = _risk(matrix=[[1.]], weights=[1.], capital=capital)
    assert risk["status"] == status and risk["reason"] == reason
    assert all(risk[k] is None for k in ("variance", "volatility", "variance_components", "volatility_components"))
    json.dumps(risk, allow_nan=False)


def test_scaling_does_not_overflow_intermediate_capital_squared_when_result_is_finite():
    risk = _risk(matrix=[[1e-20]], weights=[1.], capital=1e155)
    assert risk["status"] == "VALID"
    assert risk["variance"] == pytest.approx(1e290, rel=1e-14)
    assert risk["volatility"] == pytest.approx(1e145, rel=1e-14)
    json.dumps(risk, allow_nan=False)


@pytest.mark.parametrize("capital", [0, -1, True, "20000", float("nan"), float("inf")])
def test_invalid_fixed_capital_cannot_gain_a_model_risk_value(capital):
    from quantbt.diagnostics.apf.errors import EvidenceError
    with pytest.raises(EvidenceError, match="positive finite fixed model capital"):
        _risk(capital=capital)


@pytest.mark.parametrize("interval", [0, -1, True, 1.5])
def test_model_risk_needs_an_explicit_positive_integer_interval(interval):
    from quantbt.diagnostics.apf.errors import EvidenceError
    with pytest.raises(EvidenceError, match="positive integer model-risk interval"):
        _risk(interval_ns=interval)


def test_public_analysis_without_capital_mandate_reports_unavailable_and_preserves_return_risk():
    from quantbt.diagnostics.apf.models import risk_components
    options, _ = study(end=256, sizes=(0.,))
    options["plan"] = replace(options["plan"], purpose="POSITIONING")
    options["mandate"] = options["baseline"] = None
    result = execute(options)
    _capture("without-capital-mandate", result)
    allocator = result.to_dict()["analysis"]["allocator"]
    assert allocator["capital_risk"]["status"] == "UNAVAILABLE"
    assert allocator["capital_risk"]["reason"] == "EXPLICIT_CAPITAL_MANDATE_REQUIRED"
    assert allocator["risk"] == risk_components(allocator["fit"]["covariance"]["matrix"], allocator["fit"]["weights"]["weights"])
    assert "EXPLICIT_CAPITAL_MANDATE_REQUIRED" in result.markdown()


def test_future_outcomes_cannot_change_frozen_capital_risk():
    from quantbt.diagnostics.apf import InMemoryEvidenceSource, QuantBTDiagnostics
    from .fixtures import evidence
    options, full = study(end=256, sizes=(0.,))
    first = execute(options)
    _capture("future-base", first)
    prefix = .5 * np.resize([-.012, .013, .003, -.002], 128) + .004
    changed = evidence("c", np.r_[prefix, np.full(128, -.01)])
    options["service"] = QuantBTDiagnostics(InMemoryEvidenceSource((*full[:2], changed)))
    second = execute(options)
    _capture("future-mutated", second)
    a, b = (r.to_dict()["analysis"]["allocator"] for r in (first, second))
    assert a["capital_risk"] == b["capital_risk"]
    assert a["risk"] == b["risk"] and a["fit"] == b["fit"]
    assert a["evaluation"] != b["evaluation"]
