# Q121-16.5 - Approved Regular-File Guard Qualification

## Scope And Reuse

Owner approval on 12 November 2026 (Asia/Saigon) activates the
[proposal](COMPACT_REGULAR_FILE_SUCCESSOR_PROPOSAL.md), following
[the guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
Only `compact165_manifest.py:_read` changes: register descriptor cleanup,
check regular-file type before wrapping, and keep the stream non-owning.
Normal exit closes stream before descriptor; rejection/wrapping errors close
the descriptor through the same ExitStack. Path/hash/schema/no-follow rules,
expectations, core/Rust/accounting and all previous artifacts stay unchanged.

Authenticate the prior entry, receipts and exact source delta. Reuse310 PASS,
not310 fresh executions:299 have no changed codec dependency; the other11
codec cases cover unchanged regular-file/schema/path/hash behavior or OS-level
no-follow rejection. Their reuse is reviewed semantic equivalence, **not** an
unchanged dependency hash. Only the directory's named error contract changes.
Run the one previously failed node with the original expectation, then
architecture and declared-certificate reconciliation only if PASS.

## Admission And Custody

Carry source837.0678889397881/900s and current grant70.54051631095354/90s.
New upper forecast19s: qualification13s + host cleanup4s + final metadata2s;
no reset or extra grant. One worker/thread, RSS512MiB, scratch32MiB,
phase96MiB, disk reserve5GiB+512MiB, RAM available512MiB/inodes10,000.

Combined retained starts2,355,200/2,359,296B. Append only a **new** file
`g-oracle-type-01/regular-file-successor.jsonl.gz`, concatenated deterministic
gzip members containing complete hash-linked JSON records. Forecast the full
success stream before fixture execution, reserve512 additional compressed
bytes, and require total<=4096B. Retain full console/JUnit, source delta,
collection, three node phases, architecture/certificate references and host
cleanup/costs in that single allocated block. No financial-output change.
Unexpected overflow stays complete in scratch; stop, do not delete it to
claim cleanup PASS. No extra case, native/account/engine/build/network/decode,
optimizer/CI/push/release or16.6 authority.

Only exact ignored inactive synthetic scratch
`.maturin/q121-16-5/attempt-001/scratch/regular-file-successor-01` is disposable
after host PID/cwd/FD/maps, source, evidence/hash/stat and full-output checks.
Preserve source/data/private alphas/artifacts/envs and every old PASS/FAIL.
First failed sealed gate stops; no automatic repair/retry. The seven declared
fits do not certify transitive reason closure, actual native or calibration.

## Exact Executable Recipe

Invoke with the current offline `.venv/bin/python -B`, environment
`PYTHONPATH=src:.`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONNOUSERSITE=1`,
`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, and all numeric thread variables set to1.
Read this one Python block and execute it with `sys.argv[1]` equal to
`qualify` or, in a fresh host-visible process after exit, `cleanup`.
The intent pins this complete registration and executable block. No runtime
script is created or edited while qualification/cleanup is active.

```python
import time
START = time.monotonic()
import contextlib, gzip, hashlib, io, json, os, resource, signal, subprocess, sys, traceback
from pathlib import Path
os.environ["Q121165_ACTUAL_CONTEXT"] = "g-bounds-qualification-01"
from tools.q121_runtime import actual165_control as c
from tools.q121_runtime.owner import runtime_owner
from tools.q121_runtime.qualify import scratch_bytes
from tools.q121_runtime.node165_journal import _sync_parents
ROOT, PHASE = c.ROOT, c.PHASE
OLD = PHASE / "g-oracle-type-01"
OUT = OLD / "regular-file-successor.jsonl.gz"
SCRATCH = PHASE / "scratch" / "regular-file-successor-01"
REG = "docs/upgrades/q121-16-5/COMPACT_REGULAR_FILE_REGISTRATION.md"
FACT = "docs/upgrades/q121-16-5/combined_cold_oracle_type_result.json"
FACT_SHA = "d2fad969c89d69a43887775e854f826fa05228e6686c6a3472f41174eee1ac35"
CODEC = "tools/q121_runtime/compact165_manifest.py"
NODE = "tests/liquidity_q121165/test_compact_manifest.py::test_full_reference_requires_valid_json_full_dictionary_tables"

def raw(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def history():
    return {str(p.relative_to(ROOT)): [s.st_size, s.st_mtime_ns, s.st_ino, s.st_dev]
        for p in PHASE.rglob("*") if p.is_file() and p != OUT
        and not p.is_relative_to(SCRATCH) for s in [p.stat()]}

def resources():
    r = c.resources(enforce=False)
    r["retained_bytes"] += scratch_bytes(PHASE/"g-cold-verdict-01") + scratch_bytes(OLD)
    r["scratch_bytes"] = scratch_bytes(SCRATCH)
    r["phase_nonraw_bytes"] -= r["scratch_bytes"]
    r["limits_passed"] = bool(r["limits_passed"] and r["retained_bytes"] <= 2359296
        and r["scratch_bytes"] <= 33554432 and r["phase_nonraw_bytes"] <= 100663296
        and resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024 <= 536870912)
    return r

def encode(value):
    return gzip.compress(raw(value), mtime=0)

def append(value):
    previous = sha(OUT) if OUT.exists() else None
    blob = encode(dict(value, previous_sha256=previous))
    if (OUT.stat().st_size if OUT.exists() else 0) + len(blob) > 4096:
        SCRATCH.mkdir(exist_ok=True)
        with (SCRATCH/"complete-overflow.json.gz").open("xb") as f:
            f.write(blob); f.flush(); os.fsync(f.fileno())
        raise RuntimeError("FULL_METADATA_OVERFLOW_RETAINED_NO_CLEANUP")
    mode = "ab" if OUT.exists() else "xb"
    with OUT.open(mode) as f:
        f.write(blob); f.flush(); os.fsync(f.fileno())
    _sync_parents(OUT)

def authenticate():
    if sha(ROOT/FACT) != FACT_SHA:
        raise ValueError("PRIOR_FACTS_CHANGED")
    facts = json.loads((ROOT/FACT).read_text())
    for name, expected in facts["evidence"].items():
        if sha(OLD/name) != expected:
            raise ValueError("PRIOR_EVIDENCE_CHANGED:"+name)
    entry = json.loads(gzip.decompress((OLD/"entry.json.gz").read_bytes()))
    prior = c.load(ROOT/entry["prior_manifest"]["path"])
    if sha(ROOT/entry["prior_manifest"]["path"]) != entry["prior_manifest"]["sha256"]:
        raise ValueError("PRIOR_MANIFEST_CHANGED")
    pins = dict(prior["pins"])
    for name, (old, new) in entry["reviewed_source_delta"].items():
        if pins[name] != old:
            raise ValueError("PRIOR_SOURCE_DELTA_CHANGED")
        pins[name] = new
    actual = c.source_pins()
    if actual.keys() != pins.keys() or {n for n in actual if actual[n] != pins[n]} != {CODEC}:
        raise ValueError("UNREVIEWED_SOURCE_DELTA")
    old_text = subprocess.check_output(["git", "show", "79dd6ca:"+CODEC], cwd=ROOT).decode()
    expected = old_text.replace('            stream = stack.enter_context(os.fdopen(fd, "rb"))\n'
        '            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):\n',
        '            stack.callback(os.close, fd)\n'
        '            if not stat.S_ISREG(os.fstat(fd).st_mode):\n').replace(
        '                raise ValueError("MANIFEST_REFERENCE_REGULAR_FILE")\n',
        '                raise ValueError("MANIFEST_REFERENCE_REGULAR_FILE")\n'
        '            stream = stack.enter_context(os.fdopen(fd, "rb", closefd=False))\n')
    if hashlib.sha256(old_text.encode()).hexdigest() != pins[CODEC] or expected != (ROOT/CODEC).read_text():
        raise ValueError("CODEC_DELTA_NOT_EXACT")
    result = json.loads(gzip.decompress((OLD/"receipt.json.gz").read_bytes()))
    passed = [r["nodeid"] for r in result["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    if len(passed) != 61 or result["reused_passed_cases"] != 249 or facts["failed_node"] != NODE:
        raise ValueError("REUSE_ROSTER_CHANGED")
    diagnostic_path = PHASE/"g-bounds-qualification-01/diagnostic/result.json.gz"
    diagnostic = json.loads(gzip.decompress(diagnostic_path.read_bytes()))
    certificates = diagnostic["provisional_certificates"]
    if len(certificates) != 7 or any(not row["declared_output_bound"] or row["actual_source_certified"]
        or row["complete_output_bound"] or row["native_execution_authorized"] for row in certificates):
        raise ValueError("DECLARED_CERTIFICATE_SCOPE_CHANGED")
    return actual, pins[CODEC], diagnostic_path, certificates

def qualify():
    if OUT.exists() or SCRATCH.exists():
        raise ValueError("EXCLUSIVE_SUCCESSOR_REQUIRED")
    pins, old_codec, diagnostic_path, certificates = authenticate()
    diagnostic_sha = sha(diagnostic_path)
    subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
    before = resources()
    if not before["limits_passed"] or before["retained_bytes"]+4096 > 2359296:
        raise ValueError("OUTPUT_ADMISSION_HELD")
    custody = history()
    intent = dict(kind="intent", schema="quantbt.q121165.regular_file.v1", baseline="79dd6ca",
        registration_sha256=sha(ROOT/REG), prior_facts_sha256=FACT_SHA,
        codec_delta=[old_codec, pins[CODEC]], source_pins=len(pins), node=NODE,
        history_sha256=hashlib.sha256(raw(custody)).hexdigest(), reused=310,
        source_upper_before=837.0678889397881, grant_upper_before=70.54051631095354,
        forecast_seconds=19, limits=[13, 4, 2, 4096, 536870912, 33554432],
        before=before)
    # Forecast metadata only, never a result: include all fields and headroom.
    examples = [intent, dict(kind="collection", nodes=[NODE]),
        *[dict(kind="node", when=w, outcome="passed", longrepr="") for w in ("setup", "call", "teardown")],
        dict(kind="result", status="PASS", console="."*80+" [100%]\n1 passed in 0.10s\n",
            junit='<testsuites><testsuite name="pytest" errors="0" failures="0" skipped="0" tests="1" time="0.1" timestamp="2026-11-12T00:00:00" hostname="host"><testcase classname="tests.liquidity_q121165.test_compact_manifest" name="test_full_reference_requires_valid_json_full_dictionary_tables" time="0.1" /></testsuite></testsuites>',
            console_sha256="f"*64, junit_sha256="e"*64, seconds=13.0, peak_rss=536870912,
            execution_guard=dict(mode="CPYTHON_ENTRY_MONITOR_DISABLE_SAFE_SITES", inspected=50000,
                safe_site_disables=49999, denied=[], native_calls=0), boundary=[[], [], [], []]),
        dict(kind="architecture_certificates", violations=[], diagnostic_sha256=diagnostic_sha,
            case_ids=[r["case_id"] for r in certificates], declared_only=True,
            actual_source=False, complete_output=False, native_authorized=False),
        dict(kind="cleanup", status="PASS", host_pids=200, source_pins=1283, busy=[],
            removed_bytes=33554432, observed_free_delta=33554432, free_bytes=10000000000,
            free_inodes=6000000, scratch_bytes=0, combined_retained=2359296,
            phase_nonraw=64757760, seconds=4.0, metadata_allowance=2,
            source_upper=856.0678889397881, grant_upper=89.54051631095354)]
    forecast = sum(len(encode(dict(e, previous_sha256=hashlib.sha256(str(i).encode()).hexdigest())))
        for i, e in enumerate(examples))+512
    if forecast > 4096 or time.monotonic()-START > 6:
        raise ValueError("COMPLETE_STREAM_TIME_ADMISSION_HELD:"+str(forecast))
    intent["forecast_bytes"] = forecast
    append(intent); SCRATCH.mkdir()
    from tools.q121_runtime.cold165.guard import NativeDeny, audit, forbidden_module, STATE
    from tools.q121_runtime.fxnative165.read_guard import RetainedReadGuard
    from tools.q121_runtime.limited165.guard import ExecutionDeny
    if any(forbidden_module(n) for n in sys.modules):
        raise RuntimeError("NATIVE_ALREADY_LOADED")
    sys.meta_path.insert(0, NativeDeny(pins)); sys.addaudithook(audit)
    io_guard = RetainedReadGuard(ROOT/".maturin", (OUT, SCRATCH)).install()
    execution = ExecutionDeny(ROOT).install()
    reports, console, status, error = [], io.StringIO(), "FAIL_RETAINED", None
    def guard(*_):
        if time.monotonic()-START > 13 or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024 > 536870912:
            raise RuntimeError("REGULAR_SUCCESSOR_TIME_RSS_GUARD")
    signal.signal(signal.SIGALRM, guard); signal.setitimer(signal.ITIMER_REAL, .1, .1)
    try:
        import pytest
        class Capture:
            def pytest_collection_modifyitems(self, session, config, items):
                if [i.nodeid for i in items] != [NODE]:
                    raise RuntimeError("SEALED_COLLECTION_DRIFT")
                append(dict(kind="collection", nodes=[NODE]))
            def pytest_runtest_logreport(self, report):
                row = dict(kind="node", when=report.when, outcome=report.outcome, longrepr=report.longreprtext)
                reports.append(row); append(row)
        with contextlib.redirect_stdout(console), contextlib.redirect_stderr(console):
            code = int(pytest.main(["-q", "-x", "-o", "addopts=", "-p", "no:cacheprovider",
                "--basetemp", str(SCRATCH/"pytest"), "--junitxml", str(SCRATCH/"junit.xml"), NODE], plugins=[Capture()]))
        if code or [(r["when"], r["outcome"]) for r in reports] != [(w, "passed") for w in ("setup", "call", "teardown")]:
            raise RuntimeError("SINGLE_CASE_FAIL_STOP")
        from tools.check_module_architecture import validate_architecture
        violations = validate_architecture()
        append(dict(kind="architecture_certificates", violations=violations,
            diagnostic_sha256=diagnostic_sha, case_ids=[r["case_id"] for r in certificates],
            declared_only=True, actual_source=False, complete_output=False, native_authorized=False))
        if violations:
            raise RuntimeError("ARCHITECTURE_FAIL_STOP")
        if any(STATE.values()) or io_guard.denied or execution.denied or any(forbidden_module(n) for n in sys.modules):
            raise RuntimeError("PURE_BOUNDARY_VIOLATED")
        if any(sha(ROOT/n) != h for n, h in pins.items()) or history() != custody or not resources()["limits_passed"]:
            raise RuntimeError("SOURCE_HISTORY_OR_RESOURCES_CHANGED")
        status = "PASS"
    except BaseException:
        error = traceback.format_exc()
    finally:
        state = execution.snapshot(); execution.close(); signal.setitimer(signal.ITIMER_REAL, 0)
    text = console.getvalue()
    junit = (SCRATCH/"junit.xml").read_text() if (SCRATCH/"junit.xml").exists() else None
    append(dict(kind="result", status=status, error=error, console=text, junit=junit,
        console_sha256=hashlib.sha256(text.encode()).hexdigest(),
        junit_sha256=hashlib.sha256(junit.encode()).hexdigest() if junit is not None else None,
        seconds=time.monotonic()-START, peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        execution_guard=state, boundary=[*STATE.values(), io_guard.denied]))
    print(json.dumps(dict(status=status, forecast_bytes=forecast, retained_stream_bytes=OUT.stat().st_size,
        peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)))
    return int(status != "PASS")

def cleanup():
    from tools.q121_runtime.cleanup import host_owners
    import shutil
    events = [json.loads(line) for line in gzip.decompress(OUT.read_bytes()).splitlines()]
    if any(e["kind"] == "cleanup" for e in events):
        raise ValueError("CLEANUP_ALREADY_RECORDED")
    intent, result = events[0], next(e for e in events if e["kind"] == "result")
    pins, _, _, _ = authenticate()
    if sha(ROOT/REG) != intent["registration_sha256"] or hashlib.sha256(raw(history())).hexdigest() != intent["history_sha256"]:
        raise ValueError("CUSTODY_CHANGED")
    for key in ("console", "junit"):
        if result[key] is not None and hashlib.sha256(result[key].encode()).hexdigest() != result[key+"_sha256"]:
            raise ValueError("FULL_TEXT_CHANGED")
    if (SCRATCH/"complete-overflow.json.gz").exists() or result["junit"] is None:
        raise ValueError("OVERFLOW_OR_INCOMPLETE_CUSTODY_HELD")
    if (SCRATCH/"junit.xml").read_text() != result["junit"]:
        raise ValueError("JUNIT_COPY_CHANGED")
    if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
        raise ValueError("SCRATCH_PATH_CHANGED")
    subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
    checked, busy = host_owners([SCRATCH])
    if busy:
        raise ValueError("HOST_OWNERS_BUSY:"+repr(busy))
    before, removed = os.statvfs(ROOT), scratch_bytes(SCRATCH)
    shutil.rmtree(SCRATCH)
    after = os.statvfs(ROOT)
    if any(sha(ROOT/n) != h for n, h in pins.items()) or hashlib.sha256(raw(history())).hexdigest() != intent["history_sha256"]:
        raise ValueError("POST_CLEANUP_CUSTODY_CHANGED")
    seconds = time.monotonic()-START
    upper = result["seconds"]+seconds+2
    if seconds > 4 or upper > 19.45948368904646:
        raise ValueError("CLEANUP_TIME_DEBIT_HELD")
    r = resources()
    append(dict(kind="cleanup", status="PASS", host_pids=checked, source_pins=len(pins), busy=busy,
        removed_bytes=removed, observed_free_delta=(after.f_bavail-before.f_bavail)*after.f_frsize,
        free_bytes=after.f_bavail*after.f_frsize, free_inodes=after.f_favail,
        scratch_bytes=r["scratch_bytes"], combined_retained=r["retained_bytes"], phase_nonraw=r["phase_nonraw_bytes"],
        seconds=seconds, metadata_allowance=2, source_upper=837.0678889397881+upper,
        grant_upper=70.54051631095354+upper))
    print(json.dumps(dict(status="PASS", stream_bytes=OUT.stat().st_size, cleanup_seconds=seconds,
        combined_retained=r["retained_bytes"], phase_nonraw=r["phase_nonraw_bytes"], new_upper=upper)))
    return 0

with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121165-regular-file", command=["regular-file", sys.argv[1]]):
    raise SystemExit(qualify() if sys.argv[1] == "qualify" else cleanup() if sys.argv[1] == "cleanup" else 2)
```
