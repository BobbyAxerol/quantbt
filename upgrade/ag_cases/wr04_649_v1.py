"""WR04 (AG649) independent audit: Two-sign funding and post-flat correction,
future-only perturbation invariance, cold restore vs continuous parity,
small-between-large-offsetting-flows cancellation, and declared breakeven tolerance.

Pre-fix baseline pin: a535935 (ELF c5c9d637).
NOTE: Reproducing RED failures on a535935 is VALUABLE evidence of the
PositionEpisodesV1 sequential float summation defect (`episode.funding += cost`
and `episode.gross += realized` losing a small item `+1.0` / `-1.0` placed
between two large offsetting flows `+1e16` and `-1e16`, collapsing true WIN/LOSS
to false BREAKEVEN!). Do NOT weaken the oracle!

Independent oracle:
  - Uses exact `fractions.Fraction` over each funding/gross/fee posting.
  - Records funding sign explicitly: `allocated_funding_cost > 0` = debit (cost
    to trader), `< 0` = credit (income to trader).
  - Separates ENGINE (FillReplay V2, NativeFinancialStreamSessionV2), FACT
    (PositionEpisodesV1), and REDUCER (ReportingContractV1 tolerance).

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `FillReplay V2 (rust_v2)` signed funding around
    breakeven (`gross=10`, funding debit/credit `in (10.0, 10.01, 9.99, -10.0)`).
  - H1b [new, ENGINE] (4 cases): `NativeFinancialStreamSessionV2` two-sign funding
    + product claim correction across before-flat and after-flat horizons
    (`cross in (False, True)` x `hedged in (False, True)`), checking cold restore
    vs continuous parity AND future-only perturbation invariance!
  - H1c [new, FACT] (6 cases): Small item between two large offsetting flows
    (`[+1e16, +1.0, -1e16]`, `[+1e16, -1.0, -1e16]`, `[+1e16, +0.0, -1e16]` for
    funding; and `[+1e16, +0.5, -1e16]`, `[+1e16, -0.5, -1e16]` for gross; plus
    mixed funding+fee cancellation `[+1e16, +0.25, -1e16]`).
    Exact `Fraction` sum preserves the small item; sequential `+=` drops it!
  - H2 [new, REDUCER] (2 cases): Declared `breakeven_currency_tolerance`
    (`0.0` vs `0.05`) on `[-0.0501, -0.05, 0.0, +0.05, +0.0501]`:
    classifies boundaries as breakeven while preserving exact un-erased `net_pnl`!
  - H3 [new, GUARD] (2 cases): Flat non-zero funding raises `OutcomeInvalid`
    in `PositionEpisodesV1` + `_first_diff` negative mutation self-check.

Seed: 20261649.
Route: FillReplay V2 (rust_v2) + NativeFinancialStreamSessionV2 +
       PositionEpisodesV1 + reduce_ledger.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.outcome_source import OutcomeInvalid
from quantbt.core.position_episodes import PositionEpisodesV1
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_product_claim_correction_fx import foreign_claim_batch

SEED = 20261649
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
            "round": "WR04",
            "numeric_id": "AG649",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "FACT" if hyp == "H1c" else ("REDUCER" if hyp == "H2" else ("GUARD" if hyp == "H3" else "ENGINE")),
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    "funding_charge,exp_win,exp_be,exp_loss",
    [(10.0, 0, 1, 0), (10.01, 0, 0, 1), (9.99, 1, 0, 0), (-10.0, 1, 0, 0)],
)
def test_wr04_h1a_fill_replay_signed_funding_boundary(
    request, funding_charge: float, exp_win: int, exp_be: int, exp_loss: int
):
    # Long 1 @ 100 -> close @ 110 (gross = +10.0); funding applied at bar 1 (mark=100, rate = charge/100).
    idx = pd.date_range("2026-01-01", periods=3, freq="h", tz="UTC")
    prices = [100.0, 100.0, 110.0]
    mkt = pd.DataFrame({c: prices for c in ("open", "high", "low", "close")}, index=idx)
    rate = funding_charge / 100.0
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=1000.0, leverage=5.0, report_level="audit",
    ).backtest(
        data=mkt, symbols=[SYM],
        fill_replay=pd.DataFrame({"bar_index": [0, 2], "event_id": [1, 2], "signed_qty": [1.0, -1.0], "price": [100.0, 110.0], "fee": [0.0, 0.0]}),
        funding_replay=pd.DataFrame({"bar_index": [1], "event_id": [11], "rate": [rate]}),
    )
    produced = produce_completed_outcomes(res)
    metrics = reduce_ledger(produced.ledger, produced.contract)
    row = produced.ledger.records[0]
    exp_net = float(Fraction(10) - Fraction(str(funding_charge)))
    got = {
        "funding_cost": round(float(row.allocated_funding_cost), 10),
        "net_pnl": round(float(row.net_pnl), 10),
        "win_count": int(metrics.metric("closed_trade.win_count").value),
        "breakeven_count": int(metrics.metric("closed_trade.breakeven_count").value),
        "loss_count": int(metrics.metric("closed_trade.loss_count").value),
        "win_rate": float(metrics.metric("closed_trade.win_rate").value),
    }
    exp = {
        "funding_cost": round(funding_charge, 10),
        "net_pnl": round(exp_net, 10),
        "win_count": exp_win,
        "breakeven_count": exp_be,
        "loss_count": exp_loss,
        "win_rate": float(exp_win),
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"funding_charge": funding_charge},
        "clock": {"route": "fill_replay_v2_rust", "funding_sign": "positive=debit"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"nav": float(res.equity.iloc[-1])},
    })


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("hedged", (False, True))
def test_wr04_h1b_stream_funding_correction_restore_and_future_invariance(request, cross: bool, hedged: bool):
    # Restore chain across horizons (19, 20, 37) vs continuous run; also verify horizon-33
    # action 0 (funding=-5, net=+171) is strictly invariant under future horizon-37 perturbation!
    root, plan = foreign_claim_batch(19, cross=cross, hedged=hedged)
    corrected, _ = foreign_claim_batch(20, cross=cross, hedged=hedged)
    final, _ = foreign_claim_batch(37, cross=cross, hedged=hedged)

    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        ckpt1 = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, ckpt1) as owner:
        owner.append(corrected, expected_generation=0)
        _advance(owner)
        ckpt2 = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, ckpt2) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(final, financial_clocks=clocks, expected_generation=1)
        _advance(owner)
        restored = owner.result(finalize=True).with_action_fx_basis((root, corrected, final))

    continuous = _run(final, plan).with_action_fx_basis(final)
    for page in ("account.operations", "account.cash_postings", "account.terminal_balances", "carry.funding_payments"):
        assert restored.financial_audit_page(page, 0)["rows"] == continuous.financial_audit_page(page, 0)["rows"]

    m_rest = _metrics(restored)
    m_cont = _metrics(continuous)
    beta_pnl = -109 if hedged else -93
    exp = {
        "closed_count": 2,
        "win_count": 1,
        "loss_count": 1,
        "win_rate": 0.5,
        "net_pnl": 171 + beta_pnl,
        "allocated_funding_cost": -1 if hedged else 11,
    }
    got = {k: (int(m_rest[k]) if k in ("closed_count", "win_count", "loss_count", "net_pnl", "allocated_funding_cost") else float(m_rest[k])) for k in exp}
    cont_got = {k: (int(m_cont[k]) if k in ("closed_count", "win_count", "loss_count", "net_pnl", "allocated_funding_cost") else float(m_cont[k])) for k in exp}
    assert _first_diff(got, exp) is None
    assert _first_diff(got, cont_got) is None

    # Future-only perturbation: compare horizon 33 vs horizon 37 for action 0.
    r33, _ = foreign_claim_batch(33, cross=cross, hedged=hedged)
    o33 = _run(r33, plan).with_action_fx_basis(r33)
    a33 = tuple(_actions(o33).values())[0]
    a37 = tuple(_actions(restored).values())[0]
    assert int(a33["reporting_net_count"]) == int(a37["reporting_net_count"]) == 171
    assert int(a33["fx_basis_counts"]["funding_count"]) == int(a37["fx_basis_counts"]["funding_count"]) == -5
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross, "hedged": hedged},
        "clock": {"horizons": [19, 20, 33, 37]},
        "got": got,
        "exp": exp,
        "branch_evidence": {"restore_eq_continuous": True, "action0_future_invariant": True},
    })


@pytest.mark.parametrize(
    "channel,items,exp_net,exp_win,exp_be,exp_loss",
    [
        ("funding", (1e16, 1.0, -1e16), -1.0, 0, 0, 1),
        ("funding", (1e16, -1.0, -1e16), 1.0, 1, 0, 0),
        ("funding", (1e16, 0.0, -1e16), 0.0, 0, 1, 0),
        ("gross", (1e16, 0.5, -1e16), 0.5, 1, 0, 0),
        ("gross", (1e16, -0.5, -1e16), -0.5, 0, 0, 1),
        ("fee", (1e16, 0.25, -1e16), -0.25, 0, 0, 1),
    ],
)
def test_wr04_h1c_fact_small_item_between_large_offsetting_flows(
    request, channel: str, items: tuple[float, float, float],
    exp_net: float, exp_win: int, exp_be: int, exp_loss: int,
):
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr04-cancel", currency="USD", bar_count=10)
    ep = PositionEpisodesV1(src)
    seq = 1
    if channel == "funding":
        ep.fill(symbol=0, before=0.0, after=1.0, quantity=1.0, realized=0.0, fee=0.0, sequence=0, bar=0, timestamp=10, reason="fill")
        for cost in items:
            ep.funding(symbol=0, position=1.0, cost=cost)
            seq += 1
        ep.fill(symbol=0, before=1.0, after=0.0, quantity=-1.0, realized=0.0, fee=0.0, sequence=seq, bar=1, timestamp=20, reason="position_flat")
    elif channel == "gross":
        ep.fill(symbol=0, before=0.0, after=10.0, quantity=10.0, realized=0.0, fee=0.0, sequence=0, bar=0, timestamp=10, reason="fill")
        pos = 10.0
        for realized in items:
            ep.fill(symbol=0, before=pos, after=pos - 2.0, quantity=-2.0, realized=realized, fee=0.0, sequence=seq, bar=1, timestamp=20 + seq, reason="fill")
            pos -= 2.0
            seq += 1
        ep.fill(symbol=0, before=pos, after=0.0, quantity=-pos, realized=0.0, fee=0.0, sequence=seq, bar=2, timestamp=30, reason="position_flat")
    else:
        ep.fill(symbol=0, before=0.0, after=1.0, quantity=1.0, realized=0.0, fee=0.0, sequence=0, bar=0, timestamp=10, reason="fill")
        for f in items:
            ep.fill(symbol=0, before=1.0, after=2.0, quantity=1.0, realized=0.0, fee=f, sequence=seq, bar=1, timestamp=20 + seq, reason="fill")
            seq += 1
            ep.fill(symbol=0, before=2.0, after=1.0, quantity=-1.0, realized=0.0, fee=0.0, sequence=seq, bar=1, timestamp=20 + seq, reason="fill")
            seq += 1
        ep.fill(symbol=0, before=1.0, after=0.0, quantity=-1.0, realized=0.0, fee=0.0, sequence=seq, bar=2, timestamp=30, reason="position_flat")

    records = ep.finish(final_sequence=seq + 1)
    cov = ReportingCoverageV1(result_identity="wr04-cancel", producer="fact", profile="audit", ledger="complete", retained_rows=1, dropped_rows=0)
    contract = ReportingContractV1(
        scope="full", unit="closed_trade", currency="USD", baseline_equity=1e17, baseline_time_ns=0, scope_end_ns=100,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime",
    )
    metrics = reduce_ledger(LedgerObservations(records=records, coverage=cov, matching="position_episode", valuation_time_ns=100), contract)
    got = {
        "net_pnl": float(metrics.metric("closed_trade.net_pnl").value),
        "win_count": int(metrics.metric("closed_trade.win_count").value),
        "breakeven_count": int(metrics.metric("closed_trade.breakeven_count").value),
        "loss_count": int(metrics.metric("closed_trade.loss_count").value),
        "win_rate": float(metrics.metric("closed_trade.win_rate").value),
    }
    exp = {
        "net_pnl": exp_net,
        "win_count": exp_win,
        "breakeven_count": exp_be,
        "loss_count": exp_loss,
        "win_rate": float(exp_win),
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"channel": channel, "items": list(items)},
        "clock": {"layer": "FACT_PositionEpisodesV1"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"exact_sum": str(sum((Fraction(x) for x in items), Fraction(0)))},
    })
    assert _first_diff(got, exp) is None, f"WR04 H1c cancellation ({channel}/{items}): got={got} exp={exp}"


@pytest.mark.parametrize("tol,exp_w,exp_be,exp_l", [(0.0, 2, 1, 2), (0.05, 1, 3, 1)])
def test_wr04_h2_declared_breakeven_tolerance(request, tol: float, exp_w: int, exp_be: int, exp_l: int):
    nets = [-0.0501, -0.05, 0.0, 0.05, 0.0501]
    rows = tuple(
        RecordedOutcome(trade_id=f"t{i}", symbol=SYM, side="long", currency="USD", opened_at_ns=0, closed_at_ns=10 + i, close_sequence=i, net_pnl=v)
        for i, v in enumerate(nets)
    )
    cov = ReportingCoverageV1(result_identity="wr04-tol", producer="reducer", profile="audit", ledger="complete", retained_rows=len(rows), dropped_rows=0)
    contract = ReportingContractV1(
        scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=100,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode",
        ledger_scope="closed_in_scope_lifetime", breakeven_currency_tolerance=tol,
    )
    metrics = reduce_ledger(LedgerObservations(records=rows, coverage=cov, matching="position_episode", valuation_time_ns=100), contract)
    exact_sum = float(sum((Fraction(str(v)) for v in nets), Fraction(0)))
    got = {
        "win_count": int(metrics.metric("closed_trade.win_count").value),
        "breakeven_count": int(metrics.metric("closed_trade.breakeven_count").value),
        "loss_count": int(metrics.metric("closed_trade.loss_count").value),
        "win_rate": float(metrics.metric("closed_trade.win_rate").value),
        "net_pnl": round(float(metrics.metric("closed_trade.net_pnl").value), 10),
    }
    exp = {
        "win_count": exp_w,
        "breakeven_count": exp_be,
        "loss_count": exp_l,
        "win_rate": exp_w / 5.0,
        "net_pnl": round(exact_sum, 10),
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"breakeven_currency_tolerance": tol},
        "clock": {"layer": "REDUCER_reduce_ledger"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"contract_id": contract.identity[:16]},
    })


@pytest.mark.parametrize("cost", (1.0, -1.0))
def test_wr04_h3_flat_nonzero_funding_rejected(request, cost: float):
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr04-guard", currency="USD", bar_count=3)
    ep = PositionEpisodesV1(src)
    with pytest.raises(OutcomeInvalid, match="flat funding"):
        ep.funding(symbol=0, position=0.0, cost=cost)
    sample = {"net": 1.0}
    mut = deepcopy(sample)
    mut["net"] = 0.0
    assert _first_diff(mut, sample) == "root.net"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cost": cost},
        "clock": {"guard": "flat_nonzero_funding"},
        "got": {"raised": "OutcomeInvalid"},
        "exp": {"raised": "OutcomeInvalid"},
        "branch_evidence": {"mut_check": "root.net"},
    })
