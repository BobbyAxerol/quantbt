"""Receipt-bound installer-state recovery; no build or financial execution."""
import hashlib
import json
from pathlib import Path
import shutil
import stat
import sys

from . import night168_package as p

SOURCE=p.ROOT/'.maturin/q121-16-8/attempt-001/night-n05-03'
SEAL_SHA='7566b1fdc86d8e3646d3502c9c235d63d48327ae6d20b2ca68da9f2bbbd3e818'
OLD_INSTALL_SHA='b9c7ad72bae2eb929f93bb77598d8dbdf6049b6f958182f7e1cdcf23edbef4bf'
PREFIXES=('quantbt_engine-1.2.1.dist-info/','quantbt_native-0.4.4.dist-info/')


def verify_members(installed,combined):
    """A single empty root lock is inventory, never a distribution member."""
    p.require('.lock' not in combined,'UV lock must not be a wheel member')
    for name,payload in combined.items():
        if not name.endswith('.dist-info/RECORD'):
            p.require(installed.get(name)==payload,'installed wheel member differs: '+name)
    allowed={prefix+name for prefix in PREFIXES
        for name in ('INSTALLER','REQUESTED','direct_url.json','uv_cache.json')}
    p.require(set(installed)-set(combined)<=allowed|{'.lock'},'unexpected installed files')
    p.require(installed.get('.lock')==b'','exact empty UV installer lock required')
    recorded=set()
    for prefix in PREFIXES:
        entries=p.verify_record(installed,prefix+'RECORD',exact=False)
        original=p.verify_record(combined,prefix+'RECORD',exact=False)
        owned_metadata={name for name in allowed if name.startswith(prefix)}
        p.require(original<=entries<=original|owned_metadata,
            'installed RECORD changed distribution ownership')
        p.require(not entries&recorded,'installed distribution RECORD overlap')
        recorded.update(entries)
    p.require(recorded==set(installed)-{'.lock'},'unrecorded installed distribution file')
    return dict(installer_state={'.lock':dict(bytes=0,sha256=hashlib.sha256(b'').hexdigest(),
        kind='REGULAR_UV_TARGET_LOCK_NOT_DISTRIBUTION_MEMBER')},records_verified=True)


def verify_artifact_custody(seal):
    for entry in seal['artifacts'].values():
        path=p.canonical(entry['path'],exists=True)
        p.require(path.is_relative_to(SOURCE) and p.digest(path)==entry['sha256'],
            'artifact seal changed')


def inputs(kind):
    seal_path=SOURCE/'core-artifacts.json'
    p.require(p.digest(seal_path)==SEAL_SHA,'exact qualified producer seal required')
    seal=json.loads(seal_path.read_bytes())
    p.require(seal['status']=='PASS_LOCAL_SOURCE_EXACT_ARTIFACTS','qualified producer required')
    p.require(json.loads((SOURCE/'commands/build/receipt.json').read_bytes())['status']=='PASS',
        'producer command qualification required')
    apf,_,package=p.require_source_pins(seal['source_pins'])
    p.require(package==seal['package_sources'],'producer public source roster differs')
    verify_artifact_custody(seal)
    core=Path(seal['artifacts']['wheel' if kind=='wheel' else 'sdist-wheel']['path'])
    p.require(apf.verify_artifacts(core,Path(seal['artifacts']['sdist']['path']))==package,
        'artifact source parity failed')
    native=p.native_provenance()
    core_members=p.wheel_members(core,'quantbt-engine','1.2.1')
    native_members=p.wheel_members(p.NATIVE,'quantbt-native','0.4.4')
    p.require(not set(core_members)&set(native_members),'overlapping distribution members')
    p.require(sum(n.startswith('_quantbt_native/') and n.endswith('.so') for n in native_members)==1,
        'exact native extension required')
    for artifact,members in ((core,core_members),(p.NATIVE,native_members)):
        p.privacy(artifact,members,seal['source_pins'])
    return seal_path,seal,core,native,{**core_members,**native_members},native_members


def qualify(lane,scratch,kind):
    lane,scratch=p.roots(lane,scratch)
    p.require(kind in ('wheel','sdist'),'registered installation kind required')
    seal_path,seal,core,native,combined,native_members=inputs(kind)
    target=p.EXTERNAL/kind/'site'
    work=target.parent
    p.require(not (work/'consumer-intent.json').exists(),'consumer already claimed; no account repeat')
    p.save(lane/('install-'+kind+'-intent.json'),dict(kind=kind,target=str(target),
        source_seal=str(seal_path),source_seal_sha256=SEAL_SHA,financial_calls=0,
        producer_hooks=0,mode='COLD_EXISTING_TARGET' if kind=='wheel' else 'FRESH_SDIST_WHEEL_TARGET'))
    uv=Path(sys.executable).parent/'uv'
    if not uv.is_file():
        found=shutil.which('uv'); p.require(found is not None,'existing offline uv required'); uv=Path(found)
    uv=p.canonical(uv.resolve(strict=True),exists=True)
    uv_sha=p.digest(uv)
    if kind=='wheel':
        original=SOURCE/'install-wheel-logs/uv-install-intent.json'
        p.require(p.digest(original)==OLD_INSTALL_SHA,'original installer intent changed')
        intent=json.loads(original.read_bytes())
        result=json.loads((SOURCE/'install-wheel-logs/uv-install-result.json').read_bytes())
        expected=[str(uv),'--no-config','pip','install','--python',sys.executable,
            '--offline','--no-deps','--no-index','--link-mode','copy','--target',str(target),str(core),str(p.NATIVE)]
        p.require(result['status']=='PASS' and result['exit_code']==0 and result['error'] is None
            and intent['command']==expected and intent['cwd']==str(work),'successful exact original install required')
    else:
        p.canonical(p.EXTERNAL,exists=True)
        work.mkdir(); target.mkdir()
        logs=lane/'install-sdist-logs'; logs.mkdir()
        env=p.environment(scratch/'install-sdist-environment')
        p.logged([uv,'--no-config','pip','install','--python',sys.executable,'--offline',
            '--no-deps','--no-index','--link-mode','copy','--target',target,core,p.NATIVE],
            cwd=work,env=env,logs=logs,name='uv-install')
    lock=p.canonical(target/'.lock',exists=True); lock_info=lock.stat()
    p.require(stat.S_ISREG(lock_info.st_mode) and lock_info.st_nlink==1 and lock_info.st_size==0,
        'UV lock must be regular, single-link and empty')
    installed={n:path.read_bytes() for n,path in p.tree_files(target).items()}
    proof=verify_members(installed,combined)
    verify_artifact_custody(seal)
    p.require(p.digest(seal_path)==SEAL_SHA and p.native_provenance()==native and p.digest(uv)==uv_sha,
        'producer/native custody changed')
    p.require_source_pins(seal['source_pins'])
    result=dict(schema='quantbt.night.n05.install.v1',status='PASS_INSTALLED_BYTES',kind=kind,
        target=str(target),core_wheel=str(core),core_sha256=p.digest(core),native_wheel=str(p.NATIVE),
        native_sha256=p.NATIVE_SHA256,core_seal=str(seal_path),core_seal_sha256=SEAL_SHA,
        native_provenance=native,source_pins=seal['source_pins'],package_sources=seal['package_sources'],
        installed_members={n:hashlib.sha256(v).hexdigest() for n,v in installed.items()},
        native_members={n:hashlib.sha256(v).hexdigest() for n,v in native_members.items()
            if n.startswith('_quantbt_native/')},uv=dict(path=str(uv),sha256=uv_sha,
            scope='OBSERVED_NOW_NOT_HISTORICAL_BINARY_SEAL' if kind=='wheel' else 'SEALED_BEFORE_FRESH_INSTALL'),
        python=sys.executable,financial_calls=0,producer_hooks=0,
        consumer_execution='PENDING_SEPARATE_MINUS_I_MINUS_B_PROBE',
        dependency_resolution='NO_DEPS_OFFLINE_EXISTING_ENVIRONMENT_ONLY',publication='NOT_AUTHORIZED',
        recovery_tool=dict(path=str(Path(__file__).resolve()),sha256=p.digest(Path(__file__).resolve())),
        owner_grant=dict(path=str(p.ROOT/'docs/upgrades/q121-16/HARNESS_RECOVERY_PACKAGE_2026_11_13.md'),
            sha256=p.digest(p.ROOT/'docs/upgrades/q121-16/HARNESS_RECOVERY_PACKAGE_2026_11_13.md')),
        original_install_evidence=({n:dict(path=str(SOURCE/n),sha256=p.digest(SOURCE/n)) for n in (
            'install-wheel-logs/uv-install-intent.json','install-wheel-logs/uv-install-result.json',
            'commands/install-wheel/receipt.json','install-wheel-failure.json')} if kind=='wheel' else None),
        original_install_reused=kind=='wheel',**proof)
    p.verify_installed(result)
    p.save(lane/('installed-'+kind+'.json'),result)
    return result


def audit(lane,kind):
    """Reconcile an existing receipt without claiming its consumer or reinstalling."""
    seal_path,seal,_,native,combined,_=inputs(kind)
    receipt_path=lane/('installed-'+kind+'.json')
    receipt_sha=p.digest(receipt_path)
    receipt=json.loads(receipt_path.read_bytes())
    target=p.verify_installed(receipt)
    p.require(not (target.parent/'consumer-intent.json').exists(),'consumer already claimed')
    lock=p.canonical(target/'.lock',exists=True).stat()
    p.require(stat.S_ISREG(lock.st_mode) and lock.st_nlink==1 and lock.st_size==0,
        'UV lock must be regular, single-link and empty')
    proof=verify_members({n:path.read_bytes() for n,path in p.tree_files(target).items()},combined)
    verify_artifact_custody(seal)
    p.require(p.digest(seal_path)==SEAL_SHA and p.digest(receipt_path)==receipt_sha
        and p.native_provenance()==native,'cold custody changed')
    result=dict(status='PASS_COLD_DISTRIBUTION_AND_ARTIFACT_CUSTODY',kind=kind,
        receipt=str(receipt_path),receipt_sha256=receipt_sha,financial_calls=0,
        installer_calls=0,producer_hooks=0,artifacts=seal['artifacts'],**proof)
    p.save(lane/('ownership-'+kind+'.json'),result)
    return result


def interrupted_lineage():
    previous=p.PHASE/'attempt-001/night-n05-04'
    receipt=previous/'commands/install-sdist/receipt.json'
    intent=previous/'install-sdist-logs/uv-install-intent.json'
    p.require(p.digest(receipt)=='9f56596e227e4e5953ef212a385cf65a773658d2a4571654fde334e3bdcc03d3'
        and p.digest(intent)=='00c51f5a6c2bbe32d17c72ac54140fbc2cb5ee25513b5ad2c718d71d732b8829',
        'exact interrupted installer lineage required')
    return receipt,intent


def preserve_interrupted_sdist(lane):
    """Preserve incomplete installer bytes before the one approved fresh target."""
    receipt,intent=interrupted_lineage()
    old=p.canonical(p.EXTERNAL/'sdist',exists=True)
    p.require(not (old/'consumer-intent.json').exists(),'interrupted target already claimed')
    destination=lane/'interrupted-sdist-target'
    p.require(not destination.exists() and old.stat().st_dev==lane.stat().st_dev,
        'fresh same-filesystem custody destination required')
    before={n:p.digest(path) for n,path in p.tree_files(old).items()}
    p.save(lane/'interrupted-sdist-before-move.json',dict(source=str(old),destination=str(destination),
        files=before,receipt=str(receipt),receipt_sha256=p.digest(receipt),
        installer_intent=str(intent),installer_intent_sha256=p.digest(intent),financial_calls=0))
    old.rename(destination)
    p.require({n:p.digest(path) for n,path in p.tree_files(destination).items()}==before,
        'interrupted target bytes changed during custody move')
    p.save(lane/'interrupted-sdist-preserved.json',dict(status='PASS_MOVED_WITHOUT_BYTE_CHANGE',
        files=before,path=str(destination),financial_calls=0,installer_calls=0))
