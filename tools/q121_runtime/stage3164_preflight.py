"""Seal Stage3 sources/full intents and hand witnesses without execution."""
from dataclasses import asdict
from hashlib import sha256

from quantbt.contracts._shared import canonical_json

from . import qualify as q
from .campaign164_store import BlobStore
from .spot164_facts import load_market
from .stage3164_facts import load_calendar
from .stage3164_calendar import make_calendar
from .stage3164_shared import make_shared
from .stage3164_checks import inspect
from .stage3164_goldens import qualify
from .stage2164_preflight import qualified_sources


def run(output):
    from .stage3164_packet import qualify_packets
    dated,spot=load_calendar(q.ROOT),load_market(q.ROOT)
    store=BlobStore(output.parent/'requests',max_store_bytes=2*1024**2)
    rows=[]
    for market,builder in ((dated,make_calendar),(spot,make_shared)):
        for scenario in ('base','adverse'):
            pilot=builder(market,scenario);row=inspect(market,pilot)
            row.update(request_ref=store.put(canonical_json(pilot.request).encode()),
                spec_ref=store.put(canonical_json(pilot.spec).encode()),
                policy_ref=store.put(canonical_json(pilot.policy_setup).encode()),
                decisions=[dict(view=asdict(v),fingerprint=d) for v,d in pilot.decisions])
            if sha256(store.get(row['request_ref'])).hexdigest()!=row['request_sha256']:
                raise ValueError('full Stage3 request digest differs')
            rows.append(row)
    artifact=q.ROOT/'.maturin/q121-16-4/attempt-001/native-wheel-observation-v2/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl'
    if q.digest(artifact)!='0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c':
        raise ValueError('qualified exact native wheel changed')
    result=dict(schema='quantbt.q121164.stage3_pure_gate.v1',status='PASS_STAGE3_PURE_REQUEST_SOURCE_ORACLE_PACKET',
        requests=rows,source_pins=dict(dated.pins)|dict(spot.pins),
        calendar_source_identity=dated.identity,spot_source_identity=spot.identity,
        actual_calendar_expiries=[asdict(d) for d in dated.definitions],
        common_eligible_source_hours=len(set(dated.rows[dated.definitions[0].name])&set(dated.rows[dated.definitions[1].name])),
        hand_oracles=qualify(),hand_packets=qualify_packets(output.parent/'hand-packets'),
        component_source_custody=qualified_sources(),qualified_wheel_sha256=q.digest(artifact),
        financial_accounting='NOT_RUN',new_native_sessions=0,native_imports=0,native_restorations=0,builds=0,network_requests=0,
        limitations=['Pure binding/hand goldens do not certify actual native execution, accounting or complete capture',
            'Calendar pre-expiry only: no real historical fixing/publication/payment or three-cycle acceptance',
            'Execution capacity, risk, fees, credit and data-availability clocks explicitly modeled',
            'Shared composition is one new physical account, not combined standalone equity histories',
            'Sparse calendar NAV does not certify continuous maintenance coverage',
            'Separate native-pilot approval remains mandatory; Q121-16.4 open'])
    q.save(output,result)
    return result
