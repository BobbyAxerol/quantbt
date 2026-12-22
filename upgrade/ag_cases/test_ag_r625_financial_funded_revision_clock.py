"""AG625 independent audit: Funded revision actual dispatch clock ordering,
gross/fee/funding decomposition, transport revalidation, and budget guards!

Source fixture: `test_financial_funded_revision_clock.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `fill_first in (True, False)` and
    `correction_first in (True, False)` verifying `_actual_owner_selector` uses
    actual dispatch ordinal rather than timestamp or phase guess!
  - H1b [new, ENGINE] (3 cases): corrected funding decomposition (gross=1600,
    fee=12, funding=-17, unallocated=0, net=1588, avail_delta=1571), deepcopy +
    pickle round-trip revalidation, and non-episode unallocated costs.
  - H2 [regression, ENGINE] (1 case): `closed_outcomes()` and scoped
    `closed_outcomes(start_ns=11, end_ns=100)` both `"available"`.
  - H3 [new, GUARD] (4 cases): population budget limits (`maximum_rows=1`,
    `maximum_bytes=1`, `maximum_pages=2`) raising `OutcomeUnavailable` plus
    foreign captured clock raising `OutcomeInvalid`.

Seed: 20261625.
Route: quantbt.core.financial_funded_revision_clock.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import pickle
from types import MappingProxyType, SimpleNamespace

import pytest

from quantbt.core.financial_actual_clock import METADATA_KEY
from quantbt.core.financial_funded_revision_clock import (
    FinancialFundedRevisionSourceV2,
    FinancialFundingAttributionV2,
    _actual_owner_selector,
    validate_funded_revision_v2,
)
from quantbt.core.financial_funding_attribution import FinancialFundingAttributionV1
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from tests.q12116.test_financial_actual_clock import with_clock
from tests.q12116.test_financial_funded_revision import operations

SEED = 20261625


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
            "round": "AG625",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "HELPER" if hyp == "H1a" else ("GUARD" if hyp == "H3" else "ENGINE"),
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    "mode,flag,expected_idx",
    [
        ("equal_avail", True, 2),
        ("equal_avail", False, 0),
        ("correction_order", True, 1),
        ("correction_order", False, 2),
    ],
)
def test_ag625_h1a_actual_dispatch_ordinal(request, mode: str, flag: bool, expected_idx: int):
    if mode == "equal_avail":
        rows = list(operations())
        rows[0] = {**rows[0], "available_at": 15, "economic_at": 5}
        clock = SimpleNamespace(
            events=lambda: (
                dict(event_id=77, role="funding_entitlement", actor="Exchange", phase="FundingBoundary", economic_at=8, available_at=15, dispatch_ordinal=2 if flag else 1),
            ),
            roots=lambda: (dict(operation_id=1, dispatch_ordinal=1 if flag else 2), dict(operation_id=3, dispatch_ordinal=3)),
        )
        res = _actual_owner_selector(clock)(rows, dict(event_id=77, economic_at=8, available_at=15), 7, 0)
    else:
        clock = SimpleNamespace(
            events=lambda: (
                dict(event_id=77, role="funding_entitlement", actor="Exchange", phase="FundingBoundary", economic_at=15, available_at=30, dispatch_ordinal=3 if flag else 2),
            ),
            roots=lambda: (dict(operation_id=1, dispatch_ordinal=1), dict(operation_id=3, dispatch_ordinal=2 if flag else 3)),
        )
        res = _actual_owner_selector(clock)(operations(), dict(event_id=77, economic_at=15, available_at=30), 7, 0)
    got = {"idx": int(res[0]), "key": res[1]}
    exp = {"idx": expected_idx, "key": "financial:7:0:1" if expected_idx else None}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["idx"] += 1
    assert _first_diff(mut, exp) == "root.idx"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"mode": mode, "flag": flag},
        "clock": {"mode": mode},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.idx", "scope": "HELPER_ONLY", "route_gap": "calls _actual_owner_selector on SimpleNamespace; two net-0 corrections with differing fees engine route not covered here"},
    })


@pytest.mark.parametrize("check", ["decomposition", "transport", "non_episode"])
def test_ag625_h1b_source_decomposition_and_transport(request, check: str):
    if check == "decomposition":
        out, _ = with_clock()
        source = build_financial_outcome_source(out)
        assert type(source) is FinancialFundedRevisionSourceV2
        recorded, audit = validate_funded_revision_v2(out, source)
        got = {
            "gross": int(recorded.projection.gross_count),
            "fee": int(recorded.projection.fee_count),
            "funding": int(recorded.funding.funding_count),
            "unallocated": int(recorded.funding.unallocated_count),
            "net": int(recorded.projection.net_count),
            "avail_delta": int(recorded.terminal_available_count - recorded.opening_available_count),
        }
        exp = {"gross": 1600, "fee": 12, "funding": -17, "unallocated": 0, "net": 1588, "avail_delta": 1571}
        assert audit["funding_membership"] == "ACTUAL_DISPATCH_OBSERVED_OPENING_OPERATION_RIGHTS"
        assert produce_financial_outcomes(out, source).ledger.records[0].net_pnl == pytest.approx(15.71)
    elif check == "transport":
        out, _ = with_clock()
        source = build_financial_outcome_source(out)
        dc = deepcopy(source)
        pk = pickle.loads(pickle.dumps(source))
        validate_funded_revision_v2(out, dc)
        validate_funded_revision_v2(out, pk)
        got = {"eq_dc": dc == source, "eq_pk": pk == source, "rt_exec": int(source.to_metadata()["report_time_financial_executions"])}
        exp = {"eq_dc": True, "eq_pk": True, "rt_exec": 0}
    else:
        assigned = FinancialFundingAttributionV1(
            pages_identity="a" * 64,
            projection_identity="b" * 64,
            chronology_identity="c" * 64,
            account=0,
            currency=0,
            episode_amounts=(),
            payments=(),
        )
        val = FinancialFundingAttributionV2(
            assigned=assigned,
            actual_clock_identity="d" * 64,
            unallocated_payments=((5, 4, "financial:0:0:1", -5, 0),),
        )
        got = {"episodes": len(val.episode_amounts), "funding": int(val.funding_count), "unallocated": int(val.unallocated_count)}
        exp = {"episodes": 0, "funding": -5, "unallocated": -5}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    first_k = next(iter(mut))
    mut[first_k] = (not mut[first_k]) if isinstance(mut[first_k], bool) else mut[first_k] + 1
    assert _first_diff(mut, exp) == f"root.{first_k}"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"check": check},
        "clock": {"check": check},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": f"root.{first_k}"},
    })


def test_ag625_h2_regression_closed_outcomes_windows(request):
    out, _ = with_clock()
    got = {
        "full": str(out.closed_outcomes()["status"]),
        "scoped": str(out.closed_outcomes(start_ns=11, end_ns=100)["status"]),
    }
    exp = {"full": "available", "scoped": "available"}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"window": [11, 100]},
        "clock": {"regression": "closed_outcomes_windows"},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize(
    "kind,limit",
    [
        ("max_rows", {"maximum_rows": 1}),
        ("max_bytes", {"maximum_bytes": 1}),
        ("max_pages", {"maximum_pages": 2}),
        ("foreign_clock", {}),
    ],
)
def test_ag625_h3_budget_and_foreign_clock_guards(request, kind: str, limit: dict):
    out, _ = with_clock()
    if kind == "foreign_clock":
        bad = replace(out, metadata=MappingProxyType({**out.metadata, METADATA_KEY: object()}))
        with pytest.raises(OutcomeInvalid, match="typed") as err:
            build_financial_outcome_source(bad)
        exp_err = "OutcomeInvalid"
    else:
        with pytest.raises(OutcomeUnavailable) as err:
            build_financial_outcome_source(out, **limit)
        exp_err = "OutcomeUnavailable"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"kind": kind},
        "clock": {"guard": kind},
        "got": {"error": type(err.value).__name__},
        "exp": {"error": exp_err},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": exp_err},
    })
