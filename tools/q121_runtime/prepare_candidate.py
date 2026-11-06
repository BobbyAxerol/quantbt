"""Extract the freshly built local native wheel without changing site-packages."""
from __future__ import annotations
import hashlib
import argparse
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-03/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", type=int, choices=(1,2,3,4,5,6,7), default=1)
    parser.add_argument("--phase", choices=("q121-03", "q121-04", "q121-05", "q121-06", "q121-07", "q121-08", "q121-09", "q121-10", "q121-11"), default="q121-03")
    args = parser.parse_args()
    if args.phase=="q121-03" and args.revision>3:
        raise ValueError("candidate revision not registered for Q121-03")
    if args.phase=="q121-11" and args.revision>5:
        raise ValueError("Q121-11 revisions above5 are not registered")
    if args.phase not in {"q121-08", "q121-11"} and args.revision>4:
        raise ValueError("candidate revisions5..7 registered only for Q121-08 correctness closure")
    global LANE
    LANE = ROOT / ".maturin" / args.phase / "attempt-001"
    suffix = "" if args.revision == 1 else f"-v{args.revision}"
    wheels = list((LANE / f"native-wheel{suffix}").glob("*.whl"))
    if len(wheels) != 1:
        raise ValueError("one exact freshly built native wheel required")
    target = LANE / f"scratch/native-import{suffix}"
    target.mkdir(parents=True, exist_ok=False)
    files = {}
    with zipfile.ZipFile(wheels[0]) as archive:
        for name in archive.namelist():
            path = Path(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("unsafe wheel member")
            if path.parts[0] != "_quantbt_native" and not (path.name.startswith("_quantbt_native") and path.suffix == ".so"):
                continue
            if name.endswith("/"):
                continue
            data = archive.read(name)
            destination = target / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(data)
            files[name] = hashlib.sha256(data).hexdigest()
    if sum(name.endswith(".so") for name in files) != 1:
        raise ValueError("one native extension expected")
    receipt = {"schema": f"quantbt.{args.phase.replace('-', '')}.native_candidate.v1", "wheel": str(wheels[0].relative_to(ROOT)),
        "wheel_sha256": hashlib.sha256(wheels[0].read_bytes()).hexdigest(), "files": files,
        "scope": "LOCAL_SOURCE_CANDIDATE_NOT_RELEASE_VERSION_OR_WHEEL_CERTIFICATION",
        "site_packages_modified": False}
    with (LANE / f"native-candidate{suffix}.json").open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
