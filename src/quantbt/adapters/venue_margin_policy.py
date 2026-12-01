"""Compile a pinned OMA public position-tier snapshot for native risk."""
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json

from ..contracts._shared import require_digest, require_identifier, timestamp_ns
from ..core.risk import MaintenanceScheduleV1, MaintenanceTierV1


@dataclass(frozen=True, slots=True, kw_only=True)
class MaintenanceScheduleOverrideV1:
    parent_snapshot_sha256: str
    venue: str
    symbol: str
    known_at_ns: int
    effective_at_ns: int
    reason: str
    tiers: tuple[MaintenanceTierV1, ...]


def _rows(spec, venue):
    columns = tuple(spec["columns"])
    if venue == "okx":
        lot_step = Decimal(spec["units"]["lotSz"])
        for row in spec["tiers"]:
            fields = dict(zip(columns, row, strict=True))
            lots = Decimal(fields["maxSz"]) / lot_step
            if lots != lots.to_integral_value():
                raise ValueError("OKX tier bound is outside the contract lot lattice")
            yield MaintenanceTierV1(int(lots), float(fields["mmr"]))
    else:
        for row in spec["tiers"]:
            fields = dict(zip(columns, row, strict=True))
            yield MaintenanceTierV1(
                float(fields["notional_cap_inclusive"]),
                float(fields["maintenance_rate"]),
                float(fields["maintenance_amount_derived"]),
            )


def compile_venue_maintenance_schedule(
    document: bytes, *, manifest_sha256: str, venue: str, symbol: str, instrument: int,
    known_at_ns: int, effective_at_ns: int, override: MaintenanceScheduleOverrideV1 | None = None,
) -> MaintenanceScheduleV1:
    """Resolve an explicit modeled snapshot and optional scoped replacement."""
    if type(document) is not bytes or len(document) > 1024 * 1024:
        raise ValueError("public venue manifest must be bounded exact bytes")
    if sha256(document).hexdigest() != require_digest(manifest_sha256, "manifest_sha256"):
        raise ValueError("public venue manifest digest mismatch")
    if venue not in ("okx", "binance") or type(instrument) is not int or instrument < 0:
        raise ValueError("unsupported maintenance venue or instrument binding")
    known_at = timestamp_ns(known_at_ns, "known_at_ns")
    effective_at = timestamp_ns(effective_at_ns, "effective_at_ns")
    snapshot = json.loads(document)
    if snapshot["schema"] != "quantbt.oma.public-venue-policy-snapshot.v1":
        raise ValueError("unsupported public venue manifest schema")
    from datetime import datetime, timezone

    recorded = datetime.fromisoformat(snapshot["recorded_at_utc"])
    elapsed = recorded - datetime(1970, 1, 1, tzinfo=timezone.utc)
    recorded_at = ((elapsed.days * 86400 + elapsed.seconds) * 10**9
                   + elapsed.microseconds * 1000)
    if known_at < recorded_at:
        raise ValueError("venue snapshot unavailable at the declared knowledge clock")
    spec = snapshot["profiles"][venue]["maintenance"]
    if symbol != spec["instrument"]:
        raise ValueError("maintenance symbol differs from the snapshot")
    rows = tuple(_rows(spec, venue))
    provenance = None
    if override is not None:
        if type(override) is not MaintenanceScheduleOverrideV1:
            raise TypeError("expected exact MaintenanceScheduleOverrideV1")
        if (override.parent_snapshot_sha256, override.venue, override.symbol) != (manifest_sha256, venue, symbol):
            raise ValueError("maintenance override scope or parent mismatch")
        if not (recorded_at <= timestamp_ns(override.known_at_ns, "override.known_at_ns") <= known_at
                and timestamp_ns(override.effective_at_ns, "override.effective_at_ns") <= effective_at):
            raise ValueError("maintenance override outside the requested clocks")
        if type(override.tiers) is not tuple or any(type(tier) is not MaintenanceTierV1 for tier in override.tiers):
            raise TypeError("maintenance override requires an immutable typed tier schedule")
        rows = override.tiers
        provenance = (override.known_at_ns, override.effective_at_ns, require_identifier(override.reason, "override.reason"))
    basis = "native_lots" if venue == "okx" else "settlement_notional"
    units = spec.get("units", {})
    step = units.get("lotSz", "1")
    multiplier = str(Decimal(units.get("ctVal", "1")) * Decimal(units.get("ctMult", "1")))
    resolved = (manifest_sha256, venue, symbol, instrument, basis, step, multiplier,
                [(row.upper_bound, row.rate, row.deduction) for row in rows], provenance)
    resolved_sha256 = sha256(json.dumps(resolved, allow_nan=False, separators=(",", ":")).encode()).hexdigest()
    return MaintenanceScheduleV1(instrument, basis, rows, manifest_sha256, resolved_sha256, step, multiplier)
