"""RC11 cold cache lifetimes; no simulated account or fitted model."""
from dataclasses import asdict
import gc
import weakref

import pytest

from quantbt.diagnostics.apf import (
    APFRecipe, EvidenceBudget, InMemoryEvidenceSource, QuantBTDiagnostics,
)
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.diagnostics.apf import research, service as service_module
from quantbt.mode5.diagnostics.identity import digest

from .fixtures import YEAR, bundle, manifest, plan


def source(*values, budget=None):
    return QuantBTDiagnostics(InMemoryEvidenceSource(values), budget=budget)


def call(owner, value):
    return owner.apf(runs=(value.manifest.key,), plan=plan())


def cache_size(owner):
    return sum(len(record.payload.encode()) for record in owner._cache.values())


def test_rc11_apf_lru_clear_and_owner_release_preserve_escaped_result():
    values = tuple(bundle(meta=manifest(run=name)) for name in ("a1", "a2", "a3"))
    capacity = 2 * max(len(normalize(value, plan()).payload.encode()) for value in values)
    owner = source(*values, budget=EvidenceBudget(cache_bytes=capacity))
    first = call(owner, values[0])
    frozen = first.to_json()
    call(owner, values[1])
    assert call(owner, values[0]).to_json() == frozen
    call(owner, values[2])
    expected = tuple(digest(dict(evidence=values[i].identity, plan=plan().identity,
        chart_view="canonical_apf.v1")) for i in (0, 2))
    assert tuple(owner._cache) == expected
    assert owner.work["cache_evictions"] == 1
    assert owner.retained_cache_bytes == cache_size(owner) <= capacity
    owner.clear()
    assert owner.retained_cache_bytes == 0 and not owner._cache
    assert first.to_json() == frozen
    changed = first.to_dict()
    changed["series"][0]["panel"]["rows"].clear()
    assert first.to_json() == frozen
    assert call(owner, values[0]).to_json() == frozen
    assert owner.work["normalizations"] == 4 and owner.work["financial_replays"] == 0
    reference = weakref.ref(owner)
    del owner
    gc.collect()
    assert reference() is None
    assert first.to_json() == frozen
    assert first.page(asdict(values[0].manifest.key), limit=1).data["total_rows"] == 2


def test_rc11_normalization_failure_does_not_replace_prior_cache(monkeypatch):
    a, b = bundle(meta=manifest(run="prior")), bundle(meta=manifest(run="next"))
    owner = source(a, b)
    first = call(owner, a)
    before = tuple((key, record.payload) for key, record in owner._cache.items())
    error = RuntimeError("authored normalization failure")
    original = service_module.normalize

    def fail(value, config):
        if value.identity == b.identity:
            raise error
        return original(value, config)

    with monkeypatch.context() as patch:
        patch.setattr(service_module, "normalize", fail)
        with pytest.raises(RuntimeError) as caught:
            call(owner, b)
    assert caught.value is error
    assert tuple((key, record.payload) for key, record in owner._cache.items()) == before
    assert owner.retained_cache_bytes == cache_size(owner)
    assert owner.work["normalizations"] == 1
    assert call(owner, b).to_json() == call(source(b), b).to_json()
    assert first.to_json() == call(source(a), a).to_json()
    assert owner.work["financial_replays"] == 0


def test_rc11_failed_analysis_keeps_only_valid_panels_then_recovers(monkeypatch):
    value = bundle()
    owner = source(value)
    options = dict(runs=(value.manifest.key,), plan=plan(), candidate=value.manifest.key,
        analysis_recipe=APFRecipe(0, YEAR, "rc11-source-no-fit"))
    first = call(owner, value)
    before = tuple(owner._cache.items())
    error = RuntimeError("authored research output failure")

    def fail(*args, **kwargs):
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(research, "build_research", fail)
        with pytest.raises(RuntimeError) as caught:
            owner.apf(**options)
    assert caught.value is error
    assert tuple(owner._cache.items()) == before
    assert owner.work.get("analysis_runs", 0) == 0
    result = owner.apf(**options)
    frozen = result.to_json()
    assert source(value).apf(**options).to_json() == frozen
    assert owner.apf(**options).to_json() == frozen
    assert owner.work["analysis_runs"] == 1 and owner.work["analysis_cache_hits"] == 1
    assert owner.retained_cache_bytes == cache_size(owner)
    owner.clear()
    assert result.to_json() == frozen and first.to_json() == call(source(value), value).to_json()
    assert owner.work["financial_replays"] == 0


def test_rc11_uncached_output_survives_tiny_budget_and_independent_owner():
    value = bundle()
    owner = source(value, budget=EvidenceBudget(cache_bytes=1))
    first = call(owner, value)
    frozen = first.to_json()
    assert call(owner, value).to_json() == frozen
    assert not owner._cache and owner.retained_cache_bytes == 0
    assert owner.work["normalizations"] == 2
    other = source(bundle((100., 90.)))
    call(other, bundle((100., 90.)))
    other.clear()
    assert first.to_json() == frozen
    assert owner.work["financial_replays"] == other.work["financial_replays"] == 0
