"""Host-owner cleanup of exactly two successor scratch roots, evidence preserved."""
import json
import os
import shutil
import subprocess
import time

from . import shared164_guard as owner
from .cleanup import host_owners
from .owner import runtime_owner


def main(*,runtime=owner):
    owner=runtime
    started=time.monotonic();owner.configure()
    grant=owner.validate_grant(owner.shared.read_json(owner.ADMISSION));roots=(owner.SCRATCH,owner.TARGET)
    with runtime_owner(owner.ROOT/'.maturin/q121-runtime-owner.lock',phase='q121-16-4-shared-successor-cleanup',command=[__file__]):
        prior=owner.inherited_seconds(grant)+sum(r['wall_seconds'] for _,_,r in owner.history())
        for path in roots:
            owner.shared.safe_path(path)
            subprocess.run(['git','check-ignore','-q',str(path.relative_to(owner.ROOT))],cwd=owner.ROOT,check=True)
        checked,busy=host_owners(roots)
        if busy:raise ValueError('successor roots still owned: '+str(busy))
        owner.candidate(grant,owner.source_pins(),staged=owner.TARGET.exists())
        output=owner.LANE/('cleanup-%02d'%(len(list(owner.LANE.glob('cleanup-*/receipt.json')))+1))
        output.mkdir(exist_ok=False)
        names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=owner.ROOT).decode().split('\0')
        paths={owner.ROOT/n for n in names if n and (owner.ROOT/n).is_file()}
        for phase in (owner.PARENT,owner.ROOT/'.maturin/q121-16-3/attempt-001'):
            paths.update(p for p in phase.rglob('*') if p.is_file() and not p.is_relative_to(phase/'scratch'))
        pins={str(p.relative_to(owner.ROOT)):owner.q.digest(owner.shared.safe_path(p)) for p in sorted(paths)}
        owner.q.save(output/'protected-pins.json',pins)
        before=os.statvfs(owner.ROOT);removed=[]
        for path in roots:
            if path.exists():shutil.rmtree(path);removed.append(str(path.relative_to(owner.ROOT)))
        mismatches=[n for n,sha in pins.items() if owner.q.digest(owner.ROOT/n)!=sha]
        if owner.financial_custody()!=owner.shared.read_json(owner.LANE/'financial-custody.json'):
            raise ValueError('historical custody changed during cleanup')
        owner.candidate(grant,owner.source_pins(),staged=False)
        after=os.statvfs(owner.ROOT);elapsed=time.monotonic()-started
        resources=owner.shared.resources(grant)
        passed=not mismatches and prior+elapsed<=grant['maximum_total_seconds']
        receipt=dict(status='PASS' if passed else 'FAIL_RETAINED',seconds=elapsed,
            aggregate_wall_seconds=prior+elapsed,host_pid1='systemd',host_pids_checked=checked,busy_owners=busy,
            protected_files=len(pins),protected_mismatches=mismatches,
            protected_pins_sha256=owner.q.digest(output/'protected-pins.json'),removed_paths=removed,
            roots_absent=all(not p.exists() for p in roots),before_available_bytes=before.f_bavail*before.f_frsize,
            after_available_bytes=after.f_bavail*after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail-before.f_bavail)*after.f_frsize,
            terminal_resources=resources,new_native_sessions=0,old_intents=owner.ORIGINAL_SESSIONS,
            successor_intents=len(owner.intents()),
            environments_removed=0,services_stopped=0,publication='NOT_AUTHORIZED')
        owner.q.save(output/'receipt.json',receipt);print(json.dumps(receipt,sort_keys=True))
        return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
