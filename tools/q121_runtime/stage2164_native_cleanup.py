"""Host-verified terminal cleanup of the two approved Stage2 native roots."""
import json
import os
import shutil
import subprocess
import time

from . import qualify as q
from . import stage2164_native_guard as owner
from .cleanup import host_owners
from .owner import runtime_owner


def used_seconds():
    costs=[r['wall_seconds'] for p,e,r in owner.shared.history()]
    costs.append(owner.inherited_seconds(None))
    return sum(costs)


def main():
    started=time.monotonic();owner.configure()
    grant=owner.validate_grant(owner.shared.read_json(owner.ADMISSION));roots=(owner.SCRATCH,owner.TARGET)
    for path in roots:
        owner.shared.safe_path(path)
        subprocess.run(['git','check-ignore','-q',str(path.relative_to(q.ROOT))],cwd=q.ROOT,check=True)
    with runtime_owner(q.ROOT/'.maturin/q121-runtime-owner.lock',phase='q121-16-4-stage2-native-cleanup',command=[__file__]):
        prior=used_seconds();initial=owner.shared.resources(grant)
        checked,busy=host_owners(roots)
        if busy:raise ValueError('registered roots still owned: '+str(busy))
        if owner.TARGET.exists():owner.shared.candidate(grant,owner.source_pins(),staged=True)
        number=len(list(owner.LANE.glob('cleanup-*/receipt.json')))+1
        output=owner.LANE/f'cleanup-{number:02}';output.mkdir(exist_ok=False)
        names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=q.ROOT).decode().split('\0')
        paths={q.ROOT/n for n in names if n and (q.ROOT/n).is_file()}
        for lane in (owner.PARENT,q.ROOT/'.maturin/q121-16-3/attempt-001'):
            paths.update(p for p in lane.rglob('*') if p.is_file() and not p.is_relative_to(lane/'scratch'))
        pins={str(p.relative_to(q.ROOT)):q.digest(owner.shared.safe_path(p)) for p in sorted(paths)}
        q.save(output/'protected-pins.json',pins)
        before=os.statvfs(q.ROOT);removed=[]
        for path in roots:
            if path.exists():shutil.rmtree(path);removed.append(str(path.relative_to(q.ROOT)))
        mismatches=[n for n,sha in pins.items() if q.digest(q.ROOT/n)!=sha]
        owner.financial_custody();owner.shared.candidate(grant,owner.source_pins(),staged=False)
        terminal=owner.shared.resources(grant);elapsed=time.monotonic()-started;after=os.statvfs(q.ROOT)
        passed=not mismatches and prior+elapsed<=grant['maximum_total_seconds']
        result=dict(status='PASS' if passed else 'FAIL_RETAINED',seconds=elapsed,aggregate_wall_seconds=prior+elapsed,
            host_pid1='systemd',host_pids_checked=checked,busy_owners=busy,protected_files=len(pins),protected_mismatches=mismatches,
            protected_pins_sha256=q.digest(output/'protected-pins.json'),removed_paths=removed,roots_absent=all(not p.exists() for p in roots),
            before_available_bytes=before.f_bavail*before.f_frsize,after_available_bytes=after.f_bavail*after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail-before.f_bavail)*after.f_frsize,after_free_inodes=after.f_favail,
            retained_bytes=q.retained_bytes(owner.PARENT),initial_resources=initial,terminal_resources=terminal,
            environments_removed=0,services_stopped=0,new_native_sessions=0,builds=0,network_requests=0,
            scope='OPERATIONAL_ONLY_NOT_FINANCIAL_ACCEPTANCE')
        q.save(output/'receipt.json',result);print(json.dumps(result,sort_keys=True));return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
