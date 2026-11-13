"""RECORD-verified, exact-source native candidate; no site-packages mutation."""
from __future__ import annotations

import argparse
import base64
import csv
from email.parser import Parser
import hashlib
import io
import json
from pathlib import Path
import zipfile

from . import qualify as q
from .dust164_qualify import ROOT, PARENT, LANE, TARGET, PYTHON

RECEIPT = PARENT / "native-candidate-pending-dust.json"
WHEELS = PARENT / "native-wheel-pending-dust"


def build_identity(path, *, wheel_directory=None, require_output_seal=False, python=None):
    python = PYTHON if python is None else python
    wheel_directory = WHEELS if wheel_directory is None else wheel_directory
    build = json.loads(path.read_text())
    command = build["command"]
    rust = path.parent / "rust-pins.json"
    if (build["status"] != "PASS" or not build["source_unchanged"]
            or q.digest(rust) != build["rust_pins_sha256"]
            or json.loads(rust.read_text()) != q.pins(rust_only=True)
            or command[:4] != [python, "-m", "maturin", "build"]
            or not {"--offline", "--locked", "--release"} <= set(command)
            or any(arg in {"--features", "--all-features", "--no-default-features"}
                   or arg.startswith(("--features=", "-F")) for arg in command)
            or command[command.index("--manifest-path") + 1] != "rust/native_event/Cargo.toml"
            or command[command.index("--interpreter") + 1] != python
            or ROOT / command[command.index("--out") + 1] != wheel_directory):
        raise ValueError("successful exact offline non-profiling build/source required")
    if require_output_seal:
        outputs = build.get("output_wheels", {})
        wheels = list(wheel_directory.glob("*.whl"))
        if (len(wheels) != 1 or wheels[0].is_symlink()
                or outputs != {str(wheels[0].relative_to(ROOT)): q.digest(wheels[0])}):
            raise ValueError("sealed build output wheel required")
    return build


def verify_candidate(*, receipt_path=None, target=None, wheel_directory=None, require_output_seal=False, python=None):
    receipt_path = RECEIPT if receipt_path is None else receipt_path
    target = TARGET if target is None else target
    candidate = json.loads(receipt_path.read_text())
    build_identity(ROOT / candidate["build_receipt"], wheel_directory=wheel_directory,
                   require_output_seal=require_output_seal, python=python)
    wheel = ROOT / candidate["wheel"]
    if wheel.is_symlink() or q.digest(wheel) != candidate["wheel_sha256"]:
        raise ValueError("candidate wheel custody changed")
    for name, sha in candidate["files"].items():
        path = target / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("exact staged member missing/changed; no installed fallback")
    return candidate


def stage(build_path, *, receipt_path=None, target=None, wheel_directory=None,
          scope="PENDING_DUST_LOCAL_NATIVE_NOT_MARKET_OR_RELEASE_QUALIFICATION",
          require_output_seal=False, python=None):
    receipt_path = RECEIPT if receipt_path is None else receipt_path
    target = TARGET if target is None else target
    wheel_directory = WHEELS if wheel_directory is None else wheel_directory
    build_identity(build_path, wheel_directory=wheel_directory, require_output_seal=require_output_seal, python=python)
    if receipt_path.exists() or target.exists():
        raise ValueError("candidate/staging already exists; no implicit restoration")
    wheels = list(wheel_directory.glob("*.whl"))
    if len(wheels) != 1 or wheels[0].is_symlink():
        raise ValueError("one exact newly built wheel required")
    wheel = wheels[0]
    files = {}
    with zipfile.ZipFile(wheel) as archive:
        infos = archive.infolist()
        if len({i.filename for i in infos}) != len(infos) or sum(i.file_size for i in infos) > 64 * 1024**2:
            raise ValueError("duplicate/oversized wheel members")
        members = {i.filename: archive.read(i.filename) for i in infos if not i.is_dir()}
        for info in infos:
            name = Path(info.filename)
            if name.is_absolute() or ".." in name.parts or (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("unsafe wheel member")
        records = [n for n in members if n.endswith(".dist-info/RECORD")]
        metadata = [n for n in members if n.endswith(".dist-info/METADATA")]
        if len(records) != 1 or len(metadata) != 1:
            raise ValueError("one wheel RECORD/METADATA required")
        meta = Parser().parsestr(members[metadata[0]].decode())
        if meta["Name"].replace("_", "-") != "quantbt-native" or meta["Version"] != "0.4.4":
            raise ValueError("wrong local native pair/version")
        seen = set()
        for name, hashed, length in csv.reader(io.StringIO(members[records[0]].decode())):
            if name in seen or name not in members:
                raise ValueError("invalid/duplicate RECORD member")
            seen.add(name)
            if name == records[0]:
                if hashed or length:
                    raise ValueError("RECORD self digest must be empty")
            else:
                digest = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(members[name]).digest()).decode().rstrip("=")
                if hashed != digest or int(length) != len(members[name]):
                    raise ValueError("wheel RECORD hash/size mismatch")
        if seen != set(members):
            raise ValueError("unrecorded wheel members")
        selected = {name: data for name, data in members.items()
                    if Path(name).parts[0] == "_quantbt_native"
                    or (Path(name).name.startswith("_quantbt_native") and name.endswith(".so"))}
        if sum(name.endswith(".so") for name in selected) != 1:
            raise ValueError("one extension required")
        target.mkdir(parents=True, exist_ok=False)
        for name, data in selected.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
            files[name] = q.digest(path)
    candidate = dict(wheel=str(wheel.relative_to(ROOT)), wheel_sha256=q.digest(wheel),
                     build_receipt=str(build_path.relative_to(ROOT)), files=files,
                     record_verified_members=len(members), build_role="NON_PROFILING_LOCAL_CANDIDATE",
                     scope=scope,
                     site_packages_modified=False)
    q.save(receipt_path, candidate)
    return verify_candidate(receipt_path=receipt_path, target=target, wheel_directory=wheel_directory,
                            require_output_seal=require_output_seal, python=python)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-name", required=True)
    args = parser.parse_args()
    if not args.build_name.replace("-", "").isalnum():
        raise ValueError("explicit immutable build name required")
    build_path = LANE / "commands" / args.build_name / "receipt.json"
    print(json.dumps(stage(build_path), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
