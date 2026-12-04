"""Bind direct owner approval to the unchanged exact historical dedup plan."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

from . import carry167_capacity_lane as base
from . import carry167_capacity_recovery as old
from . import qualify as q
from .carry167_immutable_dedup import execute, opened
from .owner import runtime_owner

ROOT = base.ROOT
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-capacity-recovery-01"
COLD = OLD.with_name("carry-metadata-cold-01")
LANE = OLD.with_name("carry-dedup-approved-04")
ADMISSION = "docs/upgrades/q121-16/CARRY_DEDUP_APPROVED_EXECUTION.md"
TEST = "tests/q12116/test_carry167_dedup_approved.py"
PLAN_SHA = "8c9e4fd5c6584680b4ac2860942c1d32b12cad7e2c4536295111ab79b05781c1"
APPROVAL = "call_cc330086a9864904895386b4504ed855"


class Context(base.Context):
    @property
    def lane(self): return LANE


def qualified_plan(plan, actual_sha):
    if (actual_sha != PLAN_SHA or len(plan["groups"]) != 429
            or sum(len(g["paths"]) for g in plan["groups"]) != 2611
            or plan["potential_allocated_savings_bytes"] != 3024433152
            or plan["roots"] != [str(ROOT / n) for n in base.TARGETS]):
        raise ValueError("exact owner-approved429group plan required")
    return plan


def source_pins():
    base.TESTS = (TEST, "tests/q12116/test_carry167_immutable_dedup.py")
    base.ADMISSION = ADMISSION
    original = json.loads((OLD / "seal.json").read_bytes())
    pins = base.source_inventory(base.Context())
    for name, expected in original["pins"].items():
        if (ROOT / name).is_symlink() or streamed_digest(ROOT / name) != expected:
            raise ValueError("old protected source/dependency drift: " + name)
        pins[name] = expected
    for name in ("plan.json", "operation-authority.json", "commands/pure/receipt.json",
                 "commands/pure/custody.json", "commands/architecture/receipt.json",
                 "commands/architecture/custody.json", "commands/plan/receipt.json",
                 "commands/plan/custody.json", "operation-disposition.json"):
        path = OLD / name
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    wheel = ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-public-01/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
    expected = "1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0"
    if q.digest(wheel) != expected: raise ValueError("exact native artifact drift")
    pins[str(wheel.relative_to(ROOT))] = expected
    return pins


def streamed_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def debit():
    rows = [json.loads(p.read_bytes())["wall_seconds"] for p in COLD.glob("commands/*/custody.json")]
    rows += [json.loads((COLD / "cleanup/receipt.json").read_bytes())["wall_seconds"]]
    return 386.081520498 + sum(rows) + 100


def state():
    base.LIMITS = old.LIMITS
    value = base.resources(Context())
    value["combined_retained_bytes"] = base.retained_allocation((OLD, COLD, LANE,
        *(OLD.with_name("carry-dedup-approved-" + n) for n in ("01", "02", "03")),
        OLD.with_name("carry-dedup-resource-diagnostic-01")))
    value["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if (value["combined_retained_bytes"] > 32 * 1024**2
            or value["process_peak_rss_bytes"] > 512 * 1024**2):
        path = LANE / "resource-guard-failure.json"
        if LANE.exists() and not path.exists(): q.save(path, value)
        raise ValueError("approved dedup retained/RSS guard")
    return value


def seal():
    if LANE.exists() or time.time() + 360 >= old.DEADLINE or debit() + 420 >= 1200:
        raise ValueError("fresh unexpired approved execution budget required")
    plan = qualified_plan(json.loads((OLD / "plan.json").read_bytes()), q.digest(OLD / "plan.json"))
    pins = source_pins()
    for name in ("pure", "architecture", "plan"):
        out = OLD / "commands" / name
        receipt, custody = (json.loads((out / n).read_bytes()) for n in ("receipt.json", "custody.json"))
        if (receipt["status"] != "PASS" or custody["status"] != "PASS"
                or custody["controller_receipt_sha256"] != q.digest(out / "receipt.json")):
            raise ValueError("original source/plan qualification required")
    before = state()
    LANE.mkdir()
    q.save(LANE / "seal.json", dict(pins=pins, approval_question_id=APPROVAL, plan_sha256=PLAN_SHA,
        groups=len(plan["groups"]), prior_debit_seconds=debit(), deadline=old.DEADLINE,
        before=before, financial_calls_authorized=0, cleanup_inventory=[]))
    return dict(status="SEALED_EXACT_OWNER_APPROVAL", pins=len(pins), resources=before)


def run():
    from .cleanup import host_owners
    from .joint166_source_boundary import SourceExecutionBoundary
    from .packet_a_source import NoNative, no_runtime_io
    sealed = json.loads((LANE / "seal.json").read_bytes())
    if (source_pins() != sealed["pins"] or sealed["deadline"] != old.DEADLINE
            or sealed["approval_question_id"] != APPROVAL or (LANE / "entry.json").exists()
            or time.time() + 330 >= old.DEADLINE or debit() + 330 >= 1200):
        raise ValueError("approved execution seal/debit drift or duplicate intent")
    plan = qualified_plan(json.loads((OLD / "plan.json").read_bytes()), q.digest(OLD / "plan.json"))
    # Both fresh qualification outputs are immutable inputs to the actual intent.
    for name in ("qualification.json", "architecture.json"):
        if json.loads((LANE / name).read_bytes())["status"] != "PASS":
            raise ValueError("fresh successor gates required")
    started = time.monotonic()
    q.save(LANE / "entry.json", dict(started_at=time.time(), prior_debit_seconds=debit(),
        plan_sha256=PLAN_SHA, approval_question_id=APPROVAL, source_seal_sha256=q.digest(LANE / "seal.json"),
        qualification={n: q.digest(LANE / n) for n in ("qualification.json", "architecture.json")}))
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-approved-evidence-dedup",
                       command="exact429groups immutable historical dedup"):
        checked, busy = host_owners(tuple(ROOT / n for n in base.TARGETS))
        q.save(LANE / "host-preflight.json", dict(host_pids_checked=checked, busy_pids=busy))
        if busy: raise ValueError("historical evidence has active host owner")
        before = state()
        boundary, native = SourceExecutionBoundary(), NoNative()
        sys.meta_path[:0] = [native, boundary]
        sys.addaudithook(no_runtime_io)
        with (LANE / "events.jsonl").open("x") as stream:
            def emit(row):
                stream.write(json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
                if stream.tell() > 16 * 1024**2: raise ValueError("full journal cap; prefix retained")
            result = execute(plan, emit=emit, deadline=time.monotonic() + 240)
        q.save(LANE / "operation-result.json", result)
        if result["status"] != "PASS_IMMUTABLE_EVIDENCE_DEDUP":
            raise ValueError("incomplete operation; no retry and full prefix retained")
        for group in plan["groups"]:
            for path in group["paths"]:
                with opened(path) as (fd, _, _):
                    if os.fstat(fd).st_size != group["size_bytes"]:
                        raise ValueError("published path size differs")
            if q.digest(Path(group["canonical_path"])) != group["sha256"]:
                raise ValueError("independent final canonical hash differs")
        boundary.verify_loaded()
        if native.denied or boundary.denied: raise ValueError("no-finance boundary violated")
        for name, expected in sealed["pins"].items():
            if streamed_digest(ROOT / name) != expected: raise ValueError("protected pin changed: " + name)
        after = state()
        result.update(resources_before=before, resources_after=after,
            observed_free_delta_bytes=after["free_bytes"] - before["free_bytes"],
            protected_pins_verified=len(sealed["pins"]), host_pids_checked=checked,
            wall_seconds=time.monotonic() - started, source_artifacts_preserved=True)
        q.save(LANE / "receipt.json", result)
    return result


if __name__ == "__main__":
    print(json.dumps(seal() if sys.argv[1:] == ["seal"] else run(), sort_keys=True), flush=True)
