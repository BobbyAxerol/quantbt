"""Stage the exact source-bound observation V2 wheel without site-packages writes."""
from __future__ import annotations

import json
from pathlib import Path
import zipfile

from . import qualify as q

ROOT = q.ROOT
LANE = ROOT / ".maturin/q121-16-4/attempt-001"


def main():
    q.LANE = LANE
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
    q.save(LANE / "native-candidate-observation-v2.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
