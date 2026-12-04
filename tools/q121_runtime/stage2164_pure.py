"""Fresh fail-sticky Stage 2 contract-only qualification child."""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback

from . import spot164_pure as base


def validate_entry(entry):
    if entry.get('role') not in ('tests','preflight') or entry.get('financial_execution')!='NOT_AUTHORIZED':
        raise ValueError('explicit pure-only entry required')
    roster=entry['test_roster']
    if not roster or roster!=sorted(set(roster)):
        raise ValueError('frozen nonempty roster required')
    for name in roster:
        path=Path(name)
        if (path.parts[:2]!=('tests','tools') or len(path.parts)!=3
            or not path.name.startswith('test_stage2164_') or path.suffix!='.py'):
            raise ValueError('unregistered pure path')
    return roster


def execute(entry,out):
    roster=validate_entry(entry)
    if entry['role']=='tests':
        import pytest
        return int(pytest.main(['-q','--noconftest','-p','no:cacheprovider',
            '--basetemp='+str(Path(os.environ['TMPDIR'])/out.name),'--junitxml='+str(out/'junit.xml'),*roster]))
    from .stage2164_preflight import run
    run(out/'gate.json')
    return 0


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--entry',type=Path,required=True)
    args=parser.parse_args();out=args.entry.parent
    if (os.environ.get('Q121_STAGE2_PURE_OWNER')!='APPROVED_SERIAL_GUARD'
        or os.environ.get('PYTEST_DISABLE_PLUGIN_AUTOLOAD')!='1' or not sys.dont_write_bytecode):
        raise ValueError('use approved serial guard')
    base.COLD_BACKENDS.add('quantbt.backends.financial_observations')
    boundary=base.PureBoundary();code=1;error=None
    try:
        boundary.install()
        code=execute(json.loads(args.entry.read_bytes()),out)
    except BaseException as exc:
        error=type(exc).__name__+':'+str(exc);traceback.print_exc()
    finally:
        try:boundary.inspect_loaded(sys.modules)
        except base.PureViolation:code=1
        report=boundary.report()|dict(schema='quantbt.q121164.stage2.pure_boundary.v1',command_exit_code=code,error=error)
        if code!=0 or error is not None:report['status']='FAIL_RETAINED'
        with (out/'boundary.json').open('x') as stream:
            json.dump(report,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
    return 0 if report['status']=='PASS_PURE_BOUNDARY' else 1


if __name__=='__main__':raise SystemExit(main())
