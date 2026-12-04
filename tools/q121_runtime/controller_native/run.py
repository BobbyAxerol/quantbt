"""Serial gated commands, durable debit, full logs and first-failure stop."""
import json
import math
import os
import signal
import subprocess
import sys
import time

from .. import qualify as q
from ..owner import runtime_owner
from ..packet_native.run import rust_results
from .context import Context, ORDER, WITNESSES, available_seconds, resources, spent
from .register import verify


def prerequisites(context, name):
    context.command(name)
    spent(context)
    for prior in ORDER[:ORDER.index(name)]:
        path = context.lane / "commands" / prior / "receipt.json"
        if not path.is_file() or json.loads(path.read_bytes())["status"] != "PASS":
            raise ValueError("unqualified predecessor: " + prior)


def command_timeout(context, name, available):
    """Keep legacy caps; source lanes may explicitly register longer pure gates."""
    if type(available) not in (int, float) or not math.isfinite(available):
        raise ValueError("finite command allowance required")
    if name not in {"pure", "toolchain", "stage", "surface", "architecture"}:
        return available
    maximum = 180
    hook = getattr(context, "source_pure_timeout", None) if name == "pure" else None
    if hook is not None:
        if not callable(hook): raise ValueError("explicit source timeout resolver required")
        maximum = hook()
        if type(maximum) is not int or not 1 <= maximum <= 600:
            raise ValueError("source pure timeout must be an exact integer in1..600")
    return min(available, maximum)


def run(name, context=None):
    context = Context() if context is None else context
    prerequisites(context, name)
    timeout = command_timeout(context, name, available_seconds(context))
    if timeout < 5:
        raise ValueError("insufficient command/exit budget")
    out = context.lane / "commands" / name
    out.mkdir(parents=True, exist_ok=False)
    argv = context.command(name)
    q.save(out / "entry.json", dict(command=argv, timeout=timeout, prior_debit_seconds=spent_before(context, out),
        started_at=time.time(), python_financial_calls_authorized=0))
    start, child, code, failure, peak, scratch_peak = time.monotonic(), None, None, None, 0, 0
    wheels, result = {}, None
    try:
        with runtime_owner(context.root / ".maturin/q121-runtime-owner.lock", phase="Q121-controller-native",
                           command=argv, inherit_to_child=True) as owner:
            verify(context)
            resources(context, entry=True)
            context.roots[3].mkdir(parents=True, exist_ok=True)
            environment = context.environment(name)
            q.save(out / "environment.json", {k: v for k, v in environment.items()
                if k.startswith(("CARGO_", "RUST", "PYO3_", "PYTHON", "PYTEST_", "OMP_", "OPENBLAS_", "MKL_", "NUMBA_"))})
            q.save(out / "rust-pins.json", q.pins(rust_only=True))
            cwd = context.root
            if name == "surface":
                cwd = context.roots[3] / "external-cwd"
                cwd.mkdir()
            with (out / "command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                next_resource = 0.0
                while child.poll() is None:
                    peak = max(peak, q.owned_rss(os.getpid()))
                    now = time.monotonic()
                    if now >= next_resource:
                        sample = resources(context)
                        scratch_peak = max(scratch_peak, sample["scratch_bytes"])
                        next_resource = now + 2
                    rss_limit = getattr(context, "rss_limit", lambda _: 2 * 1024**3)(name)
                    if peak > rss_limit or now - start >= timeout:
                        raise ValueError("CONTROLLER_NATIVE_TIME_OR_RSS_GUARD")
                    time.sleep(.15)
                code = child.wait()
            if code:
                raise ValueError("COMMAND_NONZERO")
            if name.startswith("rust-"):
                result = rust_results((out / "command.log").read_text(), WITNESSES if name == "rust-engine" else ())
            if name == "pure":
                value = json.loads((out / "test-results.json").read_bytes())
                if value["exit_code"] or not value["collected"] or value["nonpass"] or value["collection_errors"] or value["boundary_denials"]:
                    raise ValueError("PURE_ROSTER_NOT_COMPLETE_PASS")
                result = dict(passed=len(value["collected"]), financial_calls=0)
            if name == "native-build":
                paths = list(context.wheels.glob("*.whl"))
                if len(paths) != 1 or paths[0].is_symlink() or paths[0].stat().st_size > 8 * 1024**2:
                    raise ValueError("one bounded new wheel required")
                wheels = {str(paths[0].relative_to(context.root)): q.digest(paths[0])}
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
    try:
        verify(context)
        unchanged = True
    except BaseException as error:
        unchanged = False
        failure = failure or str(error)
    receipt = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv, exit_code=code,
        stop_reason=failure, wall_seconds=time.monotonic() - start, source_unchanged=unchanged,
        rust_pins_sha256=q.digest(out / "rust-pins.json") if (out / "rust-pins.json").exists() else None,
        log_sha256=q.digest(out / "command.log") if (out / "command.log").exists() else None,
        output_wheels=wheels, observed_tree_peak_rss_bytes=peak,
        observed_scratch_peak_bytes=scratch_peak, result=result, python_financial_calls=0)
    q.save(out / "receipt.json", receipt)
    return receipt


def spent_before(context, current):
    # The current intent must not yet exist while calculating additive debit.
    if (current / "entry.json").exists():
        raise ValueError("duplicate intent")
    return spent(context)


if __name__ == "__main__":
    requested = sys.argv[1]
    context = Context()
    for name in ORDER if requested == "remaining" else (requested,):
        if requested == "remaining" and (context.lane / "commands" / name / "receipt.json").is_file():
            spent(context)
            continue
        value = run(name, context)
        print(json.dumps(value, sort_keys=True), flush=True)
        if value["status"] != "PASS":
            raise SystemExit(1)
