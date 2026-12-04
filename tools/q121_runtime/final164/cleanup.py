"""Host-owner cleanup of only the final acceptance disposable root."""
import json
import os
import shutil
import subprocess
import time

from . import control as c
from ..cleanup import host_owners
from ..owner import runtime_owner


def main():
    started=time.monotonic()
    with runtime_owner(c.ROOT/".maturin/q121-runtime-owner.lock",phase="q121164-final-cleanup",command=[__file__]):
        data=c.entry();subprocess.run(["git","check-ignore","-q",str(c.SCRATCH.relative_to(c.ROOT))],check=True,cwd=c.ROOT)
        if c.SCRATCH.is_symlink() or c.SCRATCH.resolve()!=c.SCRATCH:
            raise ValueError("registered scratch identity differs")
        checked,busy=host_owners((c.SCRATCH,))
        if busy:raise ValueError("owned scratch remains active")
        if list(c.SCRATCH.glob("emergency-*")):raise ValueError("uncopied emergency packet")
        before=c.resources();preserved={str(p.relative_to(c.ROOT)):c.digest(p) for p in c.LANE.rglob("*") if p.is_file()}
        c.save(c.LANE/"cleanup-current-pins.json",preserved)
        links=[]
        for p in c.SCRATCH.rglob("*"):
            if p.is_symlink():
                if not p.resolve().is_relative_to(c.SCRATCH):raise ValueError("external scratch symlink")
                links.append(str(p.relative_to(c.ROOT)))
        shutil.rmtree(c.SCRATCH);c.verify(preserved);c.entry();after=c.resources()
        seconds=sum(json.loads(p.read_text())["seconds"] for p in (c.LANE/"commands").glob("*/receipt.json"))
        seconds+=sum(json.loads(p.read_text())["seconds"] for p in c.LANE.glob("*-timing.json"))
        elapsed=time.monotonic()-started
        if seconds+elapsed+30>1200 or c.PRIOR_SECONDS+seconds+elapsed+30>1800:
            raise ValueError("final cleanup time budget exceeded")
        c.save(c.LANE/"cleanup.json",dict(status="PASS_HOST_REGISTERED_SCRATCH_CLEANUP",host_pids_checked=checked,
            busy=[],protected_mismatches=[],source_files=len(data["source_pins"]),historical_files=len(json.loads((c.ROOT/data["historical_pins"]).read_text())),
            before=before,after=after,observed_free_bytes_delta=after["free_bytes"]-before["free_bytes"],
            removed=[str(c.SCRATCH.relative_to(c.ROOT))],reviewed_internal_symlinks=links,
            original_intents=63,new_account_attempts=len(list((c.LANE/"native-session-intents").glob("*.json"))),
            additional_charged_seconds=seconds+elapsed+30,carried_prior_seconds=c.PRIOR_SECONDS,
            cumulative_charged_seconds=c.PRIOR_SECONDS+seconds+elapsed+30,
            environments_or_services_changed=0,next_phase=False))
    print("PASS host cleanup; all retained evidence preserved")


if __name__=="__main__":
    main()
