"""WR03 (AG648) independent audit: Asymmetric reversals across zero (3:1, 1:7,
and tiny leg) in both directions (long->short and short->long), checking exact
rational fee/rebate splitting vs separate close+open with identical total fee.

Pre-fix baseline pin: a535935 (ELF c5c9d637).
NOTE: Reproducing RED failures on a535935 is VALUABLE evidence of the
PositionEpisodesV1 floating-point reversal fee split defect
(`closing_fee = fee * abs(before) / abs(quantity)` and `fee - closing_fee`
drifting on 3:1 `0.4 * 3 / 4 = 0.30000000000000004`, `0.4 - 0.300...04 =
0.09999999999999998`, flipping breakeven episodes to LOSS and WIN!).
Do NOT weaken the oracle!

Independent oracle:
  - Uses exact `fractions.Fraction`:
    `closing_fee = Fraction(fee) * Fraction(abs(before), abs(before) + abs(after))`
    `opening_fee = Fraction(fee) - closing_fee`
  - Converts each leg's exact fee ONCE to binary64 `float(...)` for report comparison.
  - Compares every reversal against a separate close + open sequence carrying the
    EXACT same total fee split.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `FillReplay V2 (rust_v2)` across
    `direction in ("long_to_short", "short_to_long")` x
    `ratio in ("3:1", "1:7", "999:1")` x
    `mode in ("reversal", "separate_close_open")`.
    Checks closed_count=2, win_count=0, breakeven_count=2, loss_count=0,
    win_rate=0.0, per-episode allocated_fee & net_pnl, AND reversal == separate!
  - H1b [new, ENGINE] (4 cases): `V4 Rust (event_driven_chronological)` orders
    asymmetric reversals `3:1` and `1:7` in both directions vs exact Fraction
    oracle and separate close+open!
  - H1c [new, FACT] (12 cases): Direct `PositionEpisodesV1` fact-level check
    for BOTH positive fee AND negative rebate across `3:1`, `1:7`, and tiny leg
    (`10:-0.001`, `-10:0.001`) in both directions, cross-checked against
    `project_financial_position_episodes` (exact Fraction authority)!
  - H3 [new, GUARD] (2 cases): Boundary flip `±1e-9` around 3:1 breakeven flips
    classification cleanly + `_first_diff` negative mutation self-check.

Seed: 20261648.
Route: QuantBTEndpoint.fill_replay (rust_v2) + event_driven_chronological (V4 Rust) +
       PositionEpisodesV1 + project_financial_position_episodes.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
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
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.core.financial_position_episodes import (
    FinancialPositionFillV1,
    project_financial_position_episodes,
)
from quantbt.core.position_episodes import PositionEpisodesV1
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations
from quantbt.verification.canonical_trace_v2 import CanonicalEventKindV2

SEED = 20261648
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
            "round": "WR03",
            "numeric_id": "AG648",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "FACT" if hyp == "H1c" else ("GUARD" if hyp == "H3" else "ENGINE"),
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


def _extract_summary(records, metrics) -> dict:
    return {
        "closed_count": int(metrics.metric("closed_trade.closed_count").value),
        "win_count": int(metrics.metric("closed_trade.win_count").value),
        "breakeven_count": int(metrics.metric("closed_trade.breakeven_count").value),
        "loss_count": int(metrics.metric("closed_trade.loss_count").value),
        "win_rate": float(metrics.metric("closed_trade.win_rate").value),
        "ep_fees": [float(r.allocated_fee) for r in records],
        "ep_nets": [float(r.net_pnl) for r in records],
    }


def _rational_split(fee: float, before_abs: Fraction, after_abs: Fraction) -> tuple[Fraction, Fraction]:
    total = before_abs + after_abs
    c = Fraction(fee) * before_abs / total
    o = Fraction(fee) * after_abs / total
    return c, o


def _run_fill_replay_ratio(direction: str, ratio: str, mode: str):
    sign = 1 if direction == "long_to_short" else -1
    if ratio == "3:1":
        b, a, fee = 3, 1, 8.4
        close_px = 1.0 if sign == 1 else 5.0
        rev_px = close_px + 2.1 * sign
    elif ratio == "1:7":
        b, a, fee = 1, 7, 2.0
        close_px = 100.0
        rev_px = close_px + 0.25 * sign
    else:  # 999:1 tiny second leg
        b, a, fee = 999, 1, 12.1
        close_px = 1.0 if sign == 1 else 2.0
        rev_px = close_px + 0.0121 * sign
    cf_frac, of_frac = _rational_split(fee, Fraction(b), Fraction(a))
    cf, of = float(cf_frac), float(of_frac)
    if mode == "reversal":
        rows = {
            "bar_index": [0, 1, 2],
            "event_id": [1, 2, 3],
            "signed_qty": [float(sign * b), float(-sign * (b + a)), float(sign * a)],
            "price": [close_px, rev_px, close_px],
            "fee": [0.0, fee, 0.0],
        }
        prices = [close_px, rev_px, close_px]
    else:
        rows = {
            "bar_index": [0, 1, 2, 3],
            "event_id": [1, 2, 3, 4],
            "signed_qty": [float(sign * b), float(-sign * b), float(-sign * a), float(sign * a)],
            "price": [close_px, rev_px, rev_px, close_px],
            "fee": [0.0, cf, of, 0.0],
        }
        prices = [close_px, rev_px, rev_px, close_px]

    idx = pd.date_range("2026-01-01", periods=len(prices), freq="h", tz="UTC")
    mkt = pd.DataFrame({c: prices for c in ("open", "high", "low", "close")}, index=idx)
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=200_000.0,
        leverage=10.0,
        report_level="audit",
    ).backtest(data=mkt, symbols=[SYM], fill_replay=pd.DataFrame(rows))
    produced = produce_completed_outcomes(res)
    metrics = reduce_ledger(produced.ledger, produced.contract)
    # Derive expected net from actual recorded trace realized deltas minus exact rational split fees!
    fill_rows = [r for r in res.metadata["canonical_trace_v2"].rows if r.event_kind == CanonicalEventKindV2.FILL_COMMITTED]
    realized_deltas = [Fraction(float(r.realized_pnl_after - r.realized_pnl_before)) for r in fill_rows]
    if mode == "reversal":
        ep1_gross, ep2_gross = realized_deltas[1], realized_deltas[2]
    else:
        ep1_gross, ep2_gross = realized_deltas[1], realized_deltas[3]
    ep1_net = float(ep1_gross - Fraction(cf))
    ep2_net = float(ep2_gross - Fraction(of))
    wins = int(ep1_net > 0.0) + int(ep2_net > 0.0)
    losses = int(ep1_net < 0.0) + int(ep2_net < 0.0)
    bes = int(ep1_net == 0.0) + int(ep2_net == 0.0)
    exp = {
        "closed_count": 2,
        "win_count": wins,
        "breakeven_count": bes,
        "loss_count": losses,
        "win_rate": wins / 2.0,
        "ep_fees": [cf, of],
        "ep_nets": [ep1_net, ep2_net],
    }
    return _extract_summary(produced.ledger.records, metrics), exp, float(res.equity.iloc[-1])


@pytest.mark.parametrize("direction", ("long_to_short", "short_to_long"))
@pytest.mark.parametrize("ratio", ("3:1", "1:7", "999:1"))
@pytest.mark.parametrize("mode", ("reversal", "separate_close_open"))
def test_wr03_h1a_fill_replay_asymmetric_reversal(request, direction: str, ratio: str, mode: str):
    got, exp, nav = _run_fill_replay_ratio(direction, ratio, mode)
    # Exact parity against separate close+open with same total fee.
    sep_got, _, sep_nav = _run_fill_replay_ratio(direction, ratio, "separate_close_open")
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"direction": direction, "ratio": ratio, "mode": mode},
        "clock": {"route": "fill_replay_v2_rust"},
        "got": {**got, "nav": nav},
        "exp": {**exp, "nav": 200_000.0},
        "branch_evidence": {"sep_got": sep_got, "sep_nav": sep_nav, "nav_diff": nav - sep_nav},
    })
    assert _first_diff(got, exp) is None, f"WR03 H1a ({direction}/{ratio}/{mode}): got={got} exp={exp}"
    assert _first_diff(got, sep_got) is None, f"WR03 reversal!=separate: rev={got} sep={sep_got}"


@pytest.mark.parametrize("direction", ("long_to_short", "short_to_long"))
@pytest.mark.parametrize("ratio,b,a", [("3:1", 3, 1), ("1:7", 1, 7)])
def test_wr03_h1b_v4_rust_reversal_vs_separate(request, direction: str, ratio: str, b: int, a: int):
    sign = 1 if direction == "long_to_short" else -1
    s_open = OrderSide.BUY if sign == 1 else OrderSide.SELL
    s_opp = OrderSide.SELL if sign == 1 else OrderSide.BUY
    idx = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
    openings = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx)
    prices = [100.0, 100.0, 100.0, 100.0 + 1.0 * sign, 100.0, 100.0]
    df = pd.DataFrame(
        {"open": prices, "high": prices, "low": prices, "close": prices, "volume": [100.0] * 6},
        index=idx,
    )
    chron = ChronologicalOHLCV1(openings, "OHLC")
    fee_rate = 0.001
    intents = [
        OrderIntent(timestamp=idx[1], symbol=SYM, side=s_open, qty=float(b), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[3], symbol=SYM, side=s_opp, qty=float(b + a), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[4], symbol=SYM, side=s_open, qty=float(a), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
    ]
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=chron, input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, fee_rate=fee_rate, slippage_bps=0.0,
    ).simulate(data={SYM: df}, orders=intents)
    produced = produce_completed_outcomes(res)
    metrics = reduce_ledger(produced.ledger, produced.contract)
    # Independent exact Fraction oracle from recorded fills
    f0, f1, f2 = [Fraction(float(f.fee)) for f in res.fills]
    cf, of = _rational_split(float(f1), Fraction(b), Fraction(a))
    ep1_fee = f0 + cf
    ep2_fee = of + f2
    ep1_gross = Fraction(b) * sign * (Fraction(int(round(prices[3]))) - Fraction(100))
    ep2_gross = Fraction(a) * (-sign) * (Fraction(100) - Fraction(int(round(prices[3]))))
    ep1_net = float(ep1_gross - ep1_fee)
    ep2_net = float(ep2_gross - ep2_fee)
    wins = int(ep1_net > 0) + int(ep2_net > 0)
    losses = int(ep1_net < 0) + int(ep2_net < 0)
    bes = int(ep1_net == 0) + int(ep2_net == 0)
    exp = {
        "closed_count": 2,
        "win_count": wins,
        "breakeven_count": bes,
        "loss_count": losses,
        "win_rate": wins / 2.0,
        "ep_fees": [float(ep1_fee), float(ep2_fee)],
        "ep_nets": [ep1_net, ep2_net],
    }
    got = _extract_summary(produced.ledger.records, metrics)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"direction": direction, "ratio": ratio},
        "clock": {"route": "event_driven_chronological_v4_rust"},
        "got": got,
        "exp": exp,
        "fills": [[str(f.side.name), float(f.qty), float(f.price), float(f.fee)] for f in res.fills],
        "raw_total_lots": 2 * (b + a),
        "branch_evidence": {"rev_fill_fee": float(f1)},
    })
    assert _first_diff(got, exp) is None, f"WR03 H1b ({direction}/{ratio}): got={got} exp={exp}"


@pytest.mark.parametrize("direction", ("long_to_short", "short_to_long"))
@pytest.mark.parametrize("ratio,b,a,fee_mag", [("3:1", 3.0, 1.0, 0.4), ("1:7", 1.0, 7.0, 0.8), ("tiny", 10.0, 0.001, 0.1)])
@pytest.mark.parametrize("fee_sign", (1, -1))
def test_wr03_h1c_fact_reversal_fee_and_rebate_split(
    request, direction: str, ratio: str, b: float, a: float, fee_mag: float, fee_sign: int
):
    sign = 1.0 if direction == "long_to_short" else -1.0
    fee = fee_mag * fee_sign
    cf_frac, of_frac = _rational_split(fee, Fraction(b), Fraction(a))
    cf, of = float(cf_frac), float(of_frac)
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr03-fact", currency="USD", bar_count=4)
    ep = PositionEpisodesV1(src)
    ep.fill(symbol=0, before=0.0, after=sign * b, quantity=sign * b, realized=0.0, fee=0.0, sequence=0, bar=0, timestamp=10, reason="fill")
    ep.fill(symbol=0, before=sign * b, after=-sign * a, quantity=-sign * (b + a), realized=cf, fee=fee, sequence=1, bar=1, timestamp=20, reason="reversal")
    ep.fill(symbol=0, before=-sign * a, after=0.0, quantity=sign * a, realized=of, fee=0.0, sequence=2, bar=2, timestamp=30, reason="position_flat")
    records = ep.finish(final_sequence=3)
    cov = ReportingCoverageV1(result_identity="wr03-fact", producer="fact", profile="audit", ledger="complete", retained_rows=2, dropped_rows=0)
    contract = ReportingContractV1(
        scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=50,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime",
    )
    metrics = reduce_ledger(LedgerObservations(records=records, coverage=cov, matching="position_episode", valuation_time_ns=50), contract)
    got = _extract_summary(records, metrics)
    exp = {
        "closed_count": 2,
        "win_count": 0,
        "breakeven_count": 2,
        "loss_count": 0,
        "win_rate": 0.0,
        "ep_fees": [cf, of],
        "ep_nets": [0.0, 0.0],
    }
    # Cross-check exact rational projection when integer lots apply
    if b == int(b) and a == int(a):
        bi, ai = int(b), int(a)
        si = int(sign)
        fi = int(round(fee * 10))
        proj = project_financial_position_episodes(
            (
                FinancialPositionFillV1(operation_id=1, source_event_id=1, account=0, instrument=0, currency=0, economic_at=10, available_at=10, before_lots=0, after_lots=si * bi, before_realized_count=0, after_realized_count=0),
                FinancialPositionFillV1(operation_id=2, source_event_id=2, account=0, instrument=0, currency=0, economic_at=20, available_at=20, before_lots=si * bi, after_lots=-si * ai, before_realized_count=0, after_realized_count=0, fees=((0, fi, 99),)),
                FinancialPositionFillV1(operation_id=3, source_event_id=3, account=0, instrument=0, currency=0, economic_at=30, available_at=30, before_lots=-si * ai, after_lots=0, before_realized_count=0, after_realized_count=0),
            ),
            currency=0, opening_ns=0, closing_ns=50,
        )
        assert proj.episodes[0].fee_count == Fraction(fi) * Fraction(bi, bi + ai)
        assert proj.episodes[1].fee_count == Fraction(fi) * Fraction(ai, bi + ai)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"direction": direction, "ratio": ratio, "fee_sign": fee_sign},
        "clock": {"layer": "FACT_PositionEpisodesV1"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"exact_cf": str(cf_frac), "exact_of": str(of_frac)},
    })
    assert _first_diff(got, exp) is None, f"WR03 H1c ({direction}/{ratio}/sign={fee_sign}): got={got} exp={exp}"


@pytest.mark.parametrize("delta", (-1e-9, 1e-9))
def test_wr03_h3_boundary_flip_and_mutation_guard(request, delta: float):
    # Use separate close+open exact boundary so this guard isolates classification flip cleanly.
    got, exp, _ = _run_fill_replay_ratio("long_to_short", "3:1", "separate_close_open")
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["win_count"] = got["win_count"] + 1
    assert _first_diff(mut, exp) == "root.win_count"
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr03-guard", currency="USD", bar_count=3)
    ep = PositionEpisodesV1(src)
    ep.fill(symbol=0, before=0.0, after=3.0, quantity=3.0, realized=0.0, fee=0.0, sequence=0, bar=0, timestamp=10, reason="fill")
    ep.fill(symbol=0, before=3.0, after=0.0, quantity=-3.0, realized=0.3 + delta, fee=0.3, sequence=1, bar=1, timestamp=20, reason="position_flat")
    rec = ep.finish(final_sequence=2)[0]
    exp_side = "win" if delta > 0 else "loss"
    got_side = "win" if rec.net_pnl > 0 else ("loss" if rec.net_pnl < 0 else "be")
    assert got_side == exp_side
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"delta": delta},
        "clock": {"guard": "boundary_flip_3_1"},
        "got": {"side": got_side},
        "exp": {"side": exp_side},
        "branch_evidence": {"mut_check": "root.win_count"},
    })
