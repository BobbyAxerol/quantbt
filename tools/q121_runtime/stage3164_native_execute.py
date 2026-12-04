"""Exactly one approved native session, full persistence before cold accounting."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from . import qualify as q,stage3164_native_guard as guard


def run(family,scenario,facade,*,owner=guard):
    guard=owner
    if os.environ.get('Q121_STAGE3_NATIVE_OWNER')!='APPROVED_SERIAL_GUARD':raise ValueError('Stage3 serial owner required')
    started=time.monotonic();key=guard.case_key(family,scenario,facade)
    from .stage3164_native_inputs import sources_and_pilot,RecordedPolicy,reconcile_policy
    from .stage3164_native_packet import write_packet,read_packet
    from .stage3164_native_oracle import audit,require_behavior
    from .stage3164_command_audit import audit as commands_audit
    from .spot164_acceptance import report_text
    sources=getattr(guard,'sources_and_pilot',sources_and_pilot)
    market,pilot,encoded=sources(family,scenario)
    grant=guard.validate_grant(guard.shared.read_json(guard.ADMISSION))
    candidate=guard.shared.read_json(q.ROOT/grant['native_candidate'])
    import _quantbt_native as native
    if (not Path(native.__file__).resolve().is_relative_to(guard.TARGET)
        or candidate['wheel_sha256']!=grant['native_wheel_sha256']
        or any(q.digest(guard.TARGET/n)!=sha for n,sha in candidate['files'].items())):
        raise ValueError('exact native module/member provenance required')
    from quantbt import QuantBTEndpoint
    from quantbt.core.financial_replay import native_financial_module
    if native_financial_module(pilot.request) is not native:raise ValueError('native financial authority differs')
    kwargs=dict(input_mode='strategy',backend='rust',accounting_backend='native_currency_v1')
    if facade=='generic':endpoint=QuantBTEndpoint.event_driven(profile='audit',**kwargs)
    elif family=='portfolio':endpoint=QuantBTEndpoint.portfolio(financial_family=pilot.spec,report_level='audit',**kwargs)
    else:endpoint=QuantBTEndpoint.arbitrage(family,pilot.spec,report_level='audit',**kwargs)
    recorded=RecordedPolicy(pilot)
    ledger=guard.LANE/'native-session-intents';ledger.mkdir(exist_ok=True)
    ordinal=guard.admit_session(ledger,key)
    output=guard.LANE/key;output.mkdir(exist_ok=False)
    entry=dict(key=key,family=family,scenario=scenario,facade=facade,request=encoded.decode(),
        request_sha256=sha256(encoded).hexdigest(),family_digest=pilot.spec.fingerprint,
        market_identity=market.identity,native_wheel_sha256=candidate['wheel_sha256'])
    intent=dict(kind='BOUNDED_RECEIVED_POLICY_WITH_NATIVE_FINANCIAL_AUTHORITY',setup=asdict(pilot.policy_setup),
        decisions=[dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions])
    q.save(output/'entry.json',entry);q.save(output/'policy-intent.json',intent)
    q.save(ledger/f'{ordinal:02}.json',dict(key=key,output=str(output.relative_to(q.ROOT)),
        request_sha256=entry['request_sha256'],parent_entry_sha256=q.digest(Path(os.environ['Q121_SPOT_NATIVE_ENTRY']))))
    stages=dict(preparation_seconds=time.monotonic()-started)
    try:
        at=time.monotonic();result=endpoint.simulate(financial_request=pilot.request,strategy=recorded)
        stages['public_simulate_seconds']=time.monotonic()-at
        at=time.monotonic();policy=intent|dict(received_policy=recorded.snapshot())
        write_packet(output,result,store_dir=guard.LANE/'blobs',entry=entry,policy=policy,max_store_bytes=32*1024**2)
        q.save(output/'report-text.json',report_text(result.native.order_execution))
        q.save(output/'public-metadata.json',dict(result.metadata))
        stages['persist_full_finance_seconds']=time.monotonic()-at
        at=time.monotonic();cold=read_packet(output)
        if hasattr(guard,'qualify_packet'):
            q.save(output/'packet-check.json',guard.qualify_packet(result,cold,output))
        oracle=audit(cold,pilot.request,family)
        q.save(output/'oracle.json',oracle)
        policy_check=reconcile_policy(pilot,policy['received_policy']);q.save(output/'policy-check.json',policy_check)
        q.save(output/'command-check.json',commands_audit(cold.native,pilot,policy['received_policy']))
        require_behavior(oracle,pilot)
        if hasattr(guard,'qualify_behavior'):
            q.save(output/'behavior.json',guard.qualify_behavior(cold,pilot))
        stages['cold_audit_seconds']=time.monotonic()-at
        receipt=dict(status=guard.FINANCE_PASS,error=None)
    except Exception as error:
        q.save(output/'callback-on-failure.json',recorded.snapshot())
        receipt=dict(status='FAIL_RETAINED',error=dict(type=type(error).__name__,message=str(error)))
    receipt.update(stages=stages,seconds=time.monotonic()-started,new_native_sessions=1,
        cumulative_stage3_sessions=getattr(guard,'ORIGINAL_SESSIONS',0)+ordinal,
        physical_accounts=1,builds=0,network_requests=0,optimizer_attempts=0)
    q.save(output/'receipt.json',receipt)
    print(json.dumps(dict(key=key,**receipt),sort_keys=True),flush=True)
    return 0 if receipt['status']==guard.FINANCE_PASS else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--family',choices=guard.FAMILIES,required=True)
    parser.add_argument('--scenario',choices=guard.SCENARIOS,required=True)
    parser.add_argument('--facade',choices=guard.FACADES,required=True)
    args=parser.parse_args();return run(args.family,args.scenario,args.facade)


if __name__=='__main__':raise SystemExit(main())
