"""One approved cold-only continuation, never a warm/account retry loop."""
import argparse
import json
from pathlib import Path

from . import night167_benchmark as bench
from .night167 import LANE,ROOT,STAGE
from .night167_worker import parse_json,sha256,identity_hash
from .night_stage import save

SOURCE=STAGE.phase/'night-n04-08'
CHANGED={'tools/q121_runtime/night167.py','tools/q121_runtime/night_stage.py'}
ADDED={'tools/q121_runtime/night167_continuation.py','tests/tools/test_night167_continuation.py',
       'docs/upgrades/q121-16/N04_COLD_CONTINUATION_ADMISSION.md',
       'docs/upgrades/q121-16/N04_CONTINUATION_LAUNCH_GUARD_SUCCESSOR.md'}


def require(condition,reason):
    if not condition: raise ValueError('N04_COLD_CONTINUATION_'+reason)


def load(path):
    require(not path.is_symlink() and path.resolve()==path and path.is_file(),'REGULAR_FILE_REQUIRED')
    return parse_json(path.read_bytes())


def source_proof(entry):
    old=load(SOURCE/'arms-final.json'); current=load(entry)
    require(old['arms']==current['arms'],'ARM_IDENTITY_CHANGED')
    delta={n for n in old['pins'].keys()|current['pins'].keys()
           if old['pins'].get(n)!=current['pins'].get(n)}
    require(not old['pins'].keys()-current['pins'].keys(),'REMOVED_PIN')
    require(delta<={str(ROOT/n) for n in CHANGED|ADDED},'UNAPPROVED_SOURCE_DELTA')
    for name,expected in current['pins'].items(): require(sha256(name)==expected,'CURRENT_PIN_CHANGED')
    for selected in current['arms'].values():
        for name,expected in selected['files'].items(): require(sha256(name)==expected,'ARM_BYTES_CHANGED')
    return dict(prior_entry_sha256=sha256(SOURCE/'arms-final.json'),
        current_entry_sha256=sha256(entry),allowed_pin_delta=sorted(delta))


def qualified_row(row,arm,entry_sha):
    require(row.get('status')=='MEASURED' and row.get('public_call_completed') is True,
        'ONLY_SUCCESSFUL_PUBLIC_ROWS')
    require(row.get('arm')==arm and row.get('workload')=='generic_callback'
        and row.get('entry_sha256')==entry_sha,'ROW_PROVENANCE')
    require(row.get('wall_ns',0)>0 and row.get('sample_index',0)>0,'MEASUREMENT_REQUIRED')
    return row


def inventory(entry):
    proof=source_proof(entry)
    receipt=load(SOURCE/'commands/benchmark-generic-callback/receipt.json')
    intent=load(SOURCE/'commands/benchmark-generic-callback/intent.json')
    require(receipt['status']=='FAIL_RETAINED' and receipt['exit_code']==-9
        and receipt['error']=="RuntimeError('NIGHT_STAGE_TIME_RSS_GUARD')"
        and receipt['seconds']>=intent['timeout_seconds']
        and receipt['peak_owned_rss']<2*1024**3,'TIME_ONLY_GUARD_REQUIRED')
    root=SOURCE/'benchmarks/generic_callback'; warm=[]
    retained_inputs={str(path):sha256(path) for path in root.iterdir() if path.is_file()}
    for index in range(-3,20):
        for arm in bench.ARMS:
            row=qualified_row(load(root/f'warm-{index+3:02d}-{arm}.json'),arm,proof['prior_entry_sha256'])
            require(row['repetition']==index and row['warmup']==(index<0),'WARM_ROSTER')
            warm.append(row)
    cold={}; unknown=[]; missing=[]
    for index in range(5):
        for arm in (bench.ARMS if index%2==0 else bench.ARMS[::-1]):
            path=root/f'cold-{index}-{arm}.json'; protocol=root/f'{arm}-cold-{index}.jsonl'
            if path.exists():
                row=qualified_row(load(path),arm,proof['prior_entry_sha256'])
                require(row['repetition']==index,'COLD_ROSTER')
                cold[index,arm]=row
            elif protocol.exists():
                rows=[parse_json(line) for line in protocol.read_bytes().splitlines()]
                require(not any(r.get('type')=='error' for r in rows),'FINANCIAL_ERROR_NO_RETRY')
                samples=[r for r in rows if r.get('type')=='sample']
                require(len(samples)<=1,'AMBIGUOUS_COLD_PROTOCOL')
                if samples:
                    row=qualified_row(samples[0],arm,proof['prior_entry_sha256'])
                    cold[index,arm]=dict(row,repetition=index,
                        process_to_sample_seconds=None,cold_start_clock='UNAVAILABLE_RAW_PACKET_RECOVERY')
                else: unknown.append((index,arm)); missing.append((index,arm))
            else: missing.append((index,arm))
    require(len(unknown)<=1,'ONE_REPLACEMENT_MAX')
    return dict(proof=proof,warm=warm,cold=cold,missing=missing,unknown=unknown,
        retained_inputs=retained_inputs,
        source_receipt_sha256=sha256(SOURCE/'commands/benchmark-generic-callback/receipt.json'))


def run(entry):
    state=inventory(entry)
    out=LANE/'benchmarks/generic_callback'; out.mkdir(parents=True)
    save(out/'continuation-intent.json',dict(status='SEALED_BEFORE_NEW_CALLS',
        source_lane=str(SOURCE),source_receipt_sha256=state['source_receipt_sha256'],
        retained_inputs=state['retained_inputs'],
        source_proof=state['proof'],reused_warm=len(state['warm']),reused_cold=len(state['cold']),
        missing=state['missing'],replacement=state['unknown'],replacement_cap=1,
        new_warm_calls=0,optimizer_calls=0))
    for ordinal,(index,arm) in enumerate(state['missing']):
        save(out/f'cold-{index}-{arm}-intent.json',dict(repetition=index,arm=arm,
            replacement=(index,arm) in state['unknown'],new_call_ordinal=ordinal+1,retry='FORBIDDEN'))
        session=bench.Session(arm,'generic_callback',out,entry,f'cold-{index}')
        try:
            row=dict(session.sample(),arm=arm,repetition=index,
                process_to_sample_seconds=bench.time.perf_counter()-session.started)
            save(out/f'cold-{index}-{arm}.json',row)
            state['cold'][index,arm]=row
            session.close()
        finally: session.close(graceful=False)
    require(len(state['warm'])==69 and len(state['cold'])==15,'COMPLETE_REGISTERED_ROSTER')
    require(all(sha256(path)==expected for path,expected in state['retained_inputs'].items()),
        'PRIOR_RETAINED_INPUT_CHANGED')
    result=dict(status='MEASURED_WITH_RETAINED_TIME_GUARD_AND_APPROVED_COLD_SUCCESSOR',
        workload='generic_callback',comparisons=[bench.reduction(state['warm'],a,'generic_callback')
            for a in ('B0','B1')],cold_samples=15,warm_samples=60,warmup_calls=9,
        public_call_count=84,retained_unknown_prior_attempts=len(state['unknown']),
        total_attempts_including_replacement=84+len(state['unknown']),
        new_calls=len(state['missing']),new_warm_calls=0,benchmark_optimizer_attempts=0,
        source_receipt_sha256=state['source_receipt_sha256'],
        cold=[state['cold'][key] for key in sorted(state['cold'])],
        cold_scope='DESCRIPTIVE_SPLIT_PROCESS_EPOCHS_RETAIN_FAILED_CENSORED_ATTEMPT')
    save(out/'result.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--entry',type=Path,required=True)
    args=p.parse_args(); print(json.dumps(run(args.entry),sort_keys=True))
