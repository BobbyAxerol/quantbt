"""Approved finite AST matcher successor; original source lane is immutable."""
import argparse
import ast
import json
import os
import signal
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET

from . import wfo_source_driver as base
from .campaign164_store import write_file

OLD = base.PHASE / "wfo-source-01"
CHANGED = ("tools/q121_runtime/runtime_wfo_bounds.py", "tests/tools/test_runtime_wfo_bounds.py")
NEW = ("tools/q121_runtime/wfo_ast_driver.py", "docs/upgrades/q121-16/WFO_AST_SUCCESSOR_REGISTRATION.md",
       "tests/tools/test_wfo_ast_driver.py")
base.START, base.DEADLINE = 1794589421, 1794590321
base.LANE = base.PHASE / "wfo-ast-01"
base.SCRATCH = base.PHASE / "scratch/wfo-ast-01"
base.TIMEOUT = dict(collect=10, pure=20, analyze=10, architecture=10, guards=10, final_architecture=10)
base.TESTS = tuple(CHANGED[1] + "::" + name for name in (
    "test_actual_source_ast_report_is_private_json_and_never_complete",
    "test_module_has_no_production_imports_or_execution_entrypoint",
    "test_market_array_chain_positive", "test_market_array_chain_rejects_disconnected_sources"))
original_resources = base.resources


def resources():
    state = original_resources()
    state["retained_bytes"] += base.scratch_allocated(OLD)
    if state["retained_bytes"] > 64 * 1024**2:
        raise ValueError("COMBINED_SUCCESSOR_RETENTION")
    return state


def prepare():
    resources()
    if base.LANE.exists() or base.SCRATCH.exists():
        raise ValueError("CREATE_ONLY_NO_RETRY")
    previous = json.loads((OLD / "commands/pure/intent.json").read_bytes())["pins"]
    if any(base.digest(base.ROOT / n) != h for n, h in previous.items()):
        raise ValueError("PREDECESSOR_SOURCE_CHANGED_BEFORE_CUSTODY")
    base.LANE.mkdir(); base.SCRATCH.mkdir()
    for name in CHANGED:
        write_file(base.LANE, "original-" + name.split("/")[-1], (base.ROOT / name).read_bytes())
    base.save(base.LANE / "registration.json", dict(start=base.START, deadline=base.DEADLINE,
        prior_pins=previous, resources=resources(), no_finance=True,
        inputs={str(p): base.digest(p) for p in (OLD / "pure-junit.xml", OLD / "commands/pure/receipt.json")},
        cleanup_inventory=[str(base.SCRATCH)]))
    return dict(status="PRESERVED_SOURCE_ONLY", financial_calls=0)


def pins():
    registration = json.loads((base.LANE / "registration.json").read_bytes())
    previous = dict(registration["prior_pins"])
    for name in CHANGED:
        previous.pop(name)
    if any(base.digest(base.ROOT / n) != h for n, h in previous.items()):
        raise ValueError("UNRELATED_SOURCE_CHANGED")
    if any(base.digest(base.Path(p)) != h for p, h in registration["inputs"].items()):
        raise ValueError("PREDECESSOR_RECEIPT_CHANGED")
    previous.update({n: base.digest(base.ROOT / n) for n in (*CHANGED, *NEW)})
    return previous


def reuse():
    before = ast.parse((base.LANE / "original-runtime_wfo_bounds.py").read_bytes())
    after = ast.parse((base.ROOT / CHANGED[0]).read_bytes())
    current = {n.name: ast.dump(n) for n in after.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for node in before.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name != "analyze":
            if current.get(node.name) != ast.dump(node):
                raise ValueError("REUSED_HELPER_CHANGED: " + node.name)
    old_test = ast.parse((base.LANE / "original-test_runtime_wfo_bounds.py").read_bytes())
    new_test = ast.parse((base.ROOT / CHANGED[1]).read_bytes())
    tests = {n.name: ast.dump(n) for n in new_test.body if isinstance(n, ast.FunctionDef)}
    for node in old_test.body:
        if isinstance(node, ast.FunctionDef) and tests.get(node.name) != ast.dump(node):
            raise ValueError("HISTORICAL_TEST_CHANGED")
    records = []
    for node in ET.parse(OLD / "pure-junit.xml").getroot().iter("testcase"):
        if node.find("failure") is not None or node.find("error") is not None or node.find("skipped") is not None:
            continue
        if node.get("name") == "test_module_has_no_production_imports_or_execution_entrypoint":
            continue
        records.append(dict(classname=node.get("classname"), name=node.get("name"), status="REUSED_PASS_NOT_RERUN"))
    if len(records) != 83:
        raise ValueError("EXACT_REUSED_NODE_ROSTER")
    base.save(base.LANE / "reuse.json", dict(status="PASS_DEPENDENCY_REUSE", nodes=records,
        rule="Unchanged source pins plus unchanged helper/test ASTs; actual analysis and module-wide import checks rerun"))


def prerequisites(directory, kind):
    receipts = []
    for path in directory.glob("*"):
        if not (path / "receipt.json").is_file():
            raise ValueError("INCOMPLETE_PRIOR_COMMAND")
        receipts.append(json.loads((path / "receipt.json").read_bytes()))
    if any(r["status"] != "PASS" for r in receipts):
        raise ValueError("FIRST_NEW_FAILURE_STOP")
    required = dict(collect=None, pure="collect", analyze="pure", architecture="analyze",
                    guards="architecture", final_architecture="guards")[kind]
    if required is not None and not (directory / required / "receipt.json").is_file():
        raise ValueError("MISSING_PREREQUISITE_PASS")
    return receipts


def postcheck(expected):
    try:
        return None if expected == pins() else "SOURCE_CHANGED_DURING_COMMAND"
    except BaseException:
        return traceback.format_exc()


def command(kind):
    resources(); source = pins()
    receipts = prerequisites(base.LANE / "commands", kind)
    if sum(r["seconds"] for r in receipts) + base.TIMEOUT[kind] + 35 > 90:
        raise ValueError("SUCCESSOR_COMMAND_BUDGET")
    if time.time() + base.TIMEOUT[kind] + 60 >= base.DEADLINE:
        raise ValueError("SUCCESSOR_WALL_BUDGET")
    out = base.LANE / "commands" / kind; out.mkdir(parents=True)
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.wfo_ast_driver", "worker", "--kind", kind]
    base.save(out / "intent.json", dict(command=cmd, pins=source, timeout=base.TIMEOUT[kind], resources=resources()))
    env = dict(PATH=os.environ.get("PATH", os.defpath), PYTHONPATH=str(base.ROOT), PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", TMPDIR=str(base.SCRATCH))
    started, peak, error = time.monotonic(), 0, None
    with base.runtime_owner(base.ROOT / ".maturin/q121-runtime-owner.lock", phase="wfo-ast-successor", command=cmd,
                            inherit_to_child=True) as owner:
        with (out / "console.log").open("x") as stream:
            child = subprocess.Popen(cmd, cwd=base.ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, base.owned_rss(os.getpid()))
                    if peak > 2 * 1024**3 or time.monotonic() - started > base.TIMEOUT[kind]:
                        raise ValueError("SUCCESSOR_TIME_RSS_GUARD")
                    time.sleep(.1)
            except BaseException:
                error = traceback.format_exc()
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        error = error or postcheck(source)
        result = dict(status="PASS" if code == 0 and error is None else "FAIL_RETAINED", exit_code=code,
            error=error, seconds=time.monotonic() - started, peak_owned_rss=peak, financial_calls=0)
        base.save(out / "receipt.json", result)
    return result


base.resources, base.pins = resources, pins

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "worker", "cleanup", *base.TIMEOUT))
    parser.add_argument("--kind", choices=base.TIMEOUT)
    args = parser.parse_args()
    if args.action == "worker":
        if args.kind == "collect":
            reuse()
        if args.kind == "guards":
            from .sourceprep_driver import NoRuntime, no_io
            sys.meta_path.insert(0, NoRuntime()); sys.addaudithook(no_io)
            import pytest
            raise SystemExit(pytest.main(["-q", "-x", "--noconftest", "-p", "no:cacheprovider",
                str(base.ROOT / NEW[2]), "--basetemp", str(base.SCRATCH / "guards"),
                "--junitxml", str(base.LANE / "guards-junit.xml")]))
        raise SystemExit(base.worker("architecture" if args.kind == "final_architecture" else args.kind))
    result = prepare() if args.action == "prepare" else base.cleanup() if args.action == "cleanup" else command(args.action)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
