"""Fresh pure/restore/one-account/cold successor child; no retries or builds."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import pickle
import sys
import traceback

from . import shared164_guard as owner


def preflight(output):
    from .campaign164_packet import read_entry,read_policy
    from .stage3164_native_inputs import sources_and_pilot,reconcile_policy
    from .stage3164_native_packet import read_packet
    from .stage3164_native_oracle import audit,require_behavior
    from .stage3164_command_audit import audit as commands_audit
    from .shared164_lifecycle import audit as lifecycle_audit
    from .shared164_readback import qualify_packet,rewrite_cold
    from .shared164_candidate import verified_members
    from .stage3164_packet import qualify_packets
    grant=owner.validate_grant(owner.shared.read_json(owner.ADMISSION))
    owner.original.original_pure_gate()
    tests=[p for p in (owner.LANE/'commands').glob('*/entry.json')
           if owner.shared.read_json(p)['role']=='tests' and (p.parent/'receipt.json').is_file()]
    if not tests:raise ValueError('preparation JUnit required')
    # The parent has already verified the latest exact-source PASS and JUnit.
    original=owner.shared.read_json(owner.original.PURE_GATE)
    rows=[]
    for scenario in owner.SCENARIOS:
        market,pilot,encoded=sources_and_pilot('portfolio',scenario)
        seal=next(r for r in original['requests'] if (r['family'],r['scenario'])==('portfolio',scenario))
        if owner.q.digest(owner.original.PURE_GATE)!=grant['pure_gate_sha256']:
            raise ValueError('original request gate changed')
        rows.append(dict(scenario=scenario,request_sha256=seal['request_sha256'],
            request_bytes=len(encoded),market_identity=market.identity,spec_sha256=pilot.spec.fingerprint,
            conditional_numeric_history_bound=seal['conditional_history_numeric_bytes_bound']))
    old=owner.original.LANE/'portfolio-base-family'
    entry,policy=read_entry(old),read_policy(old);result=read_packet(old)
    market,pilot,encoded=sources_and_pilot('portfolio','base')
    if entry['request'].encode()!=encoded:raise ValueError('historical packet/request mismatch')
    oracle=audit(result,pilot.request,'portfolio')
    lifecycle=lifecycle_audit(result,pilot)
    reconcile_policy(pilot,policy['received_policy']);commands_audit(result.native,pilot,policy['received_policy'])
    try:require_behavior(oracle,pilot)
    except ValueError:historical_behavior='FAIL_RETAINED_NOT_REPAIRED_BY_COLD_REPLAY'
    else:raise ValueError('historical behavior failure unexpectedly disappeared')
    rewritten=owner.SCRATCH/'preflight-rewrite'
    rewrite_cold(result,old,rewritten,owner.SCRATCH/'preflight-blobs',entry,policy)
    restored=read_packet(rewritten);packet=qualify_packet(result,restored,rewritten)
    for history in (deepcopy(restored.observation_history),pickle.loads(pickle.dumps(restored.observation_history))):
        if any(a.flags.writeable for a in history.buffers.values()):raise ValueError('copied history lost immutability')
        for array in history.buffers.values():
            try:array.setflags(write=True)
            except ValueError:continue
            raise ValueError('history write flag can be restored')
    if audit(restored,pilot.request,'portfolio')!=oracle:raise ValueError('cold roundtrip accounting differs')
    candidate=owner.shared.read_json(owner.ROOT/grant['native_candidate'])
    members=verified_members(owner.ROOT/candidate['wheel'])
    hand=qualify_packets(owner.SCRATCH/'hand-packets')
    owner.q.save(output,dict(status=owner.PREFLIGHT_PASS,requests=rows,
        historical_accounting=oracle,historical_behavior=historical_behavior,historical_lifecycle=lifecycle,packet=packet,
        wheel_record_members=len(members),hand_packets=hand['status'],
        incremental_forecast_bytes=grant['incremental_retained_forecast_bytes'],
        forecast_scope='16MiB_COMPRESSED_PACKETS_PLUS_SOURCE_COMMAND_JUNIT_CLEANUP_WITH_LIVE_HARD_CAP',
        uncompressed_history_bound_bytes=2*sum(r['conditional_numeric_history_bound'] for r in rows),
        new_native_sessions=0,native_imports=0,native_restorations=0,builds=0,network_requests=0))


def pure_run(args,*,runtime=owner,preparation=preflight,readback_fn=None):
    owner=runtime
    from . import spot164_pure as pure
    pure.COLD_BACKENDS={'quantbt.backends','quantbt.backends.financial_family_adapter','quantbt.backends.financial_observations'}
    boundary=pure.PureBoundary();code=1;error=None
    try:
        boundary.install()
        if args.role=='tests':
            import pytest
            code=int(pytest.main(['-q','--noconftest','-p','no:cacheprovider',
                '--basetemp='+str(args.basetemp),'--junitxml='+str(args.junit),*owner.roster()]))
        elif args.role=='preflight':preparation(args.output);code=0
        else:
            from .shared164_readback import run
            (run if readback_fn is None else readback_fn)(args.output);code=0
    except BaseException as exc:
        error=type(exc).__name__+':'+str(exc);traceback.print_exc()
    finally:
        try:boundary.inspect_loaded(sys.modules)
        except pure.PureViolation:code=1
        report=boundary.report()|dict(command_exit_code=code,error=error)
        if code!=0 or error is not None:report['status']='FAIL_RETAINED'
        owner.q.save(args.output.with_name('pure-boundary.json'),report)
    return 0 if report['status']=='PASS_PURE_BOUNDARY' else 1


def main(*,runtime=owner,preparation=preflight,readback_fn=None):
    owner=runtime
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role',choices=owner.ROLES,required=True);parser.add_argument('--output',type=Path)
    parser.add_argument('--basetemp',type=Path);parser.add_argument('--junit',type=Path)
    parser.add_argument('--scenario',choices=owner.SCENARIOS);parser.add_argument('--facade',choices=owner.FACADES)
    args=parser.parse_args()
    if (os.environ.get('Q121_SHARED_SUCCESSOR_OWNER')!='APPROVED_SERIAL_GUARD'
        or not sys.dont_write_bytecode or os.environ.get('PYTEST_DISABLE_PLUGIN_AUTOLOAD')!='1'):
        raise ValueError('fresh single-thread guarded successor child required')
    if args.role in ('tests','preflight'):
        return pure_run(args,runtime=owner,preparation=preparation,readback_fn=readback_fn)
    if args.role=='restore':
        from .shared164_candidate import restore
        print(json.dumps(restore(runtime=owner),sort_keys=True));return 0
    if args.role=='finance':
        from .stage3164_native_execute import run
        return run('portfolio',args.scenario,args.facade,owner=owner)
    return pure_run(args,runtime=owner,preparation=preparation,readback_fn=readback_fn)


if __name__=='__main__':raise SystemExit(main())
