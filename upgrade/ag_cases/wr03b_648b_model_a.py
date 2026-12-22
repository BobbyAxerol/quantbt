"""WR03-B independent audit: Compare THREE candidate rounding contracts
(Model A vs Model B vs Model C) on V4 Rust `3:1` and `1:7` reversals,
boundary flips vs separate close+open, AND fixed-entry-price separation
isolating cost basis (`fee_rate=0`) from fee allocation (constant price `100.0`).

Models compared:
  - Model A: Exact `Fraction` sum per component (`gross`, `allocated_fee`,
    `allocated_funding_cost`), round each component once to binary64, then
    `net_pnl = float(Fraction(gross_r) - Fraction(fee_r) - Fraction(fund_r))`.
  - Model B: Single rounding at the very end from exact unrounded rational
    totals `float(gross_exact - fee_exact - fund_exact)`.
  - Model C: Round EACH allocated reversal fee piece FIRST (`cf_r = float(cf)`,
    `of_r = float(of)`), then sum per component in `Fraction`, round each
    component once, then derive `net_pnl` from the recorded rounded fields!

Pre-fix baseline pin: a535935 (ELF c5c9d637).
NOTE: Preserves original `r648/` fixture untouched. See
`rounding_contract_proposal.md` in this attempt dir.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): V4 Rust (`orders`) `3:1` and `1:7` in both
    directions (`long_to_short`, `short_to_long`), recording actual fill fees
    (incl. `short_to_long 1:7` `[0.1, 0.792, 0.7000000000000001]`), Model A/B/C
    outputs, and pairwise diffs; asserts Model A on `PositionEpisodesV1`.
  - H1b [new, FACT] (4 cases): Direct `PositionEpisodesV1` boundary flips on
    `3:1` and `1:7` (`reversal` vs `separate`), logging A/B/C and asserting Model A.
  - H1c [new, ENGINE] (8 cases): Fixed-entry-price separation:
    - `cost_basis_only_zero_fee`: fixed entry `100.0`, exit `100.0 + sign`,
      reopen/exit `100.0`, `fee_rate=0.0` (isolates cost basis / gross PnL).
    - `fee_only_flat_price`: constant price `100.0` across all 6 bars
      (`gross == [0.0, 0.0]`), `fee_rate=0.001` (isolates fee allocation).
  - H3 [new, GUARD] (2 cases): Proof that V4 `long_to_short 3:1` separates
    `A==C != B` and `short_to_long 1:7` separates `A==B != C` + `_first_diff`
    negative mutation self-check.

Seed: 202616482.
Route: event_driven_chronological (V4 Rust orders) + PositionEpisodesV1.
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
from quantbt.core.position_episodes import PositionEpisodesV1
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations

SEED = 202616482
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
            "round": "WR03-B",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "FACT" if hyp == "H1b" else ("GUARD" if hyp == "H3" else "ENGINE"),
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


def _eval_models_abc(
    g1: Fraction, g2: Fraction,
    f0: Fraction, f1: Fraction, f2: Fraction,
    b: int, a: int,
) -> dict:
    cf = f1 * Fraction(b, b + a)
    of = f1 * Fraction(a, b + a)
    # Model A: exact Fraction sum per component, round each component once, net from recorded fields
    fee1_a, fee2_a = float(f0 + cf), float(of + f2)
    net1_a = float(Fraction(float(g1)) - Fraction(fee1_a))
    net2_a = float(Fraction(float(g2)) - Fraction(fee2_a))
    # Model B: single rounding at end from exact unrounded rational totals
    net1_b = float(g1 - (f0 + cf))
    net2_b = float(g2 - (of + f2))
    # Model C: round EACH allocated reversal fee piece FIRST, then exact sum per component, net from recorded fields
    cf_r, of_r = float(cf), float(of)
    fee1_c, fee2_c = float(f0 + Fraction(cf_r)), float(Fraction(of_r) + f2)
    net1_c = float(Fraction(float(g1)) - Fraction(fee1_c))
    net2_c = float(Fraction(float(g2)) - Fraction(fee2_c))
    return {
        "model_a": {"fees": [fee1_a, fee2_a], "nets": [net1_a, net2_a]},
        "model_b": {"nets": [net1_b, net2_b]},
        "model_c": {"cf_r": cf_r, "of_r": of_r, "fees": [fee1_c, fee2_c], "nets": [net1_c, net2_c]},
        "a_eq_b": [net1_a, net2_a] == [net1_b, net2_b],
        "a_eq_c": ([fee1_a, fee2_a] == [fee1_c, fee2_c]) and ([net1_a, net2_a] == [net1_c, net2_c]),
        "b_eq_c": [net1_b, net2_b] == [net1_c, net2_c],
    }


def _run_v4(direction: str, b: int, a: int, *, prices: list[float], fee_rate: float):
    sign = 1 if direction == "long_to_short" else -1
    s_open = OrderSide.BUY if sign == 1 else OrderSide.SELL
    s_opp = OrderSide.SELL if sign == 1 else OrderSide.BUY
    idx = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
    openings = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx)
    df = pd.DataFrame({"open": prices, "high": prices, "low": prices, "close": prices, "volume": [100.0] * 6}, index=idx)
    intents = [
        OrderIntent(timestamp=idx[1], symbol=SYM, side=s_open, qty=float(b), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[3], symbol=SYM, side=s_opp, qty=float(b + a), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[4], symbol=SYM, side=s_open, qty=float(a), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
    ]
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(openings, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, fee_rate=fee_rate, slippage_bps=0.0,
    ).simulate(data={SYM: df}, orders=intents)
    return res, produce_completed_outcomes(res), sign


@pytest.mark.parametrize("direction", ("long_to_short", "short_to_long"))
@pytest.mark.parametrize("ratio,b,a", [("3:1", 3, 1), ("1:7", 1, 7)])
def test_wr03b_h1a_v4_model_a_b_c(request, direction: str, ratio: str, b: int, a: int):
    sign = 1 if direction == "long_to_short" else -1
    prices = [100.0, 100.0, 100.0, 100.0 + 1.0 * sign, 100.0, 100.0]
    res, produced, sign = _run_v4(direction, b, a, prices=prices, fee_rate=0.001)
    f0, f1, f2 = [Fraction(float(f.fee)) for f in res.fills]
    g1 = Fraction(b) * sign * (Fraction(int(round(prices[3]))) - Fraction(100))
    g2 = Fraction(a) * (-sign) * (Fraction(100) - Fraction(int(round(prices[3]))))
    models = _eval_models_abc(g1, g2, f0, f1, f2, b, a)
    recs = produced.ledger.records
    got = {"fees": [float(r.allocated_fee) for r in recs], "nets": [float(r.net_pnl) for r in recs]}
    exp_a = models["model_a"]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"direction": direction, "ratio": ratio},
        "clock": {"route": "event_driven_chronological_v4_rust"},
        "got": got,
        "exp": exp_a,
        "fills": [[str(f.side.name), float(f.qty), float(f.price), float(f.fee)] for f in res.fills],
        "branch_evidence": {
            **models,
            "got_eq_a": got == exp_a,
            "got_eq_c": got == {"fees": models["model_c"]["fees"], "nets": models["model_c"]["nets"]},
        },
    })
    assert _first_diff(got, exp_a) is None, f"WR03-B H1a ({direction}/{ratio}): got={got} A={exp_a} B={models['model_b']} C={models['model_c']}"


@pytest.mark.parametrize("ratio,b,a,f0,f_rev,g1", [
    ("3:1", 3.0, 1.0, 0.3, 0.404, 0.603),
    ("1:7", 1.0, 7.0, 0.0, 1.592, 0.199),
])
@pytest.mark.parametrize("mode", ("reversal", "separate"))
def test_wr03b_h1b_boundary_model_a_b_c_vs_separate(request, ratio: str, b: float, a: float, f0: float, f_rev: float, g1: float, mode: str):
    models = _eval_models_abc(Fraction(g1), Fraction(float(Fraction(f_rev) * Fraction(int(a), int(b + a)))), Fraction(f0), Fraction(f_rev), Fraction(0), int(b), int(a))
    cf_frac = Fraction(f_rev) * Fraction(int(b), int(b + a))
    of_frac = Fraction(f_rev) * Fraction(int(a), int(b + a))
    fee1_a, fee2_a = models["model_a"]["fees"]
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr03b-fact", currency="USD", bar_count=5)
    ep = PositionEpisodesV1(src)
    if mode == "reversal":
        ep.fill(symbol=0, before=0.0, after=b, quantity=b, realized=0.0, fee=f0, sequence=0, bar=0, timestamp=10, reason="fill")
        ep.fill(symbol=0, before=b, after=-a, quantity=-(b + a), realized=g1, fee=f_rev, sequence=1, bar=1, timestamp=20, reason="reversal")
        ep.fill(symbol=0, before=-a, after=0.0, quantity=a, realized=fee2_a, fee=0.0, sequence=2, bar=2, timestamp=30, reason="position_flat")
    else:
        ep.fill(symbol=0, before=0.0, after=b, quantity=b, realized=0.0, fee=f0, sequence=0, bar=0, timestamp=10, reason="fill")
        ep.fill(symbol=0, before=b, after=0.0, quantity=-b, realized=g1, fee=float(cf_frac), sequence=1, bar=1, timestamp=20, reason="position_flat")
        ep.fill(symbol=0, before=0.0, after=-a, quantity=-a, realized=0.0, fee=float(of_frac), sequence=2, bar=1, timestamp=21, reason="fill")
        ep.fill(symbol=0, before=-a, after=0.0, quantity=a, realized=fee2_a, fee=0.0, sequence=3, bar=2, timestamp=30, reason="position_flat")
    records = ep.finish(final_sequence=4)
    cov = ReportingCoverageV1(result_identity="wr03b-fact", producer="fact", profile="audit", ledger="complete", retained_rows=2, dropped_rows=0)
    contract = ReportingContractV1(scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=50, sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime")
    m = reduce_ledger(LedgerObservations(records=records, coverage=cov, matching="position_episode", valuation_time_ns=50), contract)
    got = {"ep_fees": [float(r.allocated_fee) for r in records], "ep_nets": [float(r.net_pnl) for r in records], "be": int(m.metric("closed_trade.breakeven_count").value)}
    exp_a = {"ep_fees": [fee1_a, fee2_a], "ep_nets": [float(Fraction(g1) - Fraction(fee1_a)), 0.0], "be": 2 if g1 == fee1_a else 1}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"ratio": ratio, "mode": mode},
        "clock": {"layer": "FACT_PositionEpisodesV1"},
        "got": got,
        "exp": exp_a,
        "branch_evidence": models,
    })
    assert _first_diff(got, exp_a) is None, f"WR03-B H1b ({ratio}/{mode}): got={got} A={exp_a}"


@pytest.mark.parametrize("direction", ("long_to_short", "short_to_long"))
@pytest.mark.parametrize("ratio,b,a", [("3:1", 3, 1), ("1:7", 1, 7)])
@pytest.mark.parametrize("isolation", ("cost_basis_only_zero_fee", "fee_only_flat_price"))
def test_wr03b_h1c_fixed_entry_separate_cost_basis_and_fee(request, direction: str, ratio: str, b: int, a: int, isolation: str):
    sign = 1 if direction == "long_to_short" else -1
    if isolation == "cost_basis_only_zero_fee":
        prices = [100.0, 100.0, 100.0, 100.0 + 1.0 * sign, 100.0, 100.0]
        fee_rate = 0.0
    else:
        prices = [100.0] * 6
        fee_rate = 0.001
    res, produced, sign = _run_v4(direction, b, a, prices=prices, fee_rate=fee_rate)
    f0, f1, f2 = [Fraction(float(f.fee)) for f in res.fills]
    px_rev = Fraction(int(round(prices[3])))
    g1 = Fraction(b) * sign * (px_rev - Fraction(100))
    g2 = Fraction(a) * (-sign) * (Fraction(100) - px_rev)
    models = _eval_models_abc(g1, g2, f0, f1, f2, b, a)
    recs = produced.ledger.records
    got = {"gross": [float(r.gross_pnl) for r in recs], "fees": [float(r.allocated_fee) for r in recs], "nets": [float(r.net_pnl) for r in recs]}
    exp_a = {"gross": [float(g1), float(g2)], "fees": models["model_a"]["fees"], "nets": models["model_a"]["nets"]}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"direction": direction, "ratio": ratio, "isolation": isolation},
        "clock": {"route": "event_driven_chronological_v4_rust"},
        "got": got,
        "exp": exp_a,
        "fills": [[str(f.side.name), float(f.qty), float(f.price), float(f.fee)] for f in res.fills],
        "branch_evidence": models,
    })
    assert _first_diff(got, exp_a) is None, f"WR03-B H1c ({direction}/{ratio}/{isolation}): got={got} A={exp_a} C={models['model_c']}"


@pytest.mark.parametrize("case", ("long_3to1_separates_B", "short_1to7_separates_C"))
def test_wr03b_h3_model_abc_separation_and_mutation_guard(request, case: str):
    if case == "long_3to1_separates_B":
        m = _eval_models_abc(Fraction(3), Fraction(1), Fraction(0.3), Fraction(0.404), Fraction(0.1), 3, 1)
        assert m["a_eq_c"] is True and m["a_eq_b"] is False
    else:
        m = _eval_models_abc(Fraction(1), Fraction(7), Fraction(0.1), Fraction(0.792), Fraction(0.7000000000000001), 1, 7)
        assert m["a_eq_b"] is True and m["a_eq_c"] is False
    sample = {"net_a": m["model_a"]["nets"][0]}
    mut = deepcopy(sample)
    mut["net_a"] = mut["net_a"] + 1e-12
    assert _first_diff(mut, sample) == "root.net_a"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"case": case},
        "clock": {"guard": "model_abc_separation"},
        "got": {"a_eq_b": m["a_eq_b"], "a_eq_c": m["a_eq_c"], "b_eq_c": m["b_eq_c"]},
        "exp": {"a_eq_b": case != "long_3to1_separates_B", "a_eq_c": case == "long_3to1_separates_B", "b_eq_c": False},
        "branch_evidence": {"mut_check": "root.net_a", **m},
    })
