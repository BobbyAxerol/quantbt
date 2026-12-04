"""Reconcile final local transport evidence without promoting later gates."""
from __future__ import annotations

import json
import os
from xml.etree import ElementTree as ET
import zipfile

from .current_source import ROOT, safe_file, sha, verify
from .owner import runtime_owner
from .qualify import retained_bytes

LANE=ROOT/".maturin/q121-16-2/attempt-001"


def checked(name):
    folder=LANE/name
    raw=(folder/"receipt.json").read_bytes()
    value=json.loads(raw)
    if (value["status"]!="PASS" or not value["source_unchanged"]
            or sha((folder/"command.log").read_bytes())!=value["log_sha256"]
            or sha((folder/"source-pins.json").read_bytes())!=value["source_pins_sha256"]):
        raise ValueError("passing proof custody differs: "+name)
    return value,dict(path=str((folder/"receipt.json").relative_to(ROOT)),sha256=sha(raw))


def main():
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="q121162-closeout",command=[__file__]):
        source=verify()
        names=("native-transport-owner-build","transport-final-regression","transport-artifact-probe",
               "transport-architecture","transport-docs-links","transport-source-final")
        proofs={name:checked(name) for name in names}
        junit=LANE/"transport-final-regression.xml"
        suites=list(ET.parse(junit).getroot().iter("testsuite"))
        counts={key:sum(int(s.attrib[key]) for s in suites) for key in ("tests","failures","errors","skipped")}
        if counts["tests"]<3500 or any(counts[key] for key in ("failures","errors","skipped")):
            raise ValueError("final regression has unresolved or unexecuted cases")
        pins=json.loads((LANE/"transport-final-regression/source-pins.json").read_text())
        manifest=json.loads((ROOT/"docs/upgrades/q121-16-2/transport_source_contract_v2.json").read_text())
        if any(pins.get(name)!=digest for name,digest in manifest["members"].items()):
            raise ValueError("final suite did not execute current production source")
        nav=json.loads((ROOT/"docs/upgrades/q121-16-2/current_source_contract.json").read_text())
        core={name:digest for name,digest in nav["members"].items()
              if name.startswith("rust/crates/") or name in ("rust/Cargo.toml","rust/Cargo.lock")}
        if any(manifest["members"].get(name)!=digest for name,digest in core.items()):
            raise ValueError("cannot reuse unchanged native engine witnesses")
        reused={name:checked(name)[1] for name in ("native-account-regression-final","native-nav-suites-final")}
        for name in reused:
            previous=json.loads((LANE/name/"source-pins.json").read_text())
            if any(previous.get(path)!=digest for path,digest in core.items()):
                raise ValueError("reused engine witness was not bound to the same dependency source")
        candidate=json.loads((LANE/"native-candidate-v4.json").read_text())
        wheel=safe_file(ROOT,candidate["wheel"])
        if sha(wheel.read_bytes())!=candidate["wheel_sha256"]: raise ValueError("native wheel changed")
        with zipfile.ZipFile(wheel) as archive:
            if any(sha(archive.read(name))!=digest for name,digest in candidate["files"].items()):
                raise ValueError("native wheel members changed")
        probe=json.loads((LANE/"transport_probe.json").read_text())
        if probe["status"]!="PASS" or probe["wheel_sha256"]!=candidate["wheel_sha256"]:
            raise ValueError("executed artifact differs")
        cleanup=json.loads((LANE/"cleanup-transport-final.json").read_text())
        if cleanup["status"]!="PASS" or cleanup["busy_owners"] or cleanup["protected_mismatches"]:
            raise ValueError("host cleanup is incomplete")
        plan=json.loads((ROOT/"docs/upgrades/q121-16-2/test_execution_plan.json").read_text())
        if any((LANE/"scratch"/name).exists() for name in plan["internal_scratch_children"]):
            raise ValueError("registered scratch remains")
        fs=os.statvfs(ROOT)
        retained=retained_bytes(LANE)
        if (fs.f_bavail*fs.f_frsize<plan["limits"]["minimum_free_disk_bytes"]
                or retained>plan["limits"]["retained_bytes"]): raise ValueError("terminal budget differs")
        value=dict(schema="quantbt.q121162.local_phase_receipt.v1",status="LOCAL_SCOPE_COMPLETE_CLEANUP_PASS",
            source=source,final_python_cases=counts,proofs={k:v[1] for k,v in proofs.items()},
            reused_rust_witnesses=dict(cases=133,source_members_verified=len(core),
                reason="EXACT_UNCHANGED_ENGINE_AND_DEPENDENCY_SOURCE_NOT_REEXECUTED",proofs=reused),
            native_candidate=candidate,workload_probe=dict(path=str((LANE/"transport_probe.json").relative_to(ROOT)),
                sha256=sha((LANE/"transport_probe.json").read_bytes())),
            cleanup=dict(path=str((LANE/"cleanup-transport-final.json").relative_to(ROOT)),
                sha256=sha((LANE/"cleanup-transport-final.json").read_bytes())),
            retained_bytes=retained,available_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,
            failed_evidence="RETAINED_NOT_REWRITTEN",financial_wfo="NOT_ACTIVATED_REQUIRES_16_3",
            qualification_scope="LOCAL_SOURCE_PLUS_EXACT_NATIVE_CPYTHON312_NOT_FINAL_PACKAGE_OR_REMOTE",
            future_subphases="NOT_AUTHORIZED",push="NOT_AUTHORIZED",publication="NOT_AUTHORIZED")
        output=ROOT/"docs/upgrades/q121-16-2/local_phase_receipt.json"
        with output.open("x") as stream:
            json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False)
            stream.write("\n")
        print(json.dumps(value,sort_keys=True,allow_nan=False))


if __name__=="__main__": main()
