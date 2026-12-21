"""Local read-only AG evidence check. Only the coordination snapshot and lock are written."""

import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import check

ROOT = Path(__file__).resolve().parents[2]
AG = ROOT.parent / "ag-audit-79-85"
BOARD = ROOT.parent / "ag-coordination-79-85"
ROUNDS = range(361, 376)
MIB = 1 << 20


def memory():
    mem = dict(
        line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines()
    )
    available = int(mem["MemAvailable"].split()[0]) * 1024
    total = int(mem["MemTotal"].split()[0]) * 1024
    slack = {}
    for name in ("build", "check", "probe"):
        node = Path("/sys/fs/cgroup/primus.slice") / f"primus-{name}.slice"
        if (
            node.exists()
            and "populated 1" in (node / "cgroup.events").read_text().splitlines()
        ):
            cap = int((node / "memory.max").read_text())
            used = int((node / "memory.current").read_text())
            slack[name] = max(0, cap - used)
    remaining = 27 * 1024 * MIB - (total - available + sum(slack.values()))
    return {
        "available_mib": available // MIB,
        "active_lane_headroom_mib": {k: (v + MIB - 1) // MIB for k, v in slack.items()},
        "remaining_under_27_gib_mib": remaining // MIB,
    }


def inspect(root, number):
    folder = root / ".maturin/ag-audit" / f"r{number}"
    attempts = sorted(folder.glob("attempt-[0-9][0-9][0-9]"))
    if not attempts:
        return {"status": "NOT_SUBMITTED"}
    latest = attempts[-1]
    result = {"attempt": latest.name}
    if not (latest / "sha256sums.txt").is_file():
        result["status"] = "UNSEALED"
        result["logs"] = sorted(p.name for p in latest.glob("*.exit"))
        return result
    packet = check(root, number, attempt=int(latest.name[-3:]))
    return {
        **result,
        **{k: packet[k] for k in ("status", "count", "kinds", "stems", "manifest")},
    }


def snapshot():
    rows = {}
    for number in ROUNDS:
        try:
            rows[str(number)] = inspect(AG, number)
        except Exception as exc:
            rows[str(number)] = {"status": "REVIEW", "error": type(exc).__name__}
    try:
        ram = memory()
    except (ValueError, KeyError, OSError):
        ram = None
    return {
        "utc": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(),
        "memory_estimate_only": ram,
        "rounds": rows,
    }


def watch():
    path = BOARD / "CODEX_STATUS_AG361_375.json"
    until = time.monotonic() + 6 * 3600
    with (BOARD / "CODEX_STATUS_AG361_375.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            result = snapshot()
            done = all(r["status"] == "PRELIMINARY" for r in result["rounds"].values())
            result["monitor"] = (
                "ALL_SUBMITTED"
                if done
                else ("TIME_LIMIT" if time.monotonic() >= until else "RUNNING")
            )
            temp = path.with_suffix(f".{os.getpid()}.tmp")
            with temp.open("x") as f:
                print(json.dumps(result, indent=2), file=f)
            temp.replace(path)
            if result["monitor"] != "RUNNING":
                return
            time.sleep(60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    if parser.parse_args().watch:
        watch()
    else:
        print(json.dumps(snapshot(), indent=2))
