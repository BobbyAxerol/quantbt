"""Reconcile retained source and preserve full four-case intent; zero finance."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import time

from quantbt.contracts._shared import canonical_json

from . import qualify as q
from .campaign164_store import BlobStore
from .spot164_checks import inspect
from .spot164_facts import load_market
from .spot164_policy import make_pilot


def run(output):
    started = time.monotonic()
    if output.exists():
        raise ValueError("fresh preflight receipt required")
    market = load_market(q.ROOT)
    blobs = output.parent/"requests"
    blobs.mkdir(exist_ok=False)
    store = BlobStore(blobs, max_store_bytes=2*1024**2)
    rows = []
    for family in ("index_basket", "triangular"):
        for scenario in ("base", "adverse"):
            pilot = make_pilot(market, family, scenario=scenario)
            checked = inspect(pilot)
            encoded = canonical_json(pilot.request).encode()
            ref = store.put(encoded)
            # A full request, not a lossy terminal summary, is preserved before
            # any separate future financial grant can authorize execution.
            checked.update(request_ref=ref, decisions=[dict(view=asdict(view), fingerprint=digest)
                for view, digest in pilot.decisions])
            require = sha256(encoded).hexdigest() == checked["request_sha256"]
            if not require:
                raise ValueError("request identity changed during persistence")
            rows.append(checked)
    result = dict(schema="quantbt.q121164.stage1.source_policy_gate.v1", status="PASS_PURE_STAGE1_NOT_FINANCIAL",
        market_custody_identity=market.identity, source_pins=dict(market.pins),
        source_rows={name: len(rows) for name, rows in market.rows.items()}, requests=rows,
        new_native_sessions=0, native_imports=0, native_restorations=0, network_requests=0, builds=0,
        native_output_packet="NOT_CREATED_NO_NATIVE_EXECUTION", seconds=time.monotonic()-started,
        limitations=["Pure contract-only package namespaces, not public endpoint execution",
            "Conditional output envelope does not prove full clock completion",
            "Literal supplied-fill oracle is not observed native accounting or live matching",
            "Modeled opportunities/risk/fees, not historical venue rules or observed liquidity"],
        next_step="SEPARATE_OWNER_REVIEW_OF_EIGHT_NATIVE_PILOTS")
    q.save(output, result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("requests", "source_pins")}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)


if __name__ == "__main__":
    main()
