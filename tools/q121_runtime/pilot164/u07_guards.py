"""One-case authority, exact intent binding and bounded shared-resource guards."""
import json
import math
import os
from pathlib import Path


def intent_pins(c):
    return {str(p.relative_to(c.ROOT)):c.digest(p) for p in c.PARENT.glob("**/native-session-intents/*.json")
        if not p.is_relative_to(c.PARENT/"scratch")}


def verify_intents(c,entry):
    current = intent_pins(c);base = entry["original_intent_pins"]
    if any(current.get(n) != h for n,h in base.items()):
        raise ValueError("spent original financial intent changed")
    added = set(current)-set(base)
    expected = {str(p.relative_to(c.ROOT)) for p in (c.LANE/"native-session-intents").glob("*.json")}
    if added != expected or len(added) > 1:
        raise ValueError("unexpected/second financial intent")
    for name in added:
        p=c.ROOT/name;intent=json.loads(p.read_text());binding=intent["binding"]
        if (p.name != "01.json" or intent["native_calls"] != 1
                or binding != dict(key=c.SELECTED[0],request_sha256=c.REQUEST_SHA,
                    expected_sha256=c.EXPECTED_SHA,native_wheel_sha256=c.WHEEL_SHA,entry_sha256=c.digest(c.ENTRY))
                or intent["output"] != str((c.LANE/"commands/case-01").relative_to(c.ROOT))):
            raise ValueError("exact successor intent binding required")


def spent(c,*,current=None):
    total=c.PRIOR_CHARGE
    if (c.LANE/"entry-timing.json").exists():
        total+=json.loads((c.LANE/"entry-timing.json").read_text())["seconds"]
    for p in (c.LANE/"guards").glob("*/entry.json"):
        receipt=p.with_name("receipt.json")
        if not receipt.exists():
            if p.parent.name == (current or os.environ.get("Q121_FOUR_PILOT_COMMAND")):
                continue
            raise ValueError("nonterminal command, no retry")
        total+=json.loads(receipt.read_text())["seconds"]
    cleanup=c.LANE/"cleanup.json"
    if cleanup.exists():
        closed=json.loads(cleanup.read_text())["aggregate_charged_seconds"]
        validate_cleanup(c,closed)
        if closed < total:raise ValueError("cleanup cannot reset charged work")
        total=closed
    return total


def resources(c,*,forecast=0,current=None):
    if any(p.is_symlink() or p.resolve() != p for p in (c.LANE,c.SCRATCH,c.TARGET)):
        raise ValueError("unreviewed execution/staging path")
    fs=os.statvfs(c.ROOT)
    ram=next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines()
        if s.startswith("MemAvailable:"))
    scratch=c.allocated(c.SCRATCH) if c.SCRATCH.exists() else 0
    retained=c.allocated(c.LANE) if c.LANE.exists() else 0
    phase=c.q.retained_bytes(c.PARENT);seconds=spent(c,current=current)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+64*1024**2 or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained+forecast > 2*1024**2
            or phase+forecast > 128*1024**2 or seconds > 1200 or seconds-c.PRIOR_CHARGE > 600):
        raise ValueError("one-case resource admission failed")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,available_ram_bytes=ram,
        scratch_bytes=scratch,incremental_retained_bytes=retained,phase_unique_inode_allocated_bytes=phase,
        charged_command_seconds=seconds)


def validate_elapsed(c,prior,elapsed):
    if (not math.isfinite(prior) or not math.isfinite(elapsed) or prior < c.PRIOR_CHARGE
            or elapsed < 0 or elapsed > 120 or prior+elapsed > 1200
            or prior+elapsed-c.PRIOR_CHARGE > 600):
        raise ValueError("one-case time budget exceeded")


def validate_cleanup(c,total):
    if (not math.isfinite(total) or total < c.PRIOR_CHARGE or total > 1200
            or total-c.PRIOR_CHARGE > 600):
        raise ValueError("one-case cleanup aggregate budget exceeded")


def validate_command(role,name):
    if role not in {"pure","restore","probe","case","cold"} or name != role+"-01":
        raise ValueError("fixed one-case command identity required")


def require_gate(c,role):
    child=c.LANE/"commands"/(role+"-01")/"receipt.json"
    parent=c.LANE/"guards"/(role+"-01")/"receipt.json"
    if child.is_file() and parent.is_file():
        a,b=json.loads(child.read_text()),json.loads(parent.read_text())
        if (a["status"] == b["status"] == "PASS" and a.get("role") == role
                and a["entry_sha256"] == b["entry_sha256"] == c.digest(c.ENTRY)
                and b["child_receipt_sha256"] == c.digest(child)
                and b.get("exit_code") == 0 and b.get("stop_reason") is None
                and (role not in {"pure","cold"} or
                    a.get("boundary",{}).get("status") == "PASS_CONTRACT_ONLY_BOUNDARY")):
            return
    raise ValueError("current-entry child and guard PASS required: "+role)


def require_case(c,key,*,current=None):
    if key != c.SELECTED[0] or list((c.LANE/"native-session-intents").glob("*.json")):
        raise ValueError("one-case roster/spent slot; no retry")
    active=current or os.environ.get("Q121_FOUR_PILOT_COMMAND")
    if any(p.name != active for p in (c.LANE/"guards").glob("case-*")):
        raise ValueError("uncertain prior financial command; no retry")


def before_command(c,role,name,key):
    prerequisites={"pure":(),"restore":("pure",),"probe":("pure","restore"),
        "case":("pure","restore","probe"),"cold":("pure","restore","probe","case")}
    validate_command(role,name)
    for required in prerequisites[role]:require_gate(c,required)
    if role == "case":require_case(c,key,current=name)
    elif key is not None:raise ValueError("case argument outside financial role")
    if (c.LANE/"guards"/name).exists():raise ValueError("command already spent; no retry")


def saved_packets(c):
    require_gate(c,"case")
    entry=c.load_entry();history=c.protected_history();result=[]
    for name in ("u04-u07-native-02/commands/case-01","u04-u07-native-03/commands/case-01",
                 "u04-u07-native-03/commands/case-02"):
        packet=c.PARENT/name/"full-output.json"
        if c.digest(packet) != history[str(packet.relative_to(c.ROOT))]:
            raise ValueError("saved account packet changed")
        result.append(packet)
    intents=list((c.LANE/"native-session-intents").glob("*.json"))
    verify_intents(c,entry)
    if len(intents) != 1:raise ValueError("one successor intent required")
    successor=c.LANE/"commands/case-01/full-output.json"
    if set((c.LANE/"commands").glob("case-*/full-output.json")) != {successor}:
        raise ValueError("unbound or missing successor packet")
    binding=json.loads(intents[0].read_text())["binding"]
    if (json.loads((successor.parent/"binding.json").read_text()) != binding
            or json.loads(successor.read_text()).get("binding") != binding):
        raise ValueError("successor packet is not bound to its intent")
    result.append(successor)
    return result


def packet_store(c,packet):
    if packet.parent == c.PARENT/"u04-u07-native-02/commands/case-01":
        return c.PARENT/"u04-u07-native-02/blobs"
    if packet.parent in (c.PARENT/"u04-u07-native-03/commands/case-01",c.PARENT/"u04-u07-native-03/commands/case-02"):
        return c.PARENT/"u04-u07-native-03/blobs"
    if packet.parent == c.LANE/"commands/case-01":return c.LANE/"blobs"
    raise ValueError("unadmitted saved packet")
