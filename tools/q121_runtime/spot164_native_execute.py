"""Exactly one owner-admitted public spot pilot; seal finance before audit."""
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import time

from . import qualify as q
from .campaign164_packet import write_packet, read_packet
from .spot164_facts import load_market
from .spot164_native_inputs import active_pilot
from .spot164_round import round_config
from .spot164_native_oracle import audit
from .spot164_acceptance import require_behavior, report_text

PARENT = q.ROOT/".maturin/q121-16-4/attempt-001"
SELECTED = round_config()
LANE, ADMISSION = SELECTED["lane"], SELECTED["admission"]


def admit_session(ledger, key):
    prior = [json.loads(p.read_bytes()) for p in sorted(ledger.glob("*.json"))]
    if len(prior) >= 8 or any(row["key"] == key for row in prior):
        raise ValueError("spot pilot budget exhausted/duplicate; no financial retry")
    for row in prior:
        path = q.ROOT/row["output"]/"receipt.json"
        if not path.is_file() or json.loads(path.read_bytes())["status"] != "PASS_BOUNDED_SPOT_PILOT":
            raise ValueError("prior financial pilot incomplete/failed; owner review required")
    return len(prior)+1


def run(family, scenario, facade):
    if os.environ.get("Q121_SPOT_NATIVE_OWNER") != "APPROVED_SERIAL_GUARD":
        raise ValueError("serial guard required; no direct financial execution")
    started = time.monotonic()
    key = family+"-"+scenario+"-"+facade
    ledger = LANE/"native-session-intents"
    ledger.mkdir(exist_ok=True)
    ordinal = admit_session(ledger, key)
    market = load_market(q.ROOT)
    pilot, encoded = active_pilot(market, family, scenario)
    grant = json.loads(ADMISSION.read_bytes())
    candidate = json.loads((q.ROOT/grant["native_candidate"]).read_bytes())
    import _quantbt_native as native
    target = PARENT/"scratch/observation-v2-import"
    if (not Path(native.__file__).resolve().is_relative_to(target) or candidate["wheel_sha256"] != grant["native_wheel_sha256"]
            or any(q.digest(target/n) != d for n, d in candidate["files"].items())):
        raise ValueError("native member origin/artifact custody differs")
    from quantbt import QuantBTEndpoint
    from quantbt.core.financial_replay import native_financial_module
    # Capability checks execute no account. No intent is spent merely importing
    # the exact wheel or validating the existing shared native boundary.
    if native_financial_module(pilot.request) is not native:
        raise ValueError("unexpected native financial owner")
    kwargs = dict(input_mode="orders", backend="rust", accounting_backend="native_currency_v1")
    endpoint = (QuantBTEndpoint.arbitrage(family, pilot.spec, report_level="audit", **kwargs)
        if facade == "family" else QuantBTEndpoint.event_driven(profile="audit", **kwargs))
    output = LANE/key
    output.mkdir(exist_ok=False)
    entry = dict(key=key, family=family, scenario=scenario, facade=facade, request=encoded.decode(),
        request_sha256=hashlib.sha256(encoded).hexdigest(), market_identity=market.identity,
        family_digest=pilot.spec.fingerprint, native_wheel_sha256=candidate["wheel_sha256"])
    policy = dict(kind="FIXED_NATIVE_PACKAGE_INTENTS_NO_PYTHON_CALLBACK",
        decisions=[dict(view=asdict(v), fingerprint=d) for v, d in pilot.decisions])
    q.save(output/"entry.json", entry)
    q.save(output/"policy.json", policy)
    q.save(ledger/f"{ordinal:02}.json", dict(key=key, output=str(output.relative_to(q.ROOT)),
        request_sha256=entry["request_sha256"]))
    stages = dict(preparation_seconds=time.monotonic()-started)
    try:
        at = time.monotonic()
        result = endpoint.simulate(financial_request=pilot.request)
        stages["public_simulate_seconds"] = time.monotonic()-at
        at = time.monotonic()
        blobs = LANE/"blobs"
        blobs.mkdir(exist_ok=True)
        write_packet(output, result, store_dir=blobs, entry=entry, policy=policy, max_store_bytes=64*1024**2)
        q.save(output/"report-text.json", report_text(result.native.order_execution))
        stages["packet_persist_seconds"] = time.monotonic()-at
        # Persist every requested financial buffer BEFORE the independent audit;
        # a failed oracle never forces a rerun of successful financial execution.
        at = time.monotonic()
        oracle = audit(read_packet(output), pilot.request, family)
        stages["cold_oracle_seconds"] = time.monotonic()-at
        q.save(output/"oracle.json", oracle)
        require_behavior(oracle, family, scenario)
        q.save(output/"public-metadata.json", dict(result.metadata))
        receipt = dict(status="PASS_BOUNDED_SPOT_PILOT", error=None)
    except Exception as error:
        receipt = dict(status="FAIL_RETAINED", error=dict(type=type(error).__name__, message=str(error)))
    receipt.update(stages=stages, seconds=time.monotonic()-started, new_native_sessions=1,
        cumulative_spot_pilots=ordinal, builds=0, network_requests=0, optimizer_attempts=0)
    q.save(output/"receipt.json", receipt)
    print(json.dumps(dict(key=key, **receipt), sort_keys=True), flush=True)
    return 0 if receipt["status"] == "PASS_BOUNDED_SPOT_PILOT" else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family", choices=("index_basket", "triangular"), required=True)
    p.add_argument("--scenario", choices=("base", "adverse"), required=True)
    p.add_argument("--facade", choices=("family", "generic"), required=True)
    args = p.parse_args()
    return run(args.family, args.scenario, args.facade)


if __name__ == "__main__":
    raise SystemExit(main())
