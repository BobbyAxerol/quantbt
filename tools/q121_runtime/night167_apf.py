"""Pinned isolated APF costs; no account execution or optimizer."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import runpy
import statistics
import sys
import time
from types import ModuleType

ROOT=Path(__file__).resolve().parents[2]


def load_protocol(entry):
    path=ROOT/'tools/q121_runtime/night167_worker.py'
    pins=json.loads(entry.read_bytes())['pins']
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pins[str(path)]:
        raise ValueError('N04_APF_PROTOCOL_PIN')
    module=ModuleType('night167_pinned_protocol'); module.__file__=str(path)
    exec(compile(raw,str(path),'exec'),vars(module)); return module


def run(arm,rows,entry,out):
    if arm not in ('B1','B2') or rows not in (384,2048):
        raise ValueError('N04_APF_REGISTERED_CELL_ONLY')
    protocol=load_protocol(entry)
    session=protocol.load_entry(str(entry),arm,'generic_callback')
    evidence,_,identity=protocol.isolate(session)
    example=ROOT/'docs/upgrades/q121-14/public_example.py'
    if protocol.sha256(example)!=session['pins'][str(example)]: raise ValueError('N04_APF_EXAMPLE_PIN')
    from quantbt.diagnostics.apf import InMemoryEvidenceSource,QuantBTDiagnostics
    service,options,full,_,_=runpy.run_path(str(example))['request'](rows=rows)
    out.mkdir(parents=True)
    timings={}; hashes={}
    with (out/'samples.jsonl').open('x') as journal:
        def measure(label,call):
            elapsed=[]; ids=[]; result=None
            for index in range(5):
                started=time.perf_counter_ns(); result=call(); delta=time.perf_counter_ns()-started
                text=result if isinstance(result,str) else result.to_json()
                fingerprint=hashlib.sha256(text.encode()).hexdigest()
                row=dict(section=label,index=index,wall_ns=delta,sha256=fingerprint)
                journal.write(json.dumps(row,sort_keys=True)+'\n'); journal.flush()
                import os
                os.fsync(journal.fileno())
                elapsed.append(delta); ids.append(fingerprint)
            if len(set(ids))!=1: raise AssertionError('N04_APF_REPEATS_IDENTITY_CHANGED')
            timings[label]=dict(raw_ns=elapsed,p50_ns=statistics.median(elapsed),
                descriptive_max_ns=max(elapsed),repeats=5)
            hashes[label]=ids[0]; return result
        fresh=measure('fresh',lambda:QuantBTDiagnostics(InMemoryEvidenceSource(full)).apf(**options))
        prepared=service.apf(**options)
        cached=measure('prepared',lambda:service.apf(**options))
        measure('json_readback',cached.to_json)
    if fresh.to_json()!=prepared.to_json() or fresh.to_json()!=cached.to_json():
        raise AssertionError('N04_APF_FRESH_PREPARED_DIFFERS')
    if service.work['financial_replays']: raise AssertionError('N04_APF_ACCOUNT_FORBIDDEN')
    (out/'canonical-result.json').write_text(cached.to_json())
    result=dict(status='MEASURED_DESCRIPTIVE_NOT_20_PAIR_GATE',arm=arm,rows=rows,
        identity=identity,timings=timings,hashes=hashes,result_id=cached.identity,
        work=dict(service.work),cache_bytes=service.retained_cache_bytes,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        financial_calls=0,B0='NOT_COMPARABLE_CAPABILITY_ABSENT')
    service.clear()
    if service.retained_cache_bytes: raise AssertionError('N04_APF_CACHE_RELEASE')
    protocol.verify_entry(session); protocol.assert_selected(session,evidence)
    with (out/'result.json').open('x') as stream: json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False)
    print(json.dumps(dict(status=result['status'],arm=arm,rows=rows,result_id=cached.identity)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--arm',choices=('B1','B2'),required=True)
    p.add_argument('--rows',type=int,choices=(384,2048),required=True)
    p.add_argument('--entry',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); run(a.arm,a.rows,a.entry,a.out)
