"""Native intrabar facts to shared position episodes and account reconciliation."""
import numpy as np

from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from ..metrics.reporting.ledger_inputs import LedgerObservations
from .intrabar_outcome_source import IntrabarOutcomeSourceV1, fill_identity
from .outcome_source import OutcomeInvalid, OutcomeUnavailable, completed_paths_identity
from .position_episodes import PositionEpisodesV1, near


def validate_intrabar_outcome_binding(result, source):
    """Rebind an admitted source to current result data without replay/reduction."""
    if type(source) is not IntrabarOutcomeSourceV1:
        raise OutcomeInvalid("typed native intrabar outcome authority required")
    if source.invalid:
        raise OutcomeInvalid("native intrabar outcome arithmetic is invalid")
    if source.dropped_rows:
        raise OutcomeUnavailable("native intrabar outcome journal is truncated")
    metadata = result.metadata
    if metadata.get("audit_detail_truncated") is True:
        raise OutcomeUnavailable("native intrabar actual fill detail is truncated")
    if (metadata.get("engine_id") not in {"intrabar_bracket_v1", "intrabar_bracket_chronological_v1"} or metadata.get("backend") != "rust_intrabar" or
            metadata.get("rust_intrabar_authority") is not True or metadata.get("report_level") != "audit"):
        raise OutcomeInvalid("different intrabar account authority/profile")
    ordered = metadata.get("engine_id") == "intrabar_bracket_chronological_v1"
    if (source.clock_policy.startswith("chronological_path_v1:") != ordered or
            (ordered and metadata.get("risk_order_policy") != "chronological_path_v1")):
        raise OutcomeInvalid("intrabar outcome execution clock mismatch")
    index = result.equity.index
    if (len(index) != source.bar_count or int(index[0].value) != source.opening_ns or
            int(index[-1].value) != source.closing_ns):
        raise OutcomeUnavailable("automatic intrabar outcomes require the exact full executed scope")
    if tuple(result.symbols) != source.symbols or metadata.get("data_signature") != source.market_signature:
        raise OutcomeInvalid("intrabar outcome symbol/market mismatch")
    if metadata.get("native_account_currency") != source.currency:
        raise OutcomeInvalid("intrabar outcome currency differs from the executed account")
    for key, expected in (("native_execution_request_fingerprint", source.request_fingerprint),
                          ("native_execution_terminal_fingerprint", source.terminal_fingerprint)):
        if metadata.get(key) != expected:
            raise OutcomeInvalid("intrabar native execution identity mismatch")
    near(result.initial_capital, source.initial_equity, "intrabar opening equity")
    if completed_paths_identity(result, source.symbols) != source.paths_identity:
        raise OutcomeInvalid("intrabar completed account paths differ from source")
    near(float(result.equity.iloc[-1]), source.terminal_equity, "intrabar terminal equity path")
    near(float(result.positions.iloc[-1, 0]), source.terminal_position, "intrabar terminal inventory", quantity=True)
    if bool(result.liquidated) != source.liquidated:
        raise OutcomeInvalid("intrabar liquidation disposition mismatch")
    fills = metadata.get("fills_report")
    if fills is None or fill_identity(fills) != source.fills_identity or len(fills) != source.fill_count:
        raise OutcomeInvalid("intrabar actual fill population differs from source")
    return index, fills


def produce_intrabar_outcomes(result, source):
    index, fills = validate_intrabar_outcome_binding(result, source)
    episodes = PositionEpisodesV1(source)
    fee_by_bar = np.zeros(source.bar_count)
    funding_by_bar = np.zeros(source.bar_count)
    realized = fees = funding = adjustment = 0.
    fill_cursor = adjustment_count = 0
    previous_bar = 0
    last_liquidation = None
    clock = index.as_unit("ns").asi8
    for ordinal, (integer, amount) in enumerate(zip(source.integer_rows(), source.financial_rows())):
        sequence, bar, kind, fill_index = map(int, integer)
        before, after, gross, fee, cost, account_adjustment = map(float, amount)
        if sequence != ordinal or not previous_bar <= bar < source.bar_count:
            raise OutcomeInvalid("complete ordered intrabar fact sequence/calendar required")
        previous_bar = bar
        if kind == 0:
            if fill_index != fill_cursor or fill_cursor >= len(fills):
                raise OutcomeInvalid("intrabar native fill index continuity")
            fill = fills.iloc[fill_cursor]
            if int(fill["bar_index"]) != bar:
                raise OutcomeInvalid("intrabar fill clock differs from native fact")
            near(fee, float(fill["fee"]), "intrabar actual fill fee")
            near(cost, 0., "fill is not funding")
            near(account_adjustment, 0., "fill is not an account writeoff")
            reason = str(fill["reason"])
            episodes.fill(symbol=0, before=before, after=after,
                quantity=int(fill["side"])*float(fill["qty"]), realized=gross, fee=fee,
                sequence=sequence, bar=bar, timestamp=int(clock[bar]), reason=reason,
                exact_opening_clock=False)
            realized += gross
            fees += fee
            fee_by_bar[bar] += fee
            last_liquidation = (sequence, bar) if reason == "liquidation" else None
            fill_cursor += 1
        elif kind == 1:
            if fill_index != -1:
                raise OutcomeInvalid("funding cannot name a fill")
            near(after, before, "funding inventory unchanged", quantity=True)
            near(gross, 0., "funding is not realized trade PnL")
            near(fee, 0., "funding is not a fill fee")
            near(account_adjustment, 0., "funding is not a writeoff")
            episodes.funding(symbol=0, position=before, cost=cost)
            funding += cost
            funding_by_bar[bar] += cost
            last_liquidation = None
        elif kind == 2:
            if fill_index != -1 or last_liquidation != (sequence-1, bar) or not source.liquidated:
                raise OutcomeInvalid("account adjustment requires its immediately preceding actual liquidation fill")
            for value, name in ((before, "adjustment inventory"), (after, "adjustment inventory"),
                                (gross, "adjustment is not trade PnL"), (fee, "adjustment is not fee"),
                                (cost, "adjustment is not funding")):
                near(value, 0., name)
            adjustment += account_adjustment
            adjustment_count += 1
            last_liquidation = None
        else:
            raise OutcomeInvalid("unsupported native intrabar outcome fact kind")
    if fill_cursor != source.fill_count or adjustment_count != int(source.liquidated):
        raise OutcomeInvalid("intrabar full fill/liquidation observation population mismatch")
    for actual, expected, name in ((realized, source.total_realized, "total native realized"),
            (fees, source.total_fee, "total native fees"), (funding, source.total_funding, "total native funding"),
            (adjustment, source.total_account_adjustment, "native account adjustment"),
            (episodes.positions[0], source.terminal_position, "terminal quantity")):
        near(actual, expected, name)
    for actual, expected, label in ((fee_by_bar, result.fees.to_numpy(), "fee path"),
                                   (funding_by_bar, result.funding.to_numpy(), "funding path")):
        for left, right in zip(actual, expected):
            near(float(left), float(right), label)
    if source.terminal_position == 0:
        near(source.terminal_unrealized, 0., "flat unrealized PnL")
    records = episodes.finish(final_sequence=source.event_count, terminal_unrealized=source.terminal_unrealized)
    net = sum(row.net_pnl for row in records)
    near(sum(row.gross_pnl for row in records), realized, "native gross allocation")
    near(sum(row.allocated_fee for row in records), fees, "native fee allocation")
    near(sum(row.allocated_funding_cost for row in records), funding, "native funding allocation")
    reconciled = source.initial_equity+net+source.terminal_unrealized+adjustment
    near(reconciled, source.terminal_equity, "native MTM/trading/adjustment decomposition")
    coverage = ReportingCoverageV1(result_identity=source.result_identity, producer=source.producer,
        profile="native-intrabar-position-episodes-v1", ledger="complete", retained_rows=len(records), dropped_rows=0)
    ledger = LedgerObservations(records=records, coverage=coverage, matching="position_episode", valuation_time_ns=source.closing_ns)
    contract = ReportingContractV1(scope="full", unit="closed_trade", currency=source.currency,
        baseline_equity=source.initial_equity, baseline_time_ns=source.opening_ns, scope_end_ns=source.closing_ns,
        sampling="observed_bar", annual_periods=365., equity_clock="bar_close", matching="position_episode",
        ledger_scope="closed_in_scope_lifetime")
    from .executed_outcomes import ProducedOutcomesV1
    return ProducedOutcomesV1(ledger, contract, source, reconciliation=tuple(dict(
        initial_equity=source.initial_equity, all_episode_realized_net=net, terminal_unrealized=source.terminal_unrealized,
        non_trading_account_adjustment=adjustment, terminal_equity=source.terminal_equity,
        reconciliation_error=reconciled-source.terminal_equity, clock_policy=source.clock_policy).items()))
