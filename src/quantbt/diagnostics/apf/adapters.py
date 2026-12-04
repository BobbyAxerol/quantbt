"""Explicit retained-result adapters; no inference of flows, PnL or alpha code."""
from .contracts import EvidenceBundle, EvidenceManifest, number
from .errors import EvidenceError


class LegacyEvidenceAdapter:
    """A column map and reviewed manifest migrate data, never the source archive."""
    @staticmethod
    def from_frame(frame, *, manifest, column_map):
        m = manifest if isinstance(manifest, EvidenceManifest) else EvidenceManifest.from_dict(manifest)
        if not isinstance(column_map, dict) or set(column_map) != {"time_ns", "equity", "available_at_ns", "status", "segment_id"}:
            raise EvidenceError("explicit legacy time/equity/availability/status/segment mapping required")
        records = frame.to_dict(orient="records") if hasattr(frame, "columns") else frame
        rows = [dict(time_ns=r[column_map["time_ns"]], sequence=2, equity=r[column_map["equity"]],
            available_at_ns=r[column_map["available_at_ns"]], status=r[column_map["status"]],
            segment_id=r[column_map["segment_id"]], active_exposure=None, event_refs=[]) for r in records]
        return EvidenceBundle.from_frames(m, economic_path=rows)


def evidence_from_backtest_result(result, *, manifest, cashflows=None, fx=None):
    """Copy an actual BacktestResult path, with explicit reviewed economics.

    Only the real scope-entry capital may be prepended. Daily forward filling,
    return recomputation in chart code and inferred alpha sleeve attribution are
    deliberately absent. The supplied manifest declares flow knowledge.
    """
    from quantbt.core.types import BacktestResult
    if not isinstance(result, BacktestResult):
        raise TypeError("actual QuantBT BacktestResult required")
    m = manifest if isinstance(manifest, EvidenceManifest) else EvidenceManifest.from_dict(manifest)
    d = m.record.data
    equity = result.equity
    if getattr(equity.index, "tz", None) is None:
        raise EvidenceError("timezone-aware UTC result index required; no local-naive guess")
    rows = []
    for timestamp, value in equity.items():
        t = timestamp.value
        rows.append(dict(time_ns=t, sequence=2, available_at_ns=t, equity=number(float(value)),
            status="VALID", segment_id="retained_run", active_exposure=None, event_refs=[]))
    if not rows:
        raise EvidenceError("empty retained result path")
    if rows[0]["time_ns"] > d["clock"]["start_ns"]:
        rows.insert(0,dict(time_ns=d["clock"]["start_ns"], sequence=2, available_at_ns=d["clock"]["start_ns"],
            equity=number(float(result.initial_capital)), status="VALID", segment_id="retained_run",
            active_exposure=None, event_refs=["caller_declared_scope_entry_capital"]))
    tables = dict(economic_path=rows)
    if cashflows is not None:
        tables["cashflows"] = cashflows
    if fx is not None:
        tables["fx"] = fx
    return EvidenceBundle.from_frames(m, **tables)
