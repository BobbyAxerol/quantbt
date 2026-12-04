"""Cold source/output/accounting gate; never execute a new financial session."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

from quantbt.contracts._shared import canonical_json
from . import qualify as q
from .campaign164_calendar import SourceIndex, calendar
from .campaign164_facts import prepare
from .campaign164_preflight import inspect
from .campaign164_request import make_long_request
from .campaign164_combined_oracle import audit
from .campaign164_guard import ADMISSION, LANE, QUEUE
from .pilot164_packet import read
from .pilot164_readback import compare
from .traded164_control import make_control


def run(output):
    from .campaign164_packet import migrate_packet, read_packet, read_entry, read_policy
    from .campaign164_store import BlobStore
    started=time.monotonic()
    if output.exists():raise ValueError("fresh preflight receipt required")
    # Qualification must be on this exact source, not a historical green suite.
    tests=[]
    for path in sorted((QUEUE/"commands").glob("*/entry.json")):
        entry=json.loads(path.read_bytes())
        if entry["role"]=="tests":
            receipt=json.loads(path.with_name("receipt.json").read_bytes())
            if receipt["status"]=="PASS":tests.append((path.parent,entry))
    if not tests:raise ValueError("current pure qualification required")
    folder,unit=tests[-1]
    pins=json.loads((q.ROOT/unit["source_manifest"]).read_bytes())
    if any(q.digest(q.ROOT/n)!=d for n,d in pins.items()):raise ValueError("source changed after pure qualification")
    facts,market=prepare(q.ROOT)
    index=SourceIndex(facts);slots=calendar()
    source=inspect(facts)
    if source["source_checks"]!="PASS_SOURCE_ONLY" or source["complete_weekly_input_slots"]!=103:
        raise ValueError("full source/age preflight failed")
    views=[dict(campaign=s.identifier,view=index.view(s.decision)[0],permitted_identity=index.view(s.decision)[1]) for s in slots]
    migrated=[];old=LANE/"traded-financing"
    blobs=QUEUE/"blobs";blobs.mkdir(exist_ok=True)
    store=BlobStore(blobs,max_store_bytes=88*1024**2)
    for case in ("full","adverse"):
        for facade in ("family","generic"):
            key=case+"-"+facade;original=old/key;target=QUEUE/"old-control-migrations"/key
            entry=json.loads((original/"entry.json").read_bytes());policy=json.loads((original/"policy.json").read_bytes())
            request=make_control(facts,case)
            if canonical_json(request)!=entry["request"]:raise ValueError("old exact request differs under unchanged source subset")
            migrate_packet(original,target,blobs,max_store_bytes=88*1024**2)
            result=read_packet(target);compare(read(original),result,full=True)
            if read_entry(target)!=entry or read_policy(target)!=policy:raise ValueError("lossless entry/policy roundtrip differs")
            reconciliation=audit(result,request)
            if reconciliation!=json.loads((original/"oracle.json").read_bytes()):raise ValueError("consumer V2 changed prior accounting")
            migrated.append(dict(key=key,status="EXACT_ORIGINAL_PACKET_AND_ORACLE_PARITY",observations=reconciliation["observations_checked"]))
    requests={}
    for recipe in ("funding","basis","financed_carry"):
        for fee in ("0.0004","0.0008"):
            request=make_long_request(facts,recipe,fee=fee,index=index,slots=slots)
            encoded=canonical_json(request).encode()
            ref=store.put(encoded)
            if request.operations or request.product_bundle is not None:raise ValueError("unexpected external/product flow")
            requests[recipe+"-"+fee]=dict(request_sha256=hashlib.sha256(encoded).hexdigest(),raw_bytes=len(encoded),ref=ref,
                carry_events=len(request.carry_bundle.events),opportunities=len(request.order_bundle.opportunities),
                decision_times=len(request.order_bundle.decision_times),grid_rows=len(request.observation_plan.grid_times),
                maximum_orders=request.order_bundle.profile.maximum_orders)
    record=dict(status="PASS_LONG_SOURCE_OUTPUT_ACCOUNTING_PREFLIGHT",source_manifest=unit["source_manifest"],source_sha256=unit["source_sha256"],
        admission_sha256=q.digest(ADMISSION),unit_command=str(folder.relative_to(q.ROOT)),facts_identity=facts.source_identity,
        market_identity=market.identity,source_archives=len(market.sources),new_clock_views=views,weekly_slots=[asdict(s) for s in slots],
        source=source,old_control_parity=migrated,requests=requests,
        successful_clock_snapshot_bound=180732,successful_clock_cell_bound=1265124,
        output_forecast_not_guarantee=True,per_case_retained_forecast_bytes=16*1024**2,blob_store_ceiling_bytes=88*1024**2,
        preserved_nonblob_headroom_bytes=8*1024**2,retained_bytes_at_gate=q.retained_bytes(LANE),
        new_native_sessions=0,network_requests=0,optimizer_attempts=0,build_commands=0,seconds=time.monotonic()-started,
        claim="Source/new-clock coverage and complete old-packet parity, not realized long accounting or activity")
    if q.retained_bytes(LANE)+88*1024**2+8*1024**2>128*1024**2:
        # Already published blob bytes are counted once, not added again.
        nonblob=q.retained_bytes(LANE)-q.scratch_bytes(blobs)
        if nonblob+96*1024**2>128*1024**2:raise ValueError("nonblob/log headroom cannot admit declared blob ceiling")
    q.save(output,record)
    seal=QUEUE/"admission.json"
    q.save(seal,dict(status=record["status"],receipt=str(output.relative_to(q.ROOT)),receipt_sha256=q.digest(output),
        source_manifest=unit["source_manifest"],source_sha256=unit["source_sha256"],admission_sha256=q.digest(ADMISSION)))
    print(json.dumps({k:v for k,v in record.items() if k not in ("source","new_clock_views","weekly_slots","requests")},sort_keys=True))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);run(p.parse_args().output)
