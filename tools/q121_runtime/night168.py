"""Local artifact qualification on frozen source; no CI/publication authority."""
import argparse
import json
from pathlib import Path
import sys

from .night_stage import NightStage,ROOT,save
from .qualify import digest


class ArtifactStage(NightStage):
    def pins(self):
        from .night168_package import source_inventory
        pins=super().pins()
        pins.update(source_inventory()[3])
        paths=[ROOT/'docs/upgrades/q121-16/N05_LOCAL_ARTIFACT_REGISTRATION.md',
               ROOT/'docs/upgrades/q121-16/N05_OFFLINE_ORIGIN_SUCCESSOR_01.md',
               ROOT/'docs/upgrades/q121-16/N05_METADATA_RECORD_SUCCESSOR_02.md',
               ROOT/'docs/upgrades/q121-16/HARNESS_RECOVERY_PACKAGE_2026_11_13.md',
               ROOT/'docs/upgrades/q121-16/N05_CUSTODY_SOURCE_RECOVERY_01.md',
               ROOT/'docs/upgrades/q121-16/N05_SDIST_ORIGIN_RECOVERY_02.md',
               ROOT/'docs/upgrades/q121-16/N05_HOST_CUSTODY_SUCCESSOR.md',
               ROOT/'docs/upgrades/q121-16/SCRATCH_INVENTORY_RECOVERY_2026_11_13.md',
               ROOT/'tests/tools/test_night_stage_inventory.py',
               ROOT/'tests/tools/test_night168_installer.py',
               ROOT/'tests/tools/test_night168_package.py']
        pins.update({str(p.relative_to(ROOT)):digest(p) for p in paths})
        return pins


STAGE=ArtifactStage(5,revision=7,started=1794565620,wall_seconds=10800,command_seconds=10800,
    retained_mib=128,scratch_mib=4096,successor_grant='N05_HOST_CUSTODY_SUCCESSOR_20261113')
LANE,SCRATCH=STAGE.lane,STAGE.scratch
PREVIOUS=STAGE.phase/'night-n05-04'
N04=ROOT/'.maturin/q121-16-7/attempt-001/night-n04-03'
TESTS=('tests/tools/test_night168_package.py',
    'tests/tools/test_night_stage_inventory.py',
    'tests/tools/test_night168_installer.py',
    'tests/tools/test_night166_artists.py','tests/tools/test_night166_projection.py',
    'tests/tools/test_night167_statistics.py','tests/tools/test_night167_benchmark.py',
    'tests/financial_wfo_q121163/test_request_identity_performance_parity.py',
    'tests/financial_wfo_q121163/test_metrics.py')


def dependencies(action):
    for name in ('perftests','measurement-architecture','identity','control-carry-is-0-opt1'):
        receipt=N04/'commands'/name/'receipt.json'
        if json.loads(receipt.read_bytes())['status']!='PASS':
            raise ValueError('N05_FINAL_SOURCE_GATE_'+name)
    if json.loads((N04/'controls/carry-is-0-opt1/parity.json').read_bytes())['status']!='PASS_BIT_EXACT':
        raise ValueError('N05_FINANCIAL_ABLATION_PARITY_REQUIRED')
    required={'install-wheel':('pure','architecture','preflight'),
        'ownership-wheel':('install-wheel','ownership-pure'),
        'ownership-sdist':('install-sdist','pure'),
        'consumer-wheel':('ownership-wheel',),
        'install-sdist':('pure','architecture','preflight','consumer-wheel'),
        'consumer-sdist':('ownership-sdist',),
        'regression':('consumer-sdist',)}
    for name in required.get(action,()):
        reference=PREVIOUS if name=='consumer-wheel' else LANE
        if json.loads((reference/'commands'/name/'receipt.json').read_bytes())['status']!='PASS':
            raise ValueError('N05_LOCAL_DEPENDENCY_'+name)


def worker(action):
    from .night168_package import build_core,install,native_provenance,source_inventory,offline_tooling_identity
    if action=='preflight':
        from .night168_installer import interrupted_lineage
        interrupted_lineage()
        native=native_provenance(); _,_,package,pins=source_inventory()
        result=dict(status='PASS_NO_ACCOUNT_NO_BUILD',native=native,package_sources=package,
            offline_build_tools=offline_tooling_identity(ROOT),
            source_pins=pins,source_gate='N04_EXACT_PARITY_PASS',
            performance='N04_NAMED_HOLDS_REMAIN_RELEASE_BLOCKING',publication='NOT_AUTHORIZED')
        save(LANE/'preflight.json',result); return dict(status=result['status'],files=len(package))
    if action=='build':
        result=build_core(LANE,SCRATCH); return dict(status=result['status'],artifacts=result['artifacts'])
    if action in ('install-wheel','install-sdist'):
        from .night168_installer import qualify,preserve_interrupted_sdist
        if action=='install-sdist': preserve_interrupted_sdist(LANE)
        result=qualify(LANE,SCRATCH,action.removeprefix('install-'))
        return dict(status=result['status'],target=result['target'])
    if action in ('ownership-wheel','ownership-sdist'):
        from .night168_installer import audit
        return audit(LANE,action.removeprefix('ownership-'))
    raise ValueError('N05_EXPLICIT_WORKER_ACTION')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('collect','pure','architecture','preflight','build',
        'install-wheel','consumer-wheel','install-sdist','consumer-sdist','regression','worker',
        'ownership-pure','ownership-wheel','ownership-sdist'))
    p.add_argument('--worker-action'); p.add_argument('--timeout',type=int,default=300)
    a=p.parse_args()
    if a.action=='build' or (a.action=='worker' and a.worker_action=='build'):
        raise ValueError('N05_PRODUCER_ALREADY_QUALIFIED_NO_REBUILD')
    if a.action in ('install-wheel','consumer-wheel','ownership-wheel'):
        raise ValueError('N05_WHEEL_ALREADY_QUALIFIED_NO_REINSTALL_OR_ACCOUNT_REPEAT')
    if a.action=='worker': print(json.dumps(worker(a.worker_action),sort_keys=True)); return 0
    dependencies(a.action)
    if a.action in ('collect','pure','regression','ownership-pure'):
        cmd=[sys.executable,'-B','-m','pytest','-q','-x','-p','no:cacheprovider',*TESTS]
        if a.action=='collect': cmd.append('--collect-only')
        else: cmd+=['--basetemp',str(SCRATCH/a.action),'--junitxml',str(LANE/(a.action+'-junit.xml'))]
    elif a.action=='architecture': cmd=[sys.executable,'-B','tools/check_module_architecture.py']
    elif a.action.startswith('consumer-'):
        kind=a.action.removeprefix('consumer-'); receipt=LANE/('installed-'+kind+'.json')
        cmd=[sys.executable,'-I','-B',str(ROOT/'tools/q121_runtime/night168_consumer.py'),
            '--receipt',str(receipt),'--receipt-sha256',digest(receipt),
            '--target','/tmp/quantbt-q121-night-n05/'+kind+'/site',
            '--work',str(LANE/('consumer-'+kind)),'--output',str(LANE/('consumer-'+kind+'.json'))]
    else: cmd=[sys.executable,'-B','-m','tools.q121_runtime.night168','worker','--worker-action',a.action]
    if not 0<a.timeout<=1800: raise ValueError('N05_PER_COMMAND_CEILING_1800')
    result=STAGE.run(a.action,cmd,timeout=a.timeout)
    print(json.dumps(result,sort_keys=True)); return int(result['status']!='PASS')


if __name__=='__main__': raise SystemExit(main())
