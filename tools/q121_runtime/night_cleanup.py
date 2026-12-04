"""Host-verified inventory cleanup, preserving all scientific/failed outputs."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time

from .cleanup import host_owners
from .night165_native import allocated
from .night_stage import ROOT,save
from .owner import runtime_owner
from .qualify import digest


def cleanup(stage,round_name):
    if stage not in (4,5) or round_name not in ('failed-01','failed-02','final'):
        raise ValueError('REGISTERED_NIGHT_CLEANUP_ONLY')
    if round_name.startswith('failed-') and stage!=5:
        raise ValueError('ONLY_N05_FAILED_PREPARATION_REGISTERED')
    phase=ROOT/f'.maturin/q121-16-{stage+3}/attempt-001'
    destination=phase/f'night-n0{stage}-cleanup-{round_name}.json'
    if destination.exists(): raise ValueError('CLEANUP_RECEIPT_EXISTS_NO_RETRY')
    if round_name.startswith('failed-'):
        targets=[phase/('scratch/night-n05-'+round_name.removeprefix('failed-'))]
    else:
        targets=list((phase/'scratch').glob(f'night-n0{stage}-*'))
        if stage==5:
            targets += [Path('/tmp/quantbt-q121-night-n05')]
            targets += [p for p in phase.glob('night-n05-*/consumer-*/environment') if p.is_dir()]
    started=time.monotonic()
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase=f'night-n0{stage}-cleanup',command=[__file__]):
        for path in targets:
            if path.is_symlink() or path.resolve()!=path: raise ValueError('EXACT_SCRATCH_REQUIRED')
            if path.is_relative_to(ROOT):
                subprocess.run(['git','check-ignore','-q',str(path.relative_to(ROOT))],cwd=ROOT,check=True)
        pids,busy=host_owners(targets)
        if busy: raise ValueError('HOST_SCRATCH_OWNERS_ACTIVE')
        protected={str(p):digest(p) for folder in ('src','rust') for p in (ROOT/folder).rglob('*')
            if p.is_file() and '__pycache__' not in p.parts}
        for lane in phase.glob(f'night-n0{stage}-*'):
            for path in lane.rglob('*'):
                if path.is_file() and not any(path.is_relative_to(t) for t in targets):
                    protected[str(path)]=digest(path)
        wheel=ROOT/'.maturin/q121-16-5/attempt-001/native-wheel-fx-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl'
        protected[str(wheel)]=digest(wheel)
        before=shutil.disk_usage(ROOT).free; removed=sum(allocated(p) for p in targets)
        for path in targets:
            if path.exists(): shutil.rmtree(path)
        if any(digest(Path(p))!=expected for p,expected in protected.items()):
            raise ValueError('CLEANUP_PROTECTED_HASH_CHANGED')
        after=shutil.disk_usage(ROOT).free
        result=dict(status='PASS_CLEANUP_NOT_QUALIFICATION',stage=stage,round=round_name,
            host_pids_checked=pids,busy=busy,protected_files=len(protected),
            removed_paths=[str(p) for p in targets],removed_allocated_bytes=removed,
            observed_free_delta_bytes=after-before,scratch_remaining_bytes=sum(allocated(p) for p in targets),
            retained_bytes=sum(allocated(p) for p in phase.glob(f'night-n0{stage}-*')),
            seconds=time.monotonic()-started,preserved='source/data/artifacts/all_PASS_FAIL_logs_packets_receipts')
        save(destination,result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--stage',type=int,choices=(4,5),required=True)
    p.add_argument('--round',choices=('failed-01','failed-02','final'),required=True); a=p.parse_args()
    print(json.dumps(cleanup(a.stage,a.round),sort_keys=True))
