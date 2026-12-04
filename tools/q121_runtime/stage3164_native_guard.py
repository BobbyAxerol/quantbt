"""Explicit Stage 3 bindings for the existing serial native owner.

Importing this module never configures the owner or restores/imports native
code. Only a separately pinned cold reconciliation may admit the seven unspent
cases; no financial account retry is allowed.
"""
import argparse
import math
import os
import signal
import sys
import time

from . import spot164_native_guard as shared
from . import stage3164_guard as predecessor
from .owner import runtime_owner

q = shared.q
ROOT = q.ROOT
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
LANE = PARENT / "stage3-native"
SCRATCH = PARENT / "scratch/stage3-native-pytest"
TARGET = PARENT / "scratch/observation-v2-import"
DOCS = ROOT / "docs/upgrades/q121-16-4"
ADMISSION = DOCS / "stage3_native_admission.json"
PROPOSAL = DOCS / "STAGE3_NATIVE_ADMISSION.md"
INVENTORY = DOCS / "STAGE3_NATIVE_INVENTORY.md"
PURE_GATE = PARENT / "stage3-pure/commands/preflight-02/gate.json"
PURE_CLOSEOUT = PARENT / "stage3-pure/docs-final-01/receipt.json"
PURE_GATE_SHA256 = "d4da3f2648c63ea04e138a3c7f517e428823b419f6f25cc4d2dbb9cd1b112646"
PURE_CLOSEOUT_SHA256 = "1064cb8c1a79da194cca34ca02592c9efc1c11281c28ea6e7b303461dfc776f5"
PURE_CLOSEOUT_PASS = "PASS_STAGE3_CODE_PURE_LOCAL_CLOSEOUT_NOT_FINANCIAL"
FAMILIES = ("calendar_spread", "portfolio")
SCENARIOS = ("base", "adverse")
FACADES = ("family", "generic")
ROLES = ("tests", "preflight", "restore", "finance", "readback")
OWNER_ENV = "Q121_STAGE3_NATIVE_OWNER"
FINANCE_PASS = "PASS_BOUNDED_STAGE3_PILOT"
PREFLIGHT_PASS = "PASS_STAGE3_NATIVE_PREPARATION"
READBACK_PASS = "PASS_EIGHT_STAGE3_NATIVE_READBACK"
REQUIRED_TESTS = ("test_stage3164_native_oracle", "test_stage3164_calendar_actual",
                  "test_stage3164_shared_actual", "test_stage3164_immutable_history",
                  "test_stage3164_native_recovery")
AFFECTED_TESTS = ("test_spot164_native_guard.py", "test_stage2164_guard.py")
LIMITS = dict(maximum_native_sessions=8, maximum_run_seconds=120, maximum_total_seconds=1200,
    maximum_rss_bytes=2 * 1024**3, maximum_scratch_bytes=64 * 1024**2,
    maximum_entire_phase_retained_bytes=128 * 1024**2, target_retained_bytes=128 * 1024**2,
    incremental_retained_forecast_bytes=32 * 1024**2)
_SOURCE = shared.source_pins
_ENVIRONMENT = shared.environment
_FINANCE_COMMAND = shared.finance_command_accepted
_OLD_ADMISSION = shared.ADMISSION


def validate_grant(grant):
    expected = dict(schema="quantbt.q121164.stage3_native_admission.v1",
        status="OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS",
        families=list(FAMILIES), scenarios=list(SCENARIOS), facades=list(FACADES),
        allowed_roles=list(ROLES), evidence_root=str(LANE.relative_to(ROOT)),
        scratch_roots=[str(path.relative_to(ROOT)) for path in (SCRATCH, TARGET)],
        native_candidate=str((PARENT / "native-candidate-observation-v2.json").relative_to(ROOT)),
        pure_gate=str(PURE_GATE.relative_to(ROOT)), pure_gate_sha256=PURE_GATE_SHA256,
        pure_closeout=str(PURE_CLOSEOUT.relative_to(ROOT)), pure_closeout_sha256=PURE_CLOSEOUT_SHA256)
    if any(grant.get(key) != value for key, value in expected.items()):
        raise ValueError("explicit Stage3 native grant and exact predecessor seals required")
    for key, ceiling in LIMITS.items():
        if type(grant.get(key)) is not int or not 0 < grant[key] <= ceiling:
            raise ValueError("unapproved Stage3 native ceiling: " + key)
    for key, value in (("maximum_workers", 1), ("numeric_threads", 1),
                       ("maximum_network_requests", 0), ("maximum_builds", 0),
                       ("read_only_diagnosis_charge_seconds", 5)):
        if type(grant.get(key)) is not int or grant[key] != value:
            raise ValueError("serial/no-network/no-build grant and diagnosis charge required: " + key)
    for key, floor in (("minimum_disk_reserve_bytes", 5 * 1024**3),
                       ("incremental_peak_forecast_bytes", 512 * 1024**2),
                       ("minimum_available_ram_bytes", 512 * 1024**2), ("minimum_free_inodes", 10000)):
        if type(grant.get(key)) is not int or grant[key] < floor:
            raise ValueError("unapproved Stage3 native resource floor: " + key)
    for key in ("native_wheel_sha256", "native_extension_sha256"):
        value = grant.get(key)
        if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("exact native artifact digest required: " + key)
    return grant


def roster():
    folder = shared.safe_path(ROOT / "tests/tools")
    paths = list(folder.glob("test_stage3164_*.py"))
    paths.extend(folder / name for name in AFFECTED_TESTS)
    old_native = folder / "test_stage2164_native_guard.py"
    if old_native.exists() or old_native.is_symlink():
        paths.append(old_native)
    if (not paths or any(not shared.safe_path(path).is_file() for path in paths)
        or not set(REQUIRED_TESTS) <= {path.stem for path in paths}):
        raise ValueError("complete Stage3 actual-shaped and affected shared-guard roster required")
    return sorted({str(path.relative_to(ROOT)) for path in paths})


def source_pins():
    pins = _SOURCE()
    documents = (_OLD_ADMISSION, predecessor.ADMISSION, predecessor.PROPOSAL,
                 predecessor.INVENTORY, ADMISSION, PROPOSAL, INVENTORY)
    pins.update({str(path.relative_to(ROOT)): q.digest(shared.safe_path(path)) for path in documents})
    for name in ("stage3_native_recovery.json", "STAGE3_COLD_RECOVERY.md"):
        path = DOCS / name
        if path.is_file():
            pins[str(path.relative_to(ROOT))] = q.digest(shared.safe_path(path))
    return pins


def original_pure_gate():
    grant = validate_grant(shared.read_json(ADMISSION))
    for path, key in ((PURE_GATE, "pure_gate_sha256"), (PURE_CLOSEOUT, "pure_closeout_sha256")):
        if q.digest(shared.safe_path(path)) != grant[key]:
            raise ValueError("original Stage3 pure seal changed")
    gate, closeout = shared.read_json(PURE_GATE), shared.read_json(PURE_CLOSEOUT)
    if (gate.get("schema") != "quantbt.q121164.stage3_pure_gate.v1"
        or gate.get("status") != predecessor.PREFLIGHT_PASS
        or closeout.get("status") != PURE_CLOSEOUT_PASS
        or any(type(document.get(key)) is not int or document[key] != 0
               for document in (gate, closeout) for key in
               ("new_native_sessions", "native_imports", "native_restorations", "builds", "network_requests"))):
        raise ValueError("completed Stage3 code/pure closeout required, not a financial certificate")
    rows = gate.get("requests")
    if (type(rows) is not list or len(rows) != 4
        or any(type(row) is not dict for row in rows)
        or {(row.get("family"), row.get("scenario")) for row in rows}
        != {(family, scenario) for family in FAMILIES for scenario in SCENARIOS}):
        raise ValueError("four exact originally sealed Stage3 requests required")
    return PURE_GATE, gate


def financial_custody():
    original_pure_gate()
    # The predecessor's opt-in permits only this exact staging root. Everything
    # else, including its historical failure/reconciliation custody, stays strict.
    if TARGET.exists() or TARGET.is_symlink():
        grant = validate_grant(shared.read_json(ADMISSION))
        shared.candidate(grant, source_pins(), staged=True)
        result = predecessor.custody(require_absent_native_staging=False)
    else:
        result = predecessor.custody()
    folder = shared.safe_path(PARENT / "stage3-pure")
    files = []
    for path in sorted(folder.rglob("*")):
        shared.safe_path(path)
        if path.is_file():
            files.append(path)
        elif not path.is_dir():
            raise ValueError("irregular original Stage3 pure evidence")
    result["stage3-pure"] = {str(path.relative_to(ROOT)): q.digest(path) for path in files}
    return result


def case_key(family, scenario, facade):
    if family not in FAMILIES or scenario not in SCENARIOS or facade not in FACADES:
        raise ValueError("registered Stage3 family/scenario/facade required")
    return "-".join((family, scenario, facade))


def command_for(role, family, scenario, facade, out):
    base = [shared.PYTHON, "-B", "-s", "-m"]
    if role in ("tests", "preflight"):
        return base + ["tools.q121_runtime.stage3164_native_prepare", "--role", role,
            "--output", str(out / "gate.json"), "--basetemp", str(SCRATCH / (out.name + "-fixtures")),
            "--junit", str(out / "junit.xml")]
    if role == "restore":
        return base + ["tools.q121_runtime.observation164_candidate", "--restore"]
    if role == "finance":
        case_key(family, scenario, facade)
        return base + ["tools.q121_runtime.stage3164_native_execute", "--family", family,
                       "--scenario", scenario, "--facade", facade]
    if role == "readback":
        module = "stage3164_native_recovery" if out.name == "reconcile-first-01" else "stage3164_native_readback"
        return base + ["tools.q121_runtime." + module, "--output", str(out / "cold.json")]
    raise ValueError("unregistered Stage3 native role")


def environment(role, out=None):
    env = _ENVIRONMENT(role, out)
    env[OWNER_ENV] = "APPROVED_SERIAL_GUARD"
    return env


def finance_case_accepted(folder):
    if shared.read_json(folder / "receipt.json").get("status") == FINANCE_PASS:
        return True
    from .stage3164_native_recovery import recovered
    return recovered(folder)


def finance_command_accepted(out, entry, receipt, pins):
    if (_FINANCE_COMMAND(out, entry, receipt, pins)
        and receipt.get("financial_intents_unchanged") is True
        and receipt.get("roster_unchanged") is True
        and entry.get("role") == "finance"
        and entry.get("admission_sha256") == q.digest(ADMISSION)
        and receipt.get("source_pins_sha256") == q.digest(out / "source-pins.json")):
        return True
    if out != LANE / "commands/calendar-base-family":
        return False
    from .stage3164_native_recovery import recovered
    return recovered(LANE / "calendar_spread-base-family", pins)


def readback_accepted(out):
    cold = shared.read_json(out / "cold.json")
    if cold.get("status") == READBACK_PASS:
        return True
    from .stage3164_native_recovery import authority, AUTHORITY, PASS, COMMAND
    if out != LANE / "commands" / COMMAND:
        return False
    grant = authority()
    return (cold.get("status") == PASS and cold.get("new_native_sessions") == 0
        and cold.get("failed_receipts_preserved") is True
        and cold.get("protected_pins") == grant["protected_pins"]
        and cold.get("authority_sha256") == q.digest(AUTHORITY)
        and cold.get("pure_boundary", {}).get("status") == "PASS_PURE_BOUNDARY"
        and cold.get("pure_boundary", {}).get("violation_count") == 0
        and all(cold.get(name + "_sha256") == q.digest(out / (name + ".json"))
                for name in ("oracle", "policy-check", "command-check")))


def admit_session(ledger, key, maximum=8):
    """Validate the create-only debit immediately before the child's native run."""
    if os.environ.get(OWNER_ENV) != "APPROVED_SERIAL_GUARD":
        raise ValueError("Stage3 serial owner required")
    if (ledger != LANE / "native-session-intents" or type(maximum) is not int
        or not 0 < maximum <= 8):
        raise ValueError("registered Stage3 ledger/ceiling required")
    grant = validate_grant(shared.read_json(ADMISSION))
    maximum = min(maximum, grant["maximum_native_sessions"])
    allowed = {case_key(f, s, a) for f in FAMILIES for s in SCENARIOS for a in FACADES}
    paths = sorted(shared.safe_path(ledger).iterdir()) if ledger.exists() else []
    if (len(paths) >= maximum or [path.name for path in paths]
        != [f"{i:02}.json" for i in range(1, len(paths) + 1)]):
        raise ValueError("native intent ceiling/order changed; no retry")
    previous = [shared.read_json(path) for path in paths]
    keys = [row.get("key") for row in previous]
    if key not in allowed or key in keys or len(set(keys)) != len(keys) or any(k not in allowed for k in keys):
        raise ValueError("unregistered/duplicate Stage3 native intent; no retry")
    for row in previous:
        output = shared.safe_path(ROOT / row["output"])
        if output != LANE / row["key"] or not finance_case_accepted(output):
            raise ValueError("prior native ledger incomplete/failed; no retry")
    return len(paths) + 1


def inherited_seconds(grant=None):
    if grant is None:
        grant = shared.read_json(ADMISSION)
    total = validate_grant(grant)["read_only_diagnosis_charge_seconds"]
    recovery = DOCS / "stage3_native_recovery.json"
    if recovery.is_file():
        from .stage3164_native_recovery import authority
        total += authority()["read_only_diagnosis_charge_seconds"]
    # External costs and every old failure remain additive; recovery does not
    # reset either the cumulative session count or the time ceiling.
    for prefix in ("cleanup-", "metadata-", "docs-final-", "readback-"):
        for folder in sorted(LANE.glob(prefix + "*")):
            value = shared.read_json(folder / "receipt.json").get("seconds")
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError("unknown external Stage3 cost")
            total += value
    return total


def bindings():
    return dict(ACTIVE_ROUND="stage3", ROOT=ROOT, PARENT=PARENT, LANE=LANE,
        ADMISSION=ADMISSION, SCRATCH=SCRATCH, TARGET=TARGET, ROLES=ROLES,
        FAMILIES=FAMILIES, SCENARIOS=SCENARIOS, FACADES=FACADES, LIMITS=LIMITS,
        FINANCE_PASS=FINANCE_PASS, PREFLIGHT_PASS=PREFLIGHT_PASS, READBACK_PASS=READBACK_PASS,
        validate_grant=validate_grant, roster=roster, source_pins=source_pins,
        financial_custody=financial_custody, command_for=command_for, environment=environment,
        finance_case_accepted=finance_case_accepted, finance_command_accepted=finance_command_accepted,
        readback_accepted=readback_accepted, inherited_seconds=inherited_seconds)


def configure():
    """Bind the shared runner only in an explicitly configured fresh process."""
    for name, value in bindings().items():
        setattr(shared, name, value)
    return shared


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=ROLES, required=True)
    parser.add_argument("--family", choices=FAMILIES)
    parser.add_argument("--scenario", choices=SCENARIOS)
    parser.add_argument("--facade", choices=FACADES)
    args = parser.parse_args()
    configure()
    def interrupted(_number, _frame):
        raise InterruptedError("Stage3 native owner interrupted")
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock",
                phase="q121-16-4-stage3-native", command=sys.argv, inherit_to_child=True) as owner:
            return shared.run(args, owner["lock_fd"], started=started)
    finally:
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
