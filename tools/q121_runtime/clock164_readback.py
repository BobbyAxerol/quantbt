"""Reconcile reused base and fresh adverse without executing any account."""
from dataclasses import asdict
import json

from . import clock164_guard as owner
from .clock164_inputs import corrected
from .campaign164_packet import read_entry,read_policy
from .stage3164_native_inputs import reconcile_policy
from .stage3164_native_oracle import audit,require_behavior
from .stage3164_native_packet import read_packet,read_extra
from .stage3164_command_audit import audit as commands_audit
from .pilot164_readback import compare


def audit_pair(lane,scenario):
    market,pilot,encoded=corrected('portfolio',scenario)
    results=[];policies=[];headers=[];texts=[];rows=[]
    for facade in owner.FACADES:
        folder=lane/f'portfolio-{scenario}-{facade}'
        if not owner.finance_case_accepted(folder):raise ValueError('completed passing account required')
        entry,policy=read_entry(folder),read_policy(folder)
        if (entry['request'].encode()!=encoded or entry['market_identity']!=market.identity
            or entry['family_digest']!=pilot.spec.fingerprint
            or entry['native_wheel_sha256']!=owner.shared.read_json(owner.ADMISSION)['native_wheel_sha256']):
            raise ValueError('exact saved request/spec/source/native identity differs')
        expected=json.loads(json.dumps(dict(setup=asdict(pilot.policy_setup),
            decisions=[dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions])))
        if any(policy[n]!=v for n,v in expected.items()):raise ValueError('saved policy/decision differs')
        result=read_packet(folder);oracle=audit(result,pilot.request,'portfolio');require_behavior(oracle,pilot)
        checks=dict(oracle=oracle,behavior=owner.qualify_behavior(result,pilot),
            **{'policy-check':reconcile_policy(pilot,policy['received_policy']),
               'command-check':commands_audit(result.native,pilot,policy['received_policy'])})
        from .clock164_recovery import checks_path
        certified=checks_path(folder)
        for name,value in checks.items():
            if owner.shared.read_json(certified/(name+'.json'))!=value:raise ValueError('cold audit changed: '+name)
        if owner.shared.read_json(folder/'packet-check.json')['status']!='PASS_LOSSLESS_LIVE_TO_COLD_FULL_PACKET':
            raise ValueError('original live-to-cold packet proof missing')
        if any(a.flags.writeable for a in result.observation_history.buffers.values()):
            raise ValueError('cold history lost immutability')
        rows.append(dict(key=folder.name,**checks,request_sha256=entry['request_sha256'],
            reused=lane==owner.base.LANE));results.append(result);policies.append(policy)
        headers.append(read_extra(folder)[1]);texts.append(owner.shared.read_json(folder/'report-text.json'))
    compare(*results,full=True)
    if policies[0]!=policies[1] or headers[0]!=headers[1] or texts[0]!=texts[1]:
        raise ValueError('full facade policy/scalar/reason parity differs')
    return dict(status='PASS_FULL_SHARED_ACCOUNTING_BEHAVIOR_AND_FACADE_PARITY',
        scenario=scenario,cases=rows,full_facade_comparisons=1,new_native_sessions=0)


def reuse_base():return audit_pair(owner.base.LANE,'base')


def diagnose_failure(output):
    from .family164_oracle import _array
    folder=owner.LANE/'portfolio-adverse-family'
    failure=owner.shared.read_json(folder/'receipt.json')
    if (failure.get('status')!='FAIL_RETAINED' or failure.get('error')!={
        'type':'AssertionError','message':'shared fill differs from bounded callback identity/side'}):
        raise ValueError('only the exact retained oracle failure admits diagnostic readback')
    market,pilot,encoded=corrected('portfolio','adverse');entry=read_entry(folder)
    if entry['request'].encode()!=encoded:raise ValueError('failed packet input changed')
    result=read_packet(folder);order=result.native.order_execution
    ids=_array(order,'report_ids',6,kind='iu');codes=_array(order,'report_codes',2,kind='iu')
    times=_array(order,'report_times',3,kind='i');lots=_array(order,'report_fill_delta_lots',kind='i')
    sides=_array(order,'report_sides',kind='i');keys=_array(order,'report_keys',2,kind='iu')
    rows=[dict(report_id=int(row[0]),order_id=int(row[1]),task_id=int(row[2]),command_id=int(row[3]),
        revision=int(row[4]),symbol=int(keys[i,0]),side=int(sides[i]),fill_lots=int(lots[i]),
        economic_at=int(times[i,0]),available_at=int(times[i,1]),received_at=int(times[i,2]))
        for i,row in enumerate(ids) if int(codes[i,0])==3]
    status='STOPPED_SCOPE_RECONCILED_NOT_ACCEPTED'
    stop=dict(status=status,financial_result_saved=True,independent_accounting='NOT_CERTIFIED',
        raw_fill_reports=rows,original_fill_count=order.original_fill_count,
        native_reported_nav=result.native.nav,market_identity=market.identity,
        request_sha256=entry['request_sha256'],cancel_requested_at=pilot.policy_setup.cancel_at,
        cancel_effective_at=pilot.policy_setup.cancel_at+pilot.request.order_bundle.profile.cancel_latency_ns,
        old_intents=8,new_intents=1,cumulative_stage3_intents=9,
        not_run=['portfolio-adverse-generic'],native_sessions_in_readback=0,
        limitation='Raw saved facts and source diagnosis only; no accounting or adverse acceptance PASS')
    owner.q.save(owner.LANE/'scope-stop.json',stop)
    owner.q.save(output,dict(status=status,diagnosis=stop,base_reuse=reuse_base(),
        new_native_sessions=0,native_imports=0,builds=0,network_requests=0))


def run(output):
    if len(owner.intents())==1:return diagnose_failure(output)
    if len(owner.intents())!=2:raise ValueError('exactly two new adverse intents required')
    base=reuse_base();adverse=audit_pair(owner.LANE,'adverse')
    owner.q.save(output,dict(status=owner.READBACK_PASS,base=base,adverse=adverse,
        old_intents=8,new_adverse_intents=2,cumulative_stage3_intents=10,
        newly_completed_accounts=2,reused_accounts=2,full_facade_comparisons=2,
        new_native_sessions=0,native_imports=0,builds=0,network_requests=0,
        limitations=['Short real-price/modeled-execution shared-account conformance only',
            'No whole-guide acceptance, observed calibration, or positive-PnL gate',
            'All earlier failures retain their original dispositions']))
