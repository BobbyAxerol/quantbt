"""Bounded Stage1 native owner; one fresh case per finance command, never retry."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from . import qualify as q
from . import spot164_round as rounds
from .owner import runtime_owner

ROOT = q.ROOT
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
LANE = PARENT / "stage1-native"
ADMISSION = ROOT / "docs/upgrades/q121-16-4/stage1_native_admission.json"
SCRATCH = PARENT / "scratch/stage1-native-pytest"
TARGET = PARENT / "scratch/observation-v2-import"
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
ROLES = ("tests", "preflight", "restore", "finance", "readback")
FAMILIES, SCENARIOS, FACADES = ("index_basket", "triangular"), ("base", "adverse"), ("family", "generic")
LIMITS = dict(maximum_native_sessions=8, maximum_run_seconds=120, maximum_total_seconds=1200,
              maximum_rss_bytes=2 * 1024**3, maximum_scratch_bytes=64 * 1024**2,
              maximum_entire_phase_retained_bytes=128 * 1024**2,
              target_retained_bytes=96 * 1024**2, incremental_retained_forecast_bytes=64 * 1024**2)
TIMING_SCOPE = "GUARD_PREPARATION_THROUGH_TERMINAL_CHECK"
FINANCE_PASS = "PASS_BOUNDED_SPOT_PILOT"
PREFLIGHT_PASS = "PASS_SEALED_INPUTS_PACKET_AND_LITERAL_ORACLE_GATE"
READBACK_PASS = "PASS_EIGHT_SPOT_NATIVE_READBACK"
ACTIVE_ROUND = "original"


def configure_round(round_name="original"):
    """Explicitly select the owner namespace; importing the guard never selects it."""
    global ACTIVE_ROUND, PARENT, LANE, ADMISSION, SCRATCH, TARGET
    config = rounds.round_config(round_name)
    ACTIVE_ROUND = config["name"]
    PARENT = ROOT / rounds.ATTEMPT
    TARGET = PARENT / "scratch/observation-v2-import"
    LANE, ADMISSION, SCRATCH = (ROOT / config[k].relative_to(rounds.ROOT)
                                for k in ("lane", "admission", "scratch"))
    return dict(name=ACTIVE_ROUND, lane=LANE, admission=ADMISSION, scratch=SCRATCH)


class ResourceLimitError(ValueError):
    def __init__(self, snapshot):
        self.snapshot = snapshot
        super().__init__("Stage1 native resource guard: " + json.dumps(snapshot, sort_keys=True))


def safe_path(path):
    if path.resolve() != path:
        raise ValueError("symlink/unsafe registered path: " + str(path))
    return path


def read_json(path):
    safe_path(path)
    if not path.is_file():
        raise ValueError("missing regular evidence: " + str(path))
    return json.loads(path.read_bytes())


def evidence_digest(path):
    return q.digest(safe_path(path)) if path.is_file() else None


def validate_grant(grant):
    if (grant.get("schema") != "quantbt.q121164.stage1_native_admission.v1"
            or grant.get("status") != "OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS"):
        raise ValueError("explicit Stage1 native owner grant required")
    for name, ceiling in LIMITS.items():
        if type(grant.get(name)) is not int or not 0 < grant[name] <= ceiling:
            raise ValueError("unapproved native ceiling: " + name)
    for name, value in (("maximum_workers", 1), ("numeric_threads", 1),
                        ("maximum_network_requests", 0), ("maximum_builds", 0)):
        if type(grant.get(name)) is not int or grant[name] != value:
            raise ValueError("serial/no-network/no-build grant required: " + name)
    for name, floor in (("minimum_disk_reserve_bytes", 5 * 1024**3),
                        ("incremental_peak_forecast_bytes", 512 * 1024**2),
                        ("minimum_available_ram_bytes", 512 * 1024**2), ("minimum_free_inodes", 10_000)):
        if type(grant.get(name)) is not int or grant[name] < floor:
            raise ValueError("unapproved native resource floor: " + name)
    expected = dict(allowed_roles=list(ROLES), families=list(FAMILIES), scenarios=list(SCENARIOS),
                    facades=list(FACADES), evidence_root=str(LANE.relative_to(ROOT)),
                    scratch_roots=[str(p.relative_to(ROOT)) for p in (SCRATCH, TARGET)],
                    native_candidate=str((PARENT / "native-candidate-observation-v2.json").relative_to(ROOT)),
                    pure_gate=str((PARENT / "stage1-pure/commands/preflight-01/gate.json").relative_to(ROOT)))
    if any(grant.get(k) != v for k, v in expected.items()):
        raise ValueError("unregistered native roles/cases/evidence/scratch")
    for name in ("pure_gate_sha256", "native_wheel_sha256", "native_extension_sha256"):
        value = grant.get(name)
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("invalid artifact identity: " + name)
    return rounds.validate_round_grant(grant) if ACTIVE_ROUND == "bands-v2" else grant


def roster():
    folder = safe_path(ROOT / "tests/tools")
    paths = sorted(folder.glob("test_spot164_*.py"))
    if not paths or any(not safe_path(p).is_file() for p in paths):
        raise ValueError("nonempty real frozen Stage1 test roster required")
    return [str(p.relative_to(ROOT)) for p in paths]


def source_pins():
    """Walk source directly: qualification must not spawn git or import runtime."""
    paths = [safe_path(ADMISSION)]
    for scope in ("src", "rust", "tools", "tests"):
        root = safe_path(ROOT / scope)
        if not root.is_dir():
            raise ValueError("missing source tree: " + scope)
        for directory, folders, files in os.walk(root):
            folders[:] = sorted(n for n in folders if n not in
                                {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".hypothesis"}
                                and not (scope == "rust" and n == "target"))
            for name in folders:
                safe_path(Path(directory) / name)
            paths.extend(Path(directory) / n for n in sorted(files) if not n.endswith((".pyc", ".pyo")))
    if any(not safe_path(p).is_file() for p in paths):
        raise ValueError("missing/nonregular source pin")
    return {str(p.relative_to(ROOT)): q.digest(p) for p in sorted(paths)}


def financial_custody():
    snapshot = {}
    for name, count in (("native-session-intents", 16), ("traded-financing/native-session-intents", 4),
                        ("long-campaign/native-session-intents", 9)):
        folder = safe_path(PARENT / name)
        paths = sorted(folder.iterdir()) if folder.is_dir() else []
        if len(paths) != count or any(not safe_path(p).is_file() or p.suffix != ".json" for p in paths):
            raise ValueError("historical financial intent count changed: " + name)
        snapshot[name] = {p.name: q.digest(p) for p in paths}
    if ACTIVE_ROUND == "bands-v2":
        grant = rounds.validate_round_grant(read_json(ADMISSION))
        snapshot["stage1-native"] = grant["protected_original_pins"]
    return snapshot


def resources(grant, *, forecast=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch = sum(q.scratch_bytes(safe_path(p)) for p in (SCRATCH, TARGET))
    retained = q.retained_bytes(PARENT)
    rss = q.owned_rss(os.getpid())
    snapshot = dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                    available_ram_bytes=ram, scratch_bytes=scratch, retained_bytes=retained, tree_rss_bytes=rss)
    if (snapshot["free_bytes"] < grant["minimum_disk_reserve_bytes"] + grant["incremental_peak_forecast_bytes"]
            or fs.f_favail < grant["minimum_free_inodes"] or ram < grant["minimum_available_ram_bytes"]
            or scratch > grant["maximum_scratch_bytes"] or rss > grant["maximum_rss_bytes"]
            or retained + (grant["incremental_retained_forecast_bytes"] if forecast else 0)
            > grant["maximum_entire_phase_retained_bytes"]):
        raise ResourceLimitError(snapshot)
    return snapshot


def history():
    folder = safe_path(LANE / "commands")
    records = []
    for out in sorted(folder.iterdir()) if folder.exists() else ():
        if not safe_path(out).is_dir():
            raise ValueError("nonterminal prior owner; irregular command")
        entry, receipt = read_json(out / "entry.json"), read_json(out / "receipt.json")
        cost = receipt.get("wall_seconds")
        if (type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0
                or receipt.get("timing_scope") != TIMING_SCOPE):
            raise ValueError("unknown prior aggregate cost")
        if (entry.get("role") not in ROLES or receipt.get("status") not in ("PASS", "FAIL_RETAINED")
                or receipt.get("entry_sha256") != q.digest(out / "entry.json")):
            raise ValueError("prior command custody failed")
        records.append((out, entry, receipt))
    records.sort(key=lambda item: item[1].get("ordinal", 0))
    if [e.get("ordinal") for _, e, _ in records] != list(range(1, len(records) + 1)):
        raise ValueError("prior command ordering unknown")
    if ACTIVE_ROUND == "bands-v2":
        inherited = rounds.inherited_seconds(read_json(ADMISSION))
        costs, spent = [inherited], 0
        for _, _, receipt in records:
            costs.append(receipt["wall_seconds"])
            total = receipt.get("aggregate_wall_seconds")
            delta, cumulative = receipt.get("new_native_sessions"), receipt.get("cumulative_native_sessions")
            native = receipt.get("native_intents")
            if type(delta) is not int or delta not in (0, 1):
                raise ValueError("unknown successor session debit")
            spent += delta
            if (type(total) not in (int, float) or not math.isfinite(total)
                    or total < math.fsum(costs) - 1e-9
                    or type(cumulative) is not int or not 2 + spent <= cumulative <= 10
                    or not isinstance(native, dict) or len(native) != spent or spent > 8):
                raise ValueError("successor cumulative cost/session budget reset")
    return records


def used_seconds():
    records = history()
    if ACTIVE_ROUND == "bands-v2":
        return math.fsum([rounds.inherited_seconds(read_json(ADMISSION)),
                          *(r["wall_seconds"] for _, _, r in records)])
    return sum(r["wall_seconds"] for _, _, r in records)


def case_key(family, scenario, facade):
    if family not in FAMILIES or scenario not in SCENARIOS or facade not in FACADES:
        raise ValueError("explicit registered family/scenario/facade required")
    return "-".join((family, scenario, facade))


def intents():
    folder = safe_path(LANE / "native-session-intents")
    paths = sorted(folder.iterdir()) if folder.exists() else []
    if len(paths) > 8 or [p.name for p in paths] != [f"{i:02}.json" for i in range(1, len(paths) + 1)]:
        raise ValueError("native intent ceiling/ordering changed")
    records, keys = [], set()
    allowed = {case_key(f, s, a) for f in FAMILIES for s in SCENARIOS for a in FACADES}
    for path in paths:
        item = read_json(path)
        if item.get("key") not in allowed or item["key"] in keys:
            raise ValueError("invalid/duplicate native case; no retry")
        output = ROOT / item["output"]
        if output != LANE / item["key"]:
            raise ValueError("unregistered native intent output")
        keys.add(item["key"])
        records.append((path, item))
    return records


def admit_session(ledger, key, maximum=8):
    """Child calls immediately before creating its create-only intent, before simulate."""
    if os.environ.get("Q121_SPOT_NATIVE_OWNER") != "APPROVED_SERIAL_GUARD":
        raise ValueError("use Stage1 native serial owner")
    if ledger != LANE / "native-session-intents" or type(maximum) is not int or not 0 < maximum <= 8:
        raise ValueError("unregistered native ledger/ceiling")
    allowed = {case_key(f, s, a) for f in FAMILIES for s in SCENARIOS for a in FACADES}
    previous = intents()
    if ACTIVE_ROUND == "bands-v2":
        grant = validate_grant(read_json(ADMISSION))
        maximum = min(maximum, grant["maximum_native_sessions"],
                      grant["maximum_total_tranche_sessions"] - grant["original_native_sessions"])
    if key not in allowed or len(previous) >= maximum or any(item["key"] == key for _, item in previous):
        raise ValueError("native case exhausted/duplicate; no retry")
    for _, item in previous:
        if read_json(ROOT / item["output"] / "receipt.json").get("status") != FINANCE_PASS:
            raise ValueError("prior native ledger incomplete/failed; no retry")
    return len(previous) + 1


def command_for(role, family, scenario, facade, out):
    base = [PYTHON, "-B", "-s", "-m"]
    if role in ("tests", "preflight"):
        return base + ["tools.q121_runtime.spot164_native_prepare", "--role", role, "--output", str(out / "gate.json"),
                       "--basetemp", str(SCRATCH / (out.name + "-fixtures")), "--junit", str(out / "junit.xml")]
    if role == "restore":
        return base + ["tools.q121_runtime.observation164_candidate", "--restore"]
    if role == "finance":
        case_key(family, scenario, facade)
        return base + ["tools.q121_runtime.spot164_native_execute", "--family", family,
                       "--scenario", scenario, "--facade", facade]
    if role == "readback":
        return base + ["tools.q121_runtime.spot164_native_readback", "--output", str(out / "cold.json")]
    raise ValueError("unregistered native role")


def environment(role, out=None):
    if role not in ROLES:
        raise ValueError("unregistered native environment")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "PYTEST_", "Q121_", "QUANTBT_"))}
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", Q121_SPOT_NATIVE_OWNER="APPROVED_SERIAL_GUARD",
               TMPDIR=str(SCRATCH), TMP=str(SCRATCH), TEMP=str(SCRATCH),
               NUMBA_CACHE_DIR=str(SCRATCH / "numba"), MPLCONFIGDIR=str(SCRATCH / "matplotlib"),
               HYPOTHESIS_STORAGE_DIRECTORY=str(SCRATCH / "hypothesis"))
    env.update({k: "1" for k in ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                               "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS", "ARROW_NUM_THREADS", "ARROW_IO_THREADS",
                               "VECLIB_MAXIMUM_THREADS", "RUST_TEST_THREADS", "RAYON_NUM_THREADS")})
    if role in ("finance", "readback"):
        env["PYTHONPATH"] = str(TARGET) + os.pathsep + env["PYTHONPATH"]
    if ACTIVE_ROUND == "bands-v2":
        env["Q121_SPOT_NATIVE_ROUND"] = "bands-v2"
    if out is not None:
        env.update(Q121_SPOT_NATIVE_PARENT_COMMAND=str(out), Q121_SPOT_NATIVE_ENTRY=str(out / "entry.json"))
    return env


def candidate(grant, pins, *, staged):
    spec_path = ROOT / grant["native_candidate"]
    spec = read_json(spec_path)
    build_path = PARENT / "observation-v2-native-build-01/receipt.json"
    core_path = PARENT / "observation-v2-native-regression-01/receipt.json"
    for receipt_path, prefixes in ((build_path, ("rust/",)), (core_path, ("src/", "rust/"))):
        receipt = read_json(receipt_path)
        source_path = receipt_path.with_name("source-pins.json")
        qualified = read_json(source_path)
        expected = {k: v for k, v in qualified.items() if k.startswith(prefixes)}
        code_suffixes = {".py", ".pyi", ".rs", ".toml", ".lock", ".c", ".h", ".so"}
        additional_code = {k for k in pins if k.startswith(prefixes) and k not in expected
                           and Path(k).suffix in code_suffixes}
        if (receipt.get("status") != "PASS" or receipt.get("source_unchanged") is not True
                or receipt.get("source_pins_sha256") != q.digest(source_path)
                or any(not any(k.startswith(prefix) for k in expected) for prefix in prefixes)
                or expected != {k: pins.get(k) for k in expected} or additional_code):
            raise ValueError("qualified core/Rust source custody mismatch")
    wheel = safe_path(ROOT / spec["wheel"])
    if (not wheel.is_relative_to(PARENT / "native-wheel-observation-v2") or wheel.suffix != ".whl"
            or spec.get("build_receipt") != str(build_path.relative_to(ROOT))
            or spec.get("build_role") != "NON_PROFILING_LOCAL_CANDIDATE"
            or spec.get("site_packages_modified") is not False
            or spec.get("wheel_sha256") != grant["native_wheel_sha256"]
            or q.digest(wheel) != grant["native_wheel_sha256"]):
        raise ValueError("exact qualified native wheel required")
    members = spec["files"]
    extensions = [v for k, v in members.items() if k.endswith(".so")]
    if not members or extensions != [grant["native_extension_sha256"]]:
        raise ValueError("exact native extension identity required")
    for name, expected in members.items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("unsafe native member")
        if staged and (not safe_path(TARGET / path).is_file() or q.digest(TARGET / path) != expected):
            raise ValueError("exact restored native staging required")
    if staged:
        actual = {str(p.relative_to(TARGET)) for p in TARGET.rglob("*") if safe_path(p).is_file()}
        if actual != set(members):
            raise ValueError("unexpected native staging members")
    return {"candidate_sha256": q.digest(spec_path), "wheel_sha256": q.digest(wheel)}


def latest_pass(records, role, pins):
    previous = [item for item in records if item[1]["role"] == role]
    if not previous:
        raise ValueError("latest same-source PASS required: " + role)
    out, entry, receipt = previous[-1]
    source = out / "source-pins.json"
    if (receipt["status"] != "PASS" or receipt.get("source_unchanged") is not True
            or receipt.get("financial_intents_unchanged") is not True or receipt.get("roster_unchanged") is not True
            or receipt.get("source_pins_sha256") != q.digest(source) or read_json(source) != pins
            or entry.get("admission_sha256") != q.digest(ADMISSION)):
        raise ValueError("latest same-source PASS required: " + role)
    for name, digest in receipt.get("output_sha256", {}).items():
        if Path(name).name != name or q.digest(safe_path(out / name)) != digest:
            raise ValueError("prerequisite output custody changed")
    if role in ("tests", "preflight") and preparation_output(role, out) != receipt.get("output_sha256"):
        raise ValueError("prerequisite pure output custody incomplete")
    return out


def preparation_output(role, out):
    boundary = read_json(out / "pure-boundary.json")
    if (boundary.get("status") != "PASS_PURE_BOUNDARY" or type(boundary.get("violation_count")) is not int
            or boundary["violation_count"] != 0):
        raise ValueError("pure deny boundary failed, including caught attempts")
    names = ["pure-boundary.json"]
    if role == "tests":
        path = safe_path(out / "junit.xml")
        suites = list(ET.parse(path).getroot().iter("testsuite"))
        if (not suites or sum(int(s.get("tests", "0")) for s in suites) <= 0
                or any(int(s.get(k, "0")) for s in suites for k in ("failures", "errors", "skipped"))):
            raise ValueError("complete passing non-skipped tests required")
        names.append("junit.xml")
    else:
        if read_json(out / "gate.json").get("status") != PREFLIGHT_PASS:
            raise ValueError("native preparation gates did not pass")
        names.append("gate.json")
    return {name: q.digest(out / name) for name in names}


def stop_child(child):
    if child is None:
        return None
    if child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
    return child.wait()


def finance_case_accepted(folder):
    return read_json(folder / "receipt.json").get("status") == FINANCE_PASS


def finance_command_accepted(out, entry, receipt, pins):
    return (receipt["status"] == "PASS" and receipt.get("source_unchanged") is True
            and read_json(out / "source-pins.json") == pins)


def readback_accepted(out):
    status = read_json(out / "cold.json").get("status")
    return status == READBACK_PASS or (status == "STOPPED_SCOPE_RECONCILED_NOT_ACCEPTED"
                                      and (LANE / "scope-stop.json").is_file())


def inherited_seconds(grant):
    return rounds.inherited_seconds(grant) if ACTIVE_ROUND == "bands-v2" else 0


def scope_continuation_allowed(pins):
    """Stopped finance stays denied unless an explicit owner binds a cold recovery."""
    return False


def run(args, lock_fd, *, started=None, original_native_sessions=0):
    started = time.monotonic() if started is None else started
    if not args.name.isascii() or not args.name.replace("-", "").isalnum():
        raise ValueError("safe fresh native command name required")
    if args.role != "finance" and any(getattr(args, k, None) is not None for k in ("family", "scenario", "facade")):
        raise ValueError("case arguments are finance-only")
    command = command_for(args.role, args.family, args.scenario, args.facade, LANE / "commands" / args.name)
    grant = validate_grant(read_json(ADMISSION))
    records = history()
    inherited = inherited_seconds(grant)
    prior = math.fsum([inherited, *(r["wall_seconds"] for _, _, r in records)])
    out = safe_path(LANE / "commands" / args.name)
    out.mkdir(parents=True, exist_ok=False)
    entry = dict(role=args.role, command=command, ordinal=len(records) + 1,
                 captured_utc=datetime.now(timezone.utc).isoformat(), admission_sha256=q.digest(ADMISSION),
                 prior_wall_seconds=prior, remaining_seconds=grant["maximum_total_seconds"] - prior,
                 configuration=vars(args), pure_boundary_required=args.role in ("tests", "preflight"))
    if ACTIVE_ROUND == "bands-v2":
        entry.update(round=ACTIVE_ROUND, inherited_wall_seconds=inherited, original_native_sessions=2)
    q.save(out / "entry.json", entry)
    pins, custody, old_intents, initial, terminal, outputs = None, None, None, {}, {}, {}
    native_custody, custody_sha256, current, new_count = None, None, None, None
    peak, scratch_peak, retained_peak, code, reason, child = 0, 0, 0, None, None, None
    checks = dict(source_unchanged=False, financial_intents_unchanged=False, roster_unchanged=False)
    tests = None

    def sample(*, forecast=False):
        nonlocal peak, scratch_peak, retained_peak
        try:
            snapshot = resources(grant, forecast=forecast)
        except ResourceLimitError as error:
            peak = max(peak, error.snapshot["tree_rss_bytes"])
            scratch_peak = max(scratch_peak, error.snapshot["scratch_bytes"])
            retained_peak = max(retained_peak, error.snapshot["retained_bytes"])
            raise
        peak = max(peak, snapshot["tree_rss_bytes"])
        scratch_peak = max(scratch_peak, snapshot["scratch_bytes"])
        retained_peak = max(retained_peak, snapshot["retained_bytes"])
        elapsed = time.monotonic() - started
        if prior + elapsed >= grant["maximum_total_seconds"] or (args.role == "finance" and elapsed >= grant["maximum_run_seconds"]):
            raise ValueError("native aggregate/per-finance wall guard")
        return snapshot

    try:
        with (out / "command.log").open("x") as log:
            initial = sample(forecast=not records)
            pins, custody, tests = source_pins(), financial_custody(), roster()
            q.save(out / "source-pins.json", pins)
            q.save(out / "test-roster.json", tests)
            baseline = LANE / "financial-custody.json"
            if not baseline.exists():
                if records:
                    raise ValueError("missing initial historical custody")
                q.save(baseline, custody)
            if read_json(baseline) != custody:
                raise ValueError("historical financial custody changed between commands")
            custody_sha256 = q.digest(baseline)
            if records and records[0][2].get("financial_custody_sha256") != custody_sha256:
                raise ValueError("initial historical custody seal changed")
            old_intents = {p.name: q.digest(p) for p, _ in intents()}
            if records and records[-1][2].get("native_intents") != old_intents:
                raise ValueError("native intent custody changed between commands")
            if q.digest(safe_path(ROOT / grant["pure_gate"])) != grant["pure_gate_sha256"]:
                raise ValueError("sealed original four-request gate changed")
            if args.role in ("preflight", "restore", "finance"):
                latest_pass(records, "tests", pins)
            if args.role in ("restore", "finance"):
                latest_pass(records, "preflight", pins)
            if args.role == "restore":
                if TARGET.exists() or TARGET.is_symlink():
                    raise ValueError("restore requires absent registered staging; no overwrite")
                native_custody = candidate(grant, pins, staged=False)
            if args.role in ("finance", "readback"):
                native_custody = candidate(grant, pins, staged=True)
            if args.role == "finance":
                if (LANE / "scope-stop.json").exists() and not scope_continuation_allowed(pins):
                    raise ValueError("pilot behavior gate stopped this scope; owner-approved successor required")
                restored = latest_pass(records, "restore", pins)
                if read_json(restored / "receipt.json").get("native_artifacts") != native_custody:
                    raise ValueError("exact restore receipt artifact custody changed")
                for previous_out, previous, receipt in records:
                    if previous["role"] == "finance" and not finance_command_accepted(
                            previous_out, previous, receipt, pins):
                        raise ValueError("prior finance failed/source changed; no automatic financial retry")
                # The parent performs the same ledger check without trusting an inherited token.
                key = case_key(args.family, args.scenario, args.facade)
                previous = intents()
                completed = {case_key(*(e["configuration"][k] for k in ("family", "scenario", "facade")))
                             for _, e, _ in records if e["role"] == "finance"}
                if completed != {i["key"] for _, i in previous}:
                    raise ValueError("native finance parent/intent completion differs")
                if len(previous) >= grant["maximum_native_sessions"] or any(i["key"] == key for _, i in previous):
                    raise ValueError("native session exhausted/duplicate; no retry")
                if any(not finance_case_accepted(ROOT / i["output"]) for _, i in previous):
                    raise ValueError("prior native ledger incomplete/failed; no retry")
            safe_path(SCRATCH).mkdir(parents=True, exist_ok=True)
            if ACTIVE_ROUND == "bands-v2":
                rounds.validate_round_grant(grant)
            sample()
            child = subprocess.Popen(command, cwd=ROOT, env=environment(args.role, out), stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(lock_fd,))
            try:
                while child.poll() is None:
                    sample()
                    time.sleep(.05)
            finally:
                code = stop_child(child)
            sample()
    except BaseException as error:
        reason = type(error).__name__ + ":" + str(error)
        if child is not None:
            code = stop_child(child)
    try:
        if ACTIVE_ROUND == "bands-v2":
            rounds.validate_round_grant(grant)
        checks = dict(source_unchanged=pins is not None and source_pins() == pins,
                      financial_intents_unchanged=custody is not None and financial_custody() == custody,
                      roster_unchanged=tests is not None and roster() == tests)
        if not all(checks.values()):
            raise ValueError("terminal source/roster/historical custody changed")
        if q.digest(safe_path(ROOT / grant["pure_gate"])) != grant["pure_gate_sha256"]:
            raise ValueError("sealed original four-request gate changed during command")
        if native_custody is not None and candidate(grant, pins, staged=True) != native_custody:
            raise ValueError("native artifact custody changed during command")
        current = {p.name: q.digest(p) for p, _ in intents()}
        if old_intents is None or any(current.get(n) != d for n, d in old_intents.items()):
            raise ValueError("existing native intent custody changed")
        new_count = len(current) - len(old_intents)
        if new_count != (1 if args.role == "finance" and code == 0 else 0) and not (
                args.role == "finance" and code != 0 and new_count in (0, 1)):
            raise ValueError("unapproved native intent delta")
        if args.role in ("tests", "preflight"):
            outputs = preparation_output(args.role, out)
        elif args.role == "restore":
            if native_custody is None:
                raise ValueError("restore did not verify qualified artifact custody")
        elif args.role == "finance":
            new = [i for p, i in intents() if p.name not in old_intents]
            if len(new) != 1 or new[0]["key"] != case_key(args.family, args.scenario, args.facade):
                raise ValueError("finance child did not seal its exact one-session intent")
            if read_json(ROOT / new[0]["output"] / "receipt.json").get("status") != FINANCE_PASS:
                raise ValueError("finance child failed; no automatic financial retry")
        else:
            if not readback_accepted(out):
                raise ValueError("cold readback failed")
            outputs = {"cold.json": q.digest(out / "cold.json")}
            if (out / "pure-boundary.json").is_file():
                outputs["pure-boundary.json"] = q.digest(out / "pure-boundary.json")
        terminal = sample()
    except BaseException as error:
        reason = reason or type(error).__name__ + ":" + str(error)
        try:
            terminal = resources(grant)
        except ResourceLimitError as resource_error:
            terminal = resource_error.snapshot
            reason += "; terminal:" + str(resource_error)
        except (ValueError, OSError) as resource_error:
            reason += "; terminal:" + str(resource_error)
    bindings = dict(entry_sha256=q.digest(out / "entry.json"),
                    source_pins_sha256=evidence_digest(out / "source-pins.json"),
                    log_sha256=evidence_digest(out / "command.log"))
    elapsed = time.monotonic() - started
    if prior + elapsed > grant["maximum_total_seconds"] or (args.role == "finance" and elapsed > grant["maximum_run_seconds"]):
        reason = reason or "native aggregate/per-finance budget exceeded during terminal checks"
    receipt = dict(status="PASS" if code == 0 and reason is None and all(checks.values()) else "FAIL_RETAINED",
                   exit_code=code, stop_reason=reason, wall_seconds=elapsed, timing_scope=TIMING_SCOPE, **checks,
                   aggregate_wall_seconds=prior + elapsed, new_native_sessions=new_count,
                   cumulative_native_sessions=len(current) if current is not None else None, native_intents=current,
                   financial_custody_sha256=custody_sha256,
                   initial_resources=initial, terminal=terminal, peak_tree_rss_bytes=peak,
                   peak_scratch_bytes=scratch_peak, peak_retained_bytes=retained_peak,
                   **bindings, output_sha256=outputs,
                   native_artifacts=native_custody,
                   single_owner_lock=".maturin/q121-runtime-owner.lock",
                   publication="NOT_AUTHORIZED")
    if ACTIVE_ROUND == "bands-v2":
        receipt.update(round=ACTIVE_ROUND, inherited_wall_seconds=inherited,
                       successor_native_sessions=len(current) if current is not None else None,
                       cumulative_native_sessions=2 + len(current) if current is not None else None)
    if original_native_sessions:
        receipt.update(original_native_sessions=original_native_sessions,
                       successor_native_sessions=len(current) if current is not None else None,
                       cumulative_native_sessions=original_native_sessions + len(current) if current is not None else None)
    q.save(out / "receipt.json", receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["status"] == "PASS" else 1


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--round", choices=("original", "bands-v2"), default="original")
    parser.add_argument("--role", choices=ROLES, required=True)
    parser.add_argument("--family", choices=FAMILIES)
    parser.add_argument("--scenario", choices=SCENARIOS)
    parser.add_argument("--facade", choices=FACADES)
    args = parser.parse_args()
    configure_round(args.round)

    def interrupted(_number, _frame):
        raise InterruptedError("Stage1 native owner interrupted")

    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121-16-4-stage1-native",
                           command=sys.argv, inherit_to_child=True) as owner:
            return run(args, owner["lock_fd"], started=started)
    finally:
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
