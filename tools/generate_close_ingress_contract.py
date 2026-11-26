"""Generate the additive close-ingress Python bundle; never rewrite V2/V3/V4."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    value=json.loads((ROOT/'contracts/native_event_close_ingress_v1.json').read_text())
    if (value['contract_id'],value['contract_code'],value['contract_version'])!=('event_lifecycle_v5_close_chronological',5,5):
        raise ValueError('close ingress cannot redefine its immutable identity')
    fingerprint=hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()
    content=('"""Generated from contracts/native_event_close_ingress_v1.json; do not edit."""\n\n'
        +f'CLOSE_INGRESS_BUNDLE_FINGERPRINT = "{fingerprint}"\n'
        +f'CLOSE_INGRESS_CLOCK_SPEC_JSON = {json.dumps(value,sort_keys=True)!r}\n')
    target=ROOT/'src/quantbt/core/generated_close_ingress_contracts.py'
    if args.check:
        if target.read_text()!=content:raise SystemExit('stale close-ingress generated bundle')
    else:target.write_text(content)
if __name__=='__main__':main()
