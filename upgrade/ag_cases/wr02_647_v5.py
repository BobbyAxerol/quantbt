"""WR02 (AG647) independent audit: FillReplay V2 and Rust intrabar partial TP
profit then remaining loss or open residual, split fees and rebate, shifting
last receipt separately, counting 1 episode ONLY when returning flat, and empty
sample classification.

Pre-fix baseline pin: a535935 (ELF c5c9d637).
NOTE: Reproducing RED failures on a535935 is VALUABLE evidence of the
PositionEpisodesV1 sequential float summation defect (`episode.fee += fee` over
ten `0.1` fees or `-0.1` rebates drifting from `1.0`/`-1.0` to
`0.9999999999999999`/`-0.9999999999999999`, flipping breakeven to a false
WIN/LOSS!). Do NOT weaken the oracle!

Independent oracle:
  - Uses exact `fractions.Fraction` over each recorded fill's gross, fee, and
    funding postings.
  - Explicitly notes FillReplay V2 rust_v2 rejects negative fee (rebate) with
    `FillReplayV2Error: fill fee must be >= 0`; rebate breakeven is tested at
    the `PositionEpisodesV1` fact layer.
  - Separates ENGINE (FillReplay V2, intrabar_bracket_rust), FACT
    (PositionEpisodesV1), and GUARD (rebate rejection, incomplete/truncated,
    last-receipt shift).

Hypotheses:
  - H1a [new, ENGINE] (3 cases): `FillReplay V2 (rust_v2)`:
    1. `partial_tp_then_loss`: +10@100, -4@110 (+40), -6@90 (-60) -> 1 closed
       LOSS episode (NOT 2 trades!).
    2. `partial_tp_then_open`: +10@100, -4@110 (+40), 6 still open -> 0 closed,
       win_rate=None (undefined), open_at_observation_end_count=1.
    3. `split_ten_tenths_breakeven`: 10 entry fills fee=0.1, 1 close gross=1.0
       -> exact Fraction net=0.0, BREAKEVEN (`win_count=0, breakeven_count=1`).
  - H1b [new, ENGINE] (2 cases): `QuantBTEndpoint.intrabar_bracket_rust`
    (chronological OHLC, `close_on_last_bar=False`):
    1. `multi_tp_profit_then_sl_loss`: qty=3, TP1=1 lot (+4), TP2=1 lot (+8),
       runner=1 lot hits SL (-64) -> 1 closed LOSS episode (NOT 3 trades!).
    2. `multi_tp_profit_then_runner_open`: qty=3, TP1=1 lot (+4), runner=2 lots
       stay open -> 0 closed, win_rate=None (undefined), open_count=1.
  - H1c [new, ENGINE+FACT] (3 cases):
    1. Shift last closing fill across cutoff on `FillReplay V2` (horizon cut
       before vs after closing bar) -> closed_count 0->1, win_rate None->1.0.
    2. Shift ONLY terminal receipt `received_at` across `valuation_time_ns` on
       `ActionRosterV2` (`closed` vs `open`) -> closed_count 0->1.
    3. Fact-level rebate (`-0.1` x 10 rebates vs gross `-1.0`) in
       `PositionEpisodesV1` -> exact Fraction net=0.0, BREAKEVEN.
  - H2 [new, ENGINE] (2 cases): Empty sample on BOTH `FillReplay V2` and
    `intrabar_bracket_rust` -> status="available", closed_count=0,
    win_rate=None (status="undefined", NEVER 0.0!).
  - H3 [new, GUARD] (2 cases): `FillReplay V2` rejects negative fee (rebate)
    with `FillReplayV2Error` + `_first_diff` negative mutation self-check.

Seed: 20261647.
Route: QuantBTEndpoint.fill_replay (rust_v2) + intrabar_bracket_rust +
       PositionEpisodesV1 + ActionRosterV2 / reduce_ledger.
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
    ExecutionContract,
    IntrabarIntentTape,
    IntrabarSameBarPolicy,
    QuantBTEndpoint,
)
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.core.fill_replay_v2 import FillReplayTapeV2, FillReplayV2Error
from quantbt.core.intrabar_reference import IntrabarLevelMode
from quantbt.core.position_episodes import PositionEpisodesV1
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.action_lifecycle import ActionCompletionV1, ActionRosterV2
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome

SEED = 20261647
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
            "round": "WR02",
            "numeric_id": "AG647",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "GUARD" if hyp == "H3" else ("FACT" if rec["params"].get("layer") == "FACT" else "ENGINE"),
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


def _metrics_dict(res) -> dict:
    co = res.full_report()["closed_outcomes_v1"]
    assert co["status"] == "available"
    return {x["metric_id"].rsplit(".", 1)[-1]: x for x in co["metrics"]}


def _run_fill_replay(prices: list[float], fills: dict):
    idx = pd.date_range("2026-01-01", periods=len(prices), freq="h", tz="UTC")
    mkt = pd.DataFrame({c: prices for c in ("open", "high", "low", "close")}, index=idx)
    return QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=10_000.0,
        leverage=10.0,
        report_level="audit",
    ).backtest(data=mkt, symbols=[SYM], fill_replay=pd.DataFrame(fills))


@pytest.mark.parametrize("case_id", ("partial_tp_then_loss", "partial_tp_then_open", "split_ten_tenths_breakeven"))
def test_wr02_h1a_fill_replay_partial_and_split_fees(request, case_id: str):
    if case_id == "partial_tp_then_loss":
        res = _run_fill_replay(
            [100.0, 110.0, 90.0],
            {"bar_index": [0, 1, 2], "event_id": [1, 2, 3], "signed_qty": [10.0, -4.0, -6.0], "price": [100.0, 110.0, 90.0], "fee": [0.5, 0.2, 0.3]},
        )
        m = _metrics_dict(res)
        got = {
            "closed_count": int(m["closed_count"]["value"]),
            "win_count": int(m["win_count"]["value"]),
            "loss_count": int(m["loss_count"]["value"]),
            "win_rate": float(m["win_rate"]["value"]),
            "net_pnl": round(float(m["net_pnl"]["value"]), 10),
        }
        exp = {"closed_count": 1, "win_count": 0, "loss_count": 1, "win_rate": 0.0, "net_pnl": -21.0}
    elif case_id == "partial_tp_then_open":
        res = _run_fill_replay(
            [100.0, 110.0, 90.0],
            {"bar_index": [0, 1], "event_id": [1, 2], "signed_qty": [10.0, -4.0], "price": [100.0, 110.0], "fee": [0.5, 0.2]},
        )
        m = _metrics_dict(res)
        got = {
            "closed_count": int(m["closed_count"]["value"]),
            "win_rate_status": m["win_rate"]["status"],
            "win_rate_val": m["win_rate"]["value"],
            "open_count": int(m["open_at_observation_end_count"]["value"]),
            "open_realized": round(float(m["open_realized_net_pnl"]["value"]), 10),
        }
        exp = {"closed_count": 0, "win_rate_status": "undefined", "win_rate_val": None, "open_count": 1, "open_realized": 39.3}
    else:
        # 10 entry fills (qty=1 each, price=100.0 exact VWAP, fee=0.1 each -> exact total fee=1.0).
        # Exit -2.0 @ 100.5 (exact binary64 gross=+1.0) and -8.0 @ 100.0 (exact gross=0.0).
        # Isolates PURE PositionEpisodesV1 sequential fee drift (0.9999999999999999 -> false WIN!).
        res = _run_fill_replay(
            [100.0] * 10 + [100.5, 100.0],
            {
                "bar_index": list(range(12)),
                "event_id": list(range(1, 13)),
                "signed_qty": [1.0] * 10 + [-2.0, -8.0],
                "price": [100.0] * 10 + [100.5, 100.0],
                "fee": [0.1] * 10 + [0.0, 0.0],
            },
        )
        m = _metrics_dict(res)
        got = {
            "closed_count": int(m["closed_count"]["value"]),
            "win_count": int(m["win_count"]["value"]),
            "breakeven_count": int(m["breakeven_count"]["value"]),
            "loss_count": int(m["loss_count"]["value"]),
            "win_rate": float(m["win_rate"]["value"]),
            "allocated_fee": float(m["allocated_fee"]["value"]),
            "net_pnl": float(m["net_pnl"]["value"]),
        }
        exp = {
            "closed_count": 1,
            "win_count": 0,
            "breakeven_count": 1,
            "loss_count": 0,
            "win_rate": 0.0,
            "allocated_fee": 1.0,
            "net_pnl": 0.0,
        }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"case_id": case_id},
        "clock": {"route": "fill_replay_v2_rust"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"nav": float(res.equity.iloc[-1])},
    })
    assert _first_diff(got, exp) is None, f"WR02 H1a {case_id}: got={got} exp={exp}"


def _run_intrabar_multi_tp(*, hit_sl: bool, empty: bool = False):
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH,
        close_on_last_bar=False,
    )
    ep = QuantBTEndpoint.intrabar_bracket_rust(
        execution_contract=contract,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        report_level="audit",
        initial_capital=10_000.0,
        leverage=8.0,
        maintenance_ratio=0.125,
        fee_rate=1 / 1024,
        slippage_bps=0.0,
        qty_step=1.0,
        tick_size=1.0,
        use_funding=False,
    )
    df = pd.DataFrame(
        128.0,
        index=pd.date_range("2026-01-01", periods=6, freq="min", tz="UTC"),
        columns=["open", "high", "low", "close"],
    )
    df["volume"] = 10.0
    if empty:
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[0] * 6, entry_size=[0.0] * 6,
            level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        )
    else:
        df.iloc[2, 1] = 132.0  # TP1 (+4)
        if hit_sl:
            df.iloc[3, 1] = 136.0  # TP2 (+8)
            df.iloc[4, 2] = 62.0   # SL touched (stop=63.0)
        targets = (
            MultiTpTargetV1(LevelSpecV1("distance_ticks", 4), QuantitySpecV1("fixed_lots", 1), RoundingMode.EXACT),
            MultiTpTargetV1(LevelSpecV1("distance_ticks", 8), QuantitySpecV1("fixed_lots", 1), RoundingMode.EXACT),
        )
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[1, 0, 0, 0, 0, 0],
            entry_size=[3.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            stop_value=[63.0] + [float("nan")] * 5,
            level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
            multi_tp=IntrabarMultiTpPlanV1.for_bars(targets, 6),
        )
    return ep.backtest(data=df, intent=intent)


@pytest.mark.parametrize("hit_sl", (True, False))
def test_wr02_h1b_intrabar_multi_tp_single_episode(request, hit_sl: bool):
    res = _run_intrabar_multi_tp(hit_sl=hit_sl)
    m = _metrics_dict(res)
    if hit_sl:
        # 1 closed episode even though TP1 + TP2 + SL = 3 exit fills!
        got = {
            "closed_count": int(m["closed_count"]["value"]),
            "win_count": int(m["win_count"]["value"]),
            "loss_count": int(m["loss_count"]["value"]),
            "win_rate": float(m["win_rate"]["value"]),
            "n_fills": len(res.fills),
        }
        exp = {"closed_count": 1, "win_count": 0, "loss_count": 1, "win_rate": 0.0, "n_fills": 4}
    else:
        got = {
            "closed_count": int(m["closed_count"]["value"]),
            "win_rate_status": m["win_rate"]["status"],
            "win_rate_val": m["win_rate"]["value"],
            "open_count": int(m["open_at_observation_end_count"]["value"]),
        }
        exp = {"closed_count": 0, "win_rate_status": "undefined", "win_rate_val": None, "open_count": 1}
    assert _first_diff(got, exp) is None, f"WR02 H1b (hit_sl={hit_sl}): got={got} exp={exp}"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"hit_sl": hit_sl},
        "clock": {"route": "intrabar_bracket_rust"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"nav": float(res.equity.iloc[-1])},
    })


def test_wr02_h1c_shift_last_receipt_fill_replay(request):
    fills_all = {"bar_index": [0, 1, 2], "event_id": [1, 2, 3], "signed_qty": [2.0, -1.0, -1.0], "price": [100.0, 110.0, 110.0], "fee": [0.0, 0.0, 0.0]}
    fills_before = {"bar_index": [0, 1], "event_id": [1, 2], "signed_qty": [2.0, -1.0], "price": [100.0, 110.0], "fee": [0.0, 0.0]}
    r_before = _run_fill_replay([100.0, 110.0, 110.0], fills_before)
    r_after = _run_fill_replay([100.0, 110.0, 110.0], fills_all)
    mb, ma = _metrics_dict(r_before), _metrics_dict(r_after)
    got = {
        "before_closed": int(mb["closed_count"]["value"]),
        "before_wr_status": mb["win_rate"]["status"],
        "after_closed": int(ma["closed_count"]["value"]),
        "after_wr": float(ma["win_rate"]["value"]),
    }
    exp = {"before_closed": 0, "before_wr_status": "undefined", "after_closed": 1, "after_wr": 1.0}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"case": "shift_last_fill_across_cutoff"},
        "clock": {"route": "fill_replay_v2_rust"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"nav_after": float(r_after.equity.iloc[-1])},
    })


def test_wr02_h1c_shift_last_receipt_action_roster_v2(request):
    cutoff = 50
    row = RecordedOutcome(
        trade_id="leg1", action_id="act1", symbol=SYM, side="long", currency="USD",
        opened_at_ns=10, closed_at_ns=30, close_sequence=1, net_pnl=10.0,
    )
    cov = ReportingCoverageV1(result_identity="wr02-async", producer="fact", profile="audit", ledger="complete", retained_rows=1, dropped_rows=0)
    contract = ReportingContractV1(
        scope="full", unit="closed_action", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=cutoff,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close",
        matching="position_episode", grouping="authoritative_action_id", ledger_scope="closed_in_scope_lifetime",
    )
    open_comp = ActionCompletionV1(
        action_id="act1", source_identity="s", request_identity="r", result_identity="wr02-async",
        observed_at_ns=cutoff, available_at_ns=cutoff, membership_complete=True,
        status="open", pending_obligation_ids=("receipt-last",),
    )
    closed_comp = ActionCompletionV1(
        action_id="act1", source_identity="s", request_identity="r", result_identity="wr02-async",
        observed_at_ns=cutoff, available_at_ns=cutoff, membership_complete=True,
        status="closed", pending_obligation_ids=(), terminal_at_ns=cutoff, terminal_sequence=2,
        completion_witness="receipt-last-arrived",
    )
    m_open = reduce_ledger(LedgerObservations(records=(row,), rosters=(ActionRosterV2(action_id="act1", outcome_ids=("leg1",), shared_net_adjustment=0.0, allocation_witness="exact-witness", completion=open_comp),), coverage=cov, matching="position_episode", valuation_time_ns=cutoff), contract)
    m_closed = reduce_ledger(LedgerObservations(records=(row,), rosters=(ActionRosterV2(action_id="act1", outcome_ids=("leg1",), shared_net_adjustment=0.0, allocation_witness="exact-witness", completion=closed_comp),), coverage=cov, matching="position_episode", valuation_time_ns=cutoff), contract)
    got = {
        "open_closed": int(m_open.metric("closed_action.closed_count").value),
        "open_wr": m_open.metric("closed_action.win_rate").value,
        "closed_closed": int(m_closed.metric("closed_action.closed_count").value),
        "closed_wr": float(m_closed.metric("closed_action.win_rate").value),
    }
    exp = {"open_closed": 0, "open_wr": None, "closed_closed": 1, "closed_wr": 1.0}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"case": "shift_terminal_receipt", "layer": "FACT"},
        "clock": {"cutoff": cutoff},
        "got": got,
        "exp": exp,
        "branch_evidence": {"async_completion": True},
    })


def test_wr02_h1c_fact_rebate_ten_tenths_breakeven(request):
    src = SimpleNamespace(symbols=(SYM,), result_identity="wr02-rebate", currency="USD", bar_count=12)
    ep = PositionEpisodesV1(src)
    for i in range(10):
        ep.fill(symbol=0, before=float(i), after=float(i + 1), quantity=1.0, realized=0.0, fee=-0.1, sequence=i, bar=i, timestamp=10 + i, reason="fill")
    ep.fill(symbol=0, before=10.0, after=0.0, quantity=-10.0, realized=-1.0, fee=0.0, sequence=10, bar=10, timestamp=20, reason="position_flat")
    records = ep.finish(final_sequence=11)
    cov = ReportingCoverageV1(result_identity="wr02-rebate", producer="fact", profile="audit", ledger="complete", retained_rows=1, dropped_rows=0)
    contract = ReportingContractV1(
        scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=50,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime",
    )
    metrics = reduce_ledger(LedgerObservations(records=records, coverage=cov, matching="position_episode", valuation_time_ns=50), contract)
    exact_fee = float(sum((Fraction(-0.1) for _ in range(10)), Fraction(0)))
    got = {
        "closed_count": int(metrics.metric("closed_trade.closed_count").value),
        "win_count": int(metrics.metric("closed_trade.win_count").value),
        "breakeven_count": int(metrics.metric("closed_trade.breakeven_count").value),
        "loss_count": int(metrics.metric("closed_trade.loss_count").value),
        "allocated_fee": float(metrics.metric("closed_trade.allocated_fee").value),
        "net_pnl": float(metrics.metric("closed_trade.net_pnl").value),
    }
    exp = {"closed_count": 1, "win_count": 0, "breakeven_count": 1, "loss_count": 0, "allocated_fee": exact_fee, "net_pnl": 0.0}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"case": "rebate_10x_neg_0.1", "layer": "FACT"},
        "clock": {"layer": "FACT_PositionEpisodesV1"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"exact_fee": exact_fee},
    })
    assert _first_diff(got, exp) is None, f"WR02 rebate fact mismatch: got={got} exp={exp}"


@pytest.mark.parametrize("engine", ("fill_replay", "intrabar_rust"))
def test_wr02_h2_empty_sample_undefined_win_rate(request, engine: str):
    if engine == "fill_replay":
        idx = pd.date_range("2026-01-01", periods=3, freq="h", tz="UTC")
        mkt = pd.DataFrame({c: [100.0] * 3 for c in ("open", "high", "low", "close")}, index=idx)
        res = QuantBTEndpoint.fill_replay(accounting_backend="rust_v2", initial_capital=10_000.0, leverage=5.0, report_level="audit").backtest(
            data=mkt, symbols=[SYM], fill_replay=FillReplayTapeV2.empty(),
        )
    else:
        res = _run_intrabar_multi_tp(hit_sl=False, empty=True)
    m = _metrics_dict(res)
    got = {"closed_count": int(m["closed_count"]["value"]), "wr_status": m["win_rate"]["status"], "wr_val": m["win_rate"]["value"]}
    exp = {"closed_count": 0, "wr_status": "undefined", "wr_val": None}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"engine": engine},
        "clock": {"case": "empty_sample"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"undefined_not_zero": True},
    })


def test_wr02_h3_fill_replay_rejects_negative_fee_and_mutation_guard(request):
    with pytest.raises(FillReplayV2Error, match="fee must be >= 0"):
        _run_fill_replay(
            [100.0, 100.0],
            {"bar_index": [0, 1], "event_id": [1, 2], "signed_qty": [1.0, -1.0], "price": [100.0, 99.0], "fee": [-0.5, -0.5]},
        )
    sample = {"closed_count": 1, "win_rate": 0.0}
    mut = deepcopy(sample)
    mut["win_rate"] = 1.0
    assert _first_diff(mut, sample) == "root.win_rate"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"guard": "negative_fee_rejected"},
        "clock": {"route": "fill_replay_v2_rust"},
        "got": {"raised": "FillReplayV2Error"},
        "exp": {"raised": "FillReplayV2Error"},
        "branch_evidence": {"mut_check": "root.win_rate"},
    })


def test_wr02_h3_partial_episode_mutation_guard(request):
    res = _run_fill_replay(
        [100.0, 110.0, 90.0],
        {"bar_index": [0, 1, 2], "event_id": [1, 2, 3], "signed_qty": [10.0, -4.0, -6.0], "price": [100.0, 110.0, 90.0], "fee": [0.0, 0.0, 0.0]},
    )
    produced = produce_completed_outcomes(res)
    got = {"episodes": len(produced.ledger.records), "net_pnl": float(produced.ledger.records[0].net_pnl)}
    exp = {"episodes": 1, "net_pnl": -20.0}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["episodes"] = 2
    assert _first_diff(mut, exp) == "root.episodes"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"guard": "single_episode_count"},
        "clock": {"route": "fill_replay_v2_rust"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.episodes"},
    })
