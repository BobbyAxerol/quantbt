"""One-shot guarded whole-metadata cold witness, no financial authority."""
from datetime import datetime, timezone
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from tools.q121_runtime import carry167_capacity_lane as base
from tools.q121_runtime import carry167_capacity_recovery as controller
from tools.q121_runtime import qualify as q

ROOT = base.ROOT
ADMISSION = "docs/upgrades/q121-16/CARRY_WHOLE_METADATA_ADMISSION.md"
HELPERS = ("tests/q12116/carry167_whole_metadata_runner.py",
    "tests/q12116/carry167_whole_metadata_fixture.py", "tests/q12116/carry167_whole_metadata_cold.py")
TEST_FILES = ("tests/q12116/test_carry167_whole_metadata.py",
    "tests/q12116/test_carry167_study_provenance.py")
TESTS = TEST_FILES
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-whole-metadata-01"
PREVIOUS = OLD.with_name("carry-whole-metadata-02")
LATEST = OLD.with_name("carry-whole-metadata-03")
RECOVERY = "docs/upgrades/q121-16/CARRY_WHOLE_METADATA_FIXTURE_SUCCESSOR.md"
COLD_RECOVERY = "docs/upgrades/q121-16/CARRY_WHOLE_METADATA_COLD_RECOVERY.md"
PROFILE_RECOVERY = "docs/upgrades/q121-16/CARRY_WHOLE_METADATA_PROFILE_SUCCESSOR.md"
ORDER = ("pure", "architecture", "public-export", "public-readback",
    "unavailable-export", "unavailable-readback")
DEADLINE = datetime(2026, 11, 16, 3, 29, 36, tzinfo=timezone.utc).timestamp()
LIMITS = dict(base.LIMITS, command_seconds=3600, pure_seconds=540, retained_bytes=64 * 1024**2,
    **{name + "_seconds":540 for name in ORDER[2:]})
_source_inventory = base.source_inventory
_resources, _spent = base.resources, base.spent
FORBIDDEN_CALLS = frozenset({"backtest", "simulate", "optimize_params", "execute_window", "execute_financial_window",
    "run_financial_replay", "run_native_financial_orders", "run_native_financial_replay",
    "full_report", "render_domain_view"})


def profile_guard(frame, event, denied):
    if event != "call": return
    function = frame.f_code.co_name
    if function not in FORBIDDEN_CALLS and function != "fit": return
    module = frame.f_globals.get("__name__", "")
    if module.startswith("quantbt.") and (function in FORBIDDEN_CALLS or ".meta_selection.model" in module):
        denied.append(module + "." + function)
        raise ValueError("whole-metadata cold cannot execute finance/search/fit")


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-whole-metadata-04"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def source_pure_timeout(self): return LIMITS["pure_seconds"]
    def command(self, name):
        if name not in ORDER: raise ValueError("exact whole-metadata command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tests.q12116.carry167_whole_metadata_runner", "worker", name]


def source_inventory(context):
    pins = _source_inventory(context)
    for name in (*HELPERS, *TEST_FILES, RECOVERY, COLD_RECOVERY, PROFILE_RECOVERY): pins[name] = q.digest(context.root / name)
    return pins


def source_reuse_before_profile():
    seal = json.loads((PREVIOUS / "seal.json").read_bytes())
    images = json.loads((PREVIOUS / "cold-successor-preimages.json").read_bytes())
    test, runner = TEST_FILES[0], HELPERS[0]
    if set(images) != {test, *HELPERS}: raise ValueError("four exact source preimages required")
    for name, image in images.items():
        if image["sha256"] != seal["source_pins"][name] or hashlib.sha256(image["utf8"].encode()).hexdigest() != image["sha256"]:
            raise ValueError("original source preimage changed")
    profile_images = json.loads((LATEST / "profile-successor-preimages.json").read_bytes())
    before, after = ast.parse(images[test]["utf8"]), ast.parse(profile_images[test]["utf8"])
    if (len(after.body) != len(before.body) + 3 or not all(isinstance(n, ast.FunctionDef)
            and n.name.startswith("test_") for n in after.body[len(before.body):])
            or [ast.dump(n, include_attributes=False) for n in before.body] !=
                [ast.dump(n, include_attributes=False) for n in after.body[:len(before.body)]]):
        raise ValueError("only three appended cold-oracle tests are permitted")
    first_images = json.loads((OLD / "source-successor-preimages.json").read_bytes())
    for tree in (first := ast.parse(first_images[test]["utf8"]), intermediate := ast.parse(images[test]["utf8"])):
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "test_nested_metadata_column_not_raw_codec_node_count":
                node.body = [ast.Pass()]
    if ast.dump(first, include_attributes=False) != ast.dump(intermediate, include_attributes=False):
        raise ValueError("original17node source transition differs")
    before, after = ast.parse(images[HELPERS[1]]["utf8"]), ast.parse((ROOT / HELPERS[1]).read_bytes())
    for tree in (before, after):
        tree.body = [n for n in tree.body if not isinstance(n, ast.FunctionDef) or n.name != "live_meta"]
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "public_shape": node.body = [ast.Pass()]
    if ast.dump(before, include_attributes=False) != ast.dump(after, include_attributes=False):
        raise ValueError("typed work fixture/global dependencies changed")
    for name, digest in seal["pins"].items():
        if name not in images and q.digest(ROOT / name) != digest:
            raise ValueError("unchanged source/dependency differs: " + name)
    passed = []
    for folder, count in ((OLD, 17), (PREVIOUS, 38)):
        result = json.loads((folder / "commands/pure/test-results.json").read_bytes())
        if result["collection_errors"] or result["boundary_denials"]:
            raise ValueError("source collection/boundary failure cannot be reused")
        complete = []
        for node in result["collected"]:
            reports = [r for r in result["reports"] if r["nodeid"] == node]
            if len(reports) == 3 and all(r["outcome"] == "passed" for r in reports): complete.append(node)
        if len(complete) != count: raise ValueError("exact original complete source node triples required")
        passed += complete
    if len(set(passed)) != 55: raise ValueError("exact55distinct verified nodes required")
    remaining = tuple(test + "::" + name for name in (
        "test_expected_sparse_rows_normalize_only_missing_cells_to_null",
        "test_sparse_expected_digest_does_not_accept_lost_or_changed_data",
        "test_live_authored_stages_publish_original_tap_tables_without_fit"))
    return dict(passed_node_ids=passed, remaining_node_ids=remaining)


def reuse():
    result = source_reuse_before_profile()
    seal = json.loads((LATEST / "seal.json").read_bytes())
    images = json.loads((LATEST / "profile-successor-preimages.json").read_bytes())
    test, runner = TEST_FILES[0], HELPERS[0]
    if set(images) != {test, runner}: raise ValueError("two exact profile preimages required")
    for name, image in images.items():
        if image["sha256"] != seal["source_pins"][name] or hashlib.sha256(image["utf8"].encode()).hexdigest() != image["sha256"]:
            raise ValueError("profile preimage differs")
    before, after = ast.parse(images[test]["utf8"]), ast.parse((ROOT / test).read_bytes())
    if (len(after.body) != len(before.body) + 2 or not all(isinstance(n, ast.FunctionDef)
            and n.name.startswith("test_profile_") for n in after.body[len(before.body):])
            or [ast.dump(n, include_attributes=False) for n in before.body] !=
                [ast.dump(n, include_attributes=False) for n in after.body[:len(before.body)]]):
        raise ValueError("only two appended profile-equivalence tests permitted")
    for name, digest in seal["pins"].items():
        if name not in images and q.digest(ROOT / name) != digest:
            raise ValueError("unchanged profile dependency differs: " + name)
    reports = json.loads((LATEST / "commands/pure/test-results.json").read_bytes())
    if reports["nonpass"] or reports["collection_errors"] or reports["boundary_denials"] or len(reports["collected"]) != 5:
        raise ValueError("exact five current cold-oracle node PASS required")
    if len(reports["reports"]) != 15: raise ValueError("complete current source node triples required")
    result["passed_node_ids"] += reports["collected"]
    closed = LATEST / "commands/closed-readback"
    receipt, custody = (json.loads((closed / n).read_bytes()) for n in ("receipt.json", "custody.json"))
    if receipt["status"] != "PASS" or custody["status"] != "PASS" or custody["controller_receipt_sha256"] != q.digest(closed / "receipt.json"):
        raise ValueError("completed original closed readback required")
    if len(set(result["passed_node_ids"])) != 60: raise ValueError("exact60distinct valid source nodes required")
    result["remaining_node_ids"] = tuple(test + "::" + name for name in (
        "test_profile_denial_matches_registered_predicate", "test_profile_fast_path_skips_unrelated_frame_fields"))
    return result


def spent(context, *, permit_failure=False):
    seconds = 0.
    for folder in (OLD, PREVIOUS, LATEST):
        for path in folder.glob("commands/*/custody.json"):
            row = json.loads(path.read_bytes())
            if row["controller_receipt_sha256"] != q.digest(path.with_name("receipt.json")):
                raise ValueError("old command debit changed")
            seconds += row["wall_seconds"]
        cleanup = json.loads((folder / "cleanup/receipt.json").read_bytes())
        if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP": raise ValueError("old host cleanup required")
        seconds += cleanup["wall_seconds"]
    return seconds + _spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    result = _resources(context, entry=entry)
    result["combined_retained_bytes"] = base.retained_allocation((OLD, PREVIOUS, LATEST, context.lane))
    if result["combined_retained_bytes"] > LIMITS["retained_bytes"]:
        raise ValueError("combined whole-metadata retained cap")
    return result


def configure():
    global TESTS
    TESTS = tuple(reuse()["remaining_node_ids"])
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.DEADLINE, controller.LIMITS = DEADLINE, LIMITS
    controller.configure()
    base.source_inventory = source_inventory
    base.resources, base.spent = resources, spent


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 120 >= DEADLINE:
        raise ValueError("fresh whole-metadata lane and finished writers required")
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    source, dependencies = source_inventory(context), base.python_dependencies()
    if not all(name in source for name in (*TEST_FILES, *HELPERS, ADMISSION, RECOVERY, COLD_RECOVERY, PROFILE_RECOVERY)):
        raise ValueError("complete exact source/cold roster required")
    pins = {**source, **dependencies["pins"]}
    old = ROOT / ".maturin/q121-16-3/attempt-001/public-study-carry-mode4-v3"
    manifest = json.loads((old / "archive.json").read_bytes())
    if q.digest(old / "archive.json") != "7082dabdad9731d1d5f7ef6ad59505a6e02abd027279d9e3b3fb4877b0fd86fc":
        raise ValueError("exact original metadata manifest required")
    paths = [old / "archive.json"] + [old / "evidence" / row["file"]
        for row in manifest["chunks"].values() if row["table"] == "meta_task_revisions"]
    if len(paths) != 29: raise ValueError("exact28retained metadata inputs required")
    for path in paths: pins[str(path.relative_to(ROOT))] = q.digest(path)
    for folder in (OLD, PREVIOUS, LATEST):
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder / "scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    before = base.resources(context, entry=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.whole_metadata_lane.v1",
        pins=pins, source_pins=source, tests=TESTS, commands={name:context.command(name) for name in ORDER},
        deadline=DEADLINE, limits=LIMITS, all_writers_done=True, resources=before,
        financial_calls_authorized=0, original_metadata_inputs=len(paths),
        reused=tuple(reuse()["passed_node_ids"]), prior_command_seconds=spent(context, permit_failure=True),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_WHOLE_METADATA_NO_FINANCE", pins=len(pins), resources=before)


def worker(context, name):
    controller.verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in set(ORDER) - {"architecture"} or (out / "receipt.json").exists()
            or time.time() >= DEADLINE or entry["command"] != context.command(name)
            or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live admitted zero-account whole-metadata worker required")
    from tools.q121_runtime.joint166_full_inputs import isolated_packages
    from tools.q121_runtime.joint166_source_boundary import SourceExecutionBoundary, execution_name
    from tools.q121_runtime.packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    isolated_packages(ROOT)
    allowed = {"quantbt.walkforward", "quantbt.backends._financial_callback", "quantbt.backends.financial_wfo_policy"}
    def permitted(name): return name in allowed or name.startswith("quantbt.optimization.")
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if permitted(fullname) else super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for key, module in tuple(sys.modules.items()):
                if execution_name(key) and not permitted(key) and getattr(module, "__file__", None):
                    raise ValueError("unexpected whole-metadata execution import: " + key)
    native, execution, denied = NoNative(), Boundary(), []
    sys.meta_path[:0] = [native, execution]
    def guard(frame, event, arg):
        profile_guard(frame, event, denied)
    sys.setprofile(guard)
    try:
        import numpy
        import numba
        sys.addaudithook(no_runtime_io)
        if name == "pure":
            from tools.q121_runtime.packet_native.worker import pure
            return pure(context)
        from .carry167_whole_metadata_cold import publish_case, verify_case
        case = ("closed-work" if name.startswith("closed-") else
            "open-public-history" if name.startswith("public-") else "unavailable-work")
        (publish_case if name.endswith("-export") else verify_case)(context, case)
        return 0
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, execution=execution.denied,
            io=IO_DENIALS, execution_calls=denied, financial_invocations=0, optimizer_proposals=0, model_fits=0))
        if native.denied or execution.denied or IO_DENIALS or denied:
            raise ValueError("whole-metadata cold boundary violated")


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "worker": return worker(context, sys.argv[2])
    if name == "seal": result = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup": result = base.cleanup(context)
    else: result = base.run(context, name)
    print(json.dumps({k:v for k,v in result.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    return int(result["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
