"""Case-specific source admission; caller integers and labels confer no rights."""
import ast
from dataclasses import dataclass, replace
import hashlib
from pathlib import Path

from ..campaign164_store import BlobStore, json_bytes, json_object, read_file
from .actual_counts import CaseCounts, derive
from .actual_domains import plan_for
from .wire_schema import Layout, WHEEL_SHA256, need

ROOT = Path(__file__).resolve().parents[3]
PRIOR = ROOT / '.maturin/q121-16-5/attempt-001/checkpoint-inventory-read-01'
INVENTORY_SHA = 'baf27b7a7a42b6e24a0ce3ad1a456eb6f9d1169224735bcb184e97f41e1f66f8'
CASES = ('W0-BASE', 'W0-COMPETE', 'W0-GAP', 'W1-BASE', 'W1-COMPETE', 'W1-GAP')


def digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def metadata_literal_limit(root=ROOT):
    """Audit literal branches of the two pinned metadata dictionaries.

    Nonliteral values in this fixed input domain are enum/profile strings,
    currency:0, decimal quantums, an SHA256 fingerprint or bounded capability
    names. No user callback, arbitrary JSON risk config or instrument alias is
    admitted into this result metadata.
    """
    result=[]
    for name, function in (
        ('financial_replay_adapter.py', 'adapt_native_financial_result'),
        ('financial_order_adapter.py', 'run_native_financial_orders')):
        tree=ast.parse((root/'src/quantbt/backends'/name).read_text())
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==function)
        dictionaries=[n for n in ast.walk(node) if isinstance(n,ast.Dict) and any(
            isinstance(k,ast.Constant) and k.value=='engine_id' for k in n.keys)]
        need(len(dictionaries)==1, 'single declared metadata dictionary')
        values=[len(n.value.encode()) for n in ast.walk(dictionaries[0])
                if isinstance(n,ast.Constant) and type(n.value) is str]
        result.extend(values)
    maximum=max(result)
    need(maximum<=128, 'metadata literal outside registered fixed domain')
    return maximum


def bounded_plan(counts, root=ROOT):
    metadata_literal_limit(root)
    plan=plan_for(counts,root)
    # Tighten only a proved fixed-request string domain, not emitted values or caps.
    fields=tuple((name, replace(node,maximum=128) if node.kind=='str' else node)
                 for name,node in plan.metadata.fields)
    return replace(plan,metadata=replace(plan.metadata,fields=fields))


def inventory(case_id):
    need(case_id in CASES, 'registered source case')
    path=PRIOR/'read/result.json'; raw=read_file(path.parent,path.name,256*1024)
    need(hashlib.sha256(raw).hexdigest()==INVENTORY_SHA, 'authenticated inventory manifest')
    manifest=json_object(raw)
    rows=[r for r in manifest['cases'] if r['case_id']==case_id]
    need(len(rows)==1 and len(manifest['cases'])==6, 'exact inventory case roster')
    value=json_object(BlobStore(PRIOR/'blobs').get(rows[0]['inventory_ref']))
    need(value['case_id']==case_id, 'inventory case identity')
    return value,rows[0]['inventory_ref']['raw_sha256']


@dataclass(frozen=True, slots=True)
class ActualAdmission:
    case_id: str
    descriptor_sha256: str
    inventory_sha256: str
    capture_plan_sha256: str
    artifact_sha256: str = WHEEL_SHA256

    def verify_descriptor(self, descriptor):
        need(type(self) is ActualAdmission, 'exact admission type')
        value,sha=inventory(self.case_id)
        counts=derive(value); plan=bounded_plan(counts)
        need(self.artifact_sha256==WHEEL_SHA256 and self.inventory_sha256==sha
             and self.descriptor_sha256==value['lowered_descriptor_sha256']==digest(descriptor)
             and self.capture_plan_sha256==plan.identity
             and plan.preflight()['status']=='DECLARED_WIRE_DOMAIN_FITS', 'source admission binding')
        need(descriptor.get('execution_readiness')=='HELD_ACTUAL_FX_OUTPUT_BOUND'
             and len(descriptor['liquidity'])==value['source_events']
             and len(descriptor['fx'])==counts.carry_rows, 'fixed descriptor domain')
        need(all(e['received_at']==e['available_at'] and e['microstep']==0 for e in descriptor['liquidity'])
             and all(e['received_at']==e['available_at'] and e['microstep']==0
                     and e['kind'] in {'fx','fx_invalidate'} and e['payload'][0]==1 and not e['fees']
                     for e in descriptor['fx']), 'fixed scheduler/FX input conditions')
        need(descriptor['slots']==value['slots'], 'slot dispositions unchanged')
        return plan


def source_admission(case_id):
    value,sha=inventory(case_id)
    plan=bounded_plan(derive(value))
    need(plan.preflight()['status']=='DECLARED_WIRE_DOMAIN_FITS', 'finite complete case wire bound')
    return ActualAdmission(case_id,value['lowered_descriptor_sha256'],sha,plan.identity)


def control_plan(descriptor):
    from .request import controls
    tasks=json_object((ROOT/'docs/upgrades/q121-16-5/limited_pilot_task_manifest.json').read_bytes())
    need(any(digest(d)==digest(descriptor) for d in controls(tasks)), 'exact registered synthetic control')
    c=len(descriptor['slots']); b=len(descriptor['liquidity'])
    keys={(s,p) for e in descriptor['liquidity'] for s,p,_ in e['levels']}
    depth=len({p for s,p in keys if s==-1}); f=c*depth; r=2*c+f
    need(depth<=61, 'control staging bound')
    return bounded_plan(CaseCounts(c,f,r,2*c+f,4*c+3*f,0,len(keys),3*b+8+3*c+r,3*b+8+3*c+r,depth+1))


def restore_descriptor(value):
    """Recreate the declared immutable FX sequences after lossless JSON decode."""
    need(type(value) is dict and type(value.get('fx')) is list, 'saved descriptor mapping')
    result=dict(value)
    result['fx']=[dict(row,payload=tuple(row['payload']),causes=tuple(row.get('causes',())),
                       fees=tuple(row.get('fees',()))) for row in value['fx']]
    need(digest(result)==digest(value), 'restored descriptor logical identity')
    return result
