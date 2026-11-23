"""Supplied monetary attribution facts, never an account or allocation engine."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext

from quantbt.mode5.dossier.records import Record

from .contracts import RunKey, integer, sha, text
from .errors import EvidenceError

SCHEMA = "quantbt.apf_account_attribution.v1"


def amount(value):
    if type(value) is not str or not 1 <= len(value) <= 96:
        raise EvidenceError("attribution amounts require bounded decimal strings")
    try:
        result = Decimal(value)
    except InvalidOperation as error:
        raise EvidenceError("invalid attribution decimal") from error
    if (not result.is_finite() or result.copy_abs() >= Decimal("1e32")
            or not -24 <= result.as_tuple().exponent <= 32):
        raise EvidenceError("attribution decimal exceeds the finite precision domain")
    return result


def _fields(row, names):
    if type(row) is not dict or set(row) != set(names.split()):
        raise EvidenceError("exact attribution row fields required")


def _list(rows, maximum):
    if type(rows) is not list or len(rows) > maximum:
        raise EvidenceError("bounded explicit attribution rows required; no truncation")


def _refs(rows):
    _list(rows, 64)
    if not rows:
        raise EvidenceError("distinct nonempty attribution source SHA256s required")
    for value in rows:
        sha(value)
    if len(set(rows)) != len(rows):
        raise EvidenceError("distinct nonempty attribution source SHA256s required")


def _count(value):
    integer(value, "native fee count")
    if not -(1 << 63) <= value < (1 << 63):
        raise EvidenceError("native fee count exceeds signed64")
    return value


def _allocations(rows, sleeves, *, counts):
    _list(rows, 64)
    seen, values = set(), []
    for row in rows:
        _fields(row, "sleeve_id count" if counts else "sleeve_id amount")
        key = text(row["sleeve_id"], "allocation sleeve")
        if key not in sleeves or key in seen:
            raise EvidenceError("allocation requires a distinct declared sleeve")
        seen.add(key)
        value = _count(row["count"]) if counts else amount(row["amount"])
        if not counts and value < 0:
            raise EvidenceError("resource allocation cannot be negative")
        values.append(value)
    return values


@dataclass(frozen=True)
class APFAccountAttribution:
    """Caller-bound exact-window net amounts; source truth is separately qualified."""
    record: Record

    def __post_init__(self):
        if not isinstance(self.record, Record) or len(self.record.payload.encode()) > 2 * 1024**2:
            raise EvidenceError("bounded immutable attribution Record required")
        d = self.record.data
        _fields(d, "schema run manifest_digest request_digest start_ns end_ns available_at_ns currency rule_id role source_refs opening_equity closing_equity external_flow tolerance components fees resources")
        if d["schema"] != SCHEMA:
            raise EvidenceError("unsupported attribution schema")
        RunKey(**d["run"])
        for key in ("manifest_digest", "request_digest"):
            sha(d[key])
        for key in ("start_ns", "end_ns", "available_at_ns"):
            integer(d[key], key)
        if not d["start_ns"] < d["end_ns"] <= d["available_at_ns"]:
            raise EvidenceError("attribution needs a closed window and honest availability")
        text(d["currency"], "attribution currency")
        text(d["rule_id"], "attribution rule")
        if d["role"] not in {"supplied_execution_audit", "reconstructed_retrospective"}:
            raise EvidenceError("explicit attribution source role required")
        _refs(d["source_refs"])
        for key in ("opening_equity", "closing_equity", "external_flow", "tolerance"):
            amount(d[key])
        if not 0 < amount(d["tolerance"]) <= Decimal("0.000001"):
            raise EvidenceError("attribution tolerance must be positive and at most1e-6")
        _list(d["components"], 64)
        sleeves = set()
        for row in d["components"]:
            _fields(row, "sleeve_id capital_source net_pnl source_refs")
            key = text(row["sleeve_id"], "sleeve identity")
            if key in sleeves:
                raise EvidenceError("duplicate attribution sleeve")
            sleeves.add(key)
            text(row["capital_source"], "capital source")
            amount(row["net_pnl"])
            _refs(row["source_refs"])
        _list(d["fees"], 10000)
        seen, quanta = set(), {}
        for row in d["fees"]:
            _fields(row, "fee_id currency quantum count source_ref allocations")
            key = text(row["fee_id"], "fee identity")
            currency = text(row["currency"], "native fee currency")
            quantum, count = amount(row["quantum"]), _count(row["count"])
            if key in seen or quantum <= 0 or currency in quanta and quantum != quanta[currency]:
                raise EvidenceError("duplicate fee or inconsistent native fee quantum")
            seen.add(key)
            quanta[currency] = quantum
            sha(row["source_ref"])
            values = _allocations(row["allocations"], sleeves, counts=True)
            if any(v * count < 0 or count == 0 and v != 0 for v in values) or abs(sum(values)) > abs(count):
                raise EvidenceError("fee allocation sign or total differs from actual fee")
        _list(d["resources"], 10000)
        seen = set()
        for row in d["resources"]:
            _fields(row, "resource_id time_ns available_at_ns unit account_total source_ref allocations")
            key = text(row["resource_id"], "resource observation")
            if key in seen:
                raise EvidenceError("duplicate resource observation")
            seen.add(key)
            at, available = integer(row["time_ns"]), integer(row["available_at_ns"])
            if not d["start_ns"] <= at <= d["end_ns"] or not at <= available <= d["available_at_ns"]:
                raise EvidenceError("resource observation is outside the declared information window")
            text(row["unit"], "resource unit")
            total = amount(row["account_total"])
            sha(row["source_ref"])
            values = _allocations(row["allocations"], sleeves, counts=False)
            with localcontext() as context:
                context.prec = 128
                if total < 0 or sum(values, Decimal(0)) > total:
                    raise EvidenceError("resource allocations exceed the actual account total")

    @classmethod
    def from_dict(cls, value):
        return cls(Record.of(value))

    @property
    def identity(self):
        return self.record.identity
