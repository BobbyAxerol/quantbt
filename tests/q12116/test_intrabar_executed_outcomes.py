"""Hand-recorded owner facts, not a candle matcher or a replayed account."""
from copy import deepcopy
from dataclasses import replace
import json
import pickle
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.executed_outcomes import produce_completed_outcomes, OutcomeInvalid, OutcomeUnavailable
from quantbt.core.intrabar_outcome_source import build_intrabar_outcome_source
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics


def recorded(case="partial"):
    idx = pd.date_range("2022-01-01", periods=3, freq="D", tz="UTC")
    integers = [[0,1,0,0],[1,2,0,1]]
    amounts = [[0.,10.,0.,.4,0.,0.],[10.,8.,20.,.088,0.,0.]]
    fills = [(1,1,10.,100.,.4,"entry"),(2,-1,2.,110.,.088,"take_profit")]
    equity, positions, fee, fund = [1000.,999.6,1179.512], [0.,10.,8.], [0.,.4,.088], [0.,0.,0.]
    gross, unrealized, adjustment = 20.,160.,0.
    if case == "flat":
        integers += [[2,2,0,2]]
        amounts += [[8.,0.,-80.,.288,0.,0.]]
        fills += [(2,-1,8.,90.,.288,"stop_loss")]
        equity[-1], positions[-1], fee[-1], gross, unrealized = 939.224,0.,.376,-60.,0.
    elif case == "funding":
        integers += [[2,2,1,-1]]
        amounts += [[8.,8.,0.,0.,9.6,0.]]
        fund[-1], equity[-1] = 9.6,1169.912
    elif case == "liquidation":
        integers = [[0,1,0,0],[1,2,0,1],[2,2,2,-1]]
        amounts = [[0.,19.,0.,0.,0.,0.],[19.,0.,-1140.,0.,0.,0.],[0.,0.,0.,0.,0.,140.]]
        fills = [(1,1,19.,100.,0.,"entry"),(2,-1,19.,40.,0.,"liquidation")]
        equity, positions, fee, gross, unrealized, adjustment = [1000.,1000.,0.],[0.,19.,0.],[0.,0.,0.],-1140.,0.,140.
    elif case == "empty":
        integers, amounts, fills = [],[],[]
        equity, positions, fee, gross, unrealized = [1000.]*3,[0.]*3,[0.]*3,0.,0.
    frame = pd.DataFrame([dict(bar_index=bar,sequence=i,side=side,qty=qty,price=price,fee=fee_,reason=reason)
        for i,(bar,side,qty,price,fee_,reason) in enumerate(fills)])
    kernel = SimpleNamespace(equity=pd.Series(equity,index=idx), position=pd.Series(positions,index=idx,name="Position_ETH"),
        fees=pd.Series(fee,index=idx), funding=pd.Series(fund,index=idx), fills_report=frame)
    payload = dict(executed_outcome_facts_v1=dict(schema="quantbt.intrabar.executed_outcomes.v1", initial_equity=1000.,
        terminal_equity=equity[-1], terminal_position=positions[-1], terminal_unrealized=unrealized,
        total_realized=gross, total_fee=sum(fee), total_funding=sum(fund), total_account_adjustment=adjustment,
        fill_count=len(fills), event_count=len(integers), retained_rows=len(integers), dropped_rows=0, invalid=False),
        executed_outcome_i64=np.array(integers,dtype=np.int64).reshape(-1,4),
        executed_outcome_f64=np.array(amounts,dtype=np.float64).reshape(-1,6),
        output_profile="audit",request_fingerprint="native-request",terminal_fingerprint="native-terminal",liquidated=case=="liquidation")
    tape = SimpleNamespace(symbols=("ETH",),timestamps_ns=idx.asi8,n_bars=3,signature="market",bar_timestamp_semantics="close")
    source = build_intrabar_outcome_source(payload=payload,result=kernel,tape=tape,
        account=SimpleNamespace(base_currency="USDT",initial_capital=1000.))
    result = SimpleNamespace(equity=kernel.equity,positions=kernel.position.to_frame(),fees=kernel.fees,funding=kernel.funding,
        symbols=["ETH"],initial_capital=1000.,liquidated=payload["liquidated"],metadata=dict(
            executed_outcome_source_v1=source, engine_id="intrabar_bracket_v1",backend="rust_intrabar",
            rust_intrabar_authority=True,report_level="audit",data_signature="market",native_account_currency="USDT",
            native_execution_request_fingerprint="native-request",native_execution_terminal_fingerprint="native-terminal",fills_report=frame))
    return result,payload,kernel,tape


def metric(group, name):
    return next(row for row in group["metrics"] if row["metric_id"]=="reporting.closed_trade."+name)


def test_partial_target_stays_open_and_keeps_native_realized_and_unrealized_separate():
    result,*_ = recorded()
    produced = produce_completed_outcomes(result)
    row, = produced.ledger.records
    assert row.closed_at_ns is None and row.net_pnl == pytest.approx(19.512)
    assert row.open_unrealized_pnl == 160.
    group = completed_outcome_metrics(result)
    assert group["status"] == "available"
    assert metric(group,"closed_count")["value"] == 0 and metric(group,"win_rate")["value"] is None


def test_partial_target_then_stop_is_one_net_losing_episode_not_two_closed_trades():
    result,*_ = recorded("flat")
    row, = produce_completed_outcomes(result).ledger.records
    assert row.gross_pnl == -60. and row.net_pnl == pytest.approx(-60.776)
    group = completed_outcome_metrics(result)
    assert metric(group,"closed_count")["value"] == 1
    assert metric(group,"win_count")["value"] == 0
    assert metric(group,"win_rate")["value"] == 0.


def test_bar_labels_do_not_fabricate_exact_elapsed_holding_time():
    result,*_ = recorded("flat")
    row, = produce_completed_outcomes(result).ledger.records
    assert row.opened_at_ns is None and row.holding_bars == 1
    group = completed_outcome_metrics(result)
    assert metric(group,"mean_holding_days")["status"] == "unavailable"
    assert metric(group,"mean_holding_bars")["value"] == 1.


def test_absent_reconciliation_provenance_is_not_a_display_exception():
    from quantbt.metrics.reporting.closed_display import format_closed_outcomes_section
    result,*_ = recorded("flat")
    group = completed_outcome_metrics(result)
    group["provenance"] = None
    assert "Closed Position Episodes (Net)" in format_closed_outcomes_section(group)


def test_funding_is_allocated_to_actual_open_residual():
    result,*_ = recorded("funding")
    row, = produce_completed_outcomes(result).ledger.records
    assert row.allocated_funding_cost == 9.6 and row.net_pnl == pytest.approx(9.912)
    account = dict(produce_completed_outcomes(result).reconciliation)
    assert account["terminal_unrealized"] == 160. and abs(account["reconciliation_error"]) < 1e-10


def test_zero_equity_adjustment_is_not_a_trade_win_or_a_funding_credit():
    result,*_ = recorded("liquidation")
    produced = produce_completed_outcomes(result)
    row, = produced.ledger.records
    assert row.net_pnl == -1140. and row.allocated_funding_cost == 0.
    assert dict(produced.reconciliation)["non_trading_account_adjustment"] == 140.
    group = completed_outcome_metrics(result)
    assert metric(group,"loss_count")["value"] == 1
    assert group["provenance"]["executed_account_reconciliation"]["terminal_equity"] == 0.
    json.dumps(group, allow_nan=False)


def test_default_display_separates_trading_loss_and_non_trading_adjustment():
    from quantbt.metrics.reporting.closed_display import format_closed_outcomes_section
    result,*_ = recorded("liquidation")
    text = format_closed_outcomes_section(completed_outcome_metrics(result))
    assert "Executed Account Reconciliation" in text
    assert "-1,140.0000 USDT" in text and "140.0000 USDT" in text
    assert "Account Adjustment (Non-Trading)" in text


def test_corrupt_reconciliation_metadata_does_not_print_a_nonfinite_amount():
    from quantbt.metrics.reporting.closed_display import format_closed_outcomes_section
    result,*_ = recorded("liquidation")
    group = completed_outcome_metrics(result)
    group["provenance"]["executed_account_reconciliation"]["non_trading_account_adjustment"] = float("nan")
    text = format_closed_outcomes_section(group)
    assert "N/A [invalid account observation]" in text and "nan USDT" not in text


def test_empty_complete_journal_is_undefined_win_rate_not_missing_evidence():
    result,*_ = recorded("empty")
    group = completed_outcome_metrics(result)
    assert group["status"] == "available" and metric(group,"closed_count")["value"] == 0
    assert metric(group,"win_rate")["value"] is None


@pytest.mark.parametrize("operation", [deepcopy,lambda value:pickle.loads(pickle.dumps(value))])
def test_native_fact_buffers_remain_immutable_after_copy_pickle(operation):
    result,*_ = recorded("flat")
    result = operation(result)
    source = result.metadata["executed_outcome_source_v1"]
    for array in (source.integer_rows(),source.financial_rows()):
        with pytest.raises(ValueError): array.setflags(write=True)
    assert completed_outcome_metrics(result)["status"] == "available"


@pytest.mark.parametrize("name", ["equity","fees","funding","positions"])
def test_changed_completed_paths_are_invalid_not_new_silent_outcomes(name):
    result,*_ = recorded("flat")
    getattr(result,name).iloc[-1] += 1.
    assert completed_outcome_metrics(result)["status"] == "invalid"


@pytest.mark.parametrize("field,value", [("currency","USD"),("total_realized",1.),("fill_count",1),
    ("terminal_unrealized",1.),("total_account_adjustment",1.),("request_fingerprint","other")])
def test_source_counter_currency_or_native_amount_mismatch_is_invalid(field,value):
    result,*_ = recorded("flat")
    result.metadata["executed_outcome_source_v1"] = replace(result.metadata["executed_outcome_source_v1"],**{field:value})
    assert completed_outcome_metrics(result)["status"] == "invalid"


def test_changed_fill_detail_or_truncated_source_is_not_an_empty_complete_population():
    result,*_ = recorded("flat")
    result.metadata["fills_report"].loc[1,"fee"] += 1.
    assert completed_outcome_metrics(result)["status"] == "invalid"
    result,*_ = recorded("flat")
    source = result.metadata["executed_outcome_source_v1"]
    result.metadata["executed_outcome_source_v1"] = replace(source,integer_data=source.integer_data[:32],
        financial_data=source.financial_data[:48],retained_rows=1,dropped_rows=source.event_count-1)
    assert completed_outcome_metrics(result)["status"] == "unavailable"


def test_sliced_result_does_not_implicitly_reuse_the_full_outcome_ledger():
    result,*_ = recorded("flat")
    result.equity = result.equity.iloc[1:]
    with pytest.raises(OutcomeUnavailable,match="exact full executed scope"):
        produce_completed_outcomes(result)


@pytest.mark.parametrize("dtype", [np.int32,np.float64])
def test_native_integer_boundary_rejects_dtypes_instead_of_casting(dtype):
    result,payload,kernel,tape = recorded("flat")
    payload["executed_outcome_i64"] = payload["executed_outcome_i64"].astype(dtype)
    with pytest.raises(OutcomeInvalid,match="dtype/shape"):
        build_intrabar_outcome_source(payload=payload,result=kernel,tape=tape,account=SimpleNamespace(base_currency="USDT"))


@pytest.mark.parametrize("field,value", [(0,99),(2,99),(3,99)])
def test_native_sequence_kind_and_fill_index_are_not_inferred_or_repaired(field,value):
    result,*_ = recorded("flat")
    source = result.metadata["executed_outcome_source_v1"]
    matrix = source.integer_rows().copy();matrix[1,field] = value
    result.metadata["executed_outcome_source_v1"] = replace(source,integer_data=matrix.tobytes())
    with pytest.raises(OutcomeInvalid): produce_completed_outcomes(result)
