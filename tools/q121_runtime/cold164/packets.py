"""Bounded numeric packet decoding, reusing the existing immutable blob store."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import io
from pathlib import Path
import re
import stat
from types import MappingProxyType
from typing import Mapping
import zipfile

import numpy as np

from .. import campaign164_store as store

MAX_BYTES = 4 * 1024**2
MAX_MEMBERS = 256


def freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(map(freeze, value))
    return value


def decode_arrays(raw: bytes, specs: Mapping) -> Mapping[str, np.ndarray]:
    """Validate ZIP/NPY dimensions before allocation; never allow object/pickle."""
    store.require(0 < len(raw) <= MAX_BYTES and 0 < len(specs) <= MAX_MEMBERS,
                  "cold array byte/member budget exceeded")
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        store.require(len(members) == len(specs) and len(members) <= MAX_MEMBERS,
                      "cold array roster differs")
        store.require(sum(m.file_size for m in members) <= MAX_BYTES,
                      "cold array expanded budget exceeded")
        for member in members:
            name = member.filename
            store.require(re.fullmatch(r"(?:native|history|orders|packages)__[a-z][a-z0-9_]{0,63}\.npy", name)
                          and name[:-4] in specs and name[:-4] not in arrays,
                          "duplicate/unknown/unsafe cold array")
            store.require(not stat.S_ISLNK(member.external_attr >> 16)
                          and not member.flag_bits & 1
                          and member.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                          "unsafe cold array encoding")
            with archive.open(member) as stream:
                version = np.lib.format.read_magic(stream)
                reader = {(1, 0): np.lib.format.read_array_header_1_0,
                          (2, 0): np.lib.format.read_array_header_2_0}.get(version)
                store.require(reader is not None, "unsupported cold NPY version")
                shape, fortran, dtype = reader(stream, max_header_size=16384)
                store.require(not dtype.hasobject and dtype.kind in "biuf" and len(shape) <= 8,
                              "numeric bounded cold dtype/shape required")
                size = dtype.itemsize
                for dimension in shape:
                    store.require(type(dimension) is int and 0 <= dimension <= MAX_BYTES,
                                  "invalid cold dimension")
                    size *= dimension
                    store.require(size <= MAX_BYTES, "cold array size exceeded")
                spec = {"dtype": dtype.str, "shape": list(shape), "fortran_order": fortran}
                store.require(spec == specs[name[:-4]] and stream.tell() + size == member.file_size,
                              "cold array descriptor/size mismatch")
                data = stream.read(size + 1)
                store.require(len(data) == size, "cold array length mismatch")
            arrays[name[:-4]] = np.frombuffer(data, dtype=dtype).reshape(shape, order="F" if fortran else "C")
    return MappingProxyType(arrays)


@dataclass(frozen=True)
class ColdPacket:
    root: str
    manifest_sha256: str
    extra_sha256: str
    arrays: Mapping
    header: Mapping
    extra_header: Mapping
    request: Mapping
    entry: Mapping
    policy: Mapping
    payload_digests: Mapping


def read_packet(root: Path, *, manifest_sha256: str, extra_sha256: str,
                allowed_store_root: Path) -> ColdPacket:
    raw = store.read_file(root, store.MANIFEST, store.MAX_MANIFEST)
    extra_raw = store.read_file(root, "stage3-native-extra.json", 65536)
    store.require(sha256(raw).hexdigest() == manifest_sha256
                  and sha256(extra_raw).hexdigest() == extra_sha256, "cold manifest pin mismatch")
    manifest, extra = store.json_object(raw), store.json_object(extra_raw)
    store.require(extra.get("schema") == "quantbt.q121164.stage3.native_extra.v1"
                  and set(extra) == {"schema", "store", "blobs", "arrays", "legacy_reservation_view"}
                  and set(extra["blobs"]) == {"arrays", "header"}
                  and extra["legacy_reservation_view"] == "UNSIGNED_CANONICAL_IDS_PRESERVED_SIGNED_ALIAS_NOT_REQUIRED",
                  "cold extra schema differs")
    for item in (manifest, extra):
        store.absolute(item["store"]).relative_to(store.absolute(allowed_store_root))
        for role, ref in item["blobs"].items():
            store.validate_ref(ref, role)
    refs = [ref for item in (manifest, extra) for ref in item["blobs"].values()]
    store.require(sum(r["raw_bytes"] for r in refs) <= MAX_BYTES
                  and sum(r["encoded_bytes"] for r in refs) <= MAX_BYTES, "cold packet budget exceeded")
    checked, payloads = store.read_bundle(root)
    store.require(checked == manifest, "cold manifest changed while reading")
    extras = {role: store.get_blob(extra["store"], ref, role) for role, ref in extra["blobs"].items()}
    arrays = dict(decode_arrays(payloads["arrays"], manifest["arrays"]))
    extra_arrays = decode_arrays(extras["arrays"], extra["arrays"])
    store.require(not arrays.keys() & extra_arrays.keys(), "cold array groups overlap")
    arrays.update(extra_arrays)
    digests = {role: sha256(data).hexdigest() for role, data in payloads.items()}
    digests.update({"extra_" + role: sha256(data).hexdigest() for role, data in extras.items()})
    return ColdPacket(str(root), manifest_sha256, extra_sha256, MappingProxyType(arrays),
                      freeze(store.json_object(payloads["header"])), freeze(store.json_object(extras["header"])),
                      freeze(store.json_object(payloads["request"])), freeze(store.json_object(payloads["entry"])),
                      freeze(store.json_object(payloads["policy"])), freeze(digests))
