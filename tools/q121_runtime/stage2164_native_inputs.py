"""Exact old Stage2 request/spec/policy custody, with no financial execution."""
from dataclasses import asdict
from hashlib import sha256
import json

from quantbt.contracts._shared import canonical_json

from .campaign164_store import BlobStore
from .stage2164_facts import load_sources
from .stage2164_pair import make_pair_pilot
from .stage2164_venue import make_venue_pilot
from . import stage2164_native_guard as guard


def original_gate():
    grant=guard.validate_grant(guard.shared.read_json(guard.ADMISSION))
    path=guard.ROOT/grant['pure_gate']
    if guard.q.digest(path)!=grant['pure_gate_sha256']:raise ValueError('sealed pure gate changed')
    return path,guard.shared.read_json(path)


def sealed_pilot(market,daily,family,scenario):
    path,gate=original_gate()
    rows=[r for r in gate['requests'] if (r['family'],r['scenario'])==(family,scenario)]
    if len(rows)!=1:raise ValueError('one exact originally sealed case required')
    if market.identity!=gate['market_custody_identity'] or daily.identity!=gate['daily_custody_identity']:
        raise ValueError('retained market/daily source identity changed')
    pilot=make_pair_pilot(market,scenario) if family=='stat_arb_pair' else make_venue_pilot(market,daily,scenario)
    row=rows[0];store=BlobStore(path.parent/'requests',max_store_bytes=2*1024**2)
    encoded=canonical_json(pilot.request).encode()
    expected=((encoded,row['request_ref']),
              (canonical_json(pilot.spec).encode(),row['spec_ref']),
              (canonical_json(pilot.policy_setup).encode(),row['policy_ref']))
    # Normalize JSON containers, never values or lexical request/spec/policy bytes.
    decisions=json.loads(canonical_json([dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions]))
    if (sha256(encoded).hexdigest()!=row['request_sha256'] or pilot.spec.fingerprint!=row['spec_sha256']
        or any(raw!=store.get(ref) for raw,ref in expected) or decisions!=row['decisions']):
        raise ValueError('full request/spec/policy/decision seal differs')
    return pilot,encoded


def sources_and_pilot(family,scenario):
    market,daily=load_sources(guard.ROOT)
    pilot,encoded=sealed_pilot(market,daily,family,scenario)
    return market,daily,pilot,encoded


class RecordedPolicy:
    """Audit only bounded received state at the existing policy decision clock."""
    def __init__(self,pilot):
        self.policy=pilot.new_strategy();self.setup=pilot.policy_setup
        self.accounts=pilot.request.accounts;self.currencies=len(pilot.request.currencies)
        self.calls=0;self.exit_record=None

    def on_order_event(self,context):
        self.calls+=1
        at=context.received_at
        record=None
        if at==self.setup.decision_at and self.exit_record is None:
            record=dict(received_at=at,decision_id=context.decision_id,
                balances=[(a,c,tuple(context.known_balance_count(a,c,b) for b in range(7)))
                          for a in self.accounts for c in range(self.currencies)])
        commands=self.policy.on_order_event(context)
        if record is not None:
            record['commands']=[asdict(command) for command in commands];self.exit_record=record
        return commands

    def audit(self):
        if self.exit_record is None:raise ValueError('explicit exit decision not observed')
        return dict(callback_calls=self.calls,exit=self.exit_record,kind='RECEIVED_STATE_BOUNDED_EXIT_NOT_ACCOUNT_OWNER')
