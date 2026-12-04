"""Terminal host-owned cleanup of exactly the two approved control roots."""
import json
import os
from pathlib import Path
import shutil
import subprocess

from . import qualify as q
from .cleanup import host_owners
from .owner import runtime_owner

ROOT = q.ROOT
LANE = ROOT / ".maturin/q121-16-4/attempt-001"


def main():
    grant = json.loads((ROOT / "docs/upgrades/q121-16-4/traded_financing_admission.json").read_bytes())
    roots = [ROOT / name for name in grant["scratch_roots"]]
    expected = [LANE / "scratch/observation-v2-import", LANE / "scratch/traded-financing-pytest"]
    if roots != expected or any(p.is_symlink() or p.resolve() != p for p in roots):
        raise ValueError("cleanup inventory/canonical root differs")
    for path in roots:
        subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(ROOT))], cwd=ROOT, check=True)
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121-16-4-traded-cleanup", command=[__file__]):
        if any(not (entry.parent / "receipt.json").exists()
               for entry in (LANE / "traded-financing/commands").glob("*/entry.json")):
            raise ValueError("nonterminal control owner")
        checked, busy = host_owners(roots)
        if busy:
            raise ValueError(f"scratch busy: {busy}")
        names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT).decode().split("\0")
        paths = {ROOT / name for name in names if name and (ROOT / name).is_file()}
        for lane in (LANE, ROOT / ".maturin/q121-16-3/attempt-001"):
            paths.update(p for p in lane.rglob("*") if p.is_file() and not p.is_relative_to(lane / "scratch"))
        pins = {str(p.relative_to(ROOT)): q.digest(p) for p in sorted(paths)}
        output = LANE / "traded-financing/cleanup.json"
        if output.exists():
            raise ValueError("never overwrite cleanup receipt")
        q.save(output.with_name("cleanup-protected.json"), pins)
        before = os.statvfs(ROOT)
        removed = []
        for path in roots:
            if path.exists():
                shutil.rmtree(path)
                removed.append(str(path.relative_to(ROOT)))
        mismatches = [n for n, sha in pins.items() if not (ROOT / n).is_file() or q.digest(ROOT / n) != sha]
        after = os.statvfs(ROOT)
        record = dict(status="PASS" if not mismatches else "FAIL_RETAINED", host_pids_checked=checked,
            host_pid1="systemd", busy_owners=busy, protected_files=len(pins), protected_mismatches=mismatches,
            removed_paths=removed, roots_absent=all(not p.exists() for p in roots),
            before_available_bytes=before.f_bavail*before.f_frsize,
            after_available_bytes=after.f_bavail*after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail-before.f_bavail)*after.f_frsize,
            after_free_inodes=after.f_favail, retained_bytes=q.retained_bytes(LANE),
            environments_removed=0, services_stopped=0, build_commands=0,
            preserved="source, old/new wheels, source/raw packs, all prior failure/pass receipts and environments")
        q.save(output, record)
        print(json.dumps(record, sort_keys=True))
        if mismatches:
            raise ValueError("protected custody changed")


if __name__ == "__main__":
    main()
