"""Rebuild only the four sealed requests and compare complete original bytes."""
from hashlib import sha256
import json
from pathlib import Path

from quantbt.contracts._shared import canonical_json

from . import qualify as q
from .campaign164_store import BlobStore
from .spot164_policy import make_pilot

ADMISSION = q.ROOT/"docs/upgrades/q121-16-4/stage1_native_admission.json"


def original_gate():
    grant = json.loads(ADMISSION.read_bytes())
    path = q.ROOT/grant["pure_gate"]
    if path.is_symlink() or q.digest(path) != grant["pure_gate_sha256"]:
        raise ValueError("original source/request gate custody differs")
    return path, json.loads(path.read_bytes())


def sealed_pilot(market, family, scenario):
    path, original = original_gate()
    if market.identity != original["market_custody_identity"]:
        raise ValueError("selected market custody identity changed")
    rows = [r for r in original["requests"] if (r["family"], r["scenario"]) == (family, scenario)]
    if len(rows) != 1:
        raise ValueError("exact original case required")
    row = rows[0]
    pilot = make_pilot(market, family, scenario=scenario)
    encoded = canonical_json(pilot.request).encode()
    if (sha256(encoded).hexdigest() != row["request_sha256"] or len(encoded) != row["request_bytes"]
            or pilot.spec.fingerprint != row["spec_sha256"]
            or BlobStore(path.parent/"requests").get(row["request_ref"]) != encoded):
        raise ValueError("reconstructed full request differs from sealed original bytes")
    return pilot, encoded


def active_pilot(market, family, scenario):
    """Select only the explicit owner round; legacy byte reconstruction stays intact."""
    from .spot164_round import round_config
    selected = round_config()
    if selected["name"] == "original":
        return sealed_pilot(market, family, scenario)
    from .spot164_band_inputs import sealed_banded_pilot
    return sealed_banded_pilot(market, family, scenario, selected["lane"])
