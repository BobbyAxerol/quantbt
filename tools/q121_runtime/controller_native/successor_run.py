"""Serial zero-account successor commands with prior failures/costs retained."""
import json
import os
import signal
import subprocess
import sys
import time

from .. import qualify as q
from ..owner import runtime_owner
from .successor import Context, ORDER, DEADLINE, resources, spent, verify


def run(name):
    context = Context()
    argv = context.command(name)
    debit = spent(context)
    seal = verify(context)
    timeout = min(180 - debit - 15, 1800 - seal["prior_debit_seconds"] - debit - 15,
                  DEADLINE - time.time() - 60)
    if timeout < 5:
        raise ValueError("insufficient successor/exit budget")
    for prior in ORDER[:ORDER.index(name)]:
        path = context.lane / "commands" / prior / "receipt.json"
        if not path.is_file() or json.loads(path.read_bytes())["status"] != "PASS":
            raise ValueError("unqualified successor predecessor: " + prior)
    out = context.lane / "commands" / name
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "entry.json", dict(command=argv, timeout=timeout, prior_successor_debit_seconds=debit,
        original_debit_seconds=seal["prior_debit_seconds"], started_at=time.time(), financial_calls_authorized=0))
    start, child, code, failure, peak, scratch_peak = time.monotonic(), None, None, None, 0, 0
    result = None
    try:
        with runtime_owner(context.root / ".maturin/q121-runtime-owner.lock", phase="controller-bootstrap-successor",
                           command=argv, inherit_to_child=True) as owner:
            resources(context, entry=True)
            context.roots[3].mkdir(parents=True, exist_ok=True)
            cwd = context.root
            if name == "surface":
                cwd = context.roots[3] / "external-cwd"
                cwd.mkdir()
            with (out / "command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=cwd, env=context.environment(name), stdout=log,
                    stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(owner["lock_fd"],))
                sample_at = 0.0
                while child.poll() is None:
                    now = time.monotonic()
                    peak = max(peak, q.owned_rss(os.getpid()))
                    if now >= sample_at:
                        scratch_peak = max(scratch_peak, resources(context)["scratch_bytes"])
                        sample_at = now + 1
                    if peak > 2 * 1024**3 or now - start >= timeout:
                        raise ValueError("SUCCESSOR_TIME_OR_RSS_GUARD")
                    time.sleep(.1)
                code = child.wait()
            if code:
                raise ValueError("SUCCESSOR_COMMAND_NONZERO")
            if name == "pure":
                value = json.loads((out / "test-results.json").read_bytes())
                if value["exit_code"] or not value["collected"] or value["nonpass"] or value["collection_errors"] or value["boundary_denials"]:
                    raise ValueError("SUCCESSOR_PURE_INCOMPLETE")
                result = dict(passed=len(value["collected"]))
            verify(context)
            scratch_peak = max(scratch_peak, resources(context)["scratch_bytes"])
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        code = child.returncode if child is not None else None
    receipt = dict(status="PASS" if failure is None else "FAIL_RETAINED", stop_reason=failure,
        exit_code=code, wall_seconds=time.monotonic() - start, command=argv, result=result,
        observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
        log_sha256=q.digest(out / "command.log") if (out / "command.log").exists() else None,
        python_financial_calls=0, builds=0, rust_tests=0)
    q.save(out / "receipt.json", receipt)
    return receipt


if __name__ == "__main__":
    value = run(sys.argv[1])
    print(json.dumps(value, sort_keys=True))
    raise SystemExit(value["status"] != "PASS")
