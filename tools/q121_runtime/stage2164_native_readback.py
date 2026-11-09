"""Fresh cold consumer of saved Stage2 packets; never calls a financial engine."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import time

from . import qualify as q
from . import stage2164_native_guard as guard
from .campaign164_packet import read_packet,read_entry,read_policy
from .pilot164_readback import compare
from .stage2164_native_inputs import sources_and_pilot
from .stage2164_native_oracle import audit
from .stage2164_native_execute import require_behavior
from .stage2164_native_recovery import oracle_path


def run(output):
    started=time.monotonic();rows=[];comparisons=[];pins={}
    intents=sorted((guard.LANE/'native-session-intents').glob('*.json'))
    if len(intents)!=8:raise ValueError('exactly eight complete Stage2 intents required')
    for family in guard.FAMILIES:
        for scenario in guard.SCENARIOS:
            market,daily,pilot,encoded=sources_and_pilot(family,scenario)
            results=[];policies=[];texts=[]
            for facade in guard.FACADES:
                key=guard.case_key(family,scenario,facade);folder=guard.LANE/key
                receipt=guard.shared.read_json(folder/'receipt.json')
                if not guard.finance_case_accepted(folder):raise ValueError('all eight sessions must be independently reconciled')
                entry,policy=read_entry(folder),read_policy(folder)
                if entry['request'].encode()!=encoded:raise ValueError('saved complete request differs')
                expected=json.loads(json.dumps(dict(setup=asdict(pilot.policy_setup),
                    decisions=[dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions])))
                if policy['setup']!=expected['setup'] or policy['decisions']!=expected['decisions']:
                    raise ValueError('saved policy/decision intent differs')
                result=read_packet(folder);oracle=audit(result,pilot.request,family)
                if oracle!=guard.shared.read_json(oracle_path(folder)):raise ValueError('cold original-buffer oracle changed')
                require_behavior(oracle,pilot)
                rows.append(dict(key=key,reconciliation=oracle,stages=receipt['stages'],
                    original_finance_status=receipt['status'],oracle_path=str(oracle_path(folder).relative_to(q.ROOT))))
                results.append(result);policies.append(policy);texts.append(guard.shared.read_json(folder/'report-text.json'))
                pins.update({str(p.relative_to(q.ROOT)):q.digest(p) for p in folder.rglob('*') if p.is_file()})
            compare(*results,full=True)
            if policies[0]!=policies[1] or texts[0]!=texts[1]:raise ValueError('family/generic actual policy or reason text differs')
            comparisons.append(dict(family=family,scenario=scenario,result='EXACT_FULL_NUMERIC_POLICY_REASON_PARITY'))
    pins.update({str(p.relative_to(q.ROOT)):q.digest(p) for p in (guard.LANE/'blobs').iterdir() if p.is_file()})
    result=dict(status=guard.READBACK_PASS,cases=rows,comparisons=comparisons,pins=pins,new_native_sessions=0,
        network_requests=0,builds=0,seconds=time.monotonic()-started,
        limitations=['Short hybrid modeled pilots, not long-run alpha evidence or observed venue calibration',
            'Native owns finance; bounded Python callbacks own exit intents, not a Rust-only strategy claim'])
    q.save(output,result);print(json.dumps(dict(status=result['status'],cases=len(rows),comparisons=len(comparisons),seconds=result['seconds'])))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    run(p.parse_args().output)


if __name__=='__main__':main()
