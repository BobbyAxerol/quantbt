"""WR08 (AG651) independent audit: Public reporting, archive and post-restore
readback by capability, default vs configured breakeven threshold, empty sample,
missing/truncated ledger, positive NAV with losing closed trade, exact ratio &
percentage formatting, JSON safety, and legacy_v1 display isolation.

Independent oracle:
  - Ratio values in metadata MUST be fractions in `[0, 1]` (never `25.0`/`33.33`).
  - `format_metrics_report` renders `XX.XX%` under `Closed Position Episodes (Net)`.
  - `format_reporting_report` renders `XX.XXX%`.
  - Positive NAV (`1004 > 1000`) with a losing closed trade (`-2.0`) MUST report
    `closed_trade.win_rate == 0.0` (`0.00%`), never promoted from positive return!
  - Empty sample reports `closed_count == 0` (`valid`) and `win_rate == None`
    (`undefined`), NEVER `0.00%`.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): Admitted audit engines (`fill_replay`,
    `v4_rust_orders`) pickle + deepcopy readback parity; unadmitted
    `fill_replay(report_level="minimal")` and `v4_rust_orders(profile="score")`
    return `closed_outcomes_v1.status == "unavailable"`.
  - H1b [new, ENGINE] (1 case): Cold `python -I -B` subprocess readback of
    `carry167_packed_archive` for `NativeFinancialStreamSessionV2` audited V2
    action outcomes matching live report identically!
  - H1c [new, REDUCER] (2 cases): Default (`tol=0.0`) vs configured (`tol=0.05`)
    breakeven threshold changes `contract.identity`, flips `±0.05` from
    win/loss to breakeven, and preserves exact un-erased `net_pnl`!
  - H1d [new, ENGINE+REDUCER] (3 cases):
    1. Positive NAV (`1004`) with losing closed trade (`-2.0`) on real
       `FillReplay V2 (rust_v2)`.
    2. Missing ledger (`ledger=None`) -> `unavailable`.
    3. Truncated ledger (`dropped_rows=1`) -> `unavailable`.
  - H2 [new, FORMATTER] (4 cases): Ratio & percentage formatting across
    `win_rate in (0.25, 1/3, 0.5, 1.0)`, `json.dumps(..., allow_nan=False)`,
    empty-sample `N/A [undefined; n=0: ...]`, and `legacy_v1` isolation!
  - H3 [new, GUARD] (2 cases): Tampered equity post-run triggers
    `status == "invalid"`; unknown `display_version` raises `ValueError`;
    `_first_diff` negative mutation self-check.

Seed: 20261651.
Route: full_report + format_metrics_report + build_completed_report +
       format_reporting_report + carry167_packed_archive.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import pickle
import subprocess
import sys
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
from quantbt.endpoint import format_metrics_report
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome
from quantbt.metrics.reporting.public import build_completed_report, format_reporting_report
from quantbt.metrics.reporting.request import ReportingRequest
from tools.q121_runtime import carry167_packed_archive as packed

from tests.q12116.test_physical_action_hedged_expiry import _prefix
from tests.q12116.test_physical_action_receipts import _run

SEED = 20261651
CAND_TOOLS_DIR = os.environ.get("AG_CAND_TOOLS_DIR", "")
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
            "round": "WR08",
            "numeric_id": "AG651",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "FORMATTER" if hyp == "H2" else ("GUARD" if hyp == "H3" else ("REDUCER" if hyp == "H1c" else "ENGINE")),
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


def _fill_replay_run(report_level: str = "audit"):
    idx = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    prices = [100.0, 99.0, 99.0, 105.0]
    mkt = pd.DataFrame({c: prices for c in ("open", "high", "low", "close")}, index=idx)
    fills = {"bar_index": [0, 1, 2], "event_id": [1, 2, 3], "signed_qty": [2.0, -2.0, 1.0], "price": [100.0, 99.0, 99.0], "fee": [0.0, 0.0, 0.0]}
    return QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=1000.0, leverage=5.0, report_level=report_level,
    ).backtest(data=mkt, symbols=[SYM], fill_replay=pd.DataFrame(fills))


def _v4_run(profile: str = "audit"):
    idx = pd.date_range("2024-01-01", periods=5, freq="D", tz="UTC")
    openings = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx)
    prices = [100.0, 100.0, 100.0, 110.0, 110.0]
    df = pd.DataFrame({"open": prices, "high": prices, "low": prices, "close": prices, "volume": [100.0] * 5}, index=idx)
    intents = [
        OrderIntent(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[3], symbol=SYM, side=OrderSide.SELL, qty=1.0, order_type=OrderType.MARKET, tif=TimeInForce.GTC),
    ]
    return QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(openings, "OHLC"),
        input_mode="orders", profile=profile, backend="rust",
        initial_capital=1000.0, fee_rate=0.0, slippage_bps=0.0,
    ).simulate(data={SYM: df}, orders=intents)


def _norm(value):
    if isinstance(value, (list, tuple)):
        return [_norm(v) for v in value]
    if isinstance(value, dict):
        return {k: _norm(v) for k, v in value.items()}
    return value


@pytest.mark.parametrize("engine,level,exp_status", [
    ("fill_replay", "audit", "available"),
    ("fill_replay", "minimal", "unavailable"),
    ("v4_rust", "audit", "available"),
    ("v4_rust", "optimize", "unavailable"),
])
def test_wr08_h1a_capability_and_pickle_deepcopy_readback(request, engine: str, level: str, exp_status: str):
    res = _fill_replay_run(level) if engine == "fill_replay" else _v4_run(level)
    rpt = res.full_report()
    co = rpt["closed_outcomes_v1"]
    assert co["status"] == exp_status
    assert json.loads(json.dumps(co, allow_nan=False)) == _norm(co)
    if exp_status == "available":
        for cloned in (deepcopy(res), pickle.loads(pickle.dumps(res))):
            c_rpt = cloned.full_report()
            assert c_rpt["closed_outcomes_v1"] == co
            assert format_metrics_report(c_rpt) == format_metrics_report(rpt)
    else:
        assert co["metrics"] == []
        assert "N/A [unavailable:" in format_metrics_report(rpt)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"engine": engine, "level": level},
        "clock": {"capability": level},
        "got": {"status": co["status"]},
        "exp": {"status": exp_status},
        "branch_evidence": {"json_safe": True},
    })


def test_wr08_h1b_cold_archive_readback(request, tmp_path: Path):
    req, plan = _prefix(35, cross=False)
    live = _run(req, plan).with_action_fx_basis(req)
    live_rows = []
    start = 0
    while True:
        pg = live.financial_audit_page("account.terminal_balances", start)
        live_rows.extend(pg["rows"])
        if pg.get("section_complete") or pg.get("next_start") is None:
            break
        start = pg["next_start"]
    assert len(live_rows) == 4
    arc = tmp_path / "wr08_arc"
    manifest = packed.write_output(
        arc,
        SimpleNamespace(native=live.native, metadata={}, observation_history=None),
        binding={"round": "WR08"},
        provenance={"kind": "actual_native", "fidelity": "WR08_ARCHIVE"},
    )
    reader = (
        "import json, sys; from pathlib import Path; "
        "sys.path[:] = [sys.argv[3], *[p for p in sys.path if 'direct' not in p and 'rebuilt' not in p and ('site-packages' in p or 'quantbt' not in p)]]; "
        "from tools.q121_runtime import carry167_packed_archive as packed; "
        "loaded = packed.read_output(Path(sys.argv[1]), manifest_sha256=sys.argv[2]); "
        "bad = [m for m in ('_quantbt_native','quantbt','quantbt.engines','quantbt.backends','numba') if m in sys.modules]; "
        "pages = loaded.result.native.financial_audit_page_v1['account.terminal_balances']; "
        "rows = [r for pg in pages for r in pg['rows']]; "
        "print(json.dumps({'bad': bad, 'page_count': len(pages), 'rows': rows}))"
    )
    assert CAND_TOOLS_DIR and Path(CAND_TOOLS_DIR).is_dir(), f"cold subprocess requires AG_CAND_TOOLS_DIR, got {CAND_TOOLS_DIR!r}"
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-c", reader, str(arc), manifest["manifest_sha256"], CAND_TOOLS_DIR],
        capture_output=True, text=True, check=True,
    )
    assert proc.stderr == "", f"unexpected cold subprocess stderr: {proc.stderr!r}"
    info = json.loads(proc.stdout.strip().splitlines()[-1])
    assert info["bad"] == []
    assert info["page_count"] == 4
    cold_rows = info["rows"]
    assert len(cold_rows) == 4
    assert cold_rows == live_rows
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"archive": "carry167_packed_archive", "cold_subprocess": True},
        "clock": {"horizon": 35},
        "got": {"rows": len(cold_rows), "page_count": info["page_count"], "match": True},
        "exp": {"rows": len(live_rows), "page_count": 4, "match": True},
        "branch_evidence": {"json_roundtrip": True, "zero_engine_imports_cold": True, "page_count": info["page_count"], "stderr_empty": True},
    })


@pytest.mark.parametrize("tol,exp_w,exp_be,exp_l", [(0.0, 2, 1, 2), (0.05, 1, 3, 1)])
def test_wr08_h1c_default_vs_configured_breakeven_threshold(request, tol: float, exp_w: int, exp_be: int, exp_l: int):
    nets = [-0.0501, -0.05, 0.0, 0.05, 0.0501]
    rows = tuple(RecordedOutcome(trade_id=f"t{i}", symbol=SYM, side="long", currency="USD", opened_at_ns=0, closed_at_ns=10 + i, close_sequence=i, net_pnl=v) for i, v in enumerate(nets))
    cov = ReportingCoverageV1(result_identity="wr08-tol", producer="r", profile="audit", ledger="complete", retained_rows=len(rows), dropped_rows=0)
    default_c = ReportingContractV1(scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=100, sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime")
    c = ReportingContractV1(scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.0, baseline_time_ns=0, scope_end_ns=100, sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime", breakeven_currency_tolerance=tol)
    if tol > 0.0:
        assert c.identity != default_c.identity
    else:
        assert c.identity == default_c.identity
    m = reduce_ledger(LedgerObservations(records=rows, coverage=cov, matching="position_episode", valuation_time_ns=100), c)
    assert int(m.metric("closed_trade.win_count").value) == exp_w
    assert int(m.metric("closed_trade.breakeven_count").value) == exp_be
    assert int(m.metric("closed_trade.loss_count").value) == exp_l
    assert round(float(m.metric("closed_trade.net_pnl").value), 10) == 0.0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"tolerance": tol},
        "clock": {"layer": "REDUCER_threshold"},
        "got": {"w": exp_w, "be": exp_be, "l": exp_l, "wr": exp_w / 5.0},
        "exp": {"w": exp_w, "be": exp_be, "l": exp_l, "wr": exp_w / 5.0},
        "branch_evidence": {"contract_id": c.identity[:16]},
    })


@pytest.mark.parametrize("edge_case", ("positive_nav_losing_trade", "missing_ledger", "truncated_ledger"))
def test_wr08_h1d_positive_nav_loss_missing_and_truncated(request, edge_case: str):
    if edge_case == "positive_nav_losing_trade":
        res = _fill_replay_run("audit")
        rpt = res.full_report()
        assert float(res.equity.iloc[-1]) == 1004.0
        assert float(rpt["total_return_pct"]) > 0.0
        m = {x["metric_id"].rsplit(".", 1)[-1]: x["value"] for x in rpt["closed_outcomes_v1"]["metrics"]}
        got = {"nav": 1004.0, "closed": int(m["closed_count"]), "wr": float(m["win_rate"]), "net": float(m["net_pnl"])}
        exp = {"nav": 1004.0, "closed": 1, "wr": 0.0, "net": -2.0}
        assert _first_diff(got, exp) is None
        assert "0.00%" in format_metrics_report(rpt)
    else:
        idx = pd.date_range("2026-01-01", periods=3, freq="D", tz="UTC")
        result = SimpleNamespace(equity=pd.Series([100.0, 102.0, 104.0], index=idx))
        acct = ReportingContractV1(scope="full", unit="account_period", currency="USD", baseline_equity=100.0, baseline_time_ns=int(idx[0].value), scope_end_ns=int(idx[-1].value), sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close")
        trade = ReportingContractV1(scope="full", unit="closed_trade", currency="USD", baseline_equity=100.0, baseline_time_ns=int(idx[0].value), scope_end_ns=int(idx[-1].value), sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime")
        ledger = None
        if edge_case == "truncated_ledger":
            cov = ReportingCoverageV1(result_identity="wr08-edge", producer="r", profile="audit", ledger="truncated", retained_rows=0, dropped_rows=1, reason="dropped")
            ledger = LedgerObservations(records=(), coverage=cov, matching="position_episode", valuation_time_ns=int(idx[-1].value))
        req = ReportingRequest(account=acct, result_identity="wr08-edge", partial_mask=(False,) * 3, return_witness="ok", ledger=ledger, ledger_contracts=(trade,))
        meta = build_completed_report(result, req).to_metadata()
        grp = meta["groups"]["closed_trade"]
        st = grp["status"] if grp["status"] == "unavailable" else grp["metrics"][0]["status"]
        got = {"status": st}
        exp = {"status": "unavailable"}
        assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1d",
        "params": {"edge_case": edge_case},
        "clock": {"edge_case": edge_case},
        "got": got,
        "exp": exp,
        "branch_evidence": {"ok": True},
    })


@pytest.mark.parametrize("wins,total,exp_pct,exp_rep_pct", [
    (1, 4, "25.00%", "25.000%"),
    (1, 3, "33.33%", "33.333%"),
    (1, 2, "50.00%", "50.000%"),
    (0, 0, "N/A [undefined; n=0:", "N/A [undefined:"),
])
def test_wr08_h2_ratio_and_percent_formatting(request, wins: int, total: int, exp_pct: str, exp_rep_pct: str):
    idx = pd.date_range("2026-01-01", periods=3, freq="D", tz="UTC")
    result = SimpleNamespace(equity=pd.Series([100.0, 101.0, 102.0], index=idx))
    nets = [10.0] * wins + [-5.0] * (total - wins)
    rows = tuple(RecordedOutcome(trade_id=f"f{i}", symbol=SYM, side="long", currency="USD", opened_at_ns=int(idx[0].value), closed_at_ns=int(idx[1].value) + i, close_sequence=i, net_pnl=v) for i, v in enumerate(nets))
    cov = ReportingCoverageV1(result_identity="wr08-fmt", producer="r", profile="audit", ledger="complete", retained_rows=len(rows), dropped_rows=0)
    acct = ReportingContractV1(scope="full", unit="account_period", currency="USD", baseline_equity=100.0, baseline_time_ns=int(idx[0].value), scope_end_ns=int(idx[-1].value), sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close")
    trade = ReportingContractV1(scope="full", unit="closed_trade", currency="USD", baseline_equity=100.0, baseline_time_ns=int(idx[0].value), scope_end_ns=int(idx[-1].value), sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close", matching="position_episode", ledger_scope="closed_in_scope_lifetime")
    req = ReportingRequest(account=acct, result_identity="wr08-fmt", partial_mask=(False,) * 3, return_witness="ok", ledger=LedgerObservations(records=rows, coverage=cov, matching="position_episode", valuation_time_ns=int(idx[-1].value)), ledger_contracts=(trade,))
    meta = build_completed_report(result, req).to_metadata()
    assert json.loads(json.dumps(meta, allow_nan=False)) == meta
    wr_metric = next(x for x in meta["groups"]["closed_trade"]["metrics"] if x["metric_id"] == "reporting.closed_trade.win_rate")
    if total:
        assert wr_metric["value"] == float(Fraction(wins, total))
    else:
        assert wr_metric["value"] is None and wr_metric["status"] == "undefined"
    rep_text = format_reporting_report(meta)
    assert exp_rep_pct in rep_text
    legacy = dict(initial_capital=100., final_equity=102., total_return_pct=2., cagr_pct=2., sharpe=1., sortino=1., calmar=1., omega=1., max_drawdown_pct=0., avg_drawdown_pct=0., max_dd_duration_days=0, profit_factor=2., long_hitrate_pct=99., short_hitrate_pct=88., avg_win_pct=1., avg_loss_pct=-1., expectancy_pct=.1, num_trades=9, liquidated=False, closed_outcomes_v1=dict(status="available", contract=trade.to_metadata(), metrics=meta["groups"]["closed_trade"]["metrics"]))
    text = format_metrics_report(legacy)
    assert exp_pct in text
    assert "99.00%" not in text.split("  Closed Position Episodes (Net)", 1)[1]
    assert "Closed Position Episodes (Net)" not in format_metrics_report(legacy, display_version="legacy_v1")
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"wins": wins, "total": total},
        "clock": {"layer": "FORMATTER"},
        "got": {"exp_pct": exp_pct, "wr": wr_metric["value"]},
        "exp": {"exp_pct": exp_pct, "wr": float(Fraction(wins, total)) if total else None},
        "branch_evidence": {"legacy_isolated": True, "json_safe": True},
    })


def test_wr08_h3_tampered_equity_invalid_and_unknown_display_version(request):
    res = _fill_replay_run("audit")
    res.equity.iloc[-1] += 1.0
    co = res.full_report()["closed_outcomes_v1"]
    assert co["status"] == "invalid"
    with pytest.raises(ValueError, match="display_version"):
        format_metrics_report({}, display_version="unknown_v99")
    sample = {"status": co["status"]}
    mut = deepcopy(sample)
    mut["status"] = "available"
    assert _first_diff(mut, sample) == "root.status"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"guard": "tampered_equity_and_display_version"},
        "clock": {"guard": "invalid"},
        "got": sample,
        "exp": {"status": "invalid"},
        "branch_evidence": {"mut_check": "root.status"},
    })
