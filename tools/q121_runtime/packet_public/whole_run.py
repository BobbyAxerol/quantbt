"""Finite continuation of the existing save-first source-only harness."""
import json
import subprocess
import sys
from types import SimpleNamespace

from . import preparation as p
from .roster import verify_artifact_source

OLD = tuple(p.ORIGINAL_LANE.with_name(f"packet-a-public-preparation-{i:02d}") for i in (1, 2, 3))
LANE = p.ORIGINAL_LANE.with_name("packet-a-whole-cold-01")
# Reuse the same clock/resource/custody implementation, never runtime logic.
p.LANE, p.SCRATCH = LANE, LANE/"scratch"
p.TESTS = ("tests/tools/test_packet_whole_cold.py",)
p.GENERATION = "variable-successor"
p.all_lanes = lambda: (*OLD, LANE)
p.__spec__ = SimpleNamespace(name=__spec__.name)


def seal():
    from .requests import ROOT
    parent = json.loads((OLD[-1]/"entry.json").read_bytes())
    for name, expected in parent["pins"].items():
        if p.q.digest(ROOT/name) != expected:
            raise ValueError("prior source changed: " + name)
    if LANE.exists():
        raise ValueError("create-only continuation")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    pins = dict(parent["pins"])
    for lane in OLD:
        for path in lane.rglob("*"):
            if path.is_file():
                pins[str(path.relative_to(ROOT))] = p.q.digest(path)
    for name in ("tools/q121_runtime/packet_public/whole_golden.py",
                 "tools/q121_runtime/packet_public/whole_cold.py",
                 "tools/q121_runtime/packet_public/whole_run.py", *p.TESTS,
                 "docs/upgrades/q121-16-5/PACKET_A_WHOLE_COLD_REGISTRATION.md"):
        pins[name] = p.q.digest(ROOT/name)
    LANE.mkdir()
    p.save(LANE/"entry.json", dict(pins=pins, authority=verify_artifact_source(),
        source_only=True, tests=p.TESTS, recovery=dict(reused=[]),
        started_at=p.START, deadline=p.DEADLINE, prior_costs=p.receipts(),
        resources=p.resources(full=True)))
    return dict(status="SEALED_SOURCE_ONLY", pins=len(pins))


if __name__ == "__main__":
    action = sys.argv[1]
    result = (seal() if action == "seal" else p.worker(sys.argv[2]) if action == "worker"
              else p.cleanup() if action == "cleanup" else p.command(action))
    if type(result) is dict:
        print(json.dumps(result, sort_keys=True))
    else:
        raise SystemExit(result)
