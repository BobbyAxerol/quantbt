"""Shared local qualification process custody, never financial execution logic."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from .campaign164_store import json_bytes,write_file
from .night165_native import allocated
from .owner import runtime_owner
from .qualify import digest,owned_rss

ROOT=Path(__file__).resolve().parents[2]
OVERALL_DEADLINE=1794601368


def scratch_allocated(path):
    """Count owned scratch; ephemeral entries may disappear during the scan."""
    seen,total=set(),0
    for item in (path,*path.rglob('*')):
        try: info=item.stat(follow_symlinks=False)
        except FileNotFoundError: continue
        key=(info.st_dev,info.st_ino)
        if key not in seen:
            seen.add(key); total+=info.st_blocks*512
    return total


def save(path,value):
    write_file(path.parent,path.name,json_bytes(value))


class NightStage:
    def __init__(self,number,*,started,wall_seconds,command_seconds,retained_mib,scratch_mib,revision=1,
                 successor_grant=None):
        if number not in (4,5): raise ValueError('registered N04/N05 only')
        self.number=number
        self.phase=ROOT/f'.maturin/q121-16-{number+3}/attempt-001'
        exception=(number,revision,successor_grant) in {
            (4,4,'N04_RECEIPT_KEY_RECOVERY_20261113'),
            (4,5,'N04_NUMBA_INVENTORY_RECOVERY_20261113'),
            (4,6,'N04_DEPENDENCY_ORIGIN_RECOVERY_20261113'),
            (5,4,'N05_INSTALLER_STATE_RECOVERY_20261113'),
            (4,7,'N04_SCRATCH_INVENTORY_RACE_RECOVERY_20261113'),
            (5,5,'N05_SDIST_INVENTORY_SUCCESSOR_20261113'),
            (5,6,'N05_SDIST_ORIGIN_RECOVERY_20261113'),
            (5,7,'N05_HOST_CUSTODY_SUCCESSOR_20261113'),
            (4,8,'N04_READY_PIN_SCHEMA_SUCCESSOR_20261113'),
            (4,9,'N04_COLD_CONTINUATION_SUCCESSOR_20261113'),
            (4,10,'N04_CONTINUATION_LAUNCH_GUARD_SUCCESSOR_20261113')}
        if revision not in (1,2,3) and not exception:
            raise ValueError('at most two registered technical successors without exact owner exception')
        self.lane=self.phase/f'night-n0{number}-0{revision}'
        self.scratch=self.phase/f'scratch/night-n0{number}-0{revision}'
        self.deadline=min(OVERALL_DEADLINE,started+wall_seconds)
        self.command_seconds=command_seconds
        self.retained_cap=retained_mib*1024**2; self.scratch_cap=scratch_mib*1024**2

    def resources(self,*,forecast=512*1024**2,check=True):
        fs=os.statvfs(ROOT)
        ram=next(int(r.split()[1])*1024 for r in Path('/proc/meminfo').read_text().splitlines() if r.startswith('MemAvailable:'))
        state=dict(free_bytes=fs.f_bavail*fs.f_frsize,inodes=fs.f_favail,ram_available=ram,
            retained_bytes=sum(allocated(p) for p in self.phase.glob('night-n0*-*')),
            scratch_bytes=scratch_allocated(self.phase/'scratch'))
        phases=[ROOT/f'.maturin/q121-16-{n}/attempt-001' for n in (5,6,7,8)]
        state['global_new_retained_bytes']=sum(allocated(p) for phase in phases for p in phase.glob('night-n0*-*'))
        state['global_scratch_bytes']=sum(scratch_allocated(p) for phase in phases for p in (phase/'scratch').glob('night-n0*-*'))
        external=scratch_allocated(Path('/tmp/quantbt-q121-night-n05'))
        state['global_scratch_bytes']+=external
        if self.number==5: state['scratch_bytes']+=external
        if check and (state['free_bytes']<5*1024**3+forecast or state['inodes']<10000
                or ram<512*1024**2 or state['retained_bytes']>self.retained_cap
                or state['scratch_bytes']>self.scratch_cap or time.time()>=self.deadline
                or state['global_new_retained_bytes']>512*1024**2 or state['global_scratch_bytes']>4*1024**3):
            raise RuntimeError('NIGHT_STAGE_RESOURCE_OR_DEADLINE_GUARD')
        return state

    def pins(self):
        tools=[str(p.relative_to(ROOT)) for pattern in ('wfo163_*.py','night167*.py')
               for p in (ROOT/'tools/q121_runtime').glob(pattern)]
        tools += ['tools/q121_runtime/'+n+'.py' for n in ('night_stage','owner','qualify','campaign164_store',
            'dust164_candidate','dust164_qualify','public15_cases','public15_worker','public15_apf','probe')]
        tools += ['benchmarks/native_event/'+n+'.py' for n in (
            'benchmark_phase66_rust_target_vectorized','benchmark_phase67_shared_portfolio',
            'benchmark_phase68_bounded_package','benchmark_phase69_rust_intrabar','benchmark_phase77_1_public_matrix')]
        tools += ['benchmarks/run_options_engine.py','docs/upgrades/q121-16/N04_IMPORT_SUCCESSOR_01.md',
                  'docs/upgrades/q121-16/N04_HASH_OPTIMIZATION_REGISTRATION.md']
        tools += ['docs/upgrades/q121-16/N04_NAMESPACE_SUCCESSOR_02.md']
        tools += ['docs/upgrades/q121-16/N04_RECEIPT_KEY_SUCCESSOR_03.md']
        tools += ['docs/upgrades/q121-16/N04_CACHE_INVENTORY_SUCCESSOR_04.md']
        tools += ['docs/upgrades/q121-16/HARNESS_RECOVERY_PACKAGE_2026_11_13.md']
        tools += ['docs/upgrades/q121-16/SCRATCH_INVENTORY_RECOVERY_2026_11_13.md',
                  'docs/upgrades/q121-16/N04_READY_PIN_SCHEMA_SUCCESSOR.md',
                  'docs/upgrades/q121-16/N04_COLD_CONTINUATION_ADMISSION.md',
                  'docs/upgrades/q121-16/N04_CONTINUATION_LAUNCH_GUARD_SUCCESSOR.md',
                  'tests/tools/test_night_stage_inventory.py']
        tools += ['docs/upgrades/q121-14/public_example.py']
        if self.number==5:
            tools += [str(p.relative_to(ROOT)) for p in (ROOT/'tools/q121_runtime').glob('night168*.py')]
            tools += ['tools/q121_runtime/'+n+'.py' for n in (
                'package16','apf_package','installed16_probe','installed16_families')]
        names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z',
            '--','src','rust',*tools,'tests/tools/test_night167*','tests/tools/test_wfo163_study*',
            'tests/financial_wfo_q121163/test_request_identity_performance_parity.py',
            'tests/financial_wfo_q121163/test_metrics.py',
            'examples/q121_public_ta.py','examples/q121_public_carry.py','examples/_q121_carry_inputs.py',
            'examples/_q121_carry_policy.py','docs/upgrades/q121-16/N04_PERFORMANCE_REGISTRATION.md'],cwd=ROOT).decode().split('\0')
        return {n:digest(ROOT/n) for n in sorted(set(names)) if n and (ROOT/n).is_file()}

    def run(self,name,command,*,timeout,extra_env=None,forecast=512*1024**2):
        before=self.resources(forecast=forecast)
        if before['ram_available']<int(2.5*1024**3): raise ValueError('NIGHT_STAGE_ENTRY_RAM')
        if not name.replace('-','').isalnum() or not command or timeout<=0:
            raise ValueError('NIGHT_REGISTERED_COMMAND_REQUIRED')
        prior=[json.loads(p.read_bytes()) for p in self.lane.glob('commands/*/receipt.json')]
        used=sum(json.loads(p.read_bytes())['seconds']
                 for p in self.phase.glob(f'night-n0{self.number}-*/commands/*/receipt.json'))
        if any(p['status']!='PASS' for p in prior): raise ValueError('NIGHT_FAIL_STOP_NO_IMPLICIT_RETRY')
        if used+timeout+30>self.command_seconds or time.time()+timeout+30>self.deadline:
            raise ValueError('NIGHT_STAGE_COMMAND_ADMISSION')
        subprocess.run(['git','check-ignore','-q',str(self.scratch.relative_to(ROOT))],cwd=ROOT,check=True)
        out=self.lane/'commands'/name; out.mkdir(parents=True)
        self.scratch.mkdir(parents=True,exist_ok=True)
        pins=self.pins()
        save(out/'intent.json',dict(command=command,timeout_seconds=timeout,source_pins=pins,
            captured_utc=datetime.now(timezone.utc).isoformat(),resources=before))
        env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+os.pathsep+str(ROOT),
            PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
            OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMBA_NUM_THREADS='1',
            NUMEXPR_NUM_THREADS='1',ARROW_NUM_THREADS='1',ARROW_IO_THREADS='1',
            MPLBACKEND='Agg',MPLCONFIGDIR=str(self.scratch/'mpl'),TMPDIR=str(self.scratch),
            NUMBA_CACHE_DIR=str(self.scratch/'numba'),HYPOTHESIS_STORAGE_DIRECTORY=str(self.scratch/'hypothesis'))
        env.update(extra_env or {})
        start,peak,code,error=time.monotonic(),0,1,None
        with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase=self.lane.name,
                command=command,inherit_to_child=True) as owner:
            with (out/'console.log').open('x') as stream:
                child=subprocess.Popen(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,
                    start_new_session=True,pass_fds=(owner['lock_fd'],))
                try:
                    while child.poll() is None:
                        peak=max(peak,owned_rss(os.getpid())); self.resources(forecast=forecast)
                        if peak>2*1024**3 or time.monotonic()-start>timeout:
                            raise RuntimeError('NIGHT_STAGE_TIME_RSS_GUARD')
                        time.sleep(.2)
                except BaseException as exc: error=repr(exc)
                finally:
                    if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                    code=child.wait()
            if any(digest(ROOT/n)!=h for n,h in pins.items()): error=error or 'NIGHT_SOURCE_CHANGED_DURING_COMMAND'
            try: self.resources(forecast=forecast)
            except BaseException as exc: error=error or repr(exc)
            receipt=dict(status='PASS' if code==0 and error is None else 'FAIL_RETAINED',
                seconds=time.monotonic()-start,peak_owned_rss=peak,exit_code=code,error=error,
                resources=self.resources(forecast=forecast,check=False))
            save(out/'receipt.json',receipt)
        return receipt
