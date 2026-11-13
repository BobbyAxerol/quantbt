"""N04 measured encoder ablation and admission, never a scientific reducer."""
import json
from pathlib import Path
from statistics import median
import time
from time import perf_counter

from .night167 import ROOT,LANE,BASE_LANE,STAGE,files,save
from .qualify import digest


def hash_benchmark():
    from .wfo163_study import make_endpoint,window
    from .wfo163_pilot import CONTROLS,LANE as DATA
    from .wfo163_public_market import prepare
    from .wfo163_risk_probe import original_calendar
    from quantbt.metrics._financial_wfo_identity import request_identity
    frame,facts,_=prepare(DATA/'market-pack',DATA/'market-facts-review-v3.json',
        DATA/'market-pack/boundary-20240501-host',start=1577836800000,stop=1714521600000)
    endpoint=make_endpoint('carry','mode4',facts,preserve_undefined_oos=True)
    fold=original_calendar(frame.index)[0]
    request=window('carry',endpoint,frame,CONTROLS['carry'][0],fold.train_index).prepare('score').request
    entry=json.loads((BASE_LANE/'arms.json').read_bytes())
    original=Path(entry['arms']['B1']['core_root'])/'quantbt/metrics/_financial_wfo_identity.py'
    if digest(original)!=entry['arms']['B1']['files'][str(original)]:
        raise ValueError('N04_B1_ENCODER_PIN_CHANGED')
    namespace={'__name__':'quantbt.metrics._night_b1_identity','__package__':'quantbt.metrics'}
    exec(compile(original.read_bytes(),str(original),'exec'),namespace)
    encoders={'B1':namespace['request_identity'],'B2':request_identity}
    expected=encoders['B1'](request)
    if encoders['B2'](request)!=expected: raise AssertionError('N04_HASH_WARMUP_PARITY')
    rows=[]
    for pair in range(5):
        for arm in (('B1','B2') if pair%2==0 else ('B2','B1')):
            started=perf_counter(); actual=encoders[arm](request); elapsed=perf_counter()-started
            row=dict(pair=pair,arm=arm,seconds=elapsed,identity=actual)
            rows.append(row)
            if actual!=expected: raise AssertionError('N04_HASH_MEASURED_PARITY')
    result=dict(status='PASS_EXACT_STREAM_KERNEL_ONLY',rows=rows,warmups_per_arm=1,
        measured_per_arm=5,financial_calls=0,request_identity=expected,
        median_seconds={arm:median(r['seconds'] for r in rows if r['arm']==arm) for arm in encoders},
        claim='DESCRIPTIVE_NOT_PUBLIC_WORKLOAD_GATE')
    save(LANE/'hash-benchmark.json',result); return result


def compare_control(result):
    from .wfo163_study_archive import StudyEvidenceArchive
    from .wfo163_study_reporting import NATIVE_ECONOMICS,SCORE_ECONOMICS,values
    from .wfo163_observation_compare import snapshot
    root=BASE_LANE/'controls/carry-is-0'
    archive=StudyEvidenceArchive.from_manifest(root/'evidence',manifest_path=root/'archive.json',
        manifest_sha256=digest(root/'archive.json'),maximum_bytes=16*1024**2)
    table=archive.read('actual-control')
    previous=table.to_records()[0]['payload']
    for group,names,current in (('native',NATIVE_ECONOMICS,result.native),
                                ('score',SCORE_ECONOMICS,result.score)):
        for name in names:
            if snapshot(previous[group][name])!=snapshot(values(getattr(current,name))):
                raise AssertionError('N04_OPT1_ECONOMIC_PARITY_'+group+'_'+name)
    if snapshot(previous['native'])!=snapshot(values(result.native)):
        raise AssertionError('N04_OPT1_FULL_NATIVE_PARITY')
    old=json.loads((root/'result.json').read_bytes())
    if old['measurement_identity']!=result.score.identity:
        raise AssertionError('N04_OPT1_MEASUREMENT_IDENTITY_PARITY')
    return dict(status='PASS_BIT_EXACT',native_fields=list(NATIVE_ECONOMICS),
        score_fields=list(SCORE_ECONOMICS),full_native=True,
        measurement_identity=result.score.identity,baseline_manifest_sha256=digest(root/'archive.json'))


def refresh_arms():
    entry=json.loads((BASE_LANE/'arms.json').read_bytes())
    selected=entry['arms']['B2']
    selected['files']={**files(Path(selected['core_root'])),**files(Path(selected['native_root']))}
    entry['pins']={str(ROOT/n):h for n,h in STAGE.pins().items()}
    entry['source_role']='B1_ENTRY_SNAPSHOT_B2_POST_PARITY_CANDIDATE'
    save(LANE/'arms-final.json',entry)
    return dict(status='PASS_NEW_ENTRY_OLD_PRESERVED',path=str(LANE/'arms-final.json'))


def forecast():
    rows=[json.loads(p.read_bytes()) for base in (BASE_LANE,LANE)
          for p in (base/'controls').glob('*/result.json')]
    results={}
    for recipe in ('ta','carry'):
        usable=[r for r in rows if r['cell'].startswith(recipe+'-') and not r['profiled']]
        largest_is=max(r['compile_seconds']+r['execute_and_reduce_seconds']
            for r in usable if '-is-' in r['cell'])
        largest_forward=max(r['compile_seconds']+r['execute_and_reduce_seconds']
            for r in usable if '-forward-' in r['cell'])
        # Keep the measured pre-optimization late control as a conservative
        # bound; one optimized early control cannot certify all future shapes.
        proposal=3584*largest_is
        observers=28*(20*largest_forward+8*largest_is)
        final_accounts=5*28*largest_forward
        allowance=600
        estimate=1.5*(proposal+observers+final_accounts)+allowance
        results[recipe]=dict(proposals=3584,maximum_measured_is_seconds=largest_is,
            maximum_measured_forward_seconds=largest_forward,
            proposal_seconds=proposal,observer_seconds=observers,
            five_continuous_account_seconds=final_accounts,
            model_archive_report_allowance_seconds=allowance,headroom=1.5,
            forecast_seconds=estimate,role='ADMISSION_MODEL_NOT_WORST_CASE_OR_ETA')
    remaining=STAGE.deadline-time.time()
    reserve=3600 # serial matched17/APF work and cleanup, not additional search.
    allowed=[]
    for recipe in ('ta','carry'):
        estimate=results[recipe]['forecast_seconds']
        admitted=estimate+reserve+30<=remaining
        results[recipe]['disposition']='ADMITTED' if admitted else 'HOLD_FORECAST_EXCEEDS_REMAINING_N04'
        if admitted: allowed.append(recipe); remaining-=estimate
    STAGE.resources(forecast=192*1024**2)
    result=dict(status='PASS_ADMISSION_WITH_NAMED_HOLDS',allowed_recipes=allowed,
        recipes=results,remaining_wall_at_admission_seconds=STAGE.deadline-time.time(),
        reserved_matched_benchmark_cleanup_seconds=reserve,forecast_incremental_retained_bytes=160*1024**2,
        reuse='Prior studies remain historical; no current full-study certificate for held recipe')
    save(LANE/'study-admission.json',result); return result
