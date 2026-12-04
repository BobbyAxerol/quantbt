"""Seven approved terminal calls through existing account/capture authorities."""
import argparse
import importlib.machinery
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .campaign164_store import json_bytes, write_file
from .owner import runtime_owner
from .qualify import digest, owned_rss, retained_bytes, scratch_bytes

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT/".maturin/q121-16-5/attempt-001"
LANE, SCRATCH = PHASE/"night-n02-01", PHASE/"scratch/night-n02-01"
TARGET = SCRATCH/"native"
WHEELS = PHASE/"native-wheel-fx-v1"
BUILD = PHASE/"fx-native-qualification-01/commands/native-build/receipt.json"
BUILD_SHA256 = "85e6cddc40f4694b489aea06d5e46f830ffa4b20b9e58dedd42ff6ce74f9ae5c"
RUST_PINS_SHA256 = "3da77a6b84b1fad7f7b607096357858b8500089449ce26fcf474401f614ee8bc"
SOURCE_LANE = PHASE/"night-n01-03"
CASES = ("D01N", "D04", "D05", "D06", "D07", "D08", "D09")


def save(path, value):
    write_file(path.parent, path.name, json_bytes(value))


def load(path):
    return json.loads(path.read_bytes())


def allocated(path):
    seen, total = set(), 0
    if not path.exists(): return 0
    for item in (path, *path.rglob('*')):
        info=item.stat(follow_symlinks=False)
        key=(info.st_dev,info.st_ino)
        if key not in seen:
            seen.add(key); total+=info.st_blocks*512
    return total


def resources():
    fs = os.statvfs(ROOT)
    ram = next(int(x.split()[1])*1024 for x in Path('/proc/meminfo').read_text().splitlines()
               if x.startswith('MemAvailable:'))
    retained = allocated(LANE)
    temporary = allocated(SCRATCH)
    phase = retained_bytes(PHASE)-scratch_bytes(PHASE/"one-day-source-01/archives")
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+512*1024**2 or fs.f_favail < 10000
            or ram < 512*1024**2 or retained > 32*1024**2 or temporary > 128*1024**2
            or phase > 96*1024**2):
        raise RuntimeError("NIGHT_NATIVE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, ram_available=ram,
                retained_bytes=retained, scratch_bytes=temporary, phase_nonraw_bytes=phase)


def verify():
    entry = load(LANE/"entry.json")
    if any(digest(ROOT/n) != h for n,h in entry["pins"].items()):
        raise ValueError("NIGHT_NATIVE_SOURCE_CHANGED")
    if any(digest(ROOT/n) != h for n,h in entry["source_gate_pins"].items()):
        raise ValueError("NIGHT_NATIVE_SOURCE_GATES_CHANGED")
    resources()
    return entry


def seal():
    start = time.monotonic()
    from .actual165_control import load as source_load, source_pins
    from .limited165.reason_binding import bind
    from .limited165.combined_requests import build, identity
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("NIGHT_NATIVE_EXCLUSIVE_LANE")
    if any(source_load(SOURCE_LANE/name)["status"] != "PASS" for name in
           ("collect/receipt.json", "tests/receipt.json", "architecture/receipt.json", "cleanup.json")):
        raise ValueError("NIGHT_SOURCE_GATES_FIRST")
    specs = {}
    for case in CASES:
        request = build(case)
        proof = bind(request, case_id=case)
        specs[case] = dict(request_sha256=identity(request), certificate=proof.certificate(),
                           capture_identity=proof.capture_plan.identity)
    before = resources()
    if before["ram_available"] < int(2.5*1024**3):
        raise ValueError("NIGHT_NATIVE_ENTRY_RAM")
    subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
    LANE.mkdir(); SCRATCH.mkdir()
    evidence = {str(p.relative_to(ROOT)): digest(p) for p in SOURCE_LANE.rglob('*') if p.is_file()}
    pins=source_pins()
    for name in ('docs/upgrades/q121-16/N02_NATIVE_REGISTRATION.md',
                 'docs/upgrades/q121-16/N01_SOURCE_COLD_REPORT.md'):
        pins[name]=digest(ROOT/name)
    save(LANE/"entry.json", dict(schema="quantbt.q121165.night_native.v1", pins=pins,
        source_gate_pins=evidence, cases=specs, seconds_cap=1050, per_call_seconds=120,
        carried_native_seconds=577.6772434144054, resources=before,
        preparation_seconds=time.monotonic()-start, metadata_cleanup_reserve_seconds=30,
        scratch_inventory=[str(SCRATCH.relative_to(ROOT))], financial_attempt_cap=7))
    return dict(status="SEALED_NATIVE_CONDITIONAL", cases=CASES, resources=before)


def identity():
    from .dust164_candidate import verify_candidate
    from quantbt.contracts.compatibility import require_native_boundary
    from .limited165.combined_requests import build
    from .limited165.reason_binding import WHEEL_SHA256
    candidate = verify_candidate(receipt_path=LANE/"candidate.json", target=TARGET,
                                 wheel_directory=WHEELS, require_output_seal=True)
    import _quantbt_native as native
    import quantbt
    loaded = [Path(m.__file__).resolve() for n,m in sys.modules.items()
              if n.startswith('_quantbt_native') and getattr(m,'__file__',None)
              and any(m.__file__.endswith(s) for s in importlib.machinery.EXTENSION_SUFFIXES)]
    if (quantbt.__version__ != "1.2.1" or native.__version__ != "0.4.4"
            or Path(quantbt.__file__).resolve() != ROOT/"src/quantbt/__init__.py"
            or len(loaded) != 1 or not loaded[0].is_relative_to(TARGET)
            or digest(loaded[0]) != candidate["files"].get(str(loaded[0].relative_to(TARGET)))
            or candidate["wheel_sha256"] != WHEEL_SHA256):
        raise ValueError("NIGHT_EXACT_ORIGIN_HANDSHAKE")
    for case in CASES:
        require_native_boundary(build(case).handshake, native)
    return dict(core_origin=quantbt.__file__, extension=str(loaded[0]),
                extension_sha256=digest(loaded[0]), wheel_sha256=WHEEL_SHA256,
                descriptor=native.q121_boundary_descriptor(), account_calls=0)


def worker(action):
    verify()
    if action == "identity":
        save(LANE/"identity/result.json", identity())
        return 0
    if action not in CASES:
        raise ValueError("NIGHT_UNKNOWN_CASE")
    current = identity()
    from quantbt import QuantBTEndpoint
    from quantbt.contracts._shared import canonical_json
    from .limited165.reason_binding import bind
    from .limited165.combined_requests import build, identity as request_id
    from .limited165.combined_invocation import capture_supported_call
    from .limited165.packets import write_packet, read_packet, RESERVE_BYTES
    from .limited165.combined_oracle import audit_combined
    request = build(action)
    proof = bind(request, case_id=action)
    spec = load(LANE/"entry.json")["cases"][action]
    if spec["request_sha256"] != request_id(request) or spec["capture_identity"] != proof.capture_plan.identity:
        raise ValueError("NIGHT_PRECALL_BINDING_CHANGED")
    before = resources()
    if before["free_bytes"] < 5*1024**3+RESERVE_BYTES:
        raise ValueError("NIGHT_FULL_OUTPUT_RESERVE")
    out = LANE/action
    raw = canonical_json(request).encode()
    if len(raw) > 128*1024:
        raise ValueError("NIGHT_INPUT_SLOT_EXCEEDED")
    write_file(out, "input.json", raw)
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend="rust",
                                          accounting_backend="native_currency_v1")
    binding = dict(case_id=action, request_sha256=request_id(request),
                   artifact_sha256=current["wheel_sha256"], source_certificate=proof.certificate())
    save(out/"financial-call-intent.json", dict(binding=binding, financial_attempt=1,
        capture_identity=proof.capture_plan.identity, reserve_bytes=RESERVE_BYTES))
    result, error = capture_supported_call(endpoint, request, case_id=action)
    packet = write_packet(out/"packet", result, binding=binding, provenance=dict(kind="actual_native"),
                          exception=error, capture_plan=proof.capture_plan)
    save(out/"packet-reference.json", dict(manifest_sha256=packet["manifest_sha256"], exception=error is not None))
    if error is not None:
        raise error
    cold = read_packet(out/"packet", manifest_sha256=packet["manifest_sha256"])
    verdict = audit_combined(action, request, cold)
    save(out/"cold.json", verdict)
    return int(verdict["status"] != "PASS")


def run(action):
    verify()
    receipts = [load(p) for p in LANE.glob('*/receipt.json')]
    if any(r["status"] != "PASS" for r in receipts):
        raise ValueError("NIGHT_NATIVE_FAIL_STOP_NO_RETRY")
    used = load(LANE/"entry.json")["preparation_seconds"]+sum(r["seconds"] for r in receipts)
    timeout = min(120 if action in CASES else 60, 1050-used-30)
    if timeout <= 0 or (LANE/action).exists():
        raise ValueError("NIGHT_NATIVE_BUDGET_OR_RETRY")
    if action in CASES:
        previous = ("stage", "identity", *CASES[:CASES.index(action)])
        if any(not (LANE/name/"receipt.json").is_file() for name in previous):
            raise ValueError("NIGHT_NATIVE_ORDER")
    if action == 'identity' and not (LANE/'stage/receipt.json').is_file():
        raise ValueError('NIGHT_STAGE_FIRST')
    out = LANE/action; out.mkdir()
    command = [sys.executable, '-B', '-m', 'tools.q121_runtime.night165_native',
               *(['stage'] if action=='stage' else ['worker','--action',action])]
    env = dict(os.environ, PYTHONPATH=str(TARGET)+os.pathsep+str(ROOT/'src')+os.pathsep+str(ROOT),
        PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
        MKL_NUM_THREADS='1', NUMBA_NUM_THREADS='1', TMPDIR=str(SCRATCH))
    save(out/'intent.json', dict(command=command, timeout_seconds=timeout, entry_sha256=digest(LANE/'entry.json')))
    start, peak, error, code = time.monotonic(), 0, None, 1
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock', phase='night-n02', command=command, inherit_to_child=True) as owner:
        try:
            if action == 'stage':
                from .dust164_candidate import stage
                if digest(BUILD) != BUILD_SHA256 or digest(BUILD.parent/'rust-pins.json') != RUST_PINS_SHA256:
                    raise ValueError('NIGHT_BUILD_RECEIPT_IDENTITY_CHANGED')
                stage(BUILD, receipt_path=LANE/'candidate.json', target=TARGET, wheel_directory=WHEELS,
                      require_output_seal=True, scope='NIGHT_N02_LOCAL_SEVEN_CASES')
                code = 0
            else:
                with (out/'console.log').open('x') as log:
                    child = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                        start_new_session=True, pass_fds=(owner['lock_fd'],))
                    try:
                        while child.poll() is None:
                            peak = max(peak, owned_rss(os.getpid())); resources()
                            if peak > 2*1024**3 or time.monotonic()-start > timeout:
                                raise RuntimeError('NIGHT_NATIVE_TIME_RSS_GUARD')
                            time.sleep(.1)
                    finally:
                        if child.poll() is None: os.killpg(child.pid, signal.SIGKILL)
                        code = child.wait()
        except BaseException as exc:
            error = repr(exc)
        try:
            verify()
        except BaseException as exc:
            error = error or repr(exc)
        seconds = time.monotonic()-start
        receipt = dict(status='PASS' if code == 0 and error is None else 'FAIL_RETAINED',
                       seconds=seconds, exit_code=code, error=error, peak_owned_rss=peak)
        save(out/'receipt.json', receipt)
    return receipt


def cleanup():
    import shutil
    from .cleanup import host_owners
    start=time.monotonic()
    verify()
    if not list(LANE.glob('*/receipt.json')):
        raise ValueError('NIGHT_TERMINAL_BEFORE_CLEANUP')
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='night-n02-cleanup',command=[__file__,'cleanup']):
        if SCRATCH.is_symlink() or SCRATCH.resolve()!=SCRATCH:
            raise ValueError('NIGHT_CLEANUP_EXACT_PATH')
        subprocess.run(['git','check-ignore','-q',str(SCRATCH.relative_to(ROOT))],cwd=ROOT,check=True)
        pids,busy=host_owners([SCRATCH])
        if busy: raise ValueError('NIGHT_NATIVE_HOST_OWNERS_BUSY')
        protected={str(p.relative_to(ROOT)):digest(p) for p in LANE.rglob('*') if p.is_file()}
        wheel=next(WHEELS.glob('*.whl')); wheel_before=digest(wheel)
        before=resources(); removed=allocated(SCRATCH)
        if SCRATCH.exists(): shutil.rmtree(SCRATCH)
        verify()
        if any(digest(ROOT/n)!=h for n,h in protected.items()) or digest(wheel)!=wheel_before:
            raise ValueError('NIGHT_CLEANUP_CUSTODY')
        after=resources()
        result=dict(status='PASS',host_pids_checked=pids,busy=busy,removed_allocated_bytes=removed,
            removed_paths=[str(SCRATCH.relative_to(ROOT))],protected_files=len(protected),
            observed_free_delta_bytes=after['free_bytes']-before['free_bytes'],
            seconds=time.monotonic()-start,resources=after)
        save(LANE/'cleanup.json',result)
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('seal','stage','identity','case','worker','cleanup'))
    parser.add_argument('--action', choices=('identity',*CASES))
    args=parser.parse_args()
    if args.command == 'worker': return worker(args.action)
    result=(seal() if args.command == 'seal' else cleanup() if args.command=='cleanup'
            else run(args.action if args.command == 'case' else args.command))
    print(json.dumps(result,sort_keys=True))
    return int(result['status']=='FAIL_RETAINED')


if __name__ == '__main__': raise SystemExit(main())
