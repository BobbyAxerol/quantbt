"""Save-first closed public result packets, not a financial replay interface."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import os
import zlib

from .domain166_result_codec import capture_result,decode_result,ResultCodecError,TRANSPORT_SCHEMA
from .runtime_installed import save,fsync_directory,incomplete,digest_file

SCHEMA = "quantbt.q121166.public_result_archive.v1"


def targets(folder,label):
    folder = Path(folder)
    if (not folder.is_absolute() or folder.is_symlink() or folder.resolve(strict=True) != folder
            or not folder.is_dir() or type(label) is not str or not re.fullmatch(r"[a-z][a-z0-9-]{0,40}",label)):
        raise ResultCodecError("canonical owned output folder and bounded simple label required")
    return folder/(label+".json.gz"),folder/(label+"-manifest.json")


def retain_result(folder,label,result,*,max_raw_bytes=2*1024**2):
    if type(max_raw_bytes) is not int or max_raw_bytes <= 0:
        raise ResultCodecError("positive result archive limit required")
    payload,manifest = targets(folder,label)
    if payload.exists() or manifest.exists() or payload.is_symlink() or manifest.is_symlink():
        raise ResultCodecError("result archive label already used; no overwrite or retry")
    encoded = capture_result(result)
    raw = json.dumps(encoded,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    packed = gzip.compress(raw,compresslevel=6,mtime=0)
    with payload.open("xb") as stream:
        stream.write(packed); stream.flush(); os.fsync(stream.fileno())
    fsync_directory(payload.parent)
    complete = not incomplete(encoded)
    roundtrip = gzip.decompress(payload.read_bytes()) == raw
    status = "FULL_OUTPUT_RETAINED" if complete and roundtrip and len(raw) <= max_raw_bytes else "FAIL_RETAINED"
    value = dict(schema=SCHEMA,label=label,payload_name=payload.name,status=status,capture_complete=complete,
        raw_bytes=len(raw),packed_bytes=payload.stat().st_size,raw_sha256=hashlib.sha256(raw).hexdigest(),
        packed_sha256=digest_file(payload),readback_bytes_verified=roundtrip,raw_limit_bytes=max_raw_bytes)
    saved = save(manifest,value)
    if status != "FULL_OUTPUT_RETAINED":
        raise ResultCodecError("incomplete or oversized full result retained; no account retry")
    return dict(manifest=str(manifest),manifest_sha256=saved["sha256"],**value)


def read_result(folder,label,*,manifest_sha256,max_raw_bytes=2*1024**2,max_packed_bytes=2*1024**2,
                max_nodes=50000,max_decode_bytes=16*1024**2,max_depth=100):
    payload,manifest = targets(folder,label)
    for limit in (max_raw_bytes,max_packed_bytes):
        if type(limit) is not int or limit <= 0: raise ResultCodecError("positive archive reader limits required")
    for path,limit in ((manifest,64*1024),(payload,max_packed_bytes)):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
            raise ResultCodecError("missing or out-of-bound regular archive member")
    if (type(manifest_sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}",manifest_sha256)
            or digest_file(manifest) != manifest_sha256):
        raise ResultCodecError("manifest SHA256 mismatch")
    from .domain166_result_codec import _json_pairs,_reject_constant
    try:
        value = json.loads(manifest.read_bytes(),object_pairs_hook=_json_pairs,parse_constant=_reject_constant)
    except (ValueError,RecursionError) as error:
        raise ResultCodecError("invalid archive manifest JSON") from error
    fields = "schema label payload_name status capture_complete raw_bytes packed_bytes raw_sha256 packed_sha256 readback_bytes_verified raw_limit_bytes".split()
    if (type(value) is not dict or set(value) != set(fields) or value["schema"] != SCHEMA or value["label"] != label
            or value["payload_name"] != payload.name or value["status"] != "FULL_OUTPUT_RETAINED"
            or value["capture_complete"] is not True or value["readback_bytes_verified"] is not True
            or any(type(value[k]) is not int or value[k] <= 0 for k in ("raw_bytes","packed_bytes","raw_limit_bytes"))
            or value["raw_bytes"] > min(max_raw_bytes,value["raw_limit_bytes"])
            or payload.stat().st_size != value["packed_bytes"] or digest_file(payload) != value["packed_sha256"]):
        raise ResultCodecError("archive manifest/status/size/payload identity mismatch")
    unpack = zlib.decompressobj(16+zlib.MAX_WBITS)
    try:
        raw = unpack.decompress(payload.read_bytes(),max_raw_bytes+1)
    except zlib.error as error:
        raise ResultCodecError("invalid gzip member") from error
    if (len(raw) > max_raw_bytes or not unpack.eof or unpack.unused_data or unpack.unconsumed_tail
            or len(raw) != value["raw_bytes"] or hashlib.sha256(raw).hexdigest() != value["raw_sha256"]):
        raise ResultCodecError("archive gzip/raw hash/size mismatch")
    from .domain166_result_codec import _input
    wire = _input(raw,max_raw_bytes)
    if type(wire) is not dict or wire.get("schema") != TRANSPORT_SCHEMA:
        raise ResultCodecError("versioned public result wrapper required")
    return decode_result(wire,max_nodes=max_nodes,max_bytes=max_decode_bytes,max_depth=max_depth)
