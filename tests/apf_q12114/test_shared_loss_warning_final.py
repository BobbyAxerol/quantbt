"""The actual public dossier warns about shared losses, not just Pearson rho."""
from copy import deepcopy
import math

import numpy as np
import pytest

from quantbt.diagnostics.apf import APFPlan, APFRecipe, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf.results import APFResult
from quantbt.mode5.dossier.records import Record
from .fixtures import DAY, evidence


def _result(left, right, *, label="reference", min_tail_mass=4.):
    values = (evidence(label, left), evidence("candidate", right))
    service = QuantBTDiagnostics(InMemoryEvidenceSource(values))
    recipe = APFRecipe(0, len(left) * DAY, "shared-loss-public-report-v1",
        lags=(0,), rolling_window=16, min_tail_mass=min_tail_mass)
    return service.apf(runs=tuple(value.manifest.key for value in values),
        plan=APFPlan(len(left) * DAY, "USD", "USD", "UTC_24x7", DAY),
        analysis_recipe=recipe, candidate=values[1].manifest.key)


def _shared_tail():
    amplitude = math.sqrt(.9) * .01
    left = np.r_[[-.03] * 4, np.tile([amplitude, -amplitude], 18)]
    right = np.r_[[-.03] * 4, np.tile([-amplitude, amplitude], 18)]
    return left, right


def test_zero_correlation_public_markdown_keeps_shared_tail_warning():
    result = _result(*_shared_tail())
    diagnostics = result.to_dict()["analysis"]["dependence"][0]["diagnostics"]
    assert diagnostics["unconditional"]["pearson_simple"]["value"] == pytest.approx(0., abs=1e-12)
    assert diagnostics["co_loss"]["n"] == 4
    assert diagnostics["finite_quantile_coexceedance"]["joint_n"] == 4
    before, identity = result.to_json(), result.identity
    text = result.markdown()
    assert "### Shared-Loss Warning" in text
    assert "4 shared-loss periods / 40 paired periods" in text
    assert "joint-loss frequency 0.1; finite-quantile co-exceedance 1" in text
    assert "Low linear correlation does not rule out simultaneous losses" in text
    assert "not independent stress episodes or a calibrated risk forecast" in text
    warning = result.research_warnings()
    data = warning.data
    assert data["schema"] == "quantbt.apf_shared_loss_warnings.v1"
    assert data["status"] == "OBSERVED_SHARED_LOSS"
    row = data["warnings"][0]
    assert row["shared_loss_periods"] == 4 and row["paired_periods"] == 40
    assert row["joint_loss_frequency"] == diagnostics["co_loss"]["frequency"]
    assert row["finite_quantile_coexceedance"] == diagnostics["finite_quantile_coexceedance"]["probability"]
    data["warnings"].clear()
    assert len(warning.data["warnings"]) == 1
    assert data["score_or_capital_mutation"] is False
    assert result.to_json() == before and result.identity == identity


def test_signed_hedge_without_shared_losses_does_not_invent_warning():
    values = np.tile([-.01, .01], 20)
    result = _result(values, -values)
    diagnostics = result.to_dict()["analysis"]["dependence"][0]["diagnostics"]
    assert diagnostics["unconditional"]["pearson_simple"]["value"] == pytest.approx(-1.)
    assert diagnostics["co_loss"]["n"] == 0
    assert "### Shared-Loss Warning" not in result.markdown()
    assert result.research_warnings().data["status"] == "NO_SHARED_LOSS_OBSERVED_NOT_INDEPENDENCE_PROOF"


def test_shared_loss_warning_preserves_insufficient_tail_support():
    result = _result(*_shared_tail(), min_tail_mass=5.)
    diagnostics = result.to_dict()["analysis"]["dependence"][0]["diagnostics"]
    assert diagnostics["own_tail"]["es_left"]["status"] == "INSUFFICIENT"
    assert "### Shared-Loss Warning" in result.markdown()
    assert "Conditional severity and tail support remain as recorded" in result.markdown()
    assert diagnostics["own_tail"]["es_left"]["value"] is None
    assert result.research_warnings().data["warnings"][0]["severity_left"]["value"] is None


def test_shared_loss_report_escapes_identity_and_never_mutates_detached_data():
    result = _result(*_shared_tail(), label="reference|<tag>\nline")
    frozen = result.to_json()
    text = result.markdown()
    assert "reference\\|&lt;tag&gt; line: 4 shared-loss" in text
    assert "reference|<tag>" not in text
    changed = deepcopy(result.to_dict())
    changed["analysis"]["dependence"].clear()
    no_pairs = APFResult(Record.of(changed))
    assert "### Shared-Loss Warning" not in no_pairs.markdown()
    assert result.to_json() == frozen
