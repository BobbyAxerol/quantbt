"""Immutable, rendering-only snapshots of retained domain observations."""

from dataclasses import dataclass, field

import numpy as np

from ..metrics.reporting.snapshots import SnapshotValue, immutable_storage


ROLES = frozenset({"primary", "comparison", "loss", "cost", "pending", "reference", "entity"})


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be nonempty text")


@dataclass(frozen=True, eq=False)
class DomainSeries(SnapshotValue):
    key: str
    label: str
    x: np.ndarray
    y: np.ndarray
    unit: str
    role: str = "primary"
    kind: str = "line"
    clock: str = "time"
    labels: tuple[str, ...] = ()
    valid: np.ndarray | None = None
    projected: bool = False
    entity: str = ""

    def __post_init__(self):
        for name in ("key", "label", "unit"):
            _text(getattr(self, name), name)
        if self.role not in ROLES or self.kind not in {"line", "step", "scatter", "bar"}:
            raise ValueError("unknown semantic role or artist kind")
        if (self.clock not in {"time", "category"} or type(self.projected) is not bool
                or not isinstance(self.entity, str)):
            raise ValueError("explicit clock and projected flag required")
        x, y = np.asarray(self.x), np.asarray(self.y, dtype=np.float64)
        if x.ndim != 1 or y.ndim != 1 or len(x) != len(y):
            raise ValueError("aligned one-dimensional series required")
        if x.size and (x.dtype.kind not in "iu" or any(int(v) > np.iinfo(np.int64).max for v in x)):
            raise ValueError("integer clocks/category indices required")
        x = np.asarray(x, dtype=np.int64)
        if np.any(x == np.iinfo(np.int64).min) or np.any(x[1:] < x[:-1]):
            raise ValueError("ordered non-NaT clocks required")
        if np.isinf(y).any():
            raise ValueError("infinity is not an observation; supply NaN and an invalid mask")
        valid = np.isfinite(y) if self.valid is None else np.asarray(self.valid)
        if valid.shape != y.shape or valid.dtype.kind != "b" or np.any(valid & ~np.isfinite(y)):
            raise ValueError("aligned boolean validity mask required")
        if type(self.labels) is not tuple or any(not isinstance(v, str) for v in self.labels):
            raise ValueError("immutable category labels required")
        if self.labels and (self.clock != "category" or len(self.labels) != len(x)):
            raise ValueError("category labels must align with observations")
        for name, array in (("x", x), ("y", y), ("valid", valid)):
            object.__setattr__(self, name, immutable_storage(np.ascontiguousarray(array)))
        self._seal_arrays()


@dataclass(frozen=True, eq=False)
class DomainPanel(SnapshotValue):
    key: str
    title: str
    unit: str
    series: tuple[DomainSeries, ...] = ()
    status: str = "AVAILABLE"
    reason: str = ""
    facts: tuple[tuple[str, str], ...] = ()

    def __post_init__(self):
        for name in ("key", "title", "unit"):
            _text(getattr(self, name), name)
        if self.status not in {"AVAILABLE", "PARTIAL", "UNAVAILABLE"}:
            raise ValueError("explicit panel availability required")
        if type(self.series) is not tuple or any(not isinstance(s, DomainSeries) for s in self.series):
            raise ValueError("immutable typed panel series required")
        if len({s.key for s in self.series}) != len(self.series):
            raise ValueError("duplicate series key")
        if any(s.unit != self.unit for s in self.series):
            raise ValueError("unlike units require separate panels")
        if len({s.clock for s in self.series}) > 1:
            raise ValueError("unlike clocks require separate panels")
        if self.status != "AVAILABLE" and not self.reason:
            raise ValueError("unavailable/partial panel needs a reason")
        if self.status == "UNAVAILABLE" and self.series:
            raise ValueError("unavailable panel cannot contain invented series")
        _pairs(self.facts)
        if self.status == "AVAILABLE" and not self.series and not self.facts:
            raise ValueError("available panel requires retained data")
        self._seal_arrays()


def _pairs(values):
    if type(values) is not tuple or any(type(p) is not tuple or len(p) != 2
            or any(not isinstance(v, str) for v in p) for p in values):
        raise ValueError("immutable text key/value pairs required")


@dataclass(frozen=True, eq=False)
class DomainView(SnapshotValue):
    domain: str
    preset: str
    scope: str
    panels: tuple[DomainPanel, ...]
    metadata: tuple[tuple[str, str], ...] = ()
    warnings: tuple[str, ...] = ()
    version: str = field(default="quantbt.domain_view.v1", init=False)

    def __post_init__(self):
        for name in ("domain", "preset", "scope"):
            _text(getattr(self, name), name)
        if type(self.panels) is not tuple or not self.panels or any(
                not isinstance(p, DomainPanel) for p in self.panels):
            raise ValueError("nonempty immutable typed panels required")
        if len({p.key for p in self.panels}) != len(self.panels):
            raise ValueError("duplicate panel key")
        _pairs(self.metadata)
        if type(self.warnings) is not tuple or any(not isinstance(w, str) for w in self.warnings):
            raise ValueError("immutable warnings required")
        self._seal_arrays()
