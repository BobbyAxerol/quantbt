"""Generate the additive typed owner-policy sidecar; frozen ABIs stay exact."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    value=json.loads((ROOT/'contracts/native_event_owned_execution_v1.json').read_text())
    assert value['schema']=='quantbt.native_event.owned_execution.v1' and value['version']==1
    assert len(value['code_columns'])==5 and len(value['value_columns'])==4
    fingerprint=hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()
    constants=dict(CODE_WIDTH=5,VALUE_WIDTH=4,ACCOUNT_OWNER=value['account_owner_code'],DEFAULT_LIMIT=value['default_limit'])
    for prefix,key in [('ROLE_','role_codes'),('TARGET_','target_basis_codes'),('FLAG_','flag_bits')]:
        constants.update((prefix+k,v) for k,v in value[key].items())
    py=('"""Generated from contracts/native_event_owned_execution_v1.json; do not edit."""\n'
        +f'OWNED_EXECUTION_FINGERPRINT = "{fingerprint}"\n'+f'OWNED_EXECUTION_SCHEMA = {value["schema"]!r}\n'
        +''.join(f'{key} = {number}\n' for key,number in constants.items()))
    rs=('//! Generated from contracts/native_event_owned_execution_v1.json; do not edit.\n'
        +f'pub const OWNED_EXECUTION_FINGERPRINT: &str =\n    "{fingerprint}";\n'
        +f'pub const OWNED_EXECUTION_SCHEMA: &str = "{value["schema"]}";\n'
        +''.join(f'pub const {key}: {"usize" if key in ("CODE_WIDTH","VALUE_WIDTH","DEFAULT_LIMIT") else "i64"} = {number};\n' for key,number in constants.items()))
    for path,content in [(ROOT/'src/quantbt/core/generated_owned_execution_contracts.py',py),
        (ROOT/'rust/crates/quantbt-domain/src/generated_owned_execution_contracts.rs',rs)]:
        if args.check:
            if path.read_text()!=content:raise SystemExit('stale owned execution bundle: '+str(path))
        else:
            if path.exists():
                if path.read_text()!=content:raise SystemExit('owned sidecar identity is immutable; add a version instead of overwriting')
            else:
                with path.open('x') as stream:stream.write(content)
if __name__=='__main__':main()
