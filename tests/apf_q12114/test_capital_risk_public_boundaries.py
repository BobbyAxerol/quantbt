from dataclasses import replace

import numpy as np
import pytest

from quantbt.diagnostics.apf import APFPlan, EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics
from .fixtures import DAY, evidence, execute, study
from .test_capital_risk import _capture


def _rebind_numeraire(bundle, currency):
    data = bundle.record.data
    data["manifest"]["economics"]["risk_numeraire"] = currency
    return EvidenceBundle.from_frames(data["manifest"], **data["tables"])


def _sources(options, values, *, risk_currency="USD"):
    full = [_rebind_numeraire(evidence(run, path), risk_currency)
            for run, path in zip(("a", "b", "c"), values, strict=True)]
    prefix = [_rebind_numeraire(evidence(run, path[:128], revision="1"), risk_currency)
              for run, path in zip(("a", "b", "c"), values, strict=True)]
    options["service"] = QuantBTDiagnostics(InMemoryEvidenceSource(full))
    options["training"] = QuantBTDiagnostics(InMemoryEvidenceSource(prefix)).apf(
        runs=tuple(bundle.manifest.key for bundle in prefix),
        plan=APFPlan(128 * DAY, "USD", risk_currency, "UTC_24x7", DAY))
    options["plan"] = replace(options["plan"], risk_numeraire=risk_currency)
    return options


def test_public_currency_mismatch_exposes_unavailable_risk_without_implicit_fx():
    options, _ = study(end=256, sizes=(0.,))
    x = np.resize([-.012, .013, .003, -.002], 256)
    y = np.resize([.004, .001, -.003, .002], 256)
    options = _sources(options, (x, y, .5 * x + .004), risk_currency="EUR")
    result = execute(options)
    _capture("public-currency-mismatch", result)
    risk = result.to_dict()["analysis"]["allocator"]["capital_risk"]
    assert risk["status"] == "UNAVAILABLE"
    assert risk["reason"] == "QUALIFIED_RISK_NUMERAIRE_RETURN_PANEL_REQUIRED"
    assert risk["currency"] == "EUR" and risk["return_currency"] == "USD"
    assert all(risk[key] is None for key in ("variance", "variance_components", "volatility", "volatility_components"))
    assert "QUALIFIED_RISK_NUMERAIRE_RETURN_PANEL_REQUIRED" in result.markdown()


def test_public_zero_model_variance_keeps_volatility_contributions_undefined():
    options, _ = study(end=256, sizes=(0.,))
    options = _sources(options, (np.zeros(256),) * 3)
    options["analysis_recipe"] = replace(options["analysis_recipe"], allocator="equal_weight")
    result = execute(options)
    _capture("public-zero-variance", result)
    allocator = result.to_dict()["analysis"]["allocator"]
    risk = allocator["capital_risk"]
    assert risk["status"] == "UNDEFINED_ZERO_VARIANCE"
    assert risk["reason"] == "NONPOSITIVE_MODEL_VARIANCE_VOLATILITY_UNDEFINED"
    assert risk["variance"] == 0 and risk["variance_components"] == [0., 0., 0.]
    assert risk["volatility"] is risk["volatility_components"] is None
    assert any(weight > 0 for weight in allocator["fit"]["weights"]["weights"])
    assert "NONPOSITIVE_MODEL_VARIANCE_VOLATILITY_UNDEFINED" in result.markdown()


@pytest.mark.parametrize("capital,status,reason", [
    (1e200, "INVALID_NUMERIC_OVERFLOW", "MODEL_RISK_CANNOT_BE_REPRESENTED_FINITE"),
    (1e-200, "INVALID_NUMERIC_UNDERFLOW", "NONZERO_MODEL_RISK_ROUNDED_TO_ZERO"),
])
def test_public_unrepresentable_capital_risk_is_not_a_fabricated_finite_risk(capital, status, reason):
    options, _ = study(end=256, sizes=(0.,), scale=capital)
    result = execute(options)
    _capture("public-" + status.lower(), result)
    risk = result.to_dict()["analysis"]["allocator"]["capital_risk"]
    assert risk["status"] == status and risk["reason"] == reason
    assert risk["capital"] == capital
    assert all(risk[key] is None for key in ("variance", "variance_components", "volatility", "volatility_components"))
    assert status in result.markdown() and reason in result.markdown()
