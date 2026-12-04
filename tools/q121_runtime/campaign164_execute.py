"""One prepared immutable source, nine fresh native owners, no financial retry."""
import gc
import hashlib
import json
import os
from pathlib import Path
import resource
import time

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import canonical_json
from . import qualify as q
from .campaign164_calendar import SourceIndex, calendar
from .campaign164_facts import prepare
from .campaign164_guard import ADMISSION, LANE, QUEUE, resources
from .campaign164_policy import LongWeeklyPolicy
from .campaign164_request import make_long_request
from .campaign164_combined_oracle import audit as audit_loan
from .family164_oracle import audit as audit_market
from .pilot164_request import family_spec


def progress(key, status, started):
    path=QUEUE/f"active-{key}-{status}.tmp"
    q.save(path,dict(key=key,status=status,started_monotonic=started))
    os.replace(path,QUEUE/"active.json")


def policy_record(policy):
    return dict(recipe=policy.recipe,views=policy.views,decisions=policy.decisions,
        commands=[(at,campaign,leg,canonical_json(command)) for at,campaign,leg,command in policy.commands])


def main():
    from .campaign164_packet import write_packet, read_packet
    from .campaign164_store import BlobStore, json_bytes
    if os.environ.get("Q121_LONG_OWNER")!="APPROVED_SERIAL_GUARD":raise ValueError("use serial long guard")
    grant=json.loads(ADMISSION.read_bytes());seal=json.loads((QUEUE/"admission.json").read_bytes())
    if (seal["status"]!="PASS_LONG_SOURCE_OUTPUT_ACCOUNTING_PREFLIGHT" or seal["admission_sha256"]!=q.digest(ADMISSION)
            or q.digest(q.ROOT/seal["receipt"])!=seal["receipt_sha256"]):raise ValueError("long preflight missing or changed")
    current=Path(os.environ["Q121_LONG_SOURCE_MANIFEST"])
    if q.digest(current)!=seal["source_sha256"]:raise ValueError("current source differs from qualified preflight")
    pins=json.loads(current.read_bytes())
    gate=json.loads((q.ROOT/seal["receipt"]).read_bytes())
    import _quantbt_native
    target=LANE/"scratch/observation-v2-import"
    if not Path(_quantbt_native.__file__).resolve().is_relative_to(target):raise ValueError("wrong native origin")
    ledger=QUEUE/"native-session-intents";ledger.mkdir(exist_ok=False)
    started=time.monotonic();facts,market=prepare(q.ROOT);index=SourceIndex(facts);slots=calendar()
    if facts.source_identity!=gate["facts_identity"] or market.identity!=gate["market_identity"]:raise ValueError("source custody differs")
    source_seconds=time.monotonic()-started
    blobs=QUEUE/"blobs";maximum=gate["blob_store_ceiling_bytes"]
    store=BlobStore(blobs,max_store_bytes=maximum)
    cache={}
    print(json.dumps(dict(event="SOURCE_PREPARED_ONCE",seconds=source_seconds,archives=len(market.sources))),flush=True)
    for ordinal,key in enumerate(grant["cases"],1):
        if any(q.digest(q.ROOT/n)!=value for n,value in pins.items()):
            raise ValueError("source invalidated before next native mutation")
        recipe,facade,fee_key=key.split("-");fee="0.0004" if fee_key=="00004" else "0.0008"
        begin=time.monotonic();progress(key,"RUNNING",begin)
        resources(grant,forecast=True)
        if q.retained_bytes(LANE)+grant["per_session_retained_forecast_bytes"]>grant["maximum_retained_bytes"]:
            raise ValueError("per-session retained forecast cannot fit")
        pair=recipe,fee
        if pair not in cache:
            request=make_long_request(facts,recipe,fee=fee,index=index,slots=slots)
            encoded=canonical_json(request).encode();identity=hashlib.sha256(encoded).hexdigest()
            if gate["requests"][recipe+"-"+fee]["request_sha256"]!=identity:raise ValueError("registered request changed")
            ref=store.put(encoded)
            cache[pair]=(request,encoded,identity,ref)
        request,encoded,identity,request_ref=cache[pair]
        family={"funding":"funding","basis":"basis","financed_carry":"spot_perp_cash_carry"}[recipe]
        binding=family_spec(request,family)
        kwargs=dict(input_mode="strategy",backend="rust",accounting_backend="native_currency_v1")
        endpoint=(QuantBTEndpoint.arbitrage(family,binding,report_level="audit",**kwargs) if facade=="family"
            else QuantBTEndpoint.event_driven(profile="audit",**kwargs))
        policy=LongWeeklyPolicy(index,recipe,slots)
        folder=QUEUE/"finance"/key;folder.mkdir(parents=True,exist_ok=False)
        # Input custody is sealed before consuming a native execution slot.
        q.save(folder/"input.json",dict(key=key,recipe=recipe,facade=facade,fee=fee,request_ref=request_ref,request_sha256=identity,
            family_digest=binding.fingerprint,facts_identity=facts.source_identity,native_wheel_sha256=grant["native_wheel_sha256"]))
        q.save(ledger/f"{ordinal:02}.json",dict(key=key,output=str(folder.relative_to(q.ROOT)),request_sha256=identity))
        stages={};error=None;result=None
        try:
            at=time.monotonic();result=endpoint.simulate(financial_request=request,strategy=policy)
            stages["public_simulate_seconds"]=time.monotonic()-at
            at=time.monotonic()
            entry=dict(key=key,recipe=recipe,facade=facade,fee=fee,request=encoded.decode(),facts_identity=facts.source_identity,
                family_digest=binding.fingerprint,native_wheel_sha256=grant["native_wheel_sha256"])
            write_packet(folder,result,store_dir=blobs,entry=entry,policy=policy_record(policy),max_store_bytes=maximum)
            stages["packet_seconds"]=time.monotonic()-at
            at=time.monotonic();cold=read_packet(folder)
            oracle=audit_loan(cold,request,fee_rate=fee) if recipe=="financed_carry" else audit_market(cold,request,fee_rate=fee)
            stages["cold_oracle_seconds"]=time.monotonic()-at
            q.save(folder/"oracle.json",oracle)
            if time.monotonic()-begin>grant["maximum_session_seconds"]:raise ValueError("session elapsed guard")
            resources(grant)
        except Exception as exc:
            error=dict(type=type(exc).__name__,message=str(exc))
            # Keep the observed strategy and any callback-native partial, never
            # call execution again to reconstruct missing financial output.
            try:
                ref=store.put(json_bytes(policy_record(policy)))
                q.save(folder/"failure-policy.json",dict(policy_ref=ref))
            except Exception as persistence_error:
                error["policy_persistence_error"]=dict(type=type(persistence_error).__name__,message=str(persistence_error))
            partial=getattr(exc,"quantbt_financial_partial",None)
            if partial is not None:
                try:
                    from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
                    write_packet(folder/"partial",adapt_native_financial_result(request,partial),store_dir=blobs,
                        entry=dict(request=encoded.decode(),key=key,partial=True),policy=policy_record(policy),max_store_bytes=maximum)
                except Exception as persistence_error:
                    error["partial_persistence_error"]=dict(type=type(persistence_error).__name__,message=str(persistence_error))
        receipt=dict(status="PASS_LONG_ACCOUNTING" if error is None else "FAIL_RETAINED",error=error,
            seconds=time.monotonic()-begin,stages=stages,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            new_native_sessions=1,cumulative_long_sessions=ordinal,old_pilot_or_controls_repeated=0)
        q.save(folder/"receipt.json",receipt);progress(key,"PASS" if error is None else "FAIL_RETAINED",begin)
        print(json.dumps(dict(key=key,**receipt),sort_keys=True),flush=True)
        if error is not None:return 1
        del result,cold,policy,endpoint;gc.collect()
    q.save(QUEUE/"finance-complete.json",dict(status="NINE_FINANCIAL_RUNS_ACCOUNTING_PASS_READBACK_PENDING",
        sessions=len(grant["cases"]),source_preparation_seconds=source_seconds,seconds=time.monotonic()-started,
        network_requests=0,optimizer_attempts=0,build_commands=0))
    return 0


if __name__=="__main__":raise SystemExit(main())
