"""Source-only N04 protocol/isolation checks; no library, accounts, or figures."""
import ast
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import marshal
from pathlib import Path
import stat
import struct
import sys
from types import ModuleType, SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tools/q121_runtime/night167_worker.py"


def pure(*names, **namespace):
    tree = ast.parse(SOURCE.read_text(), filename=str(SOURCE))
    nodes = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))
             and node.name in names]
    assert {node.name for node in nodes} == set(names)
    env = {"Path": Path, "hashlib": hashlib, "json": json, "stat": stat,
           "MAX_FRAME_BYTES": 2 * 1024**2, **namespace}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<night167-pure>", "exec"), env)
    return SimpleNamespace(**{name: env[name] for name in names})


def constants():
    tree = ast.parse(SOURCE.read_text())
    return {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in {"ARMS", "WORKLOADS", "SCHEMA"}}


def test_roster_is_exact17_without_aliases_or_placeholders():
    values = constants()
    assert values["ARMS"] == ("B0", "B1", "B2")
    assert values["SCHEMA"] == "quantbt.night167.worker.v1"
    roster_tree = ast.parse((SOURCE.parent / "public15_cases.py").read_text())
    roster = next(node.value for node in roster_tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == "ROSTER" for target in node.targets))
    explicit = {ast.literal_eval(key) for key in roster.keys if key is not None}
    expected = explicit - {"diagnostics_mode5", "apf", "new_finance_sparse"}
    expected.update(f"wfo_mode{i}" for i in range(1, 6))
    assert len(values["WORKLOADS"]) == 17
    assert set(values["WORKLOADS"]) == expected


def test_every_workload_requires_worker_helpers_and_its_input_source_pins():
    funcs = pure("required_pins", ROOT=ROOT, WORKLOADS=constants()["WORKLOADS"])
    common = {str(SOURCE), str(SOURCE.parent / "public15_worker.py"),
              str(SOURCE.parent / "public15_cases.py")}
    for workload in constants()["WORKLOADS"]:
        required = funcs.required_pins(workload)
        assert len(required) == 4
        assert common < required
        assert all(Path(path).is_absolute() for path in required)


@pytest.mark.parametrize("payload", ["{}", "[]", "null", '"sample"',
    '{"op":"unknown"}', '{"op":"sample","extra":1}',
    '{"op":"close","op":"sample"}', '{"op":NaN}', '{"op":Infinity}',
    '{"op":[]}', '{"op":null}'])
def test_protocol_rejects_noncommands(payload):
    funcs = pure("unique_object", "reject_constant", "parse_json", "request_op")
    with pytest.raises((ValueError, TypeError)):
        funcs.request_op(payload)


def test_protocol_has_only_sample_and_close():
    funcs = pure("unique_object", "reject_constant", "parse_json", "request_op")
    assert funcs.request_op('{"op":"sample"}\n') == "sample"
    assert funcs.request_op('{"op":"close"}\n') == "close"


def test_frames_are_strict_finite_json_and_below_2mib():
    funcs = pure("dumps", "encode_frame")
    overhead = len(funcs.encode_frame({"x": ""}).encode())
    limit = 2 * 1024**2
    assert len(funcs.encode_frame({"x": "a" * (limit - overhead - 1)}).encode()) == limit - 1
    with pytest.raises(ValueError, match="below 2MiB"):
        funcs.encode_frame({"x": "a" * (limit - overhead)})
    with pytest.raises(ValueError):
        funcs.encode_frame({"x": float("nan")})
    frame = funcs.encode_frame({"x": "\n\u2603"})
    assert frame.count("\n") == 1
    assert json.loads(frame) == {"x": "\n\u2603"}


def test_oversized_failures_preserve_complete_stderr_and_emit_bounded_identity():
    output, errors = io.StringIO(), io.StringIO()
    funcs = pure("dumps", "encode_frame", "emit", "emit_failure",
                 SCHEMA=constants()["SCHEMA"],
                 sys=SimpleNamespace(stdout=output, stderr=errors))
    packet = {"arm": "B1", "workload": "generic_callback", "stage": "result_evidence",
              "sample_index": 1, "complete_evidence": "x" * (2 * 1024**2)}
    funcs.emit_failure(packet)
    assert json.loads(errors.getvalue()) == packet
    row = json.loads(output.getvalue())
    raw = json.dumps(packet, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    assert row["stderr_packet_sha256"] == hashlib.sha256(raw).hexdigest()
    assert row["stderr_packet_bytes"] == len(raw)
    assert row["status"] == "ERROR"
    assert len(output.getvalue().encode()) < 2 * 1024**2


def test_canonical_paths_reject_relative_aliases_and_wrong_kinds(tmp_path):
    funcs = pure("canonical_path")
    member = tmp_path / "member"
    member.write_bytes(b"source only")
    alias = tmp_path / "alias"
    alias.symlink_to(member)
    assert funcs.canonical_path(str(member)) == member
    for path in ("member", str(alias), str(tmp_path) + "/./member",
                 str(tmp_path) + "//member", str(tmp_path) + "/member/", str(tmp_path)):
        with pytest.raises(ValueError):
            funcs.canonical_path(path)
    with pytest.raises(ValueError):
        funcs.canonical_path(str(member), directory=True)


def test_pin_maps_require_absolute_paths_and_exact_lowercase_hashes(tmp_path):
    funcs = pure("canonical_path", "pin_map")
    member = tmp_path / "source.py"
    member.write_bytes(b"not executed")
    expected = hashlib.sha256(member.read_bytes()).hexdigest()
    assert funcs.pin_map({str(member): expected}) == {str(member): expected}
    for value in ({}, [], {"relative": expected}, {str(member): "A" * 64},
                  {str(member): "a" * 63}, {str(member): 0}):
        with pytest.raises(ValueError):
            funcs.pin_map(value)


def test_checkout_scrub_removes_empty_checkout_and_symlink_aliases(tmp_path):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(checkout, target_is_directory=True)
    sibling = tmp_path / "checkout-sibling"
    funcs = pure("clean_sys_path")
    paths = ["", str(checkout), str(checkout / "src"), str(alias / "src"), str(sibling)]
    assert funcs.clean_sys_path(paths, checkout) == [str(sibling)]
    assert paths[0] == ""


def test_checkout_scrub_admits_only_requested_original_interpreter_site_roots(tmp_path):
    checkout = tmp_path / "checkout"
    purelib = checkout / ".venv/lib/python3/site-packages"
    platlib = checkout / ".venv/lib64/python3/site-packages"
    for root in (purelib, platlib):
        root.mkdir(parents=True)
    arbitrary = checkout / "arbitrary"
    configured = {"purelib": str(purelib), "platlib": str(platlib), "scripts": str(arbitrary)}
    funcs = pure("interpreter_dependency_roots", "clean_sys_path",
                 sysconfig=SimpleNamespace(get_paths=lambda: configured))
    removed = ["", str(checkout), str(checkout / "src"), str(checkout / "fixtures"),
               str(arbitrary), str(purelib / "nested"), str(platlib / "nested")]
    for path in removed[1:]:
        Path(path).mkdir(exist_ok=True)
    paths = [*removed, str(purelib), str(platlib), "/stdlib"]
    requested = [*removed[1:], str(purelib), str(platlib)]
    assert funcs.clean_sys_path(paths, checkout) == ["/stdlib"]
    assert funcs.interpreter_dependency_roots(paths) == [str(purelib), str(platlib)]
    assert funcs.clean_sys_path(paths, checkout, requested) == [str(purelib), str(platlib), "/stdlib"]
    assert funcs.clean_sys_path(paths, checkout, [str(purelib)]) == [str(purelib), "/stdlib"]
    original_without_platlib = [path for path in paths if path != str(platlib)]
    assert funcs.clean_sys_path(original_without_platlib, checkout, requested) == [str(purelib), "/stdlib"]
    assert paths == [*removed, str(purelib), str(platlib), "/stdlib"]


@pytest.mark.parametrize("kind", ["alias", "ancestor_alias", "dot", "missing"])
def test_dependency_roots_reject_noncanonical_and_missing_configured_roots(tmp_path, kind):
    checkout = tmp_path / "checkout"
    site = checkout / ".venv/lib/site-packages"
    site.mkdir(parents=True)
    alias = checkout / "alias"
    alias.symlink_to(site if kind == "alias" else site.parent, target_is_directory=True)
    configured_root = {
        "alias": str(alias), "ancestor_alias": str(alias / "site-packages"),
        "dot": str(site.parent) + "/./site-packages", "missing": str(site / "missing"),
    }[kind]
    funcs = pure("interpreter_dependency_roots", "clean_sys_path",
                 sysconfig=SimpleNamespace(get_paths=lambda: {
                     "purelib": configured_root, "platlib": configured_root}))
    paths = [configured_root, "/stdlib"]
    assert funcs.interpreter_dependency_roots(paths) == []
    assert funcs.clean_sys_path(paths, checkout, [configured_root]) == ["/stdlib"]


def test_dependency_root_requests_do_not_admit_symlink_aliases(tmp_path):
    checkout = tmp_path / "checkout"
    site = checkout / ".venv/lib/site-packages"
    site.mkdir(parents=True)
    alias = tmp_path / "site-alias"
    alias.symlink_to(site, target_is_directory=True)
    funcs = pure("interpreter_dependency_roots", "clean_sys_path",
                 sysconfig=SimpleNamespace(get_paths=lambda: {
                     "purelib": str(site), "platlib": str(site)}))
    assert funcs.interpreter_dependency_roots([str(site), str(alias)]) == [str(site)]
    assert funcs.clean_sys_path([str(alias)], checkout, [str(site)]) == []
    assert funcs.clean_sys_path([str(site)], checkout, [str(alias)]) == []


@pytest.mark.parametrize("isolated,modules", [(False, {}), (True, {"quantbt": object()}),
    (True, {"quantbt.core": object()}), (True, {"_quantbt_native.core": object()}),
    (True, {"public15_worker": object()}), (True, {"public15_cases": object()})])
def test_isolation_guard_rejects_preimports_without_importing_them(isolated, modules):
    funcs = pure("isolation_guard", sys=SimpleNamespace(
        flags=SimpleNamespace(isolated=isolated), modules=modules))
    with pytest.raises(RuntimeError):
        funcs.isolation_guard()


def test_isolation_guard_accepts_empty_isolated_process():
    pure("isolation_guard", sys=SimpleNamespace(
        flags=SimpleNamespace(isolated=True), modules={})).isolation_guard()


def entry_fixture(tmp_path):
    files = {}
    selected = {"core_version": "core-exact", "native_version": "native-exact"}
    for field, package in (("core_root", "quantbt"), ("native_root", "_quantbt_native")):
        root = tmp_path / field
        (root / package).mkdir(parents=True)
        member = root / package / "__init__.py"
        member.write_bytes(b"raise AssertionError('must never import')\n")
        files[str(member)] = hashlib.sha256(member.read_bytes()).hexdigest()
        selected[field] = str(root)
    selected["files"] = files
    harness = tmp_path / "harness.py"
    harness.write_bytes(b"source pin")
    entry = {"arms": {"B1": selected},
             "pins": {str(harness): hashlib.sha256(harness.read_bytes()).hexdigest()}}
    path = tmp_path / "entry.json"
    path.write_text(json.dumps(entry))
    path.chmod(0o444)
    funcs = pure("dumps", "sha256", "canonical_path", "pin_map", "package_members",
                 "unique_object", "reject_constant", "parse_json", "load_entry", "verify_entry",
                 ARMS=constants()["ARMS"], WORKLOADS=constants()["WORKLOADS"],
                 required_pins=lambda workload: {str(harness)})
    return funcs, path, entry, harness


def test_entry_rechecks_all_files_and_harness_at_close(tmp_path):
    funcs, path, entry, harness = entry_fixture(tmp_path)
    session = funcs.load_entry(str(path), "B1", "generic_callback")
    funcs.verify_entry(session)
    harness.write_bytes(b"changed source pin")
    with pytest.raises(ValueError, match="pinned member changed"):
        funcs.verify_entry(session)


@pytest.mark.parametrize("field", ["core_root", "native_root"])
def test_core_and_native_hash_changes_fail_before_import_and_at_close(tmp_path, field):
    funcs, path, entry, _ = entry_fixture(tmp_path)
    session = funcs.load_entry(str(path), "B1", "generic_callback")
    package = "quantbt" if field == "core_root" else "_quantbt_native"
    member = Path(entry["arms"]["B1"][field]) / package / "__init__.py"
    member.write_bytes(b"different immutable artifact, same version")
    with pytest.raises(ValueError, match="pinned member changed"):
        funcs.verify_entry(session)
    with pytest.raises(ValueError, match="pinned member changed"):
        funcs.load_entry(str(path), "B1", "generic_callback")


def test_unselected_arm_files_are_also_hashed(tmp_path):
    funcs, path, entry, _ = entry_fixture(tmp_path)
    artifact = tmp_path / "unselected-wheel.whl"
    artifact.write_bytes(b"sealed wheel")
    other = dict(entry["arms"]["B1"])
    other["files"] = {**other["files"], str(artifact): hashlib.sha256(artifact.read_bytes()).hexdigest()}
    entry["arms"]["B0"] = other
    path.chmod(0o644)
    path.write_text(json.dumps(entry))
    path.chmod(0o444)
    session = funcs.load_entry(str(path), "B1", "generic_callback")
    artifact.write_bytes(b"mutated unselected wheel")
    with pytest.raises(ValueError, match="pinned member changed"):
        funcs.verify_entry(session)


@pytest.mark.parametrize("member", ["unlisted.py", "unlisted.nbc", "unlisted.nbi",
                                    "__pycache__-other/unlisted.nbc",
                                    "__pycache__-other/unlisted.nbi"])
def test_entry_rejects_unlisted_members_before_any_import(tmp_path, member):
    funcs, path, entry, _ = entry_fixture(tmp_path)
    extra = Path(entry["arms"]["B1"]["core_root"]) / "quantbt" / member
    extra.parent.mkdir(exist_ok=True)
    extra.write_bytes(b"must not execute")
    with pytest.raises(ValueError, match="unlisted"):
        funcs.load_entry(str(path), "B1", "generic_callback")


@pytest.mark.parametrize("unlisted", ["unlisted.py", "unlisted.so", "unlisted.unknown"])
def test_entry_ignores_cache_artifacts_but_rejects_unknown_members(tmp_path, unlisted):
    funcs, path, entry, _ = entry_fixture(tmp_path)
    package = Path(entry["arms"]["B1"]["core_root"]) / "quantbt"
    cache = package / "__pycache__"
    cache.mkdir()
    for member in (cache / "__init__.poison.pyc", cache / "old.pyo", package / "legacy.pyc",
                   cache / "kernel.nbc", cache / "kernel.nbi"):
        member.write_bytes(b"untrusted cache")
    session = funcs.load_entry(str(path), "B1", "generic_callback")
    funcs.verify_entry(session)
    (cache / unlisted).write_bytes(b"must not execute")
    with pytest.raises(ValueError, match="unlisted"):
        funcs.verify_entry(session)
    with pytest.raises(ValueError, match="unlisted"):
        funcs.load_entry(str(path), "B1", "generic_callback")


@pytest.mark.parametrize("member", ["alias.pyc", "alias.pyo", "__pycache__",
                                    "__pycache__/alias.pyc", "__pycache__/alias.nbc",
                                    "__pycache__/alias.nbi"])
def test_entry_rejects_symlinks_even_in_ignored_cache_paths(tmp_path, member):
    funcs, path, entry, harness = entry_fixture(tmp_path)
    alias = Path(entry["arms"]["B1"]["core_root"]) / "quantbt" / member
    alias.parent.mkdir(exist_ok=True)
    alias.symlink_to(harness)
    with pytest.raises(ValueError, match="symlink"):
        funcs.load_entry(str(path), "B1", "generic_callback")


def test_entry_rejects_symlink_members_and_writable_manifest(tmp_path):
    funcs, path, entry, harness = entry_fixture(tmp_path)
    path.chmod(0o644)
    with pytest.raises(ValueError, match="read-only"):
        funcs.load_entry(str(path), "B1", "generic_callback")
    path.chmod(0o444)
    alias = Path(entry["arms"]["B1"]["core_root"]) / "quantbt" / "alias.py"
    alias.symlink_to(harness)
    with pytest.raises(ValueError, match="symlink"):
        funcs.load_entry(str(path), "B1", "generic_callback")


def test_entry_changes_and_missing_selected_arm_are_fatal(tmp_path):
    funcs, path, entry, _ = entry_fixture(tmp_path)
    with pytest.raises(ValueError, match="selected arm"):
        funcs.load_entry(str(path), "B0", "generic_callback")
    session = funcs.load_entry(str(path), "B1", "generic_callback")
    path.chmod(0o644)
    path.write_text(json.dumps(entry) + "\n")
    path.chmod(0o444)
    with pytest.raises(ValueError, match="entry changed"):
        funcs.verify_entry(session)


@pytest.mark.parametrize("package,field", [("quantbt", "core_root"), ("_quantbt_native", "native_root")])
@pytest.mark.parametrize("kind", ["foreign", "namespace", "unpinned", "missing"])
def test_import_resolution_rejects_fallback_before_import(tmp_path, kind, package, field):
    selected_root = tmp_path / "selected"
    foreign_root = tmp_path / "foreign"
    for root in (selected_root, foreign_root):
        (root / package).mkdir(parents=True)
        (root / package / "__init__.py").write_bytes(b"must never import")
    origin = selected_root / package / "__init__.py"
    spec = SimpleNamespace(origin=str(origin), submodule_search_locations=[str(origin.parent)])
    if kind == "foreign":
        spec.origin = str(foreign_root / package / "__init__.py")
        spec.submodule_search_locations = [str(foreign_root / package)]
    elif kind == "namespace":
        spec.origin = None
    elif kind == "missing":
        spec = None
    funcs = pure("canonical_path", "require_selected_spec", importlib=SimpleNamespace(
        util=SimpleNamespace(find_spec=lambda name: spec)))
    selected = {field: str(selected_root), "files": {str(origin): "a" * 64}}
    if kind == "unpinned":
        selected["files"] = {}
    with pytest.raises(RuntimeError):
        funcs.require_selected_spec(package, selected, field)


def pinned_fixture(tmp_path, monkeypatch):
    selected = {"files": {}}
    for package, field in (("quantbt", "core_root"), ("_quantbt_native", "native_root")):
        root = tmp_path / field
        directory = root / package
        directory.mkdir(parents=True)
        source = directory / "__init__.py"
        source.write_bytes(b'VALUE = "source"\n')
        selected[field] = str(root)
        selected["files"][str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
    monkeypatch.setattr(sys, "path", [selected["native_root"], selected["core_root"]])
    funcs = pure("sha256", "canonical_path", "PinnedSourceLoader", "PinnedExtensionLoader",
                 "PinnedPackageFinder", importlib=importlib)
    return funcs, selected


@pytest.mark.parametrize("package,field", [("quantbt", "core_root"), ("_quantbt_native", "native_root")])
@pytest.mark.parametrize("relative", ["__init__.py", "child.py", "nested/__init__.py"])
def test_pinned_sources_never_read_valid_poisoned_bytecode(tmp_path, monkeypatch, package, field, relative):
    funcs, selected = pinned_fixture(tmp_path, monkeypatch)
    directory = Path(selected[field]) / package
    source = directory / relative
    source.parent.mkdir(exist_ok=True)
    source.write_bytes(b'VALUE = "source"\n')
    selected["files"][str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
    cache = Path(importlib.util.cache_from_source(str(source)))
    cache.parent.mkdir(exist_ok=True)
    metadata = source.stat()
    cache.write_bytes(importlib.util.MAGIC_NUMBER + struct.pack(
        "<III", 0, int(metadata.st_mtime), metadata.st_size) + marshal.dumps(
            compile('VALUE = "poison"\n', str(source), "exec")))
    # Confirm this is an accepted cache, not merely malformed ignored input.
    ordinary = {}
    exec(importlib.machinery.SourceFileLoader("synthetic", str(source)).get_code("synthetic"), ordinary)
    assert ordinary["VALUE"] == "poison"
    fullname = package if relative == "__init__.py" else (
        package + "." + relative.split("/")[0].removesuffix(".py"))
    finder = funcs.PinnedPackageFinder(selected)
    spec = finder.find_spec(fullname, None if fullname == package else [str(directory)])
    assert isinstance(spec.loader, funcs.PinnedSourceLoader)

    def reject_cache_read(*args, **kwargs):
        raise AssertionError("SourceFileLoader cache access")

    monkeypatch.setattr(spec.loader, "get_data", reject_cache_read)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.VALUE == "source"
    assert module.__file__ == str(source)
    assert spec.origin == str(source)
    assert finder.find_spec("unrelated_synthetic") is None


def test_pinned_source_digest_is_checked_on_execution_not_only_discovery(tmp_path, monkeypatch):
    funcs, selected = pinned_fixture(tmp_path, monkeypatch)
    spec = funcs.PinnedPackageFinder(selected).find_spec("quantbt")
    Path(spec.origin).write_bytes(b'VALUE = "changed"\n')
    module = importlib.util.module_from_spec(spec)
    with pytest.raises(ValueError, match="pinned member changed"):
        spec.loader.exec_module(module)
    assert not hasattr(module, "VALUE")


@pytest.mark.parametrize("package,field", [("quantbt", "core_root"), ("_quantbt_native", "native_root")])
@pytest.mark.parametrize("kind", ["foreign", "unpinned", "sourceless", "namespace", "missing", "foreign_path"])
def test_pinned_finder_rejects_foreign_and_unpinned_resolution(tmp_path, monkeypatch, package, field, kind):
    funcs, selected = pinned_fixture(tmp_path, monkeypatch)
    directory = Path(selected[field]) / package
    source = directory / "child.py"
    source.write_bytes(b"raise AssertionError('must never execute')\n")
    selected["files"][str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
    path = [str(directory)]
    if kind == "foreign":
        source = tmp_path / "foreign" / package / "__init__.py"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"raise AssertionError('foreign source')\n")
        selected["files"][str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
        monkeypatch.setattr(sys, "path", [str(source.parent.parent), *sys.path])
    elif kind == "unpinned":
        del selected["files"][str(source)]
    elif kind == "sourceless":
        source.unlink()
        bytecode = source.with_suffix(".pyc")
        bytecode.write_bytes(b"never read this sourceless cache")
        selected["files"][str(bytecode)] = hashlib.sha256(bytecode.read_bytes()).hexdigest()
    elif kind in {"namespace", "missing"}:
        source.unlink()
        if kind == "namespace":
            source.with_suffix("").mkdir()
            parent = ModuleType(package)
            parent.__path__ = [str(directory)]
            monkeypatch.setitem(sys.modules, package, parent)
    elif kind == "foreign_path":
        path.append(str(tmp_path / "foreign"))
    finder = funcs.PinnedPackageFinder(selected)
    with pytest.raises(RuntimeError, match="foreign|unpinned|sourceless|not importable"):
        finder.find_spec(package if kind == "foreign" else package + ".child",
                         None if kind == "foreign" else path)


def test_pinned_native_extension_is_exact_and_checked_before_each_load_stage(tmp_path, monkeypatch):
    funcs, selected = pinned_fixture(tmp_path, monkeypatch)
    binary = Path(selected["native_root"]) / "_quantbt_native" / (
        "engine" + importlib.machinery.EXTENSION_SUFFIXES[0])
    binary.write_bytes(b"synthetic binary; never dynamically loaded")
    selected["files"][str(binary)] = hashlib.sha256(binary.read_bytes()).hexdigest()
    spec = funcs.PinnedPackageFinder(selected).find_spec("_quantbt_native.engine", [str(binary.parent)])
    assert isinstance(spec.loader, funcs.PinnedExtensionLoader)
    assert spec.origin == str(binary)
    calls = []
    base = importlib.machinery.ExtensionFileLoader
    monkeypatch.setattr(base, "create_module", lambda self, spec: calls.append(("create", self.path)))
    monkeypatch.setattr(base, "exec_module", lambda self, module: calls.append(("exec", self.path)))
    module = SimpleNamespace()
    assert spec.loader.create_module(spec) is None
    spec.loader.exec_module(module)
    assert calls == [("create", str(binary)), ("exec", str(binary))]
    binary.write_bytes(b"changed after resolution")
    for load in (lambda: spec.loader.create_module(spec), lambda: spec.loader.exec_module(module)):
        with pytest.raises(ValueError, match="pinned member changed"):
            load()
    assert len(calls) == 2


@pytest.mark.parametrize("kind", ["unpinned", "foreign"])
def test_pinned_finder_rejects_native_extension_fallback(tmp_path, monkeypatch, kind):
    funcs, selected = pinned_fixture(tmp_path, monkeypatch)
    directory = Path(selected["native_root"]) / "_quantbt_native"
    if kind == "foreign":
        directory = tmp_path / "foreign" / "_quantbt_native"
        directory.mkdir(parents=True)
    binary = directory / ("engine" + importlib.machinery.EXTENSION_SUFFIXES[0])
    binary.write_bytes(b"must never be loaded")
    if kind == "foreign":
        selected["files"][str(binary)] = hashlib.sha256(binary.read_bytes()).hexdigest()
    finder = funcs.PinnedPackageFinder(selected)
    with pytest.raises(RuntimeError, match="foreign/unpinned"):
        finder.find_spec("_quantbt_native.engine", [str(directory)])


@pytest.mark.parametrize("recover_dependencies", [False, True])
def test_isolate_keeps_existing_identity_and_persistent_finder(tmp_path, monkeypatch, recover_dependencies):
    loaders, selected = pinned_fixture(tmp_path, monkeypatch)
    selected.update(core_version="core-exact", native_version="native-exact")
    binary = Path(selected["native_root"]) / "_quantbt_native" / (
        "engine" + importlib.machinery.EXTENSION_SUFFIXES[0])
    binary.write_bytes(b"identity-only synthetic binary")
    selected["files"][str(binary)] = hashlib.sha256(binary.read_bytes()).hexdigest()
    modules = {
        package: SimpleNamespace(__file__=str(Path(selected[field]) / package / "__init__.py"),
                                 __version__=selected[version])
        for package, field, version in (("quantbt", "core_root", "core_version"),
                                        ("_quantbt_native", "native_root", "native_version"))
    }
    modules["_quantbt_native.engine"] = SimpleNamespace(__file__=str(binary))
    checkout = tmp_path / "checkout"
    site = checkout / ".venv/lib/python3/site-packages"
    site.mkdir(parents=True)
    dependency_source = site / "night167_dependency_probe.py"
    dependency_source.write_bytes(b"raise AssertionError('discovery only; never executed')\n")
    dependencies = [str(site)] if recover_dependencies else []
    isolated_paths = [selected["native_root"], selected["core_root"], *dependencies, "/stdlib"]
    fake_sys = SimpleNamespace(path=["", str(checkout), str(checkout / "src"),
                                   str(checkout / "fixtures"), *dependencies, "/stdlib"],
                               meta_path=[], executable="/python-isolated",
                               flags=SimpleNamespace(isolated=True), modules=modules)
    checked, imports = [], []
    evidence = SimpleNamespace(assert_origins=lambda core, native: checked.append((core, native)))
    cases = SimpleNamespace(ROSTER=constants()["WORKLOADS"])

    def import_synthetic(name):
        assert isinstance(fake_sys.meta_path[0], loaders.PinnedPackageFinder)
        assert fake_sys.dont_write_bytecode is True
        assert fake_sys.path == isolated_paths
        dependency_spec = importlib.machinery.PathFinder.find_spec(
            "night167_dependency_probe", fake_sys.path)
        assert (dependency_spec is not None) == recover_dependencies
        if dependency_spec is not None:
            assert dependency_spec.origin == str(dependency_source)
        imports.append(name)
        return modules[name]

    def require_synthetic(name, record, field):
        assert fake_sys.meta_path[0].files == record["files"]

    funcs = pure("dumps", "sha256", "identity_hash", "canonical_path",
                 "interpreter_dependency_roots", "clean_sys_path",
                 "assert_selected", "isolate", sys=fake_sys,
                 sysconfig=SimpleNamespace(get_paths=lambda: {"purelib": str(site), "platlib": str(site)}),
                 ROOT=checkout, WORKLOADS=constants()["WORKLOADS"],
                 THREAD_ENV=("OMP_NUM_THREADS",), os=SimpleNamespace(environ={"OMP_NUM_THREADS": "1"}),
                 PinnedPackageFinder=loaders.PinnedPackageFinder,
                 isolation_guard=lambda: None, verify_entry=lambda session: None,
                 require_selected_spec=require_synthetic,
                 load_harness=lambda name: evidence if name == "public15_worker" else cases,
                 importlib=SimpleNamespace(import_module=import_synthetic,
                                           machinery=importlib.machinery))
    session = {"arm": "B1", "entry_path": str(tmp_path / "entry.json"), "entry_sha256": "e" * 64,
               "entry": {"arms": {"B1": selected}, "pins": {"harness": "f" * 64}}}
    observed_evidence, observed_cases, identity = funcs.isolate(session)
    assert observed_evidence is evidence and observed_cases is cases
    assert imports == ["quantbt", "_quantbt_native"]
    assert checked == [(Path(selected["core_root"]) / "quantbt",
                        Path(selected["native_root"]) / "_quantbt_native")]
    assert identity == {
        "arm": "B1", "python": "/python-isolated", "python_isolated": True,
        "entry_path": session["entry_path"], "entry_sha256": "e" * 64,
        "artifact_sha256": funcs.identity_hash(selected),
        "pins_sha256": funcs.identity_hash(session["entry"]["pins"]),
        "core_import": modules["quantbt"].__file__,
        "native_import": modules["_quantbt_native"].__file__,
        "core_root": str(Path(selected["core_root"]) / "quantbt"),
        "native_root": str(Path(selected["native_root"]) / "_quantbt_native"),
        "core_version": "core-exact", "native_version": "native-exact",
        "native_modules": {name: module.__file__ for name, module in modules.items()
                           if name.startswith("_quantbt_native")},
        "native_binary_sha256": {"_quantbt_native.engine": selected["files"][str(binary)]},
        "isolated_sys_path": isolated_paths,
        "dependency_roots": dependencies,
        "numeric_threads": {"OMP_NUM_THREADS": "1"},
    }


def test_loaded_modules_without_attested_files_are_rejected(tmp_path):
    member = tmp_path / "quantbt" / "__init__.py"
    member.parent.mkdir()
    member.write_bytes(b"never executed")
    session = {"arm": "B1", "entry": {"arms": {"B1": {
        "core_root": str(tmp_path), "native_root": str(tmp_path), "files": {}}}}}
    checked = []
    evidence = SimpleNamespace(assert_origins=lambda core, native: checked.append((core, native)))
    for module in (SimpleNamespace(__file__=str(member)), SimpleNamespace()):
        funcs = pure("canonical_path", "assert_selected",
                     sys=SimpleNamespace(modules={"quantbt": module}))
        with pytest.raises(RuntimeError, match="unpinned|unattested"):
            funcs.assert_selected(session, evidence)
    assert len(checked) == 2


def test_worker_reuses_helpers_without_old_isolate_or_source_verifier():
    tree = ast.parse(SOURCE.read_text())
    top_imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
    assert not any("quantbt" in ast.unparse(node) or "public15" in ast.unparse(node)
                   for node in top_imports)
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    attrs = {node.func.attr for node in calls if isinstance(node.func, ast.Attribute)
             and isinstance(node.func.value, ast.Name) and node.func.value.id == "evidence"}
    assert {"result_evidence", "canonical", "assert_origins", "observed_pools"} <= attrs
    assert "isolate" not in attrs
    assert "public15_source" not in SOURCE.read_text()
    isolate = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "isolate")
    code = ast.unparse(isolate)
    assert code.index("isolation_guard()") < code.index("import_module('quantbt')")
    assert code.index("verify_entry(session)") < code.index("import_module('quantbt')")
    assert code.index("clean_sys_path") < code.index("sys.path[:0]")
    assert code.index("sys.meta_path.insert") < code.index("require_selected_spec('quantbt'")


def test_timer_wraps_only_case_call_with_original_warm_fixture_lifetime():
    tree = ast.parse(SOURCE.read_text())
    run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run")
    timed = [node for node in ast.walk(run) if isinstance(node, ast.Try) and node.finalbody
             and any(isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute)
                     and isinstance(child.func.value, ast.Name) and child.func.value.id == "case"
                     and child.func.attr == "call" for child in ast.walk(node))]
    assert len(timed) == 1
    assert len(timed[0].body) == 1
    assert ast.unparse(timed[0].body[0]) == "result = case.call()"
    assert "perf_counter_ns() - started" in ast.unparse(timed[0].finalbody[0])
    assert "case = None" not in ast.unparse(run)
    assert sum(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='prepare_case'
               for n in ast.walk(run))==1
