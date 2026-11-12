"""Synthetic temporary manifests only; no runtime/native/account imports."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from tools.q121_runtime.compact165_manifest import SCHEMA, TABLES, expand, pack


REFERENCE = ".maturin/q121-16-5/attempt-001/previous/entry.json"


@pytest.fixture
def manifest(tmp_path):
    root = tmp_path / "repo"
    path = root / REFERENCE
    path.parent.mkdir(parents=True)
    original = dict(schema="synthetic.full.v1", pins={"src/a.py": "a" * 64},
                    historical_stat_identities={"old/file": [3, 7, 11, 13]},
                    tests=["synthetic.py"], payload={"nested": [False, None, 1.0]})
    raw = json.dumps(original, sort_keys=True).encode()
    path.write_bytes(raw)
    return root, path, original, raw


def test_roundtrip_is_authenticated_lossless_and_nonmutating(manifest):
    root, path, original, raw = manifest
    before = deepcopy(original)
    compact = pack(original, root, Path(REFERENCE))
    assert compact["manifest_reference"] == dict(
        schema=SCHEMA, relativepath=REFERENCE, sha256=hashlib.sha256(raw).hexdigest())
    assert compact["manifest_delta"] == {name: {} for name in TABLES}
    assert expand(json.loads(json.dumps(compact)), root) == original
    assert original == before and path.read_bytes() == raw
    result = expand(compact, root)
    result["pins"]["src/a.py"] = "changed"
    result["payload"]["nested"].append("changed")
    assert compact == pack(before, root, REFERENCE)
    assert original == before and path.read_bytes() == raw


def test_changed_new_table_keys_and_all_other_fields_roundtrip(manifest):
    root, path, original, raw = manifest
    entry = deepcopy(original)
    entry["pins"]["src/a.py"] = "b" * 64
    entry["pins"]["../literal table key"] = "c" * 64
    entry["historical_stat_identities"]["old/file"] = [3, 8, 11, 13]
    entry["historical_stat_identities"]["/literal/key"] = {"new": [True, None, 1.0]}
    entry["pins"].update({"manifest_reference": "literal", "": "empty key"})
    del entry["schema"]
    entry["payload"] = {"pins": "not a table", "manifest_reference": [1, 2]}
    entry["manifest_delta"] = {"ordinary entry field": True}
    entry["otherentryfields"] = "also an ordinary entry field"
    entry["new"] = [False, None, {"x": "y"}]
    snapshot = deepcopy(entry)
    compact = pack(entry, root, REFERENCE)
    assert compact["manifest_delta"] == {name: entry[name] for name in TABLES}
    assert expand(json.loads(json.dumps(compact)), root) == entry
    compact["manifest_delta"]["historical_stat_identities"]["old/file"].append(99)
    compact["otherentryfields"]["new"].append("changed")
    assert entry == snapshot and path.read_bytes() == raw
    # Equal-in-Python values still need distinct JSON/type representations.
    path.write_text(json.dumps(dict(pins={"number": 1, "nested": [True], "zero": 0.0},
                                   historical_stat_identities={})))
    numeric = dict(pins={"number": 1.0, "nested": [1], "zero": -0.0},
                   historical_stat_identities={}, tests=("one", "two"))
    packed = pack(numeric, root, REFERENCE)
    assert set(packed["manifest_delta"]["pins"]) == {"number", "nested", "zero"}
    assert expand(packed, root) == numeric
    assert expand(json.loads(json.dumps(packed)), root) == json.loads(json.dumps(numeric))


def test_changed_original_missing_reference_and_wrong_root_fail(manifest, tmp_path):
    root, path, original, raw = manifest
    compact = pack(original, root, REFERENCE)
    path.write_bytes(raw + b"\n")
    with pytest.raises(ValueError, match="HASH_CHANGED"):
        expand(compact, root)
    path.unlink()
    with pytest.raises(ValueError, match="UNREADABLE"):
        expand(compact, root)
    with pytest.raises(ValueError, match="UNREADABLE"):
        pack(original, root, REFERENCE)
    with pytest.raises(ValueError, match="UNREADABLE"):
        expand(compact, tmp_path / "wrong-root")
    with pytest.raises(ValueError, match="ROOT_PATH"):
        expand(compact, Path("relative-root"))


def test_absolute_traversal_and_out_of_scope_reference_paths_fail(manifest):
    root, path, original, _ = manifest
    compact = pack(original, root, REFERENCE)
    for bad in (str(path), "../" + REFERENCE, "outside/entry.json", "",
                REFERENCE.replace("/previous/", "/../previous/"),
                REFERENCE.replace("/previous/", "/./previous/"),
                REFERENCE.replace("/previous/", "//previous/"),
                REFERENCE.replace("attempt-001/", "attempt-001-other/"),
                REFERENCE.replace("/", "\\"),
                ".maturin/q121-16-5/attempt-001", REFERENCE + "\x00"):
        with pytest.raises(ValueError, match="REFERENCE_PATH"):
            pack(original, root, bad)
        damaged = deepcopy(compact)
        damaged["manifest_reference"]["relativepath"] = bad
        with pytest.raises(ValueError, match="REFERENCE_PATH"):
            expand(damaged, root)


@pytest.mark.parametrize("kind", ("file", "parent", "root", "outside"))
def test_symlink_reference_components_and_root_fail(manifest, tmp_path, kind):
    root, path, original, raw = manifest
    compact = pack(original, root, REFERENCE)
    if kind in ("file", "outside"):
        target = (path.parent if kind == "file" else tmp_path) / "full.json"
        target.write_bytes(raw)
        path.unlink()
        path.symlink_to(target)
    elif kind == "parent":
        target = path.parent.with_name("real-previous")
        path.parent.rename(target)
        path.parent.symlink_to(target, target_is_directory=True)
    else:
        alias = root.with_name("root-alias")
        alias.symlink_to(root, target_is_directory=True)
        root = alias
    with pytest.raises(ValueError, match="UNREADABLE"):
        pack(original, root, REFERENCE)
    with pytest.raises(ValueError, match="UNREADABLE"):
        expand(compact, root)


@pytest.mark.parametrize("table", TABLES)
def test_removing_old_table_keys_fails_without_mutation(manifest, table):
    root, path, original, raw = manifest
    entry = deepcopy(original)
    entry[table].clear()
    before = deepcopy(entry)
    with pytest.raises(ValueError, match="REMOVED_TABLE_KEYS"):
        pack(entry, root, REFERENCE)
    assert entry == before and path.read_bytes() == raw


def test_malformed_unknown_compact_schema_and_tables_fail(manifest):
    root, _, original, _ = manifest
    compact = pack(original, root, REFERENCE)
    invalid = [None, [], original, {}, {**compact, "unknown": True}]
    for key in compact:
        invalid.append({name: value for name, value in compact.items() if name != key})
    for key, value in (
        ("manifest_reference", None), ("manifest_reference", {}),
        ("manifest_delta", None), ("manifest_delta", {}),
        ("manifest_delta", {"pins": {}, "historical_stat_identities": [],}),
        ("manifest_delta", {**compact["manifest_delta"], "unknown": {}}),
        ("otherentryfields", []), ("otherentryfields", {"pins": {}}),
        ("otherentryfields", {"historical_stat_identities": {}}),
        ("otherentryfields", {"manifest_reference": {}}),
        ("otherentryfields", {"bad": float("nan")}),
        ("otherentryfields", {1: "non-string key"}),
        ("manifest_delta", {"pins": {1: "bad"}, "historical_stat_identities": {}}),
    ):
        invalid.append({**compact, key: value})
    for key, value in (("schema", "unknown.v2"), ("relativepath", None),
                       ("relativepath", Path(REFERENCE)), ("sha256", "a" * 63),
                       ("sha256", "G" * 64), ("sha256", 0), ("unknown", True)):
        invalid.append({**compact, "manifest_reference": {**compact["manifest_reference"], key: value}})
    for key in compact["manifest_reference"]:
        invalid.append({**compact, "manifest_reference": {
            name: value for name, value in compact["manifest_reference"].items() if name != key}})
    for damaged in invalid:
        with pytest.raises(ValueError, match="MANIFEST_"):
            expand(damaged, root)


def test_full_reference_requires_valid_json_full_dictionary_tables(manifest):
    root, path, original, _ = manifest
    invalid = (None, [], {}, {"pins": {}}, {"historical_stat_identities": {}},
               {"pins": [], "historical_stat_identities": {}},
               {"pins": {}, "historical_stat_identities": None},
               {**original, "manifest_reference": {}},
               {**original, "payload": float("inf")})
    for bad in invalid:
        with pytest.raises(ValueError, match="MANIFEST_"):
            pack(bad, root, REFERENCE)
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError, match="MANIFEST_"):
            pack(original, root, REFERENCE)
        compact = dict(manifest_reference=dict(schema=SCHEMA, relativepath=REFERENCE,
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest()),
                       manifest_delta={name: {} for name in TABLES}, otherentryfields={})
        with pytest.raises(ValueError, match="MANIFEST_"):
            expand(compact, root)
    for raw in (b"not JSON", b"\xff", b'{"pins": {}, "pins": {}, "historical_stat_identities": {}}'):
        path.write_bytes(raw)
        with pytest.raises(ValueError, match="REFERENCE_JSON"):
            pack(original, root, REFERENCE)
    path.unlink()
    path.mkdir()
    with pytest.raises(ValueError, match="REGULAR_FILE"):
        pack(original, root, REFERENCE)
