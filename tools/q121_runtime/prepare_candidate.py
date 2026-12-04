"""Extract the freshly built local native wheel without changing site-packages."""
from __future__ import annotations
import hashlib
import argparse
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-03/attempt-001"


def validate_q121163(args):
    if args.phase != "q121-16-3":
        return
    if args.reuse_q12111 or args.reuse_q12112:
        raise ValueError("unregistered Q121-16.3 reuse source")
    if args.revision == 1 and args.reuse_q121162 and not args.build_receipt:
        return
    if args.revision in {2, 3, 4, 5} and not args.reuse_q121162 and args.build_receipt:
        return
    raise ValueError("Q121-16.3 requires exact reuse001 or registered source-bound candidate002..005")


def validate_build_features(revision, command):
    features = command[command.index("--features")+1] if "--features" in command else None
    if (revision == 3 and features != "runtime-profiling") or (revision != 3 and features is not None):
        raise ValueError("profile003/default candidate feature role mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", type=int, choices=(1,2,3,4,5,6,7), default=1)
    parser.add_argument("--phase", choices=("q121-03", "q121-04", "q121-05", "q121-06", "q121-07", "q121-08", "q121-09", "q121-10", "q121-11", "q121-12", "q121-14", "q121-15", "q121-16-2", "q121-16-3"), default="q121-03")
    parser.add_argument("--reuse-q12111", action="store_true", help="Restore exact candidate005 only with unchanged Rust build inputs")
    parser.add_argument("--reuse-q12112", action="store_true", help="Restore exact historical-funding candidate002; no rebuild")
    parser.add_argument("--reuse-q121162", action="store_true", help="Stage exact Q121-16.2 candidate004 only with unchanged native build inputs")
    parser.add_argument("--build-receipt", help="Exact passing source-bound local build receipt")
    parser.add_argument("--restore", action="store_true", help="Recreate exact cleaned staging; never rewrite its sealed receipt")
    args = parser.parse_args()
    if args.phase=="q121-03" and args.revision>3:
        raise ValueError("candidate revision not registered for Q121-03")
    if args.phase=="q121-11" and args.revision>5:
        raise ValueError("Q121-11 revisions above5 are not registered")
    if args.phase == "q121-16-3" and args.revision > 5:
        raise ValueError("Q121-16.3 revisions above5 are not registered")
    if args.phase not in {"q121-08", "q121-11", "q121-16-3"} and args.revision>4:
        raise ValueError("candidate revisions5..7 registered only for Q121-08 correctness closure")
    validate_q121163(args)
    if args.reuse_q121162 and args.phase != "q121-16-3":
        raise ValueError("Q121-16.2 reuse is registered only for Q121-16.3")
    global LANE
    LANE = ROOT / ".maturin" / args.phase / "attempt-001"
    suffix = "" if args.revision == 1 else f"-v{args.revision}"
    receipt_path = LANE / f"native-candidate{suffix}.json"
    previous = None
    if args.restore:
        if args.phase not in {"q121-16-2","q121-16-3"} or receipt_path.is_symlink():
            raise ValueError("restoration requires an exact registered candidate receipt")
        previous = json.loads(receipt_path.read_text())
    elif receipt_path.exists():
        raise ValueError("candidate receipt exists; use explicit verified restoration, not overwrite")
    wheels = list((LANE / f"native-wheel{suffix}").glob("*.whl"))
    reused = None
    if args.reuse_q121162:
        import qualify
        qualify.LANE = LANE
        prior = ROOT / ".maturin/q121-16-2/attempt-001"
        candidate_path = prior / "native-candidate-v4.json"
        candidate = json.loads(candidate_path.read_text())
        reused = candidate["source_matched_reuse"]
        build_path = ROOT / reused["build_receipt"]
        source_path = build_path.parent / "source-pins.json"
        build = json.loads(build_path.read_text())
        if (not build["source_unchanged"] or build["status"] != "PASS"
                or hashlib.sha256(source_path.read_bytes()).hexdigest() != reused["rust_source_pins_sha256"]
                or json.loads(source_path.read_text()) != qualify.pins(rust_only=True)):
            raise ValueError("Q121-16.2 native build/source binding changed; no stale reuse")
        wheel = ROOT / candidate["wheel"]
        if wheels or wheel.is_symlink() or hashlib.sha256(wheel.read_bytes()).hexdigest() != candidate["wheel_sha256"]:
            raise ValueError("exact Q121-16.2 wheel custody failed")
        wheels = [wheel]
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
    if args.phase == "q121-16-2" or (args.phase == "q121-16-3" and args.revision in {2, 3, 4, 5}):
        import qualify
        qualify.LANE = LANE
        build_path = ROOT / (args.build_receipt or "")
        if build_path.is_symlink() or build_path.resolve() != build_path or not build_path.is_relative_to(LANE):
            raise ValueError("native candidate requires an exact local build receipt")
        build = json.loads(build_path.read_text())
        source_path = build_path.parent / "source-pins.json"
        if (build["status"] != "PASS" or not build["source_unchanged"]
                or hashlib.sha256(source_path.read_bytes()).hexdigest() != build["source_pins_sha256"]
                or json.loads(source_path.read_text()) != qualify.pins(rust_only=True)):
            raise ValueError("native build/source binding differs; no stale artifact reuse")
        command = build["command"]
        if args.phase == "q121-16-3":
            validate_build_features(args.revision, command)
        if "--out" not in command or ROOT / command[command.index("--out")+1] != wheels[0].parent:
            raise ValueError("native wheel is not from the registered build output")
        reused = {"build_receipt": str(build_path.relative_to(ROOT)),
            "rust_source_pins_sha256": build["source_pins_sha256"]}
        if previous is not None and (previous["wheel"] != str(wheels[0].relative_to(ROOT))
                or previous["wheel_sha256"] != hashlib.sha256(wheels[0].read_bytes()).hexdigest()
                or previous["source_matched_reuse"] != reused):
            raise ValueError("restoration artifact/source differs from the sealed candidate")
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
    if args.phase == "q121-16-3" and args.revision in {3, 4, 5}:
        receipt["build_role"] = "PROFILING_ONLY" if args.revision == 3 else "NON_PROFILING_LOCAL_CANDIDATE"
    if previous is not None:
        if previous != receipt:
            raise ValueError("restored native members differ from sealed candidate")
    else:
        with receipt_path.open("x") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2)
            stream.write("\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
