"""Host-only deletion of sealed, inactive qualification scratch inventories."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from .. import qualify as q
from ..cleanup import host_owners
from ..owner import runtime_owner
from .context import Context, resources, spent
from .register import verify


def cleanup(context=None, *, verify_seal=verify, resource_state=resources, debit=spent):
    context = Context() if context is None else context
    start = time.monotonic()
    out = context.lane / "cleanup"
    out.mkdir(exist_ok=False)
    q.save(out / "entry.json", dict(started_at=time.time(), prior_command_seconds=debit(context, permit_failure=True),
        scratch_inventory=[str(p.relative_to(context.root)) for p in context.roots]))
    failure, checked, removed, before, after, protected = None, 0, [], None, None, {}
    try:
        seal = verify_seal(context)
        protected = dict(seal["pins"])
        for path in context.lane.rglob("*"):
            if path.is_file() and not path.is_relative_to(context.lane / "scratch"):
                protected[str(path.relative_to(context.root))] = q.digest(path)
        q.save(out / "protected.json", protected)
        for root in context.roots:
            if root.is_symlink() or root.resolve() != root:
                raise ValueError("unreviewed scratch root")
            subprocess.run(["git", "check-ignore", "-q", str(root.relative_to(context.root))],
                           cwd=context.root, check=True)
        with runtime_owner(context.root / ".maturin/q121-runtime-owner.lock", phase="controller-native-cleanup",
                           command="host-verified registered scratch cleanup"):
            checked, busy = host_owners(context.roots)
            if busy:
                raise ValueError("active scratch owners: " + repr(busy))
            before = resource_state(context)
            inventory = {}
            for root in context.roots:
                links, count = {}, 0
                for path in root.rglob("*"):
                    if path.is_symlink():
                        # Only pytest-current links to fixtures in this exact root.
                        if root != context.roots[3] or not path.resolve(strict=True).is_relative_to(root):
                            raise ValueError("unreviewed scratch symlink")
                        links[str(path.relative_to(root))] = os.readlink(path)
                    elif path.is_file():
                        count += 1
                inventory[str(root.relative_to(context.root))] = dict(files=count, symlinks=links,
                    allocated_file_bytes=q.scratch_bytes(root))
            q.save(out / "scratch-inventory.json", inventory)
            for root in context.roots:
                item = inventory[str(root.relative_to(context.root))]
                for link in item["symlinks"]:
                    (root / link).unlink()
                if root.exists():
                    shutil.rmtree(root)
                    removed.append(dict(path=str(root.relative_to(context.root)), **item))
            for name, expected in protected.items():
                if q.digest(context.root / name) != expected:
                    raise ValueError("protected file changed: " + name)
            verify_seal(context)
            after = resource_state(context)
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
    result = dict(status="PASS_HOST_VERIFIED_CLEANUP" if failure is None else "FAIL_RETAINED_CLEANUP",
        stop_reason=failure, host_pids_checked=checked, protected_files=len(protected),
        source_artifact_evidence_preserved=failure is None, removed=removed, before=before, after=after,
        observed_free_delta_bytes=after["free_bytes"] - before["free_bytes"] if after and before else None,
        wall_seconds=time.monotonic() - start, python_financial_calls=0)
    q.save(out / "receipt.json", result)
    return result


if __name__ == "__main__":
    value = cleanup()
    print(json.dumps(value, sort_keys=True))
    raise SystemExit(value["status"] != "PASS_HOST_VERIFIED_CLEANUP")
