"""WR02-B independent audit: Native FillReplay V2 `realized_pnl`,
`unrealized_before_close`, and recorded `cash`/`equity` VWAP precision loss
(`1@100 + 9@101 -> -10@101` long and `1@101 + 9@100 -> +10@100` short),
covering entry-order reversal, merged vs split fills, partial closes,
`contract_size` multiplier, reversal-then-reopen, and two independent symbols
at identical timestamps!

Pre-fix baseline pin: a535935 (ELF c5c9d637).
NOTE: Reproducing RED failures on a535935 is VALUABLE evidence of the native
`preview_position_delta` / `PositionBook::mark_symbol` VWAP rounding defect in
`rust/crates/quantbt-engine/src/account/positions.rs:33,44,140`. See
`proposed_patch_positions_rs.md` in this attempt dir. Do NOT weaken the oracle!

Independent oracle:
  - Single `_cashflow_oracle` computed strictly in `fractions.Fraction` from
    raw fill net cashflows (`-q * px * contract_size - fee`), ZERO dependency
    on `avg_entry` or VWAP division!
  - Uses `initial_capital = 250.0 * contract_size` (`500.0 * contract_size` for
    2 symbols) at `leverage = 20.0` so binary64 ULP at equity is small enough
    to expose BOTH `unrealized_before_close` (`equity - cash` on the idle mark
    bar immediately preceding close) AND recorded `terminal_cash` /
    `terminal_equity`!
  - Reads `produced.source.terminal_realized_pnl` (never `.score`, which
    `BacktestResultV2` does not have).

Hypotheses:
  - H1a [new, ENGINE] (30 cases): `side in ("long", "short")` x
    `layout in ("split_1_then_9x1", "split_9x1_then_1", "merged_1_and_9", "partial_5_then_5", "partial_3_then_7")` x
    `fee_step in ("below", "exact", "above")`, with an idle pre-close mark bar.
  - H1b [new, ENGINE] (6 cases): `contract_size in (0.5, 1.0, 2.0)` x
    `side in ("long", "short")` at exact breakeven `fee = 1.0 * contract_size`.
  - H1c [new, ENGINE] (4 cases): reversal-then-reopen (`-20@p_hi` exact 1:1
    fee split `fee=2.0*cs`, close reversal `+10@p2`, reopen `1@p_lo + 9@p_hi`,
    idle mark, close `-10@p_hi fee=1.0*cs`), `side in ("long", "short")` x
    `contract_size in (1.0, 2.0)`.
  - H1d [new, ENGINE] (2 cases): two independent symbols `A` (long) & `B`
    (short) at identical timestamps with idle pre-close mark bar,
    `contract_size in (1.0, 2.0)`.
  - H2 [new, ENGINE] (2 cases): Zero-drift binary64 control (`10x1@100 ->
    idle mark 100.5 -> -2@100.5, -8@100`) long & short with `fee=1.0`.
  - H3 [new, GUARD] (2 cases): `_first_diff` negative mutation self-check +
    exact drift identity `abs(10 * (101.0 - (1009.0 / 10.0)) - 1.0) == 5.6843418860808015e-14`.

Seed: 202616472.
Route: QuantBTEndpoint.fill_replay (rust_v2).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import math
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.metrics.reporting.ledger import reduce_ledger

SEED = 202616472
SYM = "X"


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
            "round": "WR02-B",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _cashflow_oracle(
    fills_rows: list[tuple[int, str, float, float, float]],
    *,
    contract_size: float,
    initial_capital: float,
    pre_bars: list[tuple[int, dict[str, float]]],
) -> dict:
    """Exact net-cashflow oracle in `Fraction` — zero `avg_entry` / VWAP division."""
    cs = Fraction(contract_size)
    pos: dict[str, Fraction] = {}
    cashflow: dict[str, Fraction] = {}
    total_fee = Fraction(0)
    for _, sym, sq, px, fee in fills_rows:
        q = Fraction(sq)
        p = Fraction(px)
        f = Fraction(fee)
        pos[sym] = pos.get(sym, Fraction(0)) + q
        cashflow[sym] = cashflow.get(sym, Fraction(0)) + (-q * p * cs)
        total_fee += f

    unr_list: list[float] = []
    for bar_cut, marks in pre_bars:
        # Track open-position cost basis separately from already-realized cashflow
        p_b: dict[str, Fraction] = {}
        open_cf: dict[str, Fraction] = {}
        for bar, sym, sq, px, _ in fills_rows:
            if bar <= bar_cut:
                before = p_b.get(sym, Fraction(0))
                q = Fraction(sq)
                p = Fraction(px)
                after = before + q
                if before != 0 and before * after < 0:
                    # Reversal: reset open basis strictly to the newly opened leg
                    open_cf[sym] = -after * p * cs
                elif after == 0:
                    open_cf.pop(sym, None)
                elif before == 0 or before * q > 0:
                    open_cf[sym] = open_cf.get(sym, Fraction(0)) + (-q * p * cs)
                else:
                    # Partial reduce: scale remaining open basis proportionally
                    open_cf[sym] = open_cf[sym] * (abs(after) / abs(before))
                p_b[sym] = after
        unr = sum((open_cf.get(s, Fraction(0)) + p_b.get(s, Fraction(0)) * Fraction(m) * cs for s, m in marks.items()), Fraction(0))
        unr_list.append(float(unr))

    assert all(q == 0 for q in pos.values()), f"oracle expected flat terminal position, got {pos}"
    realized = sum(cashflow.values(), Fraction(0))
    terminal_cash = Fraction(initial_capital) + realized - total_fee
    return {
        "unrealized_before_close": unr_list,
        "terminal_realized_pnl": float(realized),
        "recorded_cash": float(terminal_cash),
        "recorded_equity": float(terminal_cash),
        "net_pnl": float(realized - total_fee),
    }


def _episode_oracle_counts(fills_rows: list[tuple[int, str, float, float, float]], contract_size: float) -> dict:
    """Per-episode exact gross/fee/net counts directly from fill cashflows (handles exact reversals)."""
    cs = Fraction(contract_size)
    pos: dict[str, Fraction] = {}
    ep_cf: dict[str, Fraction] = {}
    ep_fee: dict[str, Fraction] = {}
    ep_nets: list[Fraction] = []
    for _, sym, sq, px, fee in fills_rows:
        before = pos.get(sym, Fraction(0))
        q = Fraction(sq)
        p = Fraction(px)
        f = Fraction(fee)
        after = before + q
        if before != 0 and before * after < 0:
            # Reversal: split proportionally by exact Fraction
            close_qty = abs(before)
            open_qty = abs(after)
            tot_qty = abs(q)
            close_q = -before
            open_q = after
            cf_cur = ep_cf.get(sym, Fraction(0)) + (-close_q * p * cs)
            fee_cur = ep_fee.get(sym, Fraction(0)) + f * close_qty / tot_qty
            ep_nets.append(cf_cur - fee_cur)
            ep_cf[sym] = -open_q * p * cs
            ep_fee[sym] = f * open_qty / tot_qty
        else:
            ep_cf[sym] = ep_cf.get(sym, Fraction(0)) + (-q * p * cs)
            ep_fee[sym] = ep_fee.get(sym, Fraction(0)) + f
            if after == 0:
                ep_nets.append(ep_cf.pop(sym) - ep_fee.pop(sym))
        pos[sym] = after
    w = sum(1 for n in ep_nets if n > 0)
    be = sum(1 for n in ep_nets if n == 0)
    l = sum(1 for n in ep_nets if n < 0)
    return {
        "win_count": w,
        "breakeven_count": be,
        "loss_count": l,
        "win_rate": float(Fraction(w, len(ep_nets))) if ep_nets else 0.0,
    }


def _build_h1a_sequence(side: str, layout: str, exit_fee: float):
    s = 1.0 if side == "long" else -1.0
    p_lo, p_hi = (100.0, 101.0) if side == "long" else (101.0, 100.0)
    if layout == "split_1_then_9x1":
        entries = [(1.0, p_lo)] + [(1.0, p_hi)] * 9
        exits = [(10.0, p_hi)]
    elif layout == "split_9x1_then_1":
        entries = [(1.0, p_hi)] * 9 + [(1.0, p_lo)]
        exits = [(10.0, p_hi)]
    elif layout == "merged_1_and_9":
        entries = [(1.0, p_lo), (9.0, p_hi)]
        exits = [(10.0, p_hi)]
    elif layout == "partial_5_then_5":
        entries = [(1.0, p_lo), (9.0, p_hi)]
        exits = [(5.0, p_hi), (5.0, p_hi)]
    else:  # partial_3_then_7
        entries = [(1.0, p_lo), (9.0, p_hi)]
        exits = [(3.0, p_hi), (7.0, p_hi)]
    fills_rows: list[tuple[int, str, float, float, float]] = []
    bar_prices: list[float] = []
    for q, px in entries:
        fills_rows.append((len(bar_prices), SYM, s * q, px, 0.0))
        bar_prices.append(px)
    # Idle mark bar immediately before first close fill to expose unrealized drift
    pre_bar = len(bar_prices)
    bar_prices.append(p_hi)
    for i, (q, px) in enumerate(exits):
        fills_rows.append((len(bar_prices), SYM, -s * q, px, exit_fee if i == len(exits) - 1 else 0.0))
        bar_prices.append(px)
    return bar_prices, pre_bar, p_hi, fills_rows


def _run_fill_replay(mkt, symbols, fills_rows, *, contract_size: float, initial_capital: float):
    df = pd.DataFrame({
        "bar_index": [r[0] for r in fills_rows],
        "event_id": list(range(1, len(fills_rows) + 1)),
        "symbol": [r[1] for r in fills_rows],
        "signed_qty": [r[2] for r in fills_rows],
        "price": [r[3] for r in fills_rows],
        "fee": [r[4] for r in fills_rows],
    })
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=initial_capital,
        leverage=20.0,
        report_level="audit",
        contract_size=contract_size,
    ).backtest(data=mkt, symbols=symbols, fill_replay=df)
    produced = produce_completed_outcomes(res)
    metrics = reduce_ledger(produced.ledger, produced.contract)
    return res, produced, metrics


def _collect_got(res, produced, metrics, pre_bars: list[int]) -> dict:
    diag_cash = float(res.diagnostics["cash"].iloc[-1])
    src_cash = float(produced.source.terminal_cash)
    res_eq = float(res.equity.iloc[-1])
    src_eq = float(produced.source.terminal_equity)
    assert diag_cash == src_cash, f"diagnostics cash {diag_cash!r} != source terminal_cash {src_cash!r}"
    assert res_eq == src_eq, f"equity[-1] {res_eq!r} != source terminal_equity {src_eq!r}"
    unr = [float(res.equity.iloc[b]) - float(res.diagnostics["cash"].iloc[b]) for b in pre_bars]
    return {
        "unrealized_before_close": unr,
        "terminal_realized_pnl": float(produced.source.terminal_realized_pnl),
        "recorded_cash": src_cash,
        "recorded_equity": src_eq,
        "net_pnl": float(metrics.metric("closed_trade.net_pnl").value),
        "win_count": int(metrics.metric("closed_trade.win_count").value),
        "breakeven_count": int(metrics.metric("closed_trade.breakeven_count").value),
        "loss_count": int(metrics.metric("closed_trade.loss_count").value),
        "win_rate": float(metrics.metric("closed_trade.win_rate").value),
    }


@pytest.mark.parametrize("side", ("long", "short"))
@pytest.mark.parametrize("layout", ("split_1_then_9x1", "split_9x1_then_1", "merged_1_and_9", "partial_5_then_5", "partial_3_then_7"))
@pytest.mark.parametrize("fee_step", ("below", "exact", "above"))
def test_wr02b_h1a_native_realized_unrealized_vwap_precision(request, side: str, layout: str, fee_step: str):
    exit_fee = (
        math.nextafter(1.0, 0.0) if fee_step == "below"
        else math.nextafter(1.0, 2.0) if fee_step == "above"
        else 1.0
    )
    cap = 250.0
    bar_prices, pre_bar, pre_mark, fills_rows = _build_h1a_sequence(side, layout, exit_fee)
    idx = pd.date_range("2026-01-01", periods=len(bar_prices), freq="h", tz="UTC")
    mkt = pd.DataFrame({c: bar_prices for c in ("open", "high", "low", "close")}, index=idx)
    res, produced, metrics = _run_fill_replay(mkt, [SYM], fills_rows, contract_size=1.0, initial_capital=cap)
    got = _collect_got(res, produced, metrics, [pre_bar])
    exp = {
        **_cashflow_oracle(fills_rows, contract_size=1.0, initial_capital=cap, pre_bars=[(pre_bar, {SYM: pre_mark})]),
        **_episode_oracle_counts(fills_rows, 1.0),
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "layout": layout, "fee_step": fee_step, "exit_fee": exit_fee, "initial_capital": cap},
        "clock": {"route": "fill_replay_v2_rust", "pre_close_bar": pre_bar},
        "got": got,
        "exp": exp,
        "fills": [[b, s, q, px, f] for b, s, q, px, f in fills_rows],
        "branch_evidence": {
            "realized_drift": got["terminal_realized_pnl"] - exp["terminal_realized_pnl"],
            "unrealized_drift": got["unrealized_before_close"][0] - exp["unrealized_before_close"][0],
            "cash_drift": got["recorded_cash"] - exp["recorded_cash"],
        },
    })
    assert _first_diff(got, exp) is None, f"WR02-B H1a ({side}/{layout}/{fee_step}): got={got} exp={exp}"


@pytest.mark.parametrize("side", ("long", "short"))
@pytest.mark.parametrize("contract_size", (0.5, 1.0, 2.0))
def test_wr02b_h1b_multiplier_contract_size(request, side: str, contract_size: float):
    cap = 250.0 * contract_size
    bar_prices, pre_bar, pre_mark, fills_rows = _build_h1a_sequence(side, "merged_1_and_9", 1.0 * contract_size)
    idx = pd.date_range("2026-01-01", periods=len(bar_prices), freq="h", tz="UTC")
    mkt = pd.DataFrame({c: bar_prices for c in ("open", "high", "low", "close")}, index=idx)
    res, produced, metrics = _run_fill_replay(mkt, [SYM], fills_rows, contract_size=contract_size, initial_capital=cap)
    got = _collect_got(res, produced, metrics, [pre_bar])
    exp = {
        **_cashflow_oracle(fills_rows, contract_size=contract_size, initial_capital=cap, pre_bars=[(pre_bar, {SYM: pre_mark})]),
        **_episode_oracle_counts(fills_rows, contract_size),
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "contract_size": contract_size, "initial_capital": cap},
        "clock": {"route": "fill_replay_v2_rust", "pre_close_bar": pre_bar},
        "got": got,
        "exp": exp,
        "fills": [[b, s, q, px, f] for b, s, q, px, f in fills_rows],
        "branch_evidence": {
            "realized_drift": got["terminal_realized_pnl"] - exp["terminal_realized_pnl"],
            "unrealized_drift": got["unrealized_before_close"][0] - exp["unrealized_before_close"][0],
            "cash_drift": got["recorded_cash"] - exp["recorded_cash"],
        },
    })
    assert _first_diff(got, exp) is None, f"WR02-B H1b ({side}/cs={contract_size}): got={got} exp={exp}"


@pytest.mark.parametrize("side", ("long", "short"))
@pytest.mark.parametrize("contract_size", (1.0, 2.0))
def test_wr02b_h1c_reversal_then_reopen(request, side: str, contract_size: float):
    s = 1.0 if side == "long" else -1.0
    p_lo, p_hi = (100.0, 101.0) if side == "long" else (101.0, 100.0)
    p2 = p_hi + s * 1.0
    cap = 250.0 * contract_size
    # Exact 1:1 reversal (-20 closes 10, opens -10; fee=2.0*cs splits cleanly to 1.0*cs each!)
    bar_prices = [p_lo, p_hi, p_hi, p_hi, p2, p_lo, p_hi, p_hi, p_hi]
    fills_rows = [
        (0, SYM, s * 1.0, p_lo, 0.0),
        (1, SYM, s * 9.0, p_hi, 0.0),
        # bar 2: idle mark at p_hi -> unrealized_1 == 1.0 * cs
        (3, SYM, -s * 20.0, p_hi, 2.0 * contract_size),
        (4, SYM, s * 10.0, p2, 0.0),
        (5, SYM, s * 1.0, p_lo, 0.0),
        (6, SYM, s * 9.0, p_hi, 0.0),
        # bar 7: idle mark at p_hi -> unrealized_2 == 1.0 * cs
        (8, SYM, -s * 10.0, p_hi, 1.0 * contract_size),
    ]
    idx = pd.date_range("2026-01-01", periods=len(bar_prices), freq="h", tz="UTC")
    mkt = pd.DataFrame({c: bar_prices for c in ("open", "high", "low", "close")}, index=idx)
    res, produced, metrics = _run_fill_replay(mkt, [SYM], fills_rows, contract_size=contract_size, initial_capital=cap)
    got = _collect_got(res, produced, metrics, [2, 7])
    exp = {
        **_cashflow_oracle(
            fills_rows, contract_size=contract_size, initial_capital=cap,
            pre_bars=[(2, {SYM: p_hi}), (7, {SYM: p_hi})],
        ),
        **_episode_oracle_counts(fills_rows, contract_size),
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"side": side, "contract_size": contract_size, "initial_capital": cap},
        "clock": {"route": "fill_replay_v2_rust", "pre_close_bars": [2, 7]},
        "got": got,
        "exp": exp,
        "fills": [[b, s_, q, px, f] for b, s_, q, px, f in fills_rows],
        "branch_evidence": {
            "realized_drift": got["terminal_realized_pnl"] - exp["terminal_realized_pnl"],
            "unrealized_drifts": [
                got["unrealized_before_close"][0] - exp["unrealized_before_close"][0],
                got["unrealized_before_close"][1] - exp["unrealized_before_close"][1],
            ],
            "cash_drift": got["recorded_cash"] - exp["recorded_cash"],
        },
    })
    assert _first_diff(got, exp) is None, f"WR02-B H1c ({side}/cs={contract_size}): got={got} exp={exp}"


@pytest.mark.parametrize("contract_size", (1.0, 2.0))
def test_wr02b_h1d_two_symbols_same_timestamp(request, contract_size: float):
    cap = 500.0 * contract_size
    idx = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    mkt = {
        "A": pd.DataFrame({c: [100.0, 101.0, 101.0, 101.0] for c in ("open", "high", "low", "close")}, index=idx),
        "B": pd.DataFrame({c: [101.0, 100.0, 100.0, 100.0] for c in ("open", "high", "low", "close")}, index=idx),
    }
    # Identical timestamps for independent A (long) and B (short), idle mark at bar 2
    fills_rows = [
        (0, "A", 1.0, 100.0, 0.0),
        (0, "B", -1.0, 101.0, 0.0),
        (1, "A", 9.0, 101.0, 0.0),
        (1, "B", -9.0, 100.0, 0.0),
        (3, "A", -10.0, 101.0, 1.0 * contract_size),
        (3, "B", 10.0, 100.0, 1.0 * contract_size),
    ]
    res, produced, metrics = _run_fill_replay(mkt, ["A", "B"], fills_rows, contract_size=contract_size, initial_capital=cap)
    got = _collect_got(res, produced, metrics, [2])
    exp = {
        **_cashflow_oracle(
            fills_rows, contract_size=contract_size, initial_capital=cap,
            pre_bars=[(2, {"A": 101.0, "B": 100.0})],
        ),
        **_episode_oracle_counts(fills_rows, contract_size),
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1d",
        "params": {"symbols": ["A", "B"], "contract_size": contract_size, "initial_capital": cap},
        "clock": {"route": "fill_replay_v2_rust", "pre_close_bar": 2},
        "got": got,
        "exp": exp,
        "fills": [[b, s_, q, px, f] for b, s_, q, px, f in fills_rows],
        "branch_evidence": {
            "realized_drift": got["terminal_realized_pnl"] - exp["terminal_realized_pnl"],
            "unrealized_drift": got["unrealized_before_close"][0] - exp["unrealized_before_close"][0],
            "cash_drift": got["recorded_cash"] - exp["recorded_cash"],
        },
    })
    assert _first_diff(got, exp) is None, f"WR02-B H1d (cs={contract_size}): got={got} exp={exp}"


@pytest.mark.parametrize("side", ("long", "short"))
def test_wr02b_h2_exact_binary64_control(request, side: str):
    s = 1.0 if side == "long" else -1.0
    p0, p1 = (100.0, 100.5) if side == "long" else (100.5, 100.0)
    cap = 250.0
    bar_prices = [p0] * 10 + [p1, p1, p0]
    fills_rows = [(i, SYM, s * 1.0, p0, 0.0) for i in range(10)] + [
        (11, SYM, -s * 2.0, p1, 0.0),
        (12, SYM, -s * 8.0, p0, 1.0),
    ]
    idx = pd.date_range("2026-01-01", periods=len(bar_prices), freq="h", tz="UTC")
    mkt = pd.DataFrame({c: bar_prices for c in ("open", "high", "low", "close")}, index=idx)
    res, produced, metrics = _run_fill_replay(mkt, [SYM], fills_rows, contract_size=1.0, initial_capital=cap)
    got = _collect_got(res, produced, metrics, [10])
    exp = {
        **_cashflow_oracle(fills_rows, contract_size=1.0, initial_capital=cap, pre_bars=[(10, {SYM: p1})]),
        **_episode_oracle_counts(fills_rows, 1.0),
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side, "control": "exact_vwap_binary64"},
        "clock": {"route": "fill_replay_v2_rust", "pre_close_bar": 10},
        "got": got,
        "exp": exp,
        "fills": [],
        "branch_evidence": {"exact_binary64": True},
    })


@pytest.mark.parametrize("side", ("long", "short"))
def test_wr02b_h3_drift_identity_and_mutation_guard(request, side: str):
    avg_rounded = (100.0 + 9 * 101.0) / 10.0 if side == "long" else (101.0 + 9 * 100.0) / 10.0
    reconstructed = 10.0 * (101.0 - avg_rounded) if side == "long" else 10.0 * (avg_rounded - 100.0)
    drift = reconstructed - 1.0
    assert abs(abs(drift) - 5.6843418860808015e-14) < 1e-25
    sample = {"realized": 1.0}
    mut = deepcopy(sample)
    mut["realized"] = reconstructed
    assert _first_diff(mut, sample) == "root.realized"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side},
        "clock": {"guard": "vwap_drift_identity"},
        "got": {"drift": drift},
        "exp": {"drift_abs": 5.6843418860808015e-14},
        "fills": [],
        "branch_evidence": {"mut_check": "root.realized"},
    })
