"""Original Stage3 seals and bounded received-policy evidence, no execution."""
from dataclasses import asdict
from hashlib import sha256
import json
from types import SimpleNamespace

from quantbt.contracts._shared import canonical_json

from .campaign164_store import BlobStore
from .spot164_facts import load_market
from .stage3164_facts import load_calendar
from .stage3164_calendar import make_calendar
from .stage3164_shared import make_shared
from . import stage3164_native_guard as guard


def original_gate():
    grant=guard.validate_grant(guard.shared.read_json(guard.ADMISSION))
    path=guard.ROOT/grant['pure_gate']
    if guard.q.digest(path)!=grant['pure_gate_sha256']:raise ValueError('original pure gate changed')
    return path,guard.shared.read_json(path)


def sources_and_pilot(family,scenario):
    path,gate=original_gate()
    if family not in guard.FAMILIES or scenario not in guard.SCENARIOS:raise ValueError('registered Stage3 case required')
    calendar=family=='calendar_spread'
    market=(load_calendar if calendar else load_market)(guard.ROOT)
    identity=gate['calendar_source_identity' if calendar else 'spot_source_identity']
    if market.identity!=identity:raise ValueError('original market custody identity differs')
    pilot=(make_calendar if calendar else make_shared)(market,scenario)
    rows=[r for r in gate['requests'] if (r['family'],r['scenario'])==(family,scenario)]
    if len(rows)!=1:raise ValueError('one complete original intent required')
    row=rows[0];store=BlobStore(path.parent/'requests',max_store_bytes=2*1024**2)
    encoded=canonical_json(pilot.request).encode()
    expected=((encoded,row['request_ref']),(canonical_json(pilot.spec).encode(),row['spec_ref']),
        (canonical_json(pilot.policy_setup).encode(),row['policy_ref']))
    decisions=json.loads(canonical_json([dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions]))
    if (sha256(encoded).hexdigest()!=row['request_sha256'] or pilot.spec.fingerprint!=row['spec_sha256']
        or any(raw!=store.get(ref) for raw,ref in expected) or decisions!=row['decisions']):
        raise ValueError('full original request/spec/policy/decision seal differs')
    return market,pilot,encoded


class RecordedPolicy:
    """Record only policy-relevant received contexts; native history stays full."""
    def __init__(self,pilot):
        self.policy=pilot.new_strategy();self.family=pilot.family;self.setup=pilot.policy_setup
        self.currencies=len(pilot.request.currencies);self.calls=0;self.records=[]

    def watching(self,at):
        p=self.policy;s=self.setup
        if at<s.entry_at:return False
        if self.family=='calendar_spread':
            return not p.entry_sent or (at<s.exit_at and not p.hedge_sent) or (
                at>=s.exit_at and (not p.close_near_sent or not p.close_far_sent))
        return not p.entry_sent or (at>=s.cancel_at and (not p.cancel_sent or
            at>=s.exit_at and not p.exit_sent))

    def on_order_event(self,context):
        self.calls+=1;record=None
        if self.watching(context.received_at):
            if len(self.records)>=128:raise ValueError('bounded received-policy capture exceeded; no truncation')
            record=dict(received_at=context.received_at,decision_id=context.decision_id,
                balances=[[context.known_balance_count(0,c,b) for b in range(7)] for c in range(self.currencies)],
                positions=[context.known_position_count(0,i) for i in range(2)] if self.family=='calendar_spread' else [])
            self.records.append(record)
        try:commands=self.policy.on_order_event(context)
        except Exception as error:
            if record is not None:record['error']=type(error).__name__+':'+str(error)
            raise
        if record is not None:record['commands']=[asdict(c) for c in commands]
        elif commands:raise ValueError('uncaptured actionable callback')
        return commands

    def snapshot(self):
        return dict(kind='BOUNDED_RECEIVED_INTENT_NOT_FINANCIAL_OWNER',callback_calls=self.calls,records=self.records)


def reconcile_policy(pilot,evidence):
    """Replay only Python intent decisions from saved received facts, not finance."""
    policy=pilot.new_strategy();records=evidence['records']
    if (type(evidence.get('callback_calls')) is not int or not 0<len(records)<=128
        or evidence['callback_calls']<len(records)):raise ValueError('bounded actual received contexts required')
    prior=-1;seen=set()
    for record in records:
        at=record['received_at'];balances=record['balances'];positions=record['positions']
        if record.get('error') or type(at) is not int or at<prior:raise ValueError('failed/unordered policy context')
        if record['decision_id'] in seen:raise ValueError('duplicate received decision identity')
        seen.add(record['decision_id']);prior=at
        if len(balances)!=len(pilot.request.currencies) or any(len(v)!=7 for v in balances):
            raise ValueError('received wallet roster differs')
        def balance(account,currency,bucket):
            if account!=0:raise ValueError('unexpected account')
            return balances[currency][bucket]
        def position(account,instrument):
            if account!=0:raise ValueError('unexpected account')
            return positions[instrument]
        context=SimpleNamespace(received_at=at,known_balance_count=balance,known_position_count=position)
        actual=[asdict(c) for c in policy.on_order_event(context)]
        if actual!=record['commands']:raise ValueError('saved command differs from received-state policy')
    required=(pilot.policy_setup.entry_at,pilot.policy_setup.exit_at)
    if pilot.family=='portfolio':required+=(pilot.policy_setup.cancel_at,)
    clocks={r['received_at'] for r in records}
    if not set(required)<=clocks:raise ValueError('registered entry/cancel/exit context missing')
    return dict(status='RECONCILED_RECEIVED_POLICY_ONLY',recorded_decisions=len(records),
        callback_calls=evidence['callback_calls'],commands=sum(len(r['commands']) for r in records),
        limits=['Received facts are replayed as supplied, not an independent account-state simulator',
            'Physical finance, report/fill causality and chronological history require the separate oracle'])
