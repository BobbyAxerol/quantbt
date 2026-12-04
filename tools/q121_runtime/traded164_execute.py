"""One fresh approved traded-loan control, with finance sealed before audit."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import canonical_json

from . import qualify as q
from .campaign164_combined_oracle import audit
from .collection164_http import save
from .pilot164_inputs import prepare
from .pilot164_packet import read, write
from .pilot164_request import family_spec
from .traded164_control import ForcedFinancingPolicy, make_control

ROOT = q.ROOT
LANE = ROOT / ".maturin/q121-16-4/attempt-001"
CONTROL = LANE / "traded-financing"


def admit_session(ledger, key, maximum=4):
    prior = [json.loads(p.read_bytes()) for p in sorted(ledger.glob("*.json"))]
    if len(prior) >= maximum or any(p["key"] == key for p in prior):
        raise ValueError("control budget exhausted or duplicate; no retry")
    for intent in prior:
        receipt = ROOT / intent["output"] / "receipt.json"
        if not receipt.is_file() or json.loads(receipt.read_bytes())["status"] != "PASS_BOUNDED_CONTROL":
            raise ValueError("prior control incomplete/failed; owner review required")
    return len(prior)+1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("full", "adverse"), required=True)
    parser.add_argument("--facade", choices=("family", "generic"), required=True)
    args = parser.parse_args()
    # The guarded parent holds the shared flock for this entire process.
    import os
    if os.environ.get("Q121_TRADED_CONTROL_OWNER") != "APPROVED_SERIAL_GUARD":
        raise ValueError("use traded164_guard; no direct financial execution")
    started = time.monotonic()
    key = args.case + "-" + args.facade
    ledger = CONTROL / "native-session-intents"
    ledger.mkdir(parents=True, exist_ok=True)
    ordinal = admit_session(ledger, key)
    candidate = json.loads((LANE / "native-candidate-observation-v2.json").read_bytes())
    import _quantbt_native
    target = LANE / "scratch/observation-v2-import"
    if not Path(_quantbt_native.__file__).resolve().is_relative_to(target):
        raise ValueError("wrong native module origin")
    if any(q.digest(target / name) != digest for name, digest in candidate["files"].items()):
        raise ValueError("exact native members required")
    facts = prepare(ROOT)
    request = make_control(facts, args.case)
    encoded = canonical_json(request)
    binding = family_spec(request, "spot_perp_cash_carry")
    kwargs = dict(input_mode="strategy", backend="rust", accounting_backend="native_currency_v1")
    endpoint = (QuantBTEndpoint.arbitrage("spot_perp_cash_carry", binding, report_level="audit", **kwargs)
        if args.facade == "family" else QuantBTEndpoint.event_driven(profile="audit", **kwargs))
    policy = ForcedFinancingPolicy(facts)
    output = CONTROL / key
    output.mkdir(exist_ok=False)
    save(output / "entry.json", dict(key=key, case=args.case, facade=args.facade, request=encoded,
        facts_identity=facts.source_identity, family_digest=binding.fingerprint,
        native_wheel_sha256=candidate["wheel_sha256"], scope=policy.view))
    save(ledger / f"{ordinal:02}.json", dict(key=key, output=str(output.relative_to(ROOT)),
        request_sha256=hashlib.sha256(encoded.encode()).hexdigest()))
    prepared = time.monotonic()-started
    simulate_start = time.monotonic()
    stages = dict(preparation_seconds=prepared)
    try:
        result = endpoint.simulate(financial_request=request, strategy=policy)
        stages["public_simulate_seconds"] = time.monotonic()-simulate_start
        persist_start = time.monotonic()
        write(output, result)
        stages["packet_persist_seconds"] = time.monotonic()-persist_start
        # Audit a fresh read of sealed, original buffers, not live mutable state.
        cold_start = time.monotonic()
        reconciliation = audit(read(output), request)
        stages["cold_oracle_seconds"] = time.monotonic()-cold_start
        if reconciliation["original_fills"] < 3:
            raise AssertionError("forced financing did not exercise combined trading")
        if args.case == "full" and any(reconciliation[n] for n in
                ("terminal_spot_count", "terminal_perp_lots", "terminal_principal_count", "terminal_interest_count")):
            raise AssertionError("full control did not close inventory/debt")
        if args.case == "adverse" and not (reconciliation["terminal_perp_lots"] < 0
                and reconciliation["terminal_principal_count"] > 0 and reconciliation["terminal_spot_count"] == 0):
            raise AssertionError("adverse control lost prescribed residual hedge/debt")
        save(output / "oracle.json", reconciliation)
        receipt = dict(status="PASS_BOUNDED_CONTROL", error=None)
    except Exception as error:
        # Partial native facts, if provided by the callback boundary, stay retained.
        partial = getattr(error, "quantbt_financial_partial", None)
        if partial is not None:
            from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
            partial_output = output / "partial"
            partial_output.mkdir()
            try:
                write(partial_output, adapt_native_financial_result(request, partial))
            except Exception as persistence_error:
                save(partial_output / "persistence-error.json", dict(type=type(persistence_error).__name__,
                    message=str(persistence_error)))
        receipt = dict(status="FAIL_RETAINED", error=dict(type=type(error).__name__, message=str(error)))
    # Keep the observed policy trace on success, native failure and audit failure.
    save(output / "policy.json", dict(view=policy.view, decisions=policy.decisions,
        commands=[(t, canonical_json(c)) for t, c in policy.commands]))
    receipt.update(stages=stages, seconds=time.monotonic()-started,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, new_native_sessions=1,
        cumulative_control_sessions=ordinal, old_pilot_sessions_spent=0, network_requests=0,
        optimizer_attempts=0, build_commands=0)
    save(output / "receipt.json", receipt)
    print(json.dumps(dict(key=key, **receipt), sort_keys=True), flush=True)
    return 0 if receipt["status"] == "PASS_BOUNDED_CONTROL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
