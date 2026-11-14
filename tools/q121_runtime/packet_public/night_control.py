"""One finite source/native owner and immutable receipts for Packet A V2."""
from datetime import datetime, timezone
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .. import qualify as q
from ..campaign164_store import json_bytes, write_file
from ..owner import runtime_owner
from .requests import ROOT, WHEEL, WHEEL_SHA256

HOME = ROOT/".maturin/q121-16-5/attempt-001/night-packet-a-v2"
PHASE = HOME.parent
START, DEADLINE = 1794615240, 1794658440
ALLOCATIONS = {"N06": (1800, 40), "N07": (1800, 16), "N08": (3000, 82), "N09": (600, 6)}
ALLOCATION_SOURCE = "docs/upgrades/q121-16-5/NIGHT_PACKET_A_V2_ALLOCATION_08.md"
ALLOCATION_SHA256 = "6df50da73db724cba60359cd2192a833238a145cd2c01b2492b387a7816498e4"
REGISTRATION = "docs/upgrades/q121-16-5/NIGHT_PACKET_A_V2_REGISTRATION.md"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    write_file(path.parent, path.name, json_bytes(value)+b"\n")


def read(path):
    return json.loads(path.read_bytes())


def scan():
    retained = scratch = phase = 0
    raw = PHASE/"one-day-source-01/archives"
    seen = set()
    for directory, folders, files in os.walk(PHASE, followlinks=False):
        here = Path(directory)
        if here == raw:
            folders[:] = []
            continue
        owned = here.is_relative_to(HOME)
        is_scratch = owned and "scratch" in here.relative_to(HOME).parts
        for path in (here, *(here/name for name in files)):
            try:
                st = path.stat(follow_symlinks=False)
            except FileNotFoundError:
                if is_scratch:
                    continue
                raise
            key = (st.st_dev, st.st_ino)
            if key in seen:
                continue
            seen.add(key)
            size = st.st_blocks*512
            if is_scratch:
                scratch += size
            else:
                phase += size
                if owned:
                    retained += size
    return retained, scratch, phase


def resources(*, runtime=False):
    retained, scratch, phase = scan()
    fs = os.statvfs(ROOT)
    free = fs.f_bavail*fs.f_frsize
    ram = next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    remaining = max(0, 144*1024**2-retained)+max(0, 512*1024**2-scratch)
    if (time.time() >= DEADLINE or retained > 144*1024**2 or scratch > 512*1024**2
            or phase > 256*1024**2 or free < 5*1024**3+remaining
            or fs.f_favail < 10000 or ram < (1536 if runtime else 512)*1024**2):
        raise ValueError("Packet A V2 finite resource/clock gate")
    return dict(retained_bytes=retained, scratch_bytes=scratch, phase_nonraw_bytes=phase,
                free_bytes=free, free_inodes=fs.f_favail, ram_available_bytes=ram)


def stage_retained(stage):
    root, total, seen = HOME/stage, 0, set()
    for directory, folders, files in os.walk(root, followlinks=False):
        folders[:] = [name for name in folders if name != "scratch"]
        for path in (Path(directory), *(Path(directory)/name for name in files)):
            stat = path.stat(follow_symlinks=False)
            key = stat.st_dev, stat.st_ino
            if key not in seen:
                seen.add(key)
                total += stat.st_blocks*512
    return total


def final_resources():
    result = resources()
    roles = {stage: dict(bytes=stage_retained(stage), cap_bytes=cap[1]*1024**2)
        for stage, cap in ALLOCATIONS.items()}
    if result["scratch_bytes"] != 0 or any(row["bytes"] > row["cap_bytes"] for row in roles.values()):
        raise ValueError("final role/scratch resource inventory")
    return dict(status="PASS_FINAL_RESOURCE_INVENTORY", roles=roles, resources=result,
        historical_role_exceptions="RETAINED_NOT_RETROACTIVE_PASS", financial_calls=0)


def register_allocation():
    if q.digest(ROOT/ALLOCATION_SOURCE) != ALLOCATION_SHA256:
        raise ValueError("prospective allocation source changed")
    if sum(v[1] for v in ALLOCATIONS.values()) != 144:
        raise ValueError("allocation exceeds approved total")
    row = dict(status="APPROVED_WITHIN_GLOBALS_NOT_NATIVE_PASS", source=ALLOCATION_SOURCE,
        source_sha256=ALLOCATION_SHA256, allocations=ALLOCATIONS, deadline=DEADLINE,
        prior_amendment_sha256=q.digest(HOME/"financial-json-amendment.json"),
        retained_by_stage={stage: stage_retained(stage) for stage in ALLOCATIONS}, resources=resources())
    row["parent_allocation_sha256"] = q.digest(HOME/"allocation-07.json")
    save(HOME/"allocation-08.json", row)
    return row


def register_report_amendment():
    from .report_contract import approval
    row = approval()
    row.update(status="APPROVED_PROSPECTIVE_NOT_NATIVE_PASS", started_at=START,
        deadline=DEADLINE, allocations=ALLOCATIONS, package_retained_cap_bytes=144*1024**2,
        prior_qualification_sha256=q.digest(HOME/"N06/qualification.json"), resources=resources())
    save(HOME/"financial-json-amendment.json", row)
    return row


def register():
    if HOME.exists():
        raise ValueError("package launch already registered; do not reset")
    subprocess.run(["git", "check-ignore", "-q", str(HOME.relative_to(ROOT))], cwd=ROOT, check=True)
    old = ROOT/".maturin/q121-16-5/attempt-001/packet-a-whole-cleanup-01/entry.json"
    pins = read(old)["pins"]
    for name, digest in pins.items():
        if q.digest(ROOT/name) != digest:
            raise ValueError("launch baseline changed: "+name)
    if q.digest(ROOT/WHEEL) != WHEEL_SHA256:
        raise ValueError("launch exact wheel")
    before = resources()
    HOME.mkdir()
    save(HOME/"baseline.json", dict(pins=pins, prior_entry_sha256=q.digest(old),
        package_guide_sha256=q.digest(ROOT/"docs/upgrades/q121-16-5/NIGHT_PACKET_A_COMPLETION_PACKAGE_V2.md"),
        registration_sha256=q.digest(ROOT/REGISTRATION), approved_commit="ddcfdfa",
        started_at=START, deadline=DEADLINE, safe_stop=DEADLINE-1800,
        stage_allocations=ALLOCATIONS, resources=before, financial_limit=18))
    # Retain exact original bytes before the sole planned shared-codec edit.
    for name in ("tools/q121_runtime/limited165/packets.py",):
        save(HOME/"before"/(hashlib.sha256(name.encode()).hexdigest()+".json"),
             dict(path=name, sha256=q.digest(ROOT/name), utf8=(ROOT/name).read_text()))
    return dict(status="APPROVED_LAUNCH_REGISTERED", started_at=START, deadline=DEADLINE,
                baseline_pins=len(pins), resources=before)


def round_path(stage, number):
    if stage not in ALLOCATIONS or not number.isdigit() or len(number) != 2:
        raise ValueError("registered stage/round")
    return HOME/stage/("round-"+number)


def source_inventory():
    return sorted(str(path.relative_to(ROOT)) for path in (ROOT/"tools/q121_runtime").rglob("*")
                  if path.is_file() and path.suffix in {".py", ".json"})


def seal(stage, number, paths):
    lane = round_path(stage, number)
    baseline = read(HOME/"baseline.json")
    pins = dict(baseline["pins"])
    for name, old in tuple(pins.items()):
        actual = q.digest(ROOT/name)
        if actual != old:
            before = HOME/"before"/(hashlib.sha256(name.encode()).hexdigest()+".json")
            if not name.startswith("tools/q121_runtime/") or not before.is_file():
                raise ValueError("unapproved/missing-before-image source delta: "+name)
            b = read(before)
            if b["sha256"] != old or hashlib.sha256(b["utf8"].encode()).hexdigest() != old:
                raise ValueError("authenticated source before-image")
            pins[name] = actual
    for name in paths:
        if (Path(name).is_absolute() or ".." in Path(name).parts
                or not name.startswith(("tools/", "tests/", "docs/"))):
            raise ValueError("source seal path")
        pins[name] = q.digest(ROOT/name)
    tool_roster = source_inventory()
    for name in tool_roster:
        if (ROOT/name).is_symlink():
            raise ValueError("source inventory symlink")
        pins[name] = q.digest(ROOT/name)
    if lane.exists():
        raise ValueError("source successor is create-only")
    lane.mkdir(parents=True)
    for name in paths:
        if name.startswith(("tools/", "tests/")):
            save(lane/"source"/(hashlib.sha256(name.encode()).hexdigest()+".json"),
                 dict(path=name, sha256=pins[name], utf8=(ROOT/name).read_text()))
    save(lane/"seal.json", dict(pins=pins, tool_roster=tool_roster, baseline_sha256=q.digest(HOME/"baseline.json"),
        stage=stage, round=number, resources=resources(), tests_native_authorized=stage=="N08"))
    return dict(status="SEALED", pins=len(pins), stage=stage, round=number)


def verify(lane):
    sealed = read(lane/"seal.json")
    if "tool_roster" in sealed and sealed["tool_roster"] != source_inventory():
        raise ValueError("sealed research tool roster changed")
    for name, digest in sealed["pins"].items():
        if (ROOT/name).is_symlink() or q.digest(ROOT/name) != digest:
            raise ValueError("sealed source changed: "+name)
    return sealed


def native_admission():
    """An existing receipt is not permission: every source/output gate must pass."""
    # Source qualification constructs this roster under the native-denied
    # worker. Runtime preflight must not import a site-packages native fallback.
    roster = HOME/"request-roster.json"
    expected = read(roster)
    if type(expected) is not list or len(expected) != 15 or len({row["request_sha256"] for row in expected}) != 15:
        raise ValueError("complete source-constructed request roster required")
    source_pins = {}
    for stage, status in (("N06", "PASS_COMPLETE_OUTPUT_BOUND"),
                          ("N07", "PASS_WHOLE_PACKET_SYNTHETIC")):
        selected = HOME/stage/"qualification-selection.json"
        successors = sorted((HOME/stage).glob("qualification-selection-successor-round-*.json"))
        if successors:
            selected = successors[-1]
        if selected.exists():
            pointer = read(selected)
            if (type(pointer.get("name")) is not str or "/" in pointer["name"] or ".." in pointer["name"]
                    or not pointer["name"].endswith(".json")):
                raise ValueError("qualified successor identity")
            path = HOME/stage/pointer["name"]
            if path.is_symlink() or q.digest(path) != pointer["sha256"]:
                raise ValueError("qualified successor custody changed")
        else:
            path = HOME/stage/"qualification.json"
        row = read(path)
        if (row.get("status") != status or row.get("requests") != expected
                or row.get("request_roster_sha256") != q.digest(roster)
                or row.get("all_required_gates_pass") is not True
                or not row.get("source_pins")):
            raise ValueError("complete "+stage+" qualification required before native")
        for name, digest in row["source_pins"].items():
            if q.digest(ROOT/name) != digest:
                raise ValueError("native qualification source invalidated: "+name)
            if name in source_pins and source_pins[name] != digest:
                raise ValueError("qualification source authorities disagree")
            source_pins[name] = digest
    return dict(status="PASS_NATIVE_PREPARATION_ONLY", financial_calls=0, source_pins=source_pins)


def needs_scratch(kind, argv):
    return kind == "native" or argv[4:5] == ["pytest"]


def command(stage, number, name, kind, argv):
    lane = round_path(stage, number)
    sealed = verify(lane)
    if stage_retained(stage) > ALLOCATIONS[stage][1]*1024**2:
        raise ValueError("stage retained allocation exceeded")
    if not name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):
        raise ValueError("command identity")
    if kind not in {"source", "native", "metadata"} or kind == "native" and stage != "N08":
        raise ValueError("command authority")
    if kind == "native":
        native_admission()
    receipts = [read(p) for p in HOME.glob("*/round-*/commands/*/receipt.json")]
    if any(row["status"] != "PASS" for p in lane.glob("commands/*/receipt.json") for row in (read(p),)):
        raise ValueError("failed lane requires a sealed successor")
    used = 60+sum(row["seconds"] for row in receipts)
    own = sum(row["seconds"] for row in receipts if row["stage"] == stage)
    timeout = 120 if kind == "native" else 180
    expected_worker = "tools.q121_runtime.packet_public.night_"+("native" if kind=="native" else "worker")
    if argv[:4] != [sys.executable, "-B", "-m", expected_worker]:
        raise ValueError("only the registered bounded worker may execute")
    if kind == "source" and argv[4:5] == ["pytest"] and any(
            node.split("::")[0] not in sealed["pins"] for node in argv[5:]):
        raise ValueError("test file is not part of the immutable source seal")
    if used+timeout+60 > 7200 or own+timeout+30 > ALLOCATIONS[stage][0]:
        raise ValueError("command and custody budget admission")
    if time.time()+timeout+1800 >= DEADLINE:
        raise ValueError("safe stop admission")
    out = lane/"commands"/name
    out.mkdir(parents=True, exist_ok=False)
    scratch = lane/"scratch"
    if needs_scratch(kind, argv):
        scratch.mkdir(exist_ok=True)
    save(out/"intent.json", dict(stage=stage, kind=kind, argv=argv,
        used_command_seconds=used,
        financial_calls_authorized=int(kind=="native" and argv[4:5]==["run"])))
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", TMPDIR=str(scratch),
        Q121_NIGHT_LANE=str(lane), Q121_NIGHT_COMMAND=str(out))
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    start, peak, child, code, failure = time.monotonic(), 0, None, -1, None
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="Q121-Packet-A-V2", command=argv,
                           inherit_to_child=True) as owner:
            resources(runtime=kind=="native")
            with (out/"command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, q.owned_rss(os.getpid()))
                    resources()
                    if peak > (1024 if kind=="native" else 512)*1024**2 or time.monotonic()-start >= timeout:
                        raise ValueError("owned RSS/command time guard")
                    time.sleep(.1)
                code = child.wait()
            verify(lane)
            resources()
            if stage_retained(stage) > ALLOCATIONS[stage][1]*1024**2:
                raise ValueError("stage retained allocation exceeded after command")
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    result = dict(status="PASS" if code==0 and failure is None else "FAIL_RETAINED",
        stage=stage, kind=kind, seconds=time.monotonic()-start, returncode=code,
        peak_owned_rss_bytes=peak, guard_failure=failure)
    save(out/"receipt.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("register")
    for action in ("seal", "run"):
        cmd = commands.add_parser(action)
        cmd.add_argument("--stage", choices=tuple(ALLOCATIONS), required=True)
        cmd.add_argument("--round", default="01")
        if action == "run":
            cmd.add_argument("--name", required=True)
            cmd.add_argument("--kind", default="source")
        cmd.add_argument("args", nargs="+" if action=="seal" else argparse.REMAINDER)
    a = parser.parse_args()
    result = register() if a.action=="register" else seal(a.stage, a.round, a.args) if a.action=="seal" else command(
        a.stage, a.round, a.name, a.kind, a.args[1:] if a.args[:1]==["--"] else a.args)
    print(json.dumps(result, sort_keys=True))
