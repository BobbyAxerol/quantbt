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
    rust=('// Generated from contracts/native_event_close_ingress_v1.json; do not edit.\n'
        +f'pub const CLOSE_INGRESS_BUNDLE_FINGERPRINT: &str =\n    "{fingerprint}";\n'
        +'pub const CONTRACT_CODE: i64 = 5;\n'
        +'pub const CONTRACT_ID: &str = "event_lifecycle_v5_close_chronological";\n')
    for path,text in [(target,content),(ROOT/'rust/crates/quantbt-domain/src/generated_close_ingress_contracts.rs',rust)]:
        if args.check:
            if not path.exists() or path.read_text()!=text:raise SystemExit('stale close-ingress generated bundle: '+str(path))
        elif path.exists() and path.read_text()!=text:raise SystemExit('immutable close-ingress bundle changed; introduce a new version')
        else:path.write_text(text)
if __name__=='__main__':main()
