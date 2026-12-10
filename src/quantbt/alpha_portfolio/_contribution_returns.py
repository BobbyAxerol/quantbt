"""Unitize an alpha claim only across native-valued capital boundaries."""

from dataclasses import dataclass

from ..metrics.reporting.flow_units import ExactBoundary, exact_interval


@dataclass(frozen=True, slots=True)
class ClaimBoundary:
    event_id: int
    received_at: int
    last_operation_id: int | None
    movements: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class AlphaReturn:
    status: str
    total_return: float | None
    capital_boundary_ids: tuple[int, ...] = ()


def _event_values(history, boundaries, instrument_owners, owners, account):
    if history is None or not history.complete:
        return {}
    buffers = history.buffers
    need = {row.event_id: row.received_at for row in boundaries}
    found = {}
    for ix, (kind, ids, clocks) in enumerate(zip(buffers["kinds"], buffers["identities"], buffers["clocks"], strict=True)):
        event_id = int(ids[0])
        if kind != 1 or event_id not in need or int(clocks[0]) != need[event_id] or int(clocks[3]) != need[event_id]:
            continue
        values = dict.fromkeys(owners, 0.)
        low, high = map(int, buffers["position_offsets"][ix:ix + 2])
        for jx in range(low, high):
            physical, instrument = map(int, buffers["position_keys"][jx])
            if physical != account or instrument not in instrument_owners:
                return {}
            if not buffers["position_lots"][jx]:
                continue
            alpha = instrument_owners[instrument]
            if not buffers["position_valid"][jx]:
                values[alpha] = None
            elif values[alpha] is not None:
                values[alpha] += float(buffers["position_value"][jx])
        if event_id in found:
            return {}
        found[event_id] = values
    return found


def owner_returns(result, boundaries, operation_cash, instrument_owners, contributions, quantum, account):
    if not boundaries:
        return {alpha: AlphaReturn("NO_FUNDED_CAPITAL", None) for alpha in contributions}
    observed = _event_values(result.observation_history, boundaries, instrument_owners, contributions, account)
    required = {row.last_operation_id for row in boundaries}
    prefix = dict.fromkeys(contributions, 0)
    cumulative = {None: prefix.copy()}
    for operation_id, owner, amount in operation_cash:
        if owner is not None:
            prefix[owner] += amount
        if operation_id in required:
            cumulative[operation_id] = prefix.copy()
    results = {}
    for alpha, book in contributions.items():
        count = 0
        opening = None
        adjustments = []
        evidence = []
        status = "NO_FUNDED_CAPITAL"
        for row in boundaries:
            delta = dict(row.movements).get(alpha, 0)
            if not delta:
                continue
            mark = observed.get(row.event_id, {}).get(alpha)
            cash = cumulative.get(row.last_operation_id)
            if mark is None or cash is None:
                status = "FLOW_BOUNDARY_UNAVAILABLE"
                break
            before = float(quantum.amount(count + cash[alpha])) + mark
            count += delta
            after = float(quantum.amount(count + cash[alpha])) + mark
            evidence.append(row.event_id)
            if opening is None:
                if before != 0. or after <= 0.:
                    status = "INVALID_OPENING_CLAIM"
                    break
                opening = after
                status = "VALID"
            else:
                adjustments.append(ExactBoundary(before, after, float(quantum.amount(delta))))
        value = None
        if status == "VALID":
            if book.unrealized is None or count != book.funded_claim_count:
                status = "TERMINAL_VALUATION_UNAVAILABLE"
            else:
                closing = float(quantum.amount(count + book.realized_count - book.fee_count + book.funding_count))
                try:
                    metrics = exact_interval(opening, 1., closing + book.unrealized, adjustments)
                except ValueError as error:
                    status = str(error)
                else:
                    value = metrics.simple_return
                    status = metrics.terminal_reason or metrics.simple_reason or status
        results[alpha] = AlphaReturn(status, value, tuple(evidence))
    return results
