"""Pure source/fake-constructor/cold-packet tests. No production/native calls."""
import ast
import builtins
from hashlib import sha256
import importlib.util
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime import runtime_pexec as runtime
from tools.q121_runtime import sourceprep_pexec as prep


@pytest.fixture(scope="module")
def reviewed_source_root(tmp_path_factory):
    source = prep.ROOT
    if all((source / name).is_file() and sha256((source / name).read_bytes()).hexdigest() == digest
           for name, digest in prep._PINS):
        return source

    commit = "d6ed2fb149040ab91621f459974ff308b81eb88a"
    staged = tmp_path_factory.mktemp("pexec-reviewed-source")
    for name, digest in prep._PINS:
        original = subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=source)
        assert sha256(original).hexdigest() == digest, name
        destination = staged / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(original)
    return staged


@pytest.fixture
def reviewed_oracle_root(reviewed_source_root, monkeypatch):
    for module in (prep, runtime._support("sourceprep_pexec")):
        monkeypatch.setattr(module, "ROOT", reviewed_source_root)


def _constructors(spec):
    def factory(name):
        def construct(**kwargs):
            return SimpleNamespace(record=name, fields=kwargs)
        return construct
    return {name: factory(name) for name in spec["constructor_bindings"].values()}


def test_bottom_up_exact_fake_constructor_binding():
    spec = prep.build_spec()
    request = runtime.build_request(spec, constructors=_constructors(spec))
    assert request.record.endswith("FinancialReplayRequest")
    assert request.fields["opening_balances"] == ((0, 0, (20000, 0, 0, 0, 0, 0, 0)),
                                                 (0, 1, (0, 0, 0, 0, 0, 0, 0)))
    bundle = request.fields["order_bundle"].fields
    task = bundle["algorithm_bundle"].fields["tasks"][0].fields
    assert task["policy"].record.endswith("AlgorithmSlicing")
    assert task["policy"].fields == dict(child_count=2, minimum_child_count=1,
        cadence_ns=5, twap=True, reference=None, random_seed=None)
    assert "kind" not in task["policy"].fields and "schema_version" not in request.fields
    assert task["template"].fields["price_ticks"] is None
    assert type(task["policy"].fields["twap"]) is bool
    assert type(request.fields["fx"][0].fields["value"]) is float
    assert bundle["scheduled_commands"] == bundle["opportunities"] == ()
    assert all(type(row.fields["levels"]) is tuple for row in bundle["liquidity_bundle"].fields["events"])


@pytest.mark.parametrize("value", [True, 5.0, 6])
def test_fixture_drift_rejected_before_constructor(value):
    spec = prep.build_spec()
    constructors = _constructors(spec)
    spec["request"]["order_bundle"]["algorithm_bundle"]["tasks"][0]["template"]["demand_count"] = value
    with pytest.raises(ValueError, match="unsupported mutation"):
        runtime.build_request(spec, constructors=constructors)


def test_registry_cannot_add_or_omit_constructor():
    spec = prep.build_spec()
    constructors = _constructors(spec)
    constructors.pop(next(iter(constructors)))
    with pytest.raises(ValueError, match="registry"):
        runtime.build_request(spec, constructors=constructors)


def test_file_loading_never_imports_production_or_changes_sys_path(monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in {"quantbt", "_quantbt_native", "quantbt_native", "optuna"}:
            raise AssertionError("runtime import forbidden")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    before = list(sys.path)
    binding = importlib.util.spec_from_file_location("isolated_runtime_pexec", runtime.__file__)
    module = importlib.util.module_from_spec(binding)
    binding.loader.exec_module(module)
    spec = prep.build_spec()
    module.build_request(spec, constructors=_constructors(spec))
    assert sys.path == before


def test_sealed_source_and_full_bounds_are_finite_without_production():
    proof = runtime.describe()
    bound = proof["full_output_bound"]
    assert proof["status"] == "SOURCE_BOUND" and proof["native_calls"] == 0
    assert bound["status"] == "DECLARED_WIRE_DOMAIN_FITS"
    assert bound["array_count"] <= 256
    assert bound["header_bytes"] <= 256 * 1024
    assert bound["array_bytes"] <= bound["expanded_npy_bytes"] <= 4 * 1024**2
    assert bound["archive_bytes"] + bound["header_bytes"] <= 4 * 1024**2
    assert proof["truncation"] is False
    plan = runtime.capture_plan(prep.build_spec())
    assert plan.history.kind == "null"
    native = dict(plan.native.fields)
    assert native["observation_history"].kind == "null"
    order = dict(native["order_execution"].fields)
    assert order["packages"].kind == "null"
    algorithm = dict(order["algorithms"].fields)
    assert algorithm["trace_descriptions"].maximum == 27
    assert algorithm["trace_descriptions"].item.maximum == 384


def test_seal_change_stops_before_any_request(tmp_path, monkeypatch):
    (tmp_path / "entry.json").write_bytes(b"{}")
    monkeypatch.setattr(runtime, "SEALED", tmp_path)
    monkeypatch.setattr(runtime, "ENTRY_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="entry changed"):
        runtime.describe()


def test_closed_codec_roundtrip_is_lossless_and_cold(tmp_path):
    packets = runtime._support("limited165.packets")
    source = np.arange(25, dtype="<i8")
    result = SimpleNamespace(native=SimpleNamespace(buffer=source, owner=None),
        metadata=dict(label="all bytes retained"), observation_history=None)
    manifest = packets.write_packet(tmp_path / "packet", result,
        binding=dict(request_sha256="x"), provenance=dict(kind="synthetic_test"))
    source[:] = -1
    cold = packets.read_packet(tmp_path / "packet", manifest_sha256=manifest["manifest_sha256"])
    assert cold.result.native.buffer.tolist() == list(range(25))
    assert cold.result.native.owner is None and not cold.result.native.buffer.flags.writeable
    assert cold.manifest["complete_output"] is True


def test_packet_hash_corruption_rejected(tmp_path):
    packets = runtime._support("limited165.packets")
    result = SimpleNamespace(native=SimpleNamespace(data=np.arange(3, dtype="<i8")),
                             metadata={}, observation_history=None)
    packets.write_packet(tmp_path / "packet", result, binding={}, provenance=dict(kind="synthetic_test"))
    with pytest.raises(ValueError, match="manifest hash"):
        packets.read_packet(tmp_path / "packet", manifest_sha256="0" * 64)


def test_run_ordering_and_single_public_call_are_source_enforced():
    tree = ast.parse(Path(runtime.__file__).read_text())
    run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run")
    calls = [node for node in ast.walk(run) if isinstance(node, ast.Call)]
    simulate = [node for node in calls if isinstance(node.func, ast.Attribute) and node.func.attr == "simulate"]
    assert len(simulate) == 1
    saves = {node.args[1].value: node.lineno for node in calls
             if isinstance(node.func, ast.Name) and node.func.id == "_save"
             and len(node.args) > 1 and isinstance(node.args[1], ast.Constant)}
    validate = next(node for node in calls if isinstance(node.func, ast.Name) and node.func.id == "validate_packet")
    assert saves["intent.json"] < simulate[0].lineno < saves["packet-saved.json"] < validate.lineno < saves["result.json"]
    assert not any(isinstance(node, (ast.For, ast.While)) for node in ast.walk(run))
    assert "failure.json" in saves


def test_consumed_output_stops_before_preflight(tmp_path, monkeypatch):
    output = tmp_path / "used"
    output.mkdir()
    def forbidden(*args, **kwargs):
        raise AssertionError("consumed attempt cannot preflight")
    monkeypatch.setattr(runtime, "preflight", forbidden)
    with pytest.raises(FileExistsError):
        runtime.run(output)


@pytest.mark.usefixtures("reviewed_oracle_root")
def test_cold_oracle_rejects_failed_capture_before_native_access():
    packet = SimpleNamespace(manifest=dict(complete_output=False), result=SimpleNamespace(
        exception=None, capture_errors=[]))
    with pytest.raises(ValueError, match="incomplete/failed"):
        runtime.validate_packet(packet, prep.build_spec())


@pytest.mark.usefixtures("reviewed_oracle_root")
def test_cold_oracle_rejects_wrong_saved_binding():
    packet = SimpleNamespace(manifest=dict(complete_output=True, binding=dict(request_sha256="0" * 64)),
        result=SimpleNamespace(exception=None, capture_errors=[]))
    with pytest.raises(ValueError, match="saved request binding"):
        runtime.validate_packet(packet, prep.build_spec())


def _hand_journal():
    expected = prep.expected_trace(prep.build_spec())
    metadata, counts = [], []
    cash, base = 20000, 0
    for i, fill in enumerate(expected["fills"]):
        at, spent, lots = fill["economic_at"], fill["quote_count"], fill["lots"]
        # A deliberately different, source-valid reserve amount makes the
        # oracle reconcile bucket transfers instead of guessing reserve prices.
        reserve = 1000
        for bucket, before, after in ((0, cash, cash-reserve), (1, 0, reserve),
                                      (1, reserve, 0), (0, cash-reserve, cash),
                                      (0, cash, cash-spent)):
            metadata.append([10*i + len(metadata), 71, at, at, 0, 0, bucket])
            counts.append([before, after])
        metadata.append([10*i + len(metadata), 71, at, at, 0, 1, 0])
        counts.append([base, base+lots])
        cash -= spent
        base += lots
    return SimpleNamespace(posting_metadata=np.array(metadata, dtype="<i8").reshape(-1),
        posting_counts=np.array(counts, dtype="<i8").reshape(-1), posting_count=len(metadata),
        audit_posting_rows=len(metadata)), expected


@pytest.mark.usefixtures("reviewed_oracle_root")
def test_independent_full_journal_includes_reserve_and_release_buckets():
    native, expected = _hand_journal()
    assert runtime._journal(native, expected) is None
    assert expected["quote_spent_count"] == 511
    assert expected["balance_rows"] == [[0, 0, [19489, 0, 0, 0, 0, 0, 0]],
                                        [0, 1, [5, 0, 0, 0, 0, 0, 0]]]


@pytest.mark.parametrize("field,index,delta", [("posting_counts", 0, 1),
    ("posting_metadata", 4, 1), ("posting_metadata", 6, 2), ("posting_metadata", 3, 1)])
@pytest.mark.usefixtures("reviewed_oracle_root")
def test_journal_corruptions_fail_on_actual_amounts_owner_bucket_and_clock(field, index, delta):
    native, expected = _hand_journal()
    getattr(native, field)[index] += delta
    with pytest.raises(ValueError):
        runtime._journal(native, expected)
