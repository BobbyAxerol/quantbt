"""Source-authenticated zero-account tradability parity and helper samples."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify
from .mode1_helpers167 import definitions, fixture, array_digest

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure", "diagnostic", "architecture")
TESTS = ("tests/test_tradability_zero_stale.py",)
DEADLINE = datetime(2026, 11, 15, 10, 43, 33, tzinfo=timezone.utc).timestamp()
ADMISSION = "docs/upgrades/q121-16/TRADABILITY_FAST_PATH_ADMISSION.md"
WHEEL = ROOT / ".maturin/release120-20261023/public-core/quantbt_engine-1.2.0-py3-none-any.whl"


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/tradability-source-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in ORDER: raise ValueError("registered source/helper gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.tradable167", "worker", name]
    def rss_limit(self, _): return 512 * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + max(0, 48 * 1024**2 - scratch - retained)
            or fs.f_favail < 10000 or ram < 512 * 1024**2 or scratch > 32 * 1024**2 or retained > 16 * 1024**2):
        raise ValueError("TRADABILITY_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available_bytes=ram,
        scratch_bytes=scratch, retained_bytes=retained)


def function_ast(source):
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "build_tradable_matrix")
    return ast.dump(node, include_attributes=False)


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE: raise ValueError("fresh unexpired source lane required")
    previous = subprocess.check_output(["git", "show", "6cb7767:src/quantbt/core/preprocessor.py"], cwd=ROOT).decode()
    if q.digest(WHEEL) != "68331929bbb96a84401ab39632baffb10b8f687f8fa4495a4430347ccf03b659":
        raise ValueError("exact published baseline wheel required")
    with zipfile.ZipFile(WHEEL) as archive: old = archive.read("quantbt/core/preprocessor.py").decode()
    if function_ast(previous) != function_ast(old): raise ValueError("prepatch/published function identity mismatch")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    for p in (WHEEL, ROOT / "benchmarks/native_event/benchmark_phase77_1_public_matrix.py", Path(context.python).resolve()):
        pins[str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)] = q.digest(p)
    for name in ("MODE1_SCORER_PROFILE_REPORT.md", "mode1_scorer_profile_result.json"):
        p = ROOT / "docs/upgrades/q121-16" / name
        pins[str(p.relative_to(ROOT))] = q.digest(p)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.tradability_source.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T10:13:33Z", runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        baseline_source=previous, baseline_function_ast_sha256=hashlib.sha256(function_ast(previous).encode()).hexdigest(),
        resources=before, cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        financial_invocations=0, optimizer_proposals=0, qualified_timing_samples=0))
    return dict(status="SEALED_ZERO_STALE_SOURCE_QUALIFICATION", pins=len(pins), resources=before)


def diagnostic(context):
    import numpy as np
    from quantbt.core.preprocessor import build_tradable_matrix as current
    from .mode1_profile167 import save_result
    previous = definitions(verify(context)["baseline_source"], {"build_tradable_matrix"}, "_tradable_exact_baseline")["build_tradable_matrix"]
    market = fixture()
    out, rows = context.lane / "commands/diagnostic", []
    for size in (365, 4096):
        for kind in ("valid", "gapped", "four-symbol"):
            idx = market.index[:size]
            symbols = ["BTC"] if kind != "four-symbol" else ["BTC", "A", "B", "C"]
            closes = {symbol: market.close.iloc[:size].copy() + j for j, symbol in enumerate(symbols)}
            if kind == "gapped": closes["BTC"].iloc[::17] = np.nan
            valuation = np.column_stack([market.close.iloc[:size].to_numpy() + j for j in range(len(symbols))])
            key = kind + "-" + str(size)
            save_result(out, key + "-inputs", dict(closes=closes, index=idx, symbols=symbols, valuation=valuation))
            before = {symbol: array_digest(raw.to_numpy()) for symbol, raw in closes.items()}
            functions, samples, outputs = {"previous": previous, "current": current}, {"previous": [], "current": []}, {}
            for function in functions.values():
                for _ in range(3): function(closes, idx, symbols, valuation)
            for pair in range(20):
                for arm in (("previous", "current") if pair % 2 == 0 else ("current", "previous")):
                    started = time.perf_counter_ns()
                    outputs[arm] = functions[arm](closes, idx, symbols, valuation)
                    samples[arm].append(time.perf_counter_ns() - started)
            save_result(out, key + "-outputs", outputs)
            row = dict(key=key, rows=size, symbols=len(symbols), raw_ns=samples,
                median_ns={arm: float(np.median(v)) for arm, v in samples.items()},
                exact_parity=bool(np.array_equal(outputs["previous"], outputs["current"])),
                scope="HELPER_ONLY_NOT_WHOLE_PUBLIC_PERFORMANCE", output_sha256=array_digest(outputs["current"]))
            q.save(out / (key + ".json"), row)
            if not row["exact_parity"] or before != {symbol: array_digest(raw.to_numpy()) for symbol, raw in closes.items()}:
                raise ValueError("tradability parity or raw-input ownership failed")
            rows.append(row)
    q.save(out / "result.json", dict(status="PASS_SIX_HELPER_CELLS", cells=rows,
        financial_invocations=0, optimizer_proposals=0, qualified_timing_samples=0))
    return 0


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    verify(context)
    entry = context.lane / "commands" / name / "entry.json"
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (not entry.is_file() or entry.with_name("receipt.json").exists() or time.time() >= DEADLINE
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live source-only admission/owner required")
    isolated_packages(ROOT)
    native, execution = NoNative(), SourceExecutionBoundary()
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    try:
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        if name == "diagnostic": return diagnostic(context)
        raise ValueError("unregistered source worker")
    finally:
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        if native.denied or execution.denied or IO_DENIALS: raise ValueError("zero-account source boundary violated")


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if name == "seal": value = seal(context)
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(120, 300 - spent(c) - 30, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
