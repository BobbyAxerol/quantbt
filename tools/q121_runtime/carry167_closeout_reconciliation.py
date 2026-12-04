"""Pure Carry metadata joins, not a checkpoint, native census or public return.

The caller authenticates/reads files. ``parse_metadata`` accepts one pinned
logical-census line; ``metadata_event`` binds its decoded row to pinned census
and journal references. No file, harness, codec with constructors or runtime
is imported here. Producer SHA256s are content identities, not Git revisions.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import PurePosixPath
import re

SCHEMA = "quantbt.q121167.closeout_attempt_ledger.v1"
CAPTURE_SCHEMA = "quantbt.q121167.live_study_capture.v1"
RUNS = {"original": "q121-16-7-current-carry-20261116-01",
        "replacement": "q121-16-7-carry-final-origin-20261117-01"}
TABLES = {"binding", "proposal_intent", "objective_returned", "objective_raised",
          "proposal_terminal", "returned_trials"}
COMMON = {"schema", "study", "trial", "params"}
ROW_KEYS = {
    "proposal_intent": COMMON | {"status", "native_starts"},
    "objective_returned": COMMON | {"value"},
    "objective_raised": COMMON | {"exception_type"},
    "proposal_terminal": COMMON | {"state", "values", "user_attrs", "system_attrs",
        "distributions", "intermediate_values", "datetime_start", "datetime_complete", "wall_clock_scope"},
    "returned_trials": {"schema", "study", "record_ordinal", "record", "record_type"},
}


def _need(ok, reason):
    if not ok:
        raise ValueError("Carry closeout: " + reason)


def _keys(value, keys):
    _need(type(value) is dict and set(value) == set(keys), "exact metadata fields required")


def _sha(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _path(value):
    _need(type(value) is str and PurePosixPath(value).is_absolute()
          and str(PurePosixPath(value)) == value and ".." not in PurePosixPath(value).parts,
          "canonical absolute input path required")
    return value


def _ref(value, pins):
    _keys(value, {"path", "sha256"})
    _need(_sha(value["sha256"]) and pins.get(_path(value["path"])) == value["sha256"],
          "input pin missing or changed")
    return deepcopy(value)


def _bits(value):
    if type(value) is float:
        return "float", value.hex()
    if type(value) in (tuple, list):
        return "sequence", tuple(_bits(v) for v in value)
    if type(value) is dict:
        return "mapping", tuple((k, _bits(value[k])) for k in sorted(value))
    return type(value).__name__, value


def _params(value):
    _keys(value, {"funding_lookback", "entry_bps"})
    _need(type(value["funding_lookback"]) is int and type(value["entry_bps"]) is float
          and math.isfinite(value["entry_bps"]), "exact finite Carry parameter types required")
    return _bits(value)


def parse_metadata(raw, *, expected_sha256, maximum_bytes=256 * 1024):
    """Decode only primitive research-logical metadata; reject arrays/types.

    For NDJSON, the caller pins each delivered line in its sealed read manifest.
    A whole compressed-file hash is NOT a line hash. Tagged -inf/nan are retained
    as data; the reducer never accepts them as COMPLETE objective observations.
    """
    _need(type(raw) is bytes and type(maximum_bytes) is int
          and 0 < len(raw) <= maximum_bytes <= 256 * 1024, "metadata byte limit")
    _need(_sha(expected_sha256) and sha256(raw).hexdigest() == expected_sha256,
          "metadata byte identity differs")

    def pairs(items):
        result = {}
        for key, value in items:
            _need(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    def constant(value):
        raise ValueError("Carry closeout: untagged nonfinite number " + value)

    budget = [0]

    def logical(value, depth=0):
        budget[0] += 1
        _need(depth <= 32 and budget[0] <= 16384, "metadata nesting/node limit")
        if type(value) is list:
            return [logical(v, depth + 1) for v in value]
        if type(value) is not dict:
            _need(type(value) in (str, bool, int, float, type(None))
                  and (type(value) is not float or math.isfinite(value)), "primitive metadata required")
            return value
        if "@quantbt" not in value:
            return {k: logical(v, depth + 1) for k, v in value.items()}
        kind = value["@quantbt"]
        if kind in ("int", "float"):
            _keys(value, {"@quantbt", "value"})
            text = value["value"]
            _need(type(text) is str and len(text) <= 128, "bounded numeric token required")
            result = int(text) if kind == "int" else float.fromhex(text)
            _need((str(result) if kind == "int" else result.hex()) == text, "canonical numeric token required")
            return result
        if kind in ("timestamp", "timedelta"):
            _keys(value, {"@quantbt", "nanoseconds", "timezone"} if kind == "timestamp"
                  else {"@quantbt", "nanoseconds"})
            token = value["nanoseconds"]
            _need(type(token) is str and len(token) <= 32 and str(int(token)) == token,
                  "canonical timestamp integer required")
            if kind == "timestamp":
                zone = value["timezone"]
                _need(zone is None or type(zone) is str and len(zone) <= 128, "timestamp timezone data required")
            return deepcopy(value)
        _need(kind in ("mapping", "tuple"), "unsupported logical type; no arrays or constructors")
        _keys(value, {"@quantbt", "items"})
        _need(type(value["items"]) is list, "logical items list required")
        if kind == "tuple":
            return tuple(logical(v, depth + 1) for v in value["items"])
        result = {}
        for item in value["items"]:
            _need(type(item) is list and len(item) == 2 and type(item[0]) is str
                  and item[0] not in result, "duplicate or invalid logical mapping key")
            result[item[0]] = logical(item[1], depth + 1)
        return result

    try:
        return logical(json.loads(raw, object_pairs_hook=pairs, parse_constant=constant))
    except (UnicodeError, RecursionError) as error:
        raise ValueError("Carry closeout: invalid bounded JSON metadata") from error


def metadata_event(artifact, entry, *, source_ref, record_ref, expected_pins):
    """Adapt one decoded ``{file, table, value}`` census entry, without IO.

    Only attempt tables/binding belong here. The driver filters other tables
    explicitly; dropped attempt rows fail the reducer's complete slot census.
    References certify input identity only, never account execution or money.
    """
    _keys(entry, {"file", "table", "value"})
    _need(type(artifact) is str and artifact in RUNS and type(entry["table"]) is str
          and entry["table"] in TABLES, "wrong artifact or metadata role")
    _need(type(entry["file"]) is str and re.fullmatch(r"record-[0-9]{6}\.json", entry["file"]),
          "exact journal filename required")
    row = entry["value"]
    if entry["table"] != "binding":
        _need(type(row) in (list, tuple) and len(row) == 1, "one original capture row required")
        row = row[0]
    _need(type(row) is dict, "capture mapping required")
    source, record = _ref(source_ref, expected_pins), _ref(record_ref, expected_pins)
    _need(PurePosixPath(record["path"]).name == entry["file"], "journal reference filename differs")
    return dict(artifact=artifact, file=entry["file"], table=entry["table"], row=deepcopy(row),
                source_ref=source, record_ref=record)


def _artifact(name, value, pins):
    _keys(value, {"run_id", "python_producer_revision", "native_wheel_ref", "evidence_root",
                  "seal_ref", "receipt_ref", "command_status", "command_wall_seconds"})
    _need(value["run_id"] == RUNS[name] and _sha(value["python_producer_revision"]),
          "run or producer identity differs")
    _path(value["evidence_root"])
    for key in ("native_wheel_ref", "seal_ref", "receipt_ref"):
        _ref(value[key], pins)
    seconds = value["command_wall_seconds"]
    _need(type(seconds) in (int, float) and math.isfinite(seconds) and seconds > 0,
          "original positive command cost required; no unknown-as-zero")
    _need(value["command_status"] in {"FAIL_RETAINED", "PASS"}, "original receipt disposition required")
    if name == "original":
        _need(value["command_status"] == "FAIL_RETAINED", "original public-return failure must remain")


def _population(events, artifact, origin, role, terminals_expected):
    rows, returned, seen, active = [], {}, set(), None
    for event in events:
        table, item = event["table"], event["row"]
        if table == "returned_trials":
            _need(role != "ABANDONED" and active is None and len(rows) == 128,
                  "orphan or premature returned trial")
            record = item["record"]
            _need(type(record) is dict and item["record_type"] == "quantbt.walkforward.WalkForwardTrialRecord",
                  "original returned trial type required")
            trial = record.get("trial_id")
            _need(type(trial) is int and 0 <= trial < 128 and trial not in returned
                  and type(item["record_ordinal"]) is int and item["record_ordinal"] == len(returned),
                  "duplicate, missing or conflicting returned trial")
            _need(item["record_ordinal"] == trial, "returned trial ordinal differs")
            old = rows[trial]
            _need(_params(record.get("params")) == _bits(old["params"])
                  and type(record.get("pruned")) is bool
                  and record["pruned"] == (old["status"] == "PRUNED"), "returned trial disposition/params differ")
            objective = record.get("objective")
            _need(type(objective) is float and (objective == -math.inf if record["pruned"]
                  else _bits(objective) == _bits(old["objective"])), "returned objective differs; prune is not zero")
            metadata = record.get("selection_metadata")
            _need(type(metadata) is dict, "returned selection metadata required")
            reason = metadata.get("reason")
            _need(reason in (None, "DUPLICATE_EFFECTIVE_PARAMS") if old["prune_reason"] == "DUPLICATE_PARAMS"
                  else reason == old["prune_reason"], "returned prune reason differs")
            returned[trial] = event["record_ref"]
            old["refs"]["returned_trial"] = deepcopy(event["record_ref"])
            continue
        trial = item["trial"]
        _need(trial == len(rows) and trial < 128 and not returned, "missing, duplicate or orphan attempt")
        if table == "proposal_intent":
            _need(active is None and item["params"] is None and item["status"] == "BEFORE_ORIGINAL_SAMPLING"
                  and item["native_starts"] == "NOT_INFERRED", "nonterminal intent identity differs")
            active = dict(intent=event, outcome=None)
            continue
        _need(active is not None, "orphan outcome/terminal without intent")
        if table in {"objective_returned", "objective_raised"}:
            _need(active["outcome"] is None, "duplicate/conflicting objective outcome")
            _params(item["params"])
            if table == "objective_returned":
                _need(type(item["value"]) is float and math.isfinite(item["value"]), "finite objective required")
            else:
                _need(type(item["exception_type"]) is str and bool(item["exception_type"]), "exception identity required")
            active["outcome"] = event
            continue
        outcome = active["outcome"]
        _need(table == "proposal_terminal" and outcome is not None, "terminal lacks objective disposition")
        key, state = _params(item["params"]), item["state"]
        _need(key == _params(outcome["row"]["params"]), "terminal/objective parameters conflict")
        _need(state in {"COMPLETE", "PRUNED", "FAIL"}, "unknown terminal status")
        for field in ("user_attrs", "system_attrs", "intermediate_values", "distributions"):
            _need(type(item[field]) is dict, "terminal attributes required")
        _need(item["wall_clock_scope"] == "OPTUNA_METADATA_NOT_ECONOMIC_AVAILABILITY", "wrong terminal clock role")
        duplicate, reason, objective = key in seen, None, None
        declared = item["user_attrs"].get("qms_rejection_reason")
        if state == "COMPLETE":
            objective = outcome["row"].get("value")
            _need(not duplicate and declared is None and outcome["table"] == "objective_returned"
                  and _bits(item["values"]) == _bits((objective,)), "COMPLETE outcome/value conflict")
        else:
            exception = outcome["row"].get("exception_type")
            _need(outcome["table"] == "objective_raised" and item["values"] is None, "raised terminal cannot have a value")
            if state == "PRUNED":
                _need(exception == "optuna.exceptions.TrialPruned", "prune exception differs")
                reason = "DUPLICATE_PARAMS" if duplicate else declared
                _need(declared in (None, "DUPLICATE_EFFECTIVE_PARAMS") if duplicate
                      else reason == "ZERO_DAILY_RETURN_VARIANCE", "unsupported or conflicting prune reason")
            else:
                _need(role == "ABANDONED" and exception != "optuna.exceptions.TrialPruned", "FAIL cannot be adopted or relabeled prune")
                reason = exception
        seen.add(key)
        rows.append(dict(artifact=artifact["run_id"], origin_id=origin, study_id=origin, trial_id=trial,
            seed=731 + origin * 1_000_003, role=role, status=state, params=deepcopy(item["params"]),
            objective=objective, prune_reason=reason if state == "PRUNED" else None,
            failure_exception=reason if state == "FAIL" else None,
            refs=dict(intent=deepcopy(active["intent"]["record_ref"]),
                      objective=deepcopy(outcome["record_ref"]), terminal=deepcopy(event["record_ref"]))))
        active = None
    _need(len(rows) == terminals_expected, "missing or excess terminal slots")
    if role == "ABANDONED":
        _need(active is not None and active["intent"]["row"]["trial"] == 112, "single unresolved original intent required")
        refs = dict(intent=deepcopy(active["intent"]["record_ref"]))
        if active["outcome"] is not None:
            refs["objective"] = deepcopy(active["outcome"]["record_ref"])
        rows.append(dict(artifact=artifact["run_id"], origin_id=origin, study_id=origin,
            trial_id=112, seed=27_000_812, role="UNKNOWN", status="UNKNOWN", params=None,
            objective=None, prune_reason=None, failure_exception=None, refs=refs))
    else:
        _need(active is None and set(returned) == set(range(128)), "adopted origin needs all 128 returned slots")
    return rows


def reconcile(artifacts, events, *, expected_pins):
    """Join 27 inherited + one replacement origin; preserve abandoned costs.

    ``artifacts`` has exactly original/replacement identities. Events must be
    strictly journal-ordered within each artifact, including exactly one binding.
    Pins and all byte authentication remain independently owned by the caller.
    """
    _keys(artifacts, RUNS)
    _need(type(expected_pins) is dict and bool(expected_pins), "sealed input pins required")
    for name, artifact in artifacts.items():
        _artifact(name, artifact, expected_pins)
    _need(artifacts["original"]["native_wheel_ref"]["sha256"] == artifacts["replacement"]["native_wheel_ref"]["sha256"],
          "replacement native artifact identity differs")
    _need(artifacts["original"]["evidence_root"] != artifacts["replacement"]["evidence_root"]
          and artifacts["original"]["seal_ref"]["path"] != artifacts["replacement"]["seal_ref"]["path"],
          "adopted/abandoned artifact overlap")
    groups, last, bindings, sources = {}, {}, set(), {}
    for count, event in enumerate(events):
        _need(count < 16384, "attempt metadata event limit")
        _keys(event, {"artifact", "file", "table", "row", "source_ref", "record_ref"})
        name, item, table = event["artifact"], event["row"], event["table"]
        checked = metadata_event(name, dict(file=event["file"], table=table,
            value=item if table == "binding" else [item]), source_ref=event["source_ref"],
            record_ref=event["record_ref"], expected_pins=expected_pins)
        ordinal = int(checked["file"][7:13])
        _need(ordinal > last.get(name, -1), "duplicate/conflicting or unordered journal record")
        last[name] = ordinal
        artifact = artifacts[name]
        _need(checked["record_ref"]["path"] == artifact["evidence_root"] + "/" + checked["file"], "wrong run journal path")
        sources[checked["source_ref"]["path"]] = checked["source_ref"]["sha256"]
        if table == "binding":
            _need(ordinal == 0 and name not in bindings and _bits(item) == _bits({
                "run_id": artifact["run_id"], "python_producer_revision": artifact["python_producer_revision"]}),
                "original binding/producer identity differs")
            bindings.add(name)
            continue
        _need(name in bindings, "capture row before run binding")
        _keys(item, ROW_KEYS[table])
        _need(item["schema"] == CAPTURE_SCHEMA, "capture schema differs")
        scope = item["study"]
        _keys(scope, {"study_id", "random_seed", "evaluate_oos_candidates"})
        origin = scope["study_id"]
        _need(type(origin) is int and 0 <= origin < 28 and (name == "original" or origin == 27), "wrong origin or replacement role")
        _need(type(scope["random_seed"]) is int and scope["random_seed"] == 731 + origin * 1_000_003
              and scope["evaluate_oos_candidates"] is False, "seed derivation or IS role differs")
        if table != "returned_trials":
            _need(type(item["trial"]) is int and 0 <= item["trial"] < 128, "bounded integer trial required")
        groups.setdefault((name, origin), []).append(checked)
    expected = {("original", origin) for origin in range(28)} | {("replacement", 27)}
    _need(bindings == set(RUNS) and set(groups) == expected, "missing or orphan origin population")
    rows = []
    for (name, origin), group in sorted(groups.items()):
        role = "ABANDONED" if name == "original" and origin == 27 else (
            "ADOPTED_INHERITED" if name == "original" else "ADOPTED_REPLACEMENT")
        rows.extend(_population(group, artifacts[name], origin, role, 112 if role == "ABANDONED" else 128))
    counts = {role: {status: sum(r["role"] == role and r["status"] == status for r in rows)
                    for status in ("COMPLETE", "PRUNED", "FAIL", "UNKNOWN")}
              for role in ("ADOPTED_INHERITED", "ADOPTED_REPLACEMENT", "ABANDONED", "UNKNOWN")}
    return dict(schema=SCHEMA, status="METADATA_RECONCILED_NOT_FULL_CARRY_ACCEPTANCE",
        artifacts=deepcopy(artifacts), metadata_sources=sources, attempts=rows, counts=counts,
        adopted_origins=28, adopted_terminal_attempts=3584, inherited_terminal_attempts=3456,
        replacement_terminal_attempts=128, abandoned_terminal_attempts=112, unknown_intents=1,
        all_terminal_attempts=3696, all_intents=3697,
        prune_reasons=dict(Counter(r["prune_reason"] for r in rows if r["status"] == "PRUNED")),
        native_starts=None, native_work=None, old_global_python_work="UNCERTIFIED_RETAINED",
        original_public_wfo_return=False, exact_full_wfo_resume=False, whole_carry_qualified=False)
