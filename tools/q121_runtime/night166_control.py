"""Serial bounded archive/APF qualification; no implicit financial authority."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .campaign164_store import json_bytes, write_file
from .night165_native import allocated
from .owner import runtime_owner
from .qualify import digest, owned_rss

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / '.maturin/q121-16-6/attempt-001'
LANE = PHASE / 'night-n03-04'
SCRATCH = PHASE / 'scratch/night-n03-04'
DEADLINE = 1794601368  # Overall approved 20:22:48 UTC deadline.
TESTS = ('tests/tools/test_wfo163_study_archive.py',
         'tests/apf_q12113/test_sources.py', 'tests/apf_q12113/test_content_and_cache.py',
         'tests/q12115/test_apf_work_reuse.py', 'tests/q12116/test_independent_returns.py',
         'tests/q12116/test_independent_revisions_fx.py',
         'tests/tools/test_night166_projection.py')


def save(path, value):
    write_file(path.parent, path.name, json_bytes(value))


def resources():
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path('/proc/meminfo').read_text().splitlines()
               if r.startswith('MemAvailable:'))
    state = dict(free=fs.f_bavail*fs.f_frsize, inodes=fs.f_favail,
                 ram=ram, retained=sum(allocated(p) for p in PHASE.glob('night-n03-*')),
                 scratch=allocated(PHASE/'scratch'))
    if (state['free'] < 5*1024**3+512*1024**2 or state['inodes'] < 10000
            or ram < 512*1024**2 or state['retained'] > 96*1024**2
            or state['scratch'] > 512*1024**2 or time.time() >= DEADLINE):
        raise RuntimeError('N03_RESOURCE_OR_DEADLINE_GUARD')
    return state


def source_pins():
    scopes = ['src', 'rust', 'tools/q121_runtime', *TESTS,
              'docs/upgrades/q121-16/N03_ARCHIVE_REGISTRATION.md',
              'docs/upgrades/q121-16/N03_ARCHIVE_SUCCESSOR_01.md',
              'docs/upgrades/q121-16/N03_ARCHIVE_SUCCESSOR_02.md',
              'docs/upgrades/q121-16/N03_VISUAL_ADMISSION.md',
              'docs/upgrades/q121-16/N03_VISUAL_SUCCESSOR_03.md','tests/tools/test_night166_artists.py']
    names = subprocess.check_output(['git', 'ls-files', '--cached', '--others',
        '--exclude-standard', '-z', '--', *scopes], cwd=ROOT).decode().split('\0')
    return {n:digest(ROOT/n) for n in sorted(set(names)) if n and (ROOT/n).is_file()}


def command(action):
    python = [sys.executable, '-B']
    if action in {'artist-collect','artists'}:
        args=python+['-m','pytest','-q','-x','tests/tools/test_night166_artists.py','-p','no:cacheprovider']
        return args+(['--collect-only'] if action=='artist-collect' else
            ['--basetemp',str(SCRATCH/'artists'),'--junitxml',str(LANE/action/'junit.xml')])
    if action in {'collect','projection-collect'}:
        paths=TESTS if action=='collect' else TESTS[-1:]
        return python+['-m','pytest','--collect-only','-q',*paths]
    if action == 'pure':
        return python+['-m','pytest','-q','-x',*TESTS,'-p','no:cacheprovider',
            '--basetemp',str(SCRATCH/'pytest'),'--junitxml',str(LANE/action/'junit.xml')]
    if action == 'projection':
        return python+['-m','pytest','-q','-x',TESTS[-1],'-p','no:cacheprovider',
            '--basetemp',str(SCRATCH/'projection'),'--junitxml',str(LANE/action/'junit.xml')]
    if action == 'architecture':
        return python+['tools/check_module_architecture.py']
    if action in {'inspect','apf','visual'}:
        return python+['-m','tools.q121_runtime.night166_archive',action]
    raise ValueError('N03_EXPLICIT_ACTION_REQUIRED')


def run(action, timeout):
    if not 0 < timeout <= 900:
        raise ValueError('N03_BOUNDED_COMMAND_REQUIRED')
    before = resources()
    if before['ram'] < int(2.5*1024**3):
        raise ValueError('N03_ENTRY_RAM')
    LANE.mkdir(parents=True,exist_ok=True); SCRATCH.mkdir(parents=True,exist_ok=True)
    previous = [json.loads(p.read_bytes()) for p in LANE.glob('*/receipt.json')]
    if any(p['status'] != 'PASS' for p in previous):
        raise ValueError('N03_FAIL_STOP_REQUIRES_REGISTERED_SUCCESSOR')
    used = sum(json.loads(p.read_bytes())['seconds']
               for p in PHASE.glob('night-n03-*/*/receipt.json'))
    if used+timeout+30 > 5400:
        raise ValueError('N03_TIME_ADMISSION')
    out = LANE/action; out.mkdir()
    pins=source_pins(); cmd=command(action)
    save(out/'intent.json',dict(action=action,command=cmd,timeout=timeout,pins=pins,
        resources=before,created_utc=datetime.now(timezone.utc).isoformat(),financial_authority=False))
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+os.pathsep+str(ROOT),
        PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
        OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMBA_NUM_THREADS='1',
        MPLBACKEND='Agg',MPLCONFIGDIR=str(SCRATCH/'mpl'),TMPDIR=str(SCRATCH),
        HYPOTHESIS_STORAGE_DIRECTORY=str(SCRATCH/'hypothesis'),NUMBA_CACHE_DIR=str(SCRATCH/'numba'))
    start,peak,error,code=time.monotonic(),0,None,1
    with runtime_owner(ROOT/'.maturin/q121-runtime-owner.lock',phase='night-n03',command=cmd,inherit_to_child=True) as owner:
        with (out/'console.log').open('x') as stream:
            child=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,
                start_new_session=True,pass_fds=(owner['lock_fd'],))
            try:
                while child.poll() is None:
                    peak=max(peak,owned_rss(os.getpid())); resources()
                    if peak > 2*1024**3 or time.monotonic()-start > timeout:
                        raise RuntimeError('N03_TIME_RSS_GUARD')
                    time.sleep(.1)
            except BaseException as exc:
                error=repr(exc)
            finally:
                if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                code=child.wait()
        if any(digest(ROOT/n)!=h for n,h in pins.items()):
            error=error or 'N03_SOURCE_CHANGED_DURING_COMMAND'
        receipt=dict(status='PASS' if code==0 and error is None else 'FAIL_RETAINED',
            seconds=time.monotonic()-start,peak_owned_rss=peak,error=error,exit_code=code,
            source_unchanged=error!='N03_SOURCE_CHANGED_DURING_COMMAND',resources=resources())
        save(out/'receipt.json',receipt)
    return receipt


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('collect','pure','projection-collect','projection','artist-collect','artists','inspect','apf','visual','architecture'))
    p.add_argument('--timeout',type=int,default=300)
    a=p.parse_args(); result=run(a.action,a.timeout)
    print(json.dumps(result,sort_keys=True)); return int(result['status']!='PASS')


if __name__=='__main__': raise SystemExit(main())
