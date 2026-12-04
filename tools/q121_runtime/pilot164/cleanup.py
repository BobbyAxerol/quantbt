"""Host-PID cleanup of the sole registered inactive pilot scratch root."""
import json
import os
import shutil
import stat
import subprocess
import time

from . import control as c
from ..cleanup import host_owners
from ..owner import runtime_owner


def main(*, owner=c):
    c = owner
    started = time.monotonic()
    entry = c.load_entry()
    with runtime_owner(c.ROOT / ".maturin/q121-runtime-owner.lock", phase="q121164-five-pilot-cleanup", command=[__file__]):
        if c.SCRATCH.is_symlink() or c.SCRATCH.resolve() != c.SCRATCH:
            raise ValueError("registered scratch path must not be a symlink")
        if list(c.SCRATCH.glob("emergency-*")):
            raise ValueError("unreconciled financial emergency packet must be preserved")
        subprocess.run(["git", "check-ignore", "-q", str(c.SCRATCH.relative_to(c.ROOT))], cwd=c.ROOT, check=True)
        checked, busy = host_owners((c.SCRATCH,))
        if busy:
            raise ValueError("pilot scratch still owned: " + str(busy))
        historical = (c.protected_history() if hasattr(c,"protected_history") else
            json.loads((c.LANE / "historical-pins.json").read_text()))
        c.verify(historical)
        if c.digest(c.LANE / "historical-pins.json") != entry["historical_pins_sha256"]:
            raise ValueError("historical custody manifest changed")
        current = {str(p.relative_to(c.ROOT)): c.digest(p) for p in c.LANE.rglob("*")
            if p.is_file() and c.SCRATCH not in p.parents}
        current["upgrade/implement.md"] = c.digest(c.ROOT / "upgrade/implement.md")
        c.save(c.LANE / "cleanup-current-pins.json", current)
        links = []
        special = []
        for p in c.SCRATCH.rglob("*"):
            info = p.lstat()
            if stat.S_ISLNK(info.st_mode):
                if not p.resolve().is_relative_to(c.SCRATCH):
                    raise ValueError("unexpected external fixture symlink")
                links.append(str(p.relative_to(c.ROOT)))
            elif stat.S_ISFIFO(info.st_mode):
                special.append(str(p.relative_to(c.ROOT)))
            elif not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
                raise ValueError("unreviewed scratch special file")
        before = os.statvfs(c.PARENT);scratch_bytes = c.allocated(c.SCRATCH)
        shutil.rmtree(c.SCRATCH)
        c.verify(historical);c.verify(current);c.load_entry()
        after = os.statvfs(c.PARENT)
        elapsed = time.monotonic() - started
        entry_seconds = json.loads((c.LANE / "entry-timing.json").read_text())["seconds"]
        commands = (c.cleanup_command_seconds(entry_seconds) if hasattr(c, "cleanup_command_seconds") else
            sum(json.loads(p.read_text())["seconds"] for p in (c.LANE / "commands").glob("*/receipt.json")))
        total = commands + entry_seconds + elapsed + 30
        if hasattr(c,"validate_cleanup"):
            c.validate_cleanup(total)
        if total > 1200:
            raise ValueError("aggregate budget exceeded, preserve non-PASS disposition")
        receipt = dict(status="PASS_REGISTERED_INACTIVE_SCRATCH_CLEANUP", host_pid1="systemd",
            host_pids_checked=checked, busy_owners=busy, historical_files=len(historical),
            current_source_pins=len(entry["source_pins"]), current_evidence_files=len(current),
            protected_mismatches=[], reviewed_internal_fixture_symlinks=links, reviewed_fifos=special,
            removed_paths=[str(c.SCRATCH.relative_to(c.ROOT))], scratch_allocated_before=scratch_bytes,
            scratch_absent=not c.SCRATCH.exists(), before_free_bytes=before.f_bavail * before.f_frsize,
            after_free_bytes=after.f_bavail * after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail-before.f_bavail) * after.f_frsize,
            seconds=elapsed, command_seconds=commands, entry_seconds=entry_seconds,
            external_readonly_charge_seconds=30, aggregate_charged_seconds=total,
            terminal_resources=c.resources(), prior_intents=getattr(c, "INTENT_COUNT_BEFORE", 57),
            new_intents=len(list((c.LANE / "native-session-intents").glob("*.json"))),
            native_builds=0, network_requests=0, services_stopped=0, environments_removed=0)
        c.save(c.LANE / "cleanup.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
