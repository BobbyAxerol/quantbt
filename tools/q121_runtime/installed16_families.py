"""Exact installed family-facade controls; no optimizer or new financial model."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("wheel", "sdist"))
    args = parser.parse_args()
    output = LANE / ("installed-" + args.kind + "-families.json")
    if output.exists():
        raise ValueError("never replace installed-family evidence")
    selected = json.loads((LANE / ("installed-" + args.kind + ".json")).read_text())
    target = Path(selected["target"])
    core = ROOT / selected["core_wheel"]
    if hashlib.sha256(core.read_bytes()).hexdigest() != selected["core_sha256"]:
        raise ValueError("selected core artifact changed")
    with zipfile.ZipFile(core) as archive:
        for name in archive.namelist():
            if name.startswith("quantbt/") and not name.endswith("/"):
                if (target / name).is_symlink() or (target / name).read_bytes() != archive.read(name):
                    raise ValueError("installed core member changed")
    for name, expected in selected["native_members"].items():
        p = target / name
        if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            raise ValueError("installed native member changed")
    spec = importlib.util.spec_from_file_location("_q12116_probe_library", Path(__file__).with_name("installed16_probe.py"))
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    probe.bootstrap(target)
    identity = probe.installation_identity(target)
    sources = {}
    package = "_q12116_installed_extra"
    namespace = ModuleType(package)
    namespace.__path__ = []
    sys.modules[package] = namespace
    probe.FIXTURES = probe.FIXTURES | {
        "tests/families_q12112/receipt_options.py",
        "tests/families_q12112/triangle_venues.py",
        "tests/packages_q12111/test_public_packages.py"}
    load = lambda path, name: probe.load_fixture(ROOT, path, name, sources)
    support = load("tests/families_q12112/support.py", package + ".support")
    calendar = load("tests/families_q12112/funding_calendar.py", package + ".funding_calendar")
    products = load("tests/families_q12112/receipt_options.py", package + ".receipt_options")
    venues = load("tests/families_q12112/triangle_venues.py", package + ".triangle_venues")
    packets = load("tests/packages_q12111/test_public_packages.py", "_q12116_installed_package_packets")
    cases = (
        ("basis", calendar.carry_round_trip(rate="0"), 991.8, 4, {}),
        ("funding", calendar.carry_round_trip(), 992., 4, {}),
        ("spot_perp_cash_carry", calendar.carry_round_trip(financed=True), 988., 4, {}),
        ("calendar_spread", calendar.calendar_expiry(roll=True, as_of=44), 1007., 4, {}),
        ("index_basket", calendar.partial_basket(), 149.2, 2, {}),
        ("receipt_debt_hedge", products.receipt_request(pilot=True), 1045.846, 5, {}),
        ("european_options_hedge", products.option_request(pilot=True), 999.8, 2, {"facade": "options"}),
        ("triangular", packets.triangle(), 97.0299, 3, {}),
        ("cross_exchange", venues.prefunded(), 1199.96, 2, {"partitions": {0: "venue-A", 1: "venue-B"}}),
    )
    rows = []
    for family, request, nav, fills, options in cases:
        actual = support.run(request, family=family, **options)
        generic = support.run(request)
        probe.require(abs(actual.nav - nav) <= 1e-9, "literal family NAV mismatch")
        probe.require(actual.native.order_execution.original_fill_count == fills, "family fill mismatch")
        a, b = probe.digest(probe.financial_snapshot(actual)), probe.digest(probe.financial_snapshot(generic))
        probe.require(a == b, "family facade differs from same-request generic financial owner")
        json.dumps(actual.summary(), allow_nan=False)
        rows.append(dict(family=family, nav=actual.nav, expected_nav=nav, actual_fills=fills,
            same_request_generic_sha256=b, facade_sha256=a))
    a, b = calendar.PrefixRatioPolicy(), calendar.PrefixRatioPolicy()
    request = calendar.stat_pair()
    actual = support.run(request, family="stat_arb_pair", strategy=a)
    generic = support.run(request, strategy=b)
    probe.require(a.commands == b.commands and a.decisions == b.decisions, "policy facade changed information/commands")
    probe.require(probe.digest(probe.financial_snapshot(actual)) == probe.digest(probe.financial_snapshot(generic)),
                  "policy facade changed accounting")
    probe.require(actual.nav == generic.nav == 997, "policy literal NAV mismatch")
    rows.append(dict(family="stat_arb_pair", nav=actual.nav, expected_nav=997,
        position_lots=actual.native.position_lots.tolist(), decisions=probe.canonical(a.decisions),
        financial_sha256=probe.digest(probe.financial_snapshot(actual))))
    value = dict(schema="quantbt.q12116.installed_families.v1", status="PASS_BOUNDED_PUBLIC_FAMILIES",
        kind=args.kind, installation=identity, cases=rows, sources=sources,
        module_origins=probe.assert_origins(target), private_alpha=False, optimizer_attempts=0,
        scope="Exact synthetic financial requests and same supplied policy; no venue/calibration/economic superiority claim",
        publication="NOT_AUTHORIZED")
    with output.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(status=value["status"], families=len(rows), kind=args.kind)))


if __name__ == "__main__":
    main()
