"""PURE detached-fact witnesses; no account, native module, JIT, or price matcher."""
import builtins
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import hashlib
import importlib
import json
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[2] / "src/quantbt"
MARKET = hashlib.sha256(b"full market, calendar and contract multipliers").hexdigest()
POLICY = hashlib.sha256(b"chronological V4 gross-cross/netting linear quote settlement").hexdigest()
SCOPE = "a" * 64
KEY = "executed_outcome_source_v1"


@pytest.fixture
def cold(monkeypatch):
    prefix = "_q12116_event_outcomes_pure"
    for suffix in ("", ".core", ".metrics", ".metrics.reporting", ".verification"):
        module = ModuleType(prefix + suffix)
        module.__path__ = [str(ROOT.joinpath(*suffix.lstrip(".").split("."))) if suffix else str(ROOT)]
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"quantbt", "quantbt_native", "_quantbt_native", "numba", "optuna"}
        assert "backends" not in name.split("."), "PURE test must not import a financial backend"
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    modules = {name: importlib.import_module(prefix + "." + path) for name, path in dict(
        source="core.event_outcome_source", reducer="core.event_outcomes", dispatcher="core.executed_outcomes",
        orders="core.orders", schema="core.schema", episodes="core.position_episodes",
        ledger="metrics.reporting.ledger").items()}
    yield NS(**modules, Invalid=modules["dispatcher"].OutcomeInvalid,
             Unavailable=modules["dispatcher"].OutcomeUnavailable)
    for name in tuple(sys.modules):
        if name == prefix or name.startswith(prefix + "."):
            sys.modules.pop(name)


def build(cold, result, payload):
    return cold.source.build_event_outcome_source(payload=payload, result=result, currency="USD",
                                                 market_identity=MARKET, policy_identity=POLICY)


def recorded(cold, integers=(), financial=(), *, positions=None, equity=(1000., 1000., 1000.),
             fees=None, funding=None, realized=0., unrealized=None, adjustment=0., terminated=0.,
             symbols=("ETH",), closes=None, liquidated=False, admit=True, ids=None):
    """Literal owner observations; the fixture does not compute realized PnL or match prices."""
    n = len(equity)
    index = pd.date_range("2022-01-01", periods=n, freq="D", tz="UTC")
    positions = np.zeros((n, len(symbols))) if positions is None else np.array(positions, dtype=float)
    fees = np.zeros(n) if fees is None else np.array(fees, dtype=float)
    funding = np.zeros(n) if funding is None else np.array(funding, dtype=float)
    fills = []
    for integer, amount in zip(integers, financial):
        _, bar, kind, symbol, fill_index = integer
        if kind == 0:
            qty, price, fee = amount[2], amount[3], amount[5]
            fills.append(cold.orders.Fill(timestamp=index[bar], symbol=symbols[symbol],
                side=cold.schema.OrderSide.BUY if qty > 0 else cold.schema.OrderSide.SELL,
                qty=abs(qty), price=price, fee=fee, order_id=ids[fill_index] if ids else None,
                metadata={"source": "native_event"}))
    result = NS(equity=pd.Series(equity, index=index), positions=pd.DataFrame(positions, index=index,
        columns=["Position_" + s for s in symbols]), fees=pd.Series(fees, index=index),
        funding=pd.Series(funding, index=index), closes=pd.DataFrame(
            np.full((n, len(symbols)), 100.) if closes is None else closes,
            index=index, columns=["Close_" + s for s in symbols]), symbols=list(symbols),
        initial_capital=1000., fills=tuple(fills), liquidated=liquidated,
        metadata=dict(backend="native_event", execution_contract_id="event_lifecycle_v4_chronological",
            report_level="audit", audit_sink="memory", native_event_backend_resolved="rust",
            native_account_currency="USD", native_event_outcome_market_identity=MARKET,
            native_event_outcome_policy_identity=POLICY, native_event_outcome_scope_identity=SCOPE))
    payload = dict(header=dict(schema="quantbt.native_event.executed_outcomes.v1", capture_limit=16384,
        bar_count=n, processed_bar=n-1, complete=True, initial_equity=1000., terminal_equity=equity[-1],
        terminal_positions=positions[-1].tolist(), terminal_unrealized=list(unrealized or [0.] * len(symbols)),
        total_realized=realized, total_fee=float(fees.sum()), total_funding=float(funding.sum()),
        total_account_adjustment=adjustment, total_terminated_unrealized=terminated, fill_count=len(fills),
        event_count=len(integers), retained_rows=len(integers), dropped_rows=0,
        invalid=False, non_fill_liquidation=liquidated, native_scope_identity=SCOPE,
        native_calendar_identity=cold.source.native_calendar_identity(tuple(map(int, index.asi8)))),
        integers=np.array(integers, dtype=np.int64).reshape(-1, 5),
        financial=np.array(financial, dtype=np.float64).reshape(-1, 8))
    if admit:
        source = build(cold, result, payload)
    else:
        header = dict(payload["header"], terminal_positions=tuple(payload["header"]["terminal_positions"]),
                      terminal_unrealized=tuple(payload["header"]["terminal_unrealized"]))
        paths, close_hash = cold.source.event_path_identities(result, symbols)
        source = cold.source.EventOutcomeSourceV1(**header, currency="USD", symbols=symbols,
            calendar_ns=tuple(map(int, index.asi8)), opening_ns=int(index[0].value), closing_ns=int(index[-1].value),
            integer_data=payload["integers"].tobytes(), financial_data=payload["financial"].tobytes(),
            paths_identity=paths, closes_identity=close_hash, fills_identity=cold.source.event_fills_identity(result),
            market_identity=MARKET, policy_identity=POLICY)
    result.metadata[KEY] = source
    return result, payload


def round_trip(cold):
    return recorded(cold, [[0, 0, 0, 0, 0], [1, 2, 0, 0, 1]],
        [[0., 2., 2., 100., 0., .2, 0., 0.], [2., 0., -2., 110., 20., .22, 0., 0.]],
        positions=[[2.], [2.], [0.]], equity=(999.8, 1019.8, 1019.58), fees=(.2, 0., .22),
        closes=[[100.], [110.], [110.]], realized=20., ids=[2**90+7, "exit"])


@pytest.mark.parametrize('contract',['event_lifecycle_v4_chronological','event_lifecycle_v5_close_chronological'])
def test_v2_native_rule_binding_keeps_old_sources_and_rejects_rule_tampering(cold,contract):
    result,payload=round_trip(cold)
    old=result.metadata[KEY]
    generated=importlib.import_module(cold.source.__package__+'.generated_owned_execution_contracts')
    binding=dict(source_binding_version=2,execution_contract_id=contract,
        owned_execution_fingerprint=generated.OWNED_EXECUTION_FINGERPRINT,quantity_steps=(.001,))
    result.metadata.update(execution_contract_id=contract,native_event_outcome_binding_v2=dict(binding))
    payload['header'].update(binding)
    source=build(cold,result,payload)
    assert type(source) is cold.source.EventOutcomeSourceV2
    assert source.result_identity!=old.result_identity
    result.metadata[KEY]=source
    cold.dispatcher.produce_completed_outcomes(result)
    assert pickle.loads(pickle.dumps(source))==source
    result.metadata[KEY]=old
    with pytest.raises(cold.Invalid,match='downgraded'):cold.dispatcher.produce_completed_outcomes(result)
    result.metadata[KEY]=replace(source,quantity_steps=(.01,))
    with pytest.raises(cold.Invalid,match='binding differs'):cold.dispatcher.produce_completed_outcomes(result)


def test_v1_authority_does_not_accept_a_new_clock_without_rule_binding(cold):
    result,_=round_trip(cold)
    result.metadata['execution_contract_id']='event_lifecycle_v5_close_chronological'
    with pytest.raises(cold.Unavailable):cold.dispatcher.produce_completed_outcomes(result)


def liquidation(cold):
    result, payload = recorded(cold, [[0, 0, 0, 0, 0], [1, 1, 0, 0, 1], [2, 2, 0, 0, 2],
                           [3, 3, 2, 0, -1], [4, 3, 3, -1, -1]],
        [[0., 1., 1., 100., 0., 1., 0., 0.], [1., 0., -1., 110., 10., 1., 0., 0.],
         [0., 19., 19., 100., 0., 0., 0., 0.], [19., 0., 0., 40., 0., 0., 0., 0.],
         [0., 0., 0., 0., 0., 0., 0., 132.]], positions=[[1.], [0.], [19.], [0.]],
        equity=(999., 1008., 1008., 0.), fees=(1., 1., 0., 0.), realized=10.,
        terminated=-1140., adjustment=132., liquidated=True, admit=False)
    result.metadata["chronological_liquidation_v1"] = dict(pre_liquidation_equity=-132.,
        positions=(19.,), prices=(40.,), phase="PATH", segment=2, segment_fraction=1.,
        opening_timestamp_ns=int(result.equity.index[2].value),
        close_timestamp_ns=int(result.equity.index[3].value))
    return result, payload


def produce(cold, result):
    return cold.dispatcher.produce_completed_outcomes(result)


def metric(cold, produced, name):
    return cold.ledger.reduce_ledger(produced.ledger, produced.contract).metric("closed_trade." + name).value


@pytest.mark.parametrize("side,exit_price,gross", [(1, 110., 20.), (1, 90., -20.),
                                                  (-1, 90., 20.), (-1, 110., -20.), (1, 100., 0.)])
def test_literal_long_short_wins_losses_and_breakeven(cold, side, exit_price, gross):
    result, _ = recorded(cold, [[0, 0, 0, 0, 0], [1, 1, 0, 0, 1]],
        [[0., side*2., side*2., 100., 0., 0., 0., 0.],
         [side*2., 0., -side*2., exit_price, gross, 0., 0., 0.]],
        positions=[[side*2.], [0.]], equity=(1000., 1000.+gross), realized=gross)
    produced = produce(cold, result)
    row, = produced.ledger.records
    assert row.net_pnl == gross and row.side == ("long" if side == 1 else "short")
    assert metric(cold, produced, "closed_count") == 1
    assert metric(cold, produced, "win_rate") == float(gross > 0)
    assert metric(cold, produced, "breakeven_count") == int(gross == 0)
    assert row.opened_at_ns is None and row.holding_bars == 1
    assert metric(cold, produced, "mean_holding_days") is None


def test_contract_multiplier_is_already_in_native_realized_not_recomputed(cold):
    result, _ = recorded(cold, [[0, 0, 0, 0, 0], [1, 1, 0, 0, 1]],
        [[0., 2., 2., 100., 0., .2, 0., 0.], [2., 0., -2., 110., 200., .22, 0., 0.]],
        positions=[[2.], [0.]], equity=(999.8, 1199.58), fees=(.2, .22), realized=200.)
    row, = produce(cold, result).ledger.records
    assert row.gross_pnl == 200. and row.net_pnl == pytest.approx(199.58)


def test_no_trade_payload_cannot_be_rebound_to_another_complete_calendar(cold):
    result, payload = recorded(cold)
    changed = deepcopy(result)
    for name in ("equity", "positions", "fees", "funding", "closes"):
        getattr(changed, name).index += pd.Timedelta(days=10)
    with pytest.raises(cold.Invalid, match="native producer calendar"):
        build(cold, changed, payload)


def test_native_calendar_hash_matches_fixed_cross_language_golden(cold):
    assert cold.source.native_calendar_identity((10, 20)) == "974d2513539f310d81c84e13fab30312"


def test_other_native_owner_payload_cannot_acquire_current_producer_binding(cold):
    result, payload = recorded(cold)
    payload["header"]["native_scope_identity"] = "b" * 64
    with pytest.raises(cold.Invalid, match="native producer scope"):
        build(cold, result, payload)


@pytest.mark.parametrize("close", [False, True])
def test_scale_in_partial_exit_and_open_residual_are_one_episode(cold, close):
    integers = [[0, 0, 0, 0, 0], [1, 1, 0, 0, 1], [2, 2, 0, 0, 2], [3, 3, 0, 0, 3]]
    amounts = [[0., 1., 1., 100., 0., .1, 0., 0.], [1., 2., 1., 120., 0., .12, 0., 0.],
               [2., 1.5, -.5, 130., 10., .065, 0., 0.], [1.5, 0., -1.5, 90., -30., .135, 0., 0.]]
    n = 4 if close else 3
    result, _ = recorded(cold, integers[:n], amounts[:n], positions=[[1.], [2.], [1.5], [0.]][:n],
        equity=(999.9, 1019.78, 1039.715, 979.58)[:n], fees=(.1, .12, .065, .135)[:n],
        realized=-20. if close else 10., unrealized=[0. if close else 30.])
    produced = produce(cold, result)
    row, = produced.ledger.records
    assert row.net_pnl == pytest.approx(-20.42 if close else 9.715)
    assert row.open_unrealized_pnl == (None if close else 30.)
    assert metric(cold, produced, "closed_count") == int(close)
    assert metric(cold, produced, "win_count") == 0


def test_one_actual_reversal_fill_splits_fee_by_closed_and_opened_quantities(cold):
    result, _ = recorded(cold, [[0, 0, 0, 0, 0], [1, 1, 0, 0, 1], [2, 2, 0, 0, 2]],
        [[0., 2., 2., 100., 0., .2, 0., 0.], [2., -1., -3., 110., 20., .33, 0., 0.],
         [-1., 0., 1., 100., 10., .1, 0., 0.]], positions=[[2.], [-1.], [0.]],
        equity=(999.8, 1019.47, 1029.37), fees=(.2, .33, .1), realized=30.)
    rows = produce(cold, result).ledger.records
    assert [r.side for r in rows] == ["long", "short"]
    assert [r.allocated_fee for r in rows] == pytest.approx([.42, .21])
    assert [r.net_pnl for r in rows] == pytest.approx([19.58, 9.79])
    assert rows[0].close_reason == "reversal" and len(result.fills) == 3


@pytest.mark.parametrize("cost", [2., -2.])
def test_signed_funding_is_allocated_once_to_entitled_inventory(cold, cost):
    result, _ = recorded(cold, [[0, 0, 0, 0, 0], [1, 1, 1, 0, -1], [2, 2, 0, 0, 1]],
        [[0., 1., 1., 100., 0., 0., 0., 0.], [1., 1., 0., 100., 0., 0., cost, 0.],
         [1., 0., -1., 110., 10., 0., 0., 0.]], positions=[[1.], [1.], [0.]],
        equity=(1000., 1000.-cost, 1010.-cost), funding=(0., cost, 0.), realized=10.)
    row, = produce(cold, result).ledger.records
    assert row.allocated_funding_cost == cost and row.net_pnl == 10.-cost


def test_multisymbol_terminal_vectors_keep_each_open_residual_and_signed_funding(cold):
    result, _ = recorded(cold, [[0, 0, 0, 0, 0], [1, 0, 0, 1, 1], [2, 1, 1, 0, -1],
                               [3, 1, 1, 1, -1], [4, 1, 0, 0, 2]],
        [[0., 2., 2., 100., 0., .2, 0., 0.], [0., -3., -3., 200., 0., .6, 0., 0.],
         [2., 2., 0., 110., 0., 0., 1., 0.], [-3., -3., 0., 190., 0., 0., -2., 0.],
         [2., 1., -1., 110., 100., .11, 0., 0.]], symbols=("ETH", "SOL"),
        positions=[[2., -3.], [1., -3.], [1., -3.]], equity=(999.2, 1260.09, 1250.09),
        fees=(.8, .11, 0.), funding=(0., -1., 0.), realized=100., unrealized=[120., 30.],
        closes=[[100., 200.], [110., 190.], [112., 195.]])
    produced = produce(cold, result)
    rows = {row.symbol: row for row in produced.ledger.records}
    assert rows["ETH"].net_pnl == pytest.approx(98.69)
    assert rows["SOL"].net_pnl == pytest.approx(1.4)
    assert [rows[s].open_unrealized_pnl for s in result.symbols] == [120., 30.]
    assert metric(cold, produced, "closed_count") == 0
    assert dict(produced.reconciliation)["reconciliation_error"] == pytest.approx(0., abs=1e-10)


def test_empty_complete_facts_are_available_no_trade_not_missing_evidence(cold):
    result, _ = recorded(cold)
    produced = produce(cold, result)
    assert produced.ledger.records == () and metric(cold, produced, "closed_count") == 0
    assert metric(cold, produced, "win_rate") is None
    with pytest.raises(cold.Unavailable):
        build(cold, result, None)


@pytest.mark.parametrize("operation", [deepcopy, lambda x: pickle.loads(pickle.dumps(x))])
def test_source_is_detached_frozen_and_copy_pickle_arrays_cannot_be_made_writeable(cold, operation):
    result, payload = round_trip(cold)
    source = operation(result.metadata[KEY])
    result.metadata[KEY] = source
    payload["integers"][0, 0] = 99
    payload["financial"][0, 0] = 99.
    payload["header"]["terminal_positions"][0] = 99.
    for array in (source.integer_rows(), source.financial_rows()):
        with pytest.raises(ValueError):
            array.setflags(write=True)
    with pytest.raises(FrozenInstanceError):
        source.currency = "other"
    metadata = source.to_metadata()
    metadata["terminal_positions"][0] = 99.
    assert source.terminal_positions == (0.,) and isinstance(source.integer_data, bytes)
    assert metadata["integer_data_sha256"] == hashlib.sha256(source.integer_data).hexdigest()
    json.dumps(source.to_metadata(), allow_nan=False)
    assert produce(cold, result).ledger.records[0].net_pnl == pytest.approx(19.58)


@pytest.mark.parametrize("field", ["order_id", "trade_id", "campaign_id"])
@pytest.mark.parametrize("replacement", [str(2**90+7), 2**90+8, None])
def test_large_id_exact_type_and_integer_identity_are_not_repr_or_float(cold, field, replacement):
    result, payload = round_trip(cold)
    fill = result.fills[0]
    if field == "campaign_id":
        fill.metadata[field] = 2**90+7
    else:
        fill = replace(fill, **{field: 2**90+7})
        result.fills = (fill, *result.fills[1:])
    result.metadata[KEY] = build(cold, result, payload)
    if field == "campaign_id":
        fill.metadata[field] = replacement
    else:
        result.fills = (replace(fill, **{field: replacement}), *result.fills[1:])
    with pytest.raises(cold.Invalid, match="fill identity"):
        produce(cold, result)


@pytest.mark.parametrize("value", [True, 1.0, object()])
def test_unsupported_public_ids_are_unavailable_never_stringified(cold, value):
    result, payload = round_trip(cold)
    result.fills = (replace(result.fills[0], order_id=value), *result.fills[1:])
    with pytest.raises(cold.Unavailable, match="exactly None/str/int"):
        build(cold, result, payload)


@pytest.mark.parametrize("path", ["equity", "positions", "fees", "funding", "closes"])
def test_every_current_financial_path_including_closes_is_bound(cold, path):
    result, _ = round_trip(cold)
    getattr(result, path).iloc[1] += .01
    with pytest.raises(cold.Invalid, match="paths or closes"):
        produce(cold, result)


@pytest.mark.parametrize("field,value", [("qty", 3.), ("price", 101.), ("fee", .3)])
def test_current_public_fill_financial_identity_is_bound(cold, field, value):
    result, _ = round_trip(cold)
    result.fills = (replace(result.fills[0], **{field: value}), *result.fills[1:])
    with pytest.raises(cold.Invalid, match="fill identity"):
        produce(cold, result)


def test_replaced_fact_bytes_change_source_hash_and_still_require_reconciliation(cold):
    result, _ = round_trip(cold)
    source = result.metadata[KEY]
    amounts = source.financial_rows().copy()
    amounts[0, 5] += .01
    changed = replace(source, financial_data=amounts.tobytes())
    assert changed.result_identity != source.result_identity
    assert changed.to_metadata()["financial_data_sha256"] != source.to_metadata()["financial_data_sha256"]
    result.metadata[KEY] = changed
    with pytest.raises(cold.Invalid, match="actual fill fee"):
        produce(cold, result)


def test_per_bar_positions_reconcile_at_builder_not_just_against_a_saved_hash(cold):
    result, payload = round_trip(cold)
    result.positions.iloc[1, 0] = 1.
    with pytest.raises(cold.Invalid, match="per-bar inventory"):
        build(cold, result, payload)


def test_full_interior_calendar_identity_and_partial_scope_have_distinct_statuses(cold):
    result, _ = round_trip(cold)
    for name in ("equity", "positions", "fees", "funding", "closes"):
        frame = getattr(result, name)
        frame.index = pd.DatetimeIndex([frame.index[0], frame.index[1]+pd.Timedelta(hours=1), frame.index[2]])
    with pytest.raises(cold.Invalid, match="full calendar"):
        produce(cold, result)
    result, _ = round_trip(cold)
    result.equity = result.equity.iloc[1:]
    with pytest.raises(cold.Unavailable, match="exact full executed scope"):
        produce(cold, result)


@pytest.mark.parametrize("name", ["market", "policy"])
def test_explicit_market_policy_sha_binding_not_timestamp_only_signature(cold, name):
    result, payload = round_trip(cold)
    result.metadata["native_event_outcome_"+name+"_identity"] = "0" * 64
    with pytest.raises(cold.Invalid, match=name+" identity"):
        produce(cold, result)
    with pytest.raises(cold.Invalid, match=name+" identity"):
        build(cold, result, payload)


@pytest.mark.parametrize("key,value", [("backend", "python"), ("execution_contract_id", "event_lifecycle_v3_next_open"),
    ("report_level", "compact"), ("audit_sink", "none"), ("native_event_backend_resolved", "python"),
    ("native_event_backend_resolved", None), ("audit_detail_truncated", True)])
def test_missing_unsupported_or_truncated_public_authority_is_unavailable(cold, key, value):
    result, payload = round_trip(cold)
    result.metadata[key] = value
    with pytest.raises(cold.Unavailable):
        produce(cold, result)
    with pytest.raises(cold.Unavailable):
        build(cold, result, payload)


@pytest.mark.parametrize("field,dtype", [("integers", np.int32), ("integers", np.float64),
                                        ("integers", ">i8"), ("financial", np.float32), ("financial", np.int64)])
def test_native_dtypes_are_exact_without_implicit_casting(cold, field, dtype):
    result, payload = round_trip(cold)
    payload[field] = payload[field].astype(dtype)
    with pytest.raises(cold.Invalid, match="dtype/shape"):
        build(cold, result, payload)


@pytest.mark.parametrize("change", ["extra_payload", "extra_header", "missing_header", "list", "wrong_shape", "nonfinite"])
def test_frozen_payload_header_and_fact_shapes_reject_corruption(cold, change):
    result, payload = round_trip(cold)
    if change == "extra_payload": payload["other"] = 1
    if change == "extra_header": payload["header"]["other"] = 1
    if change == "missing_header": del payload["header"]["complete"]
    if change == "list": payload["integers"] = payload["integers"].tolist()
    if change == "wrong_shape": payload["financial"] = payload["financial"].ravel()
    if change == "nonfinite": payload["financial"][0, 4] = np.nan
    with pytest.raises(cold.Invalid):
        build(cold, result, payload)


@pytest.mark.parametrize("column,value", [(0, 99), (1, -1), (2, 99), (3, 1), (4, 7)])
def test_row_sequence_calendar_kind_symbol_fill_population_not_repaired(cold, column, value):
    result, payload = round_trip(cold)
    payload["integers"][0, column] = value
    with pytest.raises(cold.Invalid):
        build(cold, result, payload)


@pytest.mark.parametrize("column,value", [(0, 1.), (1, 3.), (2, 1.), (3, 101.), (4, 1.), (5, .3), (6, 1.), (7, 1.)])
def test_each_fill_financial_fact_reconciles_before_admission(cold, column, value):
    result, payload = round_trip(cold)
    payload["financial"][0, column] = value
    with pytest.raises(cold.Invalid):
        build(cold, result, payload)


@pytest.mark.parametrize("field,value", [("invalid", True), ("total_realized", 21.), ("total_fee", .5),
    ("total_funding", 1.), ("total_account_adjustment", 1.), ("total_terminated_unrealized", 1.),
    ("terminal_equity", 1020.), ("terminal_positions", [1.]), ("terminal_unrealized", [1.]),
    ("initial_equity", 1001.), ("fill_count", 1), ("capture_limit", True), ("total_fee", float("inf"))])
def test_invalid_native_header_arithmetic_and_provenance_are_not_unavailable(cold, field, value):
    result, payload = round_trip(cold)
    payload["header"][field] = value
    with pytest.raises(cold.Invalid):
        build(cold, result, payload)


@pytest.mark.parametrize("mode", ["truncated", "incomplete", "unprocessed"])
def test_incomplete_truncated_is_unavailable_not_empty_success(cold, mode):
    result, payload = round_trip(cold)
    if mode == "truncated":
        payload["integers"] = payload["integers"][:1]
        payload["financial"] = payload["financial"][:1]
        payload["header"].update(retained_rows=1, dropped_rows=1)
    if mode == "incomplete": payload["header"]["complete"] = False
    if mode == "unprocessed": payload["header"]["processed_bar"] = 1
    with pytest.raises(cold.Unavailable, match="incomplete or truncated"):
        build(cold, result, payload)


def test_non_fill_liquidation_never_returns_only_the_preceding_winning_episode(cold):
    result, payload = liquidation(cold)
    assert len(result.fills) == 3 and result.metadata[KEY].total_realized == 10.
    for call in (lambda: build(cold, result, payload), lambda: produce(cold, result)):
        with pytest.raises(cold.Unavailable, match="reconciled; whole closed-trade report unavailable"):
            call()


def test_unavailable_trade_report_keeps_detached_native_authority_for_custody(cold):
    result, payload = liquidation(cold)
    with pytest.raises(cold.Unavailable) as caught:
        build(cold,result,payload)
    source = caught.value.executed_outcome_source
    assert type(source) is cold.source.EventOutcomeSourceV1
    assert source.non_fill_liquidation and source.total_terminated_unrealized == -1140.
    assert source.integer_rows().tolist() == payload["integers"].tolist()


def test_complete_early_liquidation_reconciles_full_padded_horizon_before_unavailable(cold):
    result, payload = liquidation(cold)
    for name in ("equity", "positions", "fees", "funding", "closes"):
        values = getattr(result, name)
        tail = values.iloc[-1:].copy()
        tail.index = tail.index + pd.Timedelta(days=1)
        setattr(result, name, pd.concat([values, tail]))
    payload["header"]["bar_count"] = 5
    payload["header"]["native_calendar_identity"] = cold.source.native_calendar_identity(
        tuple(map(int, result.equity.index.asi8)))
    with pytest.raises(cold.Unavailable, match="reconciled; whole closed-trade"):
        build(cold, result, payload)
    result.fees.iloc[-1] = 1.
    with pytest.raises(cold.Invalid, match="fee path"):
        build(cold, result, payload)


@pytest.mark.parametrize("change", ["terminated", "adjustment", "termination_quantity", "termination_before",
                                    "fee_path", "position_path", "terminal_equity"])
def test_liquidation_reconciles_all_economics_before_unavailability(cold, change):
    result, payload = liquidation(cold)
    if change == "terminated": payload["header"]["total_terminated_unrealized"] += 1.
    if change == "adjustment": payload["financial"][-1, 7] += 1.
    if change == "termination_quantity": payload["financial"][-2, 2] = -19.
    if change == "termination_before": payload["financial"][-2, 0] = 18.
    if change == "fee_path": result.fees.iloc[2] = 1.
    if change == "position_path": result.positions.iloc[-1, 0] = 1.
    if change == "terminal_equity": result.equity.iloc[-1] = 1.
    with pytest.raises(cold.Invalid):
        build(cold, result, payload)


def test_missing_source_uses_exact_backend_reason_and_does_not_mask_invalid_typed_source(cold):
    result, _ = round_trip(cold)
    reason = "actual native journal unavailable: full-scope capture limit exceeded"
    result.metadata["executed_outcome_unavailable_reason"] = reason
    result.metadata[KEY] = replace(result.metadata[KEY], invalid=True)
    with pytest.raises(cold.Invalid): produce(cold, result)
    del result.metadata[KEY]
    with pytest.raises(cold.Unavailable) as error: produce(cold, result)
    assert str(error.value) == reason


def test_grouped_trace_is_never_consulted(cold):
    class Forbidden:
        def __getattribute__(self, name):
            raise AssertionError("canonical trace must not supply event outcome authority")
    result, payload = round_trip(cold)
    result.metadata["canonical_trace_v2"] = Forbidden()
    result.canonical_trace = Forbidden()
    result.metadata[KEY] = build(cold, result, payload)
    assert metric(cold, produce(cold, result), "win_count") == 1


def test_finish_mapping_is_additive_and_legacy_aggregate_behavior_unchanged(cold):
    result, _ = recorded(cold, symbols=("ETH", "SOL"))
    episodes = cold.episodes.PositionEpisodesV1(result.metadata[KEY])
    for symbol in (0, 1):
        episodes.fill(symbol=symbol, before=0., after=1., quantity=1., realized=0., fee=0.,
                      sequence=symbol, bar=0, timestamp=1, reason="fill")
    assert [r.open_unrealized_pnl for r in episodes.finish(final_sequence=2, terminal_unrealized=30.)] == [None, None]
    rows = episodes.finish(final_sequence=2, terminal_unrealized={"ETH": 10., "SOL": 20.})
    assert [r.open_unrealized_pnl for r in rows] == [10., 20.]
    with pytest.raises(cold.Invalid, match="per-symbol"):
        episodes.finish(final_sequence=2, terminal_unrealized={"ETH": 10.})


def stream_authority_fixture():
    root, first, current = ("1" * 64, "2" * 64, "3" * 64)
    rows = (
        dict(generation=1, previous_range=(0, 1), market_range=(0, 2), source_bars_added=1,
             admitted_bars_added=1, committed_through=0, input_identity=first),
        dict(generation=2, previous_range=(0, 2), market_range=(0, 3), source_bars_added=1,
             admitted_bars_added=1, committed_through=1, input_identity=current),
    )
    work = dict(committed_bars=3, scored_bars=2, original_nonzero_fills=2,
                committed_batch_submitted_commands=2)
    status = dict(root_identity=root, input_identity=current, generation=2, market_range=(0, 3),
                  source_bars=3, source_symbols=1, committed_through=2, finalized=True,
                  cumulative_work=work, physical_suffix_work=dict(work), inherited_work=None,
                  last_admission=dict(rows[-1]))
    return dict(schema="quantbt.native_event.bar_controller.v1", native=status, admissions=rows,
                native_authority="FullSession", source_window="full_prepared_source_start_zero",
                input_finalized=True, durable_callback_restore=False)


@pytest.mark.parametrize("change", ["root", "first-admission", "work", "remove", "unsealed"])
def test_native_stream_outcome_joins_its_finalized_admission_authority(cold, change):
    result, payload = round_trip(cold)
    provider = importlib.import_module(cold.source.__package__ + '.generated_owned_execution_contracts')
    binding = dict(source_binding_version=2, execution_contract_id="event_lifecycle_v4_chronological",
                   owned_execution_fingerprint=provider.OWNED_EXECUTION_FINGERPRINT, quantity_steps=(1.,))
    stream = stream_authority_fixture()
    result.metadata.update(native_event_outcome_binding_v2=binding, native_bar_input_stream_v1=stream)
    payload["header"].update(binding)
    source = build(cold, result, payload)
    assert type(source) is cold.source.EventOutcomeSourceV3
    assert cold.reducer.produce_event_outcomes(result, source).ledger.records[0].net_pnl == pytest.approx(19.58)

    if change == "root":
        stream["native"]["root_identity"] = "4" * 64
    elif change == "first-admission":
        stream["admissions"][0]["input_identity"] = "4" * 64
    elif change == "work":
        stream["native"]["cumulative_work"]["original_nonzero_fills"] += 1
        stream["native"]["physical_suffix_work"]["original_nonzero_fills"] += 1
    elif change == "remove":
        del result.metadata["native_bar_input_stream_v1"]
    else:
        stream["input_finalized"] = False
    with pytest.raises(cold.Unavailable if change == "unsealed" else cold.Invalid):
        cold.reducer.produce_event_outcomes(result, source)


@pytest.mark.parametrize("field,other", [
    ("window_start_bar", 6), ("window_end_bar", 11),
    ("prepared_market_total_bars", 11), ("window_account_policy", "carried"),
])
def test_native_stream_outcomes_bind_absolute_window_to_local_work(cold, field, other):
    result, payload = round_trip(cold)
    provider = importlib.import_module(cold.source.__package__ + '.generated_owned_execution_contracts')
    binding = dict(source_binding_version=2, execution_contract_id="event_lifecycle_v4_chronological",
                   owned_execution_fingerprint=provider.OWNED_EXECUTION_FINGERPRINT, quantity_steps=(1.,))
    stream = stream_authority_fixture()
    stream["source_window"] = "prepared_source_window_fresh_flat"
    for receipt in stream["admissions"]:
        for name in ("previous_range", "market_range"):
            receipt[name] = tuple(bar + 7 for bar in receipt[name])
    stream["native"].update(market_range=(7, 10), source_bars=10,
                            last_admission=dict(stream["admissions"][-1]))
    result.metadata.update(native_event_outcome_binding_v2=binding, native_bar_input_stream_v1=stream,
                           window_start_bar=7, window_end_bar=10, prepared_market_total_bars=10,
                           window_account_policy="fresh_reset_flat")
    payload["header"].update(binding)
    source = build(cold, result, payload)
    assert cold.reducer.produce_event_outcomes(result, source).ledger.records[0].net_pnl == pytest.approx(19.58)

    result.metadata[field] = other
    with pytest.raises(cold.Invalid):
        cold.reducer.produce_event_outcomes(result, source)
