"""AG536. Distinguish projected decimal targets, residual lots and exact fees."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ExecutionContract,
    IntrabarIntentTape,
    IntrabarSameBarPolicy,
    QuantBTEndpoint,
)
from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1, resolve_level_v1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.intrabar_reference import IntrabarLevelMode

SEED = 20261536
SYMBOL = "SYNTH"
TICK = Fraction(1, 10)
FEE_RATE = Fraction(1, 1024)
INIT_CAP = Fraction(10000, 1)
ENTRY_TICKS = 1000
ENTRY_LOTS = 3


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
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG536",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _tp_specs(side: int, tp2_mode: str):
    tp1_round = RoundingMode.FLOOR if side == 1 else RoundingMode.CEILING
    if tp2_mode == "colliding_same_tick":
        tp2_round = RoundingMode.FLOOR if side == 1 else RoundingMode.CEILING
    else:
        tp2_round = RoundingMode.CEILING if side == 1 else RoundingMode.FLOOR
    tp1 = MultiTpTargetV1(
        LevelSpecV1("fraction", 1, 1000),
        QuantitySpecV1("fixed_lots", 1),
        tp1_round,
    )
    tp2 = MultiTpTargetV1(
        LevelSpecV1("fraction", 14, 10000),
        QuantitySpecV1("fixed_lots", 1),
        tp2_round,
    )
    src1 = Fraction(ENTRY_TICKS, 10) * (1 + side * Fraction(1, 1000))
    src2 = Fraction(ENTRY_TICKS, 10) * (1 + side * Fraction(14, 10000))
    t1 = resolve_level_v1(
        tp1.level, anchor_numerator=ENTRY_TICKS, anchor_denominator=1,
        entry_side=side, is_profit=True, rounding=tp1.rounding,
    )
    t2 = resolve_level_v1(
        tp2.level, anchor_numerator=ENTRY_TICKS, anchor_denominator=1,
        entry_side=side, is_profit=True, rounding=tp2.rounding,
    )
    return (tp1, tp2), (src1, src2), (t1, t2)


def _oracle(side: int, tp2_mode: str, wick_reach: str, close_bar2_ticks: int = ENTRY_TICKS):
    _, (src1, src2), (t1, t2) = _tp_specs(side, tp2_mode)
    if tp2_mode == "colliding_same_tick":
        assert t1 == t2 == ENTRY_TICKS + side
    else:
        assert t1 == ENTRY_TICKS + side
        assert t2 == ENTRY_TICKS + 2 * side
    wick_ticks = ENTRY_TICKS + side if wick_reach == "tp1_only" else ENTRY_TICKS + 2 * side
    targets = [(0, t1, 1), (1, t2, 1)]
    hits = []
    for idx, t_px, qty in targets:
        reached = (wick_ticks >= t_px) if side == 1 else (wick_ticks <= t_px)
        if reached:
            hits.append((idx, t_px, qty))
    entry_px = Fraction(ENTRY_TICKS, 10)
    entry_fee = entry_px * ENTRY_LOTS * FEE_RATE
    tp_fees = sum(Fraction(px, 10) * qty * FEE_RATE for _, px, qty in hits)
    realized = sum(Fraction(side * (px - ENTRY_TICKS), 10) * qty for _, px, qty in hits)
    rem_lots = ENTRY_LOTS - sum(qty for _, _, qty in hits)
    unrealized = Fraction(side * (close_bar2_ticks - ENTRY_TICKS), 10) * rem_lots
    total_fee = entry_fee + tp_fees
    equity = INIT_CAP + realized + unrealized - total_fee
    fills = [
        {"bar_index": 1, "target_index": -1, "signed_lots": side * ENTRY_LOTS, "price_ticks": ENTRY_TICKS}
    ]
    for idx, px, qty in hits:
        fills.append({"bar_index": 1, "target_index": idx, "signed_lots": -side * qty, "price_ticks": px})
    exits = [dict(r) for r in fills if r["target_index"] >= 0]
    exp = {
        "raw_row_count": len(fills),
        "raw_total_abs_lots": sum(abs(r["signed_lots"]) for r in fills),
        "tp_ticks": [t1, t2],
        "source_tp_exact": [str(src1), str(src2)],
        "remaining_lots": int(side * rem_lots),
        "total_fee_num": int(total_fee.numerator),
        "total_fee_den": int(total_fee.denominator),
        "equity_1e9": int(round(float(equity) * 1e9)),
        "fills": fills,
        "exits": exits,
    }
    return exp, float(total_fee), float(equity)


def _run_multi_tp(side: int, tp2_mode: str, wick_reach: str, route: str, bar2_close: float = 100.0):
    targets, _, _ = _tp_specs(side, tp2_mode)
    wick_px = float((ENTRY_TICKS + (1 if wick_reach == "tp1_only" else 2) * side) / 10)
    bar1 = (100.0, wick_px, 100.0, 100.0) if side == 1 else (100.0, 100.0, wick_px, 100.0)
    bar2 = (100.0, max(100.0, bar2_close), min(100.0, bar2_close), bar2_close)
    frame = pd.DataFrame(
        [(100.0, 100.0, 100.0, 100.0), bar1, bar2],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=3, freq="min", tz="UTC"),
    ).assign(volume=10.0)
    stop_px = 95.0 if side == 1 else 105.0
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0],
        entry_size=[float(ENTRY_LOTS), 0.0, 0.0],
        stop_value=[stop_px, np.nan, np.nan],
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        multi_tp=IntrabarMultiTpPlanV1.for_bars(targets, 3),
    )
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH,
        close_on_last_bar=False,
    )
    endpoint = QuantBTEndpoint.intrabar_bracket_rust(
        execution_contract=contract,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        report_level="audit",
        initial_capital=float(INIT_CAP),
        leverage=1.0,
        maintenance_ratio=0.0,
        fee_rate=float(FEE_RATE),
        slippage_bps=0.0,
        qty_step=1.0,
        tick_size=0.1,
        use_funding=False,
    )
    if route == "direct":
        res = endpoint.backtest(data=frame, symbols=[SYMBOL], intent=intent)
    else:
        res = endpoint.prepare_intrabar(data=frame, symbols=[SYMBOL]).run(intent)
    return frame, res


def _measure(res, side: int, tp2_mode: str):
    _, (src1, src2), (t1, t2) = _tp_specs(side, tp2_mode)
    df = res.metadata["fills_report"]
    fills = []
    for _, row in df.iterrows():
        fills.append({
            "bar_index": int(row["bar_index"]),
            "target_index": int(row["target_index"]),
            "signed_lots": int(round(float(row["side"]) * float(row["qty"]))),
            "price_ticks": int(round(float(row["price"]) * 10)),
        })
    exits = [dict(r) for r in fills if r["target_index"] >= 0]
    fee_frac = Fraction(float(res.fees.sum())).limit_denominator(10240)
    term = res.metadata["multi_tp_terminal"]
    eq_val = float(res.equity.iloc[-1])
    rem = int(round(float(res.positions.iloc[-1, 0])))
    assert rem == int(term["remaining_lots"]) * side
    return {
        "raw_row_count": int(len(fills)),
        "raw_total_abs_lots": int(sum(abs(r["signed_lots"]) for r in fills)),
        "tp_ticks": [int(t1), int(t2)],
        "source_tp_exact": [str(src1), str(src2)],
        "remaining_lots": rem,
        "total_fee_num": int(fee_frac.numerator),
        "total_fee_den": int(fee_frac.denominator),
        "equity_1e9": int(round(eq_val * 1e9)),
        "fills": fills,
        "exits": exits,
    }


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tp2_mode", ["colliding_same_tick", "one_tick_apart"])
@pytest.mark.parametrize("wick_reach", ["tp1_only", "both_ticks"])
@pytest.mark.parametrize("route", ["direct", "prepared"])
def test_ag536_h1a_decimal_tick_collision_and_residual_fees(
    request, side: int, tp2_mode: str, wick_reach: str, route: str
):
    exp, exp_fee, exp_eq = _oracle(side, tp2_mode, wick_reach)
    _, res = _run_multi_tp(side, tp2_mode, wick_reach, route)
    got = _measure(res, side, tp2_mode)
    assert _first_diff(got, exp) is None, f"mismatch: {_first_diff(got, exp)} got={got} exp={exp}"
    assert float(res.fees.sum()) == pytest.approx(exp_fee, rel=0.0, abs=1e-12)
    assert float(res.equity.iloc[-1]) == pytest.approx(exp_eq, rel=0.0, abs=1e-9)

    mut1 = deepcopy(got)
    mut1["fills"][0]["price_ticks"] += 1
    assert _first_diff(mut1, exp) == "root.fills[0].price_ticks"
    mut2 = deepcopy(got)
    mut2["exits"][0]["price_ticks"] += 1
    assert _first_diff(mut2, exp) == "root.exits[0].price_ticks"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {
            "side": side, "tp2_mode": tp2_mode, "wick_reach": wick_reach, "route": route,
        },
        "clock": {"entry_bar": 0, "wick_bar": 1, "mark_bar": 2, "path": "OLHC_PATH"},
        "currency_unit": "quote_usd_tick_0.1",
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_abs_lots"],
        "branch_evidence": {
            "source_tp_exact": got["source_tp_exact"],
            "stored_limit_ticks": got["tp_ticks"],
            "mut_checks": ["root.fills[0].price_ticks", "root.exits[0].price_ticks"],
        },
    })


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tp2_mode", ["colliding_same_tick", "one_tick_apart"])
def test_ag536_h1b_future_bar_divergence_and_single_tp_source_vs_stored(
    request, side: int, tp2_mode: str
):
    bar2_mut_px = 100.0 - 0.3 * side
    f_base, r_base = _run_multi_tp(side, tp2_mode, "tp1_only", "prepared", bar2_close=100.0)
    f_mut, r_mut = _run_multi_tp(side, tp2_mode, "tp1_only", "prepared", bar2_close=bar2_mut_px)
    assert float(f_base.iloc[2]["close"]) != float(f_mut.iloc[2]["close"]), "future bar must differ"

    got_base = _measure(r_base, side, tp2_mode)
    got_mut = _measure(r_mut, side, tp2_mode)
    exp_base, _, _ = _oracle(side, tp2_mode, "tp1_only", close_bar2_ticks=ENTRY_TICKS)
    exp_mut, _, _ = _oracle(side, tp2_mode, "tp1_only", close_bar2_ticks=ENTRY_TICKS - 3 * side)
    assert _first_diff(got_base, exp_base) is None
    assert _first_diff(got_mut, exp_mut) is None
    assert got_base["fills"] == got_mut["fills"]
    assert got_base["exits"] == got_mut["exits"]
    assert got_base["total_fee_num"] == got_mut["total_fee_num"]
    assert got_base["remaining_lots"] == got_mut["remaining_lots"]
    assert got_base["equity_1e9"] != got_mut["equity_1e9"]

    # Also verify chronological single-TP keeps stored limit on decimal grid (2201.65 -> 2201.6 / 2201.7)
    prices = (
        [[2200.0] * 4, [2200.0, 2202.0, 2199.0, 2200.0]]
        if side == 1
        else [[2205.0] * 4, [2205.0, 2206.0, 2201.0, 2205.0]]
    )
    df = pd.DataFrame(
        prices, columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=2, freq="1h", tz="UTC"),
    ).assign(volume=10.0)
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0], entry_size=[1.0, 0.0],
        take_profit_value=[2201.65, 2201.65],
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
    )
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH, close_on_last_bar=False,
    )
    single_prices = {}
    for rt, fac in (
        ("reference", QuantBTEndpoint.intrabar_bracket_reference),
        ("numba", QuantBTEndpoint.intrabar_bracket),
        ("rust", QuantBTEndpoint.intrabar_bracket_rust),
    ):
        kw = {} if rt == "reference" else {"report_level": "audit"}
        ep = fac(
            execution_contract=contract, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            initial_capital=10000.0, leverage=1.0, maintenance_ratio=0.01,
            fee_rate=0.0, slippage_bps=0.0, tick_size=0.1, use_funding=False, **kw,
        )
        single_prices[rt] = round(float(ep.backtest(data=df, symbols=[SYMBOL], intent=intent).fills[-1].price), 6)
    exp_single = 2201.6 if side == 1 else 2201.7
    assert single_prices == {"reference": exp_single, "numba": exp_single, "rust": exp_single}

    mut = deepcopy(got_mut)
    mut["equity_1e9"] += 1
    assert _first_diff(mut, exp_mut) == "root.equity_1e9"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"side": side, "tp2_mode": tp2_mode, "bar2_mut_px": bar2_mut_px},
        "clock": {"prefix_bars": [0, 1], "future_bar": 2},
        "currency_unit": "quote_usd_tick_0.1",
        "got": got_mut,
        "exp": exp_mut,
        "fills": got_mut["fills"],
        "exits": got_mut["exits"],
        "raw_row_count": got_mut["raw_row_count"],
        "raw_total_lots": got_mut["raw_total_abs_lots"],
        "branch_evidence": {
            "bar2_close_base": 100.0,
            "bar2_close_mut": bar2_mut_px,
            "single_tp_source": "2201.65",
            "single_tp_stored": single_prices,
            "mut_check": "root.equity_1e9",
        },
    })


@pytest.mark.parametrize("case_name", ["rust_multi_tp_baseline", "chronological_long_short"])
def test_ag536_h2_regression_reference_cases(request, case_name: str):
    if case_name == "rust_multi_tp_baseline":
        frame = pd.DataFrame(
            [(100.0,) * 4, (100.0, 100.1, 100.0, 100.0)],
            columns=["open", "high", "low", "close"],
            index=pd.date_range("2024-01-01", periods=2, freq="min", tz="UTC"),
        ).assign(volume=10.0)
        target = MultiTpTargetV1(
            LevelSpecV1("distance_ticks", 1),
            QuantitySpecV1("share", 1, 2),
            RoundingMode.EXACT,
        )
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[1, 0], entry_size=[2.0, 0.0], stop_value=[99.0, np.nan],
            level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            multi_tp=IntrabarMultiTpPlanV1.for_bars((target,), 2),
        )
        contract = ExecutionContract.intrabar_bracket_chronological(
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False,
        )
        ep = QuantBTEndpoint.intrabar_bracket_rust(
            execution_contract=contract, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            report_level="audit", initial_capital=1000.0, leverage=1.0,
            fee_rate=0.0, slippage_bps=0.0, qty_step=1.0, tick_size=0.1, use_funding=False,
        )
        res = ep.prepare_intrabar(data=frame, symbols=[SYMBOL]).run(intent)
        got = {
            "target_index": [int(x) for x in res.metadata["fills_report"]["target_index"].tolist()],
            "qtys": [int(f.qty) for f in res.fills],
            "exit_price_ticks": int(round(float(res.fills[-1].price) * 10)),
            "remaining_lots": int(res.metadata["multi_tp_terminal"]["remaining_lots"]),
        }
        exp = {"target_index": [-1, 0], "qtys": [2, 1], "exit_price_ticks": 1001, "remaining_lots": 1}
        assert _first_diff(got, exp) is None
        fills = [{"bar_index": int(r["bar_index"]), "signed_lots": int(round(r["side"] * r["qty"]))}
                 for _, r in res.metadata["fills_report"].iterrows()]
    else:
        out = {}
        for side in (1, -1):
            prices = (
                [[2200.0] * 4, [2200.0, 2202.0, 2199.0, 2200.0]]
                if side == 1
                else [[2205.0] * 4, [2205.0, 2206.0, 2201.0, 2205.0]]
            )
            frame = pd.DataFrame(
                prices, columns=["open", "high", "low", "close"],
                index=pd.date_range("2024-01-01", periods=2, freq="1h", tz="UTC"),
            ).assign(volume=10.0)
            intent = IntrabarIntentTape.from_arrays(
                entry_side=[side, 0], entry_size=[1.0, 0.0],
                take_profit_value=[2201.65, 2201.65],
                level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            )
            ep = QuantBTEndpoint.intrabar_bracket_rust(
                execution_contract=ExecutionContract.intrabar_bracket_chronological(
                    same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH, close_on_last_bar=False,
                ),
                level_mode=IntrabarLevelMode.ABSOLUTE_PRICE, report_level="audit",
                initial_capital=10000.0, leverage=1.0, maintenance_ratio=0.01,
                fee_rate=0.0, slippage_bps=0.0, tick_size=0.1, use_funding=False,
            )
            r = ep.backtest(data=frame, symbols=[SYMBOL], intent=intent)
            out[str(side)] = int(round(float(r.fills[-1].price) * 10))
        got = out
        exp = {"1": 22016, "-1": 22017}
        assert _first_diff(got, exp) is None
        fills = [{"side": 1, "price_ticks": 22016}, {"side": -1, "price_ticks": 22017}]

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"case_name": case_name},
        "clock": {"regression": True},
        "currency_unit": "quote_usd_tick_0.1",
        "got": got,
        "exp": exp,
        "fills": fills,
        "exits": [dict(r) for r in fills[1:]] if case_name == "rust_multi_tp_baseline" else [dict(r) for r in fills],
        "raw_row_count": len(fills),
        "raw_total_lots": 3 if case_name == "rust_multi_tp_baseline" else 2,
        "branch_evidence": {"regression": case_name},
    })


@pytest.mark.parametrize("guard_kind", ["bad_level_spec", "negative_tick_size"])
def test_ag536_h3_guards_with_nearest_valid_case(request, guard_kind: str):
    if guard_kind == "bad_level_spec":
        with pytest.raises(ContractError) as exc1:
            LevelSpecV1("distance_ticks", 0)
        with pytest.raises(ContractError) as exc2:
            LevelSpecV1("distance_ticks", 1, 2)
        err_info = {"zero": f"{type(exc1.value).__name__}:{exc1.value}", "denom": f"{type(exc2.value).__name__}:{exc2.value}"}
    else:
        with pytest.raises(ValueError) as exc:
            ep_bad = QuantBTEndpoint.intrabar_bracket_rust(
                execution_contract=ExecutionContract.intrabar_bracket_chronological(
                    same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False,
                ),
                level_mode=IntrabarLevelMode.ABSOLUTE_PRICE, report_level="audit",
                initial_capital=10000.0, leverage=1.0, fee_rate=0.0, slippage_bps=0.0,
                qty_step=1.0, tick_size=-0.1, use_funding=False,
            )
            bad_frame = pd.DataFrame(
                [(100.0,) * 4, (100.0, 100.1, 100.0, 100.0)],
                columns=["open", "high", "low", "close"],
                index=pd.date_range("2024-01-01", periods=2, freq="min", tz="UTC"),
            ).assign(volume=10.0)
            bad_intent = IntrabarIntentTape.from_arrays(
                entry_side=[1, 0], entry_size=[1.0, 0.0],
                stop_value=[99.0, np.nan], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            )
            ep_bad.backtest(data=bad_frame, symbols=[SYMBOL], intent=bad_intent)
        err_info = {"neg_tick": f"{type(exc.value).__name__}:{exc.value}"}

    # Nearest valid control
    _, valid_res = _run_multi_tp(1, "one_tick_apart", "tp1_only", "direct")
    valid_rem = int(valid_res.metadata["multi_tp_terminal"]["remaining_lots"])
    assert valid_rem == 2

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": "pre_execution"},
        "currency_unit": "n/a",
        "got": {"rejected": True, "errors": err_info, "nearest_valid_remaining_lots": valid_rem},
        "exp": {"rejected": True, "nearest_valid_remaining_lots": 2},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": guard_kind, "errors": err_info},
    })
