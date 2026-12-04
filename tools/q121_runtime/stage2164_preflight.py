"""Persist four complete Stage 2 intents and cold evidence, without execution."""
from dataclasses import asdict
from hashlib import sha256
import json

from quantbt.contracts._shared import canonical_json

from . import qualify as q
from .campaign164_store import BlobStore
from .stage2164_facts import load_sources
from .stage2164_checks import inspect_pair
from .stage2164_pair import make_pair_pilot
from .stage2164_venue import make_venue_pilot, inspect_venue


def qualified_sources():
    from .stage2164_guard import PARENT, source_pins
    metadata={'src/quantbt_engine.egg-info/'+name for name in
              ('PKG-INFO','SOURCES.txt','dependency_links.txt','requires.txt','top_level.txt')}
    full={n:sha for n,sha in source_pins().items() if n.startswith(('src/','rust/'))}
    current={n:sha for n,sha in full.items() if n not in metadata}
    receipts={}
    for folder,prefix in (('observation-v2-native-build-01','rust/'),
                          ('observation-v2-native-regression-01','src/')):
        path=PARENT/folder/'source-pins.json';receipt_path=path.with_name('receipt.json')
        pins=json.loads(path.read_bytes())
        receipt=json.loads(receipt_path.read_bytes())
        if (receipt.get('status')!='PASS' or receipt.get('source_unchanged') is not True
            or receipt.get('source_pins_sha256')!=q.digest(path)
            or {n:sha for n,sha in pins.items() if n.startswith(prefix) and n not in metadata}
                != {n:sha for n,sha in current.items() if n.startswith(prefix)}):
            raise ValueError('qualified component source changed: '+prefix)
        receipts[folder]=q.digest(receipt_path)
    return dict(status='UNCHANGED_QUALIFIED_COMPONENT_SOURCES',files=len(current),receipt_sha256=receipts,
                generated_metadata_not_runtime_qualification={n:sha for n,sha in full.items() if n in metadata},
                new_tools='QUALIFIED_SEPARATELY_NOT_COVERED_BY_HISTORICAL_TEST_COUNTS')


def run(output):
    from .stage2164_packet import qualify_packets
    from .stage2164_wallet import qualify_wallets
    market,daily=load_sources(q.ROOT)
    store=BlobStore(output.parent/'requests',max_store_bytes=2*1024**2)
    rows=[]
    for family in ('stat_arb_pair','cross_exchange'):
        for scenario in ('base','adverse'):
            pilot=make_pair_pilot(market,scenario) if family=='stat_arb_pair' else make_venue_pilot(market,daily,scenario)
            checked=inspect_pair(market,pilot) if family=='stat_arb_pair' else inspect_venue(market,daily,pilot)
            if checked['status'] not in ('PASS_PAIR_PURE_NOT_EXECUTED','PASS_VENUE_PURE_NOT_EXECUTED'):
                raise ValueError('Stage2 request blocked: '+str(checked))
            encoded=canonical_json(pilot.request).encode()
            checked.update(request_ref=store.put(encoded),spec_ref=store.put(canonical_json(pilot.spec).encode()),
                policy_ref=store.put(canonical_json(pilot.policy_setup).encode()),
                decisions=[dict(view=asdict(view),fingerprint=digest) for view,digest in pilot.decisions])
            if sha256(store.get(checked['request_ref'])).hexdigest()!=checked['request_sha256']:
                raise ValueError('full request custody mismatch')
            rows.append(checked)
    artifact=q.ROOT/'.maturin/q121-16-4/attempt-001/native-wheel-observation-v2/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl'
    artifact_sha=q.digest(artifact)
    if artifact_sha!='0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c':
        raise ValueError('qualified wheel bytes changed')
    result=dict(schema='quantbt.q121164.stage2_pure_gate.v1',
        status='PASS_STAGE2_PURE_REQUEST_SOURCE_ORACLE_PACKET',requests=rows,
        market_custody_identity=market.identity,daily_custody_identity=daily.identity,
        source_pins=dict(market.pins)|dict(daily.pins),
        selected_okx_rows=[asdict(row) for row in daily.rows],
        hand_packets=qualify_packets(output.parent/'hand-packets'),hand_wallets=qualify_wallets(),
        qualified_wheel_sha256=artifact_sha,component_source_custody=qualified_sources(),
        conditional_eight_run_history_bytes=sum(row['conditional_history_numeric_bytes_bound'] for row in rows)*2,
        financial_accounting='NOT_RUN',native_imports=0,new_native_sessions=0,native_restorations=0,
        builds=0,network_requests=0,
        limitations=['Contract-only loading is not public runtime execution',
            'Hand oracle and hand packets do not certify native outputs',
            'Conditional capture bounds do not certify native clock completion',
            'Source prices are historical; delivery, credit, fees, risk and capacity are modeled',
            'Tie abstains before financial request; empty native package is unsupported',
            'Actual-output oracle and cold consumer must pass under separate native pilot grant'])
    q.save(output,result)
    return result
