"""Pinned cold recovery and custody overlay; never reruns the spent account."""
import json
import time

PRIOR_NAME = "u04-u07-native-02"
PRIOR_ENTRY_SHA = "1e16b7140d7d32e1e05812a9b34ae06ac68936967494149c60d167b80532b898"
PRIOR_CLEANUP_SHA = "1755ff8a68172d7290ab55c4fd623872618de1ff66f9b28e596d130bda5c68e6"
PRIOR_GUARD_SHA = "17220b42dea549cbcb7ef82f3d7bdc8a24cc93847abc2c236a4cf65923237ee4"
PRIOR_PACKET_SHA = "351bee43bc7e343b35a73c37795b6b198c3527070ed6411cd293244427fa61fd"


def prior_entry(c):
    parent=c.PARENT/PRIOR_NAME
    if c.digest(parent/"entry.json")!=PRIOR_ENTRY_SHA or c.digest(parent/"cleanup.json")!=PRIOR_CLEANUP_SHA:
        raise ValueError("prior entry/cleanup custody differs")
    cleanup=json.loads((parent/"cleanup.json").read_text())
    if cleanup["aggregate_charged_seconds"]!=c.PRIOR_CHARGE:
        raise ValueError("prior cost cannot be reset")
    return json.loads((parent/"entry.json").read_text())


def prior_history(c):
    entry=prior_entry(c);path=c.PARENT/PRIOR_NAME/"historical-pins.json"
    if c.digest(path)!=entry["historical_pins_sha256"]:
        raise ValueError("prior history manifest differs")
    pins=json.loads(path.read_text());c.verify(pins)
    return pins


def prior_packet(c):
    prior_entry(c)
    path=c.PARENT/PRIOR_NAME/"commands/case-01/full-output.json"
    guard=c.PARENT/PRIOR_NAME/"guards/case-01/receipt.json"
    if (c.digest(path)!=PRIOR_PACKET_SHA or c.digest(guard)!=PRIOR_GUARD_SHA
            or json.loads(guard.read_text())["status"]!="FAIL_RETAINED"):
        raise ValueError("spent packet or retained failure differs")
    return path


def audit_prior(c, output):
    from .packet import read_packet
    from .oracle import audit
    packet=prior_packet(c);binding=json.loads((packet.parent/"binding.json").read_text())
    case,_envelope,row=c.cases()[c.SELECTED[0]]
    if (binding["entry_sha256"]!=PRIOR_ENTRY_SHA or binding["native_wheel_sha256"]!=c.WHEEL_SHA
            or binding["request_sha256"]!=row["request_sha256"]
            or binding["expected_sha256"]!=row["expected_sha256"]):
        raise ValueError("spent account's request/expectation binding differs")
    report=audit(case,read_packet(packet.parent,store_root=packet.parents[2]/"blobs",binding=binding))
    result=dict(status="PASS_COLD_RECOVERY_ORIGINAL_FAIL_RETAINED",oracle=report,
        packet_sha256=PRIOR_PACKET_SHA,prior_guard_sha256=PRIOR_GUARD_SHA,
        source_entry_sha256=c.digest(c.ENTRY),financial_calls=0,native_imports=0,
        original_receipt_status="FAIL_RETAINED",account_rerun=False)
    c.save(output/"recovered-oracle.json",result)
    c.save(c.LANE/"recovery.json",result)
    return result


def init(c):
    start=time.monotonic()
    if c.LANE.exists() or c.SCRATCH.exists():
        raise ValueError("fresh recovery roots required")
    prior_packet(c);base=prior_history(c)
    c.resources(forecast=1536*1024)
    intents=c.intent_paths()
    if len(intents)!=59:
        raise ValueError("59 original intents required before recovery")
    old,changed=c.qualified_source_lineage()
    from .artifact import verified_members
    verified_members(owner=c)
    current={str(p.relative_to(c.ROOT)):c.digest(p) for p in c.PARENT.rglob("*")
        if p.is_file() and not p.is_relative_to(c.PARENT/"scratch")}
    if any(current.get(n)!=h for n,h in base.items()):
        raise ValueError("historical evidence changed")
    delta={n:h for n,h in current.items() if n not in base}
    pins={n:c.digest(c.ROOT/n) for n in old}
    for pattern in ("tools/q121_runtime/pilot164/*.py","tests/tools/*u04_u07*.py"):
        pins.update({str(p.relative_to(c.ROOT)):c.digest(p) for p in c.ROOT.glob(pattern)})
    pins[str(c.ADMISSION.relative_to(c.ROOT))]=c.digest(c.ADMISSION)
    c.LANE.mkdir()
    c.save(c.LANE/"historical-pins.json",delta)
    c.save(c.ENTRY,dict(schema=c.ENTRY_SCHEMA,owner_approved=True,
        maximum_calls=c.MAX_CALLS,selected=c.SELECTED,financial_selected=c.FINANCIAL_SELECTED,
        manifest_sha256=c.MANIFEST_SHA,wheel_sha256=c.WHEEL_SHA,candidate_sha256=c.CANDIDATE_SHA,
        source_pins=pins,historical_pins_sha256=c.digest(c.LANE/"historical-pins.json"),
        historical_files=len(current),historical_base_sha256=prior_entry(c)["historical_pins_sha256"],
        original_intent_pins={str(p.relative_to(c.ROOT)):c.digest(p) for p in intents},
        intent_count_before=59,approved_harness_deltas=changed,
        scratch_inventory=[str(c.SCRATCH.relative_to(c.ROOT))],native_builds_authorized=0,
        prior_charged_seconds=c.PRIOR_CHARGE,phase="Q121-16.4",admission_sha256=c.digest(c.ADMISSION)))
    c.save(c.LANE/"entry-timing.json",dict(seconds=time.monotonic()-start,native_calls=0))
    c.save(c.LANE/"entry-resources.json",c.resources(forecast=1536*1024))
