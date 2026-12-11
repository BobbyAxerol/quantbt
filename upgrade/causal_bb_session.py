"""Protected BB intents through QuantBT's existing native financial session."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from hashlib import sha256
import math
from statistics import median, stdev

from quantbt.alpha_portfolio.order_feedback import actual_entry_basis, received_order_reports
from quantbt.contracts._shared import canonical_json, strict_json
from quantbt.core.order_execution import OrderExecutionCommand

MINUTE_NS = 60_000_000_000
CALLER_SCHEMA = "quantbt.bb_native_intents.v1"
FEEDBACK = "SEQUENTIAL_FEEDBACK"


@dataclass(frozen=True, slots=True)
class BBSignal:
    closes_at: int
    received_at: int
    side: int
    stop_ticks: int
    target_ticks: int = 0
    trailing_ticks: int = 0
    exit_long: bool = False
    exit_short: bool = False

    def __post_init__(self):
        if self.received_at < self.closes_at or self.side not in (-1, 0, 1):
            raise ValueError("BB signal requires a finalized close and side -1, 0 or 1")
        if min(self.stop_ticks, self.target_ticks, self.trailing_ticks) < 0 or (self.side and not self.stop_ticks):
            raise ValueError("BB entry requires a positive stop distance in instrument ticks")


@dataclass(frozen=True, slots=True)
class Quote:
    economic_at: int
    available_at: int
    received_at: int
    bid: int
    ask: int
    last: int

    def __post_init__(self):
        if not self.economic_at <= self.available_at <= self.received_at:
            raise ValueError("quote clocks must satisfy economic <= available <= received")
        if any(type(value) is not int or value <= 0 for value in (self.bid, self.ask, self.last)) or self.ask < self.bid:
            raise ValueError("quote needs positive integral prices and an uncrossed book")


@dataclass(frozen=True, slots=True)
class CompletedMinute:
    close_at: int
    received_at: int
    close_ticks: int
    quote_turnover: str

    def __post_init__(self):
        if self.received_at < self.close_at or self.close_ticks <= 0 or Fraction(self.quote_turnover) < 0:
            raise ValueError("invalid completed observed minute")


@dataclass(frozen=True, slots=True)
class BBMarket:
    symbol: int
    instrument: int
    price_quantum: str
    base_units_per_lot: str
    weight: str
    signals: tuple[BBSignal, ...]
    quotes: tuple[Quote, ...]
    minutes: tuple[CompletedMinute, ...] = ()
    minimum_lots: int = 1
    maximum_lots: int = 1_000_000
    minimum_notional: str = "0"

    def __post_init__(self):
        if min(map(Fraction, (self.price_quantum, self.base_units_per_lot, self.weight))) <= 0:
            raise ValueError("nonpositive quantum or sizing weight")
        if self.minimum_lots <= 0 or self.maximum_lots < self.minimum_lots or Fraction(self.minimum_notional) < 0:
            raise ValueError("invalid order size bands")
        for rows, field_name in ((self.signals, "closes_at"), (self.quotes, "economic_at"), (self.minutes, "close_at")):
            times = tuple(getattr(row, field_name) for row in rows)
            if type(rows) is not tuple or times != tuple(sorted(set(times))):
                raise ValueError("source market series need distinct, ordered economic clocks")


@dataclass(frozen=True, slots=True)
class BBExecution:
    risk_fraction: str = ".02"
    leverage: str = "5"
    maker_timeout_ns: int = 5 * MINUTE_NS
    signal_lifetime_ns: int = MINUTE_NS
    quote_age_ns: int = MINUTE_NS
    child_interval_ns: int = MINUTE_NS
    maximum_slices: int = 1
    maximum_impact_bps: int = 50

    def __post_init__(self):
        if (not 0 < Fraction(self.risk_fraction) <= 1 or Fraction(self.leverage) <= 0
                or min(self.maker_timeout_ns, self.signal_lifetime_ns, self.quote_age_ns,
                       self.child_interval_ns) <= 0
                or not 1 <= self.maximum_slices <= 5 or not 1 <= self.maximum_impact_bps <= 1_000):
            raise ValueError("invalid BB execution policy")


def _received_prefix(rows):
    timeline = sorted(enumerate(rows), key=lambda entry: (entry[1].received_at, entry[0]))
    times, values = [], []
    best = -1
    for index, row in timeline:
        if index > best:
            best = index
            times.append(row.received_at)
            values.append(row)
    return times, values


def _visible(prefix, at):
    # An unordered same-ns observation needs a source sequence. This route
    # uses independent timestamp-only feeds and waits for the next wake.
    times, rows = prefix
    index = bisect_left(times, at)
    return rows[index - 1] if index else None


def entry_lots(market, policy, *, nav, signal, quote):
    """Size once using received shared NAV and the proposed passive price."""
    if nav is None or nav <= 0:
        return 0
    step = Fraction(market.price_quantum) * Fraction(market.base_units_per_lot)
    price = quote.bid if signal.side > 0 else quote.ask
    capital = Fraction(str(nav)) * Fraction(market.weight)
    risk_lots = capital * Fraction(policy.risk_fraction) / (signal.stop_ticks * step)
    gross_lots = capital * Fraction(policy.leverage) / (price * step)
    count = min(math.floor(risk_lots), math.floor(gross_lots), market.maximum_lots)
    return count if count >= market.minimum_lots and count * price * step >= Fraction(market.minimum_notional) else 0


def execution_bound(market, policy, *, at, quote, side, lots):
    """Price collar from BBO and completed minutes. Matching uses native opportunities."""
    position = bisect_right(market.minutes, quote.economic_at, key=lambda row: row.close_at)
    tail = []
    while position and len(tail) < 60:
        position -= 1
        row = market.minutes[position]
        if row.received_at < at:
            tail.append(row)
    tail.reverse()
    bps, slices = 1., 1
    price = quote.ask if side > 0 else quote.bid
    if len(tail) >= 16:
        dollar_volume = float(median(Fraction(row.quote_turnover) for row in tail[-60:]))
        returns = [b.close_ticks / a.close_ticks - 1. for a, b in zip(tail, tail[1:])]
        notional = float(lots * price * Fraction(market.price_quantum) * Fraction(market.base_units_per_lot))
        if dollar_volume > 0:
            bps = min(policy.maximum_impact_bps, max(1., 5_000. * stdev(returns) * math.sqrt(notional / dollar_volume)))
            slices = min(policy.maximum_slices, max(1, math.ceil(notional / (0.02 * dollar_volume))))
    bound = price * (1 + side * Fraction(str(bps)) / 10_000)
    limit = math.ceil(bound) if side > 0 else max(1, math.floor(bound))
    return limit, slices


@dataclass(slots=True)
class _Campaign:
    signal_at: int
    side: int
    demand: int
    deadline: int
    entry_ids: list[int] = field(default_factory=list)
    cancel_id: int | None = None
    reduce_id: int | None = None
    next_child: int = 0
    slices_left: int | None = None
    force_exit: bool = False
    watermark: int | None = None
    trailing_anchor: int | None = None
    quote_cursor: int = 0


def _last(reports):
    return max(reports, key=lambda report: report.report_id, default=None)


def _done(report, order_id):
    return report is not None and (report.terminal or (report.kind == "Rejected" and report.command_id == order_id))


class BBNativeIntents:
    """BB policy for one physical linear quote account with explicit received inputs."""

    def __init__(self, markets, policy=BBExecution(), *, account=0, first_command_id=10_000):
        self.markets = tuple(sorted(markets, key=lambda item: item.symbol))
        if (not self.markets or len({row.symbol for row in self.markets}) != len(self.markets)
                or len({row.instrument for row in self.markets}) != len(self.markets)
                or sum(Fraction(row.weight) for row in self.markets) > 1):
            raise ValueError("one native net position per instrument and total allocation at most one")
        self.policy = policy
        self.account = account
        self._next = first_command_id
        self._base = first_command_id
        self._consumed = {}
        self._campaigns = {}
        self._signals = {row.symbol: _received_prefix(row.signals) for row in self.markets}
        self._quotes = {row.symbol: _received_prefix(row.quotes) for row in self.markets}
        self._quote_history = {row.symbol: tuple(sorted(row.quotes, key=lambda quote: (quote.received_at, quote.economic_at)))
                               for row in self.markets}
        self._signal_at = {row.symbol: {sig.closes_at: sig for sig in row.signals} for row in self.markets}
        self.binding = sha256(canonical_json({
            "schema": CALLER_SCHEMA, "account": account, "base": first_command_id,
            "markets": [asdict(row) for row in self.markets], "policy": asdict(policy),
        }).encode("ascii")).hexdigest()

    def _validate_request(self, request):
        from quantbt.core.financial_hedge import hedge_setup
        from quantbt.core.financial_transport import financial_component

        raw = financial_component(request)
        orders = raw.order_bundle
        if (raw.accounts != (self.account,) or raw.reporting_currency != 0 or len(raw.currencies) != 1
                or orders is None or hedge_setup(raw) or len(self.markets) > orders.profile.maximum_commands_per_callback
                or "financial_stream_committed_risk_report_v1" not in request.handshake.required_capabilities):
            raise ValueError("BB requires one native quote NET account and sufficient callback capacity")
        by_symbol = {symbol.symbol: symbol for symbol in orders.instruments}
        for market in self.markets:
            symbol = by_symbol.get(market.symbol)
            if symbol is None or symbol.kind != "position" or symbol.instrument != market.instrument:
                raise ValueError("BB symbol differs from its native position binding")
            definition = raw.instruments[symbol.instrument]
            if (definition.product != "linear" or definition.settlement != 0
                    or Fraction(symbol.price_quantum) != Fraction(market.price_quantum)
                    or Fraction(definition.quantity_quantum) * Fraction(definition.multiplier) != Fraction(market.base_units_per_lot)
                    or symbol.minimum_lots != market.minimum_lots or symbol.maximum_lots < market.maximum_lots
                    or symbol.minimum_quote_notional_count * Fraction(raw.currencies[0].quantum) != Fraction(market.minimum_notional)):
                raise ValueError("BB market units differ from the native instrument definition")
        controlled = {row.symbol for row in self.markets}
        if any(row.command.symbol in controlled or row.command.order_id >= self._base
               or row.command.command_id >= self._base for row in orders.scheduled_commands):
            raise ValueError("scheduled orders overlap a BB symbol or command namespace")

    def open(self, request, **options):
        from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

        self._validate_request(request)
        return NativeFinancialStreamSessionV2(request, feedback_policy=FEEDBACK, **options)

    def restore(self, request, packet, **options):
        from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

        self._validate_request(request)
        owner, state = NativeFinancialStreamSessionV2.restore(request, packet,
            expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA, feedback_policy=FEEDBACK, **options)
        try:
            self.restore_state(state)
        except BaseException:
            owner.close()
            raise
        return owner

    def _id(self):
        identifier = self._next
        self._next += 1
        return identifier

    def _place(self, market, side, lots, price, *, passive=False, reduce=False):
        identifier = self._id()
        return OrderExecutionCommand(command_id=identifier, order_id=identifier, action="place",
            task_id=0, revision_id=1, account=self.account, symbol=market.symbol, side=side,
            style="limit", price_ticks=price, tif="gtc" if passive else "ioc",
            demand_unit="lots", demand_count=lots, reduce_only=reduce, post_only=passive)

    def _protection(self, cycle, market, signal, reports, at):
        latest_signal = _visible(self._signals[market.symbol], at)
        if latest_signal is not None and at - latest_signal.received_at <= self.policy.signal_lifetime_ns:
            if any(row.kind == "Filled" and row.fill_delta > 0 and row.economic_at < latest_signal.closes_at
                   and row.received_at < latest_signal.received_at for row in reports):
                cycle.force_exit |= latest_signal.exit_long if cycle.side > 0 else latest_signal.exit_short
        history = self._quote_history[market.symbol]
        end = bisect_left(history, at, key=lambda row: row.received_at)
        for index in range(cycle.quote_cursor, end):
            quote = history[index]
            if (cycle.watermark is not None and quote.economic_at <= cycle.watermark
                    or quote.received_at - quote.economic_at > self.policy.quote_age_ns):
                continue
            lots, tick_lots, _, _ = actual_entry_basis(row for row in reports
                if row.economic_at < quote.economic_at and row.received_at < quote.received_at)
            cycle.watermark = quote.economic_at
            if not lots:
                continue
            mean = Fraction(tick_lots, lots)
            movement = cycle.side * (quote.last - mean)
            stop_due = movement <= -signal.stop_ticks
            anchor = mean if cycle.trailing_anchor is None else cycle.trailing_anchor
            if signal.trailing_ticks:
                stop_due |= cycle.side * (quote.last - anchor) <= -signal.trailing_ticks
            cycle.force_exit |= stop_due or (signal.target_ticks > 0 and movement >= signal.target_ticks)
            if cycle.side * (quote.last - anchor) > 0:
                cycle.trailing_anchor = quote.last
        cycle.quote_cursor = end

    def _manage(self, view, market, cycle, signal, quote, reports):
        at = view.received_at
        active_id = cycle.entry_ids[-1]
        active = _last(reports[active_id])
        entry_reports = tuple(report for order_id in cycle.entry_ids for report in reports[order_id])
        basis = actual_entry_basis(entry_reports)
        self._protection(cycle, market, signal, entry_reports, at)
        initial_working = len(cycle.entry_ids) == 1 and not _done(active, active_id)
        if initial_working and (at >= cycle.deadline or cycle.force_exit):
            if cycle.cancel_id is None and active is not None and active.working:
                cycle.cancel_id = self._id()
                return OrderExecutionCommand(command_id=cycle.cancel_id, order_id=active_id, action="cancel")
            return None
        if not _done(active, active_id):
            return None
        if active.kind == "Rejected" and len(cycle.entry_ids) == 1:
            del self._campaigns[market.symbol]
            return None
        physical = view.known_position_count(self.account, market.instrument)
        if physical is None or (physical and physical * cycle.side < 0) or basis[0] < abs(physical):
            return None
        if cycle.force_exit or cycle.reduce_id is not None:
            if cycle.reduce_id is not None and not _done(_last(reports[cycle.reduce_id]), cycle.reduce_id):
                return None
            if not physical:
                del self._campaigns[market.symbol]
                return None
            if quote is None or at < cycle.next_child:
                return None
            side = -cycle.side
            price, _ = execution_bound(market, self.policy, at=at, quote=quote, side=side, lots=abs(physical))
            command = self._place(market, side, abs(physical), price, reduce=True)
            cycle.reduce_id = command.order_id
            cycle.next_child = at + self.policy.child_interval_ns
            return command
        residual = cycle.demand - basis[0]
        if residual < 0:
            raise RuntimeError("native entry filled beyond the campaign target")
        if len(cycle.entry_ids) == 1 and not (
            active.kind in {"Canceled", "Expired"} and active.filled == basis[0] and cycle.cancel_id is not None
        ):
            return None
        if not residual or cycle.slices_left == 0:
            if not physical:
                del self._campaigns[market.symbol]
            return None
        if quote is None or at < cycle.next_child:
            return None
        price, suggested = execution_bound(market, self.policy, at=at, quote=quote, side=cycle.side, lots=residual)
        if cycle.slices_left is None:
            cycle.slices_left = suggested
        lots = min(residual, max(market.minimum_lots, residual // cycle.slices_left))
        if lots < market.minimum_lots or lots * price * Fraction(market.price_quantum) * Fraction(market.base_units_per_lot) < Fraction(market.minimum_notional):
            cycle.slices_left = 0
            return None
        command = self._place(market, cycle.side, lots, price)
        cycle.entry_ids.append(command.order_id)
        cycle.slices_left -= 1
        cycle.next_child = at + self.policy.child_interval_ns
        return command

    def advance(self, owner):
        """Resolve one native wake. The caller owns stream opening and restore."""
        view = owner.advance_orders()
        if view is None:
            return None
        now = view.received_at
        commands = []
        size_equity = None
        nav_read = False
        try:
            for market in self.markets:
                quote = _visible(self._quotes[market.symbol], now)
                if quote is not None and now - quote.economic_at > self.policy.quote_age_ns:
                    quote = None
                cycle = self._campaigns.get(market.symbol)
                if cycle is not None:
                    signal = self._signal_at[market.symbol][cycle.signal_at]
                    ids = (*cycle.entry_ids, *((cycle.reduce_id,) if cycle.reduce_id is not None else ()))
                    command = self._manage(view, market, cycle, signal, quote, received_order_reports(view, ids))
                    if command is not None:
                        commands.append(command)
                    continue
                signal = _visible(self._signals[market.symbol], now)
                if (signal is None or not signal.side or quote is None or not now - signal.received_at <= self.policy.signal_lifetime_ns
                        or self._consumed.get(market.symbol) == signal.closes_at
                        or view.known_position_count(self.account, market.instrument) != 0):
                    continue
                if not nav_read:
                    size_equity = owner.received_nav_at_pending_decision(view.decision_id, view.event_id)
                    nav_read = True
                if size_equity is None:
                    continue
                self._consumed[market.symbol] = signal.closes_at
                lots = entry_lots(market, self.policy, nav=size_equity, signal=signal, quote=quote)
                if not lots:
                    continue
                price = quote.bid if signal.side > 0 else quote.ask
                command = self._place(market, signal.side, lots, price, passive=True)
                self._campaigns[market.symbol] = _Campaign(signal.closes_at, signal.side, lots,
                    now + self.policy.maker_timeout_ns, entry_ids=[command.order_id],
                    quote_cursor=bisect_left(self._quote_history[market.symbol], now, key=lambda row: row.received_at))
                commands.append(command)
        except BaseException:
            owner.fail_order_callback()
            raise
        owner.submit_orders(tuple(commands))
        return now, tuple(commands)

    def snapshot_state(self):
        return canonical_json({"binding": self.binding, "next": self._next,
            "consumed": sorted(self._consumed.items()),
            "campaigns": [(key, asdict(cycle)) for key, cycle in sorted(self._campaigns.items())]}).encode("ascii")

    def restore_state(self, packet):
        raw = strict_json(packet.decode("ascii"))
        if raw["binding"] != self.binding or type(raw["next"]) is not int or raw["next"] < self._base:
            raise ValueError("BB checkpoint belongs to different market, signals or sizing")
        consumed = dict(raw["consumed"])
        campaigns = {key: _Campaign(**cycle) for key, cycle in raw["campaigns"]}
        for key, at in consumed.items():
            market = next((row for row in self.markets if row.symbol == key), None)
            if market is None or not any(signal.closes_at == at and signal.side for signal in market.signals):
                raise ValueError("BB checkpoint signal differs from the bound market")
        ids = []
        for symbol, cycle in campaigns.items():
            if (consumed.get(symbol) != cycle.signal_at or cycle.side not in (-1, 1) or cycle.demand <= 0
                    or not cycle.entry_ids or not 0 <= cycle.quote_cursor <= len(self._quote_history[symbol])):
                raise ValueError("invalid BB checkpoint campaign")
            ids.extend(cycle.entry_ids)
            ids.extend(value for value in (cycle.cancel_id, cycle.reduce_id) if value is not None)
        if len(set(ids)) != len(ids) or any(type(value) is not int or not self._base <= value < raw["next"] for value in ids):
            raise ValueError("invalid BB checkpoint command identity")
        self._next, self._consumed, self._campaigns = raw["next"], consumed, campaigns
