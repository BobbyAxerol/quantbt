"""Prospective audit-V2 source/native qualification, with zero financial calls."""
from importlib.machinery import ModuleSpec
import json
from pathlib import Path
import subprocess
import sys
import time
from types import ModuleType

from . import qualify as q
from .controller_native.context import Context as Base, TOOLCHAIN, LIBPYTHON
from .controller_ingress_native import resources, spent as _spent

SOURCE_ORDER = ("pure", "architecture")
NATIVE_ORDER = ("rust-engine", "rust-dependents", "rust-ffi", "native-build", "stage", "surface", "architecture")
TESTS = (
    "tests/q12116/test_controller_audit_budget_v2.py",
    "tests/q12116/test_joint166_archive.py", "tests/q12116/test_joint166_request.py",
    "tests/q12116/test_controller_controls_output.py",
    "tests/tools/test_controller_native_surface.py",
    "tests/tools/test_joint166_qualify.py",
    "tests/q12116/test_joint_coordinator.py",
    "tests/q12116/test_ta_controller_contract.py",
    "tests/test_q121_financial_transport_contract.py",
)


class Context(Base):
    def __init__(self, mode="source", revision=1):
        super().__init__()
        if mode not in {"source", "native"} or type(revision) is not int or not 1 <= revision <= 9:
            raise ValueError("registered joint qualification mode/revision required")
        object.__setattr__(self, "mode", mode)
        object.__setattr__(self, "revision", revision)

    @property
    def lane(self):
        return self.root / f".maturin/q121-16-6/attempt-001/joint-audit-{self.mode}-{self.revision:02d}"

    @property
    def tests(self):
        reused = reuse(self)["nodes"] if self.mode == "source" and self.revision > 1 else ()
        return (*TESTS, *(arg for node in reused for arg in ("--deselect", node)))

    @property
    def audit_budget_v2(self):
        return True

    @property
    def order(self):
        return SOURCE_ORDER if self.mode == "source" else NATIVE_ORDER

    def rss_limit(self, _name):
        return (512 if self.mode == "source" else 2048) * 1024**2

    def command(self, name):
        if name not in self.order:
            raise ValueError("unregistered joint qualification command")
        if name in {"rust-engine", "rust-dependents", "rust-ffi", "native-build", "architecture"}:
            return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.joint166_qualify",
                self.mode, str(self.revision), "worker", name]


def verify(context):
    value = json.loads((context.lane / "seal.json").read_bytes())
    if value["commands"] != {name:context.command(name) for name in context.order}:
        raise ValueError("joint command roster drift")
    for name, sha in value["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("joint source/evidence drift: " + name)
    for name, sha in value["absolute_pins"].items():
        if q.digest(Path(name)) != sha:
            raise ValueError("joint toolchain drift: " + name)
    return value


def source_gate(context):
    source = Context("source", context.revision)
    entry = verify(source)
    for name in SOURCE_ORDER:
        receipt = json.loads((source.lane / "commands" / name / "receipt.json").read_bytes())
        if receipt["status"] != "PASS":
            raise ValueError("source qualification required before native build")
    return source, entry


def reuse(context):
    """One diagnosed fixture correction; all shared helpers remain identical."""
    corrections = {
        2:("archive", "test_capture_depth_limit_is_not_reset_by_child_delegation", 26),
        3:("archive", "test_raw_overflow_never_discards_prior_segment_or_marks_success", 72),
        4:("request", "_carry", 93),
        5:("request", "_carry", 93),
        6:("request", "test_unsupported_case_and_existing_ta_carry_cannot_enter_joint_scope", 206),
    }
    if context.revision not in corrections:
        raise ValueError("only diagnosed source successors are registered")
    import ast
    previous = Context("source", context.revision-1)
    old = json.loads((previous.lane / "seal.json").read_bytes())
    copies = {"tests/q12116/test_joint166_archive.py":"archive-tests-before.py",
              "tools/q121_runtime/joint166_qualify.py":"qualify-before.py"}
    if context.revision >= 4:
        copies["tests/q12116/test_joint166_request.py"] = "request-tests-before.py"
    for name, sha in old["pins"].items():
        path = previous.lane / copies[name] if name in copies else context.root / name
        if q.digest(path) != sha:
            raise ValueError("predecessor source custody changed: " + name)
    section, changed, expected_count = corrections[context.revision]
    def normalized(path):
        module = ast.parse(path.read_bytes())
        module.body = [node for node in module.body if getattr(node, "name", None) != changed]
        return ast.dump(module, include_attributes=False)
    test_path = f"tests/q12116/test_joint166_{section}.py"
    if normalized(context.root/test_path) != normalized(previous.lane/copies[test_path]):
        raise ValueError("unexpected shared fixture/helper changes prohibit node reuse")
    value = json.loads((previous.lane/"commands/pure/test-results.json").read_bytes())
    nodes = [*(old.get("reused") or {}).get("nodes", ()),
             *(row["nodeid"] for row in value["reports"]
               if row["when"] == "call" and row["outcome"] == "passed")]
    if len(nodes) != expected_count or len(set(nodes)) != len(nodes) or any(changed in node for node in nodes):
        raise ValueError("expected exact predecessor PASS nodes")
    if changed == "_carry" and any(node.startswith(test_path+"::") for node in nodes):
        raise ValueError("changed shared helper invalidates its entire test module")
    return dict(nodes=nodes, previous=str(previous.lane.relative_to(context.root)),
        copies={str((previous.lane/name).relative_to(context.root)):q.digest(previous.lane/name)
                for name in copies.values()},
        command_seconds=_spent(previous, permit_failure=True)+(old.get("reused") or {}).get("command_seconds", 0),
        reason="DIAGNOSED_ONE_TEST_FIX_HELPERS_AND_OTHER_TEST_FUNCTIONS_UNCHANGED")


def seal(context):
    if context.lane.exists():
        raise ValueError("fresh immutable joint lane required")
    source = source_gate(context)[0] if context.mode == "native" else None
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))],
                   cwd=context.root, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "pyproject.toml", "contracts/module_ownership.json",
        "tools/check_module_architecture.py", "docs/upgrades/q121-16/LONG_AUDIT_V2_AND_CHUNK_CONTRACT.md",
        "docs/upgrades/q121-16/JOINT_AUDIT_QUALIFICATION_ADMISSION.md"], cwd=context.root).decode().split("\0")
    pins = {n:q.digest(context.root/n) for n in names if n and (context.root/n).is_file()}
    reused = reuse(context) if context.mode == "source" and context.revision > 1 else None
    if reused is not None:
        pins.update(reused["copies"])
        previous = context.root/reused["previous"]
        for path in previous.rglob("*"):
            if path.is_file() and not path.is_relative_to(previous/"scratch"):
                pins[str(path.relative_to(context.root))] = q.digest(path)
    if source is not None:
        for path in source.lane.rglob("*"):
            if path.is_file() and not path.is_relative_to(source.lane / "scratch"):
                pins[str(path.relative_to(context.root))] = q.digest(path)
    library = context.root / ".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so"
    absolute = {str(p):q.digest(p) for p in (TOOLCHAIN/"cargo", TOOLCHAIN/"rustc", TOOLCHAIN/"rustdoc",
                LIBPYTHON, Path(context.python).resolve(), library)}
    before = source_resources(context, entry=True) if context.mode == "source" else resources(context, entry=True)
    start = time.time()
    deadline = start+(3600 if context.mode == "source" else 2700)
    if reused is not None:
        deadline = json.loads((context.root/reused["previous"]/"seal.json").read_bytes())["deadline"]
    context.lane.mkdir(parents=True)
    q.save(context.lane / "seal.json", dict(schema="quantbt.joint166.audit_qualification.v1",
        mode=context.mode, start=start, deadline=deadline,
        pins=pins, absolute_pins=absolute, commands={n:context.command(n) for n in context.order},
        tests=list(context.tests) if context.mode == "source" else [], resources=before,
        reused=reused,
        bootstrap_library=dict(path=str(library), sha256=q.digest(library)),
        limits=dict(command_seconds=600 if context.mode == "source" else 1800,
            command_max_seconds=180 if context.mode == "source" else 900,
            rss_bytes=context.rss_limit(None), scratch_bytes=(64*1024**2 if context.mode == "source" else 4*1024**3),
            retained_bytes=32*1024**2), python_financial_calls_authorized=0,
        cleanup_inventory=[str(p.relative_to(context.root)) for p in context.roots]))
    return dict(status="SEALED_NOT_EXECUTED", pins=len(pins), mode=context.mode)


def source_resources(context, *, entry=False):
    value = resources(context)
    if (value["scratch_bytes"] > 64*1024**2
            or entry and value["free_bytes"] < 5*1024**3+96*1024**2):
        raise ValueError("joint source resource guard")
    return value


def spent(context, *, permit_failure=False):
    own = _spent(context, permit_failure=permit_failure)
    if context.mode == "source" and context.revision > 1:
        own += reuse(context)["command_seconds"]
    return own


def remaining(context):
    value = verify(context)
    return min(value["limits"]["command_max_seconds"],
               value["limits"]["command_seconds"]-spent(context)-60,
               value["deadline"]-time.time()-60)


def configure(context):
    from .controller_native import run
    run.ORDER, run.WITNESSES = context.order, ()
    run.verify, run.spent, run.available_seconds = verify, spent, remaining
    run.resources = source_resources if context.mode == "source" else resources
    return run


def worker(context, name):
    verify(context)
    if name == "pure":
        from .packet_native.worker import pure
        for suffix in ("", "core", "contracts", "backends", "viz", "diagnostics", "diagnostics.apf",
                       "mode5", "mode5.diagnostics", "mode5.dossier", "optimization", "metrics"):
            module_name = "quantbt" + ("."+suffix if suffix else "")
            module = ModuleType(module_name)
            module.__path__ = [str(context.root/"src/quantbt"/suffix.replace(".", "/"))]
            module.__package__ = module_name
            module.__spec__ = ModuleSpec(module_name, loader=None, is_package=True)
            sys.modules[module_name] = module
        return pure(context)
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.lane/"commands/native-build/receipt.json", receipt_path=context.candidate,
            target=context.roots[2], wheel_directory=context.wheels, require_output_seal=True,
            python=context.python, scope="AUDIT_BUDGET_V2_NOT_LONG_FINANCIAL_ACCEPTANCE")
        return 0
    if name == "surface":
        from .controller_native.worker import surface
        return surface(context)
    raise ValueError("unregistered zero-account joint worker")


if __name__ == "__main__":
    context = Context(sys.argv[1], int(sys.argv[2]))
    if sys.argv[3] == "worker":
        raise SystemExit(worker(context, sys.argv[4]))
    if sys.argv[3] == "seal":
        result = seal(context)
    elif sys.argv[3] == "cleanup":
        from .controller_native.cleanup import cleanup
        result = cleanup(context, verify_seal=verify,
            resource_state=source_resources if context.mode == "source" else resources, debit=spent)
    else:
        result = configure(context).run(sys.argv[3], context)
    print(json.dumps(result, sort_keys=True), flush=True)
    raise SystemExit(result["status"].startswith("FAIL"))
