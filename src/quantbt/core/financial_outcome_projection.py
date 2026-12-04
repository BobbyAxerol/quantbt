"""Normalize complete recorded financial facts, without executing an account.

Only the static, flat-opening, single-currency linear profile is admitted here.
Prices and average entries remain raw audit facts, never PnL inputs. Execution
witnesses and conversion to reporting amounts belong to the source adapter.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from fractions import Fraction
import re

from .financial_outcome_pages import FinancialAuditPagesV1
from .financial_position_episodes import (
    FinancialEpisodeProjectionV1,
    FinancialPositionFillV1,
    project_financial_position_episodes,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable

__all__ = ["FinancialRecordedProjectionV1", "project_recorded_financial_pages"]

_DECIMAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?\Z", re.ASCII)
_ROUNDING = {"Exact", "Floor", "Ceiling", "TowardZero", "HalfEven"}
_PRICE_DOMAINS = {"Positive", "Nonnegative", "Signed", "Bounded"}
_OTHER_BUCKETS = (
    "reserved",
    "locked",
    "principal",
    "interest",
    "receivable",
    "payable",
)
_PROFILE_SECTIONS = {
    "account.operations",
    "account.fees",
    "account.plan_accounts",
    "account.plan_currencies",
    "account.plan_instruments",
    "account.opening_balances",
    "account.terminal_balances",
    "account.opening_positions",
    "account.terminal_positions",
    "account.cash_postings",
    "account.position_postings",
    "account.discrepancies",
}


def _unsigned(value, name, bits):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise OutcomeInvalid("exact native unsigned integer required: " + name)


def _signed(value, name):
    if type(value) is not int or not -(1 << 63) <= value < 1 << 63:
        raise OutcomeInvalid("exact native signed integer required: " + name)


def _positive_decimal(value, name):
    if type(value) is not str or _DECIMAL.fullmatch(value) is None:
        raise OutcomeInvalid("positive exact native decimal required: " + name)
    try:
        positive = Fraction(value) > 0
    except (ValueError, ZeroDivisionError) as error:
        raise OutcomeInvalid("invalid exact native decimal: " + name) from error
    if not positive:
        raise OutcomeInvalid("positive exact native decimal required: " + name)


def _instruments(rows, currency):
    if type(rows) is not tuple:
        raise OutcomeInvalid("immutable native instrument units required")
    seen = set()
    for row in rows:
        if type(row) is not tuple or len(row) != 6:
            raise OutcomeInvalid("exact native instrument unit row required")
        instrument, settlement, quantity, multiplier, product, domain = row
        _unsigned(instrument, "instrument", 32)
        _unsigned(settlement, "settlement", 16)
        if instrument in seen:
            raise OutcomeInvalid("duplicate declared native instrument")
        seen.add(instrument)
        _positive_decimal(quantity, "quantity quantum")
        _positive_decimal(multiplier, "multiplier")
        if type(product) is not str or product not in {"Linear", "Premium", "Inverse"}:
            raise OutcomeInvalid("unknown native instrument product")
        if type(domain) is not str or domain not in _PRICE_DOMAINS:
            raise OutcomeInvalid("unknown native instrument price domain")
        if settlement != currency or product != "Linear":
            raise OutcomeUnavailable(
                "only common-currency Linear instruments supported"
            )
    return seen


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialRecordedProjectionV1:
    account: int
    currency: int
    quantum: str
    rounding: str
    instruments: tuple[tuple[int, int, str, str, str, str], ...]
    opening_available_count: int
    terminal_available_count: int
    projection: FinancialEpisodeProjectionV1

    def __post_init__(self):
        self.validate()

    def validate(self):
        if type(self) is not FinancialRecordedProjectionV1:
            raise OutcomeInvalid("exact FinancialRecordedProjectionV1 required")
        _unsigned(self.account, "account", 32)
        _unsigned(self.currency, "currency", 16)
        if self.currency != 0:
            raise OutcomeInvalid("singleton native currency must be index zero")
        _positive_decimal(self.quantum, "currency quantum")
        if type(self.rounding) is not str or self.rounding not in _ROUNDING:
            raise OutcomeInvalid("unknown native currency rounding")
        instruments = _instruments(self.instruments, self.currency)
        _signed(self.opening_available_count, "opening Available")
        _signed(self.terminal_available_count, "terminal Available")
        if type(self.projection) is not FinancialEpisodeProjectionV1:
            raise OutcomeInvalid("exact native episode projection required")
        self.projection.validate()
        if self.projection.currency != self.currency:
            raise OutcomeInvalid("recorded projection currency mismatch")
        for row in self.projection.episodes:
            if row.account != self.account or row.instrument not in instruments:
                raise OutcomeInvalid(
                    "episode outside declared account/instrument units"
                )
        for account, instrument, _, _ in self.projection.terminal_positions:
            if account != self.account or instrument not in instruments:
                raise OutcomeInvalid("terminal position outside declared native units")
        if (
            self.terminal_available_count - self.opening_available_count
            != self.projection.net_count
        ):
            raise OutcomeInvalid(
                "recorded Available cash and projection do not reconcile"
            )

    def __reduce__(self):
        self.validate()
        return (
            _restore_recorded_projection,
            ({item.name: getattr(self, item.name) for item in fields(self)},),
        )


def _restore_recorded_projection(values):
    return FinancialRecordedProjectionV1(**values)


def _position_rows(rows, account, instruments, *, opening=False, allow_carry_in=False):
    result, seen = [], set()
    for row in rows:
        key = row["account"], row["instrument"]
        if key[0] != account or key[1] not in instruments or key in seen:
            raise OutcomeInvalid("unknown or duplicate native position key")
        seen.add(key)
        if opening and row["lots"] != 0 and not allow_carry_in:
            raise OutcomeUnavailable(
                "carry-in position needs complete lifetime authority"
            )
        result.append((*key, row["lots"], row["realized_native_count"]))
    return tuple(sorted(result))


def _balance(rows, account, currency):
    if len(rows) != 1:
        raise OutcomeInvalid("complete singleton opening/terminal balance row required")
    row = rows[0]
    if row["account"] != account or row["currency"] != currency:
        raise OutcomeInvalid("native balance account/currency mismatch")
    if any(row[name] != 0 for name in _OTHER_BUCKETS):
        raise OutcomeUnavailable(
            "non-Available balances require broader financial authority"
        )
    return row["available"]


def _fills(pages, metadata, account, currency, instruments):
    operations = pages.rows("account.operations")
    for operation in operations:
        if operation["kind"] != "PositionFill" or operation["parent_row"] is not None:
            raise OutcomeUnavailable(
                "only original static PositionFill roots supported"
            )
        if operation["reservation_use_id"] is not None:
            raise OutcomeUnavailable("reserved fills require obligation authority")
    postings = pages.rows("account.position_postings")
    if len(postings) != len(operations):
        raise OutcomeInvalid(
            "every actual operation needs exactly one position posting"
        )
    count = metadata["original_nonzero_fill_count"]
    if count is None:
        raise OutcomeUnavailable("original nonzero fill counter is unknown")
    if (
        count != len(operations)
        or metadata["account_generation"] != len(operations)
        or metadata["last_committed_operation"]
        != (operations[-1]["operation_id"] if operations else None)
        or metadata["last_available_at"]
        != (operations[-1]["available_at"] if operations else None)
    ):
        raise OutcomeInvalid("static actual-operation header/counter mismatch")
    fees = [[] for _ in operations]
    fee_rows = pages.rows("account.fees")
    for row in fee_rows:
        index = row["operation_row"]
        if index >= len(operations) or row["ordinal"] != len(fees[index]):
            raise OutcomeInvalid("exact operation/ordinal fee join required")
        if row["currency"] != currency:
            raise OutcomeUnavailable(
                "foreign fee requires recorded conversion authority"
            )
        fees[index].append((row["currency"], row["count"], row["source_id"]))
    result, identities, sources = [], set(), set()
    for index, (operation, posting) in enumerate(
        zip(operations, postings, strict=True)
    ):
        if (
            operation["row"] != index
            or operation["root_row"] != index
            or posting["row"] != index
            or operation["operation_id"] in identities
            or operation["source_event_id"] in sources
        ):
            raise OutcomeInvalid(
                "unique static operation root/source identity required"
            )
        identities.add(operation["operation_id"])
        sources.add(operation["source_event_id"])
        if any(
            posting[name] != operation[name]
            for name in (
                "operation_id",
                "source_event_id",
                "economic_at",
                "available_at",
                "account",
                "instrument",
            )
        ):
            raise OutcomeInvalid("actual operation/position posting identity mismatch")
        if (
            operation["account"] != account
            or operation["instrument"] not in instruments
            or operation["lots"] == 0
            or posting["after_lots"] - posting["before_lots"] != operation["lots"]
        ):
            raise OutcomeInvalid("actual operation owner/instrument/lot delta mismatch")
        result.append(
            FinancialPositionFillV1(
                operation_id=operation["operation_id"],
                source_event_id=operation["source_event_id"],
                account=account,
                instrument=operation["instrument"],
                currency=currency,
                economic_at=posting["economic_at"],
                available_at=posting["available_at"],
                before_lots=posting["before_lots"],
                after_lots=posting["after_lots"],
                before_realized_count=posting["before_realized_native_count"],
                after_realized_count=posting["after_realized_native_count"],
                fees=tuple(fees[index]),
            )
        )
    if sum(len(fill.fees) for fill in result) != len(fee_rows):
        raise OutcomeInvalid("actual fee population was not joined exactly once")
    return operations, tuple(result)


def _cash(pages, operations, fills, opening, terminal, projection):
    known = {operation["operation_id"]: operation for operation in operations}
    deltas, last, previous = {}, opening, -1
    for row in pages.rows("account.cash_postings"):
        operation = known.get(row["operation_id"])
        if (
            operation is None
            or any(
                row[name] != operation[name]
                for name in (
                    "source_event_id",
                    "economic_at",
                    "available_at",
                    "definition_revision",
                    "account",
                )
            )
            or row["currency"] != projection.currency
        ):
            raise OutcomeInvalid("actual cash posting operation/clock/owner mismatch")
        if row["bucket"] != "Available":
            raise OutcomeUnavailable("non-Available postings require broader authority")
        if (
            operation["row"] < previous
            or row["before_count"] != last
            or row["before_count"] == row["after_count"]
        ):
            raise OutcomeInvalid("native cash journal order/continuity mismatch")
        previous = operation["row"]
        last = row["after_count"]
        identity = row["operation_id"]
        deltas[identity] = deltas.get(identity, 0) + last - row["before_count"]
    for fill in fills:
        if deltas.get(fill.operation_id, 0) != (
            fill.after_realized_count - fill.before_realized_count - fill.fee_count
        ):
            raise OutcomeInvalid("per-operation native realized/fee/cash mismatch")
    if last != terminal or terminal - opening != projection.net_count:
        raise OutcomeInvalid(
            "terminal Available cash does not reconcile exact projection"
        )


def _recorded_context(pages, *, reporting_currency, allow_carry_in=False, allow_bookkeeping=False,
                      _extra_sections=frozenset()):
    """Validate common scope/units without choosing a journal attribution lens."""
    if type(pages) is not FinancialAuditPagesV1:
        raise OutcomeInvalid("exact FinancialAuditPagesV1 required")
    pages.validate()
    metadata = pages.metadata()
    if (
        metadata["capture_status"] != "COMPLETE"
        or metadata["financial_status"] != "COMPLETE"
    ):
        raise OutcomeUnavailable(
            "complete capture and COMPLETE financial status required"
        )
    _unsigned(reporting_currency, "reporting currency", 16)
    allowed = _PROFILE_SECTIONS | ({"account.resources", "account.opening_reservations",
        "account.terminal_reservations", "account.opening_reservation_resources",
        "account.terminal_reservation_resources"} if allow_bookkeeping else set())
    if type(_extra_sections) is not frozenset or any(type(s) is not str for s in _extra_sections):
        raise OutcomeInvalid('exact immutable domain section roster required')
    allowed |= _extra_sections
    if any(
        count
        for name, count in metadata["sections"].items()
        if name not in allowed
    ):
        raise OutcomeUnavailable(
            "carry/products/orders/flows/reservations are unsupported"
        )
    accounts, currencies = (
        pages.rows("account.plan_accounts"),
        pages.rows("account.plan_currencies"),
    )
    if len(accounts) != 1 or len(currencies) != 1:
        raise OutcomeUnavailable(
            "one physical account and declared native currency required"
        )
    account, currency = accounts[0]["account"], currencies[0]["currency"]
    _unsigned(account, "account", 32)
    if currency != 0:
        raise OutcomeInvalid("singleton declared native currency must be index zero")
    if reporting_currency != currency:
        raise OutcomeUnavailable(
            "reporting currency requires recorded conversion authority"
        )
    units = tuple(
        tuple(
            row[name]
            for name in (
                "instrument",
                "settlement",
                "quantity_quantum",
                "multiplier",
                "product",
                "price_domain",
            )
        )
        for row in pages.rows("account.plan_instruments")
    )
    instruments = _instruments(units, currency)
    opening_positions = _position_rows(
        pages.rows("account.opening_positions"), account, instruments, opening=True, allow_carry_in=allow_carry_in
    )
    terminal_positions = _position_rows(
        pages.rows("account.terminal_positions"), account, instruments
    )
    opening = _balance(pages.rows("account.opening_balances"), account, currency)
    terminal = _balance(pages.rows("account.terminal_balances"), account, currency)
    return (
        metadata,
        account,
        currency,
        units,
        instruments,
        opening_positions,
        terminal_positions,
        opening,
        terminal,
    )


def project_recorded_financial_pages(pages, *, reporting_currency):
    """Join all actual facts; no original request, price arithmetic or account replay."""
    (
        metadata,
        account,
        currency,
        units,
        instruments,
        opening_positions,
        terminal_positions,
        opening,
        terminal,
    ) = _recorded_context(pages, reporting_currency=reporting_currency)
    operations, fills = _fills(pages, metadata, account, currency, instruments)
    currencies = pages.rows("account.plan_currencies")
    if len(operations) > pages.rows("account.plan_accounts")[0]["maximum_operations"]:
        raise OutcomeInvalid("actual operations exceed declared account capacity")
    projection = project_financial_position_episodes(
        fills,
        currency=currency,
        opening_ns=metadata["declared_opening_at"],
        closing_ns=metadata["requested_as_of"],
        opening_positions=opening_positions,
    )
    if (
        projection.terminal_positions != terminal_positions
        or projection.gross_count
        != (
            sum(row[3] for row in terminal_positions)
            - sum(row[3] for row in opening_positions)
        )
    ):
        raise OutcomeInvalid("actual terminal inventory/realized count mismatch")
    _cash(pages, operations, fills, opening, terminal, projection)
    return FinancialRecordedProjectionV1(
        account=account,
        currency=currency,
        quantum=currencies[0]["quantum"],
        rounding=currencies[0]["rounding"],
        instruments=units,
        opening_available_count=opening,
        terminal_available_count=terminal,
        projection=projection,
    )
