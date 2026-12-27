"""Read-only estimates for QuantBT jobs. Does not attach, queue or change a process."""

from datetime import datetime, timezone
import json
from pathlib import Path

GIB = 1 << 30
ROOT = Path("/sys/fs/cgroup/primus.slice")
CAPS = {"build": 8, "check": 6, "probe": 1}


def installed_need(lane, unused):
    """Memory branch of primus-build fc33cc97, without lock, OOM and PSI checks."""
    if lane in unused:
        return None
    if lane == "probe":
        reserve = 8 if len(unused) == 2 else 4
    elif unused.keys() - {"probe"}:
        reserve = 8
    elif lane == "check":
        reserve = 8
    else:
        return (12 if unused else 6) * GIB + sum(unused.values())
    return (reserve + CAPS[lane]) * GIB + sum(unused.values())


def estimate(total, available, active):
    if not 0 <= available <= total:
        raise ValueError("invalid memory snapshot")
    unused = {}
    outstanding = 0
    for lane, data in active.items():
        hard = CAPS[lane] * GIB
        current, anon = data["current"], data["anon"]
        if min(current, anon) < 0 or current > hard:
            raise ValueError("inconsistent lane counters")
        unused[lane] = hard - current
        # Only credit anonymous usage. File cache may be in MemAvailable.
        outstanding += hard - min(current, anon)
    committed = total - available + outstanding
    options = {}
    for cap in (27, 28):
        reserve = max(total - cap * GIB, 3 * GIB)
        room = available - outstanding - reserve
        options[str(cap)] = {
            "reserve": reserve,
            "room": room,
            "projected_spare": {
                name: None if lane in active else room - size * GIB
                for name, lane, size in (
                    ("check", "check", 6),
                    ("check_small_proposed", "check", 1),
                    ("probe", "probe", 1),
                )
            },
        }
    return {
        "installed_need": {lane: installed_need(lane, unused) for lane in CAPS},
        "committed_estimate": committed,
        "options": options,
    }


def snapshot():
    active = {}
    for path in ROOT.iterdir():
        if (
            not path.is_dir()
            or "populated 1" not in (path / "cgroup.events").read_text().splitlines()
        ):
            continue
        lane = path.name.removeprefix("primus-").removesuffix(".slice")
        if (
            lane not in CAPS
            or int((path / "memory.max").read_text()) != CAPS[lane] * GIB
        ):
            raise ValueError(f"unexpected active slice {path.name}")
        stats = dict(
            line.split() for line in (path / "memory.stat").read_text().splitlines()
        )
        active[lane] = {
            "current": int((path / "memory.current").read_text()),
            "anon": int(stats["anon"]),
        }
    mem = dict(
        line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines()
    )
    total, available = [
        int(mem[key].split()[0]) * 1024 for key in ("MemTotal", "MemAvailable")
    ]
    return {
        "utc": datetime.now(timezone.utc).isoformat(),
        "total": total,
        "available": available,
        "active": active,
        "units": "bytes",
        **estimate(total, available, active),
    }


if __name__ == "__main__":
    print(json.dumps(snapshot(), indent=2))
