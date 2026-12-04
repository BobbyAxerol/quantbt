"""Reconcile retained finite-pilot buffers; never execute another account."""
import argparse
from dataclasses import replace
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import resource
import time

import numpy as np

from quantbt.contracts._shared import canonical_json
from .collection164_http import save
from .family164_oracle import audit
from .owner import runtime_owner
from .pilot164_financing import audit as audit_loan
from .pilot164_inputs import prepare
from .pilot164_packet import read
from .pilot164_policy import EXIT
from .pilot164_request import make_request, family_spec

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001"
TERMINAL = ("balance_keys","balance_counts","position_keys","position_lots",
    "position_basis","position_realized_counts","transfer_claims","capital_flows")


def equal_arrays(a, b):
    if set(a) != set(b):
        raise AssertionError("numeric buffer keys differ")
    for key in a:
        if a[key].dtype != b[key].dtype or not np.array_equal(a[key],b[key],equal_nan=True):
            raise AssertionError(f"numeric buffer differs: {key}")


def history_prefix(buffers, cutoff):
    times = buffers["clocks"][:,0]
    if not np.all(times[:-1] <= times[1:]):
        raise AssertionError("history must be chronological")
    count = int(np.searchsorted(times,cutoff,side="left"))
    result = {}
    for name,arr in buffers.items():
        group = name.split("_",1)[0]
        offset = group+"_offsets"
        if name.endswith("_offsets"):
            result[name] = arr[:count+1]
        elif offset in buffers:
            result[name] = arr[:int(buffers[offset][count])]
        else:
            result[name] = arr[:count]
    return result


def reconstruct(facts, config):
    if config["variant"] == "future_mutation":
        facts = replace(facts,perpetual=tuple((t,str(Decimal(o)+10),str(Decimal(c)+10))
            if t>=EXIT else (t,o,c) for t,o,c in facts.perpetual),
            source_identity=hashlib.sha256((facts.source_identity+":declared_exit_price_plus10").encode()).hexdigest())
    request = make_request(facts,config["recipe"],fee=config["fee"],retention=config["retention"],
        capacity_fraction=Decimal("0.5") if config["variant"]=="partial" else Decimal(1))
    if config["variant"] == "capacity_reject":
        request = replace(request,carry_bundle=replace(request.carry_bundle,events=tuple(
            replace(e,payload=e.payload[:4]+(500*100_000_000,)+e.payload[5:])
            if e.kind=="borrow_terms" else e for e in request.carry_bundle.events)))
    return facts,request


def compare(a,b, *, full=False):
    equal_arrays({n:getattr(a.native,n) for n in TERMINAL},{n:getattr(b.native,n) for n in TERMINAL})
    for field in ("nav","status","lifecycle_status","carry_pending_events","carry_rejected","carry_shortfalls","carry_outstanding"):
        if getattr(a.native,field) != getattr(b.native,field):
            raise AssertionError("terminal financial disposition differs: "+field)
    for field in ("original_fill_count","correction_count","order_count","report_count","rejected_count"):
        if getattr(a.native.order_execution,field) != getattr(b.native.order_execution,field):
            raise AssertionError("order disposition differs: "+field)
    equal_arrays(a.observation_history.buffers,b.observation_history.buffers)
    if full:
        for group in ("native","orders","packages"):
            x = a.native if group=="native" else a.native.order_execution
            y = b.native if group=="native" else b.native.order_execution
            if group=="packages": x,y=x.packages,y.packages
            if (x is None) != (y is None):raise AssertionError("package presence differs")
            if x is not None:
                equal_arrays({k:v for k,v in vars(x).items() if isinstance(v,np.ndarray)},
                    {k:v for k,v in vars(y).items() if isinstance(v,np.ndarray)})


def run(output):
    if output.exists():raise ValueError("fresh cold receipt path required")
    started=time.monotonic();facts=prepare(ROOT);rows=[];results={};policies={};pins={}
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for name in ("pilot164_readback.py","pilot164_financing.py","family164_oracle.py"):
        path=ROOT/"tools/q121_runtime"/name
        pins[str(path.relative_to(ROOT))]=sha(path)
    for path in sorted((LANE/"native-session-intents").glob("*.json")):
        intent=json.loads(path.read_bytes());folder=ROOT/intent["output"]
        for member in (path,*sorted(folder.glob("*"))):
            if member.is_file():pins[str(member.relative_to(ROOT))]=sha(member)
        entry=json.loads((folder/"entry.json").read_bytes());config=entry["configuration"]
        receipt=json.loads((folder/"receipt.json").read_bytes())
        if (entry["key"]!=intent["key"] or receipt["status"]!="FINANCIAL_COMPLETED_AUDIT_PENDING"
                or not receipt["source_unchanged"]):
            raise AssertionError("prior financial execution not completed")
        if any(sha(ROOT/name)!=digest for name,digest in entry["source_pins"].items()):
            raise AssertionError("financial source/admission changed")
        actual_facts,request=reconstruct(facts,config)
        family={"funding":"funding","basis":"basis","financed_carry":"spot_perp_cash_carry"}[config["recipe"]]
        encoded=canonical_json(request)
        if (entry["request"]!=encoded or hashlib.sha256(encoded.encode()).hexdigest()!=intent["request_sha256"]
                or entry["facts_identity"]!=actual_facts.source_identity
                or entry["family_digest"]!=family_spec(request,family).fingerprint):
            raise AssertionError("exact reconstructed request/source/family identity differs")
        result=read(folder);results[intent["key"]]=result
        policies[intent["key"]]=json.loads((folder/"policy.json").read_bytes())
        if config["retention"]!="audit":
            reconciliation=dict(status="MATCHED_TO_INDEPENDENTLY_AUDITED_BASELINE_NOT_SEPARATE_FILL_ORACLE")
        elif config["recipe"]=="financed_carry":
            reconciliation=audit_loan(result,request,rejected=config["variant"]=="capacity_reject")
        else:
            reconciliation=audit(result,request,fee_rate=config["fee"])
        rows.append(dict(key=intent["key"],session_and_persist_seconds=receipt["seconds"],peak_rss_bytes=receipt["peak_rss_bytes"],
            fills=result.native.order_execution.original_fill_count,nav=result.native.nav,
            observations=len(result.observation_history.buffers["nav"]),reconciliation=reconciliation))
    comparisons=[]
    for recipe,variant in (("funding","base"),("basis","base"),("financed_carry","base"),
            ("funding","partial"),("financed_carry","capacity_reject")):
        a,b=(f"{recipe}-{facade}-00004-audit-{variant}" for facade in ("family","generic"))
        compare(results[a],results[b],full=True)
        if policies[a]!=policies[b]:raise AssertionError("family/generic received policy differs")
        comparisons.append(dict(kind="EXACT_FAMILY_GENERIC_BUFFERS_AND_POLICY",a=a,b=b))
    base="funding-family-00004-audit-base"
    for level in ("score","compact"):
        key=f"funding-family-00004-{level}-base"
        compare(results[base],results[key])
        if policies[base]!=policies[key]:raise AssertionError("retention changed received policy")
        comparisons.append(dict(kind="RETENTION_FINANCE_OBSERVATION_PARITY",a=base,b=key))
    mutated="funding-family-00004-audit-future_mutation"
    equal_arrays(history_prefix(results[base].observation_history.buffers,EXIT),
        history_prefix(results[mutated].observation_history.buffers,EXIT))
    if policies[base]["view"]!=policies[mutated]["view"]:
        raise AssertionError("future mutation changed permitted decision facts")
    for key in ("commands","decisions"):
        if [r for r in policies[base][key] if r[0]<EXIT]!=[r for r in policies[mutated][key] if r[0]<EXIT]:
            raise AssertionError("future mutation changed earlier policy feedback")
    if results[base].native.nav==results[mutated].native.nav:
        raise AssertionError("registered suffix mutation lacks a positive financial control")
    comparisons.append(dict(kind="EXIT_PRICE_MUTATION_STRICT_PREFIX_ONLY",cutoff_exclusive=EXIT))
    by_key={row["key"]:row["reconciliation"] for row in rows}
    stressed="funding-family-00008-audit-base"
    ordinary,extra=by_key[base],by_key[stressed]
    if (extra["fees_quote_count"]!=2*ordinary["fees_quote_count"]
            or ordinary["terminal_quote_count"]-extra["terminal_quote_count"]!=ordinary["fees_quote_count"]
            or extra["funding_quote_count"]!=ordinary["funding_quote_count"]
            or extra["realized_perp_quote_count"]!=ordinary["realized_perp_quote_count"]):
        raise AssertionError("fixed-fill fee-stress accounting identity differs")
    comparisons.append(dict(kind="FIXED_FILL_DOUBLE_FEE_IDENTITY",a=base,b=stressed))
    if not all(sha(ROOT/n)==digest for n,digest in pins.items()):raise AssertionError("cold input custody changed")
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    if peak>2*1024**3:raise AssertionError("cold readback RSS cap")
    record=dict(status="PASS_BOUNDED_FINITE_PILOT_READBACK",cases=rows,comparisons=comparisons,
        native_sessions_reused=len(rows),new_native_sessions=0,new_network_requests=0,optimizer_attempts=0,
        original_financial_seconds=sum(r["session_and_persist_seconds"] for r in rows),cold_seconds=time.monotonic()-started,
        timing_scope="simulate/policy/packet_persistence; excludes interpreter/import/source preparation; not isolated kernel timing",
        cold_peak_rss_bytes=peak,pins=pins,
        limitations=["Inactive basis and financed basis have no traded hedge coverage in this week.",
            "No long campaign, observed execution/calibration or whole-phase certificate.",
            "Mutation covers registered exit-price suffix, not arbitrary future funding/labels."])
    output.mkdir();save(output/"receipt.json",record)
    print(json.dumps({k:v for k,v in record.items() if k not in ("cases","comparisons","pins")}))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",required=True)
    args=parser.parse_args()
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="q121-16-4-pilot-readback",command=[args.output]):
        run(LANE/args.output)


if __name__=="__main__":main()
