"""RC11 real reporting-cache failure/release composition, without execution."""
from dataclasses import replace
import gc
import json
import weakref

import pytest

from quantbt.metrics.reporting import cache as cache_module
from quantbt.metrics.reporting.cache import ReportingCache

from .test_account_reducers import observations, policy


def payload(result):
    return json.dumps(result.to_metadata(), sort_keys=True, allow_nan=False)


def test_rc11_reporting_failure_preserves_escaped_prior_then_independent_success(monkeypatch):
    first_obs = observations([0, 10, 20], [100., 90., 99.])
    next_obs = observations([0, 10, 20], [100., 80., 96.])
    contract = policy([0, 10, 20])
    cache = ReportingCache(max_entries=2)
    first = cache.reduce("account", first_obs, contract, retain_episodes=True)
    frozen, retained = payload(first), cache.retained_bytes
    error = RuntimeError("authored account-reduction failure")
    original = cache_module.reduce_account

    def fail(value, config, **options):
        if value is next_obs:
            raise error
        return original(value, config, **options)

    with monkeypatch.context() as patch:
        patch.setattr(cache_module, "reduce_account", fail)
        with pytest.raises(RuntimeError) as caught:
            cache.reduce("account", next_obs, contract, retain_episodes=True)
    assert caught.value is error
    assert cache.entry_count == 1 and cache.retained_bytes == retained
    assert cache.reduce("account", first_obs, contract, retain_episodes=True) is first
    second = cache.reduce("account", next_obs, contract, retain_episodes=True)
    assert payload(second) == payload(original(next_obs, contract, retain_episodes=True))
    assert first.metric("account.total_return").value == pytest.approx(-.01)
    assert second.metric("account.total_return").value == pytest.approx(-.04)
    cache.close()
    assert cache.closed and cache.entry_count == cache.retained_bytes == 0
    assert payload(first) == frozen
    with pytest.raises(RuntimeError, match="closed"):
        cache.reduce("account", first_obs, contract)
    other = ReportingCache()
    assert payload(other.reduce("account", first_obs, contract, retain_episodes=True)) == frozen
    other.close()


def test_rc11_reporting_eviction_release_and_gc_do_not_own_escaped_results():
    a = observations([0, 10, 20], [100., 90., 99.])
    b = observations([0, 10, 20], [100., 80., 96.])
    contract = policy([0, 10, 20])
    cache = ReportingCache(max_entries=1)
    first = cache.reduce("account", a, contract, retain_episodes=True)
    frozen = payload(first)
    cache.reduce("account", b, contract, retain_episodes=True)
    assert cache.entry_count == 1
    assert all(key[1] == b.identity for key in cache._entries)
    assert payload(first) == frozen
    cache.release(b.identity)
    assert cache.entry_count == cache.retained_bytes == 0
    cache.close()
    ref = weakref.ref(cache)
    del cache
    gc.collect()
    assert ref() is None
    first.validate_snapshot()
    assert payload(first) == frozen


def test_rc11_reporting_failed_context_closes_and_keeps_original_error():
    obs = observations([0, 10], [100., 90.])
    contract = policy([0, 10])
    owner = ReportingCache()
    error = RuntimeError("authored consumer failure after completed reduction")
    with pytest.raises(RuntimeError) as caught:
        with owner:
            first = owner.reduce("account", obs, contract, retain_episodes=True)
            frozen = payload(first)
            raise error
    assert caught.value is error
    assert owner.closed and owner.entry_count == owner.retained_bytes == 0
    assert payload(first) == frozen
    with pytest.raises(RuntimeError, match="closed"):
        with owner:
            pytest.fail("closed owner must not reenter")
    with ReportingCache() as independent:
        assert payload(independent.reduce("account", obs, contract, retain_episodes=True)) == frozen


def test_rc11_reporting_option_partition_survives_clear_without_input_mutation():
    obs = observations([0, 10, 20], [100., 90., 99.])
    before = obs.equity.tobytes()
    contract = policy([0, 10, 20])
    owner = ReportingCache()
    first = owner.reduce("account", obs, contract, retain_episodes=True)
    frozen = payload(first)
    altered = owner.reduce("account", obs, replace(contract, baseline_equity=110.), retain_episodes=True)
    assert first.contract_identity != altered.contract_identity
    assert owner.entry_count == 2
    owner.clear()
    assert owner.retained_bytes == owner.entry_count == 0 and not owner.closed
    assert payload(owner.reduce("account", obs, contract, retain_episodes=True)) == frozen
    assert obs.equity.tobytes() == before and payload(first) == frozen
    with pytest.raises(ValueError):
        obs.equity.setflags(write=True)
    owner.close()


def test_rc11_reporting_same_contract_partitions_episode_retention_options():
    obs = observations([0, 10, 20], [100., 90., 99.])
    contract = policy([0, 10, 20])
    owner = ReportingCache()
    omitted = owner.reduce("account", obs, contract, retain_episodes=False)
    retained = owner.reduce("account", obs, contract, retain_episodes=True)
    assert omitted is not retained and omitted.episodes is None
    assert omitted.contract_identity == retained.contract_identity
    assert omitted.input_identity == retained.input_identity
    assert len(retained.episodes.to_rows()) == 1
    episode = retained.episodes.to_rows()[0]
    assert episode["recovery_time_ns"] is None
    assert owner.entry_count == 2 and owner.hits == 0 and owner.misses == 2
    assert owner.reduce("account", obs, contract, retain_episodes=False) is omitted
    assert owner.reduce("account", obs, contract, retain_episodes=True) is retained
    assert owner.hits == 2 and owner.misses == 2
    before = payload(omitted), payload(retained)
    owner.close()
    assert (payload(omitted), payload(retained)) == before
