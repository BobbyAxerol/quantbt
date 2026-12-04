"""Synthetic pure metadata witnesses, authored but not run before main seals."""
from copy import deepcopy
from hashlib import sha256
import json
import math

import pytest

from tools.q121_runtime import carry167_closeout_reconciliation as closeout


def _wire(value):
    if type(value) is dict:
        return {"@quantbt": "mapping", "items": [[k, _wire(v)] for k, v in sorted(value.items())]}
    if type(value) is tuple:
        return {"@quantbt": "tuple", "items": [_wire(v) for v in value]}
    if type(value) is list:
        return [_wire(v) for v in value]
    if type(value) in (int, float):
        return {"@quantbt": type(value).__name__, "value": str(value) if type(value) is int else value.hex()}
    return value


def _params(number):
    return dict(funding_lookback=3 + 3 * (number % 20), entry_bps=float(number // 20) / 10)


@pytest.fixture(scope="module")
def authored():
    pins, artifacts, events = {}, {}, []

    def ref(path):
        value = dict(path=path, sha256=sha256(path.encode()).hexdigest())
        pins[path] = value["sha256"]
        return value

    for name, run_id in closeout.RUNS.items():
        root = "/authored/" + name
        artifacts[name] = dict(run_id=run_id, python_producer_revision=("a" if name == "original" else "b") * 64,
            evidence_root=root + "/evidence", native_wheel_ref=ref("/authored/native.whl"),
            seal_ref=ref(root + "/seal.json"), receipt_ref=ref(root + "/receipt.json"),
            command_status="FAIL_RETAINED", command_wall_seconds=21804.0 if name == "original" else 839.0)
        source_ref, ordinal = ref(root + "/logical-census.ndjson.gz"), 0

        def emit(table, row):
            nonlocal ordinal
            file = f"record-{ordinal:06d}.json"
            ordinal += 1
            events.append(closeout.metadata_event(name, dict(file=file, table=table,
                value=row if table == "binding" else [row]), source_ref=source_ref,
                record_ref=ref(artifacts[name]["evidence_root"] + "/" + file), expected_pins=pins))

        emit("binding", {key: artifacts[name][key] for key in ("run_id", "python_producer_revision")})
        complete_counts = [75, 82, 76, 84, 82, 63, 89, 65, 65, 64, 66, 58, 61, 64,
                           71, 80, 76, 78, 71, 76, 85, 76, 72, 82, 67, 74, 71, 80]
        for origin in (range(28) if name == "original" else (27,)):
            abandoned = name == "original" and origin == 27
            complete = complete_counts[origin] if name == "original" else 85
            scope = dict(study_id=origin, random_seed=731 + origin * 1_000_003,
                         evaluate_oos_candidates=False)
            returned = []
            for trial in range(112 if abandoned else 128):
                base = dict(schema=closeout.CAPTURE_SCHEMA, study=deepcopy(scope), trial=trial)
                zero = name == "original" and origin == 23 and trial == 97
                params = _params(complete if zero else trial if trial < complete else trial % complete)
                emit("proposal_intent", dict(base, params=None, status="BEFORE_ORIGINAL_SAMPLING",
                                              native_starts="NOT_INFERRED"))
                pruned = trial >= complete
                if pruned:
                    emit("objective_raised", dict(base, params=params, exception_type="optuna.exceptions.TrialPruned"))
                else:
                    emit("objective_returned", dict(base, params=params, value=float(trial) + 0.25))
                attrs = {"qms_rejection_reason": "ZERO_DAILY_RETURN_VARIANCE"} if zero else {}
                emit("proposal_terminal", dict(base, params=params, state="PRUNED" if pruned else "COMPLETE",
                    values=None if pruned else (float(trial) + 0.25,), user_attrs=attrs, system_attrs={},
                    distributions={}, intermediate_values={}, datetime_start="2026-11-16T07:00:00",
                    datetime_complete="2026-11-16T07:00:01",
                    wall_clock_scope="OPTUNA_METADATA_NOT_ECONOMIC_AVAILABILITY"))
                returned.append(dict(trial_id=trial, params=params, pruned=pruned,
                    objective=-math.inf if pruned else float(trial) + 0.25,
                    selection_metadata={"reason": "ZERO_DAILY_RETURN_VARIANCE"} if zero else {}))
            if abandoned:
                emit("proposal_intent", dict(schema=closeout.CAPTURE_SCHEMA, study=deepcopy(scope), trial=112,
                    params=None, status="BEFORE_ORIGINAL_SAMPLING", native_starts="NOT_INFERRED"))
            else:
                for trial, record in enumerate(returned):
                    emit("returned_trials", dict(schema=closeout.CAPTURE_SCHEMA, study=deepcopy(scope),
                        record_ordinal=trial, record=record, record_type="quantbt.walkforward.WalkForwardTrialRecord"))
    return artifacts, events, pins


@pytest.fixture
def inputs(authored):
    return deepcopy(authored)


def _event(events, table, *, artifact="original", origin=0, trial=0):
    return next(e for e in events if e["artifact"] == artifact and e["table"] == table
        and e["row"]["study"]["study_id"] == origin
        and (e["row"]["record"]["trial_id"] if table == "returned_trials" else e["row"]["trial"]) == trial)


def _reduce(inputs):
    artifacts, events, pins = inputs
    return closeout.reconcile(artifacts, iter(events), expected_pins=pins)


def test_full_roster_counts_identity_costs_and_unknown(inputs):
    result = _reduce(inputs)
    assert result["schema"] == closeout.SCHEMA
    assert (result["adopted_terminal_attempts"], result["all_terminal_attempts"], result["all_intents"]) == (3584, 3696, 3697)
    assert result["counts"]["ADOPTED_REPLACEMENT"] == dict(COMPLETE=85, PRUNED=43, FAIL=0, UNKNOWN=0)
    assert result["counts"]["ADOPTED_INHERITED"] == dict(COMPLETE=1973, PRUNED=1483, FAIL=0, UNKNOWN=0)
    assert result["counts"]["ABANDONED"] == dict(COMPLETE=80, PRUNED=32, FAIL=0, UNKNOWN=0)
    assert result["prune_reasons"] == dict(DUPLICATE_PARAMS=1557, ZERO_DAILY_RETURN_VARIANCE=1)
    unknown, = [r for r in result["attempts"] if r["status"] == "UNKNOWN"]
    assert (unknown["origin_id"], unknown["trial_id"], unknown["seed"]) == (27, 112, 27_000_812)
    assert unknown["objective"] is None and unknown["params"] is None
    assert set(unknown["refs"]) == {"intent"}
    for origin in range(28):
        adopted = [r for r in result["attempts"] if r["origin_id"] == origin and r["role"].startswith("ADOPTED")]
        assert [r["trial_id"] for r in adopted] == list(range(128))
        assert all(set(r["refs"]) == {"intent", "objective", "terminal", "returned_trial"} for r in adopted)
    assert result["native_starts"] is None and result["native_work"] is None
    assert result["old_global_python_work"] == "UNCERTIFIED_RETAINED"
    assert result["original_public_wfo_return"] is result["exact_full_wfo_resume"] is result["whole_carry_qualified"] is False
    assert result["artifacts"] == inputs[0]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("table", ["proposal_intent", "objective_returned", "proposal_terminal", "returned_trials"])
def test_missing_adopted_slot_is_rejected(inputs, table):
    inputs[1].remove(_event(inputs[1], table))
    with pytest.raises(ValueError):
        _reduce(inputs)


def test_missing_whole_origin_is_rejected(inputs):
    inputs[1][:] = [e for e in inputs[1] if e["table"] == "binding" or e["row"]["study"]["study_id"] != 8]
    with pytest.raises(ValueError, match="origin population"):
        _reduce(inputs)


def test_duplicate_record_even_if_identical_is_rejected(inputs):
    inputs[1].insert(2, deepcopy(inputs[1][1]))
    with pytest.raises(ValueError, match="duplicate/conflicting"):
        _reduce(inputs)


@pytest.mark.parametrize("mutation", ["seed", "seed_bool", "origin", "role", "trial_bool", "schema", "zero_start", "extra_counter"])
def test_attempt_scope_and_false_zero_guards(inputs, mutation):
    row = _event(inputs[1], "proposal_intent")["row"]
    if mutation == "seed":
        row["study"]["random_seed"] += 1
    elif mutation == "seed_bool":
        row["study"]["random_seed"] = True
    elif mutation == "origin":
        row["study"]["study_id"] = 28
    elif mutation == "role":
        row["study"]["evaluate_oos_candidates"] = True
    elif mutation == "trial_bool":
        row["trial"] = False
    elif mutation == "schema":
        row["schema"] = "other"
    elif mutation == "zero_start":
        row["native_starts"] = 0
    else:
        row["native_starts_measured"] = 0
    with pytest.raises(ValueError):
        _reduce(inputs)


@pytest.mark.parametrize("mutation", ["status", "zero_prune", "reason", "params", "objective", "duplicate_complete", "clock"])
def test_terminal_conflicts_and_prune_reasons(inputs, mutation):
    terminal = _event(inputs[1], "proposal_terminal", trial=75)["row"]
    if mutation == "status":
        terminal["state"] = "RUNNING"
    elif mutation == "zero_prune":
        terminal["values"] = (0.0,)
    elif mutation == "reason":
        terminal["user_attrs"]["qms_rejection_reason"] = "UNREGISTERED_REASON"
    elif mutation == "params":
        terminal["params"] = _params(200)
    elif mutation == "objective":
        _event(inputs[1], "proposal_terminal")["row"]["values"] = (0.0,)
    elif mutation == "duplicate_complete":
        params = deepcopy(_event(inputs[1], "proposal_terminal")["row"]["params"])
        for table in ("proposal_terminal", "objective_returned"):
            _event(inputs[1], table, trial=1)["row"]["params"] = params
    else:
        terminal["wall_clock_scope"] = "ECONOMIC_AVAILABILITY"
    with pytest.raises(ValueError):
        _reduce(inputs)


@pytest.mark.parametrize("mutation", ["pruned_flag", "pruned_zero", "reason", "id", "type"])
def test_returned_records_cannot_override_terminals(inputs, mutation):
    event = _event(inputs[1], "returned_trials", trial=75)
    record = event["row"]["record"]
    if mutation == "pruned_flag":
        record["pruned"] = False
    elif mutation == "pruned_zero":
        record["objective"] = 0.0
    elif mutation == "reason":
        record["selection_metadata"]["reason"] = "ZERO_DAILY_RETURN_VARIANCE"
    elif mutation == "id":
        record["trial_id"] = 74
    else:
        event["row"]["record_type"] = "untrusted.harness.Constructor"
    with pytest.raises(ValueError):
        _reduce(inputs)


def test_nonduplicate_prune_requires_declared_reason(inputs):
    _event(inputs[1], "proposal_terminal", origin=23, trial=97)["row"]["user_attrs"] = {}
    with pytest.raises(ValueError, match="prune reason"):
        _reduce(inputs)


@pytest.mark.parametrize("mutation", ["missing_pending", "wrong_pending", "wrong_run", "wrong_producer", "overlap", "wrong_path", "changed_pin", "cost_zero", "public_pass"])
def test_unknown_and_artifact_identity_guards(inputs, mutation):
    artifacts, events, pins = inputs
    if mutation == "missing_pending":
        events.remove(_event(events, "proposal_intent", origin=27, trial=112))
    elif mutation == "wrong_pending":
        _event(events, "proposal_intent", origin=27, trial=112)["row"]["trial"] = 113
    elif mutation == "wrong_run":
        artifacts["original"]["run_id"] = artifacts["replacement"]["run_id"]
    elif mutation == "wrong_producer":
        artifacts["original"]["python_producer_revision"] = "c" * 64
    elif mutation == "overlap":
        artifacts["replacement"]["evidence_root"] = artifacts["original"]["evidence_root"]
    elif mutation == "wrong_path":
        event = _event(events, "proposal_intent")
        path = "/other/" + event["file"]
        pins[path] = event["record_ref"]["sha256"]
        event["record_ref"]["path"] = path
    elif mutation == "changed_pin":
        pins[artifacts["original"]["seal_ref"]["path"]] = "c" * 64
    elif mutation == "cost_zero":
        artifacts["original"]["command_wall_seconds"] = 0
    else:
        artifacts["original"]["command_status"] = "PASS"
    with pytest.raises(ValueError):
        _reduce(inputs)


def test_abandoned_fail_is_retained_without_native_promotion(inputs):
    outcome = _event(inputs[1], "objective_returned", origin=27)
    outcome["table"] = "objective_raised"
    outcome["row"].pop("value")
    outcome["row"]["exception_type"] = "authored.Failure"
    _event(inputs[1], "proposal_terminal", origin=27)["row"].update(state="FAIL", values=None)
    result = _reduce(inputs)
    assert result["counts"]["ABANDONED"] == dict(COMPLETE=79, PRUNED=32, FAIL=1, UNKNOWN=0)
    failed, = [r for r in result["attempts"] if r["status"] == "FAIL"]
    assert failed["failure_exception"] == "authored.Failure"
    assert failed["objective"] is None and result["native_starts"] is None


def test_no_input_aliases_escape_result(inputs):
    result = _reduce(inputs)
    result["artifacts"]["original"]["run_id"] = "mutated"
    result["attempts"][0]["params"]["entry_bps"] = 99.0
    assert inputs[0]["original"]["run_id"] == closeout.RUNS["original"]
    assert _event(inputs[1], "proposal_terminal")["row"]["params"]["entry_bps"] == 0.0


def test_parse_logical_values_without_harness_constructors():
    entry = dict(file="record-000012.json", table="proposal_terminal", value=[dict(
        state="PRUNED", params=_params(1), values=None, metadata=(-math.inf, math.nan))])
    raw = json.dumps(_wire(entry), allow_nan=False).encode()
    decoded = closeout.parse_metadata(raw, expected_sha256=sha256(raw).hexdigest())
    assert decoded["value"][0]["params"] == entry["value"][0]["params"]
    assert decoded["value"][0]["metadata"][0] == -math.inf
    assert math.isnan(decoded["value"][0]["metadata"][1])


@pytest.mark.parametrize("value", [dict(timestamp="2024"),
    {"@quantbt": "timestamp", "nanoseconds": "1711929600000000000", "timezone": "UTC"},
    {"@quantbt": "timedelta", "nanoseconds": "-1"}])
def test_timestamp_metadata_is_preserved_as_data(value):
    raw = json.dumps(value).encode()
    assert closeout.parse_metadata(raw, expected_sha256=sha256(raw).hexdigest()) == value


@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}',
    b'{"@quantbt":"mapping","items":[["x",1],["x",2]]}',
    b'{"@quantbt":"int","value":"01"}', b'{"@quantbt":"ndarray","base64":"AAAA"}',
    b'{"@quantbt":"enum","type":"untrusted.Constructor","value":0}', b'\xff'])
def test_parser_rejects_ambiguous_or_executable_metadata(raw):
    with pytest.raises(ValueError):
        closeout.parse_metadata(raw, expected_sha256=sha256(raw).hexdigest())


def test_parser_pins_bytes_and_bounds_before_decode():
    raw = b'{"x":1}'
    with pytest.raises(ValueError, match="identity"):
        closeout.parse_metadata(raw, expected_sha256="0" * 64)
    with pytest.raises(ValueError, match="byte limit"):
        closeout.parse_metadata(raw, expected_sha256=sha256(raw).hexdigest(), maximum_bytes=2)
    raw = b'[' * 40 + b'0' + b']' * 40
    with pytest.raises(ValueError, match="nesting"):
        closeout.parse_metadata(raw, expected_sha256=sha256(raw).hexdigest())


def test_adapter_rejects_nonattempt_roles_and_multiple_rows(inputs):
    _, events, pins = inputs
    event = _event(events, "proposal_intent")
    kwargs = dict(source_ref=event["source_ref"], record_ref=event["record_ref"], expected_pins=pins)
    with pytest.raises(ValueError, match="role"):
        closeout.metadata_event("original", dict(file=event["file"], table="native_dispatch", value=[event["row"]]), **kwargs)
    with pytest.raises(ValueError, match="one original"):
        closeout.metadata_event("original", dict(file=event["file"], table=event["table"], value=[event["row"]] * 2), **kwargs)
