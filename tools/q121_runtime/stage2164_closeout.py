"""Host-verified exact scratch cleanup and cold pure-receipt reconciliation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from . import stage2164_guard as gate
from . import qualify as q
from .cleanup import host_owners
from .owner import runtime_owner

READBACK_PASS='PASS_STAGE2_PURE_LOCAL_NOT_FINANCIAL'


def protected():
    pins=gate.source_pins()
    pins.update({str(p.relative_to(gate.ROOT)):q.digest(gate.shared.safe_path(p))
        for p in gate.PARENT.rglob('*') if p.is_file() and not p.is_relative_to(gate.PARENT/'scratch')})
    return pins


def next_output(prefix):
    paths=sorted(gate.LANE.glob(prefix+'-*'))
    for path in paths:
        gate.shared.read_json(path/'receipt.json')
    number=1 if not paths else max(int(path.name.rsplit('-',1)[1]) for path in paths)+1
    return gate.LANE/f'{prefix}-{number:02}'


def current():
    records=gate.history()
    for role in gate.ROLES:
        rows=[row for row in records if row[1]['role']==role]
        if not rows:raise ValueError('missing latest '+role)
        out,entry,receipt=rows[-1]
        if (receipt['status']!='PASS' or gate.shared.read_json(out/'source-pins.json')!=gate.source_pins()
            or gate.shared.read_json(out/'custody.json')!=gate.custody()
            or receipt['source_pins_sha256']!=q.digest(out/'source-pins.json')
            or receipt['custody_sha256']!=q.digest(out/'custody.json')
            or receipt['log_sha256']!=q.digest(out/'command.log')
            or gate.verify_output(role,out)!=receipt['outputs']):
            raise ValueError('current same-source pure receipts required')
    return records


def cleanup():
    started=time.monotonic();current();grant=gate.validate_grant(gate.shared.read_json(gate.ADMISSION))
    prior=gate.used_seconds();out=next_output('cleanup');out.mkdir(exist_ok=False)
    pins=protected();q.save(out/'protected-pins.json',pins)
    target=gate.shared.safe_path(gate.SCRATCH)
    subprocess.run(['git','check-ignore','-q',str(target.relative_to(gate.ROOT))],cwd=gate.ROOT,check=True)
    checked,busy=host_owners((target,))
    if busy:raise ValueError('active scratch owners: '+str(busy))
    before=gate.resources(grant)
    if target.exists():shutil.rmtree(target)
    mismatches=[name for name,sha in pins.items() if q.digest(gate.shared.safe_path(gate.ROOT/name))!=sha]
    after=gate.resources(grant);gate.custody()
    seconds=time.monotonic()-started
    result=dict(status='PASS_EXACT_HOST_CLEANUP' if not mismatches and not target.exists()
        and prior+seconds<=grant['maximum_total_seconds'] else 'FAIL_RETAINED',seconds=seconds,
        aggregate_seconds=prior+seconds,host_pids_checked=checked,busy_pids=busy,protected_files=len(pins),
        mismatches=mismatches,before=before,after=after,free_byte_delta=after['free_bytes']-before['free_bytes'],
        removed_root=str(target.relative_to(gate.ROOT)),native_restorations=0,new_native_sessions=0,
        source_pins_sha256=q.digest(gate.LANE/'commands'/records_latest_preflight()/'source-pins.json'),
        scope='PURE_OPERATIONAL_ONLY_NOT_FINANCIAL')
    q.save(out/'receipt.json',result)
    return result


def readback():
    started=time.monotonic();records=current();prior=gate.used_seconds()
    grant=gate.validate_grant(gate.shared.read_json(gate.ADMISSION))
    cleanup_path=sorted(gate.LANE.glob('cleanup-*/receipt.json'))[-1]
    cleanup=gate.shared.read_json(cleanup_path)
    if cleanup['status']!='PASS_EXACT_HOST_CLEANUP' or gate.SCRATCH.exists():raise ValueError('cleanup not complete')
    from .campaign164_store import BlobStore, read_bundle
    preflight=next(out for out,entry,receipt in reversed(records) if entry['role']=='preflight')
    if cleanup.get('source_pins_sha256')!=q.digest(preflight/'source-pins.json'):
        raise ValueError('cleanup must certify the current source, not an earlier round')
    evidence=gate.shared.read_json(preflight/'gate.json');store=BlobStore(preflight/'requests',max_store_bytes=2*1024**2)
    for row in evidence['requests']:
        raw=store.get(row['request_ref'])
        import hashlib
        if hashlib.sha256(raw).hexdigest()!=row['request_sha256']:raise ValueError('request readback hash mismatch')
        store.get(row['spec_ref']);store.get(row['policy_ref'])
    for name,sha in evidence['source_pins'].items():
        if q.digest(gate.shared.safe_path(gate.ROOT/name))!=sha:raise ValueError('retained source witness changed')
    for row in evidence['hand_packets']['packet_refs']:
        path=gate.shared.safe_path(Path(row['packet_dir']))
        if not path.is_relative_to(preflight/'hand-packets'):raise ValueError('unregistered hand packet')
        if q.digest(path/'packet-manifest.json')!=row['manifest_sha256']:raise ValueError('hand manifest changed')
        manifest,payloads=read_bundle(path)
        if manifest['blobs']!=row['blobs']:raise ValueError('hand blob roster changed')
    checked,busy=host_owners((gate.SCRATCH,))
    if busy:raise ValueError('scratch still in use')
    out=next_output('readback');out.mkdir(exist_ok=False)
    pins=protected();q.save(out/'protected-pins.json',pins)
    resources=gate.resources(grant);seconds=time.monotonic()-started
    result=dict(status=READBACK_PASS if prior+seconds<=grant['maximum_total_seconds'] else 'FAIL_RETAINED',
        seconds=seconds,aggregate_seconds=prior+seconds,requests=len(evidence['requests']),
        protected_files=len(pins),host_pids_checked=checked,busy_pids=busy,resources=resources,
        source_pins_sha256=q.digest(preflight/'source-pins.json'),
        receipt_pins={str((p/'receipt.json').relative_to(gate.ROOT)):q.digest(p/'receipt.json') for p,e,r in records},
        new_native_sessions=0,native_restorations=0,builds=0,network_requests=0,phase='Q121-16.4_OPEN',
        next_gate='SEPARATE_NATIVE_PILOT_PREPARATION_AND_EXECUTION_APPROVAL')
    q.save(out/'receipt.json',result)
    return result


def records_latest_preflight():
    return next(out.name for out,entry,receipt in reversed(gate.history()) if entry['role']=='preflight')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--action',choices=('cleanup','readback'),required=True)
    args=parser.parse_args()
    with runtime_owner(gate.ROOT/'.maturin/q121-runtime-owner.lock',phase='q121-16-4-stage2-pure-closeout',command=sys.argv):
        result=cleanup() if args.action=='cleanup' else readback()
    print(json.dumps(result,sort_keys=True));return 0 if result['status'].startswith('PASS_') else 1


if __name__=='__main__':raise SystemExit(main())
