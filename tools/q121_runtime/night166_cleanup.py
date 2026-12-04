"""Host-visible, inventory-only cleanup after N03 terminal commands."""
import json
from pathlib import Path
import shutil
import subprocess
import time

from .cleanup import host_owners
from .night165_native import allocated
from .night166_control import PHASE,ROOT,save
from .owner import runtime_owner
from .qualify import digest


def cleanup():
    started=time.monotonic()
    targets=[PHASE/'scratch'/f'night-n03-0{n}' for n in (1,2,3,4)]
    destination=PHASE/'night-n03-04/round-cleanup.json'
    if destination.exists(): raise ValueError('N03_CLEANUP_NO_RETRY')
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='night-n03-cleanup',command=[__file__]):
        for path in targets:
            if path.is_symlink() or path.resolve()!=path:
                raise ValueError('N03_EXACT_SCRATCH_REQUIRED')
            subprocess.run(['git','check-ignore','-q',str(path.relative_to(ROOT))],cwd=ROOT,check=True)
        pids,busy=host_owners(targets)
        if busy: raise ValueError('N03_HOST_OWNERS_BUSY')
        retained=[p for root in PHASE.glob('night-n03-*') for p in root.rglob('*') if p.is_file()]
        protected={str(p.relative_to(ROOT)):digest(p) for p in retained}
        entry=PHASE/'night-n03-03/archive-entry.json'
        for name,expected in json.loads(entry.read_bytes())['pins'].items():
            if digest(ROOT/name)!=expected: raise ValueError('N03_ORIGINAL_ARCHIVE_CHANGED')
            protected[name]=expected
        source={str(p.relative_to(ROOT)):digest(p) for folder in ('src','rust')
                for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ('.py','.rs','.toml','.lock')}
        protected.update(source)
        before=shutil.disk_usage(ROOT).free; removed=sum(allocated(p) for p in targets)
        for path in targets:
            if path.exists(): shutil.rmtree(path)
        if any(digest(ROOT/n)!=h for n,h in protected.items()):
            raise ValueError('N03_CLEANUP_PROTECTED_HASH_CHANGED')
        after=shutil.disk_usage(ROOT).free
        result=dict(status='PASS_CLEANUP_NOT_VISUAL_CERTIFICATION',host_pids_checked=pids,busy=busy,
            protected_files=len(protected),removed_paths=[str(p.relative_to(ROOT)) for p in targets],
            removed_allocated_bytes=removed,observed_free_delta_bytes=after-before,
            retained_bytes=sum(allocated(p) for p in PHASE.glob('night-n03-*')),
            scratch_bytes=sum(allocated(p) for p in targets),seconds=time.monotonic()-started,
            visual='SEE_PRESERVED_NATIVE_AND_VISUAL_RECEIPTS',joint_replay='HOLD_COORDINATOR_AND_NUMERAIRE')
        save(destination,result)
    return result


if __name__=='__main__': print(json.dumps(cleanup(),sort_keys=True))
