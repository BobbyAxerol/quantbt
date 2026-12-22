"""AG645 independent audit: Liquidation closeout audit — forced-fill equity is
independent of terminal allocation, insolvency writeoff never counts as trade
profit in closed outcomes, canonical trace uses `LIQUIDATION_SETTLEMENT`, and
tampered witness/fee components fail hard!

Source fixture: `test_liquidation_closeout_audit.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (2 cases): `capital in (35.0, 80.0)` checking
    `build_native_accounting_audit`: `realized_pnl`, `liquidation_cost==0`,
    `insolvency_writeoff`, `equity_expected`, and `actual_execution_fees==1.76`.
  - H1b [new, ENGINE] (2 cases): `capital in (35.0, 80.0)` closed episode via
    `BarOutcomeJournalV1` + `completed_outcome_metrics`: `net_pnl == -41.96`,
    `closed_count == 1`, `win_count == 0` (writeoff NEVER trade profit!).
  - H2 [regression, ENGINE] (1 case): Canonical execution trace excludes
    `LIQUIDATION_ALLOCATION` and posts `LIQUIDATION_SETTLEMENT` (`-6.96 -> 0.0`).
  - H3 [new, GUARD] (5 cases): Tampered witness (`positions`, `insolvency_writeoff`,
    `residual_equity`, `fee_components`, `tampered_equity`) guards +
    `_first_diff` negative mutation check.

Seed: 20261645.
Route: build_native_accounting_audit + build_canonical_execution_trace + completed_outcome_metrics.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.bar_outcome_journal import BarOutcomeJournalV1
from quantbt.core.bar_outcome_source import bind_bar_outcome_source
from quantbt.core.execution_trace import build_canonical_execution_trace
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from tests.q12116.test_liquidation_closeout_audit import fixture

SEED = 20261645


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
            "round": "AG645",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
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


@pytest.mark.parametrize("capital,residual,credit", [(35.0, 0.0, 6.96), (80.0, 38.04, 0.0)])
def test_ag645_h1a_forced_fill_audit(request, capital: float, residual: float, credit: float):
    audit = build_native_accounting_audit(fixture(capital))
    got = {
        "passed": bool(audit.invariants["passed"]),
        "realized": [float(x) for x in audit.ledger["realized_pnl"].tolist()],
        "liq_cost": round(float(audit.ledger["liquidation_cost"].sum()), 6),
        "writeoff": round(float(audit.ledger["insolvency_writeoff"].sum()), 6),
        "eq_end": round(float(audit.ledger["equity_expected"].iloc[-1]), 6),
        "fees": round(float(audit.liquidation_report.iloc[0]["actual_execution_fees"]), 6),
    }
    exp = {
        "passed": True,
        "realized": [0.0, 0.0, -40.0, -40.0],
        "liq_cost": 0.0,
        "writeoff": credit,
        "eq_end": residual,
        "fees": 1.76,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"capital": capital},
        "clock": {"audit": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"writeoff": credit},
    })


@pytest.mark.parametrize("capital", (35.0, 80.0))
def test_ag645_h1b_writeoff_not_trade_profit(request, capital: float):
    res = fixture(capital)
    j = BarOutcomeJournalV1(["A"], [1.0])
    j.fill(bar=1, symbol=0, before=0.0, quantity=2.0, price=100.0, fee=0.2)
    j.fill(bar=2, symbol=0, before=2.0, quantity=-2.0, price=80.0, fee=1.76, reason="liquidation")
    if capital == 35.0:
        j.adjustment(bar=2, amount=6.96)
    res.metadata.update(backend="native_event", report_level="audit", native_account_currency="USD", native_event_backend_resolved="python", execution_contract_id="event_lifecycle_v4_chronological")
    bind_bar_outcome_source(res, journal=j, family="event", backend="python", currency="USD", policy=dict(liquidation_execution_v1=res.metadata["liquidation_execution_v1"]))
    grp = completed_outcome_metrics(res)
    assert grp["status"] == "available"
    m = {v["metric_id"].split(".")[-1]: v["value"] for v in grp["metrics"]}
    got = {"net_pnl": round(float(m["net_pnl"]), 6), "closed": int(m["closed_count"]), "wins": int(m["win_count"])}
    exp = {"net_pnl": -41.96, "closed": 1, "wins": 0}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"capital": capital},
        "clock": {"layer": "completed_outcome_metrics"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"writeoff_excluded_from_trade_pnl": True},
    })


def test_ag645_h2_regression_canonical_trace_settlement(request):
    res = fixture()
    res.metadata.update(build_native_accounting_audit(res).to_metadata())
    trace = build_canonical_execution_trace(res).trace
    row = trace[trace["event_kind"] == "LIQUIDATION_SETTLEMENT"].iloc[0]
    got = {
        "has_old_allocation": "LIQUIDATION_ALLOCATION" in trace["event_kind"].tolist(),
        "eq_before": round(float(row["equity_before"]), 6),
        "eq_after": round(float(row["equity_after"]), 6),
    }
    exp = {"has_old_allocation": False, "eq_before": -6.96, "eq_after": 0.0}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"regression": True},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"settlement_event_ok": True},
    })


@pytest.mark.parametrize("tamper", ("positions", "insolvency_writeoff", "residual_equity", "fee_components", "tampered_equity"))
def test_ag645_h3_tampered_witness_guards_and_mutation(request, tamper: str):
    res = fixture()
    if tamper in ("positions", "insolvency_writeoff", "residual_equity"):
        val = (1.0,) if tamper == "positions" else (100.0 if tamper == "insolvency_writeoff" else 10.0)
        res.metadata["chronological_liquidation_v1"][tamper] = val
        with pytest.raises(ValueError, match="executed liquidation"):
            build_native_accounting_audit(res)
        sample = {"rejected": True}
    elif tamper == "fee_components":
        res.fills = (*res.fills[:1], replace(res.fills[1], fee=2.0))
        with pytest.raises(ValueError, match="fee components"):
            build_native_accounting_audit(res)
        sample = {"rejected": True}
    else:
        res.equity.iloc[-1] = 10.0
        sample = {"rejected": not bool(build_native_accounting_audit(res).invariants["passed"])}
    assert sample == {"rejected": True}
    mut = deepcopy(sample)
    mut["rejected"] = False
    assert _first_diff(mut, sample) == "root.rejected"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"tamper": tamper},
        "clock": {"guard": tamper},
        "got": sample,
        "exp": {"rejected": True},
        "branch_evidence": {"mut_check": "root.rejected"},
    })
