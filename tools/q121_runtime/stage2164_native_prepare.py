"""Fail-sticky pure preparation for the separately approved eight native pilots."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import traceback
import xml.etree.ElementTree as ET

from . import spot164_pure as pure


def preflight(output):
    from . import qualify as q
    from . import stage2164_native_guard as guard
    from .stage2164_preflight import run
    from .stage2164_native_inputs import sources_and_pilot
    current=run(output.parent/'full-source-gate.json')
    grant=guard.validate_grant(guard.shared.read_json(guard.ADMISSION))
    rows=[]
    for family in guard.FAMILIES:
        for scenario in guard.SCENARIOS:
            market,daily,pilot,encoded=sources_and_pilot(family,scenario)
            rows.append(dict(family=family,scenario=scenario,request_bytes=len(encoded),
                request_sha256=sha256(encoded).hexdigest(),spec_sha256=pilot.spec.fingerprint))
    total=current['conditional_eight_run_history_bytes']
    if total!=37_597_816:raise ValueError('frozen conditional eight-history bound changed')
    # Include every semantic group. Non-history amounts are forecasts checked
    # by live whole-phase and content-store ceilings, not assumed compression.
    forecast=dict(history_numeric_conditional=total,native_order_package_arrays=2*1024**2,
        headers_callback_reason_metadata=512*1024,requests_and_hand_packets=1024**2,
        source_test_command_oracle_cleanup_receipts=6*1024**2)
    if sum(forecast.values())>grant['incremental_retained_forecast_bytes']:
        raise ValueError('complete output forecast exceeds owner admission')
    tests=[]
    for entry_path in (guard.LANE/'commands').glob('*/entry.json'):
        entry=guard.shared.read_json(entry_path)
        if entry['role']=='tests':tests.append((entry['ordinal'],entry_path.parent/'junit.xml'))
    if not tests:raise ValueError('actual current preparation JUnit required')
    cases=list(ET.parse(max(tests)[1]).getroot().iter('testcase'))
    counts={name:sum(name in c.get('classname','') for c in cases) for name in
        ('test_stage2164_loan_actual','test_stage2164_reports','test_stage2164_native_oracle')}
    if any(value==0 for value in counts.values()):raise ValueError('required actual-shaped oracle tests absent')
    artifact=guard.shared.candidate(grant,guard.source_pins(),staged=False)
    q.save(output,dict(status=guard.PREFLIGHT_PASS,requests=rows,
        conditional_numeric_history_bytes=total,complete_group_forecast=forecast,
        incremental_forecast_bytes=sum(forecast.values()),forecast_limit=grant['incremental_retained_forecast_bytes'],
        forecast_scope='CONDITIONAL_HISTORY_BOUND_AND_OTHER_GROUP_FORECAST_WITH_LIVE_HARD_GUARDS_NOT_COMPRESSION_PROOF',
        actual_shaped_oracle_test_counts=counts,native_artifacts=artifact,
        full_source_gate_sha256=q.digest(output.parent/'full-source-gate.json'),
        new_native_sessions=0,native_imports=0,native_restorations=0,builds=0,network_requests=0))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--role',choices=('tests','preflight'),required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--basetemp',type=Path);p.add_argument('--junit',type=Path)
    args=p.parse_args()
    if os.environ.get('Q121_STAGE2_NATIVE_OWNER')!='APPROVED_SERIAL_GUARD':raise ValueError('serial Stage2 owner required')
    pure.COLD_BACKENDS.add('quantbt.backends.financial_observations')
    boundary=pure.PureBoundary();code=1;error=None
    try:
        boundary.install()
        if args.role=='tests':
            import pytest
            from .stage2164_native_guard import roster
            code=int(pytest.main(['-q','--noconftest','-p','no:cacheprovider',
                '--basetemp='+str(args.basetemp),'--junitxml='+str(args.junit),*roster()]))
        else:preflight(args.output);code=0
    except BaseException as exc:
        error=type(exc).__name__+':'+str(exc);traceback.print_exc()
    finally:
        try:boundary.inspect_loaded(sys.modules)
        except pure.PureViolation:code=1
        report=boundary.report()|dict(command_exit_code=code,error=error)
        if code!=0 or error is not None:report['status']='FAIL_RETAINED'
        with args.output.with_name('pure-boundary.json').open('x') as stream:
            json.dump(report,stream,sort_keys=True,indent=2,allow_nan=False)
    return 0 if report['status']=='PASS_PURE_BOUNDARY' else 1


if __name__=='__main__':raise SystemExit(main())
