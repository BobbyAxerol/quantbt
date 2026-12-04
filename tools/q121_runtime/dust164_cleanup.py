"""Host-verified cleanup of only this qualification's three registered roots."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time

from . import qualify as q
from .cleanup import host_owners
from .dust164_candidate import RECEIPT, build_identity, verify_candidate
from .dust164_qualify import ROOT, PARENT, LANE, ROOTS, spent_seconds
from .owner import runtime_owner


def main():
    started = time.monotonic()
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock",
                       phase="q121-16-4-pending-dust-cleanup", command=[__file__]):
        for path in ROOTS:
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("unsafe cleanup root")
            subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(ROOT))], check=True)
        checked, busy = host_owners(ROOTS)
        if busy:
            raise ValueError("qualification scratch still owned: " + str(busy))
        candidate = verify_candidate()
        names = subprocess.check_output(["git", "ls-files", "--cached", "--others",
                                         "--exclude-standard", "-z"]).decode().split("\0")
        paths = {ROOT / n for n in names if n and (ROOT / n).is_file()}
        for phase in (PARENT, ROOT / ".maturin/q121-16-3/attempt-001"):
            paths.update(p for p in phase.rglob("*") if p.is_file() and not p.is_relative_to(phase / "scratch"))
        protected = {str(p.relative_to(ROOT)): q.digest(p) for p in sorted(paths)}
        out = LANE / "cleanup"
        out.mkdir(exist_ok=False)
        q.save(out / "protected-pins.json", protected)
        before = os.statvfs(ROOT)
        removed = []
        for path in ROOTS:
            if path.exists():
                shutil.rmtree(path)
                removed.append(str(path.relative_to(ROOT)))
        mismatches = [n for n, sha in protected.items() if q.digest(ROOT / n) != sha]
        if candidate != json.loads(RECEIPT.read_text()) or q.digest(ROOT / candidate["wheel"]) != candidate["wheel_sha256"]:
            raise ValueError("preserved candidate/wheel changed")
        build_identity(ROOT / candidate["build_receipt"])
        after = os.statvfs(ROOT)
        elapsed = time.monotonic() - started
        passed = not mismatches and spent_seconds() + elapsed <= 1800 and after.f_bavail * after.f_frsize >= 5 * 1024**3
        receipt = dict(status="PASS" if passed else "FAIL_RETAINED", scope="OPERATIONAL_NOT_MARKET_ACCEPTANCE",
                       seconds=elapsed, qualification_aggregate_seconds=spent_seconds() + elapsed,
                       host_pid1="systemd", host_pids_checked=checked, busy_owners=busy,
                       protected_files=len(protected), protected_mismatches=mismatches,
                       protected_pins_sha256=q.digest(out / "protected-pins.json"),
                       removed_paths=removed, roots_absent=all(not p.exists() for p in ROOTS),
                       before_available_bytes=before.f_bavail * before.f_frsize,
                       after_available_bytes=after.f_bavail * after.f_frsize,
                       observed_free_bytes_delta=(after.f_bavail - before.f_bavail) * after.f_frsize,
                       retained_bytes=q.retained_bytes(PARENT), new_market_pilot_intents=0,
                       services_stopped=0, environments_removed=0, publication="NOT_AUTHORIZED")
        q.save(out / "receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
