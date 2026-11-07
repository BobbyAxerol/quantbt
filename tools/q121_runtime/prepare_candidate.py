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
    parser.add_argument("--phase", choices=("q121-03", "q121-04", "q121-05", "q121-06", "q121-07", "q121-08", "q121-09", "q121-10", "q121-11", "q121-12", "q121-14", "q121-15", "q121-16-2"), default="q121-03")
    parser.add_argument("--reuse-q12111", action="store_true", help="Restore exact candidate005 only with unchanged Rust build inputs")
    parser.add_argument("--reuse-q12112", action="store_true", help="Restore exact historical-funding candidate002; no rebuild")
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
    reused = None
    if args.reuse_q12112:
        if args.phase not in {"q121-14", "q121-15"} or args.revision != 1 or args.reuse_q12111:
            raise ValueError("Q121-12 reuse requires the registered Q121-14/15 candidate001")
        from qualify import pins
        prior = ROOT/".maturin/q121-12/attempt-001"
        source = json.loads((prior/"late-native-build/source-pins.json").read_text())
        build = json.loads((prior/"late-native-build/receipt.json").read_text())
        candidate = json.loads((prior/"native-candidate-v2.json").read_text())
        if build["status"] != "PASS" or source != pins(rust_only=True):
            raise ValueError("Q121-12 native artifact no longer matches Rust source")
        wheel = ROOT/candidate["wheel"]
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != candidate["wheel_sha256"] or wheels:
            raise ValueError("exact native artifact custody failed")
        wheels = [wheel]
        reused = {"build_receipt":str((prior/"late-native-build/receipt.json").relative_to(ROOT)),
                  "rust_source_pins_sha256":build["source_pins_sha256"]}
    if args.reuse_q12111:
        if args.phase != "q121-12" or args.revision != 1:
            raise ValueError("reuse is registered only for initial Q121-12 candidate")
        from qualify import pins
        prior = ROOT/".maturin/q121-11/attempt-001"
        source = json.loads((prior/"native-build-certified/source-pins.json").read_text())
        build = json.loads((prior/"native-build-certified/receipt.json").read_text())
        candidate = json.loads((prior/"native-candidate-v5.json").read_text())
        if build["status"] != "PASS" or source != pins(rust_only=True):
            raise ValueError("prior native artifact does not match current Rust source")
        wheel = ROOT/candidate["wheel"]
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != candidate["wheel_sha256"]:
            raise ValueError("prior native artifact hash changed")
        if wheels:
            raise ValueError("do not mix reuse and new native artifacts")
        wheels = [wheel]
        reused = {"build_receipt": str((prior/"native-build-certified/receipt.json").relative_to(ROOT)),
                  "rust_source_pins_sha256": build["source_pins_sha256"]}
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
        "site_packages_modified": False, "source_matched_reuse": reused}
    with (LANE / f"native-candidate{suffix}.json").open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
