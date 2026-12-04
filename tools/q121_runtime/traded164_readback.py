"""Cold, original-buffer audit and exact facade comparison of four controls."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import zipfile

import numpy as np
from quantbt.contracts._shared import canonical_json

from . import qualify as q
from .campaign164_combined_oracle import audit
from .collection164_http import save
from .pilot164_inputs import prepare
from .pilot164_packet import read
from .pilot164_readback import compare
from .pilot164_request import family_spec
from .traded164_control import make_control
from .traded164_guard import prior_financial_guards

ROOT = q.ROOT
LANE = ROOT / ".maturin/q121-16-4/attempt-001"
CONTROL = LANE / "traded-financing"


def packet_inventory(folder):
    groups = {}
    with np.load(folder / "buffers.npz", allow_pickle=False) as arrays:
        for name in arrays.files:
            group = name.split("__", 1)[0]
            values = groups.setdefault(group, dict(arrays=0, numeric_bytes=0, rows=0))
            arr = arrays[name]
            if arr.dtype.hasobject:
                raise ValueError("object buffer forbidden")
            values["arrays"] += 1
            values["numeric_bytes"] += arr.nbytes
            values["rows"] += len(arr)
    with zipfile.ZipFile(folder / "buffers.npz") as archive:
        for member in archive.infolist():
            group = member.filename.split("__", 1)[0]
            groups[group]["compressed_payload_bytes"] = groups[group].get("compressed_payload_bytes", 0) + member.compress_size
    return dict(groups=groups, files={p.name: p.stat().st_size for p in sorted(folder.iterdir()) if p.is_file()},
        note="Rows summed over different arrays are not snapshot/event counts; ZIP payload excludes container/header bytes.")


def run(output):
    if output.exists():
        raise ValueError("fresh cold receipt required")
    started = time.monotonic()
    prior_financial_guards()
    grant = json.loads((ROOT / "docs/upgrades/q121-16-4/traded_financing_admission.json").read_bytes())
    facts = prepare(ROOT)
    intents = [json.loads(p.read_bytes()) for p in sorted((CONTROL / "native-session-intents").glob("*.json"))]
    if [p["key"] for p in intents] != grant["cases"]:
        raise ValueError("exact four admitted controls required")
    rows, packets, policies, pins = [], {}, {}, {}
    for intent in intents:
        folder = ROOT / intent["output"]
        entry = json.loads((folder / "entry.json").read_bytes())
        receipt = json.loads((folder / "receipt.json").read_bytes())
        if receipt["status"] != "PASS_BOUNDED_CONTROL" or entry["facts_identity"] != facts.source_identity:
            raise ValueError("unqualified control/source")
        request = make_control(facts, entry["case"])
        encoded = canonical_json(request)
        if (entry["request"] != encoded or hashlib.sha256(encoded.encode()).hexdigest() != intent["request_sha256"]
                or family_spec(request, "spot_perp_cash_carry").fingerprint != entry["family_digest"]):
            raise ValueError("request/family identity differs")
        result = read(folder)
        reconciliation = audit(result, request)
        if reconciliation != json.loads((folder / "oracle.json").read_bytes()):
            raise ValueError("cold reconciliation differs")
        packets[intent["key"]] = result
        policies[intent["key"]] = json.loads((folder / "policy.json").read_bytes())
        rows.append(dict(key=intent["key"], reconciliation=reconciliation, work=receipt["stages"],
            packet_inventory=packet_inventory(folder)))
        for path in sorted(folder.iterdir()):
            if path.is_file():
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    for case in ("full", "adverse"):
        a, b = case + "-family", case + "-generic"
        compare(packets[a], packets[b], full=True)
        if policies[a] != policies[b]:
            raise ValueError("family/generic policy differs")
    old = list((LANE / "native-session-intents").glob("*.json"))
    if len(old) != 16:
        raise ValueError("original pilot ledger changed")
    record = dict(status="PASS_FOUR_BOUNDED_TRADED_LOAN_CONTROLS", cases=rows,
        family_generic_exact_pairs=2, new_native_sessions=0, reused_native_sessions=4,
        old_pilot_session_count=16, network_requests=0, optimizer_attempts=0, build_commands=0,
        cold_seconds=time.monotonic()-started, pins=pins,
        limits=["Forced entry verifies economics, not a basis alpha or benefit of leverage.",
            "Actual prices/rates plus modeled credit/execution/risk/publication, not venue calibration.",
            "No long campaign, new signal clock execution, 30-fill/20-campaign or full-phase acceptance.",
            "Short compressed packets are measurements, not guaranteed two-year output bounds."])
    save(output, record)
    print(json.dumps({k: v for k, v in record.items() if k not in ("cases", "pins")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
