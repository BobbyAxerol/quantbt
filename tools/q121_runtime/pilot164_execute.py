"""One guarded admitted native session; never retry an existing pilot case."""
import argparse
from dataclasses import replace
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import canonical_json

from .collection164_http import save
from .owner import runtime_owner
from .pilot164_inputs import prepare
from .pilot164_policy import WeeklyPolicy, EXIT
from .pilot164_request import make_request, family_spec
from .pilot164_packet import write
from .qualify import retained_bytes

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe",choices=("funding","basis","financed_carry"),required=True)
    parser.add_argument("--facade",choices=("family","generic"),required=True)
    parser.add_argument("--fee",choices=("0.0004","0.0008"),default="0.0004")
    parser.add_argument("--retention",choices=("audit","score","compact"),default="audit")
    parser.add_argument("--variant",choices=("base","partial","future_mutation","capacity_reject"),default="base")
    args = parser.parse_args()
    grant_path = ROOT/"docs/upgrades/q121-16-4/pilot_admission.json"
    grant = json.loads(grant_path.read_bytes())
    if grant["status"] != "OWNER_APPROVED":
        raise ValueError("owner financial admission required")
    key = "-".join((args.recipe,args.facade,args.fee.replace(".",""),args.retention,args.variant))
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="q121-16-4-financial-pilot",command=sys.argv):
        ledger = LANE/"native-session-intents";ledger.mkdir(exist_ok=True)
        prior = [json.loads(p.read_bytes()) for p in sorted(ledger.glob("*.json"))]
        if len(prior) >= grant["maximum_native_sessions_including_failed"] or any(p["key"] == key for p in prior):
            raise ValueError("pilot session budget exhausted or duplicate case;no retry")
        used = 0.
        for p in prior:
            receipt = ROOT/p["output"]/"receipt.json"
            if not receipt.exists():
                raise ValueError("unknown prior session cost;not resumable")
            old = json.loads(receipt.read_bytes())
            if old["status"] != "FINANCIAL_COMPLETED_AUDIT_PENDING":
                raise ValueError("prior failed session needs explicit review;no automatic continuation")
            used += old["seconds"]
        fs = os.statvfs(ROOT)
        available = next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))
        if (used >= grant["maximum_queue_seconds"] or fs.f_bavail*fs.f_frsize < grant["minimum_disk_reserve_bytes"]+grant["incremental_peak_forecast_bytes"]
                or fs.f_favail < 10000 or available < grant["minimum_available_ram_bytes"] or retained_bytes(LANE) > grant["maximum_retained_bytes"]):
            raise ValueError("pilot resource admission failed")
        candidate = ROOT/".maturin/q121-16-3/attempt-001/native-candidate-v5.json"
        spec = json.loads(candidate.read_bytes());wheel = ROOT/spec["wheel"]
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != grant["native_wheel_sha256"]:
            raise ValueError("exact qualified native wheel required")
        import _quantbt_native
        target = ROOT/".maturin/q121-16-3/attempt-001/scratch/native-import-v5"
        if not Path(_quantbt_native.__file__).resolve().is_relative_to(target):
            raise ValueError("wrong native module origin")
        for name,digest in spec["files"].items():
            if hashlib.sha256((target/name).read_bytes()).hexdigest() != digest:
                raise ValueError("native staging differs from exact qualified members")
        facts = prepare(ROOT)
        if args.variant == "future_mutation":
            facts = replace(facts,perpetual=tuple((t,str(Decimal(o)+10),str(Decimal(c)+10)) if t>=EXIT else (t,o,c) for t,o,c in facts.perpetual),
                source_identity=hashlib.sha256((facts.source_identity+":declared_exit_price_plus10").encode()).hexdigest())
        request = make_request(facts,args.recipe,fee=args.fee,retention=args.retention,
            capacity_fraction=Decimal("0.5") if args.variant == "partial" else Decimal(1))
        if args.variant == "capacity_reject":
            if args.recipe != "financed_carry":raise ValueError("capacity control requires financing")
            request = replace(request,carry_bundle=replace(request.carry_bundle,events=tuple(
                replace(e,payload=e.payload[:4]+(500*100_000_000,)+e.payload[5:]) if e.kind=="borrow_terms" else e for e in request.carry_bundle.events)))
        family = {"funding":"funding","basis":"basis","financed_carry":"spot_perp_cash_carry"}[args.recipe]
        binding = family_spec(request,family)
        kwargs = dict(input_mode="strategy",backend="rust",accounting_backend="native_currency_v1",report_level=args.retention)
        endpoint = QuantBTEndpoint.arbitrage(family,binding,**kwargs) if args.facade == "family" else QuantBTEndpoint.event_driven(profile=args.retention,**{k:v for k,v in kwargs.items() if k!="report_level"})
        source_paths = tuple(ROOT/"tools/q121_runtime"/n for n in ("pilot164_inputs.py","pilot164_policy.py","pilot164_request.py","pilot164_packet.py","pilot164_execute.py"))
        pins = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (*source_paths,grant_path)}
        output = LANE/"pilot-finance"/key;output.mkdir(parents=True)
        save(output/"entry.json",dict(key=key,configuration=vars(args),source_pins=pins,request=canonical_json(request),family_digest=binding.fingerprint,
            facts_identity=facts.source_identity,native_wheel_sha256=spec["wheel_sha256"],variant=args.variant))
        save(ledger/f"{len(prior)+1:02}.json",dict(key=key,output=str(output.relative_to(ROOT)),request_sha256=hashlib.sha256(canonical_json(request).encode()).hexdigest()))
        error = None;started = time.monotonic();policy = WeeklyPolicy(facts,args.recipe)
        def deadline(_n,_f):raise RuntimeError("pilot command deadline;no automatic retry")
        old = signal.signal(signal.SIGALRM,deadline);signal.alarm(grant["maximum_command_seconds"])
        try:
            result = endpoint.simulate(financial_request=request,strategy=policy)
            write(output,result)
            save(output/"policy.json",dict(view=policy.view,decisions=policy.decisions,commands=[(t,canonical_json(c)) for t,c in policy.commands]))
            save(output/"summary.json",result.summary())
        except Exception as exc:
            error = dict(type=type(exc).__name__,message=str(exc))
        finally:
            signal.alarm(0);signal.signal(signal.SIGALRM,old)
            same = all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==v for n,v in pins.items())
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            elapsed = time.monotonic()-started
            status = "FINANCIAL_COMPLETED_AUDIT_PENDING" if error is None and same and peak<=grant["maximum_rss_bytes"] and used+elapsed<=grant["maximum_queue_seconds"] and retained_bytes(LANE)<=grant["maximum_retained_bytes"] else "FAIL_RETAINED"
            receipt = dict(status=status,error=error,seconds=elapsed,peak_rss_bytes=peak,source_unchanged=same,native_sessions=1,
                cumulative_native_sessions=len(prior)+1,cumulative_financial_seconds=used+elapsed,network_requests=0,optimizer_attempts=0)
            save(output/"receipt.json",receipt)
        print(json.dumps(dict(key=key,**receipt)),flush=True)
        return 0 if status == "FINANCIAL_COMPLETED_AUDIT_PENDING" else 1


if __name__=="__main__":raise SystemExit(main())
