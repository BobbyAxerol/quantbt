"""Compile a pinned public venue snapshot for native risk and carry."""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import re

from ..contracts._shared import require_digest, require_identifier, timestamp_ns
from ..core.carry import CarryEvent, ORDER_QUOTA_LAW_PREFIX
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


def _snapshot(document, manifest_sha256, known_at_ns):
    if type(document) is not bytes or len(document) > 1024 * 1024:
        raise ValueError("public venue manifest must be bounded exact bytes")
    if sha256(document).hexdigest() != require_digest(manifest_sha256, "manifest_sha256"):
        raise ValueError("public venue manifest digest mismatch")
    snapshot = json.loads(document)
    if snapshot["schema"] != "quantbt.oma.public-venue-policy-snapshot.v1":
        raise ValueError("unsupported public venue manifest schema")
    recorded = datetime.fromisoformat(snapshot["recorded_at_utc"])
    elapsed = recorded - datetime(1970, 1, 1, tzinfo=timezone.utc)
    recorded_at = ((elapsed.days * 86400 + elapsed.seconds) * 10**9
                   + elapsed.microseconds * 1000)
    known_at = timestamp_ns(known_at_ns, "known_at_ns")
    if known_at < recorded_at:
        raise ValueError("venue snapshot unavailable at the declared knowledge clock")
    return snapshot, recorded_at, known_at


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
    if venue not in ("okx", "binance") or type(instrument) is not int or instrument < 0:
        raise ValueError("unsupported maintenance venue or instrument binding")
    snapshot, recorded_at, known_at = _snapshot(document, manifest_sha256, known_at_ns)
    effective_at = timestamp_ns(effective_at_ns, "effective_at_ns")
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
                [(row.upper_bound, row.rate, row.deduction) for row in rows],
                known_at, effective_at, provenance)
    resolved_sha256 = sha256(json.dumps(resolved, allow_nan=False, separators=(",", ":")).encode()).hexdigest()
    return MaintenanceScheduleV1(instrument, basis, rows, manifest_sha256, resolved_sha256, step, multiplier)


@dataclass(frozen=True, slots=True, kw_only=True)
class BorrowQuotaOverrideV1:
    parent_snapshot_sha256: str
    account: int
    currency_symbol: str
    known_at_ns: int
    effective_at_ns: int
    reason: str
    capacity: str
    daily_rate: str | None = None


def compile_okx_order_quota_terms(
    document: bytes, *, manifest_sha256: str, currency_symbol: str, account: int,
    currency: int, quantum: str, known_at_ns: int, effective_at_ns: int,
    simulation_at_ns: int, maximum_age_ns: int, event_id: int, source_id: int,
    source_sequence: int, override: BorrowQuotaOverrideV1 | None = None,
) -> CarryEvent:
    """Resolve an explicit OKX public-ceiling counterfactual for native spot sells.

    Source knowledge and scenario event clocks are independent. The caller binds
    `currency` and its exact quantum to the matching FinancialCurrency.
    """
    snapshot, recorded_at, known_at = _snapshot(document, manifest_sha256, known_at_ns)
    effective_at = timestamp_ns(effective_at_ns, "effective_at_ns")
    at = timestamp_ns(simulation_at_ns, "simulation_at_ns")
    maximum_age = timestamp_ns(maximum_age_ns, "maximum_age_ns")
    if maximum_age < 0 or any(type(value) is not int or value < 0 for value in
                             (account, currency, event_id, source_id, source_sequence)):
        raise ValueError("invalid order quota owner, event or age")
    spec = snapshot["profiles"]["okx"]["borrowing"]
    rows = {row["ccy"]: row for row in spec["limits"]}
    if currency_symbol not in rows:
        raise ValueError("unsupported OKX order quota currency")
    row = rows[currency_symbol]
    capacity, rate = row["loan_quota"], row["daily_rate"]
    provenance = None
    if override is not None:
        if type(override) is not BorrowQuotaOverrideV1:
            raise TypeError("expected exact BorrowQuotaOverrideV1")
        if (override.parent_snapshot_sha256, override.account, override.currency_symbol) != (
            manifest_sha256, account, currency_symbol
        ):
            raise ValueError("borrow quota override scope or parent mismatch")
        if not (recorded_at <= timestamp_ns(override.known_at_ns, "override.known_at_ns") <= known_at
                and timestamp_ns(override.effective_at_ns, "override.effective_at_ns") <= effective_at):
            raise ValueError("borrow quota override outside the requested clocks")
        capacity = override.capacity
        rate = rate if override.daily_rate is None else override.daily_rate
        provenance = (override.known_at_ns, override.effective_at_ns,
                      require_identifier(override.reason, "override.reason"))
    if any(type(value) is not str or len(value) > 64 or re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value) is None
           for value in (capacity, rate, quantum)):
        raise ValueError("borrow quota amounts require bounded decimal strings")
    step = Fraction(quantum)
    amount = Fraction(capacity)
    daily_rate = Fraction(rate)
    if step <= 0 or amount < 0 or daily_rate < 0:
        raise ValueError("negative or zero borrow quota quantum, or negative terms")
    count = amount / step
    if count.denominator != 1 or count >= 2**63:
        raise ValueError("borrow quota capacity is outside the currency lattice")
    resolved = (manifest_sha256, "okx", "ordinary_spot_margin", "current_policy_counterfactual",
                account, currency_symbol, currency, quantum, known_at, effective_at, at, maximum_age,
                int(count), rate, provenance)
    policy_digest = sha256(json.dumps(resolved, separators=(",", ":")).encode()).hexdigest()
    return CarryEvent(
        event_id, "borrow_terms", (account, currency, 86_400_000_000_000, 0, int(count), at, maximum_age),
        at, at, source_id, source_sequence, rate=rate, law=f"{ORDER_QUOTA_LAW_PREFIX}{policy_digest}:{quantum}",
    )
