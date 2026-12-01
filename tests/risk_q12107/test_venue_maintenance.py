"""Venue tier proofs on the public native account-risk route."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json

import pytest

from quantbt.adapters.venue_margin_policy import (
    MaintenanceScheduleOverrideV1,
    compile_venue_maintenance_schedule,
)
from quantbt.core.financial_replay import FinancialInstrument
from quantbt.core.risk import MaintenanceTierV1, MarginParameters, TieredMaintenanceRiskProfileV1

from .support import actual, balance, operation, public, request, schedule

KNOWN = 1_800_000_000_000_000_000
PROFILES = {
    "okx": {
        "instrument": "BTC-USDT-SWAP",
        "units": {"lotSz": "0.01", "ctVal": "0.01", "ctMult": "1"},
        "columns": ["maxSz", "mmr"],
        "tiers": [["1000", "0.004"], ["5000", "0.005"]],
    },
    "binance": {
        "instrument": "BTCUSDT",
        "columns": ["notional_cap_inclusive", "maintenance_rate", "maintenance_amount_derived"],
        "tiers": [["300000", "0.004", "0"], ["800000", "0.005", "300"]],
    },
}
SNAPSHOT = json.dumps({
    "schema": "quantbt.oma.public-venue-policy-snapshot.v1",
    "recorded_at_utc": "2026-12-01T12:13:24Z",
    "profiles": {venue: {"maintenance": row} for venue, row in PROFILES.items()},
}).encode()
MANIFEST_SHA256 = sha256(SNAPSHOT).hexdigest()


def compiled(venue, **changes):
    arguments = dict(
        manifest_sha256=MANIFEST_SHA256, venue=venue, symbol=PROFILES[venue]["instrument"],
        instrument=0, known_at_ns=KNOWN, effective_at_ns=KNOWN,
    )
    arguments.update(changes)
    return compile_venue_maintenance_schedule(SNAPSHOT, **arguments)


def run(venue, lots, mark, policy=None, cash=1_000_000, instrument=None, operations=()):
    if instrument is None:
        instrument = (
            FinancialInstrument(0, "0.01", multiplier="0.01")
            if venue == "okx" else FinancialInstrument(0, "0.01")
        )
    profile = TieredMaintenanceRiskProfileV1(
        0, 812, 1, 10, 10, 100, (schedule(),), MarginParameters(0.05, 0),
        maintenance_schedule=policy or compiled(venue),
    )
    return public(request(
        instruments=(instrument,), marks=(mark,),
        opening_balances=(balance(available=cash),),
        opening_positions=((0, 0, lots, mark, 0),),
        profiles=(profile,), operations=operations,
    ))


@pytest.mark.parametrize("lots,expected", [(99999, 2399.976), (100000, 2400.0), (100001, 3000.03)])
def test_okx_counts_use_the_contract_lattice(lots, expected):
    result, risk = run("okx", lots, 60_000)
    row = actual(risk)
    assert row["maintenance_margin"] == pytest.approx(expected)
    assert row["method"] == "TieredGross"
    assert row["margin_manifest_sha256"] == MANIFEST_SHA256
    assert row["margin_resolved_sha256"] == compiled("okx").resolved_sha256
    assert result.native.posting_count == 0


@pytest.mark.parametrize("lots,expected", [(29999999, 1199.99996), (30000000, 1200.0), (30000001, 1200.00005)])
def test_binance_applies_the_selected_deduction(lots, expected):
    result, risk = run("binance", lots, 1)
    assert actual(risk)["maintenance_margin"] == pytest.approx(expected, abs=1e-9)
    assert result.native.posting_count == 0


def test_override_selects_a_new_schedule_and_retains_parent():
    override = MaintenanceScheduleOverrideV1(
        parent_snapshot_sha256=MANIFEST_SHA256, venue="okx", symbol="BTC-USDT-SWAP",
        known_at_ns=KNOWN, effective_at_ns=KNOWN, reason="explicit sensitivity control",
        tiers=(MaintenanceTierV1(100000, 0.005), MaintenanceTierV1(500000, 0.006)),
    )
    policy = compiled("okx", override=override)
    _, risk = run("okx", 100001, 60_000, policy, cash=3200)
    row = actual(risk)
    assert row["maintenance_margin"] == pytest.approx(3600.036)
    assert row["maintenance_shortfall"] == pytest.approx(400.036)
    assert row["margin_manifest_sha256"] == MANIFEST_SHA256
    assert row["margin_resolved_sha256"] == policy.resolved_sha256
    assert policy.resolved_sha256 != compiled("okx").resolved_sha256
    with pytest.raises(ValueError, match="scope or parent"):
        compiled("binance", override=override)
    with pytest.raises(ValueError, match="requested clocks"):
        compiled("okx", override=replace(override, known_at_ns=KNOWN + 1))


def test_declared_lot_units_guard_precedes_position_valuation():
    with pytest.raises((RuntimeError, ValueError), match="tiered maintenance contract units"):
        run("okx", 100000, 60_000, instrument=FinancialInstrument(0, "1", multiplier="0.01"))



def test_full_manifest_policy_selects_same_tier_and_cost_moves_actual_shortfall():
    path = Path(__file__).resolve().parents[2] / "docs/upgrades/oma/venue_profile_specs/okx-binance-public-2026-12-01.json"
    document = path.read_bytes()
    digest = "04d1d2851cc2b160be6ef39d26072037ce3f0306b218e641ce0d129f6fc201c3"
    args = dict(manifest_sha256=digest, venue="okx", symbol="BTC-USDT-SWAP", instrument=0,
                known_at_ns=KNOWN, effective_at_ns=KNOWN)
    policy = compile_venue_maintenance_schedule(document, **args)
    assert len(policy.tiers) == 99
    shifted = compile_venue_maintenance_schedule(document, **(args | {"effective_at_ns": KNOWN + 1}))
    assert shifted.resolved_sha256 != policy.resolved_sha256
    _, baseline = run("okx", 100001, 60_000, policy, cash=3020)
    cost = operation(1, "fee", (0,), fees=((0, 5000, 901),))
    result, paid = run("okx", 100001, 60_000, policy, cash=3020, operations=(cost,))
    assert actual(baseline)["maintenance_shortfall"] == 0
    row = actual(paid)
    assert row["maintenance_margin"] == pytest.approx(3000.03)
    assert row["maintenance_shortfall"] == pytest.approx(30.03)
    assert row["margin_manifest_sha256"] == digest
    assert result.native.posting_count == 1


@pytest.mark.parametrize("lots,expected", [(5_000_000, 250), (7_000_000, 450)])
def test_guide_mar07_literal_boundary_and_deduction(lots, expected):
    override = MaintenanceScheduleOverrideV1(
        parent_snapshot_sha256=MANIFEST_SHA256, venue="binance", symbol="BTCUSDT",
        known_at_ns=KNOWN, effective_at_ns=KNOWN, reason="OMA MAR-07 literal controlled schedule",
        tiers=(MaintenanceTierV1(50_000, 0.005), MaintenanceTierV1(100_000, 0.01, 250)),
    )
    _, risk = run("binance", lots, 1, compiled("binance", override=override))
    assert actual(risk)["maintenance_margin"] == expected
