"""Bounded Binance Portfolio Margin post-IOC allocation and fact replay."""

from dataclasses import dataclass, replace
from fractions import Fraction
from math import isfinite
from struct import pack, unpack
from typing import Literal

from ..contracts._shared import content_digest, require_digest
from ..contracts.numeric import validate_rate
from .carry import CarryEvent
from .financial_audit import FinancialAuditedReplayRequestV2
from .financial_replay import FinancialOperation, FinancialPrice
from .financial_transport import FinancialExecutionRequestV1
from .order_execution import _decimal, _integer, _I64_MAX, _I64_MIN, _U16_MAX, _U32_MAX

_MAX_EXACT_POSITION_LOTS = (1 << 53) - 1


def binance_takeover_scope(
    *, event_id: int, source_id: int, at_ns: int, account: int, fund: int, settlement: int,
    maximum_coverage_count: int, source_sha256: str,
) -> CarryEvent:
    """Declare a passive fund wallet before any linked IOC has executed."""
    _integer(at_ns, "at_ns", _I64_MIN, _I64_MAX)
    _integer(account, "account", high=_U32_MAX)
    _integer(fund, "fund", high=_U32_MAX)
    _integer(settlement, "settlement", high=_U16_MAX)
    _integer(maximum_coverage_count, "maximum_coverage_count", high=_I64_MAX)
    if account == fund:
        raise ValueError("Binance Insurance Fund must be a separate settlement wallet")
    return CarryEvent(event_id, "order_binance_takeover_scope_v1",
        (account, fund, settlement, maximum_coverage_count), at_ns, at_ns, source_id, 0,
        law=require_digest(source_sha256), received_at=at_ns)


@dataclass(frozen=True, slots=True, kw_only=True)
class BinancePostIocPositionV1:
    """A terminal IOC's residual one-way position and its decision frontier.

    ``ioc_receipt_sha256`` identifies caller-supplied evidence in the legacy
    mandate. For a native-verified mandate, use the digest returned by the
    financial stream's ``binance_ioc_receipt_sha256`` reader.
    """

    account: int
    instrument: int
    settlement: int
    remaining_lots: int
    cutoff_ns: int
    ioc_terminal_at_ns: int
    ioc_received_at_ns: int
    mark: FinancialPrice
    bankruptcy_price: str
    ioc_receipt_sha256: str
    policy_sha256: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BinanceInsuranceCapacityV1:
    """Authorized lot and loss budgets, denominated in the settlement wallet."""

    account: int
    instrument: int
    settlement: int
    maximum_lots: int
    available_count: int
    coverage_per_lot_count: int
    mark_revision: int
    available_at_ns: int
    source_sha256: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BinanceAdlPositionV1:
    """One candidate from the ordinary Portfolio Margin ADL population.

    Both PnL and account equity must use the same settlement quantum and mark.
    Delta Neutral accounts need a qualified priority policy outside this model.
    """

    account: int
    instrument: int
    settlement: int
    signed_lots: int
    maximum_reducible_lots: int
    unrealized_pnl_count: int
    account_equity_count: int
    mark_revision: int
    available_at_ns: int
    source_sha256: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BinanceCloseoutAllocationV1:
    stage: Literal["insurance_fund", "adl"]
    counterparty: int
    lots: int
    price: str
    coverage_count: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BinancePostIocCloseoutV1:
    position: BinancePostIocPositionV1
    fund: BinanceInsuranceCapacityV1
    candidates: tuple[BinanceAdlPositionV1, ...]
    allocations: tuple[BinanceCloseoutAllocationV1, ...]
    unallocated_lots: int
    unused_coverage_count: int

    @property
    def fingerprint(self) -> str:
        return content_digest(("quantbt.binance-post-ioc-closeout.v1", self))


def _scope_row(position, row):
    _integer(row.account, "account", high=_U32_MAX)
    _integer(row.instrument, "instrument", high=_U32_MAX)
    _integer(row.settlement, "settlement", high=_U16_MAX)
    _integer(row.mark_revision, "mark_revision", low=1, high=_I64_MAX)
    _integer(row.available_at_ns, "available_at_ns", _I64_MIN, _I64_MAX)
    require_digest(row.source_sha256, "source_sha256")
    if (row.account == position.account or row.instrument != position.instrument
            or row.settlement != position.settlement
            or row.mark_revision != position.mark.revision):
        raise ValueError("closeout authority has a different account, instrument, settlement or mark scope")
    if not position.mark.available_at <= row.available_at_ns <= position.cutoff_ns:
        raise ValueError("closeout authority is unavailable at the decision cutoff")


def allocate_binance_post_ioc(
    *, position: BinancePostIocPositionV1,
    fund: BinanceInsuranceCapacityV1,
    candidates: tuple[BinanceAdlPositionV1, ...] = (),
) -> BinancePostIocCloseoutV1:
    """Allocate whole residual lots to qualified fund capacity, then to the ADL queue.

    This model ranks profitable opposing positions by PnL divided by Portfolio
    Margin account equity. An exact tie uses ascending account ID. All authority
    belongs to the supplied post-IOC snapshot.
    """
    if type(position) is not BinancePostIocPositionV1 or type(fund) is not BinanceInsuranceCapacityV1:
        raise TypeError("closeout requires typed post-IOC position and Insurance Fund capacity")
    if type(candidates) is not tuple or any(type(row) is not BinanceAdlPositionV1 for row in candidates):
        raise TypeError("ADL candidates must be an immutable tuple of BinanceAdlPositionV1 records")
    _integer(position.account, "account", high=_U32_MAX)
    _integer(position.instrument, "instrument", high=_U32_MAX)
    _integer(position.settlement, "settlement", high=_U16_MAX)
    _integer(position.remaining_lots, "remaining_lots", -_MAX_EXACT_POSITION_LOTS, _MAX_EXACT_POSITION_LOTS)
    for field in ("cutoff_ns", "ioc_terminal_at_ns", "ioc_received_at_ns"):
        _integer(getattr(position, field), field, _I64_MIN, _I64_MAX)
    if not position.ioc_terminal_at_ns <= position.ioc_received_at_ns <= position.cutoff_ns:
        raise ValueError("post-IOC allocation requires a received terminal IOC by the cutoff")
    mark = position.mark
    if type(mark) is not FinancialPrice or type(mark.value) not in (float, int):
        raise TypeError("post-IOC closeout requires a typed committed mark")
    for field in ("economic_at", "available_at"):
        _integer(getattr(mark, field), field, _I64_MIN, _I64_MAX)
    _integer(mark.maximum_age_ns, "maximum_age_ns", high=_I64_MAX)
    _integer(mark.revision, "revision", low=1, high=_I64_MAX)
    if (not isfinite(mark.value) or mark.value <= 0
            or not mark.economic_at <= mark.available_at <= position.cutoff_ns
            or position.cutoff_ns - mark.economic_at > mark.maximum_age_ns):
        raise ValueError("post-IOC closeout requires a current available positive mark")
    _decimal(position.bankruptcy_price, "bankruptcy_price", positive=True)
    require_digest(position.ioc_receipt_sha256, "ioc_receipt_sha256")
    require_digest(position.policy_sha256, "policy_sha256")

    _scope_row(position, fund)
    for field in ("available_count", "coverage_per_lot_count", "maximum_lots"):
        _integer(getattr(fund, field), field, high=_I64_MAX)
    seen = {fund.account}
    eligible = []
    for row in candidates:
        _scope_row(position, row)
        if row.account in seen:
            raise ValueError("duplicate ADL account or Insurance Fund owner")
        seen.add(row.account)
        _integer(row.signed_lots, "signed_lots", -_MAX_EXACT_POSITION_LOTS, _MAX_EXACT_POSITION_LOTS)
        _integer(row.maximum_reducible_lots, "maximum_reducible_lots", high=abs(row.signed_lots))
        _integer(row.unrealized_pnl_count, "unrealized_pnl_count", _I64_MIN, _I64_MAX)
        _integer(row.account_equity_count, "account_equity_count", _I64_MIN, _I64_MAX)
        if (row.signed_lots * position.remaining_lots < 0 and row.maximum_reducible_lots
                and row.unrealized_pnl_count > 0 and row.account_equity_count > 0):
            priority = Fraction(row.unrealized_pnl_count, row.account_equity_count)
            eligible.append((-priority, row.account, row))

    missing = abs(position.remaining_lots)
    fund_lots = min(missing, fund.maximum_lots)
    if fund.coverage_per_lot_count:
        fund_lots = min(fund_lots, fund.available_count // fund.coverage_per_lot_count)
    used = fund_lots * fund.coverage_per_lot_count
    allocations = []
    if fund_lots:
        allocations.append(BinanceCloseoutAllocationV1(stage="insurance_fund",
            counterparty=fund.account, lots=fund_lots, price=position.bankruptcy_price, coverage_count=used))
        missing -= fund_lots
    for _, _, row in sorted(eligible):
        if not missing:
            break
        lots = min(missing, row.maximum_reducible_lots)
        allocations.append(BinanceCloseoutAllocationV1(stage="adl", counterparty=row.account,
            lots=lots, price=position.bankruptcy_price, coverage_count=0))
        missing -= lots
    return BinancePostIocCloseoutV1(position=position, fund=fund,
        candidates=tuple(sorted(candidates, key=lambda row: row.account)), allocations=tuple(allocations),
        unallocated_lots=missing, unused_coverage_count=fund.available_count - used)


def binance_takeover_mandate(
    *, event_id: int, source_id: int, sequence: int,
    maintenance_event_id: int, plan: BinancePostIocCloseoutV1,
    verify_native_ioc_receipt: bool = False,
) -> CarryEvent:
    """Bind qualified inputs to one terminal native maintenance IOC.

    The session recomputes allocation against remaining fund custody and the
    live ADL accounts. The authored plan's allocation is reference evidence.
    Set ``verify_native_ioc_receipt`` to require a digest match against the
    delivered native report before any takeover posting. The default event
    preserves the legacy caller-declared digest and native economic checks.
    """
    from .risk import BINANCE_NATIVE_IOC_CAPABILITY, BINANCE_TAKEOVER_CAPABILITY

    if type(verify_native_ioc_receipt) is not bool:
        raise TypeError("verify_native_ioc_receipt must be bool")
    if type(plan) is not BinancePostIocCloseoutV1 or plan != allocate_binance_post_ioc(
        position=plan.position, fund=plan.fund, candidates=plan.candidates
    ):
        raise ValueError("takeover mandate requires its qualified post-IOC input plan")
    position, fund = plan.position, plan.fund
    if (position.remaining_lots == 0 or position.ioc_received_at_ns >= position.cutoff_ns
            or fund.coverage_per_lot_count <= 0 or len(plan.candidates) > 6):
        raise ValueError("takeover requires terminal residue, positive cost and at most six ADL accounts")
    mark = position.mark
    mark_bits, = unpack(">q", pack(">d", mark.value))
    candidates = tuple(value for row in plan.candidates for value in (
        row.account, row.signed_lots, row.maximum_reducible_lots, row.unrealized_pnl_count,
        row.account_equity_count,
    ))
    payload = (position.account, position.instrument, fund.account, position.settlement,
        position.remaining_lots, position.ioc_terminal_at_ns, position.ioc_received_at_ns,
        mark_bits, mark.economic_at, mark.available_at, mark.revision, mark.maximum_age_ns,
        fund.maximum_lots, fund.available_count, fund.coverage_per_lot_count, *candidates)
    kind, law = BINANCE_TAKEOVER_CAPABILITY, plan.fingerprint
    if verify_native_ioc_receipt:
        kind = BINANCE_NATIVE_IOC_CAPABILITY
        law = f"{law}:{position.ioc_receipt_sha256}"
    return CarryEvent(event_id, kind, payload, position.cutoff_ns,
        position.cutoff_ns, source_id, sequence, reference=position.bankruptcy_price,
        law=law, received_at=position.cutoff_ns, causes=(maintenance_event_id,))


def bind_binance_closeout_receipts(
    opening: FinancialAuditedReplayRequestV2, *, plan: BinancePostIocCloseoutV1,
    paired_operations: tuple[tuple[FinancialOperation, FinancialOperation], ...],
) -> FinancialExecutionRequestV1:
    """Bind independently supplied position facts to an isolated native replay.

    Each allocation needs the distressed account's reduction and the eligible
    counterparty's matching fact in plan order. Fund coverage is an allocation
    limit. Native computes the position and cash postings from the actual facts.
    """
    if type(plan) is not BinancePostIocCloseoutV1 or type(opening) is not FinancialAuditedReplayRequestV2:
        raise TypeError("closeout replay requires a typed allocation and an audited opening")
    if plan != allocate_binance_post_ioc(position=plan.position, fund=plan.fund, candidates=plan.candidates):
        raise ValueError("closeout allocation does not match its authority")
    position = plan.position
    if (opening.admission != "recorded_fact" or opening.audit_plan.opening_at != position.cutoff_ns
            or opening.operations or opening.carry_bundle is not None or opening.product_bundle is not None
            or opening.order_bundle is not None or opening.risk_request is not None
            or opening.observation_plan is not None or opening.opening_reservations
            or opening.opening_transfer_claims):
        raise ValueError("closeout receipts require an isolated post-IOC recorded-fact replay")
    if (position.instrument >= len(opening.instruments) or position.settlement >= len(opening.currencies)
            or opening.instruments[position.instrument].settlement != position.settlement
            or opening.instruments[position.instrument].product not in ("linear", "inverse")):
        raise ValueError("closeout opening must bind a linear or inverse contract in the named settlement")
    if position.instrument >= len(opening.marks) or opening.marks[position.instrument] != position.mark:
        raise ValueError("closeout opening must use the committed mark from the allocation")
    if len({(row[0], row[1]) for row in opening.opening_positions}) != len(opening.opening_positions):
        raise ValueError("closeout receipts require a one-way opening position per account and instrument")
    holdings = {account: lots for account, instrument, lots, _, _ in opening.opening_positions
                if instrument == position.instrument}
    expected = {position.account: position.remaining_lots, plan.fund.account: 0}
    expected.update((row.account, row.signed_lots) for row in plan.candidates)
    if any(account not in opening.accounts or holdings.get(account, 0) != lots for account, lots in expected.items()):
        raise ValueError("post-IOC opening positions do not match closeout authority")
    available = next((counts[0] for account, currency, counts in opening.opening_balances
                      if (account, currency) == (plan.fund.account, position.settlement)), 0)
    if available < plan.fund.available_count:
        raise ValueError("fund coverage exceeds available cash in the named settlement")
    if type(paired_operations) is not tuple or len(paired_operations) != len(plan.allocations):
        raise ValueError("closeout replay requires one fact pair per authorized allocation")

    operations = []
    seen_ids, seen_sources, seen_correlations = set(), set(), set()
    previous_at = position.cutoff_ns
    previous_economic = position.cutoff_ns
    for allocation, pair in zip(plan.allocations, paired_operations, strict=True):
        if type(pair) is not tuple or len(pair) != 2 or any(type(row) is not FinancialOperation for row in pair):
            raise TypeError("closeout facts must be immutable pairs of FinancialOperation records")
        distressed, counterparty = pair
        signed_lots = allocation.lots if position.remaining_lots > 0 else -allocation.lots
        expected_payloads = ((position.account, position.instrument, -signed_lots),
                             (allocation.counterparty, position.instrument, signed_lots))
        if (distressed.correlation_id != counterparty.correlation_id
                or distressed.correlation_id in seen_correlations
                or distressed.economic_at != counterparty.economic_at
                or distressed.available_at != counterparty.available_at
                or not previous_economic <= distressed.economic_at <= distressed.available_at <= opening.as_of
                or not previous_at <= distressed.available_at
                or distressed.fees or counterparty.fees):
            raise ValueError("bankruptcy closeout legs must share ordered clocks and identity, with zero fees")
        _integer(distressed.correlation_id, "correlation_id", low=1)
        seen_correlations.add(distressed.correlation_id)
        previous_economic, previous_at = distressed.economic_at, distressed.available_at
        for row, payload in zip(pair, expected_payloads, strict=True):
            _integer(row.operation_id, "operation_id", low=1)
            _integer(row.source_event_id, "source_event_id", low=1)
            _decimal(row.price, "price", positive=True)
            if (row.operation_id in seen_ids or row.source_event_id in seen_sources
                    or row.kind != "position_fill" or row.payload != payload
                    or validate_rate(row.price.strip().replace("_", ""))
                       != validate_rate(allocation.price.strip().replace("_", ""))
                    or row.reservation_id is not None or row.resources or row.replacement is not None):
                raise ValueError("position fact does not match its closeout allocation")
            seen_ids.add(row.operation_id)
            seen_sources.add(row.source_event_id)
            operations.append(row)
    return FinancialExecutionRequestV1(financial=replace(opening, operations=tuple(operations)))
