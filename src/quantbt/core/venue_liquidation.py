"""Lower a declared closeout sequence to quote-owned native IOC decisions."""

from dataclasses import dataclass, replace
from typing import Literal

from .carry import CarryBundle, CarryEvent
from .financial_transport import FinancialExecutionRequestV1
from .order_execution import OrderExecutionOpportunity, _integer, _I64_MAX, _I64_MIN, _U32_MAX
from .order_maintenance import (
    OKX_LIQUIDATION_PHASE_CAPABILITY, OKX_LIQUIDATION_SEARCH_CAPABILITY, maintenance_check,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueLiquidationStepV1:
    quote: OrderExecutionOpportunity
    at_ns: int
    check_event_id: int
    order_id: int
    task_id: int
    command_id: int
    maximum_lots: int


def bind_venue_liquidation_sequence(
    request: FinancialExecutionRequestV1,
    *,
    source_id: int,
    account: int,
    steps: tuple[VenueLiquidationStepV1, ...],
) -> FinancialExecutionRequestV1:
    """Schedule declared opportunities in policy order, with native breach checks.

    Every step can try its own quote once. Each IOC is gated by the portfolio
    at its decision clock. Earlier fills and fees are therefore reflected in
    the next step, which can be skipped when the account has recovered.
    """
    if type(request) is not FinancialExecutionRequestV1 or type(steps) is not tuple or not steps:
        raise TypeError("venue liquidation requires a typed request and quote steps")
    component = request.financial
    orders = component.order_bundle
    if orders is None or orders.initial_risk is None or orders.profile.submit_latency_ns:
        raise ValueError("venue liquidation requires immediate modeled V2 orders")
    owner = next((p for p in orders.initial_risk.profiles if p.account == account), None)
    if owner is None or owner.method not in ("binance_account_margin", "okx_options_margin", "okx_account_margin"):
        raise ValueError("venue liquidation requires a native venue account policy")

    checks = []
    quotes = []
    previous = orders.started_at - 1
    for sequence, step in enumerate(steps):
        if type(step) is not VenueLiquidationStepV1 or type(step.quote) is not OrderExecutionOpportunity:
            raise TypeError("venue liquidation requires exact typed quotes and steps")
        quote = step.quote
        if (not previous < step.at_ns <= component.as_of or not quote.available_at < step.at_ns
                or step.at_ns < quote.received_at or step.at_ns - quote.available_at > quote.maximum_age_ns
                or quote.role != "taker"):
            raise ValueError("venue liquidation requires ordered steps and a current received taker quote")
        previous = step.at_ns
        checks.append(maintenance_check(event_id=step.check_event_id, source_id=source_id, source_sequence=sequence,
            at=step.at_ns, account=account, symbol=quote.symbol, order_id=step.order_id,
            task_id=step.task_id, command_id=step.command_id, maximum_lots=step.maximum_lots,
            limit_ticks=quote.price_ticks, causes=(quote.event_id,)))
        quotes.append(quote)
    carry = component.carry_bundle or CarryBundle(())
    return FinancialExecutionRequestV1(financial=replace(component,
        carry_bundle=replace(carry, events=(*carry.events, *checks)),
        order_bundle=replace(orders, opportunities=(*orders.opportunities, *quotes))))


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxLiquidationLegV1:
    """One authorized quote with exact lots for a phase or a lot cap for a search."""

    quote: OrderExecutionOpportunity
    order_id: int
    task_id: int
    command_id: int
    lots: int
    expiry_at_ns: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxLiquidationPhaseV1:
    """One conditional phase check on a declared OKX risk unit.

    Use `"ddh1"` for MR9, `"ddh2"` for MR1 and `"basis"` for an
    all-or-none pair of opposite future expiries under MR4. Quotes and
    quantities are authored by the replay, while the engine checks current
    breach, component dominance and the post-fill joint-risk transition.
    """

    phase: Literal["ddh1", "ddh2", "basis"]
    unit_id: int
    at_ns: int
    check_event_id: int
    legs: tuple[OkxLiquidationLegV1, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxLiquidationSearchV1:
    """Search at most eight authorized quotes and 128 live quantity vectors.

    DDH sizes are multiples of `size_step` on each native lot lattice.
    Basis enumerates opposite expiry pairs with the same settlement and
    equal underlying units per side. The engine derives each pair's minimum
    lot ratio before applying `size_step`.

    The native owner selects the funded risk-improving action with greatest
    maintenance headroom, least remaining phase stress, then fewest lots.
    Exact ties use stable symbol and quote IDs. A wider search fails closed.
    """

    phase: Literal["ddh1", "ddh2", "basis"]
    unit_id: int
    at_ns: int
    check_event_id: int
    candidates: tuple[OkxLiquidationLegV1, ...]
    size_step: int = 1


_MAX_OKX_LIQUIDATION_CANDIDATES = 8
_OKX_PHASE_ORDER = {"ddh1": 1, "ddh2": 2, "basis": 3}


def bind_okx_liquidation_phases(
    request: FinancialExecutionRequestV1,
    *,
    source_id: int,
    account: int,
    phases: tuple[OkxLiquidationPhaseV1 | OkxLiquidationSearchV1, ...],
) -> FinancialExecutionRequestV1:
    """Bind simultaneous phase legs to observed quotes on the native owner.

    Every phase independently reevaluates the current account. A skipped or
    unfilled phase leaves balances, orders and shared quote inventory unchanged.
    General reduction can follow these conditional phases using
    `bind_venue_liquidation_sequence` and a distinct source ID.
    """
    if type(request) is not FinancialExecutionRequestV1 or type(phases) is not tuple or not phases:
        raise TypeError("OKX liquidation requires a typed request and phase tuple")
    _integer(source_id, "source_id", 1, _I64_MAX)
    _integer(account, "account", 0, _U32_MAX)
    component = request.financial
    orders = component.order_bundle
    if (orders is None or orders.initial_risk is None or orders.liquidity_bundle is not None
            or orders.profile.submit_latency_ns):
        raise ValueError("OKX liquidation phases require immediate ordinary modeled orders")
    owner = next((row for row in orders.initial_risk.profiles if row.account == account), None)
    if owner is None or owner.method not in ("okx_options_margin", "okx_account_margin"):
        raise ValueError("OKX liquidation requires a native OKX account policy")
    native_bindings = {binding.symbol: binding.instrument for binding in orders.instruments
                       if binding.kind == "position"}
    units = {unit.unit_id: unit for unit in owner.units}
    quotes = []
    checks = []
    previous_at = orders.started_at - 1
    previous_phase = 0
    for sequence, phase in enumerate(phases):
        if type(phase) not in (OkxLiquidationPhaseV1, OkxLiquidationSearchV1) or type(phase.phase) is not str:
            raise TypeError("OKX liquidation requires typed phases")
        number = _OKX_PHASE_ORDER.get(phase.phase)
        _integer(phase.at_ns, "at_ns", _I64_MIN, _I64_MAX)
        _integer(phase.unit_id, "unit_id", 1, _I64_MAX)
        _integer(phase.check_event_id, "check_event_id", 1, _I64_MAX)
        if (number is None or previous_phase > number
                or not previous_at < phase.at_ns <= component.as_of):
            raise ValueError("OKX liquidation requires ordered phases at distinct clocks")
        previous_phase, previous_at = number, phase.at_ns
        basis = phase.phase == "basis"
        required = 2 if basis else 1
        search = type(phase) is OkxLiquidationSearchV1
        legs = phase.candidates if search else phase.legs
        if search:
            _integer(phase.size_step, "size_step", 1, _I64_MAX)
            if type(legs) is not tuple or not required <= len(legs) <= _MAX_OKX_LIQUIDATION_CANDIDATES:
                raise ValueError("OKX liquidation search candidate bound")
        elif type(legs) is not tuple or len(legs) != required:
            raise ValueError("OKX liquidation requires one DDH leg or a simultaneous basis pair")
        unit = units.get(phase.unit_id)
        if unit is None:
            raise ValueError("OKX liquidation requires declared risk-unit membership")
        unit_instruments = {row.instrument for row in unit.contracts}
        if phase.phase == "ddh2" and not any(component.instruments[i].product == "premium"
                                              for i in unit_instruments):
            raise ValueError("OKX DDH2 requires an options risk unit")
        kind = OKX_LIQUIDATION_SEARCH_CAPABILITY if search else OKX_LIQUIDATION_PHASE_CAPABILITY
        payload = [number, phase.unit_id, account]
        if search:
            payload.append(phase.size_step)
        causes = []
        pair = []
        for leg in legs:
            if type(leg) is not OkxLiquidationLegV1 or type(leg.quote) is not OrderExecutionOpportunity:
                raise TypeError("OKX liquidation requires exact typed quote legs")
            quote = leg.quote
            instrument = native_bindings.get(quote.symbol)
            if instrument not in unit_instruments or component.instruments[instrument].product != "linear":
                raise ValueError("OKX liquidation legs must be linear positions in the selected risk unit")
            if (quote.role != "taker" or not quote.available_at < phase.at_ns
                    or quote.received_at > phase.at_ns or phase.at_ns - quote.available_at > quote.maximum_age_ns):
                raise ValueError("OKX liquidation requires a current received taker quote per leg")
            for name, value in (("order_id", leg.order_id), ("task_id", leg.task_id),
                                ("command_id", leg.command_id), ("lots", leg.lots)):
                _integer(value, name, 1, _I64_MAX)
            _integer(leg.expiry_at_ns, "expiry_at_ns", _I64_MIN, _I64_MAX)
            if (basis or (search and leg.expiry_at_ns != 0)) and leg.expiry_at_ns <= phase.at_ns:
                raise ValueError("OKX liquidation requires a live contract at the decision clock")
            if not search:
                key = instrument, leg.expiry_at_ns, quote.side
                if pair and any(a == b for a, b in zip(pair[0], key, strict=True)):
                    raise ValueError("OKX basis requires an opposite pair of distinct future expiries")
                pair.append(key)
            payload.extend((quote.symbol, leg.order_id, leg.task_id, leg.command_id, leg.lots,
                            quote.price_ticks, quote.event_id, leg.expiry_at_ns))
            causes.append(quote.event_id)
            quotes.append(quote)
        checks.append(CarryEvent(
            phase.check_event_id, kind, tuple(payload),
            phase.at_ns, phase.at_ns, source_id, sequence, received_at=phase.at_ns, causes=tuple(causes),
        ))
    carry = component.carry_bundle or CarryBundle(())
    return FinancialExecutionRequestV1(financial=replace(
        component, carry_bundle=replace(carry, events=(*carry.events, *checks)),
        order_bundle=replace(orders, opportunities=(*orders.opportunities, *quotes)),
    ))
