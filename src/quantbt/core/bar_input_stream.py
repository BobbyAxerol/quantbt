"""Declared input bounds and immutable native receipts; no financial execution."""
from collections.abc import Mapping
from dataclasses import dataclass, fields
from numbers import Integral

_U64 = (1 << 64) - 1


def _uint(value, name, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise TypeError(f"{name} requires a non-bool integer")
    value = int(value)
    if not int(positive) <= value <= _U64:
        raise ValueError(f"{name} exceeds its declared unsigned range")
    return value


def _shape(value, names):
    if not isinstance(value, Mapping) or set(value) != set(names):
        raise ValueError("bar input transport requires exact fields")
    return value


def _range(value):
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        raise TypeError("bar input range requires two integer bounds")
    start, end = (_uint(v, "range") for v in value)
    if start >= end:
        raise ValueError("bar input range is empty or reversed")
    return start, end


def _digest(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("bar input identity requires lowercase SHA256")
    return value


@dataclass(frozen=True, slots=True)
class BarInputPolicyV1:
    maximum_bars: int
    maximum_market_cells: int

    def __post_init__(self):
        for name in ("maximum_bars", "maximum_market_cells"):
            object.__setattr__(self, name, _uint(getattr(self, name), name, positive=True))


@dataclass(frozen=True, slots=True)
class BarStreamWorkV1:
    committed_bars: int | None
    scored_bars: int | None
    original_nonzero_fills: int | None
    committed_batch_submitted_commands: int | None

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if value is not None:
                object.__setattr__(self, field.name, _uint(value, field.name))

    @classmethod
    def from_payload(cls, value):
        return cls(**_shape(value, (f.name for f in fields(cls))))


@dataclass(frozen=True, slots=True)
class BarInputAdmissionV1:
    generation: int
    previous_range: tuple[int, int]
    market_range: tuple[int, int]
    source_bars_added: int
    admitted_bars_added: int
    committed_through: int | None
    input_identity: str

    def __post_init__(self):
        object.__setattr__(self, "generation", _uint(self.generation, "generation", positive=True))
        for name in ("source_bars_added", "admitted_bars_added"):
            object.__setattr__(self, name, _uint(getattr(self, name), name))
        for name in ("previous_range", "market_range"):
            object.__setattr__(self, name, _range(getattr(self, name)))
        before, after = self.previous_range, self.market_range
        if before[0] != after[0] or before[1] > after[1] or self.admitted_bars_added != after[1] - before[1]:
            raise ValueError("bar admission changed its start or reported a wrong extension")
        if not self.source_bars_added and not self.admitted_bars_added:
            raise ValueError("bar admission contains no new input")
        if self.committed_through is not None:
            at = _uint(self.committed_through, "committed_through")
            object.__setattr__(self, "committed_through", at)
            if at >= before[1] - before[0]:
                raise ValueError("bar admission frontier exceeds its previous range")
        _digest(self.input_identity)

    @classmethod
    def from_payload(cls, value):
        return cls(**_shape(value, (f.name for f in fields(cls))))


@dataclass(frozen=True, slots=True)
class BarInputStatusV1:
    root_identity: str
    input_identity: str
    generation: int
    market_range: tuple[int, int]
    source_bars: int
    source_symbols: int
    committed_through: int | None
    finalized: bool
    cumulative_work: BarStreamWorkV1
    physical_suffix_work: BarStreamWorkV1
    inherited_work: BarStreamWorkV1 | None
    last_admission: BarInputAdmissionV1 | None

    def __post_init__(self):
        _digest(self.root_identity)
        _digest(self.input_identity)
        object.__setattr__(self, "generation", _uint(self.generation, "generation"))
        object.__setattr__(self, "market_range", _range(self.market_range))
        for name in ("source_bars", "source_symbols"):
            object.__setattr__(self, name, _uint(getattr(self, name), name, positive=True))
        start, end = self.market_range
        if end > self.source_bars or type(self.finalized) is not bool:
            raise ValueError("bar status range/finalization differs")
        at = None if self.committed_through is None else _uint(self.committed_through, "committed_through")
        object.__setattr__(self, "committed_through", at)
        if at is not None and at >= end - start:
            raise ValueError("bar status frontier exceeds admitted inputs")
        for value in (self.cumulative_work, self.physical_suffix_work, self.inherited_work):
            if value is not None and type(value) is not BarStreamWorkV1:
                raise TypeError("bar status requires typed work counters")
        if type(self.cumulative_work) is not BarStreamWorkV1 or type(self.physical_suffix_work) is not BarStreamWorkV1:
            raise TypeError("bar status requires cumulative and physical counters")
        total = self.cumulative_work
        if total.committed_bars != (0 if at is None else at + 1) or total.scored_bars != (0 if at is None else at):
            raise ValueError("bar status committed/scored work differs")
        if self.finalized and at != end - start - 1:
            raise ValueError("finalized bar inputs still have unprocessed bars")
        if self.inherited_work is None:
            if self.physical_suffix_work != total:
                raise ValueError("fresh bar owner has inherited physical work")
        else:
            for field in fields(total):
                a, b = getattr(self.inherited_work, field.name), getattr(self.physical_suffix_work, field.name)
                expected = None if a is None or b is None or a + b > _U64 else a + b
                if getattr(total, field.name) != expected:
                    raise ValueError("inherited and suffix work do not join")
        if self.generation == 0:
            if self.last_admission is not None:
                raise ValueError("root bar input has a suffix admission")
        else:
            row = self.last_admission
            if type(row) is not BarInputAdmissionV1 or row.generation != self.generation or row.market_range != self.market_range or row.input_identity != self.input_identity:
                raise ValueError("bar status does not match its admission receipt")
            if row.committed_through is not None and (at is None or row.committed_through > at):
                raise ValueError("admission frontier exceeds the committed status")
            if row.source_bars_added > self.source_bars - row.previous_range[1]:
                raise ValueError("bar admission source extension exceeds its retained market")

    @classmethod
    def from_payload(cls, value):
        names = {f.name for f in fields(cls)} | {"schema"}
        value = dict(_shape(value, names))
        if value.pop("schema") != "quantbt.native_event.bar_input_status.v1":
            raise ValueError("unsupported bar input status schema")
        for name in ("cumulative_work", "physical_suffix_work", "inherited_work"):
            if value[name] is not None:
                value[name] = BarStreamWorkV1.from_payload(value[name])
        if value["last_admission"] is not None:
            value["last_admission"] = BarInputAdmissionV1.from_payload(value["last_admission"])
        return cls(**value)
