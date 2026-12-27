"""AG526. Check two partial targets and runner maintenance on both sides of the cash threshold."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ExecutionContract,
    IntrabarIntentTape,
    IntrabarSameBarPolicy,
    QuantBTEndpoint,
)
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.intrabar_kernel import run_intrabar_kernel
from quantbt.core.intrabar_reference import IntrabarLevelMode, run_intrabar_reference
from quantbt.core.market_tape import prepare_market_tape


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _build_engine(side: int, capital: float):
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=(
            IntrabarSameBarPolicy.OHLC_PATH
            if side == 1
            else IntrabarSameBarPolicy.OLHC_PATH
        ),
        close_on_last_bar=False,
    )
    return QuantBTEndpoint.intrabar_bracket_rust(
        execution_contract=contract,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        report_level="audit",
        initial_capital=capital,
        leverage=8.0,
        maintenance_ratio=0.125,
        fee_rate=1 / 1024,
        slippage_bps=0.0,
        qty_step=1.0,
        tick_size=1.0,
        use_funding=False,
    )


def _build_frame(side: int, tp2_hit: bool, same_bar: bool, bar5_px: float = 128.0):
    tp1 = float(128 + 4 * side)
    tp2_touch = float(128 + (8 if tp2_hit else 7) * side)
    adverse = float(128 - 64 * side)
    df = pd.DataFrame(
        128.0,
        index=pd.date_range("2026-01-01", periods=6, freq="min", tz="UTC"),
        columns=["open", "high", "low", "close"],
    )
    df["volume"] = 10.0
    col_fav = 1 if side == 1 else 2
    col_adv = 2 if side == 1 else 1
    df.iloc[2, col_fav] = tp1
    df.iloc[3, col_fav] = tp2_touch
    df.iloc[3 if same_bar else 4, col_adv] = adverse
    df.iloc[5, :] = bar5_px
    return df, tp1, tp2_touch, adverse


def _build_intent(side: int, adverse: float | None, with_stop: bool = True):
    targets = (
        MultiTpTargetV1(LevelSpecV1("distance_ticks", 4), QuantitySpecV1("fixed_lots", 1), RoundingMode.EXACT),
        MultiTpTargetV1(LevelSpecV1("distance_ticks", 8), QuantitySpecV1("fixed_lots", 1), RoundingMode.EXACT),
    )
    stop_val = [adverse - side] + [float("nan")] * 5 if with_stop and adverse is not None else None
    return IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0, 0, 0, 0],
        entry_size=[3.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        stop_value=stop_val,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        multi_tp=IntrabarMultiTpPlanV1.for_bars(targets, 6),
    )


def _measure_result(result, *, runner_lots: int, adverse: int, side: int):
    df = result.metadata["fills_report"]
    raw_rows = df.to_dict(orient="records")
    fills = [
        {
            "order_id": int(i),
            "side": int(f.side),
            "qty": int(f.qty),
            "price": float(f.price),
            "fee_num": int(F(f.fee) * 1024),
            "target_index": int(raw_rows[i]["target_index"]),
            "reason": str(raw_rows[i]["reason"]),
            "bar": int(raw_rows[i]["bar_index"]),
        }
        for i, f in enumerate(result.fills)
    ]
    exits = [
        {"idx": row["order_id"], "qty": row["qty"], "price": row["price"], "reason": row["reason"], "bar": row["bar"]}
        for row in fills
        if row["reason"] != "entry"
    ]
    raw_total_lots = int(sum(int(r["qty"]) for r in raw_rows))
    term_pos = int(result.positions.iloc[-1, 0])
    # Position right after bar 2 (must show TP1 filled with 2 lots still open!)
    pos_after_bar2 = int(result.positions.iloc[2, 0])
    # Measured runner MM at adverse price = runner_lots * adverse * maintenance_ratio (1/8)
    # derived from measured remaining position after TP stage, NOT copied from oracle.
    tp_fills = [r for r in fills if r["target_index"] >= 0]
    tp_closed_lots = sum(r["qty"] for r in tp_fills)
    measured_runner_lots = fills[0]["qty"] - tp_closed_lots
    measured_runner_mm = F(measured_runner_lots * adverse, 8)
    total_fee_num = int(sum(F(f.fee) for f in result.fills) * 1024)
    return {
        "raw_row_count": int(len(raw_rows)),
        "raw_total_lots": raw_total_lots,
        "pos_after_bar2": pos_after_bar2,
        "runner_lots": int(measured_runner_lots),
        "runner_cost_basis": float(fills[0]["price"]),
        "runner_mm_num": int(measured_runner_mm * 8),
        "terminal_pos": term_pos,
        "total_fee_num": total_fee_num,
        "terminal_equity": float(result.equity.iloc[-1]),
        "fills": fills,
        "exits": exits,
        "multi_tp_terminal_remaining": int(result.metadata["multi_tp_terminal"]["remaining_lots"]),
    }


def _oracle(side: int, tp2_hit: bool, same_bar: bool, offset: int):
    tp1 = 128 + 4 * side
    tp2 = 128 + 8 * side
    adverse = 128 - 64 * side
    entry_fee = F(3 * 128, 1024)
    fee1 = F(tp1, 1024)
    fee2 = F(tp2, 1024) if tp2_hit else F(0)
    paid_before_adv = entry_fee + fee1 + fee2
    runner_lots = 1 if tp2_hit else 2
    realized = 12 if tp2_hit else 4
    unrealized = -64 * runner_lots
    mm = F(runner_lots * adverse, 8)
    capital = (-unrealized) + mm - realized + paid_before_adv + F(offset, 2**44)
    assert F(float(capital)) == capital
    assert float(capital) != float(capital - F(1, 2**44))
    survives = (capital + realized - paid_before_adv + unrealized) > mm
    assert survives == (offset == 1)

    adv_bar = 3 if same_bar else 4
    fills = [
        {"order_id": 0, "side": side, "qty": 3, "price": 128.0, "fee_num": 384, "target_index": -1, "reason": "entry", "bar": 1},
        {"order_id": 1, "side": -side, "qty": 1, "price": float(tp1), "fee_num": tp1, "target_index": 0, "reason": "take_profit", "bar": 2},
    ]
    if tp2_hit:
        fills.append(
            {"order_id": 2, "side": -side, "qty": 1, "price": float(tp2), "fee_num": tp2, "target_index": 1, "reason": "take_profit", "bar": 3}
        )
    if not survives:
        liq_fee = runner_lots * adverse
        fills.append(
            {
                "order_id": len(fills),
                "side": -side,
                "qty": runner_lots,
                "price": float(adverse),
                "fee_num": liq_fee,
                "target_index": -1,
                "reason": "liquidation",
                "bar": adv_bar,
            }
        )
    exits = [
        {"idx": r["order_id"], "qty": r["qty"], "price": r["price"], "reason": r["reason"], "bar": r["bar"]}
        for r in fills
        if r["reason"] != "entry"
    ]
    # Equity at end: if survives, mark is close=128 -> unrealized back to 0!
    term_eq = float(capital + realized - paid_before_adv) if survives else 0.0
    total_fee_num = sum(r["fee_num"] for r in fills)
    exp = {
        "raw_row_count": len(fills),
        "raw_total_lots": sum(r["qty"] for r in fills),
        "pos_after_bar2": 2 * side,
        "runner_lots": runner_lots,
        "runner_cost_basis": 128.0,
        "runner_mm_num": int(mm * 8),
        "terminal_pos": runner_lots * side if survives else 0,
        "total_fee_num": total_fee_num,
        "terminal_equity": term_eq,
        "fills": fills,
        "exits": exits,
        "multi_tp_terminal_remaining": runner_lots if survives else 0,
    }
    return capital, adverse, survives, exp


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tp2_hit", [True, False])
@pytest.mark.parametrize("same_bar", [False, True])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_ag526_h1a_3lot_two_tp_runner_fee_mm(request, side: int, tp2_hit: bool, same_bar: bool, offset: int):
    capital, adverse, survives, exp = _oracle(side, tp2_hit, same_bar, offset)
    frame, tp1, tp2_touch, adv_f = _build_frame(side, tp2_hit, same_bar)
    intent = _build_intent(side, adv_f, with_stop=True)
    engine = _build_engine(side, float(capital))
    direct_res = engine.simulate(data=frame, symbols=["A"], intent=intent)
    prep_res = engine.prepare_intrabar(data=frame, symbols=["A"]).run(intent)

    got_d = _measure_result(direct_res, runner_lots=exp["runner_lots"], adverse=adverse, side=side)
    got_p = _measure_result(prep_res, runner_lots=exp["runner_lots"], adverse=adverse, side=side)
    assert _first_diff(got_d, exp) is None, f"direct mismatch: {_first_diff(got_d, exp)}\ngot={got_d}\nexp={exp}"
    assert _first_diff(got_p, exp) is None, f"prepared mismatch: {_first_diff(got_p, exp)}"

    # Branch evidence: TP1 really filled leaving 2 lots before bar 3!
    assert got_d["fills"][1]["target_index"] == 0 and got_d["fills"][1]["qty"] == 1
    assert got_d["pos_after_bar2"] == 2 * side

    # Single-field mutation on deep copy of real `got`
    mut1 = deepcopy(got_d)
    mut1["fills"][1]["qty"] += 1
    assert _first_diff(mut1, exp) == "root.fills[1].qty"
    mut2 = deepcopy(got_d)
    mut2["runner_mm_num"] += 1
    assert _first_diff(mut2, exp) == "root.runner_mm_num"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {
            "side": side,
            "tp2_hit": tp2_hit,
            "same_bar": same_bar,
            "offset": offset,
            "capital": str(capital),
            "tp1": tp1,
            "tp2_bar3": tp2_touch,
            "adverse": adverse,
            "survives": survives,
        },
        "got": got_d,
        "exp": exp,
        "clock": {"entry_bar": 1, "tp1_bar": 2, "tp2_bar": 3, "adverse_bar": 3 if same_bar else 4},
        "currency_unit": "quote_float_exact_f1024",
        "fills": got_d["fills"],
        "exits": got_d["exits"],
        "raw_row_count": got_d["raw_row_count"],
        "raw_total_lots": got_d["raw_total_lots"],
        "branch_evidence": {
            "tp1_filled_before_bar3": got_d["pos_after_bar2"] == 2 * side,
            "tp2_filled": tp2_hit and any(r["target_index"] == 1 for r in got_d["fills"]),
            "runner_liquidated": not survives,
            "direct_eq_prepared": got_d == got_p,
        },
    })


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tp2_hit", [True, False])
def test_ag526_h1b_future_bar5_invariance_and_mutation(request, side: int, tp2_hit: bool):
    capital, adverse, _, exp = _oracle(side, tp2_hit, False, 1)
    base_df, _, _, adv_f = _build_frame(side, tp2_hit, False, bar5_px=128.0)
    mut_df, _, _, _ = _build_frame(side, tp2_hit, False, bar5_px=128.0 + 10.0 * side)
    # Precondition: prove two inputs strictly differ AFTER cutoff bar 4!
    assert not base_df.equals(mut_df)
    assert base_df.iloc[:5].equals(mut_df.iloc[:5])
    assert float(base_df.iloc[5, 3]) != float(mut_df.iloc[5, 3])

    intent = _build_intent(side, adv_f, with_stop=True)
    engine = _build_engine(side, float(capital))
    res_base = engine.simulate(data=base_df, symbols=["A"], intent=intent)
    res_mut = engine.simulate(data=mut_df, symbols=["A"], intent=intent)

    got_base = _measure_result(res_base, runner_lots=exp["runner_lots"], adverse=adverse, side=side)
    got_mut = _measure_result(res_mut, runner_lots=exp["runner_lots"], adverse=adverse, side=side)
    pref_base = [r for r in got_base["fills"] if r["bar"] <= 4]
    pref_mut = [r for r in got_mut["fills"] if r["bar"] <= 4]
    assert _first_diff(got_base, exp) is None
    assert _first_diff(pref_base, pref_mut) is None
    if not tp2_hit:
        assert any(r["bar"] == 5 and r["target_index"] == 1 for r in got_mut["fills"])
    assert res_base.positions.iloc[:5].equals(res_mut.positions.iloc[:5])
    assert res_base.equity.iloc[:5].equals(res_mut.equity.iloc[:5])
    # Confirm future bar 5 actually changed equity on surviving runner!
    assert float(res_base.equity.iloc[5]) != float(res_mut.equity.iloc[5])

    mut_copy = deepcopy(got_base)
    mut_copy["fills"][1]["qty"] = got_base["fills"][1]["qty"] + 2
    assert _first_diff(mut_copy, exp) == "root.fills[1].qty"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"side": side, "tp2_hit": tp2_hit, "cutoff_bar": 4, "bar5_mut_close": float(mut_df.iloc[5, 3])},
        "got": got_base,
        "exp": exp,
        "clock": {"cutoff_bar": 4, "mutated_bar": 5},
        "currency_unit": "quote_float_exact_f1024",
        "fills": got_base["fills"],
        "exits": got_base["exits"],
        "raw_row_count": got_base["raw_row_count"],
        "raw_total_lots": got_base["raw_total_lots"],
        "branch_evidence": {
            "future_inputs_differ": True,
            "prefix_fills_identical": True,
            "bar5_equity_diverged": float(res_base.equity.iloc[5]) != float(res_mut.equity.iloc[5]),
        },
    })


@pytest.mark.parametrize("case", ["rust_multi_tp_base", "chronological_decimal_grid_short"])
def test_ag526_h2_regression_baselines(request, case: str):
    if case == "rust_multi_tp_base":
        frame = pd.DataFrame(
            [(100.0,) * 4, (100.0, 100.1, 100.0, 100.0)],
            columns=["open", "high", "low", "close"],
            index=pd.date_range("2024-01-01", periods=2, freq="min", tz="UTC"),
        ).assign(volume=10.0)
        target = MultiTpTargetV1(LevelSpecV1("distance_ticks", 1), QuantitySpecV1("share", 1, 2), RoundingMode.EXACT)
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[1, 0],
            entry_size=[2.0, 0.0],
            stop_value=[99.0, np.nan],
            level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            multi_tp=IntrabarMultiTpPlanV1.for_bars((target,), 2),
        )
        contract = ExecutionContract.intrabar_bracket_chronological(
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False
        )
        endpoint = QuantBTEndpoint.intrabar_bracket_rust(
            execution_contract=contract,
            level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            report_level="audit",
            initial_capital=1000.0,
            leverage=1.0,
            fee_rate=0.0,
            slippage_bps=0.0,
            qty_step=1.0,
            tick_size=0.1,
            use_funding=False,
        )
        res = endpoint.prepare_intrabar(data=frame, symbols=["SYNTH"]).run(intent)
        got = {
            "target_index": [int(x) for x in res.metadata["fills_report"]["target_index"].tolist()],
            "qtys": [int(f.qty) for f in res.fills],
            "last_price": round(float(res.fills[-1].price), 12),
            "remaining_lots": int(res.metadata["multi_tp_terminal"]["remaining_lots"]),
            "terminal_equity": round(float(res.equity.iloc[-1]), 9),
        }
        exp = {"target_index": [-1, 0], "qtys": [2, 1], "last_price": 100.1, "remaining_lots": 1, "terminal_equity": 1000.1}
        assert _first_diff(got, exp) is None
    else:
        prices = [[2205.0] * 4, [2205.0, 2206.0, 2201.0, 2205.0]]
        frame = pd.DataFrame(
            prices,
            columns=["open", "high", "low", "close"],
            index=pd.date_range("2024-01-01", periods=2, freq="1h", tz="UTC"),
        )
        kwargs = dict(
            tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
            intent=IntrabarIntentTape.from_arrays(
                entry_side=[-1, 0],
                entry_size=[1.0, 1.0],
                take_profit_value=[2201.65, 2201.65],
                level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            ),
            account=AccountConfig(initial_capital=10000.0, leverage=1.0, maintenance_ratio=0.01),
            contract=ExecutionContract.intrabar_bracket_chronological(
                same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH, close_on_last_bar=False
            ),
            tick_size=0.1,
        )
        res = run_intrabar_kernel(**kwargs, report_level="audit")
        ref = run_intrabar_reference(**kwargs)
        got = {
            "last_price": round(float(res.fills[-1].price), 9),
            "ref_last_price": round(float(ref.fills[-1].price), 9),
            "terminal_equity": round(float(res.equity.iloc[-1]), 9),
        }
        exp = {"last_price": 2201.7, "ref_last_price": 2201.7, "terminal_equity": 10003.3}
        assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"case": case},
        "got": got,
        "exp": exp,
        "clock": {"mode": "regression"},
        "currency_unit": "quote",
        "fills": [],
        "exits": [],
        "raw_row_count": len(res.fills),
        "raw_total_lots": sum(int(f.qty) for f in res.fills),
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("side", [1, -1])
def test_ag526_h3_guard_missing_mandatory_stop(request, side: int):
    capital, adverse, _, exp = _oracle(side, True, False, 1)
    frame, _, _, adv_f = _build_frame(side, True, False)
    bad_intent = _build_intent(side, None, with_stop=False)
    engine = _build_engine(side, float(capital))
    with pytest.raises(Exception) as exc:
        engine.simulate(data=frame, symbols=["A"], intent=bad_intent)
    err_cls = type(exc.value).__name__
    err_msg = str(exc.value)
    assert err_cls in ("ContractError", "ValueError"), f"unexpected {err_cls}: {err_msg}"

    # Nearest valid run (with stop outside wick) succeeds cleanly
    valid_res = engine.simulate(data=frame, symbols=["A"], intent=_build_intent(side, adv_f, with_stop=True))
    got_valid = _measure_result(valid_res, runner_lots=exp["runner_lots"], adverse=adverse, side=side)
    assert _first_diff(got_valid, exp) is None

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"side": side, "with_stop": False},
        "got": {"error_class": err_cls, "error_msg": err_msg, "nearest_valid_ok": True},
        "exp": {"rejected": True, "nearest_valid_ok": True},
        "clock": {"guard": "pre_execution"},
        "currency_unit": "n/a",
        "fills": got_valid["fills"],
        "exits": got_valid["exits"],
        "raw_row_count": got_valid["raw_row_count"],
        "raw_total_lots": got_valid["raw_total_lots"],
        "branch_evidence": {"guard_layer": "controller_or_engine", "error_class": err_cls},
    })
