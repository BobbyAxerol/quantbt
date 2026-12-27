"""WR03-C independent audit: Model C Contract V1 (round EACH allocated reversal
fee piece individually as 2 separate postings `cf_r = float(cf)`, `of_r = float(of)`,
sum each component in exact `Fraction`, round component once, then derive
`net_pnl = float(Fraction(gross_r) - Fraction(fee_r) - Fraction(funding_r))`).

Distinguishes Model A vs Model C on V4 `3:1` flat-price fee-only and `1:7`
`short_to_long`, includes funding postings (`10 x 0.01`), tests exact threshold
closing (`below_1ulp`, `exact_model_c`, `above_1ulp`), and verifies Model A vs
Model C threshold flips! Preserves all old seals (`r648`, `r648b`).

Pre-fix baseline pin: a535935 (ELF c5c9d637).

Hypotheses:
  - H1a [new, ENGINE] (8 cases): V4 Rust `direction in ("long_to_short", "short_to_long")`
    x `ratio in ("3:1", "1:7")` x `price_mode in ("combined", "flat_100")`,
    asserting Model C (`fees_c`, `nets_c`) and logging Model A & `a_eq_c`.
  - H1b [new, FACT] (6 cases): Direct `PositionEpisodesV1` with gross + fee +
    funding (`10 x 0.01`, exact `funding_r = 0.1`), `ratio in ("3:1", "1:7")` x
    `step in ("below_1ulp", "exact_model_c", "above_1ulp")` right at threshold!
  - H1c [new, FACT] (4 cases): Explicit Model A vs Model C threshold flip on
    `PositionEpisodesV1` (`3to1_flat_fee` and `1to7_short_to_long` x
    `model_c_be` vs `model_a_be`).
  - H2 [new, FACT] (2 cases): Separate close+open with rounded `cf_r`, `of_r`
    postings matches Model C reversal bit-for-bit (`3:1` and `1:7`).
  - H3 [new, GUARD] (2 cases): Proof guard separating Model A vs Model C on
    `3:1 flat_100` and `1:7 short_to_long` + `_first_diff` negative mutation check.

Seed: 202616483.
Route: event_driven_chronological (V4 Rust orders) + PositionEpisodesV1.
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
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.core.position_episodes import PositionEpisodesV1
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations

SEED = 202616483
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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "WR03-C",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "FACT" if hyp in ("H1b", "H1c", "H2") else ("GUARD" if hyp == "H3" else "ENGINE"),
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


def _model_c_and_a(
    g1: Fraction, g2: Fraction,
    f0: Fraction, f1: Fraction, f2: Fraction,
    b: int, a: int,
    fund1: Fraction = Fraction(0), fund2: Fraction = Fraction(0),
) -> dict:
    cf = f1 * Fraction(b, b + a)
    of = f1 * Fraction(a, b + a)
    cf_r, of_r = float(cf), float(of)
    # Model C (Contract V1): round each split fee piece as a separate posting
    fee1_c = float(f0 + Fraction(cf_r))
    fee2_c = float(Fraction(of_r) + f2)
    g1_r, g2_r = float(g1), float(g2)
    fd1_r, fd2_r = float(fund1), float(fund2)
    net1_c = float(Fraction(g1_r) - Fraction(fee1_c) - Fraction(fd1_r))
    net2_c = float(Fraction(g2_r) - Fraction(fee2_c) - Fraction(fd2_r))
    # Model A (for comparison)
    fee1_a = float(f0 + cf)
    fee2_a = float(of + f2)
    net1_a = float(Fraction(g1_r) - Fraction(fee1_a) - Fraction(fd1_r))
    net2_a = float(Fraction(g2_r) - Fraction(fee2_a) - Fraction(fd2_r))
    return {
        "cf_r": cf_r, "of_r": of_r,
        "model_c": {"fees": [fee1_c, fee2_c], "nets": [net1_c, net2_c]},
        "model_a": {"fees": [fee1_a, fee2_a], "nets": [net1_a, net2_a]},
        "a_eq_c": ([fee1_a, fee2_a] == [fee1_c, fee2_c]) and ([net1_a, net2_a] == [net1_c, net2_c]),
    }


def _reduce_records(records):
    cov = ReportingCoverageV1(result_identity="wr03c-fact", producer="fact", profile="audit", ledger="complete", retained_rows=len(records), dropped_rows=0)
    contract = ReportingContractV1(scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=100, sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime")
    return reduce_ledger(LedgerObservations(records=records, coverage=cov, matching="position_episode", valuation_time_ns=100), contract)


@pytest.mark.parametrize("direction", ("long_to_short", "short_to_long"))
@pytest.mark.parametrize("ratio,b,a", [("3:1", 3, 1), ("1:7", 1, 7)])
@pytest.mark.parametrize("price_mode", ("combined", "flat_100"))
def test_wr03c_h1a_v4_model_c_vs_a(request, direction: str, ratio: str, b: int, a: int, price_mode: str):
    sign = 1 if direction == "long_to_short" else -1
    s_open = OrderSide.BUY if sign == 1 else OrderSide.SELL
    s_opp = OrderSide.SELL if sign == 1 else OrderSide.BUY
    idx = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
    openings = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx)
    prices = [100.0] * 6 if price_mode == "flat_100" else [100.0, 100.0, 100.0, 100.0 + 1.0 * sign, 100.0, 100.0]
    df = pd.DataFrame({"open": prices, "high": prices, "low": prices, "close": prices, "volume": [100.0] * 6}, index=idx)
    intents = [
        OrderIntent(timestamp=idx[1], symbol=SYM, side=s_open, qty=float(b), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[3], symbol=SYM, side=s_opp, qty=float(b + a), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[4], symbol=SYM, side=s_open, qty=float(a), order_type=OrderType.MARKET, tif=TimeInForce.GTC),
    ]
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(openings, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, fee_rate=0.001, slippage_bps=0.0,
    ).simulate(data={SYM: df}, orders=intents)
    produced = produce_completed_outcomes(res)
    f0, f1, f2 = [Fraction(float(f.fee)) for f in res.fills]
    px_rev = Fraction(int(round(prices[3])))
    g1 = Fraction(b) * sign * (px_rev - Fraction(100))
    g2 = Fraction(a) * (-sign) * (Fraction(100) - px_rev)
    cmp_res = _model_c_and_a(g1, g2, f0, f1, f2, b, a)
    recs = produced.ledger.records
    got = {"fees": [float(r.allocated_fee) for r in recs], "nets": [float(r.net_pnl) for r in recs]}
    exp = cmp_res["model_c"]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"direction": direction, "ratio": ratio, "price_mode": price_mode},
        "clock": {"route": "event_driven_chronological_v4_rust"},
        "got": got,
        "exp": exp,
        "fills": [[str(f.side.name), float(f.qty), float(f.price), float(f.fee)] for f in res.fills],
        "branch_evidence": {**cmp_res, "got_eq_c": got == exp, "got_eq_a": got == cmp_res["model_a"]},
    })
    assert _first_diff(got, exp) is None, f"WR03-C H1a ({direction}/{ratio}/{price_mode}): got={got} C={exp} A={cmp_res['model_a']}"


@pytest.mark.parametrize("ratio,b,a,f0,f_rev,f2", [
    ("3:1", 3.0, 1.0, 0.3, 0.4, 0.1),
    ("1:7", 1.0, 7.0, 0.1, 0.792, 0.7000000000000001),
])
@pytest.mark.parametrize("step", ("below_1ulp", "exact_model_c", "above_1ulp"))
def test_wr03c_h1b_model_c_with_funding_threshold(request, ratio: str, b: float, a: float, f0: float, f_rev: float, f2: float, step: str):
    cmp_res = _model_c_and_a(Fraction(0), Fraction(0), Fraction(f0), Fraction(f_rev), Fraction(f2), int(b), int(a))
    # Episode 1 gets 10 x 0.01 funding postings (exact sum = 0.1; sequential float sum drifts!)
    fund_exact = float(sum((Fraction(0.01) for _ in range(10)), Fraction(0)))
    fee1_c, fee2_c = cmp_res["model_c"]["fees"]
    base_g1 = float(Fraction(fee1_c) + Fraction(fund_exact))
    g1 = math.nextafter(base_g1, 0.0) if step == "below_1ulp" else (math.nextafter(base_g1, base_g1 + 1.0) if step == "above_1ulp" else base_g1)
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr03c-fact", currency="USD", bar_count=15)
    ep = PositionEpisodesV1(src)
    ep.fill(symbol=0, before=0.0, after=b, quantity=b, realized=0.0, fee=f0, sequence=0, bar=0, timestamp=10, reason="fill")
    for k in range(10):
        ep.funding(symbol=0, position=b, cost=0.01)
    ep.fill(symbol=0, before=b, after=-a, quantity=-(b + a), realized=g1, fee=f_rev, sequence=11, bar=2, timestamp=30, reason="reversal")
    ep.fill(symbol=0, before=-a, after=0.0, quantity=a, realized=fee2_c, fee=f2, sequence=12, bar=3, timestamp=40, reason="position_flat")
    records = ep.finish(final_sequence=13)
    m = _reduce_records(records)
    exp_net1 = float(Fraction(g1) - Fraction(fee1_c) - Fraction(fund_exact))
    exp_w = 1 if exp_net1 > 0 else 0
    exp_be = 1 + (1 if exp_net1 == 0 else 0)
    exp_l = 1 if exp_net1 < 0 else 0
    got = {
        "ep1_fee": float(records[0].allocated_fee),
        "ep1_fund": float(records[0].allocated_funding_cost),
        "ep1_net": float(records[0].net_pnl),
        "ep2_fee": float(records[1].allocated_fee),
        "ep2_net": float(records[1].net_pnl),
        "w": int(m.metric("closed_trade.win_count").value),
        "be": int(m.metric("closed_trade.breakeven_count").value),
        "l": int(m.metric("closed_trade.loss_count").value),
    }
    exp = {
        "ep1_fee": fee1_c,
        "ep1_fund": fund_exact,
        "ep1_net": exp_net1,
        "ep2_fee": fee2_c,
        "ep2_net": 0.0,
        "w": exp_w,
        "be": exp_be,
        "l": exp_l,
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"ratio": ratio, "step": step},
        "clock": {"layer": "FACT_PositionEpisodesV1_funding"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"base_g1": base_g1, "g1": g1, "model_a_fee1": cmp_res["model_a"]["fees"][0]},
    })
    assert _first_diff(got, exp) is None, f"WR03-C H1b ({ratio}/{step}): got={got} exp={exp}"


@pytest.mark.parametrize("case,b,a,f0,f_rev,f2,leg_idx", [
    ("3to1_flat_fee", 3.0, 1.0, 0.3, 0.4, 0.1, 0),
    ("1to7_short_to_long", 1.0, 7.0, 0.1, 0.792, 0.7000000000000001, 1),
])
@pytest.mark.parametrize("target", ("model_c_be", "model_a_be"))
def test_wr03c_h1c_model_a_vs_c_threshold_flip(request, case: str, b: float, a: float, f0: float, f_rev: float, f2: float, leg_idx: int, target: str):
    cmp_res = _model_c_and_a(Fraction(0), Fraction(0), Fraction(f0), Fraction(f_rev), Fraction(f2), int(b), int(a))
    fee_c = cmp_res["model_c"]["fees"][leg_idx]
    fee_a = cmp_res["model_a"]["fees"][leg_idx]
    assert fee_c > fee_a
    gross_leg = fee_c if target == "model_c_be" else fee_a
    g1 = gross_leg if leg_idx == 0 else cmp_res["model_c"]["fees"][0]
    g2 = gross_leg if leg_idx == 1 else cmp_res["model_c"]["fees"][1]
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr03c-flip", currency="USD", bar_count=5)
    ep = PositionEpisodesV1(src)
    ep.fill(symbol=0, before=0.0, after=b, quantity=b, realized=0.0, fee=f0, sequence=0, bar=0, timestamp=10, reason="fill")
    ep.fill(symbol=0, before=b, after=-a, quantity=-(b + a), realized=g1, fee=f_rev, sequence=1, bar=1, timestamp=20, reason="reversal")
    ep.fill(symbol=0, before=-a, after=0.0, quantity=a, realized=g2, fee=f2, sequence=2, bar=2, timestamp=30, reason="position_flat")
    recs = ep.finish(final_sequence=3)
    m = _reduce_records(recs)
    exp_net_leg = float(Fraction(gross_leg) - Fraction(fee_c))
    got = {"leg_fee": float(recs[leg_idx].allocated_fee), "leg_net": float(recs[leg_idx].net_pnl), "be": int(m.metric("closed_trade.breakeven_count").value), "loss": int(m.metric("closed_trade.loss_count").value)}
    exp = {"leg_fee": fee_c, "leg_net": exp_net_leg, "be": 2 if target == "model_c_be" else 1, "loss": 0 if target == "model_c_be" else 1}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"case": case, "target": target},
        "clock": {"layer": "FACT_threshold_flip"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"fee_c": fee_c, "fee_a": fee_a},
    })
    assert _first_diff(got, exp) is None, f"WR03-C H1c ({case}/{target}): got={got} exp={exp}"


@pytest.mark.parametrize("ratio,b,a,f0,f_rev,f2", [
    ("3:1", 3.0, 1.0, 0.3, 0.4, 0.1),
    ("1:7", 1.0, 7.0, 0.1, 0.792, 0.7000000000000001),
])
def test_wr03c_h2_separate_rounded_postings_match_model_c(request, ratio: str, b: float, a: float, f0: float, f_rev: float, f2: float):
    cmp_res = _model_c_and_a(Fraction(0), Fraction(0), Fraction(f0), Fraction(f_rev), Fraction(f2), int(b), int(a))
    cf_r, of_r = cmp_res["cf_r"], cmp_res["of_r"]
    fee1_c, fee2_c = cmp_res["model_c"]["fees"]
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr03c-sep", currency="USD", bar_count=5)
    ep = PositionEpisodesV1(src)
    ep.fill(symbol=0, before=0.0, after=b, quantity=b, realized=0.0, fee=f0, sequence=0, bar=0, timestamp=10, reason="fill")
    ep.fill(symbol=0, before=b, after=0.0, quantity=-b, realized=fee1_c, fee=cf_r, sequence=1, bar=1, timestamp=20, reason="position_flat")
    ep.fill(symbol=0, before=0.0, after=-a, quantity=-a, realized=0.0, fee=of_r, sequence=2, bar=1, timestamp=21, reason="fill")
    ep.fill(symbol=0, before=-a, after=0.0, quantity=a, realized=fee2_c, fee=f2, sequence=3, bar=2, timestamp=30, reason="position_flat")
    recs = ep.finish(final_sequence=4)
    got = {"fees": [float(r.allocated_fee) for r in recs], "nets": [float(r.net_pnl) for r in recs]}
    exp = {"fees": [fee1_c, fee2_c], "nets": [0.0, 0.0]}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"ratio": ratio},
        "clock": {"layer": "FACT_separate_rounded_postings"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"cf_r": cf_r, "of_r": of_r},
    })
    assert _first_diff(got, exp) is None


@pytest.mark.parametrize("case", ("3to1_flat_100", "1to7_short_to_long"))
def test_wr03c_h3_model_a_vs_c_separation_guard(request, case: str):
    if case == "3to1_flat_100":
        m = _model_c_and_a(Fraction(0), Fraction(0), Fraction(0.3), Fraction(0.4), Fraction(0.1), 3, 1)
    else:
        m = _model_c_and_a(Fraction(1), Fraction(7), Fraction(0.1), Fraction(0.792), Fraction(0.7000000000000001), 1, 7)
    assert m["a_eq_c"] is False
    sample = {"a_eq_c": m["a_eq_c"]}
    mut = deepcopy(sample)
    mut["a_eq_c"] = True
    assert _first_diff(mut, sample) == "root.a_eq_c"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"case": case},
        "clock": {"guard": "a_vs_c_separation"},
        "got": sample,
        "exp": {"a_eq_c": False},
        "branch_evidence": {"mut_check": "root.a_eq_c", **m},
    })
