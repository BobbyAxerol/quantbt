"""Narrow pure telemetry import recovery; original collection error is retained."""
import hashlib
import json
import sys
import time
from types import SimpleNamespace

from . import carry167_live_capture_lane as original, qualify as q
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent
from .final166_visual_lane import verify

ROOT, PARENT = original.ROOT, original.Context().lane
MODULE = "tools/q121_runtime/carry167_live_capture_lane.py"
TEST = "tests/q12116/test_carry167_study_capture.py"
RECOVERY = "docs/upgrades/q121-16/CARRY_CAPTURE_IMPORT_SUCCESSOR.md"
base_resources = original.resources


class Context(original.Context):
    @property
    def lane(self): return PARENT.with_name("carry-live-capture-source-02")
    def command(self, name):
        if name not in original.ORDER: raise ValueError("registered capture import successor required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_live_capture_successor", "worker", name]


def preserve():
    verify(original.Context())
    q.save(PARENT / "import-source-preimages.json", {n: dict(text=(ROOT / n).read_text(), sha256=q.digest(ROOT / n))
        for n in (MODULE, TEST)})
    return dict(status="PRESERVED_CAPTURE_IMPORT_PREIMAGES")


def prior():
    parent = json.loads((PARENT / "seal.json").read_bytes())
    images = json.loads((PARENT / "import-source-preimages.json").read_bytes())
    for name, row in images.items():
        if row["sha256"] != parent["pins"][name] or hashlib.sha256(row["text"].encode()).hexdigest() != row["sha256"]:
            raise ValueError("capture import preimage differs")
    for name, sha in parent["pins"].items():
        if name not in (MODULE, TEST) and q.digest(ROOT / name) != sha:
            raise ValueError("change outside pure import harness/tests: " + name)
    receipt = json.loads((PARENT / "commands/pure/receipt.json").read_bytes())
    if receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"] or q.digest(PARENT / "commands/pure/command.log") != receipt["log_sha256"]:
        raise ValueError("exact collection failure required")


def spent(context, *, permit_failure=False):
    return lane_spent(SimpleNamespace(lane=PARENT), permit_failure=True) + lane_spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = base_resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PARENT / "scratch")
    value["retained_bytes"] += q.retained_bytes(PARENT)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined capture import resources exceeded")
    return value


def seal(context, *, writers_done=False):
    prior()
    if json.loads((PARENT / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("original capture cleanup required")
    original.resources = resources
    value = original.seal(context, writers_done=writers_done)
    pins = {str(p.relative_to(ROOT)): q.digest(p) for p in PARENT.rglob("*")
        if p.is_file() and not p.is_relative_to(PARENT / "scratch")}
    pins[RECOVERY] = q.digest(ROOT / RECOVERY)
    q.save(context.lane / "prior.json", dict(pins=pins, reused_nodes=0, original_failure_retained=True))
    return value


def checked(context):
    value = verify(context)
    for name, sha in json.loads((context.lane / "prior.json").read_bytes())["pins"].items():
        if q.digest(ROOT / name) != sha: raise ValueError("capture original failure evidence changed")
    prior()
    return value


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "preserve": value = preserve()
    elif name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker":
        checked(context)
        raise SystemExit(original.worker(context, sys.argv[2]))
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=checked, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = context.order, (), checked, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, checked(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
