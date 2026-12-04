"""Synthetic metadata/path custody; no retained market or checkpoint read."""
import hashlib
import json
from copy import deepcopy
import builtins
import io
import os
from pathlib import Path

import pytest

from tools.q121_runtime import checkpoint165_metadata as metadata


@pytest.mark.parametrize("name", [
    metadata.JOURNAL + "blobs/" + "a" * 64 + ".blob",
    ".maturin/q121-16-5/attempt-001/one-day-source-01/normalized/bootstrap-0.json",
    metadata.JOURNAL + "../event-0000.json", "/outside.json", "outside.json",
])
def test_metadata_reader_rejects_payload_and_unregistered_paths_before_open(tmp_path, monkeypatch, name):
    calls = []
    monkeypatch.setattr(metadata, "read_file", lambda *args: calls.append(args))
    with pytest.raises(ValueError, match="ALLOWLIST"):
        metadata._read(tmp_path, name, "0" * 64, {})
    assert calls == []


@pytest.mark.parametrize("corrupt", [False, True])
def test_metadata_hash_checked_before_accepting_plain_json(tmp_path, corrupt):
    name = metadata.DATA
    path = tmp_path / name; path.parent.mkdir(parents=True)
    raw = json.dumps({"test": "synthetic"}).encode()
    path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    pins = {}
    if corrupt:
        with pytest.raises(ValueError, match="METADATA_HASH"):
            metadata._read(tmp_path, name, "0" * 64, pins)
        assert not pins
    else:
        assert metadata._read(tmp_path, name, sha, pins) == {"test": "synthetic"}
        assert pins == {name: sha}


@pytest.mark.parametrize("mode", ["valid", "size", "symlink", "directory"])
def test_payload_binding_uses_only_stat_and_rejects_aliases(tmp_path, monkeypatch, mode):
    target = tmp_path / "synthetic.blob"
    if mode == "directory": target.mkdir()
    elif mode == "symlink":
        (tmp_path / "other").write_bytes(b"x")
        target.symlink_to(tmp_path / "other")
    else: target.write_bytes(b"x")
    monkeypatch.setattr(metadata, "read_file", lambda *args: pytest.fail("payload opened"))
    if mode == "valid":
        snapshot = metadata._stat(tmp_path, "synthetic.blob", 1)
        assert snapshot == [1, target.stat().st_mtime_ns, target.stat().st_ino,
                            target.stat().st_dev, target.stat().st_mode]
    else:
        with pytest.raises(ValueError, match="PAYLOAD_STAT"):
            metadata._stat(tmp_path, "synthetic.blob", 2 if mode == "size" else 1)


@pytest.fixture
def historical_metadata(tmp_path, monkeypatch):
    from tools.q121_runtime.campaign164_store import json_bytes
    from tools.q121_runtime.limited165.checkpoint_inventory import BLOB_ROOT, BOOT_ROOT
    header = dict(format="q121165-preparation-progress-v1", historical_decompression_upper_debit=1_798_934_685,
                  max_read_intents=2, per_read_expansion_cap=16_777_216, normalized_expansion_cap=33_554_432)
    files, windows, refs, payloads = {metadata.JOURNAL + "progress.json": header}, [], [], []
    head, cumulative = metadata.digest(header), header["historical_decompression_upper_debit"]
    for index in range(2):
        wid, start = "W" + str(index), 1000 + index * 1000
        boot = dict(path=BOOT_ROOT + f"/bootstrap-{index}.json", bytes=1, sha256="a" * 64)
        window = dict(window_id=wid, start_ms=start, end_exclusive_ms=start+1000,
            book_rows=3, first_in_window_source_row=1,
            book=dict(path="synthetic-book", bytes=1, sha256="b" * 64), bootstrap_state=boot,
            lineage_descriptor=dict(member="synthetic.data", prefix_rows=0, cutoff_ms=start,
                                    saved_state_sha256=boot["sha256"]))
        identity = dict(window=window, window_sha256=metadata.digest(window),
                        source_sha256="b" * 64, builder_sha256="c" * 64)
        ref = dict(encoding="gzip", encoded_bytes=1, encoded_sha256=str(index+1)*64,
                   raw_bytes=1024+index, raw_sha256="d" * 64)
        refs.append(ref); windows.append(window)
        for state in ("STARTED", "SEALED"):
            sequence = 2*index + int(state == "SEALED")
            if state == "STARTED":
                data = dict(reserved_bytes=16_777_216,
                            cumulative_decompression_upper_debit=cumulative+16_777_216)
            else:
                cumulative += 4_005_078
                data = dict(rows_ref=ref, expanded_bytes=4_005_078, row_count=3, crc_validated=True,
                            count_validated=True, cumulative_decompression_upper_debit=cumulative)
            event = dict(sequence=sequence, previous_sha256=head, identity=identity,
                phase="normalized-read", state=state, time_ns=100+sequence,
                elapsed_ns=0 if state == "STARTED" else 1, data=data)
            event["sha256"] = metadata.digest(event); head = event["sha256"]
            files[metadata.JOURNAL + f"event-{sequence:04d}.json"] = event
        # These deliberately are NOT valid gzip/bootstrap JSON: preparation must not open them.
        for name in (BLOB_ROOT + "/" + ref["encoded_sha256"] + ".blob", boot["path"]):
            path = tmp_path / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b"x")
            payloads.append(path)
    def write(name, value):
        raw = json_bytes(value)
        path = tmp_path / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()
    delta_pins = {name: write(name, value) for name, value in files.items()}
    old = dict(schema=metadata.NORMALIZED_SCHEMA, status="NORMALIZED_READ_PASS_SOURCE_REQUESTS_HELD",
        progress=dict(cumulative_decompression_upper_debit=1_806_944_841, journal_head_sha256=head), delta_pins=delta_pins)
    monkeypatch.setattr(metadata, "DATA_SHA", write(metadata.DATA, dict(windows=windows)))
    def seal_old():
        monkeypatch.setattr(metadata, "NORMALIZED_SHA", write(metadata.NORMALIZED, old))
    seal_old()
    return dict(root=tmp_path, old=old, files=files, write=write, seal_old=seal_old, refs=refs, payloads=payloads)


def test_historical_delta_pins_prepare_entire_pair_without_payload_open(historical_metadata, monkeypatch):
    fixture = historical_metadata
    calls, original = [], metadata.read_file
    def guarded(root, name, limit):
        relative = str((root/name).relative_to(fixture["root"]))
        assert relative in {metadata.DATA, metadata.NORMALIZED, *fixture["files"]}
        calls.append(relative)
        return original(root, name, limit)
    monkeypatch.setattr(metadata, "read_file", guarded)
    payloads = {p.resolve() for p in fixture["payloads"]}
    def check(file, dir_fd=None):
        if type(file) is int:
            return
        path = Path(os.fsdecode(file))
        if not path.is_absolute():
            parent = Path.cwd() if dir_fd is None else Path(os.readlink(f"/proc/self/fd/{dir_fd}"))
            path = parent / path
        assert path.resolve() not in payloads, "preflight opened synthetic payload"
    def wrap_open(original_open):
        def checked(file, *args, **kwargs):
            check(file, kwargs.get("dir_fd"))
            return original_open(file, *args, **kwargs)
        return checked
    for owner in (builtins, io, os):
        monkeypatch.setattr(owner, "open", wrap_open(owner.open))
    result = metadata.prepare(fixture["root"])
    assert len(calls) == len(set(calls)) == 7
    assert result["admission"]["future_read"]["exact_checkpoint_expanded_bytes"] == 2049
    assert not result["admission"]["decode_authorized"] and not result["admission"]["actual_source_certified"]
    assert result["checkpoint_payload_opens"] == result["bootstrap_payload_opens"] == 0
    assert len(result["payload_stat_identities"]) == 4
    assert result["admission_sha256"] == metadata.digest(result["admission"])


@pytest.mark.parametrize("damage,error", [
    ("schema", "NORMALIZED_SCHEMA"), ("missing", "NORMALIZED_DELTA_PINS"),
    ("renamed", "NORMALIZED_DELTA_PINS"), ("bad-digest", "NORMALIZED_DELTA_PINS"),
    ("file-hash", "METADATA_HASH"), ("chain", "JOURNAL_CHAIN"),
])
def test_historical_mapping_schema_hash_and_chain_rejections(historical_metadata, damage, error):
    fixture = historical_metadata; old = fixture["old"]
    if damage == "schema": old["schema"] = "v2-unregistered"
    elif damage == "missing": del old["delta_pins"]
    elif damage == "renamed": old["evidence_pins"] = old.pop("delta_pins")
    elif damage == "bad-digest": old["delta_pins"][metadata.JOURNAL+"progress.json"] = "not-a-hash"
    else:
        name = metadata.JOURNAL + "event-0001.json"
        damaged = deepcopy(fixture["files"][name]); damaged["previous_sha256"] = "f"*64
        damaged["sha256"] = metadata.digest({k:v for k,v in damaged.items() if k != "sha256"})
        sha = fixture["write"](name, damaged)
        if damage == "chain": old["delta_pins"][name] = sha
    fixture["seal_old"]()
    with pytest.raises(ValueError, match="CHECKPOINT_"+error):
        metadata.prepare(fixture["root"])


def test_historical_pin_map_is_detached(historical_metadata):
    old = historical_metadata["old"]
    result = metadata.normalized_pins(old)
    result.clear()
    assert len(old["delta_pins"]) == 5
