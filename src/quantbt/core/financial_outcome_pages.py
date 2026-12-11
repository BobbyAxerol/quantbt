"""Bounded, detached native audit facts, never a financial or action outcome.

Budgets cover getter calls (including empty sections), rows and retained JSON
bytes. They are caller limits, not estimates, request horizons or financial
policy. A failed collection leaves failure custody with the caller/native owner.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import hashlib
import json
import math
import re
import struct

from .outcome_source import OutcomeInvalid, OutcomeUnavailable

__all__ = ["FinancialAuditPagesV1", "collect_financial_audit_pages"]

_ACCOUNT = (
    "account.operations",
    "account.fees",
    "account.resources",
    "account.plan_accounts",
    "account.plan_currencies",
    "account.plan_instruments",
    "account.opening_balances",
    "account.terminal_balances",
    "account.opening_positions",
    "account.terminal_positions",
    "account.opening_reservations",
    "account.terminal_reservations",
    "account.opening_reservation_resources",
    "account.terminal_reservation_resources",
    "account.opening_transfer_claims",
    "account.terminal_transfer_claims",
    "account.cash_postings",
    "account.position_postings",
    "account.capital_flows",
    "account.discrepancies",
)
_CARRY = (
    "carry.frontier",
    "carry.borrow",
    "carry.entitlements",
    "carry.funding_payments",
    "carry.claims",
    "carry.redemptions",
    "carry.withdrawals",
    "carry.estimates",
    "carry.share_ratios",
    "carry.products",
    "carry.products.managed",
    "carry.products.profiles",
    "carry.products.fixings",
    "carry.products.claims",
    "carry.products.closed",
    "carry.products.halted",
    "carry.products.trade_basis",
    "carry.products.position_changed_at",
    "carry.products.risk",
    "carry.products.risk_factors",
    "carry.products.risk_scenarios",
    "carry.execution",
    "carry.execution_links",
    "package.headers",
    "package.nodes",
    "package.orders",
    "package.events",
    "package.received_reports",
    "package.received_account_reports",
)
_SCOPE = "retained_committed_facts_only_not_action_completion"
_JSON = json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False)
_DECIMAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?\Z", re.ASCII)
_U64 = (1 << 64) - 1
_I64 = (1 << 63) - 1


def _spec(fields: str) -> dict[str, str]:
    return dict(item.split(":") for item in fields.split())


_OP_BASE = _spec(
    "row:u root_row:u parent_row:u? operation_id:u source_event_id:u causation_id:u? "
    "correlation_id:u economic_at:s available_at:s definition_revision:u revision:u "
    "reservation_use_id:u? kind:t"
)
_OP_KINDS = {
    name: _spec("account:u currency:u count:s")
    for name in (
        "Borrow",
        "Repay",
        "AccrueInterest",
        "CapitalizeInterest",
        "PayInterest",
        "AccrueReceivable",
        "SettleReceivable",
        "AccruePayable",
        "SettlePayable",
        "Lock",
        "Unlock",
    )
}
_OP_KINDS.update(
    {
        "InventoryTransform": _spec(
            "account:u currency:u available_delta:s locked_delta:s"
        ),
        "AssetConversion": _spec(
            "account:u input_currency:u input_count:s output_currency:u "
            "output_count:s from_locked:b to_receivable:b"
        ),
        "Capital": _spec("from:u? to:u? currency:u count:s"),
        "TransferPending": _spec("claim_id:u from:u to:u currency:u count:s"),
        "SettleTransfer": _spec("claim_id:u count:s"),
        "ReturnTransfer": _spec("claim_id:u count:s"),
        "SpotFill": _spec("account:u base:u quote:u base_count:s price:d"),
        "PositionFill": _spec("account:u instrument:u lots:s price:d"),
        "PositionFillBySide": _spec("account:u instrument:u position_side:t lots:s price:d"),
        "PositionSettlement": _spec(
            "account:u instrument:u price:d close:b pending:b "
            "payout_currency:u payout_count:s"
        ),
        "PendingSettlementRevisionV2": _spec(
            "account:u instrument:u settlement_operation_id:u settlement_id:u currency:u "
            "previous_total:s revised_total:s previous_remaining:s revised_remaining:s"
        ),
        "ModeledSettlementRevisionV3": _spec(
            "account:u instrument:u settlement_operation_id:u settlement_id:u currency:u "
            "previous_total:s revised_total:s previous_remaining:s revised_remaining:s retained_supplied_total:b"
        ),
        "Fee": _spec("account:u"),
        "SettledCashflow": _spec("account:u channel:t currency:u count:s"),
        "Reserve": _spec("reservation_id:u account:u parent_id:u package_id:u"),
        "Release": _spec("reservation_id:u"),
        "Correction": _spec("target:u replacement_row:u"),
    }
)
_DISCREPANCIES = {
    "CurrencyShortfall": _spec("row:u kind:t account:u currency:u"),
    "BorrowLimit": _spec("row:u kind:t account:u currency:u"),
    "ReservationOverrun": _spec("row:u kind:t reservation_id:u"),
    "UnfundedRemainder": _spec(
        "row:u kind:t reservation_id:u currency:u required:s funded:s"
    ),
}
_SCHEMAS = {
    name: _spec(fields)
    for name, fields in {
        "account.fees": "operation_row:u ordinal:u currency:u count:s source_id:u",
        "account.resources": "operation_row:u ordinal:u role:t currency:u count:s",
        "account.plan_accounts": "row:u account:u maximum_operations:u",
        "account.plan_currencies": "row:u currency:u quantum:d rounding:t principal_limit:s",
        "account.plan_instruments": "row:u instrument:u settlement:u quantity_quantum:d "
        "multiplier:d product:t price_domain:t",
        "account.cash_postings": "row:u operation_id:u source_event_id:u economic_at:s available_at:s "
        "definition_revision:u account:u currency:u bucket:t "
        "before_count:s after_count:s",
        "account.position_postings": "row:u operation_id:u source_event_id:u economic_at:s available_at:s "
        "account:u instrument:u before_lots:s before_average_entry:f "
        "before_realized_native_count:s after_lots:s after_average_entry:f "
        "after_realized_native_count:s",
        "account.capital_flows": "row:u operation_id:u economic_at:s from:u? to:u? currency:u count:s",
        "carry.frontier": "account_owner:u account_generation:u last_committed_operation:u? "
        "last_available_at:s? observed_at:s frontier:s? pending_events:u "
        "dispatched_events:u retained_source_rows:u clock_frontier_at:s? "
        "clock_frontier_microstep:u? exchange_frontier_at:s? "
        "exchange_frontier_microstep:u? native_frontier_at:s? "
        "native_frontier_microstep:u? client_frontier_at:s? "
        "client_frontier_microstep:u? dispatch_economic_at:s? "
        "dispatch_available_at:s? dispatch_received_at_metadata:s?",
        "carry.borrow": "account:u currency:u rate:d law:t period_ns:s free_count:s capacity:s "
        "grace_until:s available_at:s maximum_age_ns:s minimum_accrual_count:s "
        "accrued_through:s recalled:b",
        "carry.entitlements": "entitlement_id:u account:u instrument:u lots:s requested_lots:s "
        "reference:d paid:b",
        "carry.funding_payments": "payment_id:u entitlement:u amount:s revision:u",
        "carry.claims": "claim_id:u account:u currency:u remaining:s",
        "carry.redemptions": "request_id:u account:u asset:u output:u ratio:d expires_at:s minimum:s "
        "requested:s locked:s pending:s paid:s capacity_remaining:s canceled:b",
        "carry.withdrawals": "account:u currency:u enabled:b",
        "carry.estimates": "account:u instrument:u at:s rate:d",
        "carry.share_ratios": "asset:u underlying:u ratio:d at:s revision:u",
        "carry.products": "risk_present:b risk_event_id:u? risk_event_at:s?",
        "carry.products.managed": "instrument:u",
        "carry.products.profiles": "key_instrument:u instrument:u kind:t quote:u settlement:u strike:d "
        "last_trade:s fixing_start:s fixing_end:s expires_at:s "
        "earliest_payment:s allow_early_termination:b",
        "carry.products.fixings": "fixing_id:u instrument:u value:d final_fixing:b economic_at:s available_at:s",
        "carry.products.claims": "claim_id:u account:u instrument:u currency:u remaining:s amount:s "
        "earliest_payment:s revision:u",
        "carry.products.closed": "account:u instrument:u",
        "carry.products.halted": "instrument:u",
        "carry.products.trade_basis": "account:u instrument:u value:f",
        "carry.products.position_changed_at": "account:u instrument:u at:s",
        "carry.products.risk": "base_nav:f?",
        "carry.products.risk_factors": "ordinal:u factor_id:u unit:u delta:f? gamma:f? status:u",
        "carry.products.risk_scenarios": "ordinal:u scenario_id:u nav:f?",
        "carry.execution": "configured:b owner:u? generation:u?",
        "carry.execution_links": "order_id:u report_id:u operation_id:u? source_id:u?",
        "package.headers": "package_row:u package_id:u profile_revision:u account:u as_of:s actor_at:s? "
        "physical_observed_at:s? physical_valid_until:s? stopped:b failed:b "
        "pending_atomic:b reason:t?",
        "package.nodes": "package_row:u node_id:u disposition:t reason:t? last_at:s? "
        "physical_disposition:t physical_at:s?",
    }.items()
}
for _side in ("opening", "terminal"):
    for _name, _fields in {
        "balances": "row:u account:u currency:u available:s reserved:s locked:s principal:s "
        "interest:s receivable:s payable:s",
        "positions": "row:u account:u instrument:u lots:s average_entry:f realized_native_count:s",
        "reservations": "row:u reservation_key:u reservation_id:u account:u parent_id:u "
        "package_id:u remaining_count:u",
        "reservation_resources": "row:u reservation_key:u reservation_id:u ordinal:u currency:u count:s",
        "transfer_claims": "row:u claim_key:u claim_id:u from:u to:u currency:u count:s",
    }.items():
        _SCHEMAS[f"account.{_side}_{_name}"] = _spec(_fields)
for _name in _CARRY[-4:]:
    _SCHEMAS[_name] = _spec("package_row:u node_id:u ordinal:u id:u")
_HEDGE_SIDE_SECTIONS = frozenset({
    "account.opening_positions",
    "account.terminal_positions",
    "account.position_postings",
    "carry.entitlements",
})
_TAGS = {
    "rounding": ("Exact", "Floor", "Ceiling", "TowardZero", "HalfEven"),
    "product": ("Linear", "Premium", "Inverse"),
    "price_domain": ("Positive", "Nonnegative", "Signed", "Bounded"),
    "position_side": ("long", "short"),
    "bucket": (
        "Available",
        "Reserved",
        "Locked",
        "Principal",
        "Interest",
        "Receivable",
        "Payable",
    ),
    "role": ("required_remainder", "reserve_remaining"),
    "channel": ("Funding", "Income", "Settlement"),
    "law": ("PerPeriod", "NominalApr", "EffectiveApy"),
}
_PRODUCT_KINDS = (
    "LinearFuture",
    "InverseFuture",
    "PremiumCall",
    "PremiumPut",
    "FuturesCall",
    "FuturesPut",
    "InverseCall",
    "InversePut",
    "InverseFuturesCall",
    "InverseFuturesPut",
)


def _cell(value: object, kind: str, label: str) -> None:
    if kind.endswith("?"):
        if value is None:
            return
        kind = kind[:-1]
    valid = False
    if kind in ("u", "s"):
        valid = type(value) is int and (
            0 <= value <= _U64 if kind == "u" else -_I64 - 1 <= value <= _I64
        )
    elif kind == "f":
        valid = type(value) is float and math.isfinite(value)
    elif kind == "b":
        valid = type(value) is bool
    elif kind == "d":
        valid = type(value) is str and _DECIMAL.fullmatch(value) is not None
    elif kind == "t":
        valid = type(value) is str and bool(value)
    if not valid:
        raise OutcomeInvalid("invalid native audit cell: " + label)


def _object(value: object, fields: set[str], label: str) -> None:
    if (
        type(value) is not dict
        or any(type(name) is not str for name in value)
        or set(value) != fields
    ):
        raise OutcomeInvalid("exact native audit fields required: " + label)


def _row(row: object, section: str, index: int) -> None:
    if type(row) is not dict:
        raise OutcomeInvalid("native audit row must be a plain dict")
    if section in ("account.operations", "account.discrepancies"):
        kinds = _OP_KINDS if section == "account.operations" else _DISCREPANCIES
        kind = row.get("kind")
        if type(kind) is not str or kind not in kinds:
            raise OutcomeInvalid("unknown native audit row kind")
        schema = (
            (_OP_BASE | kinds[kind]) if section == "account.operations" else kinds[kind]
        )
    else:
        schema = _SCHEMAS[section]
        if section in _HEDGE_SIDE_SECTIONS and "position_side" in row:
            schema = schema | {"position_side": "t"}
    _object(row, set(schema), section)
    for name, kind in schema.items():
        _cell(row[name], kind, section + "." + name)
        if name in _TAGS and row[name] not in _TAGS[name]:
            raise OutcomeInvalid("unknown native audit tag: " + name)
    if "row" in schema and row["row"] != index:
        raise OutcomeInvalid("native audit row index breaks ordered coverage")
    if section == "carry.products.profiles" and row["kind"] not in _PRODUCT_KINDS:
        raise OutcomeInvalid("unknown native audit product kind")


_META_BASE = {
    "schema",
    "schema_version",
    "capture_status",
    "financial_status",
    "scope",
    "declared_opening_at",
    "requested_as_of",
    "profile_revision",
    "page_limits",
    "groups",
    "sections",
}
_META_ACCOUNT = {
    "account_owner",
    "account_generation",
    "last_committed_operation",
    "last_available_at",
    "original_nonzero_fill_count",
}
_META_CARRY = {"carry_account_owner", "carry_account_generation"}


def _metadata(metadata: object) -> tuple[str, ...]:
    if metadata is None:
        raise OutcomeUnavailable("financial audit capture was omitted")
    if (
        type(metadata) is not dict
        or any(type(name) is not str for name in metadata)
        or not _META_BASE <= metadata.keys()
        or metadata.keys() - (_META_BASE | _META_ACCOUNT | _META_CARRY)
    ):
        raise OutcomeInvalid("exact native financial audit metadata required")
    if (
        type(metadata["schema"]) is not str
        or metadata["schema"] != "quantbt.financial-audit.v1"
    ):
        raise OutcomeInvalid("unsupported native financial audit schema")
    if type(metadata["schema_version"]) is not int or metadata["schema_version"] != 1:
        raise OutcomeInvalid("unsupported native financial audit version")
    if type(metadata["scope"]) is not str or metadata["scope"] != _SCOPE:
        raise OutcomeInvalid("unsupported native financial audit scope")
    if type(metadata["capture_status"]) is not str or metadata[
        "capture_status"
    ] not in ("COMPLETE", "PARTIAL"):
        raise OutcomeInvalid("unknown native financial audit capture status")
    if type(metadata["financial_status"]) is not str or metadata[
        "financial_status"
    ] not in (
        "COMPLETE",
        "INCOMPLETE",
        "UNPRICEABLE",
    ):
        raise OutcomeInvalid("unknown native financial status")
    for name, kind in (
        ("declared_opening_at", "s"),
        ("requested_as_of", "s"),
        ("profile_revision", "u"),
    ):
        _cell(metadata[name], kind, name)
    if metadata["declared_opening_at"] > metadata["requested_as_of"]:
        raise OutcomeInvalid("native audit opening exceeds requested horizon")
    limits = metadata["page_limits"]
    _object(limits, {"page_rows", "maximum_page_cells"}, "page_limits")
    for name, maximum in (("page_rows", 64), ("maximum_page_cells", 4096)):
        if type(limits[name]) is not int or not 1 <= limits[name] <= maximum:
            raise OutcomeInvalid("invalid native audit page limit: " + name)
    groups, sections = metadata["groups"], metadata["sections"]
    if (
        type(groups) is not dict
        or any(type(name) is not str for name in groups)
        or groups.keys() - {"account", "carry_package"}
    ):
        raise OutcomeInvalid("unknown native audit group")
    for name, group in groups.items():
        _object(group, {"status", "reason"}, "group " + name)
        if type(group["status"]) is not str or group["status"] not in (
            "COMPLETE",
            "FAILED",
            "NOT_APPLICABLE",
        ):
            raise OutcomeInvalid("unknown native audit group status")
        if group["reason"] is not None and type(group["reason"]) is not str:
            raise OutcomeInvalid("invalid native audit group reason")
        if group["status"] != "FAILED" and group["reason"] is not None:
            raise OutcomeInvalid("nonfailed native audit group has failure reason")
    if type(sections) is not dict or any(
        type(s) is not str or s not in _ACCOUNT + _CARRY for s in sections
    ):
        raise OutcomeInvalid("unknown native audit section")
    for name, count in sections.items():
        _cell(count, "u", name + " count")
    if (
        metadata["capture_status"] != "COMPLETE"
        or set(groups) != {"account", "carry_package"}
        or groups["account"]["status"] != "COMPLETE"
        or groups["carry_package"]["status"] == "FAILED"
    ):
        raise OutcomeUnavailable("native financial audit capture/groups are incomplete")
    carry = groups["carry_package"]["status"] == "COMPLETE"
    roster = _ACCOUNT + (_CARRY if carry else ())
    if sections.keys() - set(roster):
        raise OutcomeInvalid("native audit sections contradict configured groups")
    if set(sections) != set(roster):
        raise OutcomeUnavailable(
            "native audit section roster is incomplete, including empty sections"
        )
    _object(
        metadata,
        _META_BASE | _META_ACCOUNT | (_META_CARRY if carry else set()),
        "metadata",
    )
    for name in _META_ACCOUNT | (_META_CARRY if carry else set()):
        kind = (
            "s?"
            if name == "last_available_at"
            else "u?"
            if name
            in (
                "last_committed_operation",
                "original_nonzero_fill_count",
            )
            else "u"
        )
        _cell(metadata[name], kind, name)
    if carry:
        for name in ("account_owner", "account_generation"):
            if metadata["carry_" + name] != metadata[name]:
                raise OutcomeInvalid("native carry/account identity mismatch")
        for name in ("carry.frontier", "carry.products", "carry.execution"):
            if sections[name] == 0:
                raise OutcomeUnavailable(
                    "native carry presence header missing: " + name
                )
            if sections[name] != 1:
                raise OutcomeInvalid(
                    "native carry presence header is not singular: " + name
                )
        if sections["carry.products.risk"] > 1:
            raise OutcomeInvalid("native carry risk header is not singular")
    return roster


def _encode(value: object, remaining: int | None = None) -> bytes:
    # With ensure_ascii, character counts are byte counts. Stop before copying
    # a chunk that would exceed the remaining retained-payload budget.
    output = bytearray()
    for chunk in _JSON.iterencode(value):
        if remaining is not None and len(output) + len(chunk) > remaining:
            raise OutcomeUnavailable("financial audit maximum_bytes exceeded")
        output.extend(chunk.encode("ascii"))
    return bytes(output)


def _pairs(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise OutcomeInvalid("duplicate retained audit JSON field")
        result[name] = value
    return result


def _decode(blob: bytes) -> dict:
    if type(blob) is not bytes:
        raise OutcomeInvalid("immutable audit JSON bytes required")
    try:
        value = json.loads(blob, object_pairs_hook=_pairs)
        if type(value) is not dict or _encode(value) != blob:
            raise OutcomeInvalid("canonical plain audit JSON object required")
    except (
        ValueError,
        TypeError,
        UnicodeError,
        OverflowError,
        RecursionError,
    ) as error:
        raise OutcomeInvalid("invalid retained audit JSON") from error
    return value


def _retained(metadata_json: bytes, section_rows: tuple) -> str:
    metadata = _decode(metadata_json)
    roster = _metadata(metadata)
    cells = metadata["page_limits"]["maximum_page_cells"]
    if cells < 12:
        raise OutcomeUnavailable("native audit cell budget cannot hold page identity")
    if type(section_rows) is not tuple:
        raise OutcomeInvalid("immutable audit section tuple required")
    names = []
    for item in section_rows:
        if (
            type(item) is not tuple
            or len(item) != 2
            or type(item[0]) is not str
            or type(item[1]) is not tuple
        ):
            raise OutcomeInvalid("immutable named audit row tuples required")
        names.append(item[0])
    if tuple(names) != roster:
        if len(set(names)) != len(names) or set(names) - set(roster):
            raise OutcomeInvalid("unknown or duplicate retained audit sections")
        if set(names) != set(roster):
            raise OutcomeUnavailable("retained audit section coverage is incomplete")
        raise OutcomeInvalid("retained audit sections are out of native roster order")
    digest = hashlib.sha256(b"quantbt.financial-audit-pages.v1\0")

    def bind(blob):
        digest.update(struct.pack("<Q", len(blob)))
        digest.update(blob)

    bind(metadata_json)
    for section, rows in section_rows:
        if len(rows) != metadata["sections"][section]:
            raise OutcomeUnavailable("retained audit row coverage differs: " + section)
        bind(section.encode("ascii"))
        digest.update(struct.pack("<Q", len(rows)))
        side_rows = section in _HEDGE_SIDE_SECTIONS and any(
            b'"position_side":' in blob for blob in rows if type(blob) is bytes
        )
        limit = _limit(section, metadata["page_limits"]["page_rows"], cells, hedge=side_rows)
        page_cells = 12
        for index, blob in enumerate(rows):
            row = _decode(blob)
            _row(row, section, index)
            if index % limit == 0:
                page_cells = 12
            page_cells += len(row)
            if page_cells > cells:
                raise OutcomeInvalid(
                    "retained native audit page cell contract exceeded"
                )
            if section == "carry.frontier":
                for name in (
                    "account_owner",
                    "account_generation",
                    "last_committed_operation",
                    "last_available_at",
                ):
                    if row[name] != metadata[name]:
                        raise OutcomeInvalid(
                            "retained carry frontier identity mismatch: " + name
                        )
                if row["observed_at"] != metadata["requested_as_of"]:
                    raise OutcomeInvalid("retained carry frontier horizon mismatch")
            if section == "carry.execution":
                if row["configured"] != (
                    row["owner"] is not None and row["generation"] is not None
                ):
                    raise OutcomeInvalid(
                        "retained execution presence/identity mismatch"
                    )
                if not row["configured"] and (
                    row["owner"] is not None or row["generation"] is not None
                ):
                    raise OutcomeInvalid("unconfigured execution retains identity")
            if section == "carry.products":
                if row["risk_present"] != (
                    metadata["sections"]["carry.products.risk"] == 1
                ):
                    raise OutcomeInvalid(
                        "retained product risk presence/header mismatch"
                    )
                if not row["risk_present"] and any(
                    metadata["sections"][s]
                    for s in (
                        "carry.products.risk_factors",
                        "carry.products.risk_scenarios",
                    )
                ):
                    raise OutcomeInvalid(
                        "unconfigured product risk retains result rows"
                    )
            bind(blob)
    _fee_rows(section_rows)
    return digest.hexdigest()


def _fee_rows(section_rows: tuple) -> None:
    """A cursor is not proof that each operation fee was captured once."""
    operations = len(section_rows[0][1])
    ordinals, sources = {}, {}
    previous = -1
    for blob in section_rows[1][1]:
        row = _decode(blob)
        operation, ordinal = row["operation_row"], row["ordinal"]
        if (
            operation >= operations
            or operation < previous
            or ordinal != ordinals.get(operation, 0)
        ):
            raise OutcomeInvalid(
                "native audit fee operation/ordinal continuity mismatch"
            )
        seen = sources.setdefault(operation, set())
        if row["source_id"] in seen:
            raise OutcomeInvalid("duplicate native audit fee source within operation")
        seen.add(row["source_id"])
        ordinals[operation] = ordinal + 1
        previous = operation


@dataclass(frozen=True, slots=True)
class FinancialAuditPagesV1:
    """Lossless owned capture; financial/action success requires other authority."""

    metadata_json: bytes
    section_rows: tuple[tuple[str, tuple[bytes, ...]], ...]
    identity: str = field(init=False)

    def __post_init__(self) -> None:
        if type(self) is not FinancialAuditPagesV1:
            raise OutcomeInvalid("exact FinancialAuditPagesV1 required")
        object.__setattr__(
            self, "identity", _retained(self.metadata_json, self.section_rows)
        )

    def validate(self) -> None:
        if (
            type(self) is not FinancialAuditPagesV1
            or type(self.identity) is not str
            or _retained(self.metadata_json, self.section_rows) != self.identity
        ):
            raise OutcomeInvalid("retained financial audit identity mismatch")

    def metadata(self) -> dict:
        return json.loads(self.metadata_json)

    def rows(self, section: str) -> tuple[dict, ...]:
        if type(section) is not str or section not in _ACCOUNT + _CARRY:
            raise OutcomeInvalid("unknown native audit section")
        for name, rows in self.section_rows:
            if name == section:
                return tuple(json.loads(row) for row in rows)
        raise OutcomeUnavailable("native audit section group was not configured")

    def to_metadata(self) -> dict:
        metadata = self.metadata()
        return {
            "schema": "quantbt.financial-audit-pages.v1",
            "identity": self.identity,
            **{
                name: metadata[name]
                for name in (
                    "capture_status",
                    "financial_status",
                    "scope",
                    "account_owner",
                    "account_generation",
                    "declared_opening_at",
                    "requested_as_of",
                    "profile_revision",
                )
            },
            "sections": metadata["sections"],
            "row_count": sum(len(rows) for _, rows in self.section_rows),
            "retained_bytes": len(self.metadata_json)
            + sum(len(row) for _, rows in self.section_rows for row in rows),
        }

    def __reduce__(self):
        self.validate()
        return (_restore, (self.metadata_json, self.section_rows, self.identity))


def _restore(metadata_json, section_rows, identity):
    result = FinancialAuditPagesV1(metadata_json, section_rows)
    if type(identity) is not str or result.identity != identity:
        raise OutcomeInvalid("transported financial audit identity mismatch")
    return result


_PAGE = {
    "schema",
    "schema_version",
    "section",
    "start",
    "total_rows",
    "next_start",
    "section_complete",
    "rows",
    "account_owner",
    "account_generation",
    "observed_at",
}


def _limit(section: str, page_rows: int, cells: int, *, hedge: bool = False) -> int:
    if section == "account.operations":
        width = len(_OP_BASE) + max(map(len, _OP_KINDS.values()))
    elif section == "account.discrepancies":
        width = max(map(len, _DISCREPANCIES.values()))
    else:
        width = len(_SCHEMAS[section]) + int(hedge and section in _HEDGE_SIDE_SECTIONS)
    return min(page_rows, max(1, (cells - 12) // width))


def collect_financial_audit_pages(
    metadata: dict,
    read_page: Callable[[str, int, int, int], dict],
    *,
    maximum_pages: int,
    maximum_rows: int,
    maximum_bytes: int,
    hedge: bool = False,
) -> FinancialAuditPagesV1:
    """Copy every declared raw section once, with continuous bounded paging.

    Getter exceptions propagate unchanged. There is no retry, replay, truncation
    or fabricated empty section. COMPLETE here only describes retained capture.
    """
    for name, value in (
        ("maximum_pages", maximum_pages),
        ("maximum_rows", maximum_rows),
        ("maximum_bytes", maximum_bytes),
    ):
        if type(value) is not int or value <= 0:
            raise OutcomeInvalid(
                name + " must be an explicit positive exact Python int"
            )
    if type(hedge) is not bool:
        raise OutcomeInvalid("exact audit position-mode selector required")
    roster = _metadata(metadata)
    if not callable(read_page):
        raise OutcomeInvalid("native audit four-argument page getter required")
    if sum(metadata["sections"].values()) > maximum_rows:
        raise OutcomeUnavailable("financial audit maximum_rows exceeded")
    limits = metadata["page_limits"]
    cells = limits["maximum_page_cells"]
    if cells < 12:
        raise OutcomeUnavailable("native audit cell budget cannot hold page identity")
    page_limits = {s: _limit(s, limits["page_rows"], cells, hedge=hedge) for s in roster}
    needed = sum(
        max(1, (metadata["sections"][s] + page_limits[s] - 1) // page_limits[s])
        for s in roster
    )
    if needed > maximum_pages:
        raise OutcomeUnavailable("financial audit maximum_pages exceeded")
    metadata_json = _encode(metadata, maximum_bytes)
    # Only this detached header is trusted after a getter has run.
    header = _decode(metadata_json)
    used_bytes, used_rows, pages = len(metadata_json), 0, 0
    sections = []
    root_operations = source_rows = None
    for section in roster:
        total, start = header["sections"][section], 0
        copied = []
        while True:
            if pages >= maximum_pages:
                raise OutcomeUnavailable("financial audit maximum_pages exceeded")
            limit = page_limits[section]
            pages += 1
            page = read_page(section, start, limit, cells)
            if page is None:
                raise OutcomeUnavailable("native audit page was omitted: " + section)
            counter = "root_operations" if section in _ACCOUNT else "source_rows"
            _object(page, _PAGE | {counter}, "page " + section)
            if (
                type(page["schema"]) is not str
                or page["schema"] != "quantbt.financial-audit-page.v1"
            ):
                raise OutcomeInvalid("unsupported native audit page schema")
            if type(page["schema_version"]) is not int or page["schema_version"] != 1:
                raise OutcomeInvalid("unsupported native audit page version")
            for name in (
                "start",
                "total_rows",
                "account_owner",
                "account_generation",
                counter,
            ):
                _cell(page[name], "u", "page " + name)
            _cell(page["observed_at"], "s", "page observed_at")
            _cell(page["next_start"], "u?", "page next_start")
            _cell(page["section_complete"], "b", "page section_complete")
            if (
                type(page["section"]) is not str
                or page["section"] != section
                or page["start"] != start
                or page["total_rows"] != total
                or page["observed_at"] != header["requested_as_of"]
                or any(
                    page[n] != header[n]
                    for n in ("account_owner", "account_generation")
                )
            ):
                raise OutcomeInvalid(
                    "native audit page identity/horizon/coverage mismatch"
                )
            previous = root_operations if counter == "root_operations" else source_rows
            if previous is not None and previous != page[counter]:
                raise OutcomeInvalid("native audit page aggregate counter changed")
            if counter == "root_operations":
                root_operations = page[counter]
            else:
                source_rows = page[counter]
            rows = page["rows"]
            if type(rows) is not list or len(rows) > min(limit, total - start):
                raise OutcomeInvalid("native audit page row count exceeds contract")
            if len(rows) < min(limit, total - start):
                raise OutcomeUnavailable("native audit page row capture is incomplete")
            end = start + len(rows)
            complete = end == total
            if page["section_complete"] != complete or page["next_start"] != (
                None if complete else end
            ):
                raise OutcomeInvalid(
                    "native audit next cursor/section completion mismatch"
                )
            if used_rows + len(rows) > maximum_rows:
                raise OutcomeUnavailable("financial audit maximum_rows exceeded")
            page_cells = 12
            for offset, row in enumerate(rows):
                _row(row, section, start + offset)
                page_cells += len(row)
                if page_cells > cells:
                    raise OutcomeInvalid("native audit page cell contract exceeded")
                remaining = maximum_bytes - used_bytes
                if any(type(v) is str and len(v) > remaining for v in row.values()):
                    raise OutcomeUnavailable("financial audit maximum_bytes exceeded")
                blob = _encode(row, remaining)
                used_bytes += len(blob)
                copied.append(blob)
            used_rows += len(rows)
            if complete:
                break
            start = end
        sections.append((section, tuple(copied)))
    result = FinancialAuditPagesV1(metadata_json, tuple(sections))
    roots = sum(
        _decode(blob)["parent_row"] is None for blob in result.section_rows[0][1]
    )
    if root_operations != roots:
        raise OutcomeInvalid("native audit root operation count mismatch")
    if source_rows is not None:
        frontier = result.rows("carry.frontier")[0]
        expected = frontier["retained_source_rows"] + sum(
            header["sections"][s] for s in _CARRY if s.startswith("package.")
        )
        if source_rows != expected:
            raise OutcomeInvalid("native audit carry/package source row count mismatch")
    return result


def collect_bound_hedge_audit_pages(result):
    """Read the canonical committed hedge journal with its original clock."""
    from .financial_actual_clock import FinancialClockBindingV2, METADATA_KEY
    from .financial_hedge import CAPABILITY

    if CAPABILITY not in result.metadata.get("financial_transport_capabilities", ()):
        raise OutcomeUnavailable("physical hedge audit capability required")
    clock = result.metadata.get(METADATA_KEY)
    if type(clock) is not FinancialClockBindingV2:
        raise OutcomeUnavailable("qualified actual clock required for physical hedge audit")
    clock.validate_native(result.native)
    header = _decode(clock.executed.audit_header_json)
    pages = collect_financial_audit_pages(
        header, result.financial_audit_page, maximum_pages=2048,
        maximum_rows=100_000, maximum_bytes=16 * 1024**2, hedge=True,
    )
    clock.clock.bind_pages(pages)
    return pages
