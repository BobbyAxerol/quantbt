"""Cold native-anchor schedule binding for retrospective joint-account replay.

Only caller-supplied JSON bytes are read; no paths, archives, data, models or
accounts are opened. This is not deployment authorization or a new policy.
The carry policy consumes consecutive FinancialWfoPolicyV1 records unchanged.
For TA, at() gates new entries only: a None at midnight does not interrupt the
hourly tape or remove protection from positions held by the native account.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re

import pandas as pd

from examples._q121_carry_policy import validate_params as validate_carry_params
from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1

__all__ = ["JointSchedules", "ScheduleProvenance", "ScheduleRowWitness", "bind_schedules"]

HOUR_NS = 3_600_000_000_000
RETAINED_SHA256 = "bed8f41cead8755f912c14cf81a580603010a187175668bceb68a9b2d0b363d9"
MAXIMUM_BYTES = 256 * 1024
RIGHTS = "RETROSPECTIVE_NOT_DEPLOYMENT"
SOURCE_RIGHTS = "EXPLORATORY_REVIEWED_RETROSPECTIVE_ONLY_NOT_BACKDATABLE"
SELECTION = "ORIGINAL_NATIVE_CURRENT_IS_ANCHOR_NOT_APPLIED_META"
ARCHIVE_STATUS = "NOT_PERFORMED_UNVERIFIED_IMPORT_NOT_DEPLOYMENT_AUTHORITY"
_ROOT_KEYS = frozenset(("schema", "status", "rights", "selection", "outcomes_exposed",
    "archive_payloads_decoded", "optimizer_runs", "schedule_rows", "source_witnesses",
    "schedules", "full_archive_task_crosscheck"))
_ROW_KEYS = frozenset(("fold_id", "task_id", "revision_id", "origin", "is_start", "is_end",
    "forward_start", "forward_end", "decision_clock", "params", "params_identity",
    "candidate_id", "evaluation_id"))
_CLOCK_KEYS = frozenset(("clock_mode", "cutoff", "sealed", "first_forward_action"))
_SOURCE_ROOT = ".maturin/q121-16-3/attempt-001/"
_STUDIES = (("CARRY", "public-study-carry-mode4-v3"), ("TA", "public-study-ta-mode4-v2"))
_UTC_NS_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|\+00:00)")


@dataclass(frozen=True, slots=True)
class ScheduleProvenance:
    source_sha256: str
    source_witnesses: tuple[tuple[str, str], ...]
    source_rows: int = 48
    rights: str = RIGHTS
    source_rights: str = SOURCE_RIGHTS
    selection: str = SELECTION
    outcomes_exposed: bool = False
    full_archive_task_crosscheck: str = ARCHIVE_STATUS


@dataclass(frozen=True, slots=True)
class ScheduleRowWitness:
    label: str
    fold_id: int
    task_id: str
    revision_id: str
    candidate_id: str
    evaluation_id: str
    params_identity: str
    params_json: str
    source_row_sha256: str
    source_origin_path: str
    source_origin_sha256: str
    original_cutoff_ns: int
    original_sealed_ns: int
    original_first_action_ns: int
    original_forward_end_ns: int
    original_is_start_ns: int
    original_is_end_ns: int
    clipped_period: FinancialWfoPeriodV1


@dataclass(frozen=True, slots=True)
class JointSchedules:
    period: FinancialWfoPeriodV1
    carry_policies: tuple[FinancialWfoPolicyV1, ...]
    ta_policies: tuple[FinancialWfoPolicyV1, ...]
    provenance: ScheduleProvenance
    rows: tuple[ScheduleRowWitness, ...]
    window_identity: str

    def at(self, label: str, at: int) -> FinancialWfoPolicyV1 | None:
        """Find an entry-eligible policy, never an account/protection decision.

        Midnight before the next fold's first action returns None even when a
        native position remains open. Consumers must keep its protection live.
        """
        if type(label) is not str or label not in ("CARRY", "TA"):
            raise ValueError("schedule label must be CARRY or TA")
        _ns(at, "at")
        policies = self.carry_policies if label == "CARRY" else self.ta_policies
        return next((policy for policy in policies
            if policy.period.first_action_at_ns <= at < policy.period.closing_at_ns), None)


def _ns(value, name):
    if type(value) is not int or not -(1 << 63) < value < (1 << 63):
        raise ValueError(name + " requires exact usable int64 nanoseconds")


def _digest(value, name):
    if (type(value) is not str or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)):
        raise ValueError(name + " requires a lowercase SHA256 digest")
    return value


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate schedule JSON key")
        result[key] = value
    return result


def _nonfinite(value):
    raise ValueError("nonfinite schedule JSON constant: " + value)


def _timestamp(value, name):
    if type(value) is not str or not 0 < len(value) <= 64 or _UTC_NS_TEXT.fullmatch(value) is None:
        raise ValueError(name + " requires bounded UTC timestamp text")
    try:
        stamp = pd.Timestamp(value)
        if pd.isna(stamp) or stamp.tzinfo is None or stamp.utcoffset().total_seconds() != 0:
            raise ValueError("UTC timestamp required")
        result = stamp.value
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(name + " requires an exact UTC nanosecond timestamp") from error
    _ns(result, name)
    return result


def _month(index):
    return pd.Timestamp(year=2022 + index // 12, month=index % 12 + 1, day=1, tz="UTC").value


def _document(raw, expected):
    _digest(expected, "expected_sha256")
    if type(raw) is not bytes or not 0 < len(raw) <= MAXIMUM_BYTES:
        raise ValueError("schedule source must be bounded immutable bytes")
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("schedule source SHA256 mismatch")
    try:
        value = json.loads(raw, object_pairs_hook=_unique, parse_constant=_nonfinite)
    except (UnicodeError, RecursionError) as error:
        raise ValueError("invalid bounded schedule JSON") from error
    if type(value) is not dict or set(value) != _ROOT_KEYS:
        raise ValueError("schedule root schema/outcome fields differ")
    literals = {"schema": "quantbt.q121166.native_schedule.v1", "status": "RETAINED_PROJECTION_EXTRACTED",
        "rights": SOURCE_RIGHTS, "selection": SELECTION, "outcomes_exposed": False,
        "archive_payloads_decoded": 0, "optimizer_runs": 0, "schedule_rows": 48,
        "full_archive_task_crosscheck": ARCHIVE_STATUS}
    if any(type(value[key]) is not type(expected_value) or value[key] != expected_value
           for key, expected_value in literals.items()):
        raise ValueError("schedule rights/native-anchor/no-outcomes provenance differs")
    if type(value["schedules"]) is not dict or set(value["schedules"]) != {"CARRY", "TA"}:
        raise ValueError("exact CARRY and TA schedules required")
    sources = value["source_witnesses"]
    paths = {_SOURCE_ROOT + study + "/" + filename for _, study in _STUDIES
             for filename in ("decision-report.json", *(f"origin-{i:02d}.json" for i in range(24)))}
    if type(sources) is not dict or set(sources) != paths:
        raise ValueError("complete exact source witness roster required")
    for path, digest in sources.items():
        _digest(digest, path)
    return value


def _params(label, params):
    if type(params) is not dict:
        raise ValueError("schedule params must be a plain JSON mapping")
    if label == "CARRY":
        threshold = params.get("entry_bps")
        if (type(threshold) not in (int, float) or not 0 <= threshold <= 2
                or not math.isfinite(threshold)):
            raise ValueError("CARRY entry_bps must retain its finite JSON numeric representation")
        validate_carry_params(params)
    else:
        if set(params) != {"channel_bars", "stop_atr_mult"}:
            raise ValueError("TA requires its exact two parameter keys")
        channel, stop = params["channel_bars"], params["stop_atr_mult"]
        if (type(channel) is not int or not 24 <= channel <= 240 or (channel - 24) % 12
                or type(stop) not in (int, float) or not 1 <= stop <= 4
                or not math.isfinite(stop) or not float((stop - 1) * 4).is_integer()):
            raise ValueError("TA parameters differ from the declared typed grid")
    # Preserve original float/int values, including legacy tolerated entry_bps
    # representations. Hashing/checking never snaps a value onto another grid.
    return _canonical(params)


def _row(label, index, row):
    if type(row) is not dict or set(row) != _ROW_KEYS:
        raise ValueError("native schedule row schema/outcome fields differ")
    if type(row["fold_id"]) not in (int, str) or row["fold_id"] not in (index, str(index)):
        raise ValueError("schedule must retain chronological folds 0..23")
    for field in ("task_id", "revision_id", "candidate_id", "evaluation_id", "params_identity"):
        _digest(row[field], field)
    params_json = _params(label, row["params"])
    if hashlib.sha256(params_json.encode("utf-8")).hexdigest() != row["params_identity"]:
        raise ValueError("native parameter SHA256 mismatch")
    clock = row["decision_clock"]
    if (type(clock) is not dict or set(clock) != _CLOCK_KEYS
            or clock["clock_mode"] != "historical_replay"):
        raise ValueError("exact historical native clock required")
    cutoff, sealed, first = (_timestamp(clock[key], key) for key in ("cutoff", "sealed", "first_forward_action"))
    origin, is_start, is_end, start, end = (_timestamp(row[key], key)
        for key in ("origin", "is_start", "is_end", "forward_start", "forward_end"))
    if (cutoff != _month(index) or end != _month(index + 1) or origin != cutoff
            or is_end != cutoff or is_start >= is_end or start != first
            or first != cutoff + HOUR_NS or not cutoff <= sealed <= first):
        raise ValueError("native cutoff/seal/IS/action/monthly coverage clocks differ")
    return cutoff, sealed, first, end, is_start, is_end, params_json


def _project(label, study, rows, sources, period):
    if type(rows) is not list or len(rows) != 24:
        raise ValueError("exactly 24 monthly rows per alpha required")
    policies, witnesses, identities = [], [], {key: set() for key in ("task_id", "revision_id", "evaluation_id")}
    cursor = period.opening_at_ns
    for index, row in enumerate(rows):
        cutoff, sealed, first, end, is_start, is_end, params_json = _row(label, index, row)
        for key, seen in identities.items():
            if row[key] in seen:
                raise ValueError("duplicate schedule " + key)
            seen.add(row[key])
        opening, closing = max(cutoff, period.opening_at_ns), min(end, period.closing_at_ns)
        if opening >= closing:
            continue
        clipped = FinancialWfoPeriodV1(opening_at_ns=opening, closing_at_ns=closing,
            interval_ns=HOUR_NS, first_action_at_ns=max(first, opening + HOUR_NS))
        if opening != cursor or sealed > clipped.first_action_at_ns:
            raise ValueError("clipped policy coverage gap or unavailable anchor")
        cursor = closing
        policies.append(FinancialWfoPolicyV1(period=clipped, params=dict(row["params"])))
        path = _SOURCE_ROOT + study + f"/origin-{index:02d}.json"
        witnesses.append(ScheduleRowWitness(label=label, fold_id=index, task_id=row["task_id"],
            revision_id=row["revision_id"], candidate_id=row["candidate_id"], evaluation_id=row["evaluation_id"],
            params_identity=row["params_identity"], params_json=params_json, source_row_sha256=_hash(row),
            source_origin_path=path, source_origin_sha256=sources[path], original_cutoff_ns=cutoff,
            original_sealed_ns=sealed, original_first_action_ns=first, original_forward_end_ns=end,
            original_is_start_ns=is_start, original_is_end_ns=is_end, clipped_period=clipped))
    if not policies or cursor != period.closing_at_ns:
        raise ValueError("requested account horizon is not fully covered")
    return tuple(policies), tuple(witnesses)


def bind_schedules(raw: bytes, *, expected_sha256: str, opening_at_ns: int,
                   closing_at_ns: int) -> JointSchedules:
    """Bind exact retained native anchors without exposing outcomes or resetting.

    The caller supplies the authenticated whole-file digest (RETAINED_SHA256 for
    the held pack). Source-witness digests are retained declarations, not fresh
    external-file verification. No full-archive/deployment claim is upgraded.
    Whole-file provenance changes on suffix revisions; window_identity and the
    selected row witnesses depend only on the selected clipped rows and clocks.
    """
    _ns(opening_at_ns, "opening_at_ns")
    _ns(closing_at_ns, "closing_at_ns")
    period = FinancialWfoPeriodV1(opening_at_ns=opening_at_ns, closing_at_ns=closing_at_ns,
        interval_ns=HOUR_NS, first_action_at_ns=opening_at_ns + HOUR_NS)
    value = _document(raw, expected_sha256)
    projected, witnesses = {}, ()
    for label, study in _STUDIES:
        projected[label], rows = _project(label, study, value["schedules"][label], value["source_witnesses"], period)
        witnesses += rows
    window_identity = _hash(dict(schema="quantbt.joint166.clipped_schedule.v1", rights=RIGHTS,
        period=asdict(period), rows=[asdict(row) for row in witnesses]))
    return JointSchedules(period=period, carry_policies=projected["CARRY"], ta_policies=projected["TA"],
        provenance=ScheduleProvenance(source_sha256=expected_sha256,
            source_witnesses=tuple(sorted(value["source_witnesses"].items()))),
        rows=witnesses, window_identity=window_identity)
