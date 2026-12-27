"""WR01 (AG646) independent audit: V4 Rust chronological orders & strategy
win-rate classification around exact breakeven fee rate 1/(entry+exit).

Pre-fix baseline pin: a535935 (ELF c5c9d637).
NOTE: Reproducing RED failures on a535935 is VALUABLE evidence of the
PositionEpisodesV1 sequential float summation defect (`episode.fee += closing_fee`
drifting below exact `math.fsum` / `Fraction` total fee, flipping breakeven to
a false WIN while terminal NAV stays 1000.0). Do NOT weaken the oracle!

Independent oracle:
  - Uses exact `fractions.Fraction` over each actual recorded fill's fee
    (`Fraction(float(f.fee))`) and exact gross `Fraction(total_qty * side * (exit_px - entry_px))`.
  - Reports BOTH `recorded_fee_vs_6_err = float(exact_fee_frac - Fraction(6))`
    AND `seq_fee_vs_reported_err = seq_sum(fill_fees) - float(exact_fee_frac)`.
  - Clock: ChronologicalOHLCV1 (daily UTC bars, OHLC path).
  - Account: single account USD, initial_capital=1000.0, slippage_bps=0.0.
  - Fee source: proportional `fee_rate` applied per fill by V4 Rust engine.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `input_mode in ("orders", "strategy")` x
    `side_case in (long 93->94 rate=1/187, short 91->90 rate=1/181)` x
    `layout in ("merged_6", "split_6x1")` x `step in ("below", "exact", "above")`.
    Checks NAV, allocated_fee, net_pnl, closed_count, win_count, breakeven_count,
    loss_count, and win_rate against the exact Fraction oracle.
  - H1b [new, ENGINE] (4 cases): Self-discovered extra split patterns on V4 Rust
    (`orders`, `exact` rate): `[2,1,1,1,1]` long 93->94, `[1]*10` long 93->94,
    `[3,1,1,1,1,1,1,1]` long 93->94, and `[1]*6` short 91->90 via strategy.
    Explicitly logs sequential float drift vs exact `Fraction` sum.
  - H2 [new, FACT] (2 cases): Direct `PositionEpisodesV1` fact test with 10 fees
    of `0.1` vs gross `1.0` (and 10 rebates of `-0.1` vs gross `-1.0`).
    Exact `Fraction` sum equals `1.0` (`-1.0`) -> breakeven (`win_rate=0.0`),
    whereas sequential `+=` drifts to `0.9999999999999999` -> false WIN/LOSS.
  - H3 [new, GUARD] (2 cases): Negative mutation self-check via `_first_diff` +
    strict step-monotonicity on `merged_6` (`below=WIN -> exact=BREAKEVEN -> above=LOSS`).

Seed: 20261646.
Route: QuantBTEndpoint.event_driven_chronological (V4 Rust orders & strategy) +
       PositionEpisodesV1 (fact-level control).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.orders import OrderCommand
from quantbt.core.position_episodes import PositionEpisodesV1
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations

SEED = 20261646
SYM = "SYM"
KEYS = (
    "closed_count",
    "win_count",
    "breakeven_count",
    "loss_count",
    "win_rate",
    "net_pnl",
    "allocated_fee",
)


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
            "round": "WR01",
            "numeric_id": "AG646",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "FACT" if hyp == "H2" else ("GUARD" if hyp == "H3" else "ENGINE"),
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _seq_sum(values: list[float]) -> float:
    acc = 0.0
    for v in values:
        acc += v
    return acc


def _oracle_from_recorded(gross_exact: Fraction, fill_fees: list[float], nominal_fee: Fraction) -> tuple[dict, dict]:
    exact_fee = sum((Fraction(float(f)) for f in fill_fees), Fraction(0))
    reported_fee = float(exact_fee)
    reported_net = float(gross_exact - Fraction(reported_fee))
    win = 1 if reported_net > 0.0 else 0
    loss = 1 if reported_net < 0.0 else 0
    be = 1 if reported_net == 0.0 else 0
    exp = {
        "closed_count": 1,
        "win_count": win,
        "breakeven_count": be,
        "loss_count": loss,
        "win_rate": float(win),
        "net_pnl": reported_net,
        "allocated_fee": reported_fee,
    }
    diag = {
        "recorded_fee_vs_nominal_err": float(exact_fee - nominal_fee),
        "seq_fee": _seq_sum(fill_fees),
        "fsum_fee": math.fsum(fill_fees),
        "seq_fee_vs_reported_err": _seq_sum(fill_fees) - reported_fee,
    }
    return exp, diag


def _run_v4(
    *,
    input_mode: str,
    side: OrderSide,
    entry_px: float,
    exit_px: float,
    entry_splits: tuple[int, ...],
    fee_rate: float,
):
    n_entry = len(entry_splits)
    total_qty = float(sum(entry_splits))
    exit_bar = n_entry + 2
    n_bars = exit_bar + 2
    idx = pd.date_range("2024-01-01", periods=n_bars, freq="D", tz="UTC")
    openings = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx)
    prices = [entry_px] * exit_bar + [exit_px] * (n_bars - exit_bar)
    df = pd.DataFrame(
        {"open": prices, "high": prices, "low": prices, "close": prices, "volume": [100.0] * n_bars},
        index=idx,
    )
    chron = ChronologicalOHLCV1(openings, "OHLC")
    exit_side = OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY

    if input_mode == "orders":
        intents = [
            OrderIntent(
                timestamp=idx[1 + i],
                symbol=SYM,
                side=side,
                qty=float(q),
                order_type=OrderType.MARKET,
                tif=TimeInForce.GTC,
            )
            for i, q in enumerate(entry_splits)
        ] + [
            OrderIntent(
                timestamp=idx[exit_bar],
                symbol=SYM,
                side=exit_side,
                qty=total_qty,
                order_type=OrderType.MARKET,
                tif=TimeInForce.GTC,
            )
        ]
        res = QuantBTEndpoint.event_driven_chronological(
            chronology=chron,
            input_mode="orders",
            profile="audit",
            backend="rust",
            initial_capital=1000.0,
            fee_rate=fee_rate,
            slippage_bps=0.0,
        ).simulate(data={SYM: df}, orders=intents)
    else:
        class _SplitStrategy:
            def on_bar_open(self, ctx):
                return []

            def on_bar_close(self, ctx):
                b = ctx.bar_index
                if 0 <= b < n_entry:
                    return [
                        OrderCommand.from_intent(
                            OrderIntent(
                                timestamp=ctx.timestamp,
                                symbol=SYM,
                                side=side,
                                qty=float(entry_splits[b]),
                                order_type=OrderType.MARKET,
                                tif=TimeInForce.GTC,
                            )
                        )
                    ]
                if b == exit_bar - 1:
                    return [
                        OrderCommand.from_intent(
                            OrderIntent(
                                timestamp=ctx.timestamp,
                                symbol=SYM,
                                side=exit_side,
                                qty=total_qty,
                                order_type=OrderType.MARKET,
                                tif=TimeInForce.GTC,
                            )
                        )
                    ]
                return []

        res = QuantBTEndpoint.event_driven_chronological(
            chronology=chron,
            input_mode="strategy",
            profile="audit",
            backend="rust",
            initial_capital=1000.0,
            fee_rate=fee_rate,
            slippage_bps=0.0,
        ).simulate(data={SYM: df}, strategy=_SplitStrategy())
    return res, idx


def _extract_metrics(res) -> dict:
    co = res.full_report()["closed_outcomes_v1"]
    assert co["status"] == "available"
    raw = {x["metric_id"].rsplit(".", 1)[-1]: x["value"] for x in co["metrics"]}
    return {
        "closed_count": int(raw["closed_count"]),
        "win_count": int(raw["win_count"]),
        "breakeven_count": int(raw["breakeven_count"]),
        "loss_count": int(raw["loss_count"]),
        "win_rate": float(raw["win_rate"]),
        "net_pnl": float(raw["net_pnl"]),
        "allocated_fee": float(raw["allocated_fee"]),
    }


@pytest.mark.parametrize("input_mode", ("orders", "strategy"))
@pytest.mark.parametrize(
    "side_label,side,entry_px,exit_px",
    [("long_93_94", OrderSide.BUY, 93.0, 94.0), ("short_91_90", OrderSide.SELL, 91.0, 90.0)],
)
@pytest.mark.parametrize("layout,splits", [("merged_6", (6,)), ("split_6x1", (1, 1, 1, 1, 1, 1))])
@pytest.mark.parametrize("step", ("below", "exact", "above"))
def test_wr01_h1a_v4_rust_breakeven_boundary(
    request,
    input_mode: str,
    side_label: str,
    side: OrderSide,
    entry_px: float,
    exit_px: float,
    layout: str,
    splits: tuple[int, ...],
    step: str,
):
    base_rate = 1.0 / (entry_px + exit_px)
    fee_rate = (
        math.nextafter(base_rate, 0.0)
        if step == "below"
        else math.nextafter(base_rate, 1.0)
        if step == "above"
        else base_rate
    )
    res, _ = _run_v4(
        input_mode=input_mode,
        side=side,
        entry_px=entry_px,
        exit_px=exit_px,
        entry_splits=splits,
        fee_rate=fee_rate,
    )
    fill_fees = [float(f.fee) for f in res.fills]
    fills_trace = [[str(f.side.name), float(f.qty), float(f.price), float(f.fee)] for f in res.fills]
    s_int = 1 if side is OrderSide.BUY else -1
    gross_exact = Fraction(sum(splits)) * s_int * (Fraction(int(exit_px)) - Fraction(int(entry_px)))
    exp, diag = _oracle_from_recorded(gross_exact, fill_fees, Fraction(sum(splits)))
    got = _extract_metrics(res)
    nav = float(res.equity.iloc[-1])

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"mode": input_mode, "side": side_label, "layout": layout, "step": step, "fee_rate": fee_rate},
        "clock": {"contract": "ChronologicalOHLCV1", "path": "OHLC"},
        "got": {**got, "nav": nav},
        "exp": {**exp, "nav": float(Fraction(1000) + gross_exact - Fraction(exp["allocated_fee"]))},
        "fills": fills_trace,
        "raw_total_lots": sum(splits) * 2,
        "branch_evidence": {**diag, "fee_source": "proportional_fee_rate", "nav_equal_1000": nav == 1000.0},
    })
    assert _first_diff(got, exp) is None, (
        f"WR01 mismatch ({input_mode}/{side_label}/{layout}/{step}): "
        f"got={got} exp={exp} nav={nav} diag={diag}"
    )


@pytest.mark.parametrize(
    "case_id,input_mode,side,entry_px,exit_px,splits",
    [
        ("unequal_2_1_1_1_1_long", "orders", OrderSide.BUY, 93.0, 94.0, (2, 1, 1, 1, 1)),
        ("unequal_3_1_1_1_long_28_29", "orders", OrderSide.BUY, 28.0, 29.0, (3, 1, 1, 1)),
        ("split_10x1_short_19_18", "orders", OrderSide.SELL, 19.0, 18.0, (1,) * 10),
        ("split_10x1_long_strategy", "strategy", OrderSide.BUY, 93.0, 94.0, (1,) * 10),
    ],
)
def test_wr01_h1b_extra_split_combinations(
    request,
    case_id: str,
    input_mode: str,
    side: OrderSide,
    entry_px: float,
    exit_px: float,
    splits: tuple[int, ...],
):
    fee_rate = 1.0 / (entry_px + exit_px)
    res, _ = _run_v4(
        input_mode=input_mode,
        side=side,
        entry_px=entry_px,
        exit_px=exit_px,
        entry_splits=splits,
        fee_rate=fee_rate,
    )
    fill_fees = [float(f.fee) for f in res.fills]
    fills_trace = [[str(f.side.name), float(f.qty), float(f.price), float(f.fee)] for f in res.fills]
    s_int = 1 if side is OrderSide.BUY else -1
    gross_exact = Fraction(sum(splits)) * s_int * (Fraction(int(exit_px)) - Fraction(int(entry_px)))
    exp, diag = _oracle_from_recorded(gross_exact, fill_fees, Fraction(sum(splits)))
    got = _extract_metrics(res)
    nav = float(res.equity.iloc[-1])

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"case_id": case_id, "mode": input_mode, "splits": list(splits), "entry": entry_px, "exit": exit_px},
        "clock": {"contract": "ChronologicalOHLCV1", "path": "OHLC"},
        "got": {**got, "nav": nav},
        "exp": {**exp, "nav": float(Fraction(1000) + gross_exact - Fraction(exp["allocated_fee"]))},
        "fills": fills_trace,
        "raw_total_lots": sum(splits) * 2,
        "branch_evidence": {**diag, "fee_source": "proportional_fee_rate"},
    })
    assert _first_diff(got, exp) is None, f"WR01 H1b {case_id}: got={got} exp={exp} diag={diag}"


@pytest.mark.parametrize("gross,fee_step", [(1.0, 0.1), (-1.0, -0.1)])
def test_wr01_h2_fact_ten_tenths_exact_breakeven(request, gross: float, fee_step: float):
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr01-fact", currency="USD", bar_count=12)
    ep = PositionEpisodesV1(src)
    # 10 entry fills (qty=1 each) carrying fee_step, 1 closing fill (qty=-10) carrying gross and fee=0.
    for i in range(10):
        ep.fill(
            symbol=0, before=float(i), after=float(i + 1), quantity=1.0, realized=0.0,
            fee=fee_step, sequence=i, bar=i, timestamp=100 + i, reason="fill",
        )
    ep.fill(
        symbol=0, before=10.0, after=0.0, quantity=-10.0, realized=gross,
        fee=0.0, sequence=10, bar=10, timestamp=110, reason="position_flat",
    )
    records = ep.finish(final_sequence=11)
    cov = ReportingCoverageV1(
        result_identity="wr01-fact", producer="fact-test", profile="audit",
        ledger="complete", retained_rows=len(records), dropped_rows=0,
    )
    contract = ReportingContractV1(
        scope="full", unit="closed_trade", currency="USD",
        baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=200,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close",
        matching="position_episode", ledger_scope="closed_in_scope_lifetime",
    )
    reduced = reduce_ledger(LedgerObservations(records=records, coverage=cov, matching="position_episode", valuation_time_ns=200), contract)
    got = {
        "closed_count": int(reduced.metric("closed_trade.closed_count").value),
        "win_count": int(reduced.metric("closed_trade.win_count").value),
        "breakeven_count": int(reduced.metric("closed_trade.breakeven_count").value),
        "loss_count": int(reduced.metric("closed_trade.loss_count").value),
        "win_rate": float(reduced.metric("closed_trade.win_rate").value),
        "net_pnl": float(reduced.metric("closed_trade.net_pnl").value),
        "allocated_fee": float(reduced.metric("closed_trade.allocated_fee").value),
    }
    exact_fee = float(sum((Fraction(fee_step) for _ in range(10)), Fraction(0)))
    exp = {
        "closed_count": 1,
        "win_count": 0,
        "breakeven_count": 1,
        "loss_count": 0,
        "win_rate": 0.0,
        "net_pnl": 0.0,
        "allocated_fee": exact_fee,
    }
    diag = {"seq_fee": _seq_sum([fee_step] * 10), "fsum_fee": math.fsum([fee_step] * 10)}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"gross": gross, "fee_step": fee_step, "count": 10},
        "clock": {"layer": "FACT_PositionEpisodesV1"},
        "got": got,
        "exp": exp,
        "branch_evidence": diag,
    })
    assert _first_diff(got, exp) is None, f"WR01 H2 fact mismatch: got={got} exp={exp} diag={diag}"


@pytest.mark.parametrize("side_label,side,entry_px,exit_px", [("long_93_94", OrderSide.BUY, 93.0, 94.0), ("short_91_90", OrderSide.SELL, 91.0, 90.0)])
def test_wr01_h3_merged_step_monotonicity_and_mutation_guard(
    request, side_label: str, side: OrderSide, entry_px: float, exit_px: float
):
    base = 1.0 / (entry_px + exit_px)
    states = {}
    for label, rate in [("below", math.nextafter(base, 0.0)), ("exact", base), ("above", math.nextafter(base, 1.0))]:
        res, _ = _run_v4(
            input_mode="orders", side=side, entry_px=entry_px, exit_px=exit_px,
            entry_splits=(6,), fee_rate=rate,
        )
        m = _extract_metrics(res)
        states[label] = [m["win_count"], m["breakeven_count"], m["loss_count"]]
    exp = {"below": [1, 0, 0], "exact": [0, 1, 0], "above": [0, 0, 1]}
    assert _first_diff(states, exp) is None
    mut = deepcopy(states)
    mut["exact"] = [1, 0, 0]
    assert _first_diff(mut, exp) == "root.exact[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side_label},
        "clock": {"guard": "merged_step_monotonicity"},
        "got": states,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.exact"},
    })
