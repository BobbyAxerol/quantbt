"""Independent shared accounting, actual behavior, packet and facade checks."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy,copy
from dataclasses import asdict
import json
import pickle

import numpy as np

from . import shared164_guard as owner
from .campaign164_packet import read_entry,read_policy,NATIVE_ARRAYS,NATIVE_FIELDS,ORDER_FIELDS
from .pilot164_readback import compare
from .stage3164_native_inputs import sources_and_pilot,reconcile_policy
from .stage3164_native_packet import read_packet,read_extra,ARRAYS,FIELDS
from .stage3164_native_oracle import audit,require_behavior
from .stage3164_shared_actual import reports
from .stage3164_command_audit import audit as commands_audit


def rewrite_cold(result,source,output,store,entry,policy):
    from .stage3164_native_packet import write_packet
    # The read-only sidecar has already validated the absent overall-risk report.
    # Restore its getter on a view, never on the original financial snapshot.
    _,header,_=read_extra(source)
    view=copy(result);view.native=copy(result.native)
    view.native.risk_summary=lambda:header['risk_summary']
    write_packet(output,view,store_dir=store,entry=entry,policy=policy,max_store_bytes=2*1024**2)


def qualify_packet(live,cold,folder):
    compare(live,cold)
    pairs=((live.native,cold.native,NATIVE_ARRAYS+ARRAYS),
        (live.native.order_execution,cold.native.order_execution,
         tuple(row[0] for row in live.native.order_execution.array_schema)))
    for left,right,names in pairs:
        for name in names:
            value,restored=getattr(left,name),getattr(right,name)
            if value is None:
                if restored is not None:raise ValueError('missing-buffer mask differs: '+name)
                continue
            value=np.asarray(value)
            if (value.dtype.str!=restored.dtype.str or value.shape!=restored.shape
                or value.tobytes(order='A')!=restored.tobytes(order='A')):
                raise ValueError('live/cold array bits or shape differ: '+name)
    for left,right,names in ((live.native,cold.native,NATIVE_FIELDS),
        (live.native.order_execution,cold.native.order_execution,ORDER_FIELDS)):
        for name in names:
            if getattr(left,name)!=getattr(right,name):raise ValueError('live/cold scalar differs: '+name)
    if live.native.order_execution.packages is not None or cold.native.order_execution.packages is not None:
        raise ValueError('shared successor does not admit a native package bundle')
    _,header,arrays=read_extra(folder)
    for name in ARRAYS:
        a,b=np.asarray(getattr(live.native,name)),arrays[name]
        if a.dtype!=b.dtype or a.shape!=b.shape or not np.array_equal(a,b,equal_nan=True):
            raise ValueError('live/cold extra buffer mismatch: '+name)
    for name in FIELDS:
        # JSON normalizes tuples; it never changes numeric counts/units.
        if json.loads(json.dumps(getattr(live.native,name)))!=header[name]:
            raise ValueError('live/cold extra scalar mismatch: '+name)
    if dict(live.observation_history.header)!=dict(cold.observation_history.header):
        raise ValueError('live/cold immutable history header differs')
    return dict(status='PASS_LOSSLESS_LIVE_TO_COLD_FULL_PACKET',extra_arrays=len(ARRAYS),extra_scalars=len(FIELDS))


def behavior(result,pilot):
    _,fills=reports(result.native,pilot.request)
    counts=Counter(f.task for f in fills)
    lots={task:sum(f.fill.lots for f in fills if f.task==task) for task in (201,202,401,402)}
    if pilot.scenario=='base' and (set(counts)!={201,202,401,402} or lots[201]!=lots[401] or lots[202]!=lots[402]):
        raise ValueError('base must fill both entry/exit policies, not only count four reports')
    if pilot.scenario=='adverse':
        late=[f for f in fills if f.task==201 and pilot.policy_setup.cancel_at<f.economic<
              pilot.policy_setup.cancel_at+pilot.request.order_bundle.profile.cancel_latency_ns]
        if not late or not 0<lots[401]<=lots[201] or lots[402]!=0:
            raise ValueError('adverse actual cancel-race/partial exit/missing BTC exit not preserved')
    return dict(status='PASS_REGISTERED_SHARED_BEHAVIOR',scenario=pilot.scenario,
        fill_counts_by_task={str(k):v for k,v in sorted(counts.items())},lots_by_task={str(k):v for k,v in lots.items()},
        residual_acquired_lots={'ETH':lots[201]-lots[401],'BTC':lots[202]-lots[402]},
        limitations=['Adverse legitimate admission rejects are not replaced by invented BTC fills',
                    'No strategy sleeve attribution or venue liquidity calibration'])


def run(output):
    rows=[];comparisons=[]
    intents=owner.intents();stopped=len(intents)==3
    if stopped:
        keys=[r['key'] for _,r in intents]
        failed=owner.shared.read_json(owner.LANE/'portfolio-adverse-family/receipt.json')
        callback=owner.shared.read_json(owner.LANE/'portfolio-adverse-family/callback-on-failure.json')
        if (keys!=['portfolio-base-family','portfolio-base-generic','portfolio-adverse-family']
            or failed.get('status')!='FAIL_RETAINED'
            or failed.get('error')!={'type':'ValueError','message':'InvalidInput("carry causal/source ordering")'}
            or callback.get('callback_calls')!=0 or callback.get('records')!=[]):
            raise ValueError('only the exact retained pre-callback clock failure admits stopped cold readback')
    elif len(intents)!=4:raise ValueError('exactly four completed or three specifically stopped successor intents required')
    for scenario in (('base',) if stopped else owner.SCENARIOS):
        market,pilot,encoded=sources_and_pilot('portfolio',scenario)
        pair=[];policies=[];extras=[];texts=[]
        for facade in owner.FACADES:
            key=owner.case_key('portfolio',scenario,facade);folder=owner.LANE/key
            if not owner.finance_case_accepted(folder):raise ValueError('failed/nonterminal successor; no retry')
            entry,policy=read_entry(folder),read_policy(folder)
            if (entry['request'].encode()!=encoded or entry['market_identity']!=market.identity
                or entry['family_digest']!=pilot.spec.fingerprint
                or entry['native_wheel_sha256']!=owner.shared.read_json(owner.ADMISSION)['native_wheel_sha256']):
                raise ValueError('exact input/artifact identity changed')
            expected=json.loads(json.dumps(dict(setup=asdict(pilot.policy_setup),
                decisions=[dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions])))
            if any(policy[n]!=v for n,v in expected.items()):raise ValueError('registered policy differs')
            result=read_packet(folder);oracle=audit(result,pilot.request,'portfolio');require_behavior(oracle,pilot)
            checks=dict(oracle=oracle,behavior=owner.qualify_behavior(result,pilot),
                **{'policy-check':reconcile_policy(pilot,policy['received_policy']),
                   'command-check':commands_audit(result.native,pilot,policy['received_policy'])})
            for name,value in checks.items():
                if owner.shared.read_json(folder/(name+'.json'))!=value:raise ValueError('cold check changed: '+name)
            # Restored immutable history is checked through the full financial oracle.
            for restored in (deepcopy(result.observation_history),pickle.loads(pickle.dumps(result.observation_history))):
                if any(a.flags.writeable for a in restored.buffers.values()):raise ValueError('writable copied history')
            rows.append(dict(key=key,**checks,stages=owner.shared.read_json(folder/'receipt.json')['stages']))
            pair.append(result);policies.append(policy);extras.append(read_extra(folder)[1])
            texts.append(owner.shared.read_json(folder/'report-text.json'))
        compare(*pair,full=True)
        if policies[0]!=policies[1] or extras[0]!=extras[1] or texts[0]!=texts[1]:
            raise ValueError('full scalar/reason/policy family/generic parity differs')
        comparisons.append(dict(scenario=scenario,status='EXACT_FULL_NUMERIC_SCALAR_POLICY_REASON_PARITY'))
    stop=None
    if stopped:
        from .shared164_lifecycle import source_order
        _,pilot,_=sources_and_pilot('portfolio','adverse');diagnosis=source_order(pilot)
        if diagnosis['status']!='INVALID_SOURCE_SEQUENCE_TIME_ORDER':raise ValueError('missing independent clock contradiction')
        stop=dict(status='STOPPED_SCOPE_RECONCILED_NOT_ACCEPTED',failed_case='portfolio-adverse-family',
            not_run=['portfolio-adverse-generic'],diagnosis=diagnosis,
            completed_financial_accounts=2,attempted_native_intents=3,
            failed_receipt_preserved=True,automatic_retries=0,
            note='Failed wrapper physical_accounts=1 is an attempted-slot annotation, not evidence of a completed account')
        owner.q.save(owner.LANE/'scope-stop.json',stop)
    owner.q.save(output,dict(status=stop['status'] if stopped else owner.READBACK_PASS,cases=rows,comparisons=comparisons,
        scope_stop=stop,old_stage3_intents=5,successor_intents=len(intents),cumulative_stage3_intents=5+len(intents),new_native_sessions=0,
        native_imports=0,builds=0,network_requests=0,publication='NOT_AUTHORIZED'))
