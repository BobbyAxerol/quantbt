"""Read original eight packets and reconcile routes, never rerun finance."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from . import qualify as q
from .campaign164_packet import read_packet, read_entry, read_policy
from .pilot164_readback import compare
from .spot164_facts import load_market
from .spot164_native_inputs import active_pilot
from .spot164_native_oracle import audit
from .spot164_acceptance import require_behavior
from .spot164_round import round_config

SELECTED = round_config()
LANE = SELECTED["lane"]


def run(output):
    started = time.monotonic()
    market = load_market(q.ROOT)
    rows, comparisons, pins = [], [], {}
    stopped = (LANE/"scope-stop.json").exists()
    groups = (("index_basket", "base"),) if stopped else tuple((f, s)
        for f in ("index_basket", "triangular") for s in ("base", "adverse"))
    intents = list((LANE/"native-session-intents").glob("*.json"))
    if len(intents) != (2 if stopped else 8):
        raise ValueError("readback expects exactly the registered spent session set")
    for family, scenario in groups:
            results, policies = [], []
            pilot, encoded = active_pilot(market, family, scenario)
            texts = []
            for facade in ("family", "generic"):
                key = family+"-"+scenario+"-"+facade
                folder = LANE/key
                receipt = json.loads((folder/"receipt.json").read_bytes())
                if receipt["status"] != "PASS_BOUNDED_SPOT_PILOT":
                    raise ValueError("all original pilots must pass before final readback")
                entry, policy = read_entry(folder), read_policy(folder)
                if entry["request"].encode() != encoded or entry["request_sha256"] != hashlib.sha256(encoded).hexdigest():
                    raise ValueError("packet's complete original request differs")
                result = read_packet(folder)
                oracle = audit(result, pilot.request, family)
                if oracle != json.loads((folder/"oracle.json").read_bytes()):
                    raise ValueError("fresh original-buffer oracle differs")
                if SELECTED["name"] == "bands-v2":
                    require_behavior(oracle, family, scenario)
                    texts.append(json.loads((folder/"report-text.json").read_bytes()))
                rows.append(dict(key=key, reconciliation=oracle, stages=receipt["stages"]))
                results.append(result)
                policies.append(policy)
                for path in folder.rglob("*"):
                    if path.is_file():
                        pins[str(path.relative_to(q.ROOT))] = q.digest(path)
            compare(*results, full=True)
            if policies[0] != policies[1]:
                raise ValueError("family/generic sealed policy differs")
            if texts and texts[0] != texts[1]:
                raise ValueError("family/generic report reason text differs")
            comparisons.append(dict(family=family, scenario=scenario, result="EXACT_FULL_NUMERIC_AND_POLICY_PARITY"))
    for path in (LANE/"blobs").iterdir():
        pins[str(path.relative_to(q.ROOT))] = q.digest(path)
    status = "STOPPED_SCOPE_RECONCILED_NOT_ACCEPTED" if stopped else "PASS_EIGHT_SPOT_NATIVE_READBACK"
    q.save(output, dict(status=status, cases=rows, comparisons=comparisons, pins=pins,
        new_native_sessions=0, network_requests=0, builds=0, seconds=time.monotonic()-started,
        limitations=["Short conformance pilots, not long campaigns or venue calibration",
            "Modeled fee/risk/capacity; no profitable arbitrage or full-family promotion"] ))
    print(json.dumps(dict(status=status, cases=len(rows), comparisons=len(comparisons),
        observations=sum(r["reconciliation"]["observations_checked"] for r in rows), seconds=time.monotonic()-started)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    run(p.parse_args().output)


if __name__ == "__main__":
    main()
