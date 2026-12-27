"""Position episodes from recorded native realized deltas; no price matcher."""
from dataclasses import replace
from fractions import Fraction
import math

from ..verification.canonical_trace_v2 import CanonicalEventKindV2 as Kind
from .outcome_source import OutcomeInvalid
from .position_episodes import PositionEpisodesV1, near


def _near_cash(change, expected, label, *carriers):
    """Compare a change read back from cumulative account columns.

    The engine recomputes cash as opening + realized - fees - funding, so each
    side of the subtraction carries up to three roundings at the size of the
    account, not of the change. Allow four spacings of the largest column; the
    absolute and relative limits of `near` still apply when they are wider.
    """
    if math.isfinite(change) and math.isfinite(expected) and all(map(math.isfinite, carriers)):
        if abs(change-expected) <= 4*math.ulp(max(map(abs, carriers))):
            return
    near(change, expected, label)


def _record_linear_cashflow(flows, episodes, row, size):
    """Reconcile a closed symbol against its own signed executions.

    No lots are rematched. At flat, cost basis cancels and the signed
    notional of the accepted legs gives the exact gross independent of
    peer fills. Never infer a new quantity from marks or from a signal.
    """
    symbol = row.symbol_id
    before, after = row.position_before, row.position_after
    reverse = after != 0 and before != 0 and (before > 0) != (after > 0)
    if not math.isfinite(row.price) or row.price <= 0:
        raise OutcomeInvalid("positive recorded price required for symbol attribution")
    price = Fraction(row.price)
    quantity, notional = flows.get(symbol, (0, 0))
    leg = Fraction(-before if reverse else row.qty)
    quantity += leg
    notional += leg * price
    if after and not reverse:
        flows[symbol] = quantity, notional
        return
    if reverse:
        flows[symbol] = Fraction(after), Fraction(after) * price
    else:
        flows.pop(symbol, None)
    if quantity:
        # A normalized fractional-lot close may not prove exact flatness.
        return
    record = episodes.records[-1]
    gross = float(-notional * Fraction(size))
    near(record.gross_pnl, gross, "symbol gross versus recorded account deltas")
    if gross != record.gross_pnl:
        episodes.records[-1] = replace(
            record, gross_pnl=gross,
            net_pnl=math.fsum((gross, -record.allocated_fee, -record.allocated_funding_cost)),
        )


def collect_position_episodes(source, trace, *, timestamps_ns):
    episodes = PositionEpisodesV1(source)
    positions = episodes.positions
    flows = {}
    cash, realized, fees, funding = source.initial_cash, 0., 0., 0.
    fills = funding_events = liquidation_fills = 0
    previous_time = source.opening_ns
    last_snapshot = -1
    for ordinal, row in enumerate(trace.rows):
        if row.sequence != ordinal or row.account_id != 0:
            raise OutcomeInvalid("complete single-account event sequence required")
        if (not 0 <= row.bar_index < len(timestamps_ns) or row.event_timestamp_ns != row.effective_timestamp_ns
                or row.effective_timestamp_ns != int(timestamps_ns[row.bar_index])):
            raise OutcomeInvalid("recorded event clock differs from the admitted close calendar")
        if not source.opening_ns <= row.effective_timestamp_ns <= source.closing_ns or row.effective_timestamp_ns < previous_time:
            raise OutcomeInvalid("recorded event outside or out of order in executed horizon")
        previous_time = row.effective_timestamp_ns
        near(row.cash_before, cash, "cash continuity")
        near(row.realized_pnl_before, realized, "realized continuity")
        delta_realized = row.realized_pnl_after-row.realized_pnl_before
        cash_change = row.cash_after-row.cash_before
        if row.event_kind in {Kind.FILL_COMMITTED, Kind.LIQUIDATION_FILL}:
            col = row.symbol_id
            _near_cash(cash_change, delta_realized-row.fee, "fill realized/fee/cash identity",
                source.initial_cash, row.cash_before, row.cash_after,
                row.realized_pnl_before, row.realized_pnl_after)
            # Preserve the low bits lost on subtraction. In particular,
            # two opposite partial exits can have a tiny net delta even
            # when both cumulative realized amounts are authoritative.
            tail = math.fsum((row.realized_pnl_after, -row.realized_pnl_before, -delta_realized))
            episodes.fill(symbol=col, realized_residual=tail, before=row.position_before, after=row.position_after,
                quantity=row.qty, realized=delta_realized, fee=row.fee, sequence=row.sequence,
                bar=row.bar_index, timestamp=row.effective_timestamp_ns,
                reason="liquidation_fill" if row.event_kind == Kind.LIQUIDATION_FILL else "position_flat")
            if source.linear_contract_sizes:
                _record_linear_cashflow(flows, episodes, row, source.linear_contract_sizes[col])
            if row.event_kind == Kind.LIQUIDATION_FILL: liquidation_fills += 1
            else: fills += 1
            fees += row.fee
        elif row.event_kind == Kind.FUNDING_APPLIED:
            col = row.symbol_id
            if not 0 <= col < len(positions):
                raise OutcomeInvalid("recorded funding symbol required")
            near(row.position_before, positions[col], "funding inventory", quantity=True)
            near(row.position_after, positions[col], "funding does not alter quantity", quantity=True)
            near(delta_realized, 0., "funding is not trade gross PnL")
            charge = -cash_change
            _near_cash(abs(charge), row.fee, "recorded funding absolute amount",
                source.initial_cash, row.cash_before, row.cash_after)
            if not math.isclose(abs(charge), row.fee, rel_tol=1e-12, abs_tol=1e-9):
                # Cash is too large to show this payment exactly; the recorded
                # amount is the authority and cash only gives its direction.
                if cash_change == 0.:
                    raise OutcomeInvalid("recorded funding is below the cash resolution")
                charge = math.copysign(row.fee, charge)
            episodes.funding(symbol=col, position=row.position_before, cost=charge)
            funding += charge
            funding_events += 1
        else:
            near(cash_change, 0., "unsupported non-fill cash mutation")
            near(delta_realized, 0., "unsupported non-fill realized mutation")
            if row.event_kind == Kind.ACCOUNT_SNAPSHOT:
                last_snapshot = row.bar_index
        cash, realized = row.cash_after, row.realized_pnl_after
    if last_snapshot != source.bar_count-1 or previous_time != source.closing_ns:
        raise OutcomeInvalid("executed outcome trace does not cover closing snapshot")
    if (fills != source.accepted_fill_count or funding_events != source.accepted_funding_count
            or liquidation_fills != source.liquidation_fill_count):
        raise OutcomeInvalid("native accepted-event counts differ from trace")
    for actual, expected, name in ((cash, source.terminal_cash, "terminal cash"),
            (realized, source.terminal_realized_pnl, "terminal realized"), (fees, source.total_fee, "total fees"),
            (funding, source.total_funding, "total funding")):
        near(actual, expected, name)
    for actual, expected in zip(positions, source.terminal_positions):
        near(actual, expected, "terminal inventory", quantity=True)
    near(source.initial_cash+realized-fees-funding, cash, "native cash decomposition")
    if not episodes.active:
        near(source.terminal_equity, cash, "flat native equity/cash identity")
    records = episodes.finish(final_sequence=len(trace.rows),
        terminal_unrealized=source.terminal_equity-source.terminal_cash)
    near(sum(row.gross_pnl for row in records), realized, "all episode realized allocation")
    near(sum(row.allocated_fee for row in records), fees, "all episode fee allocation")
    near(sum(row.allocated_funding_cost for row in records), funding, "all episode funding allocation")
    return tuple(records)
