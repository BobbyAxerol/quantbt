"""Shared flat-to-flat attribution from authoritative executed account deltas."""
from dataclasses import dataclass
from collections.abc import Mapping
import math

from ..metrics.reporting.ledger_inputs import RecordedOutcome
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
    opened_ns: int | None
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


class PositionEpisodesV1:
    """No price matching: native realized PnL and actual quantities are inputs."""

    def __init__(self, source):
        self.source = source
        self.positions = [0.] * len(source.symbols)
        self.active = {}
        self.records = []

    def fill(self, *, symbol, before, after, quantity, realized, fee, sequence, bar, timestamp, reason,
             exact_opening_clock=True):
        if not 0 <= symbol < len(self.positions) or not math.isfinite(quantity) or quantity == 0 or not math.isfinite(fee):
            raise OutcomeInvalid("actual signed fill/symbol/fee facts required")
        near(before, self.positions[symbol], "per-symbol position continuity", quantity=True)
        near(after, before+quantity, "actual accepted quantity", quantity=True)
        def opening(allocated_fee):
            return _Episode(self.source.result_identity+":"+self.source.symbols[symbol]+":"+str(sequence),
                self.source.symbols[symbol], "long" if after > 0 else "short",
                timestamp if exact_opening_clock else None, bar, fee=allocated_fee)
        if before == 0:
            near(realized, 0., "opening cannot realize old PnL")
            if after == 0 or symbol in self.active:
                raise OutcomeInvalid("invalid actual episode opening")
            self.active[symbol] = opening(fee)
        else:
            episode = self.active.get(symbol)
            if episode is None:
                raise OutcomeInvalid("missing actual episode opening history")
            episode.gross += realized
            reversing = after != 0 and (after > 0) != (before > 0)
            closing_fee = fee * abs(before) / abs(quantity) if reversing else fee
            episode.fee += closing_fee
            if after == 0 or reversing:
                self.records.append(episode.record(self.source, closed_ns=timestamp,
                    sequence=sequence, bar=bar, reason="reversal" if reversing else reason))
                del self.active[symbol]
                if reversing:
                    self.active[symbol] = opening(fee-closing_fee)
        self.positions[symbol] = after

    def funding(self, *, symbol, position, cost):
        if not 0 <= symbol < len(self.positions):
            raise OutcomeInvalid("recorded funding symbol required")
        near(position, self.positions[symbol], "funding inventory", quantity=True)
        if position == 0:
            near(cost, 0., "flat funding cannot be allocated to a nonexistent episode")
        else:
            if symbol not in self.active:
                raise OutcomeInvalid("funding lacks recorded opening")
            self.active[symbol].funding += cost

    def finish(self, *, final_sequence, terminal_unrealized=None):
        records = list(self.records)
        for col, episode in self.active.items():
            if isinstance(terminal_unrealized, Mapping):
                if episode.symbol not in terminal_unrealized:
                    raise OutcomeInvalid("per-symbol terminal unrealized observation required")
                unrealized = terminal_unrealized[episode.symbol]
            else:
                unrealized = terminal_unrealized if len(self.active) == 1 else None
            records.append(episode.record(self.source, sequence=final_sequence+col,
                bar=self.source.bar_count-1, open_unrealized=unrealized))
        return tuple(records)
