"""Bounded B0/B1/B2 public measurements, exclusively under qualify.py.

Each alternating repetition is one triplet, yielding the B2/B0 and B2/B1
pairs without executing B2 twice. Shards preserve global repetition parity.
Every shard records its own three warmups per arm; no hidden warmups/samples.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import selectors
import signal
import subprocess
import sys
import time

if __package__:
    from .public15_cases import ALIASES, ROSTER
    from .public15_resources import APPROVED_RETAINED, resource_policy
else:
    from public15_cases import ALIASES, ROSTER
    from public15_resources import APPROVED_RETAINED, resource_policy

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-15/attempt-001"
ARMS = ("B0", "B1", "B2")
THREADS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
           "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS", "ARROW_NUM_THREADS", "ARROW_IO_THREADS")
RSS, SCRATCH, RETAINED, RESERVE = 2 * 1024**3, 4 * 1024**3, APPROVED_RETAINED, 5 * 1024**3
FINANCIAL_HASH_SCHEMA = "quantbt.public15.financial.typed.v3"
COUNTER_SCHEMA = "quantbt.public15.actual_counters.v2"


class BenchmarkInterrupted(RuntimeError):
    """Do not use InterruptedError: selectors treats it as a retryable EINTR."""


def interrupted(_signum, _frame):
    raise BenchmarkInterrupted("controller interrupted; retaining partial evidence")


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def save(path, value):
    with path.open("x") as stream:
        stream.write(encode(value) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o444)


def strict_json(text):
    def reject(value):
        raise ValueError(f"nonfinite JSON: {value}")

    def finite_float(value):
        number = float(value)
        return number if math.isfinite(number) else reject(value)

    return json.loads(text, parse_constant=reject, parse_float=finite_float)


def host_identity():
    clock = time.get_clock_info("perf_counter")
    return {"hostname": platform.node(), "platform": platform.platform(), "machine": platform.machine(),
            "python": sys.executable, "python_version": platform.python_version(),
            "cpu_affinity": sorted(os.sched_getaffinity(0)),
            "timer_implementation": clock.implementation, "timer_resolution_seconds": clock.resolution}


def harness_identity():
    return {path.name: file_hash(path) for path in (Path(__file__), Path(__file__).with_name("public15_cases.py"),
                                                 Path(__file__).with_name("public15_worker.py"),
                                                 Path(__file__).with_name("public15_resources.py"))}


def qualification_fd():
    if os.environ.get("Q121_QUALIFICATION_PHASE") != "q121-15":
        raise RuntimeError("run through tools/q121_runtime/qualify.py --phase q121-15")
    lock = (ROOT / ".maturin/q121-runtime-owner.lock").stat()
    for entry in Path("/proc/self/fd").iterdir():
        try:
            info = os.fstat(int(entry.name))
        except OSError:
            continue
        if (info.st_dev, info.st_ino) == (lock.st_dev, lock.st_ino):
            return int(entry.name)
    raise RuntimeError("qualify owner lock descriptor was not inherited")


def allocated(root, *, exclude_scratch=False):
    seen, total = set(), 0
    for directory, folders, files in os.walk(root, followlinks=False):
        if exclude_scratch and Path(directory) == LANE:
            folders[:] = [name for name in folders if name != "scratch"]
        for name in files:
            try:
                info = (Path(directory) / name).stat(follow_symlinks=False)
            except FileNotFoundError:
                continue
            inode = (info.st_dev, info.st_ino)
            if inode not in seen:
                seen.add(inode)
                total += info.st_blocks * 512
    return total


class Guard:
    def __init__(self, timeout):
        self.deadline = time.monotonic() + timeout
        self.last_scan = 0.
        self.processes = []

    def check(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("bounded controller deadline reached; partial evidence retained")
        total = 0
        for pid in [os.getpid(), *(worker.process.pid for worker in self.processes if worker.process.poll() is None)]:
            try:
                rows = Path(f"/proc/{pid}/status").read_text().splitlines()
                total += next((int(row.split()[1]) * 1024 for row in rows if row.startswith("VmRSS:")), 0)
            except FileNotFoundError:
                pass
        if total > RSS:
            raise MemoryError("controller plus workers exceeded 2GiB RSS")
        if time.monotonic() - self.last_scan > 1.:
            self.last_scan = time.monotonic()
            fs = os.statvfs(ROOT)
            if fs.f_bavail * fs.f_frsize < RESERVE or fs.f_favail < 10_000:
                raise OSError("5GiB reserve/inode guard")
            if allocated(LANE / "scratch") > SCRATCH:
                raise OSError("4GiB scratch guard")
            if allocated(LANE, exclude_scratch=True) > RETAINED:
                raise OSError("96MiB owner-amended retained lane guard")


class Worker:
    def __init__(self, arm, workload, output, token, guard, lock_fd):
        self.arm, self.guard = arm, guard
        self.buffer = b""
        self.log_path = output / f"{workload}-{arm}-{token}.stderr.log"
        self.log = self.log_path.open("x")
        env = dict(os.environ, PYTHONPATH="", PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg")
        env.update({key: "1" for key in THREADS})
        self.started = time.perf_counter_ns()
        self.process = subprocess.Popen([sys.executable, "-I", "-B",
            str(Path(__file__).with_name("public15_worker.py")), "--arm", arm,
            "--workload", workload, "--native-root", str(LANE / "scratch" /
                ("native-import-v2" if arm == "B2" else "native-import"))],
            cwd="/tmp", env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self.log, pass_fds=(lock_fd,))
        guard.processes.append(self)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)

    def read(self):
        while b"\n" not in self.buffer:
            self.guard.check()
            if not self.selector.select(timeout=.1):
                continue
            chunk = os.read(self.process.stdout.fileno(), 65536)
            if not chunk:
                raise RuntimeError(f"{self.arm} exited {self.process.poll()} before protocol row; see {self.log_path}")
            self.buffer += chunk
            if len(self.buffer) > 2 * 1024**2:
                raise ValueError("worker protocol row exceeded 2MiB")
        line, self.buffer = self.buffer.split(b"\n", 1)
        return strict_json(line)

    def send(self, value):
        self.process.stdin.write((encode(value) + "\n").encode())
        self.process.stdin.flush()

    def close(self, graceful=False):
        closed = None
        try:
            if graceful and self.process.poll() is None:
                self.send({"op": "close"})
                closed = self.read()
                if closed.get("type") != "closed" or not closed.get("source_unchanged"):
                    raise RuntimeError(f"worker close/source assertion failed: {closed}")
                code = self.process.wait(timeout=5)
                if code:
                    raise RuntimeError(f"worker failed on exit: {code}")
        finally:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)
            self.selector.close()
            self.process.stdin.close()
            self.process.stdout.close()
            self.log.close()
            self.log_path.chmod(0o444)
            self.guard.processes.remove(self)
        return closed


def percentile(values, q):
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def compare(rows, baseline, total, smoke, cold):
    keys = [(row["arm"], row["repetition"]) for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate arm/repetition passed to comparison")
    left = {row["repetition"]: row for row in rows if row["arm"] == baseline and row.get("status") == "MEASURED"}
    right = {row["repetition"]: row for row in rows if row["arm"] == "B2" and row.get("status") == "MEASURED"}
    pairs = [(left[index], right[index]) for index in sorted(left.keys() & right.keys())]
    result = {"comparator": f"B2/{baseline}", "registered_pairs": total, "measured_pairs": len(pairs),
              "gate": "NOT_EVALUATED_ADMISSION_ONLY" if smoke else "INCONCLUSIVE_PARTIAL_SHARD"}
    if not pairs:
        result["gate"] = "ERROR_NO_MATCHED_SAMPLES"
        return result
    checks = {"finance": "financial_sha256", "lineage": "wfo_lineage_sha256",
              "callbacks": "callbacks", "fills": "fills", "commands": "commands", "contract": "contract_sha256"}
    unavailable = {key: [a["repetition"] for a, b in pairs if a.get(field) is None or b.get(field) is None]
                   for key, field in checks.items() if key in {"callbacks", "fills", "commands"}}
    mismatches = {key: [a["repetition"] for a, b in pairs if a.get(field) != b.get(field)
                       and (key not in unavailable or a.get(field) is not None and b.get(field) is not None)]
                  for key, field in checks.items()}
    result["mismatches"] = mismatches
    result["counter_unavailable_repetitions"] = unavailable
    result["financial_parity"] = "MISMATCH" if mismatches["finance"] else "EQUAL"
    result["counter_parity"] = {key: {
        "compared_pairs": sum(a.get(key) is not None and b.get(key) is not None for a, b in pairs),
        "unavailable_masks": [{"repetition": a["repetition"], baseline: a.get(key) is None,
                               "B2": b.get(key) is None} for a, b in pairs],
        "mismatch_repetitions": mismatches[key],
        "status": "MISMATCH" if mismatches[key] else ("UNAVAILABLE" if unavailable[key] else "EQUAL")}
        for key in unavailable}
    if any(mismatches.values()):
        result.update(gate="NOT_COMPARABLE_CONTRACT_MISMATCH",
                      mismatch_domains=[key for key, values in mismatches.items() if values])
        if mismatches["finance"]:
            result["changed_economics"] = "SEPARATE_FINANCIAL_DIVERGENCE_REQUIRES_OWNER_CLASSIFICATION_NOT_FORCED_EQUAL"
    timing_field = "cold_process_wall_ns" if cold else "wall_ns"
    timings = {}
    for arm, index in ((baseline, 0), ("B2", 1)):
        samples = [pair[index][timing_field] for pair in pairs]
        timings[arm] = {"p50_ns": percentile(samples, .5), "p95_ns": percentile(samples, .95),
            "max_working_rss_bytes": max(max(pair[index]["rss_before_bytes"], pair[index]["rss_after_bytes"]) for pair in pairs),
            "max_process_peak_rss_bytes": max(pair[index]["peak_rss_bytes"] for pair in pairs)}
    result["timing"] = timings
    ratios = {key: timings["B2"][key] / timings[baseline][key] if timings[baseline][key] > 0 else None
              for key in ("p50_ns", "p95_ns", "max_working_rss_bytes")}
    result["ratios"] = ratios
    if any(mismatches.values()) or smoke or len(pairs) != total or cold:
        if cold and not any(mismatches.values()) and not smoke:
            result["gate"] = "DESCRIPTIVE_COLD_FRESH_PROCESS_NOT_WARM_GATE"
        return result
    rng = random.Random(731)
    bootstrap = {"p50_ns": [], "p95_ns": []}
    for _ in range(2000):
        selected = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        for key, q in (("p50_ns", .5), ("p95_ns", .95)):
            denominator = percentile([a[timing_field] for a, _ in selected], q)
            if denominator > 0:
                bootstrap[key].append(percentile([b[timing_field] for _, b in selected], q) / denominator)
    intervals = {key: [percentile(values, .025), percentile(values, .975)] for key, values in bootstrap.items() if values}
    result.update(confidence=.95, paired_bootstrap_replicates=2000, ratio_intervals=intervals)
    limits = {"p50_ns": 1.05, "p95_ns": 1.10}
    if ratios["max_working_rss_bytes"] is None or len(intervals) != 2:
        result["gate"] = "INCONCLUSIVE_BENCHMARK"
    elif ratios["max_working_rss_bytes"] > 1.10 or any(intervals[key][0] > limit for key, limit in limits.items()):
        result["gate"] = "REGRESSION"
    elif all(intervals[key][1] <= limit for key, limit in limits.items()):
        result["gate"] = "PASS_SAME_CONTRACT_REGISTERED_WARM_BUDGET"
    else:
        result["gate"] = "INCONCLUSIVE_BENCHMARK"
    if any(unavailable.values()):
        result["latency_rss_only_gate"] = result["gate"]
        result["gate"] = "INCONCLUSIVE_ACTUAL_COUNTERS_UNAVAILABLE"
        result["latency_scope"] = "Descriptive timing/RSS only; unavailable work counters prevent a full same-work certificate"
    return result


def aggregate_shards(args, guard):
    """Validate immutable evidence, then pool unique warm indices only."""
    parent = LANE / "public15-benchmarks"
    directories = [(path if path.is_absolute() else parent / path).resolve() for path in args.aggregate]
    if len(directories) != len(set(directories)):
        raise ValueError("duplicate shard directory")
    selected = set()
    for name in args.workload or ():
        selected.update(ROSTER if name == "all" else ALIASES.get(name, (name,)))
    references, samples, pins, identities, seen, global_pins = [], {}, {}, {}, set(), None
    sample_references, excluded_warmups = [], 0
    for directory in directories:
        guard.check()
        if not directory.is_relative_to(parent.resolve()):
            raise ValueError(f"shard outside registered benchmark lane: {directory}")
        paths = {name: directory / name for name in ("registration.json", "summary.json", "samples.jsonl")}
        for path in paths.values():
            if not path.is_file() or path.is_symlink() or path.stat().st_mode & 0o222:
                raise ValueError(f"completed immutable shard file required: {path}")
        digests = {name: file_hash(path) for name, path in paths.items()}
        registration = strict_json(paths["registration.json"].read_text())
        summary = strict_json(paths["summary.json"].read_text())
        if registration.get("schema") != "quantbt.q12115.public_benchmark.v2":
            raise ValueError("shard predates typed-finance/actual-counter registration; rerun, do not reinterpret old samples")
        if registration.get("measurement") != "warm_public_call" or registration.get("admission_only") is not False:
            raise ValueError("smoke/cold evidence cannot enter warm aggregation")
        if registration.get("registered_total") != 20 or registration.get("warmups_per_arm_this_shard") != 3:
            raise ValueError("warm shard must retain three warmups and register total20")
        start, count = registration["start"], registration["pairs"]
        if type(start) is not int or type(count) is not int or not 0 <= start < 20 or not 1 <= count <= 20 - start:
            raise ValueError("invalid shard range")
        if summary.get("errors") or summary.get("harness_unchanged") is not True or summary.get("profiler_used") is not False:
            raise ValueError("failed/changed/instrumented shard cannot enter aggregation")
        if summary.get("status") != "MEASUREMENTS_RETAINED_NOT_A_PHASE_CERTIFICATE" or summary.get("admission_only") is not False:
            raise ValueError("incomplete shard summary")
        if summary.get("raw_samples_sha256") != digests["samples.jsonl"]:
            raise ValueError("raw sample hash does not match sealed summary")
        shard_pins = {key: registration[key] for key in ("plan_sha256", "inherited_plan_sha256", "harness_sha256",
            "limits", "numeric_threads", "order", "native_policy", "partitions", "host_identity",
            "financial_hash_schema", "counter_schema")}
        shard_pins["resource_amendment"] = registration.get("resource_amendment")
        if shard_pins["financial_hash_schema"] != FINANCIAL_HASH_SCHEMA or shard_pins["counter_schema"] != COUNTER_SCHEMA:
            raise ValueError("financial/counter evidence schema mismatch")
        if shard_pins["plan_sha256"] != file_hash(ROOT / "docs/upgrades/q121-15/test_execution_plan.json") or shard_pins["inherited_plan_sha256"] != file_hash(ROOT / "docs/upgrades/q121-01/evidence/benchmark_plan.json"):
            raise ValueError("shard approved-plan pins differ from current registration")
        if global_pins is None:
            global_pins = shard_pins
        elif global_pins != shard_pins:
            raise ValueError("shard harness/host/resource/plan identity differs")
        workloads = registration["workloads"]
        if not workloads or len(workloads) != len(set(workloads)):
            raise ValueError("invalid registered shard workload roster")
        ready, closed, ordered = {}, set(), {name: [] for name in workloads}
        included = set(workloads) if not selected else selected.intersection(workloads)
        with paths["samples.jsonl"].open() as stream:
            for line_number, line in enumerate(stream, 1):
                if line_number % 32 == 0:
                    guard.check()
                if len(line) > 2 * 1024**2:
                    raise ValueError("oversized shard protocol row")
                row = strict_json(line)
                workload, arm, kind = row.get("workload"), row.get("arm"), row.get("type")
                key = (workload, arm)
                if workload not in workloads or arm not in ARMS:
                    raise ValueError(f"unregistered shard row: {directory}:{line_number}")
                if kind == "ready":
                    if key in ready or key in closed or row.get("session") != "warm":
                        raise ValueError("duplicate/non-warm ready row")
                    identity = row["identity"]
                    if identity["arm"] != arm or any(value != "1" for value in identity["numeric_threads"].values()):
                        raise ValueError("worker arm/thread identity mismatch")
                    if hashlib.sha256(encode(row["contract"]).encode()).hexdigest() != row["contract_sha256"]:
                        raise ValueError("contract payload/hash mismatch")
                    summary_ready = summary["identities"][workload][arm]
                    if len(summary_ready) != 1 or any(summary_ready[0][name] != row[name] for name in
                        ("identity", "contract", "contract_sha256", "input_factories")):
                        raise ValueError("raw/summary admission identities differ")
                    ready[key] = row
                    arm_pin = {"identity": identity, "contract": row["contract"],
                               "contract_sha256": row["contract_sha256"], "input_factories": row["input_factories"]}
                    if key in pins and pins[key] != arm_pin:
                        raise ValueError(f"arm source/native/contract/fixture pins changed: {workload}/{arm}")
                    pins[key] = arm_pin
                    identity_key = arm
                    if identity_key in identities and identities[identity_key] != identity:
                        raise ValueError(f"source/native identity changed across workloads: {arm}")
                    identities[identity_key] = identity
                elif kind == "closed":
                    if key not in ready or key in closed or row.get("source_unchanged") is not True:
                        raise ValueError("missing/duplicate/failed source-checked worker exit")
                    closed.add(key)
                elif kind == "sample":
                    if key not in ready or key in closed or row.get("session") != "warm" or row.get("status") != "MEASURED":
                        raise ValueError("sample outside admitted active warm session")
                    admission = ready[key]
                    for name in ("core_import", "native_import", "core_tree_sha256", "native_tree_sha256"):
                        if row.get(name) != admission["identity"][name]:
                            raise ValueError(f"sample {name} differs from admitted worker")
                    if row.get("contract_sha256") != admission["contract_sha256"] or row.get("financial_hash_schema") != FINANCIAL_HASH_SCHEMA or row.get("counter_schema") != COUNTER_SCHEMA:
                        raise ValueError("sample contract/finance/counter schema differs from admission")
                    for name in ("financial_sha256", "financial_fields", "actual_lowering", "execution_counters",
                                 "counter_retention", "counter_sources", "retained_output_bytes", "wfo_lineage_sha256"):
                        if name not in row:
                            raise ValueError(f"missing retained sample evidence: {name}")
                    if set(row["financial_fields"]) != {"equity", "positions", "fees", "funding", "margin"}:
                        raise ValueError("financial field omitted from shard")
                    repetition, warmup = row.get("repetition"), row.get("warmup")
                    if type(repetition) is not int or type(warmup) is not bool:
                        raise ValueError("invalid warmup/repetition identity")
                    if repetition not in (range(3) if warmup else range(start, start + count)):
                        raise ValueError("sample index outside registered shard")
                    ordered[workload].append((repetition, warmup, arm))
                    if warmup:
                        excluded_warmups += 1
                    elif workload in included:
                        unique = (workload, arm, repetition)
                        if unique in seen:
                            raise ValueError(f"duplicate warm sample index, refusing overwrite/deduplication: {unique}")
                        seen.add(unique)
                        samples.setdefault(workload, []).append(row)
                        sample_references.append({"workload": workload, "arm": arm, "repetition": repetition,
                            "path": str(paths["samples.jsonl"]), "line": line_number, "raw_sha256": digests["samples.jsonl"]})
                else:
                    raise ValueError(f"error/unknown row in shard: {kind}")
        expected_keys = {(workload, arm) for workload in workloads for arm in ARMS}
        if set(ready) != expected_keys or closed != expected_keys:
            raise ValueError("all three arms must have admitted and source-checked exits")
        for workload in workloads:
            if any(not ready[(workload, arm)]["identity"].get("native_candidate_receipt_sha256")
                   for arm in ("B1", "B2")):
                raise ValueError("source arms require explicit native artifact custody")
            expected = [(repetition, warmup, arm) for repetition, warmup in
                ([(index, True) for index in range(3)] + [(index, False) for index in range(start, start + count)])
                for arm in (ARMS if repetition % 2 == 0 else ARMS[::-1])]
            if ordered[workload] != expected:
                raise ValueError("missing, duplicate or reordered warmups/samples")
        if any(file_hash(path) != digests[name] for name, path in paths.items()):
            raise ValueError("immutable shard changed while aggregating")
        references.append({"directory": str(directory), "file_sha256": digests,
                           "start": start, "pairs": count, "workloads": workloads})
    if selected - samples.keys():
        raise ValueError(f"requested workloads absent from shards: {sorted(selected - samples.keys())}")
    comparisons = {name: [compare(rows, arm, 20, False, False) for arm in ("B0", "B1")]
                   for name, rows in sorted(samples.items())}
    coverage = {name: {arm: {"indices": sorted(row["repetition"] for row in rows if row["arm"] == arm),
        "missing_indices": sorted(set(range(20)) - {row["repetition"] for row in rows if row["arm"] == arm})}
        for arm in ARMS} for name, rows in sorted(samples.items())}
    guard.check()
    output = parent / args.name
    output.mkdir(exist_ok=False)
    result = {"schema": "quantbt.q12115.warm_aggregation.v1", "sources": references,
        "pinned_registration": global_pins, "arm_identities": identities,
        "workload_arm_pins": {name: {arm: pins[(name, arm)] for arm in ARMS} for name in samples},
        "coverage": coverage, "comparisons": comparisons, "sample_references": sample_references,
        "excluded_warmups": excluded_warmups, "aggregator_harness_sha256": harness_identity(),
        "status": "AGGREGATED_MEASUREMENTS_NOT_A_PHASE_CERTIFICATE", "profiler_used": False,
        "policy": "no source rewriting; unique warm indices only; all original warmups/raw samples remain retained"}
    save(output / "aggregation.json", result)
    guard.check()
    print(encode({"output": str(output), "coverage": coverage, "comparisons": comparisons}), flush=True)
    bad = {"REGRESSION", "NOT_COMPARABLE_CONTRACT_MISMATCH", "ERROR_NO_MATCHED_SAMPLES"}
    return int(any(row["gate"] in bad for values in comparisons.values() for row in values))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="new immutable receipt directory name")
    parser.add_argument("--workload", action="append", choices=(*ROSTER, *ALIASES, "all"))
    parser.add_argument("--aggregate", type=Path, action="append",
                        help="completed warm shard directory or lane-relative name; repeat for each input")
    parser.add_argument("--smoke", action="store_true", help="one triplet, no warmups; admission only")
    parser.add_argument("--start", type=int, default=0, help="zero-based registered repetition index")
    parser.add_argument("--pairs", type=int, help="shard length; warm total20, cold total5")
    parser.add_argument("--cold", action="store_true", help="fresh interpreter for each sample; registered five repetitions")
    parser.add_argument("--timeout", type=int, default=840, help="internal deadline below outer qualify timeout900")
    args = parser.parse_args()
    if not args.workload and not args.aggregate:
        parser.error("--workload required for measurement; optional filter for --aggregate")
    if args.aggregate and (args.smoke or args.cold or args.start or args.pairs is not None):
        parser.error("--aggregate accepts warm shards only, not smoke/cold/start/pairs")
    total = 5 if args.cold else 20
    pairs = args.pairs if args.pairs is not None else (1 if args.smoke else total - args.start)
    if not args.name.replace("-", "").isalnum() or not 0 <= args.start < total or not 1 <= pairs <= total - args.start:
        parser.error("new alphanumeric/hyphen name and bounded start/pairs required")
    if args.smoke and (args.start != 0 or pairs != 1):
        parser.error("smoke is exactly admission repetition0, one pair, zero warmups")
    if not 1 <= args.timeout <= 870:
        parser.error("controller timeout must be1..870 seconds")
    lock_fd = qualification_fd()
    if args.aggregate:
        return aggregate_shards(args, Guard(args.timeout))
    plan_path = ROOT / "docs/upgrades/q121-15/test_execution_plan.json"
    inherited_path = ROOT / "docs/upgrades/q121-01/evidence/benchmark_plan.json"
    plan, inherited = json.loads(plan_path.read_text()), json.loads(inherited_path.read_text())
    expected = {"cpu_threads": 1, "working_rss_bytes": RSS, "scratch_bytes": SCRATCH,
                "retained_bytes": RETAINED, "disk_reserve_bytes": RESERVE}
    effective, amendment = resource_policy(ROOT)
    if any(effective.get(key) != value for key, value in expected.items()):
        raise ValueError("registered resource limits differ from this bounded controller")
    if (plan["benchmarks"]["warmups"], plan["benchmarks"]["paired_alternating_repeats"],
        plan["benchmarks"]["cold_fresh_process_repeats"]) != (3, 20, 5):
        raise ValueError("registered repeat budget changed")
    if any(inherited["policy"][key] != value for key, value in
           (("numeric_threads", 1), ("warmup_repeats", 3), ("paired_alternating_repeats", 20), ("cold_fresh_process_repeats", 5))):
        raise ValueError("inherited benchmark budget changed")
    workloads = []
    for name in args.workload:
        for expanded in (tuple(ROSTER) if name == "all" else ALIASES.get(name, (name,))):
            if expanded not in workloads:
                workloads.append(expanded)
    guard = Guard(args.timeout)
    guard.check()
    parent = LANE / "public15-benchmarks"
    parent.mkdir(exist_ok=True)
    output = parent / args.name
    output.mkdir(exist_ok=False)
    harness = harness_identity()
    save(output / "registration.json", {"schema": "quantbt.q12115.public_benchmark.v2", "workloads": workloads,
        "plan_sha256": file_hash(plan_path), "inherited_plan_sha256": file_hash(inherited_path), "harness_sha256": harness,
        "limits": expected, "resource_amendment": amendment,
        "registered_total": total, "start": args.start, "pairs": pairs,
        "warmups_per_arm_this_shard": 0 if args.smoke or args.cold else 3,
        "measurement": "cold_fresh_process" if args.cold else "warm_public_call",
        "numeric_threads": 1, "admission_only": args.smoke,
        "host_identity": host_identity(), "financial_hash_schema": FINANCIAL_HASH_SCHEMA,
        "counter_schema": COUNTER_SCHEMA,
        "order": "even global repetition B0,B1,B2; odd B2,B1,B0; B2 shared by two comparisons",
        "native_policy": "B1 exact pre-patch native-import; B2 explicit compatibility-fixed native-import-v2; each artifact receipt/member digest verified",
        "partitions": "unprofiled public E2E only; internal partitions explicitly unavailable",
        "publication": "NOT_AUTHORIZED"})
    raw = (output / "samples.jsonl").open("x")
    identities, samples, errors = {}, {}, []

    def record(value):
        raw.write(encode(value) + "\n")
        raw.flush()
        os.fsync(raw.fileno())

    def admitted(worker, workload, token):
        ready = worker.read()
        record({"workload": workload, "arm": worker.arm, "session": token, **ready})
        if ready.get("type") != "ready":
            raise RuntimeError(f"arm admission error: {ready}")
        identity = ready["identity"]
        if identity["arm"] != worker.arm:
            raise ValueError("child arm identity mismatch")
        identities.setdefault(workload, {}).setdefault(worker.arm, []).append(ready)
        return ready

    def sample(worker, workload, repetition, warmup, token):
        worker.send({"op": "sample"})
        row = worker.read()
        row.update(arm=worker.arm, repetition=repetition, warmup=warmup, session=token)
        return row

    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        for workload in workloads:
            samples[workload] = []
            workers = {}
            try:
                if not args.cold:
                    for arm in ARMS:
                        workers[arm] = Worker(arm, workload, output, "warm", guard, lock_fd)
                        admitted(workers[arm], workload, "warm")
                    iterations = [(index, True) for index in range(0 if args.smoke else 3)] + [
                        (index, False) for index in range(args.start, args.start + pairs)]
                    for repetition, warmup in iterations:
                        for arm in (ARMS if repetition % 2 == 0 else ARMS[::-1]):
                            row = sample(workers[arm], workload, repetition, warmup, "warm")
                            record(row)
                            if row.get("type") != "sample" or row.get("status") != "MEASURED":
                                raise RuntimeError(f"sample failed: {row}")
                            if not warmup:
                                samples[workload].append(row)
                else:
                    for repetition in range(args.start, args.start + pairs):
                        native_ids = {}
                        for arm in (ARMS if repetition % 2 == 0 else ARMS[::-1]):
                            token = f"cold-{repetition:02d}"
                            worker = Worker(arm, workload, output, token, guard, lock_fd)
                            try:
                                ready = admitted(worker, workload, token)
                                native_ids[arm] = ready["identity"]["native_tree_sha256"]
                                row = sample(worker, workload, repetition, False, token)
                                if row.get("type") != "sample" or row.get("status") != "MEASURED":
                                    record(row)
                                    raise RuntimeError(f"cold sample failed: {row}")
                                worker.close(graceful=True)
                                row.update(cold_process_wall_ns=time.perf_counter_ns() - worker.started,
                                    cold_scope="spawn/imports/source verification/fixture/public call/evidence hashing/clean source-checked exit; not cold OS cache")
                                record(row)
                                samples[workload].append(row)
                            finally:
                                if worker in guard.processes:
                                    worker.close()
            except Exception as error:
                row = {"type": "controller_error", "workload": workload,
                       "status": "ERROR", "error_type": type(error).__name__, "error": str(error)}
                errors.append(row)
                record(row)
            finally:
                for worker in workers.values():
                    try:
                        closed = worker.close(graceful=not any(row["workload"] == workload for row in errors))
                        if closed:
                            record({"workload": workload, "arm": worker.arm, **closed})
                    except Exception as error:
                        row = {"type": "close_error", "workload": workload, "arm": worker.arm,
                               "status": "ERROR", "error": str(error)}
                        errors.append(row)
                        record(row)
            guard.check()
        unchanged = all(file_hash(Path(__file__).with_name(name)) == digest for name, digest in harness.items())
        summary = {name: [compare(rows, arm, total, args.smoke, args.cold) for arm in ("B0", "B1")]
                   for name, rows in samples.items()}
        save(output / "summary.json", {"schema": "quantbt.q12115.public_summary.v1", "identities": identities,
            "comparisons": summary, "errors": errors, "harness_unchanged": unchanged,
            "status": "ERROR" if errors or not unchanged else "MEASUREMENTS_RETAINED_NOT_A_PHASE_CERTIFICATE",
            "admission_only": args.smoke, "profiler_used": False, "raw_samples_sha256": file_hash(output / "samples.jsonl"),
            "shard_policy": "use --aggregate; never pool smoke/cold/warmups or duplicate global indices; identical host/harness/source/native/contract/fixture pins required",
            "unsupported_fixtures": {name: description for name, (_, description) in ROSTER.items() if description.startswith("UNSUPPORTED")}})
        brief = {name: [{key: row.get(key) for key in ("comparator", "gate", "ratios")}
                        for row in comparisons] for name, comparisons in summary.items()}
        print(encode({"output": str(output), "errors": len(errors), "comparisons": brief}), flush=True)
        bad = any(item["gate"] in {"REGRESSION", "NOT_COMPARABLE_CONTRACT_MISMATCH", "ERROR_NO_MATCHED_SAMPLES"}
                  for comparisons in summary.values() for item in comparisons)
        return 1 if errors or bad or not unchanged else 0
    except Exception as error:
        record({"type": "aborted", "status": "ERROR", "error_type": type(error).__name__, "error": str(error)})
        save(output / "aborted.json", {"status": "ERROR_PARTIAL_EVIDENCE", "error": str(error)})
        raise
    finally:
        for worker in list(guard.processes):
            worker.close()
        raw.close()
        (output / "samples.jsonl").chmod(0o444)
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
