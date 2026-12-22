"""WR07 (AG650) independent audit: Multi-leg campaign + 1 breakeven action +
1 open async action comparing episode, action, period, and nonzero-period win
rates simultaneously, verifying grouping, single-application shared adjustment,
pooled total-sample ratio (NOT mean of per-alpha percentages), and incomplete
membership guard!

Independent oracle (exact `fractions.Fraction`):
  - `action_A` (closed, 2 legs): A1=+120, A2=-90, shared=-5 -> net=+25 (WIN).
  - `action_B` (closed, 2 legs): B1=+40, B2=-35, shared=-5 -> net=0 (BREAKEVEN).
  - `action_C` (OPEN async via ActionRosterV2, pending="settle-1"):
    C1=+50 (closed leg), C2=open (closed_at_ns=None, net=0.0, unrealized=-10.0),
    shared=-3 -> `open_realized_net_pnl=+47`, excluded from closed actions!
  - Equity path: `[100, 100, 105, 105, 102, 106]` with baseline 100.0 at t=0 ->
    6 period returns `[0, 0, +5%, 0, -2.857%, +3.922%]`:
    - `closed_trade.win_rate`: 3/5 = 0.6 (5 closed legs: +120, -90, +40, -35, +50)
    - `closed_action.win_rate`: 1/2 = 0.5 (2 closed actions: +25, 0)
    - `period.win_rate`: 2/6 = 1/3 (includes all 3 zero returns including baseline mark)
    - `period.nonzero_win_rate`: 2/3 (excludes zero returns)

Hypotheses:
  - H1a [new, REDUCER] (1 case): Single `build_completed_report` comparing all
    4 win rates + `open_realized_net_pnl` + `shared_net_adjustment`!
  - H1b [new, REDUCER] (2 cases): Perturb `action_B`'s `shared_net_adjustment`
    by `+0.01` (`-4.99` -> action B flips to WIN, `closed_action.win_rate=1.0`)
    and `-0.01` (`-5.01` -> action B flips to LOSS, `loss_count=1`).
    Confirms shared adjustment applied ONCE per action, never once per leg!
  - H1c [new, REDUCER] (2 cases): Pooled total-sample ratio across unequal
    alphas (`(2/2, 0/8) -> pooled 2/10 = 0.20 != mean 0.50`, and
    `(1/1, 1/3, 0/6) -> pooled 2/10 = 0.20 != mean 4/9`)!
  - H3 [new, GUARD] (2 cases): `membership_complete=False` makes ENTIRE
    `closed_action` unavailable; missing roster makes `closed_action` unavailable
    (no implicit timestamp/symbol grouping); `_first_diff` mutation self-check.

Seed: 20261650.
Route: build_completed_report + reduce_ledger + ActionRoster / ActionRosterV2.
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

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.action_lifecycle import ActionCompletionV1, ActionRosterV2
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import ActionRoster, LedgerObservations, RecordedOutcome
from quantbt.metrics.reporting.public import build_completed_report
from quantbt.metrics.reporting.request import ReportingRequest

SEED = 20261650
DAY = 86_400_000_000_000
END = 5 * DAY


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
            "round": "WR07",
            "numeric_id": "AG650",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "GUARD" if hyp == "H3" else "REDUCER",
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


def _contracts(rid: str = "wr07-portfolio"):
    acct = ReportingContractV1(
        scope="full", unit="account_period", currency="USD",
        baseline_equity=100.0, baseline_time_ns=0, scope_end_ns=END,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close",
    )
    trade = ReportingContractV1(
        scope="full", unit="closed_trade", currency="USD",
        baseline_equity=100.0, baseline_time_ns=0, scope_end_ns=END,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close",
        matching="position_episode", ledger_scope="closed_in_scope_lifetime",
    )
    action = ReportingContractV1(
        scope="full", unit="closed_action", currency="USD",
        baseline_equity=100.0, baseline_time_ns=0, scope_end_ns=END,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close",
        matching="position_episode", grouping="authoritative_action_id", ledger_scope="closed_in_scope_lifetime",
    )
    return acct, trade, action


def _portfolio_ledger(adj_b: float = -5.0, *, membership_complete: bool = True, include_rosters: bool = True):
    rid = "wr07-portfolio"
    records = (
        RecordedOutcome(trade_id="A1", action_id="act_A", symbol="ETH", side="long", currency="USD", opened_at_ns=0, closed_at_ns=DAY, close_sequence=1, net_pnl=120.0),
        RecordedOutcome(trade_id="A2", action_id="act_A", symbol="BTC", side="short", currency="USD", opened_at_ns=0, closed_at_ns=2 * DAY, close_sequence=2, net_pnl=-90.0),
        RecordedOutcome(trade_id="B1", action_id="act_B", symbol="ETH", side="long", currency="USD", opened_at_ns=DAY, closed_at_ns=3 * DAY, close_sequence=3, net_pnl=40.0),
        RecordedOutcome(trade_id="B2", action_id="act_B", symbol="SOL", side="short", currency="USD", opened_at_ns=DAY, closed_at_ns=3 * DAY, close_sequence=4, net_pnl=-35.0),
        RecordedOutcome(trade_id="C1", action_id="act_C", symbol="ETH", side="long", currency="USD", opened_at_ns=2 * DAY, closed_at_ns=4 * DAY, close_sequence=5, net_pnl=50.0),
        RecordedOutcome(trade_id="C2", action_id="act_C", symbol="SOL", side="short", currency="USD", opened_at_ns=2 * DAY, closed_at_ns=None, close_sequence=6, net_pnl=0.0, open_unrealized_pnl=-10.0),
    )
    if include_rosters:
        comp_a = ActionCompletionV1(action_id="act_A", source_identity="s", request_identity="r", result_identity=rid, observed_at_ns=END, available_at_ns=END, membership_complete=True, status="closed", pending_obligation_ids=(), terminal_at_ns=2 * DAY, terminal_sequence=2, completion_witness="act-a-closed")
        comp_b = ActionCompletionV1(action_id="act_B", source_identity="s", request_identity="r", result_identity=rid, observed_at_ns=END, available_at_ns=END, membership_complete=True, status="closed", pending_obligation_ids=(), terminal_at_ns=3 * DAY, terminal_sequence=4, completion_witness="act-b-closed")
        comp_c = ActionCompletionV1(action_id="act_C", source_identity="s", request_identity="r", result_identity=rid, observed_at_ns=END, available_at_ns=END, membership_complete=membership_complete, status="open", pending_obligation_ids=("settle-1",))
        rosters = (
            ActionRosterV2(action_id="act_A", outcome_ids=("A1", "A2"), shared_net_adjustment=-5.0, allocation_witness="w-a", completion=comp_a),
            ActionRosterV2(action_id="act_B", outcome_ids=("B1", "B2"), shared_net_adjustment=adj_b, allocation_witness="w-b", completion=comp_b),
            ActionRosterV2(action_id="act_C", outcome_ids=("C1", "C2"), shared_net_adjustment=-3.0, allocation_witness="w-c", completion=comp_c),
        )
    else:
        rosters = ()
    cov = ReportingCoverageV1(result_identity=rid, producer="reducer", profile="audit", ledger="complete", retained_rows=len(records), dropped_rows=0)
    return LedgerObservations(records=records, rosters=rosters, matching="position_episode", coverage=cov, valuation_time_ns=END)


def _metric(report: dict, group: str, suffix: str):
    return next(row["value"] for row in report["groups"][group]["metrics"] if row["metric_id"] == "reporting." + suffix)


def test_wr07_h1a_four_win_rates_on_same_portfolio(request):
    idx = pd.to_datetime([0, DAY, 2 * DAY, 3 * DAY, 4 * DAY, END], utc=True)
    result = SimpleNamespace(equity=pd.Series([100.0, 100.0, 105.0, 105.0, 102.0, 106.0], index=idx))
    acct, trade, action = _contracts()
    req = ReportingRequest(
        account=acct, result_identity="wr07-portfolio",
        partial_mask=(False,) * len(idx), return_witness="complete daily marks",
        ledger=_portfolio_ledger(), ledger_contracts=(trade, action),
    )
    meta = build_completed_report(result, req).to_metadata()
    got = {
        "trade_closed": int(_metric(meta, "closed_trade", "closed_trade.closed_count")),
        "trade_wr": float(_metric(meta, "closed_trade", "closed_trade.win_rate")),
        "action_closed": int(_metric(meta, "closed_action", "closed_action.closed_count")),
        "action_win": int(_metric(meta, "closed_action", "closed_action.win_count")),
        "action_be": int(_metric(meta, "closed_action", "closed_action.breakeven_count")),
        "action_wr": float(_metric(meta, "closed_action", "closed_action.win_rate")),
        "action_net": float(_metric(meta, "closed_action", "closed_action.net_pnl")),
        "action_open_realized": float(_metric(meta, "closed_action", "closed_action.open_realized_net_pnl")),
        "period_wr": float(_metric(meta, "account_period", "period.win_rate")),
        "period_nz_wr": round(float(_metric(meta, "account_period", "period.nonzero_win_rate")), 12),
    }
    exp = {
        "trade_closed": 5,
        "trade_wr": float(Fraction(3, 5)),
        "action_closed": 2,
        "action_win": 1,
        "action_be": 1,
        "action_wr": float(Fraction(1, 2)),
        "action_net": 25.0,
        "action_open_realized": 47.0,
        "period_wr": float(Fraction(2, 6)),
        "period_nz_wr": round(float(Fraction(2, 3)), 12),
    }
    assert _first_diff(got, exp) is None, f"WR07 H1a: got={got} exp={exp}"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"adj_b": -5.0},
        "clock": {"layer": "REDUCER_build_completed_report"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"all_four_win_rates_distinct": True},
    })


@pytest.mark.parametrize("adj_b,exp_w,exp_be,exp_l,exp_wr", [(-4.99, 2, 0, 0, 1.0), (-5.01, 1, 0, 1, 0.5)])
def test_wr07_h1b_shared_adjustment_applied_once_flips_action_b(
    request, adj_b: float, exp_w: int, exp_be: int, exp_l: int, exp_wr: float
):
    _, _, action = _contracts()
    reduced = reduce_ledger(_portfolio_ledger(adj_b=adj_b), action)
    got = {
        "win_count": int(reduced.metric("closed_action.win_count").value),
        "breakeven_count": int(reduced.metric("closed_action.breakeven_count").value),
        "loss_count": int(reduced.metric("closed_action.loss_count").value),
        "win_rate": float(reduced.metric("closed_action.win_rate").value),
    }
    exp = {"win_count": exp_w, "breakeven_count": exp_be, "loss_count": exp_l, "win_rate": exp_wr}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"adj_b": adj_b},
        "clock": {"layer": "REDUCER_reduce_ledger"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"shared_adj_once_not_per_leg": True},
    })


@pytest.mark.parametrize(
    "case_id,alphas,naive_mean",
    [
        ("two_alpha_2of2_and_0of8", [(10.0, 20.0), (-5.0,) * 8], 0.5),
        ("three_alpha_1of1_1of3_0of6", [(10.0,), (10.0, -5.0, -5.0), (-5.0,) * 6], float(Fraction(4, 9))),
    ],
)
def test_wr07_h1c_pooled_total_sample_ratio_not_mean_of_percentages(
    request, case_id: str, alphas: list[tuple[float, ...]], naive_mean: float
):
    records, rosters = [], []
    seq = 1
    for ai, pnls in enumerate(alphas):
        for pnl in pnls:
            tid = f"t{seq}"
            aid = f"a{seq}"
            records.append(RecordedOutcome(trade_id=tid, action_id=aid, symbol=f"S{ai}", side="long", currency="USD", opened_at_ns=0, closed_at_ns=seq * 10, close_sequence=seq, net_pnl=pnl))
            rosters.append(ActionRoster(action_id=aid, outcome_ids=(tid,), shared_net_adjustment=0.0, allocation_witness=f"w-{seq}"))
            seq += 1
    rid = f"wr07-pool-{case_id}"
    cov = ReportingCoverageV1(result_identity=rid, producer="reducer", profile="audit", ledger="complete", retained_rows=len(records), dropped_rows=0)
    contract = ReportingContractV1(
        scope="full", unit="closed_action", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=1000,
        sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close",
        matching="position_episode", grouping="authoritative_action_id", ledger_scope="closed_in_scope_lifetime",
    )
    reduced = reduce_ledger(LedgerObservations(records=tuple(records), rosters=tuple(rosters), matching="position_episode", coverage=cov, valuation_time_ns=1000), contract)
    got_wr = float(reduced.metric("closed_action.win_rate").value)
    all_pnls = [p for group in alphas for p in group]
    exp_wr = float(Fraction(sum(1 for p in all_pnls if p > 0), len(all_pnls)))
    assert got_wr == exp_wr
    assert abs(got_wr - naive_mean) > 0.1
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"case_id": case_id},
        "clock": {"layer": "REDUCER_pooled_ratio"},
        "got": {"pooled_wr": got_wr, "n": len(all_pnls)},
        "exp": {"pooled_wr": exp_wr, "n": len(all_pnls)},
        "branch_evidence": {"naive_mean_of_pct": naive_mean, "not_equal_naive": True},
    })


@pytest.mark.parametrize("guard_kind", ("unsealed_membership", "missing_roster"))
def test_wr07_h3_incomplete_membership_and_missing_roster_guard(request, guard_kind: str):
    _, _, action = _contracts()
    obs = (
        _portfolio_ledger(membership_complete=False)
        if guard_kind == "unsealed_membership"
        else _portfolio_ledger(include_rosters=False)
    )
    reduced = reduce_ledger(obs, action)
    m_wr = reduced.metric("closed_action.win_rate")
    got = {"status": m_wr.status, "value": m_wr.value}
    exp = {"status": "unavailable", "value": None}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["status"] = "valid"
    assert _first_diff(mut, exp) == "root.status"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": guard_kind},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.status"},
    })
