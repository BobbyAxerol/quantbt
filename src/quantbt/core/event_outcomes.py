"""Validate actual native event deltas, then attribute shared position episodes."""
from collections.abc import Mapping
import math

import numpy as np

from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from ..metrics.reporting.ledger_inputs import LedgerObservations
from .event_outcome_source import (
    EventOutcomeSourceV1, EventOutcomeSourceV2, EventOutcomeSourceV3, event_authority, event_calendar, event_fills_identity,
    event_path_identities, fill_timestamp_ns,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable
from .close_ingress import EVENT_LIFECYCLE_V5_CLOSE_CHRONOLOGICAL
from .position_episodes import PositionEpisodesV1, near


def _liquidation_witness(metadata, source):
    witness = metadata.get("chronological_liquidation_v1")
    if not source.non_fill_liquidation:
        if witness is not None:
            raise OutcomeInvalid("native event liquidation witness without liquidation")
        return None
    if not isinstance(witness, Mapping):
        raise OutcomeInvalid("native event actual liquidation witness required")
    equity = witness.get("pre_liquidation_equity")
    if type(equity) not in (int, float) or not math.isfinite(equity):
        raise OutcomeInvalid("native event finite pre-liquidation equity witness required")
    for name in ("positions", "prices"):
        values = witness.get(name)
        if (type(values) not in (tuple, list) or len(values) != len(source.symbols)
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in values)
                or (name == "prices" and any(value <= 0 for value in values))):
            raise OutcomeInvalid("native event full liquidation witness " + name + " required")
    if not any(position != 0 for position in witness["positions"]):
        raise OutcomeInvalid("native event liquidation witness requires actual inventory")
    opening = witness.get("opening_timestamp_ns")
    closing = witness.get("close_timestamp_ns")
    if type(opening) is not int or type(closing) is not int or opening >= closing:
        raise OutcomeInvalid("native event liquidation witness clocks required")
    phase, segment, fraction = (witness.get(name) for name in ("phase", "segment", "segment_fraction"))
    if (type(segment) is not int or type(fraction) not in (int, float) or not math.isfinite(fraction)
            or not ((phase == "OPEN" and segment == -1 and fraction == 0)
                    or (phase == "PATH" and segment in (0, 1, 2) and 0 <= fraction <= 1)
                    or (phase == "CLOSE" and segment == 2 and fraction == 1))):
        raise OutcomeInvalid("native event liquidation witness phase/clock mismatch")
    return witness


def _check_liquidation_clock(witness, calendar, bar):
    if (witness["close_timestamp_ns"] != calendar[bar]
            or (bar > 0 and witness["opening_timestamp_ns"] < calendar[bar - 1])):
        raise OutcomeInvalid("native event liquidation witness bar/clock mismatch")


def produce_event_outcomes(result, source):
    if type(source) not in (EventOutcomeSourceV1, EventOutcomeSourceV2, EventOutcomeSourceV3):
        raise OutcomeInvalid("typed native event outcome source required")
    if source.invalid:
        raise OutcomeInvalid("native event outcome arithmetic is invalid")
    if (source.dropped_rows or not source.complete
            or (source.processed_bar != source.bar_count - 1 and not source.non_fill_liquidation)):
        raise OutcomeUnavailable("native event outcome journal is incomplete or truncated")
    metadata = event_authority(result,source)
    calendar = event_calendar(result)
    if (len(calendar) != source.bar_count or calendar[0] != source.opening_ns
            or calendar[-1] != source.closing_ns):
        raise OutcomeUnavailable("automatic native event outcomes require the exact full executed scope")
    if calendar != source.calendar_ns:
        raise OutcomeInvalid("native event full calendar identity mismatch")
    if tuple(result.symbols) != source.symbols:
        raise OutcomeInvalid("native event full symbol identity mismatch")
    for name in ("market", "policy"):
        if metadata.get("native_event_outcome_" + name + "_identity") != getattr(source, name + "_identity"):
            raise OutcomeInvalid("native event " + name + " identity mismatch")
    if metadata.get("native_event_outcome_scope_identity") != source.native_scope_identity:
        raise OutcomeInvalid("native event scope identity mismatch")
    if metadata.get("native_account_currency", source.currency) != source.currency:
        raise OutcomeInvalid("native event currency identity mismatch")
    near(result.initial_capital, source.initial_equity, "native event initial equity")
    paths, closes = event_path_identities(result, source.symbols)
    if paths != source.paths_identity or closes != source.closes_identity:
        raise OutcomeInvalid("native event completed account paths or closes differ from source")
    if event_fills_identity(result) != source.fills_identity:
        raise OutcomeInvalid("native event actual fill identity differs from source")
    fills = result.fills
    if len(fills) != source.fill_count:
        raise OutcomeInvalid("native event full actual fill population mismatch")
    if type(result.liquidated) is not bool or result.liquidated != source.non_fill_liquidation:
        raise OutcomeInvalid("native event non-fill liquidation disposition mismatch")
    liquidation = _liquidation_witness(metadata, source)

    episodes = PositionEpisodesV1(source)
    positions = [0.] * len(source.symbols)
    terminated = {}
    fee_by_bar, funding_by_bar = np.zeros(source.bar_count), np.zeros(source.bar_count)
    realized = fees = funding = adjustment = 0.
    fill_cursor = adjustment_count = checked_bar = 0
    previous_bar = 0
    funding_legs = []
    termination_bar = None
    public_positions = result.positions.to_numpy()

    def check_positions(stop):
        nonlocal checked_bar
        for bar in range(checked_bar, stop):
            for symbol, position in enumerate(positions):
                near(float(public_positions[bar, symbol]), position, "native event per-bar inventory", quantity=True)
        checked_bar = stop

    for ordinal, (integer, amount) in enumerate(zip(source.integer_rows(), source.financial_rows())):
        sequence, bar, kind, symbol, fill_index = map(int, integer)
        before, after, quantity, price, gross, fee, cost, writeoff = map(float, amount)
        if sequence != ordinal or not previous_bar <= bar <= source.processed_bar:
            raise OutcomeInvalid("complete ordered native event sequence/calendar required")
        check_positions(bar)
        if bar != previous_bar and funding_legs:
            funding_by_bar[previous_bar] = math.fsum(funding_legs)
            funding += funding_by_bar[previous_bar]
            funding_legs.clear()
        previous_bar = bar
        if kind != 3:
            if not 0 <= symbol < len(positions):
                raise OutcomeInvalid("native event fact symbol outside full scope")
            near(before, positions[symbol], "native event inventory continuity", quantity=True)
        if termination_bar is not None and (bar != termination_bar or kind not in (2, 3)):
            raise OutcomeInvalid("native event trade/funding after non-fill liquidation")
        if kind == 0:
            if fill_index != fill_cursor or fill_cursor >= len(fills):
                raise OutcomeInvalid("native event actual fill index continuity")
            fill = fills[fill_cursor]
            if fill.symbol != source.symbols[symbol] or fill_timestamp_ns(fill) != calendar[bar]:
                raise OutcomeInvalid("native event actual fill symbol/bar mismatch")
            near(quantity, fill.signed_qty, "native event actual signed fill quantity", quantity=True)
            near(price, fill.price, "native event actual execution price")
            near(fee, fill.fee, "native event actual fill fee")
            near(cost, 0., "native event fill is not funding")
            near(writeoff, 0., "native event fill is not account adjustment")
            if before == 0 or (before > 0) == (quantity > 0):
                near(gross, 0., "native event opening/scale-in cannot realize PnL")
            episodes.fill(symbol=symbol, before=before, after=after, quantity=quantity, realized=gross,
                fee=fee, sequence=sequence, bar=bar, timestamp=calendar[bar], reason="fill",
                exact_opening_clock=False, running_total=type(source) is not EventOutcomeSourceV1)
            positions[symbol] = after
            realized += gross
            fees += fee
            fee_by_bar[bar] += fee
            fill_cursor += 1
        elif kind == 1:
            if fill_index != -1 or price < 0:
                raise OutcomeInvalid("native event funding cannot name a fill/negative reference price")
            near(after, before, "native event funding inventory unchanged", quantity=True)
            for value in (quantity, gross, fee, writeoff):
                near(value, 0., "native event funding has no fill/realized/fee/adjustment")
            episodes.funding(symbol=symbol, position=before, cost=cost)
            funding_legs.append(cost)
        elif kind == 2:
            if (fill_index != -1 or before == 0 or price <= 0 or symbol in terminated
                    or not source.non_fill_liquidation or adjustment_count):
                raise OutcomeInvalid("native event actual non-fill termination required")
            near(after, 0., "native event termination inventory", quantity=True)
            for value in (quantity, gross, fee, cost, writeoff):
                near(value, 0., "native event termination cannot invent trade economics")
            _check_liquidation_clock(liquidation, calendar, bar)
            near(before, liquidation["positions"][symbol], "native event liquidation witness quantity", quantity=True)
            near(price, liquidation["prices"][symbol], "native event liquidation witness reference price")
            # Retain episode costs internally without manufacturing a closure.
            terminated[symbol] = before
            positions[symbol] = 0.
            termination_bar = bar
        elif kind == 3:
            if (symbol != -1 or fill_index != -1 or not source.non_fill_liquidation or adjustment_count
                    or (termination_bar is not None and termination_bar != bar)
                    or any(position != 0 for position in positions)):
                raise OutcomeInvalid("native event account adjustment requires actual non-fill liquidation")
            for value in (before, after, quantity, price, gross, fee, cost):
                near(value, 0., "native event account adjustment has no trade economics")
            _check_liquidation_clock(liquidation, calendar, bar)
            near(writeoff, -liquidation["pre_liquidation_equity"],
                 "native event liquidation witness pre-liquidation equity adjustment")
            adjustment += writeoff
            adjustment_count += 1
            termination_bar = bar
            near(float(result.equity.iloc[bar]), 0., "native event zero-equity adjustment path")
        else:
            raise OutcomeInvalid("unsupported native event fact kind")
    check_positions(source.bar_count)
    if (fill_cursor != source.fill_count or (termination_bar is not None) != source.non_fill_liquidation
            or adjustment_count != int(source.non_fill_liquidation)):
        raise OutcomeInvalid("native event full fill/termination population mismatch")
    if termination_bar is not None:
        if set(terminated) != {symbol for symbol, position in enumerate(liquidation["positions"]) if position != 0}:
            raise OutcomeInvalid("native event full liquidation witness inventory population mismatch")
        for equity in result.equity.iloc[termination_bar:]:
            near(float(equity), 0., "native event liquidated equity tail")
    if not terminated:
        near(source.total_terminated_unrealized, 0., "native event no terminated unrealized")
    elif any(position != 0 for position in positions):
        raise OutcomeInvalid("native event non-fill liquidation left live inventory")
    if funding_legs:
        funding_by_bar[previous_bar] = math.fsum(funding_legs)
        funding += funding_by_bar[previous_bar]
    for actual, expected, label in ((realized, source.total_realized, "total realized"),
            (fees, source.total_fee, "total fee"), (funding, source.total_funding, "total funding"),
            (adjustment, source.total_account_adjustment, "total account adjustment"),
            (float(result.equity.iloc[-1]), source.terminal_equity, "terminal equity")):
        near(actual, expected, "native event " + label)
    for symbol, (position, unrealized) in enumerate(zip(source.terminal_positions, source.terminal_unrealized)):
        near(positions[symbol], position, "native event terminal inventory", quantity=True)
        near(episodes.positions[symbol], position + terminated.get(symbol, 0.),
             "native event episode/terminated inventory", quantity=True)
        if position == 0:
            near(unrealized, 0., "native event flat terminal unrealized")
    for actual, expected, label in ((fee_by_bar, result.fees.to_numpy(), "fee path"),
                                   (funding_by_bar, result.funding.to_numpy(), "funding path")):
        for left, right in zip(actual, expected):
            near(float(left), float(right), "native event " + label)
    records = episodes.finish(final_sequence=source.event_count,
        terminal_unrealized=dict(zip(source.symbols, source.terminal_unrealized)))
    net = math.fsum(row.net_pnl for row in records)
    near(sum(row.gross_pnl for row in records), realized, "native event gross allocation")
    near(sum(row.allocated_fee for row in records), fees, "native event fee allocation")
    near(math.fsum(row.allocated_funding_cost for row in records), funding, "native event funding allocation")
    unrealized = sum(source.terminal_unrealized)
    reconciled = source.initial_equity + net + unrealized + source.total_terminated_unrealized + adjustment
    near(reconciled, source.terminal_equity, "native event initial/net/unrealized/termination/adjustment identity")
    if source.non_fill_liquidation:
        raise OutcomeUnavailable("native event non-fill liquidation reconciled; whole closed-trade report unavailable")

    coverage = ReportingCoverageV1(result_identity=source.result_identity, producer=source.producer,
        profile="native-event-position-episodes-v1", ledger="complete", retained_rows=len(records), dropped_rows=0)
    ledger = LedgerObservations(records=records, coverage=coverage, matching="position_episode",
                                valuation_time_ns=source.closing_ns)
    contract = ReportingContractV1(scope="full", unit="closed_trade", currency=source.currency,
        baseline_equity=source.initial_equity, baseline_time_ns=source.opening_ns, scope_end_ns=source.closing_ns,
        sampling="observed_bar", annual_periods=365., equity_clock="bar_close", matching="position_episode",
        ledger_scope="closed_in_scope_lifetime")
    from .executed_outcomes import ProducedOutcomesV1
    return ProducedOutcomesV1(ledger, contract, source, reconciliation=tuple(dict(
        initial_equity=source.initial_equity, all_episode_realized_net=net, terminal_unrealized=unrealized,
        terminated_unrealized=source.total_terminated_unrealized, non_trading_account_adjustment=adjustment,
        terminal_equity=source.terminal_equity, reconciliation_error=reconciled-source.terminal_equity,
        clock_policy=("chronological_v5_modeled_bar_label"
                      if metadata["execution_contract_id"] == EVENT_LIFECYCLE_V5_CLOSE_CHRONOLOGICAL
                      else "chronological_v4_modeled_bar_label")).items()))
