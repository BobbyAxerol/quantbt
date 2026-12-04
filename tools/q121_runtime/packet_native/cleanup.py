"""Host-only cleanup of the four registered Packet A reproducible roots."""
from __future__ import annotations

import json
import shutil
import subprocess
import time

from .. import qualify as q
from ..cleanup import host_owners
from ..owner import runtime_owner
from .context import Context, resources, spent, current
from .register import verify_absolute


def main():
    context = current()
    start = time.monotonic()
    out = context.lane/"cleanup"
    out.mkdir(exist_ok=False)
    q.save(out/"entry.json",dict(started_at=time.time(),prior_command_seconds=spent(context,permit_failure=True),
        roots=[str(path.relative_to(context.root)) for path in context.roots]))
    failure,removed,before,after,protected,checked = None,[],None,None,{},0
    try:
        seal = verify_absolute(context)
        protected = dict(seal["pins"])
        for base in (context.phase/"packet-a-native-qualification-01",context.lane,context.wheels):
            for path in base.rglob("*"):
                if path.is_file():
                    protected[str(path.relative_to(context.root))] = q.digest(path)
        for root in context.roots:
            if root.is_symlink() or root.resolve() != root:
                raise ValueError("unreviewed cleanup root")
            if any(path.is_symlink() for path in root.rglob("*")):
                raise ValueError("unreviewed symlink within scratch")
            subprocess.run(["git","check-ignore","-q",str(root.relative_to(context.root))],
                           cwd=context.root,check=True)
        with runtime_owner(context.root/".maturin/q121-runtime-owner.lock",phase="Packet-A-native-cleanup",
                           command="registered inactive scratch cleanup"):
            checked,busy = host_owners(list(context.roots))
            if busy:
                raise ValueError("scratch has active host owners: " + repr(busy))
            before = resources(context,full=True)
            for root in context.roots:
                amount = q.scratch_bytes(root)
                if root.exists():
                    shutil.rmtree(root)
                    removed.append(dict(path=str(root.relative_to(context.root)),allocated_file_bytes=amount))
            for name,expected in protected.items():
                if q.digest(context.root/name) != expected:
                    raise ValueError("protected evidence changed during cleanup: " + name)
            after = resources(context,full=True)
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
    receipt = dict(status="PASS_HOST_VERIFIED_CLEANUP" if failure is None else "FAIL_RETAINED_CLEANUP",
        stop_reason=failure,host_pids_checked=checked,protected_files=len(protected),removed=removed,
        before=before,after=after,wall_seconds=time.monotonic()-start,python_financial_calls=0,
        source_artifact_evidence_preserved=failure is None)
    q.save(out/"receipt.json",receipt)
    print(json.dumps(receipt,sort_keys=True))
    return int(failure is not None)


if __name__ == "__main__":
    raise SystemExit(main())
