"""Cold projection helpers; no simulation, financial reduction or plotting imports."""

from collections.abc import Mapping

import numpy as np

from .domain_types import DomainPanel, DomainSeries


def unavailable(key, title, reason, unit="not applicable"):
    return DomainPanel(key, title, unit, status="UNAVAILABLE", reason=str(reason))


def metadata_of(result):
    metadata = getattr(result, "metadata", {})
    return metadata if isinstance(metadata, Mapping) else {}


def identity_metadata(result):
    metadata = metadata_of(result)
    names = ("engine_id", "engine", "backend", "execution_contract_id", "financial_contract",
             "report_level", "retention", "source_revision", "family_spec_digest",
             "reporting_numeraire", "valuation_asof_ns")
    identity = tuple((name, str(metadata[name])) for name in names if metadata.get(name) is not None)
    research = metadata.get("walk_forward", {})
    if not isinstance(research, Mapping):
        research = {}
    roles = ("optimization_mode", "causality_claim", "signal_causality_scope", "data_role",
             "full_sample_used_for_selection", "oos_used_for_selection", "report_scope")
    return identity + tuple((name, str(research.get(name, metadata.get(name, "UNAVAILABLE_NOT_RETAINED"))))
                            for name in roles)


def clock_ns(values):
    import pandas as pd

    if isinstance(values, pd.DatetimeIndex):
        index = values
        if index.hasnans:
            raise ValueError("missing timestamps cannot be plotted as observations")
        if index.tz is None:
            # Result contracts use naive UTC, not the host local timezone.
            index = index.tz_localize("UTC")
        return index.tz_convert("UTC").as_unit("ns").asi8
    values = np.asarray(values)
    if values.ndim != 1 or values.size and values.dtype.kind not in "iu":
        raise ValueError("explicit UTC integer-nanosecond or DatetimeIndex clock required")
    return values


def numeric(values):
    return np.asarray([np.nan if v is None else v for v in values], dtype=np.float64)


def frame_panel(key, title, frame, *, unit, columns=None, clock=None, role="entity",
                kind="line", projected=False):
    import pandas as pd

    if not isinstance(frame, pd.DataFrame) or frame.empty:
        return unavailable(key, title, "Not retained or omitted by retention", unit)
    columns = list(columns) if columns is not None else list(frame.columns)
    columns = [column for column in columns if column in frame]
    if not columns:
        return unavailable(key, title, "Required canonical fields were not retained", unit)
    if clock is None:
        clock = next((name for name in ("timestamp_ns", "effective_timestamp_ns", "timestamp")
                      if name in frame), None)
    if clock is not None:
        times = clock_ns(pd.DatetimeIndex(frame[clock])) if not pd.api.types.is_integer_dtype(
            frame[clock].dtype) else clock_ns(frame[clock].to_numpy())
    elif isinstance(frame.index, pd.DatetimeIndex):
        times = clock_ns(frame.index)
    else:
        return unavailable(key, title, "No retained observation clock", unit)
    order = np.argsort(times, kind="stable")
    series = tuple(DomainSeries(str(column), str(column), times[order], numeric(frame[column])[order],
        unit, role=role, kind=kind, projected=projected) for column in columns)
    return series_panel(key, title, unit, series)


def series_panel(key, title, unit, series, *, facts=()):
    series = tuple(series)
    if not series or not any(s.valid.any() for s in series):
        return unavailable(key, title, "No valid retained observations", unit)
    partial = any(not s.valid.all() for s in series)
    return DomainPanel(key, title, unit, series, status="PARTIAL" if partial else "AVAILABLE",
        reason="Missing observations remain gaps" if partial else "", facts=facts)


def category_panel(key, title, labels, values, unit, *, role="entity"):
    if not labels:
        return unavailable(key, title, "No retained rows", unit)
    series = DomainSeries(key, title, np.arange(len(labels), dtype=np.int64), numeric(values),
                          unit, role=role, kind="bar", clock="category", labels=tuple(map(str, labels)))
    return series_panel(key, title, unit, (series,))


def source_frame(result, name):
    value = getattr(result, name, None)
    return metadata_of(result).get(name) if value is None else value


def unit_for(result):
    metadata = metadata_of(result)
    manifest = getattr(result, "run_manifest", None) or metadata.get("run_manifest", {})
    return str(metadata.get("reporting_numeraire") or metadata.get("reporting_currency")
               or manifest.get("reporting_currency") or "account currency (unspecified)")
