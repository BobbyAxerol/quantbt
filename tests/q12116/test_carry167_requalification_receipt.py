"""Current receipt gates on authored evidence only; no account or builders."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_requalification_receipt as receipt


def receipt_tree(root, *, historical_seal_sha256="b" * 64, historical_result_sha256="c" * 64):
    folder = root / ".maturin/authored-current-preparation"
    folder.mkdir(parents=True)
    pins, producers = {}, {}
    source = {"src/authored.py": "a" * 64}
    def write(name, value, *, raw=False):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = value if raw else store.json_bytes(value)
        path.write_bytes(data)
        key = str(path.relative_to(root))
        pins[key] = store.digest(data)
        return key
    counts = dict(preparations=114, unique_request_objects=86, is_equal_pairs=28,
        new_preparations=0, financial_invocations=0, optimizer_proposals=0, raw_request_decodes=0)
    seal = write("seal.json", dict(preparation_source_pins=source, all_writers_done=True))
    cold = write("cold-result.json", dict(status="PASS_CURRENT_COMPLETE_PREPARATION_COLD_PROOF",
        current_source_pins=source, **counts))
    for name in ("pure", "architecture", "cold"):
        log = write(f"commands/{name}/command.log", b"authored no-account qualification\n", raw=True)
        key = write(f"commands/{name}/receipt.json", dict(status="PASS", source_unchanged=True,
            wall_seconds=1., python_financial_calls=0, log_sha256=pins[log]))
        producers[name] = key
        write(f"commands/{name}/custody.json", dict(status="PASS", controller_receipt_sha256=pins[key], wall_seconds=2.))
    value = dict(schema=receipt.SCHEMA, status=receipt.STATUS, current_source_pins=source,
        historical_seal_sha256=historical_seal_sha256, historical_result_sha256=historical_result_sha256,
        original_lineage=dict(preparation_02=17, preparation_03=93, current=4),
        dependency_status=receipt.SOURCE_STATUS,
        decode_authority="AUTHENTICATED_PRIOR_COMPLETE_DECODE_WITH_IDENTICAL_ENCODED_BYTES",
        producer_seal=seal, cold_result=cold, producer_commands=producers, evidence_pins=pins, **counts)
    path = folder / "commands/publish/requalification.json"
    path.parent.mkdir(parents=True)
    data = store.json_bytes(value)
    path.write_bytes(data)
    tree = NS(root=root, path=path, value=value, source=source, write=write,
        base=folder, reference=dict(path=str(path.relative_to(root)), sha256=store.digest(data)))
    publish(tree)
    return tree


def publish(tree):
    raw = store.json_bytes(tree.value)
    tree.path.write_bytes(raw)
    tree.reference["sha256"] = store.digest(raw)
    row = store.json_bytes(dict(status="PASS", source_unchanged=True, python_financial_calls=0))
    tree.path.with_name("receipt.json").write_bytes(row)
    tree.reference["publisher_receipt_sha256"] = store.digest(row)
    custody = store.json_bytes(dict(status="PASS", controller_receipt_sha256=store.digest(row),
        evidence_pins={tree.reference["path"]:tree.reference["sha256"]}))
    tree.path.with_name("custody.json").write_bytes(custody)
    tree.reference["publisher_custody_sha256"] = store.digest(custody)


def validate(tree, **changes):
    options = dict(current_source_pins=tree.source,
        historical_seal_sha256=tree.value["historical_seal_sha256"],
        historical_result_sha256=tree.value["historical_result_sha256"])
    options.update(changes)
    return receipt.validate_current_preparation(tree.root, tree.reference, **options)


def test_complete_current_receipt_is_cold_detached_and_preserves_every_file(tmp_path):
    tree = receipt_tree(tmp_path)
    before = {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    value = validate(tree)
    assert value == tree.value and value is not tree.value
    value["current_source_pins"].clear()
    assert tree.source
    assert before == {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}


@pytest.mark.parametrize("field,value", [("schema", "v0"), ("status", "PASS"),
    ("preparations", 113), ("unique_request_objects", 114), ("is_equal_pairs", 27),
    ("new_preparations", 1), ("financial_invocations", False), ("optimizer_proposals", 1),
    ("raw_request_decodes", 1), ("decode_authority", "FRESH_RAW_ROUNDTRIP"),
    ("dependency_status", "UNKNOWN"), ("original_lineage", {"preparation_02": 17, "preparation_03": 94, "current": 3})])
def test_partial_fabricated_or_wrong_semantics_cannot_be_promoted(tmp_path, field, value):
    tree = receipt_tree(tmp_path)
    tree.value[field] = value
    publish(tree)
    with pytest.raises(ValueError): validate(tree)


@pytest.mark.parametrize("change", ["current", "historical_seal", "historical_result"])
def test_current_source_and_historical_anchors_are_independent(tmp_path, change):
    tree = receipt_tree(tmp_path)
    options = {"current": dict(current_source_pins={"src/other.py": "a" * 64}),
        "historical_seal": dict(historical_seal_sha256="d" * 64),
        "historical_result": dict(historical_result_sha256="d" * 64)}
    with pytest.raises(ValueError): validate(tree, **options[change])


@pytest.mark.parametrize("field", ["status", "source_unchanged", "python_financial_calls", "wall_seconds"])
def test_even_resealed_producer_receipt_must_be_nonfinancial_and_successful(tmp_path, field):
    tree = receipt_tree(tmp_path)
    key = tree.value["producer_commands"]["cold"]
    row = store.json_object((tmp_path / key).read_bytes())
    row[field] = {"status": "FAIL_RETAINED", "source_unchanged": False,
        "python_financial_calls": 1, "wall_seconds": float("inf")}[field]
    if field == "wall_seconds":
        row[field] = -1.
    tree.write(str(Path(key).relative_to(tree.base.relative_to(tmp_path))), row)
    publish(tree)
    with pytest.raises(ValueError): validate(tree)


@pytest.mark.parametrize("kind", ["custody_fail", "custody_link", "cold_counts", "producer_source", "log_pin", "payload"])
def test_post_command_or_original_evidence_gaps_block_receipt(tmp_path, kind):
    tree = receipt_tree(tmp_path)
    if kind.startswith("custody"):
        key = tree.value["producer_commands"]["cold"]
        path = Path(key).with_name("custody.json")
        row = store.json_object((tmp_path / path).read_bytes())
        row["status" if kind == "custody_fail" else "controller_receipt_sha256"] = (
            "FAIL_RETAINED" if kind == "custody_fail" else "d" * 64)
        tree.write(str(path.relative_to(tree.base.relative_to(tmp_path))), row)
    elif kind in {"cold_counts", "producer_source"}:
        key = tree.value["cold_result" if kind == "cold_counts" else "producer_seal"]
        row = store.json_object((tmp_path / key).read_bytes())
        row["preparations" if kind == "cold_counts" else "preparation_source_pins"] = (
            113 if kind == "cold_counts" else {"src/stale.py": "d" * 64})
        tree.write(str(Path(key).relative_to(tree.base.relative_to(tmp_path))), row)
    elif kind == "log_pin":
        key = str(Path(tree.value["producer_commands"]["cold"]).with_name("command.log"))
        del tree.value["evidence_pins"][key]
    else:
        (tmp_path / tree.value["producer_seal"]).write_bytes(b"changed producer evidence")
    publish(tree)
    with pytest.raises(ValueError): validate(tree)


@pytest.mark.parametrize("path", ["../outside.json", "/tmp/outside.json", "a/../b", "./a", " a"])
def test_foreign_noncanonical_receipt_paths_reject_before_read(tmp_path, path):
    with pytest.raises(ValueError):
        receipt.validate_current_preparation(tmp_path, dict(path=path, sha256="a" * 64,
            publisher_receipt_sha256="b" * 64, publisher_custody_sha256="c" * 64),
            current_source_pins={"x": "a" * 64}, historical_seal_sha256="b" * 64,
            historical_result_sha256="c" * 64)


def test_runtime_grant_no_longer_uses_live_historical_preparation_verifier(tmp_path, monkeypatch):
    from .test_carry167_full_lane import grant_tree, put_grant
    from tools.q121_runtime import carry167_full_lane as lane
    context, grant = grant_tree(tmp_path, monkeypatch)
    def forbidden(_): raise AssertionError("historical preparation cannot authorize current runtime")
    monkeypatch.setattr(lane, "verify", forbidden)
    put_grant(context, grant)
    assert lane.runtime_grant(context, now=1) == grant
