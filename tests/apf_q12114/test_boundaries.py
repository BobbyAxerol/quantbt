from dataclasses import replace

import numpy as np
import pytest

from quantbt.diagnostics.apf import InMemoryEvidenceSource, PortfolioBaseline, QuantBTDiagnostics
from quantbt.diagnostics.apf.errors import EvidenceError, ResourceLimit
from quantbt.diagnostics.apf.inference import contrast_intervals, paired_indices
from quantbt.diagnostics.apf.models import covariance
from .fixtures import DAY, evidence, execute, study


def test_cache_identity_covers_recipe_mandate_fit_and_source_after_revalidation():
    options,full = study()
    first = execute(options)
    second = execute(options)
    assert first.identity==second.identity
    assert options["service"].work["analysis_runs"]==1
    assert options["service"].work["analysis_cache_hits"]==1
    options["analysis_recipe"] = replace(options["analysis_recipe"],tail_mass=.2)
    third = execute(options)
    assert third.identity != first.identity and options["service"].work["analysis_runs"]==2
    options["service"].clear()
    assert options["service"].retained_cache_bytes == 0


def test_typed_options_cannot_bypass_checks_through_a_cache_hit():
    options,_ = study()
    execute(options)
    options["mandate"] = "invalid"
    with pytest.raises(TypeError,match="typed research"):
        execute(options)


def test_future_baseline_and_missing_constituent_do_not_gain_causal_rights():
    options,_ = study()
    data = options["baseline"].record.data
    data["available_at_ns"] = 129*DAY
    options["baseline"] = PortfolioBaseline.from_dict(data)
    with pytest.raises(EvidenceError,match="before evaluation"):
        execute(options)
    options,_ = study()
    options["runs"] = options["runs"][1:]
    with pytest.raises(EvidenceError,match="constituent missing"):
        execute(options)


def test_zero_variance_and_invalid_estimator_constraints_are_explicit():
    for shrinkage in (-.1,1.1,float("nan")):
        with pytest.raises(EvidenceError,match="shrinkage"):
            covariance(np.zeros((8,2)),shrinkage)
    assert covariance(np.zeros((8,2)),.1)["status"] == "PSD_SINGULAR_NO_INVERSE_CLAIM"
    options,_ = study()
    with pytest.raises(EvidenceError):
        replace(options["analysis_recipe"],mi_bins=(0.,0.,1.))
    with pytest.raises(ResourceLimit):
        replace(options["analysis_recipe"],draws=20000)
    with pytest.raises(ResourceLimit):
        paired_indices(32768,options["analysis_recipe"])


def test_paired_block_indices_share_shocks_and_do_not_wrap_or_scramble_inside_block():
    options,_ = study()
    recipe = replace(options["analysis_recipe"],draws=16)
    indices = paired_indices(256,recipe)
    assert indices.shape==(16,256)
    assert np.all(np.diff(indices.reshape(16,32,8),axis=2)==1)
    assert indices.min()>=0 and indices.max()<256
    shock = np.linspace(-.01,.01,256)
    # Paired differences are identically zero; independent-column resampling
    # would destroy this exact control.
    recipe = replace(recipe,draws=1024)
    ci = contrast_intervals(shock,shock,recipe,family_size=6)
    assert ci["status"]=="VALID"
    assert ci["intervals"]==dict(mean_return=[0.,0.],max_drawdown=[0.,0.],loss_es=[0.,0.])
    assert "CONDITIONAL_ON_FIT" in ci["scope"]
    cache = {}
    same = contrast_intervals(shock,shock,recipe,family_size=6,work_cache=cache)
    assert same==ci
    assert len(cache)==2  # one immutable index panel, one content-keyed risk path
    assert contrast_intervals(shock,shock,recipe,family_size=6,work_cache=cache)==ci


def test_paired_indices_keep_only_the_requested_part_of_the_final_block():
    options, _ = study()
    recipe = replace(options["analysis_recipe"], block_size=5, draws=7)
    observations = 11
    starts = np.random.default_rng(recipe.seed).integers(0, 7, size=(7, 3))
    expected = [[*range(first, first + 5), *range(second, second + 5), third]
                for first, second, third in starts]

    indices = paired_indices(observations, recipe)

    np.testing.assert_array_equal(indices, expected)
    assert indices.flags.owndata
    assert indices.nbytes == recipe.draws * observations * np.dtype(np.int64).itemsize


def test_materiality_is_not_a_demand_for_every_period_to_be_profitable():
    options,_ = study()
    x = np.tile([-.02,.021],128)
    ci = contrast_intervals(x,x-.0001,options["analysis_recipe"],family_size=6)
    assert ci["intervals"]["mean_return"] == pytest.approx([.0001,.0001])
    assert np.count_nonzero(x<0)==128


def test_capital_scale_preserves_return_risk_metrics():
    options,_ = study()
    a = execute(options).to_dict()["analysis"]
    scaled,_ = study(scale=200000.)
    b = execute(scaled).to_dict()["analysis"]
    am = a["contribution"]["surface"][1]["pnew"]["metrics"]
    bm = b["contribution"]["surface"][1]["pnew"]["metrics"]
    for key in ("period.mean_arithmetic","account.total_return","drawdown.max_depth"):
        assert am[key]["value"] == pytest.approx(bm[key]["value"],abs=1e-12)


def test_clone_splits_do_not_create_regularized_covariance_or_budget_benefit():
    from quantbt.diagnostics.apf.allocation_groups import grouped_weights
    from quantbt.diagnostics.apf.models import risk_components
    options,_ = study()
    recipe = options["analysis_recipe"]
    x = np.resize([-.01,.02,.005,-.003],128)
    y = np.resize([.003,-.002,.004,-.001],128)
    original = np.column_stack((x,y))
    alias = np.column_stack((x,x,y))
    a = grouped_weights(original,["a","b"],recipe)
    b = grouped_weights(alias,["a","a","b"],recipe)
    np.testing.assert_allclose(original@a["weights"],alias@b["weights"],rtol=1e-14,atol=0)
    ra = risk_components(covariance(original,.1)["matrix"],a["weights"])
    rb = risk_components(covariance(alias,.1)["matrix"],b["weights"])
    assert ra["variance"] == pytest.approx(rb["variance"],rel=1e-14)
    assert len(b["groups"])==2
    with pytest.raises(EvidenceError,match="symmetric"):
        risk_components([[1e-10,1e-10],[0,1e-10]],[.5,.5])
