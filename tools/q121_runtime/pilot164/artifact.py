"""Exact retained wheel verification/restoration; no install or native execution."""
import base64
import csv
from email.parser import Parser
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

from . import control as c


def restore():
    candidate_path = c.PARENT / "native-candidate-pending-dust.json"
    if c.digest(candidate_path) != "fd513897c4118ecada1a2a7b47356853c833d080f315ebe8029d00dab7efe056":
        raise ValueError("retained candidate receipt changed")
    candidate = json.loads(candidate_path.read_text())
    build_path = c.ROOT / candidate["build_receipt"]
    build = json.loads(build_path.read_text())
    pins_path = build_path.with_name("rust-pins.json")
    if (build["status"] != "PASS" or build["source_unchanged"] is not True
            or c.digest(pins_path) != build["rust_pins_sha256"]
            or not {"--offline", "--locked", "--release"} <= set(build["command"])
            or any(x.startswith(("--features", "-F")) or x in ("--all-features", "--no-default-features")
                for x in build["command"])):
        raise ValueError("exact successful non-profiling build required")
    c.verify(json.loads(pins_path.read_text()))
    wheel = c.ROOT / candidate["wheel"]
    if wheel.is_symlink() or c.digest(wheel) != c.WHEEL_SHA:
        raise ValueError("exact retained wheel required")
    with zipfile.ZipFile(wheel) as archive:
        infos = archive.infolist()
        if len(infos) > 32 or len({i.filename for i in infos}) != len(infos):
            raise ValueError("bounded unique wheel roster required")
        if sum(i.file_size for i in infos) > 32 * 1024**2:
            raise ValueError("wheel extraction forecast exceeded")
        for info in infos:
            path = Path(info.filename)
            if (path.is_absolute() or ".." in path.parts or info.is_dir()
                    or info.external_attr >> 16 & 0o170000 == 0o120000 or info.flag_bits & 1):
                raise ValueError("unsafe wheel member")
        members = {i.filename: archive.read(i) for i in infos}
    records = [n for n in members if n.endswith(".dist-info/RECORD")]
    metas = [n for n in members if n.endswith(".dist-info/METADATA")]
    if len(records) != 1 or len(metas) != 1:
        raise ValueError("one RECORD/METADATA required")
    meta = Parser().parsestr(members[metas[0]].decode())
    if meta["Name"].replace("_", "-") != "quantbt-native" or meta["Version"] != "0.4.4":
        raise ValueError("wrong pair")
    seen = set()
    for name, hashed, length in csv.reader(io.StringIO(members[records[0]].decode())):
        if name in seen or name not in members:
            raise ValueError("invalid RECORD member")
        seen.add(name)
        expected = "sha256=" + base64.urlsafe_b64encode(sha256(members[name]).digest()).decode().rstrip("=")
        if (name == records[0] and (hashed or length)) or (name != records[0]
                and (hashed != expected or int(length) != len(members[name]))):
            raise ValueError("wheel RECORD differs")
    if seen != set(members):
        raise ValueError("unrecorded wheel member")
    selected = {n: members[n] for n in candidate["files"]}
    for name, raw in selected.items():
        if sha256(raw).hexdigest() != candidate["files"][name]:
            raise ValueError("sealed extension member differs")
    c.TARGET.mkdir(parents=True, exist_ok=False)
    for name, raw in selected.items():
        path = c.TARGET / name;path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    return dict(status="PASS_EXACT_WHEEL_RECORD_AND_SOURCE_RESTORE_NO_IMPORT",
        wheel_sha256=c.WHEEL_SHA, files=candidate["files"], verified_members=len(members),
        extracted_bytes=sum(map(len, selected.values())), rust_pins=298, native_calls=0)
