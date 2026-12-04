"""Create-only successor request seals and exact cold reconstruction."""
from dataclasses import asdict
from hashlib import sha256
import json

from quantbt.contracts._shared import canonical_json

from . import qualify as q
from .campaign164_store import BlobStore
from .spot164_bands import make_banded_pilot, inspect_bands
from .spot164_checks import inspect


def checked_bands(market, pilot):
    bands = inspect_bands(market, pilot)
    if bands.get("status") != "PASS_BOUNDED_BANDS_PURE_NOT_EXECUTED":
        raise ValueError("successor bands/affordability BLOCKED: "+json.dumps(bands, sort_keys=True))
    return json.loads(json.dumps(bands, sort_keys=True, allow_nan=False))


def seal_banded_requests(market, output):
    blobs = output.parent / "requests"
    blobs.mkdir(exist_ok=False)
    store = BlobStore(blobs, max_store_bytes=2*1024**2)
    rows = []
    for family in ("index_basket", "triangular"):
        for scenario in ("base", "adverse"):
            pilot = make_banded_pilot(market, family, scenario)
            bands = checked_bands(market, pilot)
            encoded = canonical_json(pilot.request).encode()
            row = inspect(pilot)
            row.update(request_ref=store.put(encoded), bands=bands,
                       decisions=[dict(view=asdict(v), fingerprint=d) for v, d in pilot.decisions])
            if row["request_sha256"] != sha256(encoded).hexdigest():
                raise ValueError("successor request changed during seal")
            rows.append(row)
    return rows


def sealed_banded_pilot(market, family, scenario, lane):
    gate_path = lane / "commands/preflight-01/gate.json"
    receipt_path = gate_path.with_name("receipt.json")
    gate, receipt = json.loads(gate_path.read_bytes()), json.loads(receipt_path.read_bytes())
    if (receipt.get("status") != "PASS" or receipt.get("output_sha256", {}).get("gate.json") != q.digest(gate_path)
            or gate.get("round") != "bands-v2" or gate.get("market_identity") != market.identity):
        raise ValueError("passing owner-bound successor seal required")
    rows = [r for r in gate["requests"] if (r["family"], r["scenario"]) == (family, scenario)]
    if len(rows) != 1:
        raise ValueError("exact successor case required")
    row = rows[0]
    pilot = make_banded_pilot(market, family, scenario)
    encoded = canonical_json(pilot.request).encode()
    if (sha256(encoded).hexdigest() != row["request_sha256"] or len(encoded) != row["request_bytes"]
            or pilot.spec.fingerprint != row["spec_sha256"]
            or checked_bands(market, pilot) != row["bands"]
            or BlobStore(gate_path.parent/"requests").get(row["request_ref"]) != encoded):
        raise ValueError("full successor request/band/prefix differs from sealed bytes")
    return pilot, encoded
