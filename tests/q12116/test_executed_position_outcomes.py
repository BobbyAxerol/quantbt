"""Hand-recorded native account deltas, never a fill or account simulator."""
from copy import deepcopy
from dataclasses import replace
import pickle
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.executed_outcomes import OutcomeInvalid, OutcomeUnavailable, produce_completed_outcomes
from quantbt.core.outcome_source import ExecutedOutcomeSourceV1, build_fill_replay_outcome_source
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.verification.canonical_trace_v2 import CanonicalEventKindV2 as K, CanonicalTraceRowV2 as Row, CanonicalTraceV2


def completed(events=(), *, symbols=("ETH",), positions=None, cash=(1000., 1000., 1000.),
              equity=None, fees=None, funding=None, realized=0., currency="USD"):
    """Events carry explicit before/after economics; no prices are matched."""
    index = pd.date_range("2022-01-01", periods=len(cash), freq="D", tz="UTC")
    rows, old_cash, old_realized = [], 1000., 0.
    for bar in range(len(index)):
        for event in events:
            at, kind, symbol, qty, fee, before, after, cb, ca, rb, ra, *price = event
            if at != bar: continue
            rows.append(Row(sequence=len(rows), bar_index=bar, event_timestamp_ns=int(index[bar].value),
                effective_timestamp_ns=int(index[bar].value), event_kind=kind, symbol_id=symbol, qty=qty,
                price=price[0] if price else 100., fee=fee, position_before=before, position_after=after,
                cash_before=cb, cash_after=ca, realized_pnl_before=rb, realized_pnl_after=ra))
            old_cash, old_realized = ca, ra
        rows.append(Row(sequence=len(rows), bar_index=bar, event_timestamp_ns=int(index[bar].value),
            effective_timestamp_ns=int(index[bar].value), event_kind=K.ACCOUNT_SNAPSHOT,
            cash_before=old_cash, cash_after=old_cash, realized_pnl_before=old_realized, realized_pnl_after=old_realized))
    trace = CanonicalTraceV2.from_rows(rows)
    position = np.zeros((len(index), len(symbols))) if positions is None else np.array(positions, dtype=float)
    fees = np.zeros(len(index)) if fees is None else np.array(fees, dtype=float)
    funding = np.zeros(len(index)) if funding is None else np.array(funding, dtype=float)
    equity = cash if equity is None else equity
    score = dict(final_cash=cash[-1], final_equity=equity[-1], total_realized_pnl=realized,
        total_fees=float(fees.sum()), total_funding=float(funding.sum()),
        accepted_fill_count=sum(row.event_kind == K.FILL_COMMITTED for row in rows),
        accepted_funding_count=sum(row.event_kind == K.FUNDING_APPLIED for row in rows),
        account_fingerprint="native-account", trace_fingerprint=trace.fingerprint())
    result = SimpleNamespace(profile="audit", score=score, equity=pd.Series(equity, index=index),
        positions=pd.DataFrame(position, index=index, columns=["Position_"+symbol for symbol in symbols]),
        fees=pd.Series(fees, index=index), funding=pd.Series(funding, index=index), canonical_trace=trace,
        initial_capital=1000., symbols=list(symbols),
        metadata=dict(engine_id="fill_replay_v2_rust", accounting_authority="linear_gross_cross_v1",
            data_signature="exact-market", canonical_trace_v2=trace))
    tape = SimpleNamespace(symbols=symbols, timestamps_ns=index.asi8, n_bars=len(index), signature="exact-market")
    source = build_fill_replay_outcome_source(result=result, tape=tape,
        account=SimpleNamespace(base_currency=currency, initial_capital=1000.))
    result.metadata["executed_outcome_source_v1"] = source
    return result


def partial():
    return completed([(0, K.FILL_COMMITTED, 0, 2., .2, 0., 2., 1000., 999.8, 0., 0.),
        (1, K.FILL_COMMITTED, 0, -1., .11, 2., 1., 999.8, 1009.69, 0., 10., 110.),
        (2, K.FILL_COMMITTED, 0, -1., .09, 1., 0., 1009.69, 999.6, 10., 0., 90.)],
        positions=[[2.], [1.], [0.]], cash=(999.8, 1009.69, 999.6),
        equity=(999.8, 1019.69, 999.6), fees=(.2, .11, .09))


def test_partial_exit_wins_are_not_independent_closed_trade_wins():
    produced = produce_completed_outcomes(partial())
    assert len(produced.ledger.records) == 1
    row = produced.ledger.records[0]
    assert row.gross_pnl == 0. and row.net_pnl == pytest.approx(-.4)
    metrics = reduce_ledger(produced.ledger, produced.contract)
    assert metrics.metric("closed_trade.closed_count").value == 1
    assert metrics.metric("closed_trade.loss_count").value == 1
    assert metrics.metric("closed_trade.win_rate").value == 0.
    assert not produced.ledger.rosters and row.action_id is None


def test_scale_in_uses_recorded_native_gross_not_a_new_cost_basis_matcher():
    result = completed([(0,K.FILL_COMMITTED,0,1.,.1,0.,1.,1000.,999.9,0.,0.),
        (1,K.FILL_COMMITTED,0,1.,.12,1.,2.,999.9,999.78,0.,0.,120.),
        (2,K.FILL_COMMITTED,0,-2.,.222,2.,0.,999.78,1001.558,0.,2.,111.)],
        positions=[[1.],[2.],[0.]], cash=(999.9,999.78,1001.558),
        equity=(999.9,1019.78,1001.558), fees=(.1,.12,.222), realized=2.)
    rows = produce_completed_outcomes(result).ledger.records
    assert len(rows) == 1 and rows[0].gross_pnl == 2.
    assert rows[0].net_pnl == pytest.approx(1.558)


def test_reversal_splits_only_the_recorded_fee_and_keeps_each_actual_episode():
    result = completed([(0,K.FILL_COMMITTED,0,2.,.2,0.,2.,1000.,999.8,0.,0.),
        (1,K.FILL_COMMITTED,0,-3.,.33,2.,-1.,999.8,1019.47,0.,20.,110.),
        (2,K.FILL_COMMITTED,0,1.,.1,-1.,0.,1019.47,1029.37,20.,30.)],
        positions=[[2.],[-1.],[0.]], cash=(999.8,1019.47,1029.37),
        equity=(999.8,1019.47,1029.37), fees=(.2,.33,.1), realized=30.)
    rows = produce_completed_outcomes(result).ledger.records
    assert [row.side for row in rows] == ["long", "short"]
    assert [row.net_pnl for row in rows] == pytest.approx([19.58,9.79])
    assert sum(row.allocated_fee for row in rows) == pytest.approx(.63)
    assert rows[0].close_reason == "reversal"


@pytest.mark.parametrize("charge", [1., -1.])
def test_signed_funding_uses_native_cash_delta_not_absolute_display_fee(charge):
    result = completed([(0,K.FILL_COMMITTED,0,2.,0.,0.,2.,1000.,1000.,0.,0.),
        (1,K.FUNDING_APPLIED,0,0.,abs(charge),2.,2.,1000.,1000.-charge,0.,0.),
        (2,K.FILL_COMMITTED,0,-2.,0.,2.,0.,1000.-charge,1010.-charge,0.,10.,105.)],
        positions=[[2.],[2.],[0.]], cash=(1000.,1000.-charge,1010.-charge),
        funding=(0.,charge,0.), realized=10.)
    row = produce_completed_outcomes(result).ledger.records[0]
    assert row.allocated_funding_cost == charge and row.net_pnl == 10.-charge


def test_open_episode_keeps_realized_costs_and_native_aggregate_unrealized():
    result = completed([(0,K.FILL_COMMITTED,0,2.,.2,0.,2.,1000.,999.8,0.,0.),
        (1,K.FILL_COMMITTED,0,-1.,.11,2.,1.,999.8,1009.69,0.,10.,110.)],
        positions=[[2.],[1.]], cash=(999.8,1009.69), equity=(999.8,1019.69), fees=(.2,.11), realized=10.)
    produced = produce_completed_outcomes(result)
    row = produced.ledger.records[0]
    assert row.closed_at_ns is None and row.net_pnl == pytest.approx(9.69)
    assert row.open_unrealized_pnl == pytest.approx(10.)
    metrics = reduce_ledger(produced.ledger, produced.contract)
    assert metrics.metric("closed_trade.closed_count").value == 0
    assert metrics.metric("closed_trade.win_rate").value is None
    assert metrics.metric("closed_trade.open_at_observation_end_count").value == 1


def test_zero_fills_is_a_complete_zero_population_not_zero_percent_win_rate():
    produced = produce_completed_outcomes(completed())
    assert produced.ledger.records == ()
    report = reduce_ledger(produced.ledger, produced.contract)
    assert report.metric("closed_trade.closed_count").value == 0
    assert report.metric("closed_trade.win_rate").value is None


def test_actual_liquidation_fill_is_distinct_from_accepted_user_fill_count():
    result = completed([(0,K.FILL_COMMITTED,0,1.,0.,0.,1.,1000.,1000.,0.,0.),
        (1,K.LIQUIDATION_FILL,0,-1.,.09,1.,0.,1000.,989.91,0.,-10.,90.)],
        positions=[[1.],[0.]], cash=(1000.,989.91), fees=(0.,.09), realized=-10.)
    row = produce_completed_outcomes(result).ledger.records[0]
    assert row.close_reason == "liquidation_fill" and row.net_pnl == pytest.approx(-10.09)


@pytest.mark.parametrize("name", ["equity", "fees", "funding"])
def test_changed_public_path_is_not_a_different_silent_outcome_population(name):
    result = partial()
    getattr(result,name).iloc[1] += .01
    with pytest.raises(OutcomeInvalid, match="account paths differ"):
        produce_completed_outcomes(result)


def test_scope_clone_cannot_implicitly_reuse_full_trade_population():
    result = partial()
    result.equity = result.equity.iloc[1:]
    with pytest.raises(OutcomeUnavailable, match="exact full executed scope"):
        produce_completed_outcomes(result)


def test_trace_mutation_and_missing_tail_are_invalid_not_zero_outcomes():
    for mutate in (lambda trace: CanonicalTraceV2.from_rows(trace.rows[:-1]),
                   lambda trace: CanonicalTraceV2.from_rows((replace(trace.rows[0], fee=.21),*trace.rows[1:]))):
        result = partial()
        result.metadata["canonical_trace_v2"] = mutate(result.metadata["canonical_trace_v2"])
        with pytest.raises(OutcomeInvalid, match="trace content or completeness"):
            produce_completed_outcomes(result)


@pytest.mark.parametrize("field,value", [("accepted_fill_count",2), ("total_fee",.5),
    ("terminal_cash",999.), ("terminal_positions",(1.,)), ("trace_rows",0)])
def test_native_totals_or_counts_do_not_silently_override_recorded_facts(field,value):
    result = partial()
    result.metadata["executed_outcome_source_v1"] = replace(result.metadata["executed_outcome_source_v1"], **{field:value})
    with pytest.raises(OutcomeInvalid): produce_completed_outcomes(result)


def test_source_and_produced_outcomes_survive_copy_pickle_without_mutable_headers():
    original = partial()
    for result in (deepcopy(original),pickle.loads(pickle.dumps(original))):
        produced = produce_completed_outcomes(result)
        assert produced.source.result_identity == original.metadata["executed_outcome_source_v1"].result_identity
        assert produced.ledger.records[0].net_pnl == pytest.approx(-.4)


def test_source_json_roundtrip_is_full_and_identity_bound():
    source = partial().metadata["executed_outcome_source_v1"]
    metadata = json.loads(json.dumps(source.to_metadata(), allow_nan=False))
    assert ExecutedOutcomeSourceV1.from_metadata(metadata) == source
    for bad in (dict(metadata, unknown=1), {key:value for key,value in metadata.items() if key != "currency"},
                dict(metadata, result_identity="wrong")):
        with pytest.raises(OutcomeInvalid): ExecutedOutcomeSourceV1.from_metadata(bad)


@pytest.mark.parametrize("currency", [None, "", " ", 1])
def test_undefined_audit_currency_rejects_before_native_import(currency, monkeypatch):
    from quantbt.core import fill_replay_v2 as replay
    from quantbt.core.schema import AccountConfig
    account = AccountConfig(initial_capital=1000., base_currency=currency)
    def forbidden():
        raise AssertionError("invalid audit currency must reject before native import")
    monkeypatch.setattr(replay, "_load_native_module", forbidden)
    with pytest.raises(replay.FillReplayV2Error, match="explicit base_currency"):
        replay.run_fill_replay_v2_native(tape=SimpleNamespace(bar_timestamp_semantics="close"),
            fills=replay.FillReplayTapeV2.empty(), funding=None, account=account,
            contract_sizes=[1.], leverages=[2.], output_profile="audit")
