"""First-failure-stop controller with durable intents, full logs and additive cost."""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time

from .. import qualify as q
from ..owner import runtime_owner
from .context import Context, ORDER, available_seconds, resources, spent, current
from .register import verify_absolute


def prerequisites(context, name):
    context.command(name)
    spent(context)
    for prior in context.order[:context.order.index(name)]:
        path = context.lane/"commands"/prior/"receipt.json"
        if not path.is_file() or json.loads(path.read_bytes())["status"] != "PASS":
            raise ValueError("unqualified predecessor: " + prior)


def rust_results(text, functions=()):
    summaries = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;",text)
    if not summaries or any(int(failed) for _,failed,_ in summaries):
        raise ValueError("Rust successful summaries missing")
    for name in functions:
        if len(re.findall(r"^test .*::"+re.escape(name)+r" \.\.\. ok$",text,re.M)) != 1:
            raise ValueError("named Rust witness missing/duplicated: " + name)
    return dict(passed=sum(int(row[0]) for row in summaries),
                failed=sum(int(row[1]) for row in summaries),ignored=sum(int(row[2]) for row in summaries),
                named_witnesses=list(functions))


def run(name, context=None):
    context = Context() if context is None else context
    argv = context.command(name)
    prerequisites(context,name)
    timeout = available_seconds(context)
    if name in {"pure","toolchain","stage","surface","architecture"}:
        timeout = min(timeout,180)
    if timeout < 5:
        raise ValueError("insufficient command/exit budget")
    out = context.lane/"commands"/name
    out.mkdir(parents=True,exist_ok=False)
    start,child,code,failure,peak,scratch_peak = time.monotonic(),None,None,None,0,0
    output_wheels,result = {},None
    q.save(out/"entry.json",dict(command=argv,timeout=timeout,prior_debit_seconds=spent(context),
        started_at=time.time(),python_financial_calls_authorized=0))
    try:
        with runtime_owner(context.root/".maturin/q121-runtime-owner.lock",phase="Q121-Packet-A-native",
                           command=argv,inherit_to_child=True) as owner:
            seal = verify_absolute(context)
            before = resources(context,entry=True,full=True)
            context.roots[3].mkdir(parents=True,exist_ok=True)
            environment = context.environment(name)
            q.save(out/"environment.json",{key:value for key,value in environment.items()
                if key.startswith(("CARGO_","RUST","PYO3_","PYTHON","PYTEST_","OMP_","OPENBLAS_","MKL_","NUMBA_"))})
            q.save(out/"rust-pins.json",q.pins(rust_only=True))
            cwd = context.root
            if name == "surface":
                cwd = context.roots[3]/"external-cwd"
                cwd.mkdir()
            with (out/"command.log").open("xb") as log:
                child = subprocess.Popen(argv,cwd=cwd,env=environment,stdout=log,stderr=subprocess.STDOUT,
                    start_new_session=True,pass_fds=(owner["lock_fd"],))
                next_resource = 0.0
                while child.poll() is None:
                    peak = max(peak,q.owned_rss(os.getpid()))
                    now = time.monotonic()
                    if now >= next_resource:
                        sample = resources(context)
                        scratch_peak = max(scratch_peak,sample["scratch_bytes"])
                        next_resource = now+2
                    if peak > 2*1024**3 or now-start >= timeout:
                        raise ValueError("PACKET_A_NATIVE_TIME_OR_RSS_GUARD")
                    time.sleep(.15)
                code = child.wait()
            if code:
                raise ValueError("COMMAND_NONZERO")
            if name.startswith("rust-"):
                key = "engine" if name == "rust-engine" else "ffi" if name == "rust-ffi" else None
                functions = tuple(function for rows in seal["rust_functions"].get(key,{}).values() for function in rows)
                if context.generation == "fixture-successor" and name == "rust-engine":
                    functions = (seal["corrected_rust_function"],)
                result = rust_results((out/"command.log").read_text(),functions)
            if name == "pure":
                data = json.loads((out/"test-results.json").read_bytes())
                if (data["exit_code"] or not data["collected"] or data["nonpass"]
                        or data["collection_errors"] or data["boundary_denials"]):
                    raise ValueError("PURE_ROSTER_NOT_COMPLETE_PASS")
                result = dict(passed=len(data["collected"]),financial_calls=0)
            if name == "native-build":
                wheels = list(context.wheels.glob("*.whl"))
                if len(wheels) != 1 or wheels[0].is_symlink() or wheels[0].stat().st_size > 4*1024**2:
                    raise ValueError("new sealed wheel missing/multiple/oversized")
                output_wheels = {str(wheels[0].relative_to(context.root)):q.digest(wheels[0])}
            verify_absolute(context)
            final = resources(context,full=True)
            scratch_peak = max(scratch_peak,final["scratch_bytes"])
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            os.killpg(child.pid,signal.SIGTERM)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL)
                child.wait()
        code = child.returncode if child is not None else None
    try:
        verify_absolute(context)
        unchanged = True
    except BaseException as error:
        unchanged = False
        failure = failure or str(error)
    receipt = dict(status="PASS" if failure is None else "FAIL_RETAINED",command=argv,
        exit_code=code,stop_reason=failure,wall_seconds=time.monotonic()-start,
        source_unchanged=unchanged,rust_pins_sha256=q.digest(out/"rust-pins.json") if (out/"rust-pins.json").exists() else None,
        log_sha256=q.digest(out/"command.log") if (out/"command.log").exists() else None,
        output_wheels=output_wheels,observed_tree_peak_rss_bytes=peak,observed_scratch_peak_bytes=scratch_peak,
        result=result,python_financial_calls=0)
    q.save(out/"receipt.json",receipt)
    return receipt


def main():
    context = current()
    requested = sys.argv[1]
    names = context.order if requested == "remaining" else (requested,)
    for name in names:
        if requested == "remaining" and (context.lane/"commands"/name/"receipt.json").is_file():
            spent(context)
            continue
        result = run(name,context)
        print(json.dumps(result,sort_keys=True),flush=True)
        if result["status"] != "PASS":
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
