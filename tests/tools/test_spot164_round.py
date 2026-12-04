"""Synthetic successor custody only; never spawn a child or import native code."""
import json
import math

import pytest

from tools.q121_runtime import spot164_native_guard as guard
from tools.q121_runtime import spot164_round as rounds


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.fixture(autouse=True)
def isolated_guard(monkeypatch):
    for name in ("ACTIVE_ROUND", "ROOT", "PARENT", "LANE", "ADMISSION", "SCRATCH", "TARGET"):
        monkeypatch.setattr(guard, name, getattr(guard, name))
    monkeypatch.setattr(guard, "ACTIVE_ROUND", "original")
    def denied(*_args, **_kwargs):
        raise AssertionError("round tests must not spawn subprocesses")
    for name in ("Popen", "run", "check_output"):
        monkeypatch.setattr(guard.subprocess, name, denied)


@pytest.fixture
def successor(tmp_path, monkeypatch):
    monkeypatch.setattr(rounds, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    guard.configure_round("bands-v2")
    original = rounds.round_config("original")["lane"]
    for index, name in enumerate(rounds.COMMANDS):
        save(original / "commands" / name / "receipt.json", dict(
            status="FAIL_RETAINED" if index == 1 else "PASS",
            wall_seconds=6.0 if index < 8 else 6.952052208944224,
            timing_scope=guard.TIMING_SCOPE))
    for name, seconds in zip(rounds.STANDALONE,
                             (0.02775711298454553, 0.0001853971043601632,
                              5.495079029002227, 1.9661120809614658)):
        save(original / name, dict(seconds=seconds))
    stop = original / "scope-stop.json"
    save(stop, json.loads(stop.read_bytes()) | dict(
        status="STOP_NOT_ACCEPTED_ZERO_FILL", native_sessions_spent=2))
    for ordinal, key in enumerate(("index_basket-base-family", "index_basket-base-generic"), 1):
        save(original / "native-session-intents" / f"{ordinal:02}.json", dict(
            key=key, output=str((original / key).relative_to(tmp_path)), request_sha256="a" * 64))
        save(original / key / "entry.json", dict(request_sha256="a" * 64))
        save(original / key / "receipt.json", dict(status=guard.FINANCE_PASS))
    save(original / "blobs/frozen.blob", {"full_packet": "preserved"})
    save(original / "commands/preflight-01/gate.json", {"four_requests": "preserved"})
    pins = {str(p.relative_to(tmp_path)): guard.q.digest(p)
            for p in original.rglob("*") if p.is_file()}
    cost_names = {str((original / "commands" / n / "receipt.json").relative_to(tmp_path))
                  for n in rounds.COMMANDS}
    cost_names.update(str((original / n).relative_to(tmp_path)) for n in rounds.STANDALONE)
    grant = dict(schema="quantbt.q121164.stage1_native_admission.v1",
        status="OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS", **guard.LIMITS,
        maximum_workers=1, numeric_threads=1, maximum_network_requests=0, maximum_builds=0,
        minimum_disk_reserve_bytes=5 * 1024**3, incremental_peak_forecast_bytes=512 * 1024**2,
        minimum_available_ram_bytes=512 * 1024**2, minimum_free_inodes=10_000,
        allowed_roles=list(guard.ROLES), families=list(guard.FAMILIES), scenarios=list(guard.SCENARIOS),
        facades=list(guard.FACADES), evidence_root=str(guard.LANE.relative_to(tmp_path)),
        scratch_roots=[str(p.relative_to(tmp_path)) for p in (guard.SCRATCH, guard.TARGET)],
        native_candidate=str((guard.PARENT / "native-candidate-observation-v2.json").relative_to(tmp_path)),
        pure_gate=str((guard.PARENT / "stage1-pure/commands/preflight-01/gate.json").relative_to(tmp_path)),
        pure_gate_sha256="a" * 64, native_wheel_sha256="b" * 64, native_extension_sha256="c" * 64,
        amendment="PREFIX125_BANDS_V2", original_native_sessions=2, maximum_total_tranche_sessions=10,
        inherited_cost_pins={n: pins[n] for n in cost_names}, protected_original_pins=pins)
    save(guard.ADMISSION, grant)
    return grant


def repin(grant, path):
    name = str(path.relative_to(rounds.ROOT))
    grant["protected_original_pins"][name] = guard.q.digest(path)
    if name in grant["inherited_cost_pins"]:
        grant["inherited_cost_pins"][name] = guard.q.digest(path)


def test_round_paths_environment_and_explicit_guard_selection(monkeypatch):
    monkeypatch.delenv("Q121_SPOT_NATIVE_ROUND", raising=False)
    original = rounds.round_config()
    assert original["name"] == "original"
    assert original["lane"].name == "stage1-native"
    assert original["admission"].name == "stage1_native_admission.json"
    monkeypatch.setenv("Q121_SPOT_NATIVE_ROUND", "bands-v2")
    successor = rounds.round_config()
    assert successor["lane"].name == "stage1-native-bands-v2"
    assert successor["scratch"].name == "stage1-native-bands-v2-pytest"
    assert successor["admission"].name == "stage1_band_admission.json"
    assert guard.ACTIVE_ROUND == "original"
    assert "Q121_SPOT_NATIVE_ROUND" not in guard.environment("tests")
    assert rounds.round_config("original") == original
    guard.configure_round("bands-v2")
    assert guard.environment("tests")["Q121_SPOT_NATIVE_ROUND"] == "bands-v2"
    assert guard.environment("finance")["TMPDIR"] == str(successor["scratch"])
    guard.configure_round("original")
    assert guard.LANE == original["lane"]
    assert "Q121_SPOT_NATIVE_ROUND" not in guard.environment("readback")
    with pytest.raises(ValueError, match="unregistered"):
        rounds.round_config("retry")


def test_configuration_uses_stable_root_not_qualify_root(tmp_path, monkeypatch):
    monkeypatch.setattr(guard.q, "ROOT", tmp_path / "not-the-owner-root")
    config = guard.configure_round("bands-v2")
    assert config["lane"] == guard.ROOT / rounds.ATTEMPT / "stage1-native-bands-v2"
    assert guard.TARGET == guard.ROOT / rounds.ATTEMPT / "scratch/observation-v2-import"


def test_all_thirteen_pinned_costs_including_failure_are_charged(successor):
    assert len(successor["inherited_cost_pins"]) == 13
    assert guard.validate_grant(successor) is successor
    assert rounds.inherited_seconds(successor) == pytest.approx(62.44118582899682)
    assert guard.used_seconds() == pytest.approx(62.44118582899682)
    del successor["inherited_cost_pins"][next(iter(successor["inherited_cost_pins"]))]
    with pytest.raises(ValueError, match="nine command and four standalone"):
        rounds.inherited_seconds(successor)


@pytest.mark.parametrize("cost", [-1, True, "1", math.nan, math.inf])
@pytest.mark.parametrize("name", ["commands/tests-01/receipt.json", "cleanup-01/receipt.json"])
def test_invalid_cost_cannot_be_refunded_even_if_repinned(successor, cost, name):
    path = rounds.round_config("original")["lane"] / name
    record = json.loads(path.read_bytes())
    record["wall_seconds" if name.startswith("commands/") else "seconds"] = cost
    save(path, record)
    repin(successor, path)
    with pytest.raises(ValueError, match="unknown inherited aggregate cost"):
        rounds.inherited_seconds(successor)


@pytest.mark.parametrize("name", ["commands/tests-01/receipt.json", "metadata-01/receipt.json",
    "native-session-intents/01.json", "scope-stop.json", "blobs/frozen.blob",
    "commands/preflight-01/gate.json"])
def test_any_original_evidence_mutation_is_rejected(successor, name):
    path = rounds.round_config("original")["lane"] / name
    path.write_text("tampered")
    with pytest.raises(ValueError, match="custody changed"):
        rounds.validate_round_grant(successor)


@pytest.mark.parametrize("broken", ["intent-order", "third-intent", "stop", "missing-pin", "extra-file"])
def test_two_ordered_intents_stop_and_entire_manifest_are_required(successor, broken):
    original = rounds.round_config("original")["lane"]
    if broken == "intent-order":
        path = original / "native-session-intents/01.json"
        save(path, json.loads(path.read_bytes()) | {"key": "index_basket-base-generic"})
        repin(successor, path)
    elif broken == "third-intent":
        path = original / "native-session-intents/03.json"
        save(path, {})
        repin(successor, path)
    elif broken == "stop":
        path = original / "scope-stop.json"
        save(path, json.loads(path.read_bytes()) | {"status": "PASS"})
        repin(successor, path)
    elif broken == "missing-pin":
        del successor["protected_original_pins"][str((original / "blobs/frozen.blob").relative_to(rounds.ROOT))]
    else:
        save(original / "unexpected.json", {})
    with pytest.raises(ValueError):
        rounds.validate_round_grant(successor)


@pytest.mark.parametrize("field,value", [("amendment", "OTHER"), ("original_native_sessions", 0),
    ("maximum_total_tranche_sessions", 11), ("maximum_native_sessions", 9),
    ("maximum_total_seconds", 1201), ("maximum_run_seconds", True)])
def test_successor_cannot_expand_or_reset_authority(successor, field, value):
    with pytest.raises(ValueError):
        guard.validate_grant(successor | {field: value})


@pytest.mark.parametrize("broken", [None, "aggregate", "sessions", "fresh-ceiling"])
def test_own_history_includes_inherited_cost_and_sessions_without_reset(successor, broken):
    inherited = rounds.inherited_seconds(successor)
    out = guard.LANE / "commands/synthetic"
    save(out / "entry.json", dict(role="tests", ordinal=1))
    receipt = dict(status="FAIL_RETAINED", wall_seconds=3.5, timing_scope=guard.TIMING_SCOPE,
        entry_sha256=guard.q.digest(out / "entry.json"), aggregate_wall_seconds=inherited + 3.5,
        new_native_sessions=0, cumulative_native_sessions=2, native_intents={})
    if broken == "aggregate":
        receipt["aggregate_wall_seconds"] = 3.5
    elif broken == "sessions":
        receipt["cumulative_native_sessions"] = 0
    elif broken == "fresh-ceiling":
        receipt.update(cumulative_native_sessions=11, native_intents={str(i): "a" * 64 for i in range(9)})
    save(out / "receipt.json", receipt)
    if broken:
        with pytest.raises(ValueError, match="budget reset"):
            guard.used_seconds()
    else:
        assert guard.used_seconds() == pytest.approx(inherited + 3.5)
        assert (rounds.round_config("original")["lane"] / "scope-stop.json").is_file()
