"""Reconcile retained NAV-only evidence; never promote the whole subphase."""
from __future__ import annotations

import json
import os
import re
from xml.etree import ElementTree as ET

from .current_source import ROOT, safe_file, sha, verify
from .owner import runtime_owner
from .qualify import retained_bytes

LANE = ROOT / ".maturin/q121-16-2/attempt-001"


def checked(name):
    directory = LANE / name
    raw = (directory / "receipt.json").read_bytes()
    receipt = json.loads(raw)
    if (receipt["status"] != "PASS" or not receipt["source_unchanged"]
            or sha((directory / "command.log").read_bytes()) != receipt["log_sha256"]
            or sha((directory / "source-pins.json").read_bytes()) != receipt["source_pins_sha256"]):
        raise ValueError("retained proof differs: " + name)
    return receipt, {"path": str((directory / "receipt.json").relative_to(ROOT)), "sha256": sha(raw)}


def main():
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121162-nav-reconciliation", command=[__file__]):
        source = verify()
        names = ("nav-stable-final", "native-account-regression-final", "native-nav-suites-final",
            "native-nav-build-v2", "nav-architecture", "nav-docs-links", "nav-restore-exact", "nav-restored-import")
        proofs = {name: checked(name) for name in names}
        root = ET.parse(LANE / "nav-stable-final.xml").getroot()
        suites = list(root.iter("testsuite"))
        tests = sum(int(s.attrib["tests"]) for s in suites)
        if tests != 291 or any(int(s.attrib[k]) for s in suites for k in ("failures", "errors", "skipped")):
            raise ValueError("final Python cases/dispositions differ")
        rust = 0
        for name in ("native-account-regression-final", "native-nav-suites-final"):
            log = (LANE / name / "command.log").read_text()
            rust += sum(map(int,re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",log)))
        if rust != 133:
            raise ValueError("native witness counts differ")
        candidate = json.loads((LANE / "native-candidate-v2.json").read_text())
        if sha(safe_file(ROOT, candidate["wheel"]).read_bytes()) != candidate["wheel_sha256"]:
            raise ValueError("native artifact custody differs")
        cleanup = json.loads((LANE / "cleanup-nav-final.json").read_text())
        if cleanup["status"] != "PASS" or cleanup["busy_owners"] or cleanup["protected_mismatches"]:
            raise ValueError("cleanup not reconciled")
        scratch = LANE / "scratch"
        plan = json.loads((ROOT / "docs/upgrades/q121-16-2/test_execution_plan.json").read_text())
        if any((scratch / name).exists() for name in plan["internal_scratch_children"]):
            raise ValueError("registered scratch has not been released")
        fs = os.statvfs(ROOT)
        retained = retained_bytes(LANE)
        if fs.f_bavail*fs.f_frsize < plan["limits"]["minimum_free_disk_bytes"] or retained > plan["limits"]["retained_bytes"]:
            raise ValueError("terminal retained/reserve budget differs")
        value = dict(schema="quantbt.q121162.nav_component_receipt.v1",
            status="NAV_LOCAL_QUALIFIED", whole_phase_status="OPEN_TRANSPORT_REPORT_FREEZE_PENDING",
            python_cases=tests, rust_cases=rust, source=source, proofs={k:v[1] for k,v in proofs.items()},
            wheel=candidate["wheel"], wheel_sha256=candidate["wheel_sha256"],
            artifact_scope="LOCAL_CPYTHON312_ONLY_NOT_PUBLIC_CERTIFICATION",
            cleanup_path=str((LANE / "cleanup-nav-final.json").relative_to(ROOT)),
            available_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail, retained_bytes=retained,
            financial_wfo="NOT_ACTIVATED", publication="NOT_AUTHORIZED", future_phases="NOT_AUTHORIZED")
        output = ROOT / "docs/upgrades/q121-16-2/nav_component_receipt.json"
        with output.open("x") as stream:
            json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False)
            stream.write("\n")
        print(json.dumps(value,sort_keys=True))


if __name__ == "__main__":
    main()
