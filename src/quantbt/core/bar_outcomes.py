"""Validate every committed bar fact and account path, then reduce episodes."""
from decimal import Decimal
import json
import math
from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from ..metrics.reporting.ledger_inputs import LedgerObservations
from .entry_basis import COST_POLICY
from .bar_outcome_journal import BarOutcomeJournalV1
from .bar_outcome_source import BarOutcomeSourceV1, bar_closes_identity, bar_fills_identity, digest
from .event_outcome_source import event_calendar, fill_timestamp_ns
from .outcome_source import OutcomeInvalid, OutcomeUnavailable, completed_paths_identity
from .position_episodes import PositionEpisodesV1, near


def _actual_fills(result, source):
    if source.family == "event":
        calendar = {clock: bar for bar, clock in enumerate(source.calendar_ns)}
        return tuple((calendar[fill_timestamp_ns(fill)], source.symbols.index(fill.symbol),
                      float(fill.signed_qty), float(fill.price), float(fill.fee)) for fill in result.fills)
    return tuple((int(row.bar_index), 0, int(row.side) * float(row.qty), float(row.price), float(row.fee))
                 for row in result.metadata["fills_report"].itertuples())


def produce_bar_outcomes(result, source):
    if type(source) is not BarOutcomeSourceV1:
        raise OutcomeInvalid("typed committed bar outcome source required")
    source.validate()
    if source.dropped_rows:
        raise OutcomeUnavailable("complete committed bar outcome journal is truncated")
    if event_calendar(result) != source.calendar_ns:
        raise OutcomeUnavailable("automatic bar outcomes require the exact full executed scope")
    metadata = result.metadata
    native_cash=False
    expected = {("event", "python"): "native_event", ("event", "rust"): "native_event", ("event", "nautilus"): "nautilus", ("intrabar", "reference"): "intrabar_reference",
                ("intrabar", "numba"): "native_intrabar"}[(source.family, source.backend)]
    if metadata.get("backend") != expected or metadata.get("report_level") != "audit":
        raise OutcomeInvalid("committed bar backend/audit authority mismatch")
    if tuple(result.symbols) != source.symbols or bool(result.liquidated) != source.liquidated:
        raise OutcomeInvalid("committed bar symbol/liquidation disposition mismatch")
    if metadata.get("native_account_currency") != source.currency:
        raise OutcomeInvalid("committed bar declared accounting currency mismatch")
    if (source.family == "event" and source.backend=='python' and (metadata.get("native_event_backend_resolved") != "python"
            or metadata.get("execution_contract_id") not in ("event_lifecycle_v4_chronological","event_lifecycle_v5_close_chronological"))):
        raise OutcomeInvalid("committed event source requires a qualified Python chronological contract")
    if source.family=='event' and source.backend=='nautilus':
        from .nautilus_execution_facts import NautilusExecutionFactsV1
        facts=metadata.get('nautilus_execution_facts_v1');marks=metadata.get('nautilus_native_account_marks_v1')
        if (metadata.get('execution_contract_id') not in ('nautilus_candle_vertices_v1','nautilus_candle_liquidity_v2')
                or type(facts) is not NautilusExecutionFactsV1 or type(marks) is not tuple
                or len(marks)!=len(source.calendar_ns) or facts.overflow is not None or not facts.details_retained):
            raise OutcomeInvalid('complete native vertex execution/mark authority required')
        if metadata.get('execution_contract_id')=='nautilus_candle_liquidity_v2':
            from .nautilus_liquidity_facts import verify_native_liquidity
            try:verify_native_liquidity(metadata.get('bar_outcome_policy_v1',{}).get('native_liquidity_v1'),facts.rows)
            except ValueError as error:raise OutcomeInvalid(str(error)) from error
        projected=facts.fills(result.equity.index,result.symbols)
        if len(projected)!=len(result.fills):raise OutcomeInvalid('native execution count differs from result')
        for a,b in zip(projected,result.fills):
            if a!=b:raise OutcomeInvalid('native committed execution identity differs from canonical fill')
        for bar,row in enumerate(marks):
            if row[0]!=bar:raise OutcomeInvalid('native close mark coordinate mismatch')
            near(row[1]+row[2],row[3],'native wallet plus actual unrealized mark')
            near(float(result.equity.iloc[bar]),row[3],'native account NAV path')
            for actual,observed in zip(result.positions.iloc[bar],row[4]):near(float(actual),observed,'native position mark',quantity=True)
        native_cash=metadata.get('bar_outcome_policy_v1',{}).get('native_cash_witness')=='actual_wallet_delta_per_execution_v1'
        if native_cash:
            from .native_money import NativeCashChangeV1,validate_money_quantization
            facts.__post_init__()
            precision=metadata['bar_outcome_policy_v1']['native_money_precision']
            if (any(type(getattr(f,'cash_change',None)) is not NativeCashChangeV1 or f.cash_change.precision!=precision for f in facts.rows)
                    or any(len(row)!=8 or len(row[6])!=len(source.symbols) for row in marks)):
                raise OutcomeInvalid('complete native wallet/currency/per-symbol mark witnesses required')
            native_wallet=Decimal(str(source.initial_equity))
    if source.family=='event' and source.backend=='rust' and source.producer=='native_fullsession_capacity_closeout_v2':
        from .native_capacity_closeout_source import validate_capacity_source
        validate_capacity_source(result,source)
    elif source.family=='event' and source.backend=='rust':
        from .native_closeout_facts import NativeCloseoutFactsV1,project_closeout_facts
        facts=metadata.get('native_forced_closeout_facts_v1')
        policy=metadata.get('bar_outcome_policy_v1',{})
        if (source.producer!='native_fullsession_closeout_v1' or type(facts) is not NativeCloseoutFactsV1
                or metadata.get('native_event_backend_resolved')!='rust'
                or metadata.get('liquidation_execution_v1')!=policy.get('liquidation_execution_v1')
                or not policy.get('liquidation_execution_v1')
                or metadata.get('execution_contract_id') not in ('event_lifecycle_v4_chronological','event_lifecycle_v5_close_chronological')):
            raise OutcomeInvalid('native committed closeout authority required')
        facts.validate()
        from .event_outcome_source import native_calendar_identity
        header=json.loads(facts.header_json)
        if (facts.symbols!=source.symbols or facts.multipliers!=source.multipliers
                or policy.get('native_facts_identity')!=facts.identity
                or header['execution_contract_id']!=metadata['execution_contract_id']
                or header['native_scope_identity']!=policy.get('native_scope_identity')
                or header['native_scope_identity']!=metadata.get('native_event_outcome_scope_identity')
                or header['native_calendar_identity']!=native_calendar_identity(source.calendar_ns)
                or policy.get('execution_policy')!=metadata.get('native_event_outcome_policy_identity')
                or policy.get('market')!=metadata.get('native_event_outcome_market_identity')
                or tuple(header['quantity_steps'])!=tuple(policy.get('quantity_steps',()))
                or header['closeout_fee_rate']!=policy['liquidation_execution_v1']['additional_fee_rate']
                or bool(header['closeout'])!=source.liquidated
                or header['fill_count']!=source.fill_count
                or header['initial_equity']!=source.initial_equity or header['terminal_equity']!=source.terminal_equity
                or tuple(header['terminal_unrealized'])!=source.terminal_unrealized
                or tuple(project_closeout_facts(facts).rows)!=source.rows):
            raise OutcomeInvalid('actual native closeout facts differ from committed bar source')
    policy = metadata.get("bar_outcome_policy_v1")
    if digest(policy) != source.policy_identity:
        raise OutcomeInvalid("committed bar execution policy identity mismatch")
    if source.backend == 'rust' and ('stream_identity' in policy or 'native_bar_input_stream_v1' in metadata):
        from .event_outcome_source import stream_outcome_identity
        observed = stream_outcome_identity(metadata, bars=source.bar_count, fills=source.fill_count)
        if policy.get('stream_identity') != observed:
            raise OutcomeInvalid("committed native closeout stream identity mismatch")
    if (completed_paths_identity(result, source.symbols) != source.paths_identity
            or bar_closes_identity(result) != source.closes_identity or bar_fills_identity(result, source.family) != source.fills_identity):
        raise OutcomeInvalid("committed bar account/fill/price paths differ from source")
    near(float(result.initial_capital), source.initial_equity, "bar initial equity")
    actual_fills = _actual_fills(result, source)
    if len(actual_fills) != source.fill_count:
        raise OutcomeInvalid("committed bar complete fill population mismatch")
    episodes = PositionEpisodesV1(source)
    basis = BarOutcomeJournalV1(source.symbols, source.multipliers,
        carry_cost=metadata.get("bar_outcome_policy_v1", {}).get("basis_arithmetic") == COST_POLICY,
        quantity_steps=metadata.get('bar_outcome_policy_v1',{}).get('native_quantity_steps')
        if source.backend=='nautilus' else metadata.get('bar_outcome_policy_v1',{}).get('quantity_steps'))
    cursor = fill_cursor = 0
    gross_total = fee_total = funding_total = adjustment = terminated_unrealized = 0.
    terminations = adjustments = 0
    previous_bar = -1
    for row in source.rows:
        if row[0] < previous_bar:
            raise OutcomeInvalid("committed bar fact chronology is not monotone")
        previous_bar = row[0]
    for bar in range(source.bar_count):
        bar_fee = 0.
        funding_legs = []
        while cursor < len(source.rows) and source.rows[cursor][0] == bar:
            row = source.rows[cursor]
            _, kind, symbol, before, after, quantity, price, gross, fee, cost, writeoff, index, reason = row
            if kind != "adjustment" and not 0 <= symbol < len(source.symbols):
                raise OutcomeInvalid("committed bar fact symbol outside executed scope")
            if kind == "fill":
                if index != fill_cursor or index >= len(actual_fills):
                    raise OutcomeInvalid("bar actual fill index continuity mismatch")
                actual = actual_fills[index]
                if (bar, symbol) != actual[:2] or not 0 <= symbol < len(source.symbols):
                    raise OutcomeInvalid("bar actual fill symbol/calendar mismatch")
                for left, right, label in ((quantity, actual[2], "quantity"), (price, actual[3], "price"), (fee, actual[4], "fee")):
                    near(left, right, "bar actual fill " + label, quantity=label == "quantity")
                near(cost, 0., "bar fill is not funding")
                near(writeoff, 0., "bar fill is not adjustment")
                if native_cash:
                    cash=facts.rows[fill_cursor].cash_change
                    if Decimal(cash.wallet_before)!=native_wallet:
                        raise OutcomeInvalid('native actual wallet continuity mismatch')
                    near(gross,float(cash.realized_gross),'native actual realized gross')
                    native_wallet=Decimal(cash.wallet_after)
                basis.fill(bar=bar, symbol=symbol, before=before, quantity=quantity, price=price,
                           fee=fee, recorded_gross=gross, reason=reason,
                           recorded_money_precision=precision if native_cash else None)
                episodes.fill(symbol=symbol, before=before, after=after, quantity=quantity,
                    realized=gross, fee=fee, sequence=cursor, bar=bar, timestamp=source.calendar_ns[bar],
                    reason=reason, exact_opening_clock=False,
                    running_total=basis.carry_cost and not native_cash)
                near(after, basis.positions[symbol], "bar actual after inventory", quantity=True)
                gross_total += gross
                bar_fee += fee
                fill_cursor += 1
            elif kind == "funding":
                if index != -1:
                    raise OutcomeInvalid("bar funding cannot name a fill")
                for value in (quantity, gross, fee, writeoff):
                    near(value, 0., "bar funding has no trade/fee/writeoff")
                near(after, before, "bar funding preserves inventory", quantity=True)
                basis.funding(bar=bar, symbol=symbol, position=before, cost=cost)
                episodes.funding(symbol=symbol, position=before, cost=cost)
                funding_legs.append(cost)
            elif kind == "termination":
                if not source.liquidated or not 0 <= symbol < len(source.symbols) or not before or index != -1:
                    raise OutcomeInvalid("actual non-fill liquidation authority required")
                near(before, basis.positions[symbol], "bar terminated inventory", quantity=True)
                for value in (after, quantity, gross, fee, cost, writeoff):
                    near(value, 0., "bar termination cannot invent a fill")
                terminated_unrealized += basis.mark(symbol, price)
                basis.positions[symbol] = basis.remainders[symbol] = 0.
                terminations += 1
            else:
                if (not source.liquidated or adjustments or symbol != -1 or index != -1
                        or any(basis.positions) or not cursor or source.rows[cursor-1][0] != bar
                        or source.rows[cursor-1][-1] not in ("liquidation", "non_fill_liquidation")):
                    raise OutcomeInvalid("bar adjustment requires its actual liquidation boundary")
                for value in (before, after, quantity, price, gross, fee, cost):
                    near(value, 0., "bar account writeoff is not trading PnL")
                adjustment += writeoff
                adjustments += 1
            cursor += 1
        fee_total += bar_fee
        bar_funding = math.fsum(funding_legs)
        funding_total += bar_funding
        near(bar_fee, float(result.fees.iloc[bar]), "bar complete fee path")
        near(bar_funding, float(result.funding.iloc[bar]), "bar complete funding path")
        for symbol, position in enumerate(basis.positions):
            near(position, float(result.positions.iloc[bar, symbol]), "bar complete position path", quantity=True)
        unrealized = sum(basis.unrealized(result.closes.iloc[bar].to_numpy()))
        if native_cash:
            if Decimal(marks[bar][7])!=native_wallet:
                raise OutcomeInvalid('native close wallet differs from actual execution changes')
            near(float(native_wallet),marks[bar][1],'native wallet mark amount')
            for actual,ideal in zip(marks[bar][6],basis.unrealized(result.closes.iloc[bar].to_numpy())):
                validate_money_quantization(actual,ideal,precision)
            unrealized=sum(marks[bar][6])
            near(unrealized,marks[bar][2],'native complete per-symbol unrealized')
        near(source.initial_equity + gross_total - fee_total - funding_total + unrealized + terminated_unrealized + adjustment,
             float(result.equity.iloc[bar]), "bar complete cash/realized/MTM equity path")
    closeout = metadata.get('bar_outcome_policy_v1', {}).get('liquidation_execution_v1')
    expected_adjustments = int(source.liquidated)
    if closeout is not None:
        if ((source.family, source.backend) not in (('event', 'python'),('event', 'rust'))
                or closeout != metadata.get('liquidation_execution_v1')):
            raise OutcomeInvalid('executed liquidation outcome policy authority mismatch')
        expected_adjustments = 0
        if source.liquidated:
            from .accounting_contracts import build_native_accounting_audit
            try:
                audit = build_native_accounting_audit(result, contract_sizes=source.multipliers)
            except (ValueError, KeyError, TypeError) as error:
                raise OutcomeInvalid('executed liquidation outcome audit: '+str(error)) from error
            if terminations or not audit.invariants['passed']:
                raise OutcomeInvalid('executed liquidation requires actual forced fills and reconciled cash')
            credit = float(audit.liquidation_report.iloc[0]['insolvency_writeoff'])
            expected_adjustments = int(credit > 0.)
            near(adjustment, credit, 'actual separate liquidation insolvency credit')
    if fill_cursor != source.fill_count or adjustments != expected_adjustments:
        raise OutcomeInvalid("bar complete fill/liquidation population mismatch")
    for left, right in zip(basis.unrealized(result.closes.iloc[-1].to_numpy()), source.terminal_unrealized):
        if native_cash:validate_money_quantization(right,left,precision)
        else:near(left, right, "bar terminal unrealized")
    if native_cash:
        for observed,actual in zip(source.terminal_unrealized,marks[-1][6]):near(observed,actual,'native terminal mark authority')
    if terminations:
        raise OutcomeUnavailable("non-fill liquidation reconciled; no invented closed trade")
    records = episodes.finish(final_sequence=len(source.rows), terminal_unrealized=dict(zip(source.symbols, source.terminal_unrealized)))
    near(math.fsum(row.net_pnl for row in records), gross_total-fee_total-funding_total, "bar episode net allocation")
    coverage = ReportingCoverageV1(result_identity=source.result_identity, producer=source.producer,
        profile="committed-bar-episodes-v1", ledger="complete", retained_rows=len(records), dropped_rows=0)
    ledger = LedgerObservations(records=records, coverage=coverage, matching="position_episode", valuation_time_ns=source.closing_ns)
    contract = ReportingContractV1(scope="full", unit="closed_trade", currency=source.currency,
        baseline_equity=source.initial_equity, baseline_time_ns=source.opening_ns, scope_end_ns=source.closing_ns,
        sampling="observed_bar", annual_periods=365., equity_clock="bar_close", matching="position_episode",
        ledger_scope="closed_in_scope_lifetime")
    from .executed_outcomes import ProducedOutcomesV1
    return ProducedOutcomesV1(ledger, contract, source, tuple(dict(initial_equity=source.initial_equity,
        all_episode_realized_net=gross_total-fee_total-funding_total, terminal_unrealized=sum(source.terminal_unrealized),
        non_trading_account_adjustment=adjustment, terminal_equity=source.terminal_equity,
        reconciliation_error=source.terminal_equity-(source.initial_equity+gross_total-fee_total-funding_total
            +sum(source.terminal_unrealized)+adjustment), clock_policy="committed_bar_fact_order_v1").items()))
