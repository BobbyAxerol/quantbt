"""Read approved study evidence through its typed codec; never execute policies."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np

from .night166_control import LANE, ROOT, save
from .qualify import digest
from .wfo163_study_archive import StudyEvidenceArchive
from .night166_projection import carry_rows,independent_returns,ta_rows

BASE = ROOT/'.maturin/q121-16-3/attempt-001'
SOURCES = {
    'ta': ('public-study-ta-mode4-v2', 'public-study-ta-mode4-02'),
    'carry': ('public-study-carry-mode4-v3', 'public-study-carry-mode4-03'),
}
KEYS = ('same-pool-native:audit',)
DAY = 86_400_000_000_000
START, SPLIT, END = 1640995200000000000,1672531200000000000,1704067200000000000


def inventory():
    pins, sources = {}, {}
    for name,(archive,receipt) in SOURCES.items():
        root=BASE/archive
        paths=[root/'archive.json',root/'manifest.json',BASE/receipt/'receipt.json']
        for path in paths:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024**2:
                raise ValueError('N03_ARCHIVE_METADATA_BOUNDARY')
            pins[str(path.relative_to(ROOT))]=digest(path)
        manifest=json.loads((root/'manifest.json').read_bytes())
        original=json.loads((BASE/receipt/'receipt.json').read_bytes())
        if (original['status']!='PASS' or manifest['recipe']!=name or manifest['mode']!='mode4'
                or manifest['folds']!=28 or manifest['trials']!=128 or manifest['seed']!=731):
            raise ValueError('N03_NOT_THE_REGISTERED_SOURCE')
        index=json.loads((root/'archive.json').read_bytes())
        selected={k:index['chunks'][k] for k in KEYS}
        for entry in selected.values():
            path=root/'evidence'/entry['file']
            if path.is_symlink() or path.parent.resolve()!=root/'evidence':
                raise ValueError('N03_ARCHIVE_MEMBER_PATH')
            pins[str(path.relative_to(ROOT))]=digest(path)
        sources[name]=dict(root=str(root.relative_to(ROOT)), manifest=manifest, chunks=selected,
            parameter_schedule_reference=dict(chunk='meta-selection',
                logical_digest=index['chunks']['meta-selection']['logical_digest'],
                raw_sha256=index['chunks']['meta-selection']['sha256'],
                status='DIGEST_ONLY_NOT_EXTRACTED'))
    if sum(e['raw_bytes'] for s in sources.values() for e in s['chunks'].values()) > 192*1024**2:
        raise ValueError('N03_SELECTED_RAW_TOTAL_BOUND')
    return dict(schema='quantbt.night.n03_archive_admission.v1',pins=pins,sources=sources,
        authorization='OWNER_APPROVED_EXISTING_PUBLIC_STUDY_ARCHIVES',
        rights='EXPLORATORY_REVIEWED_RETROSPECTIVE_ONLY',financial_calls=0,
        joint_replay='HOLD_COORDINATOR_AND_NUMERAIRE')


def reader(name, entry):
    if any(digest(ROOT/n)!=h for n,h in entry['pins'].items()):
        raise ValueError('N03_ARCHIVE_CUSTODY_CHANGED')
    root=ROOT/entry['sources'][name]['root']
    return StudyEvidenceArchive.from_manifest(root/'evidence',
        manifest_path=root/'archive.json',manifest_sha256=entry['pins'][str((root/'archive.json').relative_to(ROOT))],
        maximum_bytes=64*1024**2,maximum_raw_bytes=96*1024**2)


def describe(value, depth=0):
    if isinstance(value,np.ndarray):
        return dict(kind='array',shape=list(value.shape),dtype=str(value.dtype),
            first=describe(value.flat[0].item()) if value.size and value.dtype.kind in 'biuf' else None,
            last=describe(value.flat[-1].item()) if value.size and value.dtype.kind in 'biuf' else None)
    if isinstance(value,dict):
        return {str(k):describe(v,depth+1) for k,v in value.items()} if depth<3 else dict(keys=sorted(value))
    if isinstance(value,(tuple,list)):
        return dict(kind='sequence',length=len(value),first=describe(value[0],depth+1) if value and depth<3 else None)
    if isinstance(value,(float,np.floating)) and not np.isfinite(value):
        return dict(nonfinite=str(value))
    if isinstance(value,np.generic): return describe(value.item(),depth)
    if value is None or isinstance(value,(str,int,float,bool)): return value
    return dict(kind='typed_value',type=type(value).__module__+'.'+type(value).__qualname__)


def inspect():
    entry=inventory(); save(LANE/'archive-entry.json',entry)
    summaries={}
    for name in SOURCES:
        archive=reader(name,entry)
        summaries[name]={}
        for key in KEYS:
            chunk=archive.read(key)
            payload=chunk.to_records()[0]['payload']
            summaries[name][key]=describe(payload)
            del payload,chunk
    save(LANE/'inspect/schema.json',summaries)
    return dict(status='PASS',sources=list(summaries),chunks=2,financial_calls=0)


class OneBundleResolver:
    def __init__(self,bundle): self.bundle=bundle
    def manifests(self): return (self.bundle.manifest,)
    def resolve(self,key):
        if key!=self.bundle.manifest.key: raise KeyError(key)
        return self.bundle


def manifest(name,period,rows,entry,available,flow_proof):
    from .wfo163_study_reporting import values
    from quantbt.mode5.dossier.records import Record
    root=ROOT/entry['sources'][name]['root']
    receipt_path=BASE/SOURCES[name][1]/'receipt.json'
    receipt=json.loads(receipt_path.read_bytes())
    pins_path=receipt_path.parent/'source-pins.json'
    if digest(pins_path)!=receipt['source_pins_sha256']:
        raise ValueError('N03_ORIGINAL_SOURCE_PINS_DIFFER')
    pins=json.loads(pins_path.read_bytes())
    code=pins['examples/q121_public_'+name+'.py']
    return dict(schema='quantbt.run_evidence.v1',
        key=dict(source_namespace='q121163_retained',producer_id='night_n03',run_id=name+'-native-'+period,revision='1'),
        alpha=dict(family_id='q121-public-'+name,version_id='v1',lineage_id='q121-public-'+name,
            code_digest=code,parameter_binding=dict(kind='SCHEDULE',
                digest=entry['sources'][name]['parameter_schedule_reference']['logical_digest'])),
        scope=dict(scope_id=name+'-continuous-account',kind='ACCOUNT',members=[],attribution='ACCOUNT_ONLY'),
        clock=dict(start_ns=rows[0]['time_ns'],end_ns=rows[-1]['time_ns'],
            available_at_ns=available,watermark_ns=rows[-1]['time_ns'],calendar='UTC_24x7',frequency_ns=DAY),
        stage='research',execution_environment='historical_real_price_modeled_execution',
        promotion_stage='NOT_PROMOTED',evidence_role='retrospective',observation_status='reconstructed',status='COMMITTED',
        economics=dict(native_currency='USD' if name=='ta' else 'USDT',risk_numeraire='USD' if name=='ta' else 'USDT',
            capital_basis='FULL_ACCOUNT',valuation_basis='FULL_ECONOMIC_NAV',flow_contract='ATTESTED_NONE',
            flow_attestation=sha256(Record.of(values(flow_proof)).payload.encode()).hexdigest(),
            execution_profile=entry['sources'][name]['manifest']['recipe_id'],
            account_profile='legacy_intrabar_gross_cross_netting' if name=='ta' else 'native_currency_v1',
            fee_profile='one_way_0.0004_already_in_net_nav',funding_profile='off' if name=='ta' else 'exact_source_calc_time_modeled_payment'),
        reconciliation='RECONCILED',source_revisions=[dict(source_id='native-account',
            revision=entry['sources'][name]['chunks'][KEYS[0]]['sha256'],kind='valuation',depends_on=[],independent=True)],
        supersedes=None,worker_attempt='night-n03-03',research_attempt='EXPLORATORY_REVIEWED',
        runtime=dict(engine_version='1.2.1',native_version='0.4.4',source_digest=receipt['source_pins_sha256'],
            data_snapshot_digest=entry['sources'][name]['manifest']['market_identity'],
            instrument_profile='SOURCE_16_3_PROFILE_NOT_CURRENT_ARTIFACT_CERTIFICATION'))


def apf():
    from quantbt import APFPlan,EvidenceBundle,QuantBTDiagnostics,InMemoryEvidenceSource,DirectoryEvidenceSource
    from quantbt.diagnostics.apf import export_evidence
    from quantbt.diagnostics.apf.sources import ResolverEvidenceSource
    from quantbt.diagnostics.apf.__main__ import main as cli
    entry=json.loads((LANE/'archive-entry.json').read_bytes())
    available=time.time_ns(); output=LANE/'apf'; summary={}
    grid=np.arange(START,END+DAY,DAY,dtype=np.int64)
    for name in SOURCES:
        chunk=reader(name,entry).read(KEYS[0]); payload=chunk.to_records()[0]['payload']
        rows=ta_rows(payload,grid) if name=='ta' else carry_rows(payload,grid)
        flow_proof=dict(kind='CALLER_REVIEWED_RETAINED_PUBLIC_RECIPE_NO_EXTERNAL_FLOWS',
            account_sha256=entry['sources'][name]['chunks'][KEYS[0]]['sha256'],
            proof='TA_LEGACY_NO_FLOW_INPUT_SURFACE' if name=='ta' else 'NATIVE_CAPITAL_ROWS_EMPTY_AND_ALL_FLOW_COUNTERS_ZERO')
        for period,low,high in (('train',START,SPLIT),('evaluation',SPLIT,END)):
            selected=[r for r in rows if low<=r['time_ns']<=high]
            m=manifest(name,period,selected,entry,available,flow_proof)
            bundle=EvidenceBundle.from_frames(m,economic_path=selected)
            plan=APFPlan(asof_ns=available,reporting_currency=m['economics']['native_currency'],
                risk_numeraire=m['economics']['risk_numeraire'],calendar='UTC_24x7',frequency_ns=DAY,
                allowed_roles=('retrospective',))
            service=QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
            result=service.apf(runs=(bundle.manifest.key,),plan=plan)
            repeated=service.apf(runs=(bundle.manifest.key,),plan=plan)
            if repeated.identity!=result.identity or service.work['cache_hits']!=1:
                raise AssertionError('N03_REPEATED_SOURCE_IDENTITY_OR_CACHE_DIFFERS')
            root=output/(name+'-'+period); root.mkdir()
            folder=export_evidence(bundle,root/'archive',protected_roots=(str(BASE),))
            restored=QuantBTDiagnostics(DirectoryEvidenceSource(folder)).apf(runs=(bundle.manifest.key,),plan=plan)
            resolved=QuantBTDiagnostics(ResolverEvidenceSource(OneBundleResolver(bundle))).apf(runs=(bundle.manifest.key,),plan=plan)
            if result.identity!=restored.identity or result.identity!=resolved.identity:
                raise AssertionError('N03_ACTUAL_FRAME_FOLDER_RESOLVER_DIFFERS')
            result.export(root/'report'); save(root/'plan.json',asdict(plan))
            cli(['--root',str(folder),'--plan',str(root/'plan.json'),'--run',json.dumps(asdict(bundle.manifest.key)),
                 '--output',str(root/'cli-report')])
            from quantbt.mode5.dossier.records import Record
            if (root/'cli-report/report.json').read_text()!=result.to_json():
                raise AssertionError('N03_ACTUAL_CLI_IDENTITY_DIFFERS')
            canonical=result.to_dict()['series'][0]['panel']
            observed=[r['simple_net_return'] for r in canonical['rows'][1:]]
            expected=independent_returns(selected)
            if len(observed)!=365 or len(expected)!=365:
                raise AssertionError('N03_EXPECTED_365_DAYS_NOT_PRESENT')
            for actual,reference in zip(observed,expected,strict=True):
                if reference is None:
                    if actual is not None: raise AssertionError('N03_INVALID_RETURN_BECAME_VALID')
                elif actual is None or abs(actual-reference)>1e-12:
                    raise AssertionError('N03_INDEPENDENT_NO_FLOW_RETURN_DIFFERS')
            summary[name+'-'+period]=dict(result_id=result.identity,status=result.to_dict()['status'],
                return_status=canonical['status'],metrics=canonical['metrics'],
                valid_daily_returns=sum(r is not None for r in observed),daily_observations=365,
                positive_daily_returns=sum(r is not None and r>0 for r in observed),
                flat_daily_returns=sum(r==0 for r in observed),work=service.work,
                source_currency=m['economics']['native_currency'],reasons=canonical['reasons'],
                schedule_detail='DIGEST_OF_WHOLE_META_RECORD_NOT_EXTRACTED_PARAMETERS',
                role='EXPLORATORY_REVIEWED_RETROSPECTIVE',financial_calls=0)
        del payload,chunk
    save(output/'summary.json',dict(status='PASS_SCOPED_RETURN_TRANSPORT',series=summary,
        shared_replay='HOLD_COORDINATOR_AND_NUMERAIRE',executed_contrasts='NOT_EVALUATED',
        independent_sleeve_contribution='NOT_EVALUATED_DIFFERENT_CURRENCIES',financial_calls=0))
    return dict(status='PASS_SCOPED_RETURN_TRANSPORT',series=4,financial_calls=0)


def visual():
    from quantbt.diagnostics.apf.results import APFResult
    from quantbt.mode5.dossier.records import Record
    from quantbt.viz.domain_views import build_domain_view
    from quantbt.viz.domain_layout import plan_pages
    from quantbt.viz.domain_renderer import export_pages
    from matplotlib import rc_context
    from matplotlib.image import imread
    from .night166_artists import validate_numeric_artists
    jobs=[]
    for name in SOURCES:
        path=LANE.parent/'night-n03-03/apf'/(name+'-evaluation')/'report/report.json'
        marker=json.loads((path.parent/'COMMITTED').read_bytes())
        if digest(path)!=marker['report.json']:
            raise ValueError('N03_COMMITTED_APF_REPORT_HASH_DIFFERS')
        result=APFResult(Record(path.read_text()))
        view=build_domain_view(result,preset='apf')
        alias=build_domain_view(result,preset='account')
        if [p.key for p in alias.panels]!=[p.key for p in view.panels]:
            raise AssertionError('N03_APF_ACCOUNT_ALIAS_PANELS_DIFFER')
        for theme in ('light','dark'):
            for width,height in ((1440,1000),(720,1100)):
                size=(width/100,height/100)
                jobs.append((name,result,view,theme,width,height,len(plan_pages(view,size))))
    forecast=sum(j[-1] for j in jobs)
    save(LANE/'visual/figure-admission.json',dict(logical_requests=8,figure_instances=forecast,
        previous_uncertified_figures=1,cumulative_figures=forecast+1,
        maximum_figures=24,export_dpi=150,canvas_dpi=100,financial_calls=0))
    if forecast+1>24:
        return dict(status='HOLD_FIGURE_BUDGET',forecast=forecast,rendered=0,financial_calls=0)
    rendered=[]
    for name,result,view,theme,width,height,pages in jobs:
        before=result.to_json(); stem=f'{name}-{theme}-{width}x{height}'
        with rc_context({'figure.dpi':100}):
            figure=result.plot(view='canonical',preset='apf',theme=theme,
                figsize=(width/100,height/100),export=LANE/'visual'/(stem+'.png'))
        if len(figure.quantbt_pages)!=pages:
            raise AssertionError('N03_RENDERED_PAGE_COUNT_DIFFERS')
        outputs=list(figure.quantbt_export_paths)
        for page in figure.quantbt_pages:
            page.canvas.draw(); pixels=np.asarray(page.canvas.buffer_rgba())
            if pixels.shape!=(height,width,4) or pixels[:,:,:3].std()<5:
                raise AssertionError('N03_BLANK_OR_WRONG_CANVAS')
            renderer=page.canvas.get_renderer()
            for axis in page.axes:
                key=getattr(axis,'quantbt_source_key',None)
                if axis.lines:
                    panel=next(p for p in view.panels if p.key==key)
                    validate_numeric_artists(axis,panel)
                for table in axis.tables:
                    for cell in table.get_celld().values():
                        text=cell.get_text().get_window_extent(renderer); bound=cell.get_window_extent(renderer)
                        if text.width>bound.width+2 or text.height>bound.height+2:
                            raise AssertionError('N03_TABLE_TEXT_OUTSIDE_CELL')
        for extension in ('svg','pdf'):
            outputs.extend(export_pages(figure.quantbt_pages,LANE/'visual'/(stem+'.'+extension)))
        for path in figure.quantbt_export_paths:
            pixels=imread(path)
            if pixels.shape[:2]!=(round(height*1.5),round(width*1.5)) or pixels[:,:,:3].std()<.03:
                raise AssertionError('N03_PNG_EXPORT_DIMENSION_OR_BLANK')
        if result.to_json()!=before:
            raise AssertionError('N03_RENDER_MUTATED_CANONICAL_RESULT')
        rendered.append(dict(request=stem,pages=pages,outputs=[dict(path=str(p.relative_to(ROOT)),
            sha256=digest(p),bytes=p.stat().st_size) for p in outputs]))
        for page in figure.quantbt_pages: page.clear()
    save(LANE/'visual/result.json',dict(status='PASS_SCOPED_APF_RENDER',requests=rendered,
        figure_instances=forecast,financial_calls=0,
        other_domain_presets='NOT_EVALUATED_NOT_INFERRED_FROM_APF'))
    return dict(status='PASS_SCOPED_APF_RENDER',figure_instances=forecast,financial_calls=0)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('action',choices=('inspect','apf','visual'))
    a=p.parse_args()
    from .cold165.guard import NativeDeny,STATE,forbidden_module
    from .limited165.guard import ExecutionDeny
    from .night166_control import source_pins
    if any(forbidden_module(name) for name in sys.modules):
        raise ValueError('N03_NATIVE_IMPORTED_BEFORE_COLD_GUARD')
    sys.meta_path.insert(0,NativeDeny(source_pins()))
    execution=ExecutionDeny(ROOT).install()
    try:
        result=inspect() if a.action=='inspect' else apf() if a.action=='apf' else visual()
        print(json.dumps(result,sort_keys=True)); return 0
    finally:
        save(LANE/a.action/'cold-execution-guard.json',dict(execution=execution.snapshot(),native=STATE))
        execution.close()


if __name__=='__main__': raise SystemExit(main())
