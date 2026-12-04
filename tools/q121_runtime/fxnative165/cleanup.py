"""Host-verified disposal of only this qualification's three scratch roots."""
import json
import os
import shutil
import time

from ..cleanup import host_owners
from ..owner import runtime_owner
from .. import qualify as q
from .context import CONTEXT as C, PHASE, ROOT, resources
from .run import spent, verify_seal


def historical_stats():
    return {str(p.relative_to(ROOT)): [s.st_size, s.st_mtime_ns, s.st_ino, s.st_dev]
            for p in PHASE.rglob("*") if p.is_file() and not p.is_relative_to(C.lane)
            and not p.is_relative_to(C.wheels) and not p.is_relative_to(PHASE / "scratch")
            and p != C.candidate for s in [p.stat()]}


def main():
    start = time.monotonic()
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121165-fx-cleanup", command=[__file__]):
        out = C.lane / "cleanup"
        out.mkdir(exist_ok=False)
        before = os.statvfs(ROOT)
        removed, mismatch, error, pids, busy, protected = [], [], None, 0, [], {}
        try:
            seal = verify_seal()
            if historical_stats() != seal["historical_stat_identities"]:
                raise ValueError("historical stat custody changed")
            for root in C.roots:
                if root.is_symlink() or root.resolve() != root:
                    raise ValueError("unsafe scratch root")
            pids, busy = host_owners(C.roots)
            if busy:
                raise ValueError("scratch still owned by host processes")
            protected.update(seal["pins"])
            protected.update({str(p.relative_to(ROOT)): q.digest(p) for p in C.lane.rglob("*")
                              if p.is_file() and not p.is_relative_to(out)})
            if C.wheels.exists():
                protected.update({str(p.relative_to(ROOT)): q.digest(p) for p in C.wheels.rglob("*") if p.is_file()})
            if C.candidate.exists():
                protected[str(C.candidate.relative_to(ROOT))] = q.digest(C.candidate)
            q.save(out / "protected-pins.json", protected)
            for root in C.roots:
                if root.exists():
                    shutil.rmtree(root)
                    removed.append(str(root.relative_to(ROOT)))
            mismatch = [n for n, h in protected.items() if not (ROOT / n).is_file() or q.digest(ROOT / n) != h]
            if mismatch or historical_stats() != seal["historical_stat_identities"]:
                raise ValueError("protected source/evidence custody changed")
            current = resources()
        except BaseException as failure:
            error = repr(failure)
            current = None
        after = os.statvfs(ROOT)
        charged = spent(permit_failure=True)
        preparation = json.loads((C.lane / "seal.json").read_text())["preparation_charge_seconds"]
        seconds = time.monotonic() - start
        prior = json.loads((C.lane / "seal.json").read_text()).get("predecessor_charge_seconds", 0)
        total = prior + charged + preparation + seconds
        row = dict(status="PASS" if error is None and total <= 1800 else "FAIL_RETAINED",
            scope="OPERATIONAL_ONLY_NOT_NATIVE_OR_MARKET_PASS", error=error,
            host_pids_checked=pids, busy_owners=busy, protected_files=len(protected), protected_mismatches=mismatch,
            removed_paths=removed, scratch_absent=all(not p.exists() for p in C.roots),
            before_free_bytes=before.f_bavail * before.f_frsize, after_free_bytes=after.f_bavail * after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail - before.f_bavail) * after.f_frsize,
            seconds=seconds, cumulative_command_seconds=total, resources=current,
            preserved_historical_payloads="STAT_IDENTITY_ONLY_NO_PAYLOAD_OPEN", services_stopped=0)
        q.save(out / "receipt.json", row)
        print(json.dumps(row, sort_keys=True))
        return 0 if row["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
