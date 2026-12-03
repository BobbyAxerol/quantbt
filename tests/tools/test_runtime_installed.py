"""Pure successor boundary tests. No QuantBT, native, Optuna or accounts."""
import ast
import base64
import contextlib
from dataclasses import dataclass, field
import fcntl
import gzip
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tools.q121_runtime import runtime_installed as runtime


def leaf(value):
    return runtime.load_tool(runtime.ROOT, "night168_consumer").full_value(value)


def bounds():
    return dict(financial_invocations=23, proposals=12,
                financial_packet_raw_bytes=256 * 1024, public_packet_raw_bytes=2 * 1024**2)


def events(output):
    return [json.loads(row) for row in (output / "invocations.jsonl").read_text().splitlines()]


def graph_nodes(encoded):
    found = {}

    def visit(value):
        if isinstance(value, dict):
            if "$id" in value:
                assert value["$id"] not in found
                found[value["$id"]] = value
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
    visit(encoded)
    return found


def test_full_codec_preserves_exact_bits_masks_tables_and_index_timezone():
    index = pd.date_range("2020-12-16", periods=4, freq="h", tz="UTC")
    vector = np.array([0., -0., np.nan, np.inf], dtype="<f8")
    frame = pd.DataFrame({"number": vector, "status": ["VALID", "MISSING", "VALID", "INVALID"]}, index=index)
    encoded = runtime.FullCodec(leaf).encode(dict(frame=frame, valid=np.array([True, False, True, False])))
    nodes = graph_nodes(encoded)
    arrays = [n["value"] for n in nodes.values() if n["type"] == "numpy.ndarray"]
    assert any(a.get("bytes_base64") and base64.b64decode(a["bytes_base64"]) == vector.tobytes() for a in arrays)
    assert any(a.get("bytes_base64") and base64.b64decode(a["bytes_base64"]) == index.asi8.tobytes() for a in arrays)
    assert any(n["value"].get("timezone") == "UTC" for n in nodes.values())
    assert any(n["value"].get("dtypes") == ["float64", "object"] for n in nodes.values())
    assert any(a.get("items") == ["VALID", "MISSING", "VALID", "INVALID"] for a in arrays)


def test_actual_wfo_cycle_and_continuous_retention_shape_are_complete(tmp_path):
    @dataclass
    class ContinuousAccountRetention:
        entries: tuple

    @dataclass
    class WalkForwardResult:
        folds: list
        backtest_result: object = None
        metadata: dict = field(default_factory=dict)
        mode5_continuous_accounts: object = None

    @dataclass
    class BacktestResult:
        equity: object
        returns: object
        positions: object
        closes: object
        metadata: dict = field(default_factory=dict)

    index = pd.date_range("2020-12-16", periods=3, freq="h", tz="UTC")
    series = pd.Series([20000., 20001., 20002.], index=index)
    result = BacktestResult(series, series.pct_change(), series.to_frame("DEMO"), series.to_frame("close"))
    retained = ContinuousAccountRetention((("a" * 64, dict(equity=np.array([1., 2.]), valid=np.array([True, False]))),))
    wf = WalkForwardResult([], result, dict(trial_ledger=[dict(state="COMPLETE")]), retained)
    result.metadata.update(walk_forward_result=wf, walk_forward=dict(n_folds=2))
    result.additional_public_audit = pd.DataFrame({"status": ["COMPLETE"]})
    proof = runtime.retain_full(tmp_path, "original", result, leaf, limit=2 * 1024**2)
    encoded = json.loads(gzip.decompress(Path(proof["path"]).read_bytes()))
    nodes = graph_nodes(encoded)
    assert encoded["value"]["additional_public_audit"]
    assert any(n["type"].endswith("WalkForwardResult") for n in nodes.values())
    assert any(n["type"].endswith("ContinuousAccountRetention") for n in nodes.values())
    wf_node = next(n for n in nodes.values() if n["type"].endswith("WalkForwardResult"))
    assert wf_node["value"]["backtest_result"] == {"$ref": encoded["$id"]}
    assert proof["status"] == "FULL_OUTPUT_RETAINED"


def test_unsupported_field_retains_all_other_return_fields_before_failure(tmp_path):
    @dataclass
    class Result:
        equity: object
        unsupported: object

    with pytest.raises(ValueError, match="incomplete"):
        runtime.retain_full(tmp_path, "failed", Result(np.array([3., 4.]), object()), leaf, limit=100000)
    manifest = json.loads((tmp_path / "failed-manifest.json").read_bytes())
    packet = json.loads(gzip.decompress((tmp_path / "failed.json.gz").read_bytes()))
    assert manifest["status"] == "FAIL_RETAINED"
    assert packet["value"]["equity"] and packet["value"]["capture_errors"]["unsupported"]


def test_output_bound_failure_keeps_original_complete_packet(tmp_path):
    with pytest.raises(ValueError, match="out-of-bound"):
        runtime.retain_full(tmp_path, "overflow", np.arange(20), leaf, limit=1)
    assert (tmp_path / "overflow.json.gz").is_file()
    assert json.loads((tmp_path / "overflow-manifest.json").read_bytes())["raw_bytes"] > 1


def test_financial_debit_is_durable_before_call_and_return_saved_before_downstream(tmp_path):
    session = runtime.CaptureSession(tmp_path, bounds(), leaf)

    def original():
        assert events(tmp_path)[0]["event"] == "DEBITED_BEFORE_CALL"
        return np.array([20000., 20001.])

    value = session.call("original", original)
    assert np.array_equal(value, [20000., 20001.])
    assert events(tmp_path)[1]["event"] == "RETURN_SAVED_BEFORE_DOWNSTREAM"
    assert (tmp_path / "finance-01.json.gz").is_file()


def test_original_failure_is_counted_and_poisoned_session_cannot_retry(tmp_path):
    session = runtime.CaptureSession(tmp_path, bounds(), leaf)
    called = []

    def failing():
        called.append(True)
        raise RuntimeError("original failure")

    with pytest.raises(RuntimeError, match="original failure"):
        session.call("failed", failing)
    with pytest.raises(ValueError, match="first failure"):
        session.call("replacement", failing)
    assert len(called) == session.finance == 1
    assert events(tmp_path)[-1]["event"] == "FAIL_RETAINED_NO_RETRY"


def test_financial_ceiling_blocks_call_before_invocation(tmp_path):
    session = runtime.CaptureSession(tmp_path, bounds(), leaf)
    session.finance = 23
    with pytest.raises(ValueError, match="ceiling"):
        session.call("overgrant", lambda: pytest.fail("called overgrant"))
    assert not (tmp_path / "invocations.jsonl").exists()


def test_nested_fallback_single_is_not_double_debited_and_public_return_is_captured(tmp_path):
    @dataclass
    class Result:
        equity: object
        metadata: dict = field(default_factory=dict)

    class Endpoint:
        def _run_single(self):
            return Result(np.array([20000., 20001.]))

        def backtest(self, *, aggregate=False):
            result = self._run_single()
            if aggregate:
                result.metadata["walk_forward"] = dict(trial_table=pd.DataFrame({"trial_id": [0]}))
            return result

    class Scorer:
        def _score_fallback(self):
            return Endpoint().backtest()

        def score(self):
            return self._score_fallback()

    class Study:
        def ask(self):
            return "original-trial"

    originals = Endpoint._run_single, Endpoint.backtest, Scorer._score_fallback, Scorer.score, Study.ask
    session = runtime.CaptureSession(tmp_path, bounds(), leaf)
    with session.hooks(Endpoint, Scorer, Study):
        assert Study().ask() == "original-trial"
        Scorer().score()
        Endpoint().backtest(aggregate=True)
        assert session.finance == 2 and session.public_returns == 1 and session.proposals == 1
        assert (tmp_path / "public-01.json.gz").exists()
        session.phase = "cold"
        for callback in (Endpoint().backtest, Scorer().score, Study().ask):
            with pytest.raises(ValueError, match="cold report"):
                callback()
    assert originals == (Endpoint._run_single, Endpoint.backtest, Scorer._score_fallback, Scorer.score, Study.ask)


def test_proposal_debit_is_before_ask_and_limit_is_not_replaced(tmp_path):
    class Endpoint:
        def _run_single(self):
            pass

        def backtest(self):
            pass

    class Scorer:
        def _score_fallback(self):
            pass

    class Study:
        def ask(self):
            assert events(tmp_path)[-1]["event"] == "PROPOSAL_DEBITED_BEFORE_ASK"
            return 1

    session = runtime.CaptureSession(tmp_path, bounds(), leaf)
    with session.hooks(Endpoint, Scorer, Study):
        for _ in range(12):
            assert Study().ask() == 1
        with pytest.raises(ValueError, match="proposal ceiling"):
            Study().ask()
    assert session.proposals == 12


def test_visual_reservations_add_to_shared_hard_limits_without_page_truncation():
    a, b = runtime.VisualBudget(), runtime.VisualBudget()
    a.debit(64, 48)
    b.debit(64, 48)
    assert a.figures + b.figures == 128 and a.files + b.files == 96
    with pytest.raises(ValueError, match="every page retained"):
        a.debit(1, 0)
    assert a.figures == 64


def test_target_finder_never_falls_through_to_dependency_site(tmp_path):
    target = tmp_path / "site"
    target.mkdir()
    finder = runtime.TargetOnlyFinder(target)
    with pytest.raises(ModuleNotFoundError, match="absent from exact target"):
        finder.find_spec("quantbt")
    with pytest.raises(ValueError, match="escaped target"):
        finder.find_spec("quantbt.endpoint", [str(tmp_path / "dependency")])
    assert finder.find_spec("unrelated_dependency") is None


def test_loaded_production_namespace_requires_verifiable_target_origin(tmp_path, monkeypatch):
    module = ModuleType("quantbt")
    module.__path__ = [str(tmp_path / "other")]
    monkeypatch.setitem(runtime.sys.modules, "quantbt", module)
    with pytest.raises(ValueError, match="outside target"):
        runtime.verify_module_origins(tmp_path / "site")


def _cold_bootstrap(target, checkout, dependency, *, reject_switch=False):
    code = """
from pathlib import Path
import sys

repo, target, checkout, dependency = map(Path, sys.argv[1:5])
stdlib = tuple(dict.fromkeys(path.resolve() for path in map(Path, sys.path) if path.is_dir()))
sys.path.insert(0, str(repo))
from tools.q121_runtime import runtime_installed as runtime

assert Path(runtime.__file__).resolve() == repo / "tools/q121_runtime/runtime_installed.py"
runtime.interpreter_roots = lambda: {dependency, *stdlib}
sys.path[:] = [str(checkout), "", str(dependency), str(target.parent / "untrusted"), *map(str, stdlib)]
assert runtime.bootstrap_only(target, checkout) == target
assert sys.path == list(map(str, (target, dependency, *stdlib)))
assert isinstance(sys.meta_path[0], runtime.TargetOnlyFinder)
if sys.argv[5] == "True":
    try:
        runtime.bootstrap_only(dependency, checkout)
    except ValueError as error:
        assert "cannot switch" in str(error)
    else:
        raise AssertionError("bootstrapped worker accepted a different target")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", code, str(runtime.ROOT),
         str(target), str(checkout), str(dependency), str(reject_switch)],
        cwd=checkout, capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr


def test_bootstrap_retains_only_exact_interpreter_roots(tmp_path):
    target, checkout, dependency = (tmp_path / n for n in ("site", "repo", "dependency"))
    for path in (target, checkout, dependency):
        path.mkdir()
    _cold_bootstrap(target, checkout, dependency, reject_switch=True)


def test_exact_interpreter_dependency_site_inside_checkout_is_preserved(tmp_path):
    checkout, target = tmp_path / "repo", tmp_path / "site"
    dependency = checkout / ".venv/lib/python3.12/site-packages"
    dependency.mkdir(parents=True)
    target.mkdir()
    _cold_bootstrap(target, checkout, dependency)


@pytest.mark.parametrize("unit", ("ns", "us", "ms", "s"))
def test_datetime_codec_labels_actual_tick_resolution(unit):
    index = pd.date_range("2020-12-16", periods=2, freq="h", tz="UTC").as_unit(unit)
    encoded = runtime.FullCodec(leaf).encode(index)
    assert encoded["value"]["unit"] == unit
    ticks = encoded["value"]["ticks"]["value"]
    assert base64.b64decode(ticks["bytes_base64"]) == index.asi8.tobytes()


def test_masked_array_retains_mask_fill_and_underlying_bits():
    original = np.ma.array([1., 123.], mask=[False, True], fill_value=-999.)
    encoded = runtime.FullCodec(leaf).encode(original)["value"]
    assert base64.b64decode(encoded["data"]["value"]["bytes_base64"]) == original.data.tobytes()
    assert base64.b64decode(encoded["mask"]["value"]["bytes_base64"]) == np.ma.getmaskarray(original).tobytes()
    assert encoded["fill_value"] == -999.


def test_categorical_table_retains_unused_categories_order_and_codes():
    frame = pd.DataFrame(dict(status=pd.Categorical(["COMPLETE", None],
        categories=["FAILED", "COMPLETE", "UNUSED"], ordered=True)))
    encoded = runtime.FullCodec(leaf).encode(frame)
    metadata = encoded["value"]["extension_metadata"][0]
    assert metadata["ordered"] is True
    codes = metadata["codes"]["value"]
    assert base64.b64decode(codes["bytes_base64"]) == frame.status.cat.codes.to_numpy().tobytes()


def test_preloaded_target_production_is_still_not_a_fresh_bootstrap(tmp_path, monkeypatch):
    target, checkout = tmp_path / "site", tmp_path / "repo"
    target.mkdir()
    checkout.mkdir()
    monkeypatch.setattr(runtime, "_BOOTSTRAP", None)
    monkeypatch.setitem(runtime.sys.modules, "quantbt", SimpleNamespace(__file__=str(target / "quantbt.py")))
    with pytest.raises(ValueError, match="preloaded"):
        runtime.bootstrap_only(target, checkout)


def test_owner_requires_matching_held_inode_and_not_just_metadata(tmp_path):
    root = tmp_path / "repo"
    (root / ".maturin").mkdir(parents=True)
    path = root / ".maturin/q121-runtime-owner.lock"
    path.write_text("{}")
    with path.open("rb") as stream:
        with pytest.raises(ValueError, match="not locked"):
            runtime.inherited_owner(root)
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert runtime.inherited_owner(root) == stream.fileno()


def test_entry_verifies_every_source_and_input_pin(tmp_path):
    root, lane = tmp_path / "repo", tmp_path / "lane"
    source = root / ".maturin/q121-16-8/attempt-001/source-prep-01"
    source.mkdir(parents=True)
    lane.mkdir()
    code = root / "fixture.py"
    code.write_text("fixed-source")
    (source / "pexec-request.json").write_text("{}")
    entry = dict(schema="quantbt.runtime_successor.v1", status="SEALED_NOT_EXECUTED",
                 pins={"fixture.py": runtime.digest_file(code)},
                 inputs={"pexec-request.json": runtime.digest_file(source / "pexec-request.json")})
    runtime.save(lane / "entry.json", entry)
    assert runtime.verify_entry(lane, root) == entry
    (source / "pexec-request.json").write_text('{"changed":true}')
    with pytest.raises(ValueError, match="inputs changed"):
        runtime.verify_entry(lane, root)


def test_new_installation_receipt_validates_complete_members_not_old_target(tmp_path):
    target, lane = tmp_path / "wheel/site", tmp_path / "lane"
    target.mkdir(parents=True)
    lane.mkdir()
    (target / "_quantbt_native").mkdir()
    native = target / "_quantbt_native/native.so"
    native.write_bytes(b"opaque-never-imported")
    core = target / "quantbt.py"
    core.write_text("never-imported")
    seal = lane / "source-seal.json"
    seal.write_text("{}")
    members = {p.relative_to(target).as_posix(): runtime.digest_file(p) for p in (native, core)}
    receipt = dict(schema="quantbt.runtime_successor.install.v1", status="PASS_INSTALLED_BYTES",
                   kind="wheel", target=str(target), installed_members=members,
                   native_members={"_quantbt_native/native.so": runtime.digest_file(native)},
                   source_seal=str(seal), source_seal_sha256=runtime.digest_file(seal))
    runtime.save(lane / "installed-wheel.json", receipt)
    assert runtime.verify_installation(target, lane)["member_count"] == 2
    (target / "unrecorded.py").write_text("unexpected")
    with pytest.raises(ValueError, match="members changed"):
        runtime.verify_installation(target, lane)


def test_source_bound_admission_reads_actual_fixture_shapes_without_import(tmp_path):
    target = tmp_path / "site"
    paths = ("endpoint.py", "backtester.py", "core/types.py", "walkforward.py", "mode5/continuous.py",
             "mode5/continuous_retention.py", "viz/domain_renderer.py")
    for name in paths:
        path = target / "quantbt" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# source-only fixture\n")
    proof = runtime.fixture_bounds(runtime.ROOT, target)
    assert proof["bars"] == 768 and proof["proposals"] == 12 and proof["financial_invocations"] == 23
    assert proof["reserved_raw_bytes"] <= runtime.MAX_RETAINED
    assert proof["status"] == "HOLD_UNPROVEN_COMPLETE_OUTPUT_BOUND"
    assert proof["complete_output_upper_bound_proven"] is False
    assert all(runtime.digest_file(p) == h for p, h in proof["source_pins"].items())


def test_socket_audit_denies_network_without_opening_any_socket():
    with pytest.raises(RuntimeError, match="network"):
        runtime.no_socket("socket.__new__", ())
    runtime.no_socket("open", ())


def test_cli_child_uses_fresh_bootstrap_and_inherited_owner_not_search_path_json(tmp_path, monkeypatch):
    output = tmp_path / "output"
    output.mkdir()
    (output / "apf-cli-proof.json").write_text('{"result":{"fixed":true}}')
    monkeypatch.setenv("QUANTBT_RUNTIME_SCRATCH", str(tmp_path))
    observed = []

    def fake_run(command, **kwargs):
        observed.append((command, kwargs))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(runtime.subprocess, "run", fake_run)
    result = runtime.cli_child(tmp_path / "site", runtime.ROOT, output, ["--root", "fixture"], 123)
    command, options = observed[0]
    assert command[1:3] == ["-I", "-B"]
    assert "--search-paths" not in command
    assert options["pass_fds"] == (123,) and options["cwd"] == str(tmp_path)
    assert result == dict(result=dict(fixed=True))


def test_worker_sources_have_no_eager_production_imports():
    tree = ast.parse(Path(runtime.__file__).read_bytes())
    for node in tree.body:
        if isinstance(node, ast.Import):
            assert all(n.name.split(".")[0] not in {"quantbt", "_quantbt_native", "optuna"} for n in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.module.split(".")[0] not in {"quantbt", "_quantbt_native", "optuna"}


def test_create_only_save_never_overwrites_previous_evidence(tmp_path):
    path = tmp_path / "receipt.json"
    runtime.save(path, dict(original=True))
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        runtime.save(path, dict(replacement=True))
    assert path.read_bytes() == before


def test_runtime_process_audit_allows_only_exact_installed_cli_command(tmp_path):
    target, output = tmp_path / "site", tmp_path / "output"
    audit = runtime.runtime_audit("installed", target, output)
    argv = [runtime.sys.executable, "-I", "-B", str(Path(runtime.__file__).resolve()),
            "--action", "apf-cli", "--target", str(target), "--output", str(output),
            "--checkout", str(runtime.ROOT)]
    audit("subprocess.Popen", (argv[0], argv, str(tmp_path), {}))
    with pytest.raises(PermissionError, match="only the exact"):
        audit("subprocess.Popen", ("sh", ["sh", "-c", "unexpected"], str(tmp_path), {}))
    with pytest.raises(PermissionError, match="only the exact"):
        runtime.runtime_audit("apf-cli", target, output)("subprocess.Popen", (argv[0], argv, str(tmp_path), {}))
    with pytest.raises(RuntimeError, match="process"):
        audit("os.system", ("unexpected",))


def mock_main_boundaries(monkeypatch, lane):
    monkeypatch.setenv("QUANTBT_RUNTIME_LANE", str(lane))
    monkeypatch.setattr(runtime, "inherited_owner", lambda checkout: 123)
    monkeypatch.setattr(runtime, "verify_entry", lambda *args: {})
    monkeypatch.setattr(runtime, "verify_installation", lambda *args: dict(kind="wheel"))
    monkeypatch.setattr(runtime, "bootstrap_only", lambda target, checkout: Path(target))
    monkeypatch.setattr(runtime, "verify_module_origins", lambda *args: None)
    monkeypatch.setattr(runtime, "forbid_finance", contextlib.nullcontext)
    monkeypatch.setattr(runtime.sys, "addaudithook", lambda audit: None)


def test_identity_writes_common_result_only_after_transport_and_final_checks(tmp_path, monkeypatch):
    output = tmp_path / "output"
    output.mkdir()
    mock_main_boundaries(monkeypatch, tmp_path)
    sequence = []
    probe = SimpleNamespace(installation_identity=lambda *args: dict(origin="exact-target"))

    def preflight(path):
        assert path == output and not (output / "result.json").exists()
        sequence.append("zero-account-transport")
        return dict(status="TRANSPORT_VALIDATED_NO_ACCOUNT")

    tools = dict(installed16_probe=probe, runtime_pexec=SimpleNamespace(preflight=preflight),
                 runtime_custody=runtime.load_tool(runtime.ROOT, "runtime_custody"))
    monkeypatch.setattr(runtime, "load_tool", lambda root, name: tools[name])
    assert runtime.main(["--action", "identity", "--target", str(tmp_path / "site"),
                         "--output", str(output)]) == 0
    result = json.loads((output / "result.json").read_bytes())
    assert sequence == ["zero-account-transport"]
    assert result["action"] == "identity" and result["status"].startswith("PASS")
    assert result["financial_invocations"] == result["proposals"] == result["figure_count"] == result["export_files"] == 0


def test_pexec_uses_uncreated_nested_directory_and_outer_common_result(tmp_path, monkeypatch):
    output = tmp_path / "output"
    output.mkdir()
    mock_main_boundaries(monkeypatch, tmp_path)
    probe = SimpleNamespace(installation_identity=lambda *args: dict(origin="exact-target"))

    def run(path):
        assert path == output / "pexec" and not path.exists()
        path.mkdir()
        runtime.save(path / "result.json", dict(status="PASS", native_calls=1))
        return dict(status="PASS", native_calls=1)

    tools = dict(installed16_probe=probe, runtime_pexec=SimpleNamespace(run=run),
                 runtime_custody=runtime.load_tool(runtime.ROOT, "runtime_custody"))
    monkeypatch.setattr(runtime, "load_tool", lambda root, name: tools[name])
    assert runtime.main(["--action", "pexec", "--target", str(tmp_path / "site"),
                         "--output", str(output)]) == 0
    result = json.loads((output / "result.json").read_bytes())
    assert result["action"] == "pexec" and result["financial_invocations"] == 1
    assert result["proposals"] == result["figure_count"] == result["export_files"] == 0


def test_prebootstrap_failure_is_saved_and_propagated_without_pass_result(tmp_path, monkeypatch):
    output = tmp_path / "output"
    output.mkdir()
    mock_main_boundaries(monkeypatch, tmp_path)

    def reject(*args):
        raise ValueError("sealed source changed")

    monkeypatch.setattr(runtime, "verify_entry", reject)
    with pytest.raises(ValueError, match="sealed source changed"):
        runtime.main(["--action", "installed", "--target", str(tmp_path / "site"), "--output", str(output)])
    failure = json.loads((output / "failure.json").read_bytes())
    assert failure["status"] == "FAIL_RETAINED_NO_RETRY"
    assert failure["financial_invocations"] == failure["proposals"] == 0
    assert failure["reserved_proposal_slots_both_targets"] == 24
    assert not (output / "result.json").exists()
