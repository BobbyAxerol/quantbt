"""Bounded cold orphan recovery; no account replay or favorable-data selection."""
import hashlib
from pathlib import Path
import re
import subprocess
import zlib

from .campaign164_store import BlobStore, json_bytes, json_object, read_file, require

MAX_RAW=48*1024**2
TOTAL_RAW=256*1024**2


def decode_orphan(encoded, expected_sha, remaining):
    require(type(encoded) is bytes and 18<=len(encoded)<=2*1024**2
            and hashlib.sha256(encoded).hexdigest()==expected_sha,'RECOVERY_ENCODED_IDENTITY')
    size=int.from_bytes(encoded[-4:],'little')
    require(0<size<=min(MAX_RAW,remaining),'RECOVERY_EXPANSION_RESERVATION')
    decoder=zlib.decompressobj(16+zlib.MAX_WBITS)
    try: raw=decoder.decompress(encoded,size+1)
    except zlib.error as e: raise ValueError('RECOVERY_GZIP_CRC') from e
    require(len(raw)==size and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
            'RECOVERY_SINGLE_MEMBER_EXACT_SIZE')
    ref=dict(encoding='gzip',encoded_bytes=len(encoded),encoded_sha256=expected_sha,
             raw_bytes=size,raw_sha256=hashlib.sha256(raw).hexdigest())
    return raw,ref


def seal_successor(c):
    base=c.load(c.INITIAL/'entry.json')
    require(c.load(c.INITIAL/'commands/prepare/receipt.json')['status']=='FAIL_RETAINED'
            and c.load(c.INITIAL/'cleanup.json')['status']=='PASS','RECOVERY_RETAINED_PREDECESSOR')
    changed={'tools/q121_runtime/actual165_execute.py'}
    for n,h in base['pins'].items():
        raw=subprocess.check_output(['git','show','a2c183b:'+n],cwd=c.ROOT) if n in changed else (c.ROOT/n).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==h,'RECOVERY_PREDECESSOR_SOURCE')
    names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z','--',
        'src/quantbt','rust','tools/q121_runtime','tests/liquidity_q121165',
        'tools/check_module_architecture.py','contracts/module_ownership.json'],cwd=c.ROOT).decode().split('\0')
    names += [c.REG,*base['pins']]
    full={n:c.sha(c.ROOT/n) for n in sorted(set(names)) if n and (c.ROOT/n).is_file()}
    delta={n:h for n,h in full.items() if base['pins'].get(n)!=h}
    evidence={str(p.relative_to(c.ROOT)):c.sha(p) for p in c.INITIAL.rglob('*') if p.is_file()}
    subprocess.run(['git','check-ignore','-q',str(c.SCRATCH.relative_to(c.ROOT))],cwd=c.ROOT,check=True)
    c.save(c.LANE/'entry.json',dict(schema='quantbt.q121165.actual_native_recovery_entry.v1',baseline='a2c183b',
        base_entry=str((c.INITIAL/'entry.json').relative_to(c.ROOT)),base_entry_sha256=c.sha(c.INITIAL/'entry.json'),
        pins=delta,evidence_pins=evidence,historical_stats=c.historical(),resources=c.resources(),
        source_carried_upper_seconds=418.36862573992653,execution_carried_upper_seconds=158.61909658811055,
        total_seconds=2400,actual_calls_max=8,old_fx_attempts=45,
        prior_expanded_debit=1836089965,missing_source_reservation_bytes=8*1024**2,
        input_recovery_expansion_cap=TOTAL_RAW,no_retry=True))
    return dict(status='SEALED_RECOVERY_NATIVE_CONDITIONAL',source_pins=len(full),delta_pins=len(delta),resources=c.resources())


def _declaration(c,descriptor):
    from quantbt.contracts._shared import canonical_json
    from .limited165.actual_admission import (bounded_plan,control_plan,inventory,
        restore_descriptor,source_admission)
    from .limited165.actual_counts import derive
    from .limited165.request import typed
    d=restore_descriptor(descriptor); control=d['case_id'].startswith('K')
    auth=None if control else source_admission(d['case_id'])
    request=typed(d,control=control,authorization=auth)
    plan=control_plan(d) if control else bounded_plan(derive(inventory(d['case_id'])[0]))
    raw=canonical_json(request).encode()
    require(plan.preflight()['status']=='DECLARED_WIRE_DOMAIN_FITS','RECOVERY_FINITE_OUTPUT_BOUND')
    row=dict(case_id=d['case_id'],request_sha256=hashlib.sha256(raw).hexdigest(),
        descriptor_sha256=hashlib.sha256(json_bytes(d)).hexdigest(),capture_plan_sha256=plan.identity,wire=plan.preflight())
    return row,raw


def join_rows(declarations,refs,*,blob_store):
    result=[]
    for row in declarations:
        d,r=refs.get(row['descriptor_sha256']),refs.get(row['request_sha256'])
        if d is not None and r is not None:
            require(d['raw_sha256']==row['descriptor_sha256'] and r['raw_sha256']==row['request_sha256'],
                    'RECOVERY_REFERENCE_ROLE_HASH')
            result.append(dict(row,refs=dict(descriptor=d,request=r),blob_store=blob_store))
    require(len({r['case_id'] for r in result})==len(result),'RECOVERY_DUPLICATE_CASE')
    return result


def recover_inputs(c):
    from .limited165.actual_admission import CASES,inventory,digest
    from .limited165.request import controls
    tasks=c.load(c.ROOT/'docs/upgrades/q121-16-5/limited_pilot_task_manifest.json')
    expected={digest(d):d['case_id'] for d in controls(tasks)}
    expected.update({inventory(cid)[0]['lowered_descriptor_sha256']:cid for cid in CASES})
    root=c.INITIAL/'inputs/blobs'
    files=sorted(root.glob('*.blob'))
    require(0<len(files)<=16 and all(re.fullmatch('[0-9a-f]{64}\\.blob',p.name) for p in files),
            'RECOVERY_ORPHAN_INVENTORY')
    c.save(c.LANE/'inputs/recovery-reservation.json',dict(expanded_bytes=TOTAL_RAW,blob_count=len(files),
        per_blob_raw_bytes=MAX_RAW,source_checkpoint_reads=0,no_retry=True))
    charged=0; refs={}; declarations=[]; published={}
    for index,path in enumerate(files):
        ident=[path.stat().st_size,path.stat().st_mtime_ns,path.stat().st_ino,path.stat().st_dev]
        c.save(c.LANE/f'inputs/recovery-open-{index:02d}.json',dict(path=str(path.relative_to(c.ROOT)),stat=ident,
                encoded_sha256=path.stem,expanded_reservation_remaining=TOTAL_RAW-charged))
        encoded=read_file(root,path.name,2*1024**2)
        raw,ref=decode_orphan(encoded,path.stem,TOTAL_RAW-charged); charged+=len(raw)
        require([path.stat().st_size,path.stat().st_mtime_ns,path.stat().st_ino,path.stat().st_dev]==ident,
                'RECOVERY_ORPHAN_STAT_CHANGED')
        require(ref['raw_sha256'] not in refs,'RECOVERY_DUPLICATE_RAW_ROLE')
        refs[ref['raw_sha256']]=ref
        if ref['raw_sha256'] in expected:
            descriptor=json_object(raw); del raw
            require(descriptor['case_id']==expected[ref['raw_sha256']],'RECOVERY_DESCRIPTOR_ID')
            row,canonical=_declaration(c,descriptor); del descriptor,canonical
            declarations.append(row)
            c.save(c.LANE/('inputs/declarations/'+row['case_id']+'.json'),row)
        else: del raw
        for row in join_rows(declarations,refs,blob_store=str(root.relative_to(c.ROOT))):
            if row['case_id'] not in published:
                c.save(c.LANE/('inputs/cases/'+row['case_id']+'.json'),row)
                published[row['case_id']]=row
        c.save(c.LANE/f'inputs/recovery-complete-{index:02d}.json',dict(ref=ref,expanded_debit=charged,
                completed_cases=sorted(published)))
        c.resources()
    c.save(c.LANE/'inputs/recovery-summary.json',dict(status='PASS_COLD_INPUT_RECOVERY',cases=sorted(published),
            expanded_output_blob_bytes=charged,blob_opens=len(files),native_calls=0,source_checkpoint_reads=0))
    return published


def missing_inputs(c,published):
    from .limited165.adapter import lower
    from .limited165.checkpoint_inventory import CheckpointPlan
    from .limited165.checkpoint_reader import decode_checkpoint,decode_bootstrap
    from .limited165.fx_lowering import SOURCE_INVALIDATION_V1
    from .checkpoint165_metadata import _stat
    missing=[cid for cid in c.CASES if cid not in published]
    require(all(cid.startswith('W1-') for cid in missing),'RECOVERY_UNEXPECTED_MISSING_WINDOW')
    if not missing: return dict(checkpoint_opens=0,bootstrap_opens=0,source_expanded_charge=0)
    e=c.load(c.LANE/'entry.json'); old=c.load(c.READ/'entry.json')
    window=next(w for w in old['inventory']['admission']['windows'] if w['identity']['window']['window_id']=='W1')
    plan=CheckpointPlan(json_bytes(window['identity']).decode(),json_bytes(window['checkpoint_ref']).decode(),window['source_event_sha256'])
    record=plan.record(); values=[]
    c.save(c.LANE/'inputs/missing-source-reservation.json',dict(prior_debit=e['prior_expanded_debit'],
        reservation_bytes=8*1024**2,upper_debit=e['prior_expanded_debit']+8*1024**2,
        window_id='W1',cases=missing,no_retry=True))
    for i,(name,h) in enumerate(((record['checkpoint_path'],record['checkpoint_ref']['encoded_sha256']),
                                (record['bootstrap_ref']['path'],record['bootstrap_ref']['sha256']))):
        expected=old['inventory']['payload_stat_identities'][name]
        c.save(c.LANE/f'inputs/missing-open-{i}.json',dict(path=name,stat=expected,sha256=h))
        require(_stat(c.ROOT,name,expected[0])==expected,'RECOVERY_MISSING_SOURCE_STAT')
        p=c.ROOT/name; raw=read_file(p.parent,p.name,expected[0])
        require(hashlib.sha256(raw).hexdigest()==h and _stat(c.ROOT,name,expected[0])==expected,
                'RECOVERY_MISSING_SOURCE_HASH')
        values.append(raw)
    decoded=decode_checkpoint(values[0],plan); bootstrap=decode_bootstrap(values[1],plan)
    tasks=c.load(c.ROOT/'docs/upgrades/q121-16-5/limited_pilot_task_manifest.json')
    store=BlobStore(c.LANE/'inputs/blobs',max_store_bytes=12*1024**2)
    for case in (case for case in tasks['source_model_cases'] if case['case_id'] in missing):
        descriptor=lower(record['identity']['window'],decoded.rows,case,bootstrap=bootstrap.levels,fx_lowering=SOURCE_INVALIDATION_V1)
        row,raw=_declaration(c,descriptor)
        refs=store.put_many(dict(descriptor=(json_bytes(descriptor),'gzip'),request=(raw,'gzip')))
        require(store.get(refs['descriptor'])==json_bytes(descriptor) and store.get(refs['request'])==raw,
                'RECOVERY_NEW_INPUT_ROUNDTRIP')
        row.update(refs=refs,blob_store=str(store.root.relative_to(c.ROOT)))
        c.save(c.LANE/('inputs/cases/'+row['case_id']+'.json'),row); published[row['case_id']]=row
        c.resources()
    return dict(checkpoint_opens=1,bootstrap_opens=1,source_expanded_charge=record['checkpoint_ref']['raw_bytes'],
                cumulative_source_expanded_debit=e['prior_expanded_debit']+record['checkpoint_ref']['raw_bytes'])


def prepare_recovery(c):
    rows=recover_inputs(c)
    source=missing_inputs(c,rows)
    require(set(rows)==set(c.CASES),'RECOVERY_EXACT_EIGHT_CASES')
    value=dict(status='PASS',cases=[rows[cid] for cid in c.CASES],source_read=source,native_calls=0)
    c.save(c.LANE/'inputs/manifest.json',value)
    return value
