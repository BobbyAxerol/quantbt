"""Versioned one-field modeled-source correction; old sealed requests unchanged."""
from dataclasses import replace
from hashlib import sha256
import json

from quantbt.contracts._shared import canonical_json

from .stage3164_native_inputs import sources_and_pilot as original
from .shared164_lifecycle import source_order

CLOCK_VERSION='modeled_source_sequence_v2'


def validate_sources(pilot):
    events=(*pilot.request.carry_bundle.events,*pilot.request.order_bundle.opportunities)
    seen=set();streams=set()
    for event in events:
        fields=(event.event_id,event.source_id,event.source_sequence,event.economic_at,
            event.available_at,event.received_at,event.microstep)
        if (any(type(v) is not int for v in fields) or event.event_id in seen
            or (event.source_id,event.source_sequence) in streams
            or not 0<event.event_id<1<<56 or not 0<event.source_id<1<<63
            or event.source_sequence<0 or event.microstep<0
            or not event.economic_at<=event.available_at<=event.received_at):
            raise ValueError('invalid/conflicting external event identity, source sequence or clock')
        seen.add(event.event_id);streams.add((event.source_id,event.source_sequence))
    proof=source_order(pilot)
    if proof['violations']:raise ValueError('retrograde external source order')
    return proof


def differences(left,right,path=()):
    if type(left) is not type(right):return [(path,left,right)]
    if isinstance(left,dict):
        if left.keys()!=right.keys():return [(path,left,right)]
        return [change for key in left for change in differences(left[key],right[key],path+(key,))]
    if isinstance(left,list):
        if len(left)!=len(right):return [(path,left,right)]
        return [change for i,(a,b) in enumerate(zip(left,right,strict=True)) for change in differences(a,b,path+(i,))]
    return [] if left==right else [(path,left,right)]


def prove_patch(old,new):
    before=json.loads(canonical_json(old.request));after=json.loads(canonical_json(new.request))
    index=next((i for i,e in enumerate(old.request.order_bundle.opportunities) if e.event_id==40001),None)
    expected=[] if old.scenario=='base' else [(('order_bundle','opportunities',index,'source_sequence'),40001,30000)]
    if (old.scenario not in ('base','adverse') or (old.scenario=='adverse' and index is None)
        or differences(before,after)!=expected or replace(new,request=old.request)!=old):
        raise ValueError('only the approved adverse source_sequence 40001->30000 may change')
    cutoff=old.policy_setup.cancel_at
    prefix=lambda p:[e for e in p.request.order_bundle.opportunities if e.available_at<=cutoff]
    if prefix(old)!=prefix(new):raise ValueError('available prefix changed')
    return dict(clock_contract=CLOCK_VERSION,changes=[dict(path=list(p),before=a,after=b) for p,a,b in expected],
        prefix_cutoff=cutoff,prefix_identity_unchanged=True,all_other_request_and_policy_fields_unchanged=True)


def amend(old):
    if old.family!='portfolio':raise ValueError('shared portfolio input only')
    if old.scenario=='base':new=old
    elif old.scenario=='adverse':
        quotes=old.request.order_bundle.opportunities
        target=[e for e in quotes if e.event_id==40001]
        if len(target)!=1 or target[0].source_sequence!=40001:
            raise ValueError('exact original adverse opportunity required, not a second amendment')
        revised=tuple(replace(e,source_sequence=30000) if e.event_id==40001 else e for e in quotes)
        new=replace(old,request=replace(old.request,order_bundle=replace(old.request.order_bundle,opportunities=revised)))
    else:raise ValueError('registered shared scenario required')
    prove_patch(old,new);validate_sources(new)
    return new


def corrected(family,scenario):
    market,old,encoded=original(family,scenario)
    if canonical_json(old.request).encode()!=encoded:raise ValueError('old input custody changed')
    new=amend(old)
    return market,new,canonical_json(new.request).encode()


def preflight(output):
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from . import clock164_guard as owner
    from .campaign164_store import BlobStore
    from .clock164_readback import reuse_base
    owner.validate_grant(owner.shared.read_json(owner.ADMISSION))
    owner.base.original.original_pure_gate()
    store=BlobStore(output.parent/'request-seals',max_store_bytes=2*1024**2);rows=[]
    for scenario in ('base','adverse'):
        market,old,encoded=original('portfolio',scenario);new=amend(old)
        FinancialExecutionRequestV1(financial=new.request).validate_components()
        revised=canonical_json(new.request).encode()
        rows.append(dict(scenario=scenario,original_request_sha256=sha256(encoded).hexdigest(),
            request_sha256=sha256(revised).hexdigest(),request_ref=store.put(revised),
            market_identity=market.identity,spec_sha256=new.spec.fingerprint,
            patch=prove_patch(old,new),source_order=validate_sources(new)))
    reuse=reuse_base()
    owner.q.save(output,dict(status=owner.PREFLIGHT_PASS,requests=rows,reused_base=reuse,
        old_intents=8,maximum_new_intents=2,maximum_cumulative_intents=10,
        retained_forecast_bytes=8*1024**2,new_native_sessions=0,native_imports=0,
        builds=0,network_requests=0))
