"""PURE harness checks; execution belongs to the guarded owner after freeze."""
import ast
from dataclasses import FrozenInstanceError, astuple, dataclass, fields
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from types import ModuleType, SimpleNamespace

import pytest


RUNTIME = Path(__file__).resolve().parents[2] / "tools/q121_runtime"
ENV = "Q121_RISK_PRICE_QUALIFICATION"
OLD, NEW = "risk-price-v1", "carry-price-fee-v1"


def _tree(name):
    return ast.parse((RUNTIME / name).read_text(), filename=str(RUNTIME / name))


def _execute(nodes, namespace):
    module = ModuleType(__name__)
    vars(module).update(namespace)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pure-harness>", "exec"),
         vars(module))
    return module


def _functions(name, names, namespace):
    nodes = [node for node in _tree(name).body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in nodes} == set(names)
    return _execute(nodes, namespace)


def _context(environ=None):
    tree = _tree("riskprice164/context.py")
    imports = [node for node in ast.walk(tree)
               if isinstance(node, (ast.Import, ast.ImportFrom))]
    assert {ast.unparse(node) for node in imports} == {
        "from dataclasses import dataclass", "import os"}
    return _execute([node for node in tree.body if node not in imports],
                    {"dataclass": dataclass,
                     "os": SimpleNamespace(environ={} if environ is None else environ)})


def _paths(context):
    nodes = [node for node in _tree("riskprice164/__init__.py").body
             if isinstance(node, ast.Assign)]
    return _execute(nodes, {"q": SimpleNamespace(ROOT=Path("/pure-qualification")),
                            "CONTEXT": context})


def _child_env(context, inherited, candidate):
    main = next(node for node in _tree("riskprice164/run.py").body
                if isinstance(node, ast.FunctionDef) and node.name == "main")
    body = next(node.body for node in main.body if isinstance(node, ast.With))
    assignments = {node.targets[0].id: index for index, node in enumerate(body)
                   if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    nodes = body[assignments["env"]:assignments["start"]]
    paths = _paths(context.CONTEXT)
    namespace = {name: getattr(paths, name) for name in ("ROOT", "ROOTS", "TARGET", "PYTHON")}
    namespace.update(os=SimpleNamespace(environ=inherited, pathsep=os.pathsep),
                     args=SimpleNamespace(candidate=candidate),
                     candidate={"files": {"fixture.so": "a" * 64}},
                     CONTEXT=context.CONTEXT, child_context=context.child_context)
    launch = body[assignments["execution"]].value
    assert isinstance(launch, ast.Call) and launch.func.id == "run_child"
    assert isinstance(launch.args[1], ast.Name) and launch.args[1].id == "env"
    return _execute(nodes, namespace).env, paths


def _storage():
    # Compile only filesystem helpers, never import runtime owners or entrypoints.
    q = _functions("qualify.py", {"digest", "retained_bytes"},
                   {"hashlib": hashlib, "os": os, "Path": Path})

    def forbidden_host_probe(_paths):
        raise AssertionError("storage.host_owners must be patched before reconcile")

    return _functions("riskprice164/storage.py", {"inventory", "reconcile"},
                      {"json": json, "os": os, "re": re, "stat": stat,
                       "q": q, "host_owners": forbidden_host_probe})


def _pin(root, name, raw=None, mode=0o444):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw if raw is not None else b'{"rust/source.rs":"' + b"a" * 64 + b'"}\n')
    path.chmod(mode)
    return path


def _snapshot(root):
    result = {}
    for path in root.rglob("*"):
        if path.is_file():
            info = path.stat()
            result[str(path.relative_to(root))] = (
                path.read_bytes(), stat.S_IMODE(info.st_mode), info.st_dev,
                info.st_ino, info.st_mtime_ns, info.st_nlink)
    return result


def test_registry_has_exact_generation_values():
    context = _context()
    assert context.ENV == ENV
    for key, lane, prefix, admission in (
        (OLD, "risk-price-native", "risk-price", "U04_RISK_PRICE_NATIVE_ADMISSION.md"),
        (NEW, "carry-price-fee-native", "carry-price-fee", "U04_CARRY_PRICE_FEE_NATIVE_ADMISSION.md"),
    ):
        assert astuple(context.resolve(key)) == (key, lane, prefix, admission)


def test_registry_rejects_empty_unknown_and_arbitrary_paths():
    context = _context()
    for value in ("", "unknown", "carry-price-fee-v2", "carry-price-fee-native",
                  "../carry-price-fee-v1", "/tmp/carry-price-fee-v1",
                  NEW + "/../risk-price-v1", OLD + "/", " " + OLD):
        with pytest.raises(ValueError):
            context.resolve(value)
        with pytest.raises(ValueError):
            _context({ENV: value})


def test_generation_is_frozen_and_child_mapping_is_not_shared():
    inherited = {ENV: NEW}
    context = _context(inherited)
    selected = context.CONTEXT
    assert tuple(field.name for field in fields(selected)) == ("key", "lane", "prefix", "admission")
    for key in (OLD, NEW):
        value = context.resolve(key)
        for field in fields(value):
            with pytest.raises(FrozenInstanceError):
                setattr(value, field.name, "changed")
        assert value == context.resolve(key) and hash(value) == hash(context.resolve(key))
    inherited[ENV] = OLD
    assert context.CONTEXT is selected and selected.key == NEW
    child = context.child_context(selected)
    assert child == {ENV: NEW}
    child[ENV] = OLD
    assert context.child_context(selected) == {ENV: NEW}


def test_scrub_reinserts_selected_generation_for_plain_and_candidate_children():
    for key in (OLD, NEW):
        context = _context({ENV: key})
        for candidate in (False, True):
            inherited = {ENV: NEW if key == OLD else OLD, "Q121_FOREIGN": "poison",
                         "QUANTBT_FOREIGN": "poison", "PYTHONPATH": "/untrusted",
                         "PYTHONHOME": "/untrusted", "PYTEST_ADDOPTS": "--poison",
                         "PYTEST_PLUGINS": "untrusted", "PATH": "/fixture/bin"}
            original = inherited.copy()
            env, paths = _child_env(context, inherited, candidate)
            expected = {ENV: key}
            if candidate:
                expected.update({name: str(paths.TARGET) for name in (
                    "Q121_RISK_PRICE_NATIVE_ROOT", "Q121_DUST_NATIVE_ROOT",
                    "Q121_OBSERVATION_V2_NATIVE_ROOT")})
            assert {k: v for k, v in env.items() if k.startswith("Q121_")} == expected
            assert "QUANTBT_FOREIGN" not in env and "/untrusted" not in env["PYTHONPATH"]
            assert not {"PYTHONHOME", "PYTEST_ADDOPTS", "PYTEST_PLUGINS"} & env.keys()
            assert env["PATH"] == "/fixture/bin" and inherited == original


def test_successor_paths_are_exact_and_disjoint_from_held_generation():
    context = _context()
    old, new = (_paths(context.resolve(key)) for key in (OLD, NEW))
    assert old.PARENT == new.PARENT
    for paths, prefix in ((old, "risk-price"), (new, "carry-price-fee")):
        assert paths.LANE == paths.PARENT / (prefix + "-native")
        assert paths.WHEELS == paths.PARENT / ("native-wheel-" + prefix)
        assert paths.CANDIDATE == paths.PARENT / ("native-candidate-" + prefix + ".json")
        assert paths.ROOTS == tuple(paths.PARENT / "scratch" / (prefix + "-" + name)
                                   for name in ("cargo", "import", "pytest"))
        assert paths.TARGET == paths.ROOTS[1]
    assert {old.LANE, old.WHEELS, old.CANDIDATE, *old.ROOTS}.isdisjoint(
        {new.LANE, new.WHEELS, new.CANDIDATE, *new.ROOTS})
    assert new.ADMISSION == new.ROOT / "docs/upgrades/q121-16-4/U04_CARRY_PRICE_FEE_NATIVE_ADMISSION.md"


def test_default_is_backwards_compatible_with_explicit_old_context():
    context = _context()
    assert context.resolve() == context.resolve(None) == context.resolve(OLD) == context.CONTEXT
    default = _paths(context.CONTEXT)
    explicit = _paths(_context({ENV: OLD}).CONTEXT)
    assert default.PARENT == default.ROOT / ".maturin/q121-16-4/attempt-001"
    assert default.ADMISSION == default.ROOT / "docs/upgrades/q121-16-4/U04_RISK_PRICE_NATIVE_ADMISSION.md"
    for name in ("LANE", "WHEELS", "CANDIDATE", "ADMISSION", "ROOTS", "TARGET"):
        assert getattr(default, name) == getattr(explicit, name)
    assert context.child_context(context.CONTEXT) == {ENV: OLD}


def test_storage_dedup_preserves_paths_bytes_modes_and_sibling_cas_aliases(tmp_path, monkeypatch):
    storage = _storage()
    first = _pin(tmp_path, "a/commands/one/source-pins.json")
    second = _pin(tmp_path, "b/commands/two/rust-pins.json")
    aliases = []
    for lane, source in (("a", first), ("b", second)):
        alias = tmp_path / lane / "pin-sets" / (hashlib.sha256(source.read_bytes()).hexdigest() + ".json")
        alias.parent.mkdir(parents=True)
        os.link(source, alias)
        aliases.append(alias)
    groups = storage.inventory(tmp_path)
    assert len(groups) == 1 and len(groups[0]) == 2
    assert {frozenset(inode) for inode in groups[0]} == {
        frozenset((first, aliases[0])), frozenset((second, aliases[1]))}
    before = _snapshot(tmp_path)
    checked = []

    def idle(paths):
        checked.extend(paths)
        return 7, []

    monkeypatch.setattr(storage, "host_owners", idle)
    result = storage.reconcile(tmp_path)
    after = _snapshot(tmp_path)
    assert set(checked) == {first, second, *aliases}
    assert {name: value[:2] for name, value in before.items()} == {
        name: value[:2] for name, value in after.items()}
    assert len({value[2:4] for value in after.values()}) == 1
    assert result["protected_pins"] == {
        name: hashlib.sha256(value[0]).hexdigest() for name, value in before.items()}
    assert set(result["relinked_paths"]) == {
        str(path.relative_to(tmp_path)) for inode in groups[0][1:] for path in inode}
    assert result["host_pids_checked"] == 7 and result["hash_mismatches"] == []


def test_storage_does_not_dedup_different_modes_or_bytes(tmp_path, monkeypatch):
    storage = _storage()
    first = _pin(tmp_path, "a/source-pins.json")
    _pin(tmp_path, "b/source-pins.json", mode=0o644)
    _pin(tmp_path, "c/rust-pins.json", first.read_bytes().replace(b"a" * 64, b"b" * 64))
    _pin(tmp_path, "d/source-pins.json", first.read_bytes().rstrip(b"\n"))
    before = _snapshot(tmp_path)
    assert len({value[2:4] for value in before.values()}) == 4
    assert storage.inventory(tmp_path) == []
    monkeypatch.setattr(storage, "host_owners", lambda paths: (0, []))
    assert storage.reconcile(tmp_path)["relinked_paths"] == []
    assert _snapshot(tmp_path) == before


def test_storage_ignores_non_pin_json_and_scratch(tmp_path, monkeypatch):
    storage = _storage()
    first = _pin(tmp_path, "held/source-pins.json")
    _pin(tmp_path, "other/receipt.json", b"not even JSON\n")
    _pin(tmp_path, "other/candidate.json", first.read_bytes())
    _pin(tmp_path, "other/standalone-cas.json", first.read_bytes())
    _pin(tmp_path, "scratch/work/source-pins.json", first.read_bytes())
    (tmp_path / "symlink.json").symlink_to(first)
    before = _snapshot(tmp_path)
    assert storage.inventory(tmp_path) == []
    monkeypatch.setattr(storage, "host_owners", lambda paths: (0, []))
    result = storage.reconcile(tmp_path)
    assert result["protected_pins"] == {} and result["relinked_paths"] == []
    assert _snapshot(tmp_path) == before


def test_storage_busy_host_raises_before_any_mutation(tmp_path, monkeypatch):
    storage = _storage()
    first = _pin(tmp_path, "a/source-pins.json")
    second = _pin(tmp_path, "b/source-pins.json")
    before = _snapshot(tmp_path)
    checked = []

    def busy(paths):
        checked.extend(paths)
        return 1, [4242]

    monkeypatch.setattr(storage, "host_owners", busy)
    with pytest.raises(ValueError, match="active host owners"):
        storage.reconcile(tmp_path)
    assert set(checked) == {first, second}
    assert _snapshot(tmp_path) == before
    assert not list(tmp_path.rglob("*.carry-price-fee-relink"))
