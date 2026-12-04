"""Serial admission and durable debits; reserved slots are not measured starts."""
import json
import math
import os
import signal
import subprocess
import time

from . import qualify as q
from .owner import runtime_owner
from . import legacy167_target_public_lane as lane


def evidence_pins(context, name):
    out = context.lane / "commands" / name
    roots = [out]
    if name.startswith("control-"): roots.append(context.lane / "cases" / name.removeprefix("control-"))
    paths = [path for root in roots for path in root.rglob("*")
             if path.is_file() and path not in {out / "receipt.json", out / "custody.json"}]
    if name == "stage": paths.append(context.candidate)
    if name == "reconcile": paths.append(context.lane / "reconciliation.json")
    return {str(path.relative_to(context.root)): lane.file_pin(path) for path in sorted(paths)}


def ledger(context, *, permit_failure=False, ignore_empty=None):
    entries = []
    for out in sorted((context.lane / "commands").glob("*")):
        if out.name not in lane.ORDER: raise ValueError("unregistered target public command evidence")
        intent, receipt = out / "entry.json", out / "receipt.json"
        if out.name == ignore_empty and not intent.exists() and not receipt.exists(): continue
        if not intent.is_file() or not receipt.is_file():
            raise ValueError("nonterminal target public command; no implicit retry")
        entry, row = json.loads(intent.read_bytes()), json.loads(receipt.read_bytes())
        if out.name == "pure" and "evidence_pins" not in row:
            custody = json.loads((out / "custody.json").read_bytes())
            if custody["controller_receipt_sha256"] != lane.file_pin(receipt):
                raise ValueError("pure controller receipt custody differs")
            status = "PASS" if row["status"] == custody["status"] == "PASS" else "FAIL_RETAINED"
            row = dict(row, status=status, wall_seconds=custody["wall_seconds"], evidence_pins=custody["evidence_pins"],
                       financial_attempt_slots_debited=0, execution_crossings_debited=0)
            entry = dict(entry, financial_attempt_slots_debited=0, execution_crossings_debited=0)
        crossing = int(out.name.startswith("control-"))
        slots = lane.max_account_slots(out.name) if crossing else 0
        seconds = row["wall_seconds"]
        if (entry["command"] != context.command(out.name) or row["command"] != entry["command"]
                or entry["financial_attempt_slots_debited"] != slots or row["financial_attempt_slots_debited"] != slots
                or entry["execution_crossings_debited"] != crossing or row["execution_crossings_debited"] != crossing
                or type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0):
            raise ValueError("target public debit/command custody differs")
        if not permit_failure:
            if row["status"] != "PASS" or row["source_unchanged"] is not True:
                raise ValueError("target public failure retained; diagnosed successor required")
            if evidence_pins(context, out.name) != row["evidence_pins"]:
                raise ValueError("target public predecessor evidence drift")
        entries.append((out.name, entry, row))
    if (sum(entry["financial_attempt_slots_debited"] for _, entry, _ in entries) > 12
            or sum(entry["execution_crossings_debited"] for _, entry, _ in entries) > 8):
        raise ValueError("target public account/crossing census exceeded")
    return entries


def spent(context, *, permit_failure=False):
    return sum(row["wall_seconds"] for _, _, row in ledger(context, permit_failure=permit_failure))


def source_allowance(context):
    return lane.LIMITS["source_command_seconds"] - sum(row["wall_seconds"] for name, _, row in ledger(context)
        if name in {"pure", "architecture"})


def available(context, name, sealed):
    maximum = 900 if name == "native-build" else 120 if name.startswith("control-") else 180
    remaining = min(maximum, 1800 - spent(context) - 30, sealed["deadline"] - time.time() - 30)
    return min(remaining, source_allowance(context)) if name in {"pure", "architecture"} else remaining


def prerequisites(context, name):
    if name not in lane.ORDER: raise ValueError("registered target public command required")
    rows = ledger(context)
    if {key for key, _, _ in rows} != set(lane.ORDER[:lane.ORDER.index(name)]):
        raise ValueError("exact successful target public predecessor prefix required; no retry")
    return rows


def command_result(context, name):
    out = context.lane / "commands" / name
    wheels, result = {}, None
    if name == "pure":
        value = json.loads((out / "test-results.json").read_bytes())
        files = {node.split("::", 1)[0] for node in value["collected"]}
        boundary = json.loads((out / "boundary.json").read_bytes())
        if (value["exit_code"] or value["nonpass"] or value["collection_errors"] or value["boundary_denials"]
                or len(value["collected"]) != len(set(value["collected"])) or files != set(context.tests)
                or any(boundary.values())):
            raise ValueError("complete target public cold roster/boundary PASS required")
        result = dict(passed=len(value["collected"]), financial_calls=0)
    if name == "native-build":
        paths = list(context.wheels.glob("*.whl"))
        if len(paths) != 1 or paths[0].stat().st_size > 8 * 1024**2:
            raise ValueError("one bounded new target native wheel required")
        wheels = {str(paths[0].relative_to(context.root)): lane.file_pin(paths[0])}
    if name.startswith("control-"):
        case = context.lane / "cases" / name.removeprefix("control-")
        result = json.loads((case / "result.json").read_bytes())
        if (result["status"] != "PASS_EXACT_NATIVE_TARGET_CONTROL"
                or result["case"] != name.removeprefix("control-")
                or result["financial_attempt_slots"] != lane.max_account_slots(name)):
            raise ValueError("control must preserve original financial output/work/error evidence")
        observed = financial_observations(context, name)
        if name == "control-direct-default":
            if json.loads((case / "work.json").read_bytes()) is not None:
                raise ValueError("disabled legacy capture must remain unavailable")
        elif observed["python_financial_calls"] != 1 or observed["legacy_records"] != 1:
            raise ValueError("one saved actual legacy execution crossing required")
    return wheels, result


def financial_observations(context, name):
    value = dict(python_financial_calls=None, observed_native_account_starts=None,
                 observed_qualified_native_account_starts=None, legacy_records=None)
    path = context.lane / "cases" / name.removeprefix("control-") / "work.json"
    work = json.loads(path.read_bytes()) if path.is_file() else None
    if work is None: return value
    records = work["records"]
    crossings = sum(row["execution_crossings"] for row in records)
    if type(crossings) is not int or crossings < 0 or crossings != work["execution_crossings"]:
        raise ValueError("invalid saved legacy execution crossing census")
    starts = [row["account_starts"] for record in records if record["native_work"] is not None
              for row in record["native_work"]["rows"]]
    known = [count for count in starts if count is not None]
    if any(type(count) is not int or count < 0 for count in known):
        raise ValueError("invalid saved native account-start observation")
    return dict(python_financial_calls=crossings, legacy_records=len(records),
        observed_qualified_native_account_starts=sum(known) if known else None,
        observed_native_account_starts=sum(known) if starts and len(known) == len(starts) else None)


def run_pure(context, timeout, *, started=None):
    from .controller_native import run as controller
    start = time.monotonic() if started is None else started
    overrides = dict(ORDER=lane.ORDER, WITNESSES=(), verify=lane.verify, resources=lane.resources,
                     spent=lambda c: sum(row["wall_seconds"] for _, _, row in ledger(c, ignore_empty="pure")),
                     available_seconds=lambda _: timeout)
    original = {key: getattr(controller, key) for key in overrides}
    try:
        for key, value in overrides.items(): setattr(controller, key, value)
        row = controller.run("pure", context)
    finally:
        for key, value in original.items(): setattr(controller, key, value)
    failure = None
    try:
        if row["status"] == "PASS": command_result(context, "pure")
        after = lane.resources(context, entry=True)
        pins = evidence_pins(context, "pure")
        if time.monotonic() - start >= timeout: raise ValueError("target public pure/exit budget exhausted")
    except BaseException as error:
        pins, after, failure = {}, None, f"{type(error).__name__}: {error}"
    value = dict(status="PASS" if row["status"] == "PASS" and failure is None else "FAIL_RETAINED",
        stop_reason=failure or row["stop_reason"], evidence_pins=pins, resources_after=after,
        wall_seconds=max(row["wall_seconds"], time.monotonic() - start),
        controller_receipt_sha256=lane.file_pin(context.lane / "commands/pure/receipt.json"))
    q.save(context.lane / "commands/pure/custody.json", value)
    return dict(row, **value)


def stop_child(child):
    if child is not None and child.poll() is None:
        try: os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError: pass
        try: child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try: os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            child.wait()


def run(context, name):
    start = time.monotonic()
    rows = prerequisites(context, name)
    sealed = lane.verify(context)
    timeout = available(context, name, sealed)
    crossing = int(name.startswith("control-"))
    slots = lane.max_account_slots(name) if crossing else 0
    if timeout < (120 if crossing else 5): raise ValueError("target public command/exit budget exhausted")
    if name == "pure": return run_pure(context, timeout, started=start)
    previous_slots = sum(entry["financial_attempt_slots_debited"] for _, entry, _ in rows)
    previous_crossings = sum(entry["execution_crossings_debited"] for _, entry, _ in rows)
    if previous_slots + slots > 12 or previous_crossings + crossing > 8:
        raise ValueError("target public account/crossing budget exhausted")
    out = context.lane / "commands" / name
    out.mkdir(parents=True, exist_ok=False)
    argv = context.command(name)
    q.save(out / "entry.json", dict(command=argv, timeout=timeout,
        prior_debit_seconds=sum(row["wall_seconds"] for _, _, row in rows),
        started_at=time.time(), source_seal_sha256=q.digest(context.lane / "seal.json"),
        financial_attempt_slots_debited=slots, execution_crossings_debited=crossing,
        cumulative_financial_attempt_slots_debited=previous_slots + slots,
        cumulative_execution_crossings_debited=previous_crossings + crossing,
        python_financial_calls_authorized=crossing))
    child, code, failure, peak, scratch_peak, wheels, result = None, None, None, 0, 0, {}, None
    before, after = None, None
    try:
        with runtime_owner(context.root / ".maturin/q121-runtime-owner.lock", phase="Q121-controller-native",
                           command=argv, inherit_to_child=True) as owner:
            lane.verify(context)
            before = lane.resources(context, entry=True)
            context.roots[3].mkdir(parents=True, exist_ok=True)
            environment = context.environment(name)
            q.save(out / "environment.json", {key: value for key, value in environment.items()
                if key.startswith(("CARGO_", "RUST", "PYO3_", "PYTHON", "PYTEST_", "OMP_", "OPENBLAS_", "MKL_", "NUMBA_", "NUMEXPR_"))})
            q.save(out / "rust-pins.json", {key: value for key, value in sealed["source_pins"].items()
                                          if key.startswith("rust/")})
            cwd = context.root
            if name == "surface":
                cwd = context.roots[3] / "external-cwd"
                cwd.mkdir(exist_ok=False)
            if time.monotonic() - start >= timeout or time.time() >= sealed["deadline"]:
                raise ValueError("target public prelaunch budget exhausted")
            with (out / "command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                while True:
                    code = child.poll()
                    peak = max(peak, q.owned_rss(os.getpid()))
                    state = lane.resources(context)
                    scratch_peak = max(scratch_peak, state["scratch_bytes"])
                    if (peak > context.rss_limit(name) or time.monotonic() - start >= timeout
                            or time.time() >= sealed["deadline"]):
                        raise ValueError("LEGACY_TARGET_PUBLIC_TIME_OR_RSS_GUARD")
                    if code is not None: break
                    time.sleep(.15)
                code = child.wait()
            if code: raise ValueError("LEGACY_TARGET_PUBLIC_COMMAND_NONZERO")
            wheels, result = command_result(context, name)
            lane.verify(context)
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        stop_child(child)
        code = None if child is None else child.returncode
    try:
        lane.verify(context)
        unchanged = True
    except BaseException as error:
        unchanged, failure = False, failure or f"{type(error).__name__}: {error}"
    exit_resource_failure = None
    try: after = lane.resources(context, entry=True)
    except BaseException as error:
        exit_resource_failure = f"{type(error).__name__}: {error}"
        failure = failure or exit_resource_failure
    try:
        pins = evidence_pins(context, name)
    except BaseException as error:
        pins, failure = {}, failure or f"{type(error).__name__}: {error}"
    observation = dict(python_financial_calls=0, observed_native_account_starts=0,
                       observed_qualified_native_account_starts=0, legacy_records=0)
    if crossing:
        try: observation = financial_observations(context, name)
        except BaseException as error:
            observation = dict(python_financial_calls=None, observed_native_account_starts=None,
                               observed_qualified_native_account_starts=None, legacy_records=None)
            failure = failure or f"{type(error).__name__}: {error}"
    if time.monotonic() - start >= timeout or time.time() >= sealed["deadline"]:
        failure = failure or "target public command/exit budget exhausted"
    value = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv, exit_code=code,
        stop_reason=failure, wall_seconds=time.monotonic() - start, source_unchanged=unchanged,
        financial_attempt_slots_debited=slots, execution_crossings_debited=crossing,
        python_financial_calls_authorized=crossing, **observation,
        financial_observation_scope="RESERVED_ATTEMPTS_NOT_MEASURED_NATIVE_STARTS",
        observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
        resources_before=before, resources_after=after,
        resource_exit_failure=exit_resource_failure,
        log_sha256=q.digest(out / "command.log") if (out / "command.log").is_file() else None,
        rust_pins_sha256=q.digest(out / "rust-pins.json") if (out / "rust-pins.json").is_file() else None,
        evidence_pins=pins, output_wheels=wheels, result=result)
    q.save(out / "receipt.json", value)
    return value
