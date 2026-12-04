"""Remove only a registered inactive Q121 follow-up scratch inventory."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

from tools.q121_runtime.cleanup import host_owners
from tools.q121_runtime.current_source import ROOT, safe_file, sha
from tools.q121_runtime.owner import runtime_owner

LANE = ROOT / ".maturin/q121-16-1/attempt-001"
NAMES = ("pytest", "numba", "hypothesis", "matplotlib")


def inventory():
    plan = json.loads((ROOT / "docs/upgrades" / LANE.parent.name / "test_execution_plan.json").read_text())
    if plan["internal_scratch_children"] != list(NAMES) or plan["external_scratch"]:
        raise ValueError("registered cleanup inventory changed")
    selected = [LANE / "scratch" / name for name in NAMES]
    for path in selected:
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("noncanonical/symlinked scratch root")
        subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT).decode().split("\0")
    paths = {ROOT / name for name in names if name and (ROOT / name).is_file()}
    for lane in (LANE, ROOT / ".maturin/q121-16/attempt-001", ROOT / ".maturin/q121-16-1/attempt-001"):
        paths.update(p for p in lane.rglob("*") if p.is_file() and not p.is_relative_to(lane / "scratch"))
    return selected, {str(p.relative_to(ROOT)): sha(safe_file(ROOT, str(p.relative_to(ROOT))).read_bytes()) for p in sorted(paths)}


def main():
    global LANE, NAMES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", required=True)
    parser.add_argument("--phase", choices=("q121-16-1", "q121-16-2", "q121-16-3"), default="q121-16-1")
    parser.add_argument("--label", default="")
    args = parser.parse_args()
    if args.label and not re.fullmatch(r"[a-z0-9-]{1,40}", args.label):
        raise ValueError("invalid cleanup receipt label")
    LANE = ROOT / ".maturin" / args.phase / "attempt-001"
    if args.phase == "q121-16-2":
        NAMES = ("cargo", "native-import", "native-import-v2", "native-import-v3", "native-import-v4", "pytest", "numba", "hypothesis", "matplotlib")
    if args.phase == "q121-16-3":
        NAMES = ("cargo", "native-import", "native-import-v2", "native-import-v3", "native-import-v4", "native-import-v5", "pytest", "numba", "hypothesis", "matplotlib", "download-staging")
    suffix = "-" + args.label if args.label else ""
    output = LANE / f"cleanup{suffix}.json"
    if output.exists():
        raise ValueError("never overwrite cleanup evidence")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase=args.phase+"-cleanup", command=sys.argv):
        selected, pins = inventory()
        checked, busy = host_owners(selected)
        if busy:
            raise ValueError(f"scratch is active: {busy}")
        before = os.statvfs(ROOT)
        with (LANE / f"cleanup-protected-pins{suffix}.json").open("x") as stream:
            json.dump(pins, stream, indent=2, sort_keys=True)
            stream.write("\n")
        removed = []
        for path in selected:
            if path.exists():
                shutil.rmtree(path)
                removed.append(str(path.relative_to(ROOT)))
        changed = [name for name, value in pins.items() if sha(safe_file(ROOT, name).read_bytes()) != value]
        after = os.statvfs(ROOT)
        value = dict(schema="quantbt."+args.phase.replace("-", "")+".cleanup.v1", status="PASS" if not changed else "FAIL_RETAINED",
            host_pids_checked=checked, host_pid1="systemd", busy_owners=busy,
            protected_files=len(pins), protected_mismatches=changed, removed_paths=removed,
            before_available_bytes=before.f_bavail * before.f_frsize,
            after_available_bytes=after.f_bavail * after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail * after.f_frsize - before.f_bavail * before.f_frsize),
            after_free_inodes=after.f_favail, environments_removed=0, services_stopped=0,
            preserved="source, private inputs, exact artifacts, all receipts/logs, old failed evidence, current environment/offline dependencies",
            publication="NOT_AUTHORIZED")
        with output.open("x") as stream:
            json.dump(value, stream, sort_keys=True, indent=2)
            stream.write("\n")
        if changed:
            raise ValueError("protected custody changed")
        print(json.dumps(value))


if __name__ == "__main__":
    main()
