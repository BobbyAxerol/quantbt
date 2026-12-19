"""Owner views over the original native account and its retained postings."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from ..contracts._shared import ContractError, canonical_json
from ..contracts.numeric import DecimalQuantumV1

from ._binding import RunManifest
from ._capital import CapitalDecision, CapitalView
from ._contribution_returns import AlphaReturn, ClaimBoundary, owner_returns


@dataclass(frozen=True, slots=True)
class AlphaContribution:
    alpha_id: str
    net_lots: Mapping[int, int]
    realized_count: int
    fee_count: int
    funding_count: int
    unrealized: float | None
    funded_claim_count: int
    operation_ids: tuple[int, ...]
    order_ids: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class AlphaPortfolioResult:
    manifest: RunManifest
    native_result: object
    capital: CapitalView
    capital_decisions: tuple[CapitalDecision, ...]
    physical_account: int
    cash_quantum: str
    signed_attribution_residual: Decimal | None
    _alphas: Mapping[str, AlphaContribution]
    claim_boundaries: tuple[ClaimBoundary, ...]
    alpha_returns: Mapping[str, AlphaReturn]

    @property
    def nav(self):
        return self.native_result.nav

    def account(self, account: int):
        if type(account) is not int or account != self.physical_account:
            raise ContractError("UNKNOWN_ACCOUNT", "account", "this portfolio has one bound physical account")
        return self.native_result

    def alpha(self, alpha_id: str) -> AlphaContribution:
        if alpha_id not in self._alphas:
            raise ContractError("UNKNOWN_ALPHA", "alpha", "alpha is absent from this run")
        return self._alphas[alpha_id]

    @property
    def account_observation_digest(self) -> str:
        """Native valuation and flow revision for a bound APF manifest."""
        from ._research_evidence import account_observation_digest

        return account_observation_digest(self)

    def to_account_evidence(self, *, spec, manifest):
        """Read the retained full-account path through the existing APF contract."""
        from ._research_evidence import account_evidence

        return account_evidence(self, spec=spec, manifest=manifest)

    def export_attribution(self, path: str | Path) -> None:
        """Export exact owner IDs and native integer counts as decimal strings."""
        payload = {
            "schema": "quantbt.mac.attribution.v1",
            "run_sha256": self.manifest.run_sha256,
            "report_sha256": self.manifest.report_sha256,
            "physical_account": str(self.physical_account),
            "cash_quantum": self.cash_quantum,
            "nav": self.nav,
            "attribution_residual": self.signed_attribution_residual,
            "treasury_count": str(self.capital.treasury),
            "alphas": [
                {"alpha": row.alpha_id,
                 "net_lots": tuple((str(instrument), str(lots)) for instrument, lots in row.net_lots.items()),
                 "realized_count": str(row.realized_count),
                 "fee_count": str(row.fee_count),
                 "funding_count": str(row.funding_count),
                 "unrealized": row.unrealized,
                 "funded_claim_count": str(row.funded_claim_count),
                 "return_status": self.alpha_returns[row.alpha_id].status,
                 "flow_adjusted_return": self.alpha_returns[row.alpha_id].total_return,
                 "capital_boundary_ids": tuple(map(str, self.alpha_returns[row.alpha_id].capital_boundary_ids)),
                 "operation_ids": tuple(map(str, row.operation_ids)),
                 "order_ids": tuple(map(str, row.order_ids))}
                for row in self._alphas.values()
            ],
        }
        Path(path).write_text(canonical_json(payload) + "\n", encoding="utf-8")


def _audit_rows(result, section):
    start = 0
    while start is not None:
        page = result.financial_audit_page(section, start)
        yield from page["rows"]
        start = page["next_start"]


def _unrealized(result, account, instrument_owners, terminal_lots, owners):
    totals = dict.fromkeys(owners, 0.)
    history = result.observation_history
    if history is None or not history.complete:
        return {alpha: None if any(terminal_lots[alpha].values()) else 0. for alpha in owners}
    buffers = history.buffers
    low, high = map(int, buffers["position_offsets"][-2:])
    seen = set()
    for index in range(low, high):
        physical, instrument = map(int, buffers["position_keys"][index])
        if physical != account or instrument not in instrument_owners:
            raise ContractError("OWNER_ATTRIBUTION", "positions", "terminal native position lies outside the bound instruments")
        alpha = instrument_owners[instrument]
        if terminal_lots[alpha].get(instrument, 0) == 0:
            continue
        if not bool(buffers["position_valid"][index]):
            totals[alpha] = None
        elif totals[alpha] is not None:
            totals[alpha] += float(buffers["position_value"][index])
        seen.add(instrument)
    for alpha, lots in terminal_lots.items():
        if any(quantity and instrument not in seen for instrument, quantity in lots.items()):
            totals[alpha] = None
    return totals


def portfolio_result(bound, result, controller, orders, boundaries):
    account = bound.physical_account
    symbols = {symbol: alpha for alpha, keys in bound.ownership for symbol in keys}
    bindings = bound.market.request.financial.order_bundle.instruments
    instrument_owners = {row.instrument: symbols[row.symbol] for row in bindings}
    owners = tuple(alpha for alpha, _ in bound.ownership)
    lots = {alpha: {} for alpha in owners}
    for row in _audit_rows(result, "account.terminal_positions"):
        instrument = row["instrument"]
        if row["account"] != account or instrument not in instrument_owners:
            raise ContractError("OWNER_ATTRIBUTION", "positions", "terminal position has no approved owner")
        lots[instrument_owners[instrument]][instrument] = row["lots"]
    unrealized = _unrealized(result, account, instrument_owners, lots, owners)

    entitlement_owners = {row["entitlement_id"]: instrument_owners[row["instrument"]]
                          for row in _audit_rows(result, "carry.entitlements")}
    funding_owners = {row["payment_id"]: entitlement_owners[row["entitlement"]]
                      for row in _audit_rows(result, "carry.funding_payments")}
    for row in bound.market.request.financial.carry_bundle.events:
        if row.kind == "funding_correction" and row.payload[0] in funding_owners:
            funding_owners[row.event_id] = funding_owners[row.payload[0]]
    execution_owners = {}
    for row in _audit_rows(result, "carry.execution_links"):
        operation_id = row["operation_id"]
        alpha = orders.get(row["order_id"])
        if operation_id is not None and alpha is not None:
            if execution_owners.setdefault(operation_id, alpha) != alpha:
                raise ContractError("OWNER_ATTRIBUTION", "operations", "native operation has conflicting order owners")
    operation_rows = {}
    capital_rows = set()
    operations = []
    operation_ids = {alpha: [] for alpha in owners}
    funding = dict.fromkeys(owners, 0)
    for row in _audit_rows(result, "account.operations"):
        operation_id = row["operation_id"]
        kind = row["kind"]
        alpha = execution_owners.get(operation_id)
        if kind == "PositionFill":
            owner = instrument_owners[row["instrument"]]
            if alpha is not None and owner != alpha:
                raise ContractError("OWNER_ATTRIBUTION", "operations", "execution and instrument ownership disagree")
            alpha = owner
        elif kind == "SettledCashflow" and row["channel"] == "Funding":
            alpha = funding_owners[row["correlation_id"]]
            funding[alpha] += row["count"]
        elif kind == "Capital":
            capital_rows.add(row["row"])
        elif kind == "Fee":
            alpha = alpha or funding_owners.get(row["correlation_id"])
        operations.append((row["row"], operation_id, alpha,
                           row["count"] if kind == "SettledCashflow" and row["channel"] == "Funding" else 0))
        if alpha is not None:
            operation_rows[row["row"]] = alpha
            operation_ids[alpha].append(operation_id)

    realized = dict.fromkeys(owners, 0)
    realized_by_operation = {}
    for row in _audit_rows(result, "account.position_postings"):
        alpha = instrument_owners[row["instrument"]]
        delta = row["after_realized_native_count"] - row["before_realized_native_count"]
        realized[alpha] += delta
        key = row["operation_id"]
        realized_by_operation[key] = realized_by_operation.get(key, 0) + delta
    fees = dict.fromkeys(owners, 0)
    fees_by_row = {}
    capital_fees = 0
    for row in _audit_rows(result, "account.fees"):
        alpha = operation_rows.get(row["operation_row"])
        if alpha is not None:
            fees[alpha] += row["count"]
            key = row["operation_row"]
            fees_by_row[key] = fees_by_row.get(key, 0) + row["count"]
        elif row["operation_row"] in capital_rows:
            # Claims + treasury track gross external principal. The fee
            # belongs to the physical account, never to a particular sleeve.
            capital_fees += row["count"]

    cash_quantum = bound.market.request.financial.currencies[0].quantum
    quantum = DecimalQuantumV1(cash_quantum)
    view = controller.view()
    contributions = MappingProxyType({alpha: AlphaContribution(
        alpha, MappingProxyType(dict(sorted(lots[alpha].items()))), realized[alpha], fees[alpha],
        funding[alpha], unrealized[alpha], view.claims[alpha], tuple(operation_ids[alpha]),
        tuple(key for key, owner in orders.items() if owner == alpha),
    ) for alpha in owners})
    residual = None
    if result.nav is not None and all(row.unrealized is not None for row in contributions.values()):
        baseline = view.treasury + sum(view.claims.values())
        booked = sum(realized.values()) - sum(fees.values()) - capital_fees + sum(funding.values())
        implied = quantum.amount(baseline + booked) + sum(Decimal(str(x)) for x in unrealized.values())
        residual = Decimal(str(result.nav)) - implied

    operation_cash = (
        (operation, alpha, capital + realized_by_operation.get(operation, 0) - fees_by_row.get(row, 0))
        for row, operation, alpha, capital in operations
    )
    returns = MappingProxyType(owner_returns(
        result, boundaries, operation_cash, instrument_owners, contributions, quantum, account,
    ))
    return AlphaPortfolioResult(bound.manifest, result, view, controller.decisions, account, cash_quantum,
                                residual, contributions, tuple(boundaries), returns)
