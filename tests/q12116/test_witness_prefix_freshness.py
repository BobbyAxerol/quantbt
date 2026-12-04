"""Bounded witness freshness controls; authored source-only, main owns execution."""

import ast
from collections import Counter
import hashlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.optimization.meta_selection.common import MetaRecordError, digest, utc
from quantbt.optimization.meta_selection import observer
from quantbt.optimization.meta_selection.witness import PreparedMetricWitness


def _inputs(funding=True):
    index = pd.date_range("2026-04-01", periods=8, freq="1D", tz="UTC")
    close = 100.0 + np.arange(8, dtype=np.float64)
    frame = pd.DataFrame(dict(open=close, high=close + 1, low=close - 1,
                              close=close, volume=np.full(8, 20.0)), index=index)
    rates = pd.Series(np.arange(8, dtype=np.float64) / 10_000, index=index)
    return frame, SimpleNamespace(funding_rate=rates if funding else 0.001)


def _header(owner, index, signature):
    return owner.header(index, initial_capital=20_000.0, economics_id="economics",
                        metric_id="metric", input_signature=signature)


@pytest.mark.parametrize("funding", [False, True])
def test_owned_copy_reference_and_detached_header_equality(funding):
    frame, config = _inputs(funding)
    owner = PreparedMetricWitness(frame, config=config)
    prefix, index = frame.iloc[:4], frame.index[1:4]
    expected = observer.market_signature(prefix, index, config=config)
    assert owner.market_signature(prefix, index) == expected
    assert owner.market_signature(prefix, index) == expected
    assert owner.market_signature(prefix.copy(deep=True), index) == expected
    expected_header = hashlib.sha256(digest(dict(
        index=[utc(t).isoformat() for t in index], initial_capital=20_000.0,
        economics="economics", metric="metric", input=expected)).encode()).hexdigest()
    first = _header(owner, index, expected)
    assert first.hexdigest() == expected_header
    first.update(b"detached-result")
    assert _header(owner, index, expected).hexdigest() == expected_header
    assert first.hexdigest() != expected_header
    assert owner.stats["market_hits"] == owner.stats["header_hits"] == 1
    assert owner.stats["reference_fallbacks"] == 1
    assert owner.metadata["owned_calendar_bytes"] == frame.index.nbytes
    owner.validate_source()
    owner.close()


@pytest.mark.parametrize("lookup", ["market", "header"])
@pytest.mark.parametrize("warm", [False, True])
@pytest.mark.parametrize("change,code", [
    ("value", "META_WITNESS_SOURCE_MUTATED"),
    ("schema", "META_WITNESS_SOURCE_MUTATED"),
    ("dtype", "META_WITNESS_SOURCE_MUTATED"),
    ("index", "META_WITNESS_SOURCE_MUTATED"),
    ("funding", "META_WITNESS_FUNDING_MUTATED"),
    ("funding_removed", "META_WITNESS_FUNDING_MUTATED"),
])
def test_prefix_mutations_rejected_before_cache_lookup(monkeypatch, lookup, warm, change, code):
    frame, config = _inputs()
    owner = PreparedMetricWitness(frame, config=config)
    index = frame.index[1:4].copy(deep=True)
    signature = observer.market_signature(frame, index, config=config)
    if warm:
        assert owner.market_signature(frame, index) == signature
        _header(owner, index, signature)
    if change == "value":
        # The market signature includes rows before the result calendar's start.
        frame.iloc[0, frame.columns.get_loc("close")] += 0.5
    elif change == "schema":
        frame.rename(columns={"close": "other"}, inplace=True)
    elif change == "dtype":
        frame["volume"] = frame["volume"].astype(np.int64)
    elif change == "index":
        values = frame.index.to_numpy(copy=True)
        values[3] = values[3] + pd.Timedelta(hours=1)
        frame.index = pd.DatetimeIndex(values)
    elif change == "funding":
        config.funding_rate.iloc[2] += 0.01
    else:
        config.funding_rate = 0.001

    def unexpected_get(*args, **kwargs):
        pytest.fail("mutated source reached cache lookup")

    monkeypatch.setattr(owner, "_get", unexpected_get)
    with pytest.raises(MetaRecordError, match="^" + code + "$") as caught:
        if lookup == "market":
            owner.market_signature(frame, index)
        else:
            _header(owner, index, signature)
    assert type(caught.value) is MetaRecordError
    owner.close()


@pytest.mark.parametrize("lookup", ["market", "header"])
def test_new_series_funding_cannot_reuse_scalar_signature(lookup):
    frame, config = _inputs(funding=False)
    owner = PreparedMetricWitness(frame, config=config)
    index = frame.index[1:4]
    signature = owner.market_signature(frame, index)
    _header(owner, index, signature)
    config.funding_rate = pd.Series(0.001, index=frame.index)
    with pytest.raises(MetaRecordError, match="^META_WITNESS_FUNDING_MUTATED$"):
        if lookup == "market":
            owner.market_signature(frame, index)
        else:
            _header(owner, index, signature)
    with pytest.raises(MetaRecordError, match="^META_WITNESS_FUNDING_MUTATED$"):
        owner.validate_source()
    owner.close()


def test_independently_registered_suffix_changes_preserve_only_past_identity():
    frame, config = _inputs()
    other = frame.copy(deep=True)
    other.iloc[4:, other.columns.get_loc("close")] += 10.0
    rates = config.funding_rate.copy(deep=True)
    rates.iloc[4:] += 0.01
    other_config = SimpleNamespace(funding_rate=rates)
    owners = [PreparedMetricWitness(frame, config=config),
              PreparedMetricWitness(other, config=other_config)]
    index = frame.index[1:4]
    past = [owner.market_signature(data.iloc[:4], index)
            for owner, data in zip(owners, (frame, other))]
    assert past[0] == past[1] == observer.market_signature(frame, index, config=config)
    assert _header(owners[0], index, past[0]).hexdigest() == _header(
        owners[1], index, past[1]).hexdigest()
    full = [owner.market_signature(data, data.index[1:])
            for owner, data in zip(owners, (frame, other))]
    assert full[0] != full[1]
    for owner, data, cfg, signature in zip(owners, (frame, other), (config, other_config), full):
        assert signature == observer.market_signature(data, data.index[1:], config=cfg)
        owner.validate_source()
        owner.close()


@pytest.mark.parametrize("change", ["value", "schema", "funding"])
def test_independently_registered_prefix_changes_keep_reference_formula(change):
    frame, config = _inputs()
    index = frame.index[1:4]
    baseline = observer.market_signature(frame, index, config=config)
    if change == "value":
        frame.iloc[2, frame.columns.get_loc("close")] += 0.5
    elif change == "schema":
        frame.rename(columns={"volume": "size"}, inplace=True)
    else:
        config.funding_rate.iloc[2] += 0.01
    owner = PreparedMetricWitness(frame, config=config)
    actual = owner.market_signature(frame.iloc[:4], index)
    assert actual == observer.market_signature(frame, index, config=config)
    assert actual != baseline
    owner.validate_source()
    owner.close()


@pytest.mark.parametrize("change", ["market", "funding", "unaligned_funding"])
def test_outside_prefix_mutation_waits_for_whole_source_validation(monkeypatch, change):
    frame, config = _inputs()
    owner = PreparedMetricWitness(frame, config=config)
    index = frame.index[1:4]
    signature = owner.market_signature(frame, index)
    header = _header(owner, index, signature).hexdigest()
    if change == "market":
        frame.iloc[7, frame.columns.get_loc("close")] += 1.0
    else:
        config.funding_rate.iloc[7 if change == "funding" else 0] += 0.01
    scans = []
    original_hash = pd.util.hash_pandas_object

    def tracked_hash(value, *args, **kwargs):
        scans.append((type(value), value.index.copy()))
        return original_hash(value, *args, **kwargs)

    monkeypatch.setattr(pd.util, "hash_pandas_object", tracked_hash)
    assert owner.market_signature(frame, index) == signature
    assert _header(owner, index, signature).hexdigest() == header
    assert len(scans) == 2
    assert all(kind is pd.DataFrame and calendar.equals(frame.index[:4])
               for kind, calendar in scans)
    code = "META_WITNESS_SOURCE_MUTATED" if change == "market" else "META_WITNESS_FUNDING_MUTATED"
    with pytest.raises(MetaRecordError, match="^" + code + "$"):
        owner.validate_source()
    owner.close()


def test_independent_changed_copy_keeps_reference_fallback():
    frame, config = _inputs()
    owner = PreparedMetricWitness(frame, config=config)
    index = frame.index[1:4]
    original = owner.market_signature(frame, index)
    copied = frame.iloc[:4].copy(deep=True)
    copied.iloc[2, copied.columns.get_loc("close")] += 0.5
    actual = owner.market_signature(copied, index)
    assert actual == observer.market_signature(copied, index, config=config)
    assert actual != original
    assert owner.stats["reference_fallbacks"] == 1
    owner.validate_source()
    owner.close()


@pytest.mark.parametrize("lookup", ["market", "copy", "header"])
def test_closed_witness_fails_with_existing_error_code(lookup):
    frame, config = _inputs()
    owner = PreparedMetricWitness(frame, config=config)
    index = frame.index[1:4]
    signature = owner.market_signature(frame, index)
    _header(owner, index, signature)
    owner.close()
    with pytest.raises(MetaRecordError, match="^META_WITNESS_CLOSED$") as caught:
        if lookup == "header":
            _header(owner, index, signature)
        else:
            owner.market_signature(frame.copy(deep=True) if lookup == "copy" else frame, index)
    assert type(caught.value) is MetaRecordError
    assert owner.validate_source() is None
    assert owner.metadata["entries"] == owner.metadata["retained_bytes"] == 0
    assert owner.metadata["owned_calendar_bytes"] == 0


def test_repeated_lookups_never_observe_execute_or_replay(monkeypatch):
    frame, config = _inputs()
    owner = PreparedMetricWitness(frame, config=config)
    index = frame.index[1:4]
    work = Counter()

    def forbidden_observation(*args, **kwargs):
        work["financial_observation"] += 1
        pytest.fail("witness lookup must not observe another financial result")

    def forbidden_reference(*args, **kwargs):
        work["reference_recomputation"] += 1
        pytest.fail("owned witness lookup unexpectedly entered the reference path")

    monkeypatch.setattr(observer.ResultMetricAdapter, "observe", forbidden_observation)
    monkeypatch.setattr(observer, "market_signature", forbidden_reference)
    for _ in range(3):
        signature = owner.market_signature(frame, index)
        _header(owner, index, signature).update(b"original-result")
    assert not work
    # Keep this narrow helper's dependency boundary free of execution/replay routes.
    source = Path(__file__).resolve().parents[2] / "src/quantbt/optimization/meta_selection/witness.py"
    tree = ast.parse(source.read_text())
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(node.module)
    assert set(imports) <= {"collections", "hashlib", "sys", "numpy", "pandas", "common", "observer"}
    assert owner.stats["market_hits"] == owner.stats["header_hits"] == 2
    owner.close()
