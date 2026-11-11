"""Remove only registered inactive scratch after host and custody checks."""
import json
import os
import shutil
import subprocess
import time

from . import CANDIDATE, LANE, PARENT, ROOT, ROOTS, q
from .run import pin_set, spent
from ..cleanup import host_owners
from ..owner import runtime_owner


def main():
    start = time.monotonic()
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121164-risk-price-cleanup", command=[__file__]):
        out = LANE/"cleanup"
        out.mkdir(exist_ok=False)
        before = os.statvfs(ROOT)
        removed, attempted, protected, mismatches, busy = [], [], {}, [], []
        count, charged, reason = 0, None, None
        try:
            for path in ROOTS:
                if path.is_symlink() or path.resolve() != path:
                    raise ValueError("unsafe cleanup root")
                subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(ROOT))], check=True)
            count, busy = host_owners(ROOTS)
            if busy:
                raise ValueError("registered scratch has active host owners")
            charged = spent()
            if CANDIDATE.exists():
                from .candidate import verify
                # Custody of a held artifact, not promotion of an unsealed build.
                verify(require_output_seal=False)
            names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"]).decode().split("\0")
            paths = {ROOT/n for n in names if n and (ROOT/n).is_file()}
            for parent in (PARENT, ROOT/".maturin/q121-16-3/attempt-001"):
                paths.update(p for p in parent.rglob("*") if p.is_file() and not p.is_relative_to(parent/"scratch"))
            protected = {str(p.relative_to(ROOT)):q.digest(p) for p in sorted(paths)}
            pin_set(out/"protected-pins.json", protected)
            for path in ROOTS:
                if path.exists():
                    attempted.append(str(path.relative_to(ROOT)))
                    shutil.rmtree(path)
                    removed.append(str(path.relative_to(ROOT)))
            mismatches = [n for n,h in protected.items() if not (ROOT/n).is_file() or q.digest(ROOT/n)!=h]
        except BaseException as error:
            reason = type(error).__name__
        after = os.statvfs(ROOT)
        seconds = time.monotonic()-start
        passed = (reason is None and not mismatches and charged is not None and charged+seconds+30 <= 1800
            and q.retained_bytes(PARENT) <= 128*1024**2
            and after.f_bavail*after.f_frsize >= 5*1024**3)
        receipt = dict(status="PASS" if passed else "FAIL_RETAINED", scope="OPERATIONAL_NOT_FINANCIAL_ACCEPTANCE",
            host_pid1="systemd", host_pids_checked=count, busy_owners=busy,
            protected_files=len(protected), protected_mismatches=mismatches,
            protected_pins_sha256=q.digest(out/"protected-pins.json") if (out/"protected-pins.json").exists() else None,
            cleanup_error=reason, attempted_paths=attempted,
            removed_paths=removed, roots_absent=all(not p.exists() for p in ROOTS),
            before_free_bytes=before.f_bavail*before.f_frsize,
            after_free_bytes=after.f_bavail*after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail-before.f_bavail)*after.f_frsize,
            retained_bytes=q.retained_bytes(PARENT), seconds=seconds,
            aggregate_seconds=charged+seconds if charged is not None else None, external_metadata_charge_seconds=30,
            new_market_pilot_intents=0, services_stopped=0, environments_removed=0)
        q.save(out/"receipt.json", receipt)
        print(json.dumps(receipt,sort_keys=True))
        return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
