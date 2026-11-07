from dataclasses import replace

import numpy as np
import pytest

from quantbt.diagnostics.apf import InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.metrics.reporting.drawdown import _scan, scan_ordered_mark_depth
from tests.apf_q12114.fixtures import DAY, evidence, execute, study


def test_same_ordered_depth_law_against_episode_owner_at_extremes_and_duplicate_clocks():
    rng = np.random.default_rng(731)
    paths = ([100.,-50.],[100.],[100.,100.,100.],[100.,0.,-100.,20.],
        [1e-120,2e-120,-3e-120],[1e120,2e120,-3e120])
    for values in (*paths,*(np.r_[100.,100.+np.cumsum(rng.normal(0,50,128))] for _ in range(100))):
        marks = np.asarray(values,dtype=np.float64)
        times = np.arange(len(marks),dtype=np.int64)//2
        expected = _scan(memoryview(times),memoryview(marks),float(marks[0]),0,0.,False)[0][0]
        assert scan_ordered_mark_depth(times,marks)==expected
    for times,marks in (([1,0],[100,99]),([0,1],[100,float("nan")]),([0],[-1])):
        with pytest.raises(ValueError):
            scan_ordered_mark_depth(np.asarray(times,dtype=np.int64),marks)


def test_cache_hit_revalidates_source_and_avoids_repeat_normalization_without_budget_increase():
    options,full = study()
    first = execute(options)
    normalizations = options["service"].work["normalizations"]
    options["service"]._panel = lambda *a,**k: pytest.fail("cached analysis must not materialize normalized panels")
    second = execute(options)
    assert first.to_json()==second.to_json()
    assert options["service"].work["normalizations"]==normalizations
    assert options["service"].retained_cache_bytes<=options["service"].budget.cache_bytes
    options["plan"] = replace(options["plan"],asof_ns=127*DAY)
    with pytest.raises(EvidenceError):
        execute(options)


def test_source_mutation_invalidates_cached_result_not_just_manifest_names():
    options,full = study()
    service = options["service"]
    original = execute(options)
    changed = evidence("c",np.full(384,-.001))
    service.source = InMemoryEvidenceSource((*full[:2],changed))
    revised = execute(options)
    assert revised.identity!=original.identity
    assert service.work["analysis_runs"]==2
    assert original.identity!=revised.identity


def test_cache_clear_and_wrong_typed_options_still_fail_closed():
    options,_ = study()
    execute(options)
    with pytest.raises(TypeError,match="unexpected APF"):
        options["service"].apf(**{**{k:v for k,v in options.items() if k!="service"},"unexpected":True})
    options["training"] = "not-a-qualified-prefix"
    with pytest.raises(TypeError):
        execute(options)
    options["service"].clear()
    assert options["service"].retained_cache_bytes==0


def test_fresh_and_cached_analysis_protect_both_training_and_evaluation_sources(tmp_path):
    from types import SimpleNamespace
    from quantbt.diagnostics.apf.results import APFResult
    from quantbt.diagnostics.apf.errors import ArchiveSecurityError

    options, _ = study()
    evaluation, training = tmp_path / "evaluation", tmp_path / "training"
    evaluation.mkdir()
    training.mkdir()
    original = options["service"].source
    options["service"].source = SimpleNamespace(catalog=original.catalog, protected_roots=(str(evaluation),))
    options["training"] = APFResult(options["training"].record, (str(training),))
    for _ in range(2):
        result = execute(options)
        assert set(result.protected_roots) == {str(evaluation), str(training)}
        for root in (evaluation, training):
            with pytest.raises(ArchiveSecurityError):
                result.plot(view="canonical", export=root / "output.png")
