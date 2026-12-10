"""Declared public WFO field projection into the existing research codec."""
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum

import numpy as np
import pandas as pd

from quantbt.core.research_audit import _canonical_bytes


def _dtype(value):
    result = dict(type=type(value).__module__ + "." + type(value).__qualname__, text=str(value))
    if isinstance(value, np.dtype): result["numpy"] = value.str
    elif isinstance(value, pd.CategoricalDtype):
        result.update(categories=public_value(value.categories), ordered=value.ordered)
    elif isinstance(value, pd.DatetimeTZDtype): result.update(unit=value.unit, timezone=str(value.tz))
    elif isinstance(value, pd.StringDtype):
        result.update(storage=value.storage, na_value=public_value(value.na_value))
    elif hasattr(value, "numpy_dtype"): result["numpy"] = value.numpy_dtype.str
    else: raise ValueError("unsupported pandas dtype needs an explicit schema adapter")
    return result


def public_value(value, *, depth=0):
    """Typed cold values using the existing research codec, never repr/pickle."""
    if depth > 32: raise ValueError("public WFO value nesting exceeded")
    child = lambda item: public_value(item, depth=depth + 1)
    if value is pd.NA or value is pd.NaT: return dict(kind="pandas_null", value="NA" if value is pd.NA else "NaT")
    if isinstance(value, (pd.Timestamp, pd.Timedelta)): return value
    if isinstance(value, pd.DataFrame):
        return dict(kind="pandas.DataFrame", index=child(value.index), columns=child(value.columns),
            data=tuple(child(value.iloc[:, i]) for i in range(value.shape[1])),
            attrs=child(value.attrs), allows_duplicate_labels=value.flags.allows_duplicate_labels)
    if isinstance(value, pd.Series):
        return dict(kind="pandas.Series", name=child(value.name), index=child(value.index),
            dtype=_dtype(value.dtype), values=tuple(child(item) for item in value.array),
            attrs=child(value.attrs), allows_duplicate_labels=value.flags.allows_duplicate_labels)
    if isinstance(value, pd.MultiIndex):
        return dict(kind="pandas.MultiIndex", names=child(tuple(value.names)), sortorder=value.sortorder,
            levels=tuple(child(level) for level in value.levels), codes=tuple(value.codes))
    if isinstance(value, pd.RangeIndex):
        return dict(kind="pandas.RangeIndex", name=child(value.name), start=value.start, stop=value.stop, step=value.step)
    if isinstance(value, pd.DatetimeIndex):
        return dict(kind="pandas.DatetimeIndex", dtype=_dtype(value.dtype), name=child(value.name),
            frequency=value.freqstr, nanoseconds=value.as_unit("ns").asi8)
    if isinstance(value, pd.Index):
        return dict(kind=type(value).__module__ + "." + type(value).__qualname__, name=child(value.name),
            dtype=_dtype(value.dtype), values=tuple(child(item) for item in value))
    if isinstance(value, (np.dtype, np.generic, Enum)):
        from .carry167_score_supplement import declared
        return declared(value)
    if isinstance(value, np.ndarray) and value.dtype.hasobject:
        return dict(kind="numpy.object_array", shape=value.shape, values=tuple(child(item) for item in value.flat))
    if is_dataclass(value) and not isinstance(value, type):
        return dict(kind=type(value).__module__ + "." + type(value).__qualname__,
            fields={f.name: child(getattr(value, f.name)) for f in fields(value)})
    if isinstance(value, Mapping):
        if all(type(k) is str for k in value): return {k: child(v) for k, v in value.items()}
        return dict(kind="typed_mapping", items=tuple((child(k), child(v)) for k, v in value.items()))
    if isinstance(value, (list, tuple)):
        items = [child(item) for item in value]
        return tuple(items) if isinstance(value, tuple) else items
    return value


def input_tree(value, *, depth=0):
    if depth > 32: raise ValueError("public WFO input nesting exceeded")
    if isinstance(value, pd.DatetimeIndex):
        return dict(kind="pandas.DatetimeIndex", dtype=str(value.dtype), name=value.name,
            timezone=None if value.tz is None else str(value.tz), frequency=value.freqstr,
            nanoseconds=value.as_unit("ns").asi8)
    if isinstance(value, pd.Index):
        return dict(kind=type(value).__module__ + "." + type(value).__qualname__,
            dtype=str(value.dtype), names=tuple(value.names), values=tuple(value))
    if is_dataclass(value) and not isinstance(value, type):
        name = type(value).__module__ + "." + type(value).__qualname__
        if name == "quantbt.core.financial_wfo.FinancialWfoProviderV1":
            declared = {"provider_id", "economics_id", "build", "trial_retention", "schema_version"}
            if {f.name for f in fields(value)} != declared:
                raise ValueError("undeclared financial provider fields require an explicit projection")
            # Callable identity is a source reference, not a pickle/replay of
            # captured facts. Exact executed requests remain in native custody.
            builder = value.build
            return dict(kind=name, provider_id=value.provider_id, economics_id=value.economics_id,
                schema_version=value.schema_version, trial_retention=value.trial_retention,
                build=dict(module=builder.__module__,
                    qualified_name=builder.__qualname__,
                    scope="PINNED_SOURCE_AND_FULL_EXECUTED_REQUESTS_NOT_CHECKPOINT"))
        return dict(kind=name, fields={f.name: input_tree(getattr(value, f.name), depth=depth + 1)
            for f in fields(value)})
    if isinstance(value, Mapping):
        return {k: input_tree(v, depth=depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        items = [input_tree(v, depth=depth + 1) for v in value]
        return tuple(items) if isinstance(value, tuple) else items
    return value


def export_wfo_fields(sink, result, wf):
    original = result.metadata["walk_forward_result"]
    if not is_dataclass(original) or original.backtest_result is not result:
        raise ValueError("original public WFO dataclass back-reference required")
    roster = []
    for item in fields(original):
        name, value = item.name, getattr(original, item.name)
        if name == "backtest_result":
            payload = dict(scope="ORIGINAL_CONTINUOUS_WINDOW_ACCOUNT", native_custody="EXISTING_WINDOW_ACCOUNT_REFERENCE",
                account=sink.public_account, request=sink.writer.accounts[sink.public_account]["request"],
                native_binding_sha256=sink.writer.accounts[sink.public_account]["native_binding_sha256"])
        elif name == "metadata":
            if set(value) - set(wf): raise ValueError("original WFO metadata missing from public return")
            if any(v is not wf[k] and _canonical_bytes(sink.project(v)) != _canonical_bytes(sink.project(wf[k]))
                    for k, v in value.items()):
                raise ValueError("original WFO metadata value differs from public reference")
            payload = dict(scope="FULL_PUBLIC_WFO_METADATA_AND_META_ARTIFACT_TABLES", keys=tuple(value))
        else:
            payload = input_tree(value)
        sink.value("public_wfo_fields", name, payload)
        roster.append(name)
    sink.value("public_result_references", "walk_forward_result", dict(
        scope="ORIGINAL_WFO_RESULT_ALL_DECLARED_FIELDS_WITH_EXPLICIT_BACK_REFERENCES",
        fields=tuple(roster), research_tables=tuple(wf["research_audit"].table_names),
        wfo_metadata=tuple(wf), native_custody="EXISTING_WINDOW_ACCOUNT_REFERENCE"))
