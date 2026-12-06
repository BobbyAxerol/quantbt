"""Reconcile dated venue components against one retained financial owner.

Component inputs are normalized venue facts. This module evaluates the
published account formulas at the retained cutoff. It never admits orders.
"""
from dataclasses import dataclass
from decimal import Decimal, localcontext

from ..contracts._shared import ContractError, content_digest, require_digest
from ..contracts.data import _decimal, _integer
from .financial_execution_binding import is_executed_financial_binding
from .financial_hedge import CAPABILITY as HEDGE_CAPABILITY
from .financial_outcome_pages import collect_financial_audit_pages

OKX_POLICY = "okx-portfolio-risk-unit-merge-2026-12-06"
BINANCE_POLICY = "binance-portfolio-margin-2026-12-06"


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueMarginAuthorityV1:
    account: int
    observed_at: int
    received_at: int
    effective_from: int
    effective_until: int
    maximum_age_ns: int
    formula_revision: str
    source_sha256: str
    venue_policy_sha256: str
    ledger_sha256: str


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxRiskUnitComponentsV1:
    unit: str
    # In USD, ordered MR1, MR2, MR3, MR4, MR5, MR6, MR7, MR9.
    risks: tuple[str, str, str, str, str, str, str, str]


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxPortfolioMarginEvidenceV1:
    authority: VenueMarginAuthorityV1
    adjusted_equity_usd: str
    borrowing_initial_usd: str
    borrowing_maintenance_usd: str
    # Each row is holds, positive-delta orders, negative-delta orders.
    derivatives: tuple[tuple[OkxRiskUnitComponentsV1, ...], ...]
    derivatives_and_spot: tuple[tuple[OkxRiskUnitComponentsV1, ...], ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class BinancePortfolioAssetV1:
    asset: str
    net_native: str
    index_price_usd: str
    # Cumulative USD caps. None is the unbounded final tier.
    tiers: tuple[tuple[str | None, str], ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class BinancePortfolioMarginItemV1:
    item_id: str
    asset: str
    exposure_native: str
    initial_rate: str
    maintenance_rate: str
    deduction_native: str = "0"


@dataclass(frozen=True, slots=True, kw_only=True)
class BinancePortfolioOpenLossV1:
    order_id: str
    adjusted_pay_usd: str
    adjusted_receive_usd: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BinancePortfolioMarginEvidenceV1:
    authority: VenueMarginAuthorityV1
    assets: tuple[BinancePortfolioAssetV1, ...]
    futures_and_loans: tuple[BinancePortfolioMarginItemV1, ...]
    cross_margin_orders: tuple[BinancePortfolioOpenLossV1, ...]


@dataclass(frozen=True, slots=True)
class VenuePortfolioMarginSnapshotV1:
    authority: VenueMarginAuthorityV1
    as_of: int
    adjusted_equity_usd: Decimal
    initial_margin_usd: Decimal
    maintenance_margin_usd: Decimal
    maintenance_ratio: Decimal | None
    components: tuple[tuple[str, Decimal], ...]
    evidence_sha256: str
    scope: str = "VENUE_FORMULA_ON_BOUND_COMPONENTS_V1"


def _invalid(message):
    return ContractError("PORTFOLIO_VENUE_EVIDENCE_INVALID", "venue_evidence", message)


def _number(value, *, signed=False):
    result = _decimal(value, "venue_evidence.amount")
    if not signed and result < 0:
        raise _invalid("a nonnegative amount is required")
    return result


def _records(rows, cls, key):
    if type(rows) is not tuple or len(rows) > 4096 or any(type(row) is not cls for row in rows):
        raise _invalid("expected bounded exact component records")
    identities = [getattr(row, key) for row in rows]
    if (any(type(value) is not str or not value or len(value) > 128 for value in identities)
            or len(set(identities)) != len(identities)):
        raise _invalid("component identities must be explicit and unique")
    return rows


def venue_portfolio_ledger_sha256(result, *, account):
    """Bind validated account facts and working orders across checkpoint restore."""
    _integer(account, "account", 0, 2**32 - 1)
    header = result.financial_audit_metadata()
    if not header or header["capture_status"] != "COMPLETE" or header["financial_status"] != "COMPLETE":
        raise _invalid("complete, priceable native audit required")
    executed = result.metadata.get("financial_execution_binding_v2",
                                   result.metadata.get("financial_execution_binding_v1"))
    if not is_executed_financial_binding(executed):
        raise _invalid("native audit must bind the executed valuation inputs")
    executed.validate_native(result.native)
    if HEDGE_CAPABILITY in result.metadata.get("financial_transport_capabilities", ()):
        raise _invalid("this venue formula receipt requires the fixed net-mode route")
    pages = collect_financial_audit_pages(
        header, result.financial_audit_page, maximum_pages=2048,
        maximum_rows=100_000, maximum_bytes=16 * 1024**2,
    )
    if {row["account"] for row in pages.rows("account.plan_accounts")} != {account}:
        raise _invalid("expected one retained native account with an exact venue scope")
    orders = result.native.order_execution
    book = ()
    if orders is not None:
        columns = ("order_ids", "order_ids_valid", "order_keys", "order_quantities",
                   "order_quantities_valid", "order_terms", "order_terms_valid",
                   "order_times", "order_times_valid", "order_codes", "order_codes_valid", "order_sides", "order_flags")
        book = tuple((name, getattr(orders, name).tolist()) for name in columns)
    # Native audit collection has already checked the process-local owner IDs.
    # Restore assigns new IDs and invalidates execution cursors. The evidence
    # binds the unchanged journal, account frontier and working order terms.
    metadata = pages.metadata()
    metadata.pop("account_owner")
    metadata.pop("carry_account_owner", None)
    process_fields = {"carry.frontier": ("account_owner",),
                      "carry.execution": ("owner", "generation")}
    sections = []
    for section, _ in pages.section_rows:
        rows = pages.rows(section)
        for field in process_fields.get(section, ()):
            for row in rows:
                row.pop(field)
        sections.append((section, rows))
    return content_digest((
        "quantbt.venue-portfolio-ledger.v1", account, executed.request.request_identity,
        executed.request.transport_identity, metadata, sections,
        result.metadata.get("reporting_numeraire"), result.metadata.get("execution_plan"), book,
    ))


def _okx(evidence):
    def modes(rows):
        if type(rows) is not tuple or len(rows) != 3:
            raise _invalid("OKX requires holds and both directional order branches")

        def total(branch):
            loss = Decimal(0)
            for unit in _records(branch, OkxRiskUnitComponentsV1, "unit"):
                if type(unit.risks) is not tuple or len(unit.risks) != 8:
                    raise _invalid("OKX requires explicit MR1–MR7 and MR9 on every risk unit")
                mr1, mr2, mr3, mr4, mr5, mr6, mr7, mr9 = map(_number, unit.risks)
                loss += max(max(mr1, mr2, mr6) + mr3 + mr4 + mr5 + mr9, mr7)
            return loss

        return tuple(total(branch) for branch in rows)

    without_spot, with_spot = modes(evidence.derivatives), modes(evidence.derivatives_and_spot)
    derivatives = min(max(without_spot), max(with_spot))
    borrow_im, borrow_mm = map(_number, (evidence.borrowing_initial_usd, evidence.borrowing_maintenance_usd))
    if borrow_im < borrow_mm:
        raise _invalid("borrowing initial margin must cover its maintenance")
    return (_number(evidence.adjusted_equity_usd, signed=True),
            derivatives * Decimal("1.3") + borrow_im, derivatives + borrow_mm,
            (("derivatives_only_max_usd", max(without_spot)), ("with_spot_max_usd", max(with_spot)),
             ("derivatives_margin_usd", derivatives), ("borrowing_maintenance_usd", borrow_mm)))


def _binance(evidence):
    assets = _records(evidence.assets, BinancePortfolioAssetV1, "asset")
    if not assets:
        raise _invalid("Binance requires a price and tier schedule for each asset in scope")
    indices = {}
    eligible = Decimal(0)
    for row in assets:
        index = _number(row.index_price_usd)
        if not index or type(row.tiers) is not tuple or not 1 <= len(row.tiers) <= 256:
            raise _invalid("Binance requires positive index prices and an explicit tier schedule")
        indices[row.asset] = index
        value = _number(row.net_native, signed=True) * index
        lower = Decimal(0)
        for number, tier in enumerate(row.tiers, 1):
            if type(tier) is not tuple or len(tier) != 2:
                raise _invalid("each collateral tier requires a cap and a rate")
            cap, haircut = tier
            upper = None if cap is None else _number(cap)
            rate = _number(haircut)
            if rate > 1 or (upper is None) != (number == len(row.tiers)) or (upper is not None and upper <= lower):
                raise _invalid("Binance collateral tiers must be ordered and finish unbounded")
            eligible += (max(Decimal(0), (value if upper is None else min(value, upper)) - lower) * rate)
            if upper is not None:
                lower = upper
        eligible += min(Decimal(0), value)
    initial = maintenance = Decimal(0)
    for row in _records(evidence.futures_and_loans, BinancePortfolioMarginItemV1, "item_id"):
        if row.asset not in indices:
            raise _invalid("margin item settlement must have a qualified asset index")
        exposure, im_rate, mm_rate, deduction = map(
            _number, (row.exposure_native, row.initial_rate, row.maintenance_rate, row.deduction_native),
        )
        im, mm = exposure * im_rate, exposure * mm_rate - deduction
        if not 0 <= mm <= im or im_rate < mm_rate:
            raise _invalid("invalid Binance margin rates or deduction for the position tier")
        initial += im * indices[row.asset]
        maintenance += mm * indices[row.asset]
    open_loss = sum((max(Decimal(0), _number(row.adjusted_pay_usd) - _number(row.adjusted_receive_usd))
                     for row in _records(evidence.cross_margin_orders, BinancePortfolioOpenLossV1, "order_id")),
                    Decimal(0))
    return (eligible - open_loss, initial, maintenance,
            (("tiered_equity_usd", eligible), ("open_loss_usd", open_loss)))


def read_venue_portfolio_margin(result, *, account, evidence):
    evidence_type = type(evidence)
    if evidence_type is OkxPortfolioMarginEvidenceV1:
        policy, formula = OKX_POLICY, _okx
    elif evidence_type is BinancePortfolioMarginEvidenceV1:
        policy, formula = BINANCE_POLICY, _binance
    else:
        raise _invalid("expected an exact dated OKX or Binance component packet")
    authority = evidence.authority
    cutoff = result.metadata.get("valuation_asof_ns")
    if type(authority) is not VenueMarginAuthorityV1 or authority.formula_revision != policy:
        raise _invalid("venue formula revision does not match the component packet")
    for name in ("observed_at", "received_at", "effective_from", "effective_until", "maximum_age_ns"):
        _integer(getattr(authority, name), name, 0, 2**63 - 1)
    for name in ("source_sha256", "venue_policy_sha256", "ledger_sha256"):
        require_digest(getattr(authority, name), name)
    if (type(cutoff) is not int or type(authority.account) is not int or authority.account != account
            or not authority.effective_from <= authority.observed_at <= authority.received_at <= cutoff < authority.effective_until
            or cutoff - authority.observed_at > authority.maximum_age_ns):
        raise _invalid("packet account, validity or causal cutoff does not match the native assessment")
    if authority.ledger_sha256 != venue_portfolio_ledger_sha256(result, account=account):
        raise _invalid("venue components do not bind the retained native account and order state")
    with localcontext() as ctx:
        ctx.prec = 256
        equity, initial, maintenance, components = formula(evidence)
        ratio = equity / maintenance if maintenance else None
    return VenuePortfolioMarginSnapshotV1(
        authority, cutoff, equity, initial, maintenance, ratio, components, content_digest(evidence),
    )
