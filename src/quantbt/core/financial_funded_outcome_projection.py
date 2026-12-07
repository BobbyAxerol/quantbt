"""Normalize original funded financial pages without executing an account.

Funding uses final native payment vintages and their retained carry chronology.
Realized counts, signed fill fees and Available/Reserved journals remain native
facts; prices and funding estimates are never PnL or cash inputs.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

from .financial_funding_attribution import (
    FinancialFundingAttributionV1,
    _digest,
    attribute_financial_funding,
)
from .financial_order_outcome_projection import (
    _cash,
    _context,
    _discharged,
    _fills,
    _links,
    _members,
    _operations,
)
from .financial_outcome_pages import FinancialAuditPagesV1
from .financial_outcome_projection import (
    _ROUNDING,
    _balance,
    _instruments,
    _position_rows,
    _positive_decimal,
    _signed,
    _unsigned,
)
from .financial_position_episodes import (
    FinancialEpisodeProjectionV1,
    project_financial_position_episodes,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable

__all__ = [
    "FinancialFundedRecordedProjectionV1",
    "project_funded_financial_pages",
]


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialFundedRecordedProjectionV1:
    account: int
    currency: int
    quantum: str
    rounding: str
    instruments: tuple[tuple[int, int, str, str, str, str], ...]
    opening_available_count: int
    terminal_available_count: int
    projection: FinancialEpisodeProjectionV1
    funding: FinancialFundingAttributionV1

    def __post_init__(self):
        self.validate()

    def validate(self):
        if type(self) is not FinancialFundedRecordedProjectionV1:
            raise OutcomeInvalid("exact FinancialFundedRecordedProjectionV1 required")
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
        if type(self.funding) is not FinancialFundingAttributionV1:
            raise OutcomeInvalid("exact financial funding attribution required")
        self.projection.validate()
        self.funding.validate()
        if self.projection.currency != self.currency or (
            self.funding.account,
            self.funding.currency,
        ) != (self.account, self.currency):
            raise OutcomeInvalid("funded projection account/currency mismatch")
        for row in self.projection.episodes:
            if row.account != self.account or row.instrument not in instruments:
                raise OutcomeInvalid(
                    "episode outside declared account/instrument units"
                )
        for account, instrument, _, _ in self.projection.terminal_positions:
            if account != self.account or instrument not in instruments:
                raise OutcomeInvalid("terminal position outside declared native units")
        if self.funding.projection_identity != _digest(
            self.projection.to_metadata()
        ) or tuple(row[0] for row in self.funding.episode_amounts) != tuple(
            row.trade_id for row in self.projection.episodes
        ):
            raise OutcomeInvalid(
                "funding attribution episode/projection identity mismatch"
            )
        if (
            self.terminal_available_count - self.opening_available_count
            != self.projection.net_count + self.funding.funding_count
        ):
            raise OutcomeInvalid(
                "funded Available cash and projection do not reconcile"
            )

    def __reduce__(self):
        self.validate()
        return (
            _restore_funded_recorded_projection,
            ({item.name: getattr(self, item.name) for item in fields(self)},),
        )


def _restore_funded_recorded_projection(values):
    return FinancialFundedRecordedProjectionV1(**values)


def project_funded_financial_pages(
    pages, chronology, *, reporting_currency, clock=None
) -> FinancialFundedRecordedProjectionV1:
    """Join every original fill, funding root and native journal on unchanged pages."""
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
    if metadata["groups"]["carry_package"]["status"] != "COMPLETE":
        raise OutcomeUnavailable("complete native financial carry context required")
    execution = pages.rows("carry.execution")[0]["configured"]
    _context(pages, metadata, funding=True, execution=execution)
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
        pages.rows("account.opening_positions"), account, instruments, opening=True
    )
    terminal_positions = _position_rows(
        pages.rows("account.terminal_positions"), account, instruments
    )
    _discharged(pages, account, currency)
    opening = _balance(pages.rows("account.opening_balances"), account, currency)
    terminal = _balance(pages.rows("account.terminal_balances"), account, currency)
    for row in pages.rows("account.discrepancies"):
        if (
            row.get("account", account) != account
            or row.get("currency", currency) != currency
        ):
            raise OutcomeInvalid("native diagnostic account/currency mismatch")
    estimates = set()
    for row in pages.rows("carry.estimates"):
        key = row["account"], row["instrument"]
        if (
            key in estimates
            or key[0] != account
            or key[1] not in instruments
            or row["at"] > metadata["requested_as_of"]
        ):
            raise OutcomeInvalid(
                "native funding estimate owner/instrument/clock mismatch"
            )
        estimates.add(key)
    operations, known = _operations(
        pages, metadata, account, accounts[0]["maximum_operations"], funding=True
    )
    fees, resources = _members(pages, operations, currency, funding=True)
    fills = _fills(pages, metadata, known, fees, account, currency, instruments)
    if execution:
        _links(pages, fills, known)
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
    funding = attribute_financial_funding(pages, fills, projection, chronology, clock=clock)
    cash_delta = _cash(
        pages,
        operations,
        known,
        fills,
        resources,
        account,
        currency,
        opening,
        terminal,
        funding=funding,
    )
    if (
        cash_delta != terminal - opening
        or cash_delta != projection.net_count + funding.funding_count
    ):
        raise OutcomeInvalid(
            "global funded Available+Reserved exact conservation failed"
        )
    return FinancialFundedRecordedProjectionV1(
        account=account,
        currency=currency,
        quantum=currencies[0]["quantum"],
        rounding=currencies[0]["rounding"],
        instruments=units,
        opening_available_count=opening,
        terminal_available_count=terminal,
        projection=projection,
        funding=funding,
    )
