"""Position episodes from recorded native realized deltas; no price matcher."""
from dataclasses import dataclass
import math

from ..metrics.reporting.ledger_inputs import RecordedOutcome
from ..verification.canonical_trace_v2 import CanonicalEventKindV2 as Kind
from .outcome_source import OutcomeInvalid


def near(left, right, label, *, quantity=False):
    if not math.isfinite(left) or not math.isfinite(right) or not math.isclose(
            left, right, abs_tol=1e-12 if quantity else 1e-9, rel_tol=0 if quantity else 1e-12):
        raise OutcomeInvalid("executed-outcome reconciliation: " + label)


@dataclass
class _Episode:
    identity: str
    symbol: str
    side: str
    opened_ns: int
    opened_bar: int
    gross: float = 0.
    fee: float = 0.
    funding: float = 0.

    def record(self, source, *, closed_ns=None, sequence, bar, reason=None, open_unrealized=None):
        return RecordedOutcome(trade_id=self.identity, symbol=self.symbol, side=self.side,
            currency=source.currency, closed_at_ns=closed_ns, close_sequence=sequence,
            opened_at_ns=self.opened_ns, gross_pnl=self.gross, allocated_fee=self.fee,
            allocated_funding_cost=self.funding, net_pnl=self.gross-self.fee-self.funding,
            open_unrealized_pnl=open_unrealized,
            holding_bars=None if closed_ns is None else bar-self.opened_bar, close_reason=reason)


def collect_position_episodes(source, trace, *, timestamps_ns):
    positions = [0.] * len(source.symbols)
    active, records = {}, []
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
            if not 0 <= col < len(positions) or not math.isfinite(row.qty) or row.qty == 0 or not math.isfinite(row.fee):
                raise OutcomeInvalid("actual signed fill/symbol/fee facts required")
            before, after = row.position_before, row.position_after
            near(before, positions[col], "per-symbol position continuity", quantity=True)
            near(after, before+row.qty, "actual accepted quantity", quantity=True)
            near(cash_change, delta_realized-row.fee, "fill realized/fee/cash identity")
            symbol = source.symbols[col]
            opening = lambda fee: _Episode(source.result_identity+":"+symbol+":"+str(row.sequence),
                symbol, "long" if after > 0 else "short", row.effective_timestamp_ns, row.bar_index, fee=fee)
            if before == 0:
                near(delta_realized, 0., "opening cannot realize old PnL")
                if after == 0 or col in active:
                    raise OutcomeInvalid("invalid actual episode opening")
                active[col] = opening(row.fee)
            else:
                episode = active.get(col)
                if episode is None:
                    raise OutcomeInvalid("missing actual episode opening history")
                episode.gross += delta_realized
                reversing = after != 0 and (after > 0) != (before > 0)
                closing_fee = row.fee * abs(before) / abs(row.qty) if reversing else row.fee
                episode.fee += closing_fee
                if after == 0 or reversing:
                    records.append(episode.record(source, closed_ns=row.effective_timestamp_ns,
                        sequence=row.sequence, bar=row.bar_index,
                        reason="liquidation_fill" if row.event_kind == Kind.LIQUIDATION_FILL else
                            "reversal" if reversing else "position_flat"))
                    del active[col]
                    if reversing:
                        active[col] = opening(row.fee-closing_fee)
            positions[col] = after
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
            near(abs(charge), row.fee, "recorded funding absolute amount")
            if positions[col] == 0:
                near(charge, 0., "flat funding cannot be allocated to a nonexistent episode")
            else:
                if col not in active: raise OutcomeInvalid("funding lacks recorded opening")
                active[col].funding += charge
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
    if not active:
        near(source.terminal_equity, cash, "flat native equity/cash identity")
    for col, episode in active.items():
        # Aggregate native unrealized PnL has a unique allocation only for one open symbol.
        unrealized = source.terminal_equity-source.terminal_cash if len(active) == 1 else None
        records.append(episode.record(source, sequence=len(trace.rows)+col,
            bar=source.bar_count-1, open_unrealized=unrealized))
    near(sum(row.gross_pnl for row in records), realized, "all episode realized allocation")
    near(sum(row.allocated_fee for row in records), fees, "all episode fee allocation")
    near(sum(row.allocated_funding_cost for row in records), funding, "all episode funding allocation")
    return tuple(records)
