"""Stage the exact source-bound observation V2 wheel without site-packages writes."""
from __future__ import annotations

import json
import argparse
from pathlib import Path
import zipfile

from . import qualify as q

ROOT = q.ROOT
LANE = ROOT / ".maturin/q121-16-4/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Restore exact cleaned staging; never rewrite the sealed receipt")
    args = parser.parse_args()
    q.LANE = LANE
    receipt_path = LANE / "native-candidate-observation-v2.json"
    if receipt_path.is_symlink():
        raise ValueError("candidate receipt must not be a symlink")
    if receipt_path.exists() and not args.restore:
        raise ValueError("candidate receipt exists; explicit --restore required")
    previous = json.loads(receipt_path.read_text()) if args.restore else None
    build_path = LANE / "observation-v2-native-build-01/receipt.json"
    build = json.loads(build_path.read_text())
    source_path = build_path.parent / "source-pins.json"
    wheel_dir = LANE / "native-wheel-observation-v2"
    command = build["command"]
    if (build["status"] != "PASS" or not build["source_unchanged"]
            or q.digest(source_path) != build["source_pins_sha256"]
            or json.loads(source_path.read_text()) != q.pins(rust_only=True)
            or "--offline" not in command or "--release" not in command
            or "--features" in command or "--out" not in command
            or ROOT / command[command.index("--out")+1] != wheel_dir):
        raise ValueError("candidate build/source/role mismatch")
    wheels = list(wheel_dir.glob("*.whl"))
    if len(wheels) != 1 or wheels[0].is_symlink():
        raise ValueError("one exact local wheel required")
    if previous is not None and (previous["wheel"] != str(wheels[0].relative_to(ROOT))
            or previous["wheel_sha256"] != q.digest(wheels[0])
            or previous["build_receipt"] != str(build_path.relative_to(ROOT))):
        raise ValueError("restoration artifact/source differs from sealed candidate")
    target = LANE / "scratch/observation-v2-import"
    target.mkdir(exist_ok=False)
    files = {}
    with zipfile.ZipFile(wheels[0]) as archive:
        for name in archive.namelist():
            path = Path(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("unsafe wheel member")
            if name.endswith("/") or (path.parts[0] != "_quantbt_native"
                    and not (path.name.startswith("_quantbt_native") and path.suffix == ".so")):
                continue
            data = archive.read(name)
            destination = target / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(data)
            files[name] = q.digest(destination)
    if sum(name.endswith(".so") for name in files) != 1:
        raise ValueError("one native extension expected")
    receipt = dict(wheel=str(wheels[0].relative_to(ROOT)), wheel_sha256=q.digest(wheels[0]),
        build_receipt=str(build_path.relative_to(ROOT)), files=files,
        build_role="NON_PROFILING_LOCAL_CANDIDATE", site_packages_modified=False,
        scope="LOCAL_OBSERVATION_BUDGET_V2_NOT_RELEASE_CERTIFICATION")
    if previous is not None:
        if receipt != previous:
            raise ValueError("restored members differ from sealed candidate")
    else:
        q.save(receipt_path, receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
