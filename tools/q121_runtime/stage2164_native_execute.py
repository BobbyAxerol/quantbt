"""One gated public Stage2 session; persist all finance before its cold audit."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from . import qualify as q
from . import stage2164_native_guard as guard


def require_behavior(oracle,pilot):
    family,scenario=pilot.family,pilot.scenario
    required={('stat_arb_pair','base'):4,('stat_arb_pair','adverse'):3,
              ('cross_exchange','base'):4,('cross_exchange','adverse'):2}
    if oracle['original_fills']<required[family,scenario]:raise ValueError('registered traded branch was not exercised')
    if family=='stat_arb_pair':
        if oracle['accrued_interest_count']<=0:raise ValueError('borrow/accrual branch not exercised')
        if scenario=='base' and (oracle['principal_count'] or oracle['interest_count']):raise ValueError('base repayment incomplete')
        if scenario=='adverse' and oracle['principal_count']<=0:raise ValueError('adverse residual debt not preserved')
    else:
        inventories=[oracle['terminal_wallet_counts'].get(f'{a}/ETH',[0]*7)[0] for a in (0,1)]
        if scenario=='base' and inventories!=[100_000_000]*2:raise ValueError('actual entry inventory was not reversed')
        if scenario=='adverse' and not inventories[0]>100_000_000==inventories[1]:raise ValueError('adverse local residual/missing leg not exercised')


def run(family,scenario,facade):
    if os.environ.get('Q121_STAGE2_NATIVE_OWNER')!='APPROVED_SERIAL_GUARD':raise ValueError('Stage2 serial guard required')
    started=time.monotonic();key=guard.case_key(family,scenario,facade)
    from .stage2164_native_inputs import sources_and_pilot, RecordedPolicy
    from .campaign164_packet import write_packet,read_packet
    from .spot164_acceptance import report_text
    from .stage2164_native_oracle import audit
    market,daily,pilot,encoded=sources_and_pilot(family,scenario)
    grant=guard.validate_grant(guard.shared.read_json(guard.ADMISSION))
    candidate=guard.shared.read_json(q.ROOT/grant['native_candidate'])
    import _quantbt_native as native
    if (not Path(native.__file__).resolve().is_relative_to(guard.TARGET)
        or candidate['wheel_sha256']!=grant['native_wheel_sha256']
        or any(q.digest(guard.TARGET/n)!=sha for n,sha in candidate['files'].items())):
        raise ValueError('exact native origin/member custody required')
    from quantbt import QuantBTEndpoint
    from quantbt.core.financial_replay import native_financial_module
    if native_financial_module(pilot.request) is not native:raise ValueError('shared native financial owner differs')
    kwargs=dict(input_mode='strategy',backend='rust',accounting_backend='native_currency_v1')
    endpoint=(QuantBTEndpoint.arbitrage(family,pilot.spec,report_level='audit',**kwargs)
              if facade=='family' else QuantBTEndpoint.event_driven(profile='audit',**kwargs))
    recorded=RecordedPolicy(pilot)
    ledger=guard.LANE/'native-session-intents';ledger.mkdir(exist_ok=True)
    ordinal=guard.admit_session(ledger,key)
    output=guard.LANE/key;output.mkdir(exist_ok=False)
    entry=dict(key=key,family=family,scenario=scenario,facade=facade,request=encoded.decode(),
        request_sha256=sha256(encoded).hexdigest(),family_digest=pilot.spec.fingerprint,
        market_identity=market.identity,daily_identity=daily.identity,native_wheel_sha256=candidate['wheel_sha256'])
    policy_intent=dict(kind='NATIVE_PACKAGES_WITH_BOUNDED_RECEIVED_STATE_EXIT',setup=asdict(pilot.policy_setup),
        decisions=[dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions])
    q.save(output/'entry.json',entry);q.save(output/'policy-intent.json',policy_intent)
    # This debit precedes simulate/native account creation, including failures.
    q.save(ledger/f'{ordinal:02}.json',dict(key=key,output=str(output.relative_to(q.ROOT)),
        request_sha256=entry['request_sha256'],parent_entry_sha256=q.digest(Path(os.environ['Q121_SPOT_NATIVE_ENTRY']))))
    stages=dict(preparation_seconds=time.monotonic()-started)
    try:
        at=time.monotonic();result=endpoint.simulate(financial_request=pilot.request,strategy=recorded)
        stages['public_simulate_seconds']=time.monotonic()-at
        at=time.monotonic();policy=policy_intent|dict(actual_received_exit=recorded.audit())
        write_packet(output,result,store_dir=guard.LANE/'blobs',entry=entry,policy=policy,max_store_bytes=48*1024**2)
        q.save(output/'report-text.json',report_text(result.native.order_execution))
        q.save(output/'public-metadata.json',dict(result.metadata))
        stages['persist_full_finance_seconds']=time.monotonic()-at
        at=time.monotonic();oracle=audit(read_packet(output),pilot.request,family)
        q.save(output/'oracle.json',oracle);require_behavior(oracle,pilot)
        stages['cold_oracle_seconds']=time.monotonic()-at
        receipt=dict(status=guard.FINANCE_PASS,error=None)
    except Exception as error:
        q.save(output/'callback-on-failure.json',dict(calls=recorded.calls,exit=recorded.exit_record))
        receipt=dict(status='FAIL_RETAINED',error=dict(type=type(error).__name__,message=str(error)))
    receipt.update(stages=stages,seconds=time.monotonic()-started,new_native_sessions=1,
        cumulative_stage2_sessions=ordinal,physical_accounts=len(pilot.request.accounts),builds=0,network_requests=0,optimizer_attempts=0)
    q.save(output/'receipt.json',receipt);print(json.dumps(dict(key=key,**receipt),sort_keys=True),flush=True)
    return 0 if receipt['status']==guard.FINANCE_PASS else 1


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--family',choices=guard.FAMILIES,required=True)
    p.add_argument('--scenario',choices=guard.SCENARIOS,required=True);p.add_argument('--facade',choices=guard.FACADES,required=True)
    args=p.parse_args();return run(args.family,args.scenario,args.facade)


if __name__=='__main__':raise SystemExit(main())
