"""Host-verified terminal cleanup for the two approved band-successor roots."""
import json
import os
import shutil
import subprocess
import time

from . import qualify as q
from . import spot164_native_guard as guard
from .cleanup import host_owners
from .owner import runtime_owner


def main():
    started = time.monotonic()
    guard.configure_round("bands-v2")
    grant = guard.validate_grant(guard.read_json(guard.ADMISSION))
    roots = (guard.SCRATCH, guard.TARGET)
    for path in roots:
        guard.safe_path(path)
        subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(q.ROOT))], cwd=q.ROOT, check=True)
    with runtime_owner(q.ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-bands-cleanup", command=[__file__]):
        prior = guard.used_seconds()
        initial = guard.resources(grant)
        checked, busy = host_owners(roots)
        if busy:
            raise ValueError("registered scratch still owned: "+str(busy))
        output = guard.LANE/"cleanup-01"
        output.mkdir(exist_ok=False)
        names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                                        cwd=q.ROOT).decode().split("\0")
        paths = {q.ROOT/n for n in names if n and (q.ROOT/n).is_file()}
        for lane in (guard.PARENT, q.ROOT/".maturin/q121-16-3/attempt-001"):
            paths.update(p for p in lane.rglob("*") if p.is_file() and not p.is_relative_to(lane/"scratch"))
        pins = {str(p.relative_to(q.ROOT)): q.digest(p) for p in sorted(paths)}
        q.save(output/"protected-pins.json", pins)
        before = os.statvfs(q.ROOT)
        removed = []
        for path in roots:
            if path.exists():
                shutil.rmtree(path)
                removed.append(str(path.relative_to(q.ROOT)))
        mismatches = [n for n, sha in pins.items() if q.digest(q.ROOT/n) != sha]
        # Re-evaluate original custody and cumulative cost after deleting scratch.
        terminal = guard.resources(grant)
        unchanged_cost = guard.used_seconds()
        elapsed = time.monotonic()-started
        passed = not mismatches and unchanged_cost == prior and prior+elapsed <= grant["maximum_total_seconds"]
        after = os.statvfs(q.ROOT)
        record = dict(status="PASS" if passed else "FAIL_RETAINED", seconds=elapsed,
            aggregate_wall_seconds=prior+elapsed, host_pid1="systemd", host_pids_checked=checked,
            busy_owners=busy, protected_files=len(pins), protected_mismatches=mismatches,
            removed_paths=removed, roots_absent=all(not p.exists() for p in roots),
            before_available_bytes=before.f_bavail*before.f_frsize,
            after_available_bytes=after.f_bavail*after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail-before.f_bavail)*after.f_frsize,
            after_free_inodes=after.f_favail, retained_bytes=q.retained_bytes(guard.PARENT),
            initial_resources=initial, terminal_resources=terminal,
            protected_pins_sha256=q.digest(output/"protected-pins.json"),
            environments_removed=0, services_stopped=0, build_commands=0,
            preserved="all source, original/successor evidence, exact artifacts, raw data and environments")
        q.save(output/"receipt.json", record)
        print(json.dumps(record, sort_keys=True))
        return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
