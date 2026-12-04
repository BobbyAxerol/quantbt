"""Bytes-only synthetic checkpoints; no retained payload or native access."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import gzip
import hashlib
import json
from types import SimpleNamespace

import pytest

from tools.q121_runtime.campaign164_store import json_bytes
from tools.q121_runtime.limited165 import checkpoint_reader as reader
from tools.q121_runtime.limited165.checkpoint_inventory import BOOT_ROOT, CheckpointPlan, digest
from tools.q121_runtime.limited165.progress import FORMAT, identity
from tools.q121_runtime.limited165.source import Row
from tools.q121_runtime.limited165.units import MS


def pack(*, rows=None, missing=True, payload_patch=None, bootstrap_patch=None, raw_transform=None,
         window_id="W0", start_ms=0):
    rows = rows if rows is not None else (
        Row(1, 0, "snapshot", ((1, 9900, 4_000_000), (-1, 10000, 4_000_000)), "synthetic.data"),
        Row(2, 10*MS, "absolute", ((-1, 10000, 0),), "synthetic.data"),
        Row(3, 10*MS, "absolute", ((-1, 10000, 2_000_000),), "synthetic.data"),
        Row(4, 20*MS, "snapshot", ((1, 9900, 4_000_000), (-1, 10001, 1_000_000)), "synthetic.data"),
        Row(5, 30*MS, "absolute", ((-1, 10002, 0),), "synthetic.data"))
    rows = tuple(replace(row, at=row.at+start_ms*MS) for row in rows)
    prefix, tail = (0, None) if missing else (17, start_ms)
    boot = dict(kind="DERIVED_ARCHIVE_ROW_ORDER_ABSOLUTE_V1", cutoff_ms=start_ms, last_source_ms=tail,
        source_snapshot=None if missing else dict(member="synthetic.data", row=1, ts_ms=start_ms),
        rows_processed=prefix, source_sequence_certified=False, missing_bootstrap=missing,
        asks=[] if missing else [["100", "4", "0"]], bids=[] if missing else [["99", "4", "0"]])
    if bootstrap_patch: bootstrap_patch(boot)
    boot_raw = json_bytes(boot)
    window = dict(window_id=window_id, start_ms=start_ms, end_exclusive_ms=start_ms+1000, book_rows=len(rows),
        first_in_window_source_row=prefix+1, book=dict(path="synthetic", bytes=1, sha256="a"*64),
        bootstrap_state=dict(path=BOOT_ROOT+"/bootstrap-"+window_id[1]+".json", bytes=len(boot_raw), sha256=hashlib.sha256(boot_raw).hexdigest()),
        lineage_descriptor=dict(member="synthetic.data", prefix_rows=prefix, cutoff_ms=start_ms, tail_ms=tail,
                                saved_state_sha256=hashlib.sha256(boot_raw).hexdigest()))
    bound = identity(window, "b"*64)
    value = dict(format=FORMAT, identity_sha256=digest(bound), lineage=window["lineage_descriptor"],
                 rows=[[r.row+prefix, r.at, r.kind, r.levels, r.member] for r in rows])
    if payload_patch: payload_patch(value)
    raw = json_bytes(value)
    if raw_transform: raw = raw_transform(raw)
    encoded = gzip.compress(raw, mtime=0)
    ref = dict(encoding="gzip", encoded_bytes=len(encoded), encoded_sha256=hashlib.sha256(encoded).hexdigest(),
               raw_bytes=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest())
    plan = CheckpointPlan(json_bytes(bound).decode(), json_bytes(ref).decode(), "c"*64)
    return SimpleNamespace(plan=plan, raw=raw, encoded=encoded, boot_raw=boot_raw, value=value)


def rebind_encoded(item, encoded, **overrides):
    ref = json.loads(item.plan.reference_json)
    ref.update(encoded_bytes=len(encoded), encoded_sha256=hashlib.sha256(encoded).hexdigest(), **overrides)
    return replace(item.plan, reference_json=json_bytes(ref).decode())


def test_exact_historical_shape_decodes_without_filesystem(monkeypatch):
    import builtins
    import io
    import os
    item = pack()
    def forbidden(*args, **kwargs): raise AssertionError("bytes-only decoder opened filesystem")
    with monkeypatch.context() as guard:
        for owner in (builtins, io, os): guard.setattr(owner, "open", forbidden)
        decoded = reader.decode_checkpoint(item.encoded, item.plan)
        opening = reader.decode_bootstrap(item.boot_raw, item.plan)
    assert len(decoded.rows) == 5 and decoded.rows[1].at == decoded.rows[2].at
    assert opening.missing and opening.levels == ()
    with pytest.raises(FrozenInstanceError): decoded.rows[0].at = 1
    with pytest.raises(FrozenInstanceError): decoded.plan = item.plan
    with pytest.raises(TypeError): decoded.rows[0].levels[0][2] = 4


@pytest.mark.parametrize("damage,error", [
    ("encoded-hash", "ENCODED_SIZE_OR_HASH"), ("encoded-size", "ENCODED_SIZE_OR_HASH"),
    ("raw-hash", "RAW_SIZE_OR_HASH"), ("raw-short", "EXPANSION_BOUND"), ("raw-long", "EXPANDED_SIZE"),
    ("crc", "GZIP_CRC_OR_DEFLATE"), ("truncated", "GZIP_TRUNCATED"),
    ("trailing", "GZIP_TRAILING_MEMBER_OR_BYTES"), ("members", "GZIP_TRAILING_MEMBER_OR_BYTES"),
])
def test_gzip_identity_crc_eof_and_exact_lengths(damage, error):
    item = pack(); encoded, plan = item.encoded, item.plan
    if damage == "encoded-hash": encoded = encoded[:-1] + bytes([encoded[-1] ^ 1])
    elif damage == "encoded-size": encoded += b"x"
    elif damage == "raw-hash": plan = rebind_encoded(item, encoded, raw_sha256="f"*64)
    elif damage == "raw-short": plan = rebind_encoded(item, encoded, raw_bytes=len(item.raw)-1)
    elif damage == "raw-long": plan = rebind_encoded(item, encoded, raw_bytes=len(item.raw)+1)
    else:
        if damage == "crc": encoded = encoded[:-8] + bytes([encoded[-8] ^ 1]) + encoded[-7:]
        elif damage == "truncated": encoded = encoded[:-4]
        elif damage == "trailing": encoded += b"x"
        else: encoded += gzip.compress(b"second", mtime=0)
        plan = rebind_encoded(item, encoded)
    with pytest.raises(ValueError, match="CHECKPOINT_"+error): reader.decode_checkpoint(encoded, plan)


@pytest.mark.parametrize("length", [1, 65535, 65536, 65537, 16*1024**2-1])
def test_exact_expansion_boundary_including_footer(length):
    raw = b"x"*length
    assert reader._expand(gzip.compress(raw, mtime=0), length) == raw


@pytest.mark.parametrize("cap", [0, -1, True, 16*1024**2, 16*1024**2+1])
def test_invalid_expansion_caps(cap):
    with pytest.raises(ValueError, match="EXPANSION_BOUND"): reader._expand(b"", cap)


def test_decompress_output_is_bounded_before_crc_eof(monkeypatch):
    original, requests = reader.zlib.decompressobj, []
    class Checked:
        def __init__(self): self.obj = original(31)
        def __getattr__(self, key): return getattr(self.obj, key)
        def decompress(self, encoded, maximum):
            assert 0 < maximum <= 8
            requests.append(maximum)
            return self.obj.decompress(encoded, maximum)
    monkeypatch.setattr(reader.zlib, "decompressobj", lambda *args: Checked())
    with pytest.raises(ValueError, match="EXPANSION_BOUND"):
        reader._expand(gzip.compress(b"x"*100_000, mtime=0), 7)
    assert requests == [8]


@pytest.mark.parametrize("damage,error", [
    ("format", "IDENTITY_OR_SCHEMA"), ("identity", "IDENTITY_OR_SCHEMA"),
    ("lineage", "IDENTITY_OR_SCHEMA"), ("bool-lineage", "IDENTITY_OR_SCHEMA"),
    ("extra", "IDENTITY_OR_SCHEMA"), ("count", "IDENTITY_OR_SCHEMA"),
    ("cursor", "ROW_LINEAGE_OR_SCHEMA"), ("clock", "ROW_LINEAGE_OR_SCHEMA"),
    ("end", "ROW_LINEAGE_OR_SCHEMA"), ("member", "ROW_LINEAGE_OR_SCHEMA"),
    ("kind", "ROW_LINEAGE_OR_SCHEMA"), ("bool-row", "ROW_LINEAGE_OR_SCHEMA"),
    ("duplicate", "LEVEL_SCHEMA"), ("negative", "LEVEL_SCHEMA"), ("float", "LEVEL_SCHEMA"),
    ("side", "LEVEL_SCHEMA"), ("row-shape", "ROW_SCHEMA"), ("depth", "ROW_SCHEMA"),
])
def test_payload_schema_lineage_clock_and_level_contract(damage, error):
    def change(v):
        if damage == "format": v["format"] = "v2"
        elif damage == "identity": v["identity_sha256"] = "f"*64
        elif damage == "lineage": v["lineage"] = {}
        elif damage == "bool-lineage": v["lineage"] = dict(v["lineage"], prefix_rows=False)
        elif damage == "extra": v["extra"] = 1
        elif damage == "count": v["rows"].pop()
        elif damage == "cursor": v["rows"][1][0] = 3
        elif damage == "clock": v["rows"][3][1] = 9*MS
        elif damage == "end": v["rows"][-1][1] = 1000*MS
        elif damage == "member": v["rows"][0][4] = "other"
        elif damage == "kind": v["rows"][0][2] = "delta"
        elif damage == "bool-row": v["rows"][0][0] = True
        elif damage == "row-shape": v["rows"][0].pop()
        elif damage == "depth": v["rows"][0][3] = [[-1, 10000+i, 1] for i in range(801)]
        else:
            v["rows"][0][3] = [list(x) for x in v["rows"][0][3]]
            if damage == "duplicate": v["rows"][0][3].append(v["rows"][0][3][0])
            elif damage == "negative": v["rows"][0][3][0][2] = -1
            elif damage == "float": v["rows"][0][3][0][1] = 99.0
            elif damage == "side": v["rows"][0][3][0][0] = 0
    item = pack(payload_patch=change)
    with pytest.raises(ValueError, match="CHECKPOINT_"+error): reader.decode_checkpoint(item.encoded, item.plan)


@pytest.mark.parametrize("raw_transform,error", [
    (lambda raw: raw.replace(b'"format":', b'"format":"duplicate", "format":', 1), "duplicate JSON key"),
    (lambda raw: b'{"extra":NaN}', "nonfinite JSON constant"),
])
def test_json_duplicate_and_nonfinite_rejected(raw_transform, error):
    item = pack(raw_transform=raw_transform)
    with pytest.raises(ValueError, match=error): reader.decode_checkpoint(item.encoded, item.plan)


@pytest.mark.parametrize("damage,error", [
    ("cutoff", "BOOTSTRAP_LINEAGE"), ("rows", "BOOTSTRAP_LINEAGE"), ("tail", "BOOTSTRAP_LINEAGE"),
    ("certified", "BOOTSTRAP_LINEAGE"), ("extra", "BOOTSTRAP_LINEAGE"),
    ("future", "BOOTSTRAP_PREFIX"), ("snapshot", "BOOTSTRAP_PREFIX"),
    ("duplicate", "BOOTSTRAP_DUPLICATE"), ("shape", "BOOTSTRAP_LEVEL"),
])
def test_bootstrap_schema_prefix_and_level_rejections(damage, error):
    def change(v):
        if damage == "cutoff": v["cutoff_ms"] = 1
        elif damage == "rows": v["rows_processed"] = 18
        elif damage == "tail": v["last_source_ms"] = 1
        elif damage == "certified": v["source_sequence_certified"] = True
        elif damage == "extra": v["extra"] = 1
        elif damage == "future": v["source_snapshot"]["ts_ms"] = 1
        elif damage == "snapshot": v["source_snapshot"]["member"] = "other"
        elif damage == "duplicate": v["asks"].append(deepcopy(v["asks"][0]))
        elif damage == "shape": v["asks"][0][0] = 100
    item = pack(missing=False, bootstrap_patch=change)
    with pytest.raises(ValueError, match="CHECKPOINT_"+error): reader.decode_bootstrap(item.boot_raw, item.plan)


def test_bootstrap_bytes_hash_and_missing_state_remain_explicit():
    item = pack()
    with pytest.raises(ValueError, match="BOOTSTRAP_SIZE_OR_HASH"): reader.decode_bootstrap(item.boot_raw+b"x", item.plan)
    bad = pack(bootstrap_patch=lambda v: v.update(bids=[["99", "4", "0"]]))
    with pytest.raises(ValueError, match="BOOTSTRAP_MISSING"): reader.decode_bootstrap(bad.boot_raw, bad.plan)


def test_zero_retained_bootstrap_and_bool_tail_reject():
    for change, error in ((lambda v: v["asks"][0].__setitem__(1, "0"), "ZERO_RETAINED"),
                          (lambda v: v.update(last_source_ms=False), "BOOTSTRAP_PREFIX")):
        item = pack(missing=False, bootstrap_patch=change)
        with pytest.raises(ValueError, match=error): reader.decode_bootstrap(item.boot_raw, item.plan)


def test_missing_snapshot_can_preserve_update_only_history_without_fresh_ages():
    item = pack(missing=False, bootstrap_patch=lambda v: v.update(source_snapshot=None, missing_bootstrap=True))
    opening = reader.decode_bootstrap(item.boot_raw, item.plan)
    assert opening.missing and opening.levels == ((1, 9900, 4_000_000), (-1, 10000, 4_000_000))


@pytest.mark.parametrize("value", ["1e1000000000", "1e99", "1e-99", "9"*97, "NaN", "Infinity", "1_000"])
def test_decimal_allocation_bound_precedes_grid(value, monkeypatch):
    item = pack(missing=False, bootstrap_patch=lambda v: v["asks"][0].__setitem__(0, value))
    def forbidden(*args, **kwargs): raise AssertionError("unsafe numeric text reached grid")
    # The bid is also checked first; allow its known tiny text only.
    original = reader.grid
    def checked(text, *args, **kwargs):
        if text == value: forbidden()
        return original(text, *args, **kwargs)
    monkeypatch.setattr(reader, "grid", checked)
    with pytest.raises(ValueError, match="DECIMAL_BOUND"): reader.decode_bootstrap(item.boot_raw, item.plan)


@pytest.mark.parametrize("value", ["1e-6", "100", "+1.25", ".5", "1E+2"])
def test_bounded_numeric_syntax_accepts_small_exponents(value):
    assert reader.decimal_text(value) == value


def test_aggregate_pair_reserves_probe_bytes_before_decoder(monkeypatch):
    item = pack(); identity2 = json.loads(item.plan.identity_json)
    identity2["window"]["window_id"] = "W1"
    identity2["window"]["start_ms"] = identity2["window"]["lineage_descriptor"]["cutoff_ms"] = 2000
    identity2["window"]["end_exclusive_ms"] = 3000
    identity2["window"]["bootstrap_state"]["path"] = BOOT_ROOT+"/bootstrap-1.json"
    identity2["window_sha256"] = digest(identity2["window"])
    ref = json.loads(item.plan.reference_json)
    ref.update(raw_bytes=8*1024**2, encoded_sha256="f"*64)
    second = CheckpointPlan(json_bytes(identity2).decode(), json_bytes(ref).decode(), "d"*64)
    first = rebind_encoded(item, item.encoded, raw_bytes=8*1024**2)
    def forbidden(*args): raise AssertionError("aggregate budget checked too late")
    monkeypatch.setattr(reader, "decode_checkpoint", forbidden)
    with pytest.raises(ValueError, match="PAIR_PROBE_RESERVATION"):
        reader.decode_pair((b"", b""), (b"", b""), (first, second))


def test_exact_pair_preflight_and_both_returns_are_atomic():
    a, b = pack(), pack(window_id="W1", start_ms=2000)
    result = reader.decode_pair((a.encoded, b.encoded), (a.boot_raw, b.boot_raw), (a.plan, b.plan))
    assert [r.plan.record()["window_id"] for r, _ in result] == ["W0", "W1"]
    assert result[1][0].rows[0].at == 2000*MS
    with pytest.raises(ValueError, match="BOOTSTRAP_SIZE_OR_HASH"):
        reader.decode_pair((a.encoded, b.encoded), (a.boot_raw, b.boot_raw+b"x"), (a.plan, b.plan))
