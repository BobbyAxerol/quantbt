"""Cold saved-output accounting and full facade parity, with zero new sessions."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import time

from . import qualify as q,stage3164_native_guard as guard
from .campaign164_packet import read_entry,read_policy
from .stage3164_native_packet import read_packet,read_extra
from .stage3164_native_inputs import sources_and_pilot,reconcile_policy
from .stage3164_native_oracle import audit,require_behavior
from .stage3164_command_audit import audit as commands_audit
from .pilot164_readback import compare
from .stage3164_native_recovery import checks_path


def run(output):
    started=time.monotonic();rows=[];comparisons=[];pins={}
    intents=sorted((guard.LANE/'native-session-intents').glob('*.json'))
    if len(intents)!=8:raise ValueError('exactly eight completed Stage3 intents required')
    for family in guard.FAMILIES:
        for scenario in guard.SCENARIOS:
            market,pilot,encoded=sources_and_pilot(family,scenario)
            results=[];policies=[];texts=[];headers=[]
            for facade in guard.FACADES:
                key=guard.case_key(family,scenario,facade);folder=guard.LANE/key
                receipt=guard.shared.read_json(folder/'receipt.json')
                if not guard.finance_case_accepted(folder):raise ValueError('all eight original accounts must reconcile; no retries')
                checks=checks_path(folder)
                entry,policy=read_entry(folder),read_policy(folder)
                if (entry['request'].encode()!=encoded or entry['market_identity']!=market.identity
                    or entry['family_digest']!=pilot.spec.fingerprint):raise ValueError('original request/source/spec differs')
                expected=json.loads(json.dumps(dict(setup=asdict(pilot.policy_setup),
                    decisions=[dict(view=asdict(v),fingerprint=f) for v,f in pilot.decisions])))
                if any(policy[n]!=v for n,v in expected.items()):raise ValueError('saved policy/decision intent differs')
                result=read_packet(folder);oracle=audit(result,pilot.request,family);require_behavior(oracle,pilot)
                policy_check=reconcile_policy(pilot,policy['received_policy'])
                command_check=commands_audit(result.native,pilot,policy['received_policy'])
                if oracle!=guard.shared.read_json(checks/'oracle.json') or policy_check!=guard.shared.read_json(checks/'policy-check.json'):
                    raise ValueError('cold accounting/policy result changed')
                if command_check!=guard.shared.read_json(checks/'command-check.json'):raise ValueError('cold command lineage changed')
                rows.append(dict(key=key,reconciliation=oracle,policy=policy_check,commands=command_check,stages=receipt['stages']))
                results.append(result);policies.append(policy);headers.append(read_extra(folder)[1])
                texts.append(guard.shared.read_json(folder/'report-text.json'))
                pins.update({str(p.relative_to(q.ROOT)):q.digest(p) for p in folder.rglob('*') if p.is_file()})
            compare(*results,full=True)
            if policies[0]!=policies[1] or texts[0]!=texts[1] or headers[0]!=headers[1]:
                raise ValueError('family/generic received policy, native scalar/product or reason parity differs')
            comparisons.append(dict(family=family,scenario=scenario,result='EXACT_FULL_NUMERIC_PRODUCT_POLICY_REASON_PARITY'))
    pins.update({str(p.relative_to(q.ROOT)):q.digest(p) for p in (guard.LANE/'blobs').iterdir() if p.is_file()})
    result=dict(status=guard.READBACK_PASS,cases=rows,comparisons=comparisons,pins=pins,new_native_sessions=0,
        native_imports=0,network_requests=0,builds=0,seconds=time.monotonic()-started,
        limitations=['Short hybrid pre-expiry/shared-account conformance, not observed liquidity calibration or alpha edge',
            'No through-expiry/three-cycle or continuous-maintenance claim',
            'Python owns bounded received-state intents; native owns all financial execution'])
    q.save(output,result)
    print(json.dumps(dict(status=result['status'],cases=len(rows),comparisons=len(comparisons),seconds=result['seconds'])))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    run(parser.parse_args().output)


if __name__=='__main__':main()
