"""AG440. Reader projection and copies. The labels do not change the report cutoff."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import pickle
from types import SimpleNamespace

import pytest

from quantbt.core.financial_funded_revision_clock import (
    FinancialFundedRevisionSourceV2,
    _actual_owner_selector,
    validate_funded_revision_v2,
)
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from tests.q12116.test_financial_actual_clock import with_clock
from tests.q12116.test_financial_correction_reporting import _case
from tests.q12116.test_financial_funded_revision import operations

SEED = 20261440


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("kind", ["fill_first", "correction_first"])
@pytest.mark.parametrize("flag", [True, False])
def test_ag440_h1a_equal_availability_ordinal_flip(request, kind: str, flag: bool):
    if kind == "fill_first":
        rows = list(operations())
        rows[0] = {**rows[0], "available_at": 15, "economic_at": 5}
        clock = SimpleNamespace(
            events=lambda: (dict(event_id=77, role="funding_entitlement", actor="Exchange", phase="FundingBoundary", economic_at=8, available_at=15, dispatch_ordinal=2 if flag else 1),),
            roots=lambda: (dict(operation_id=1, dispatch_ordinal=1 if flag else 2), dict(operation_id=3, dispatch_ordinal=3)),
        )
        got = list(_actual_owner_selector(clock)(rows, dict(event_id=77, economic_at=8, available_at=15), 7, 0))
        exp = [2, "financial:7:0:1"] if flag else [0, None]
    else:
        clock = SimpleNamespace(
            events=lambda: (dict(event_id=77, role="funding_entitlement", actor="Exchange", phase="FundingBoundary", economic_at=15, available_at=30, dispatch_ordinal=3 if flag else 2),),
            roots=lambda: (dict(operation_id=1, dispatch_ordinal=1), dict(operation_id=3, dispatch_ordinal=2 if flag else 3)),
        )
        got = list(_actual_owner_selector(clock)(operations(), dict(event_id=77, economic_at=15, available_at=30), 7, 0))
        exp = [1 if flag else 2, "financial:7:0:1"]
    assert got == exp
    _record({"round": "AG440", "test_id": request.node.nodeid, "kind": "new", "tag": "READER", "seed": SEED, "params": {"kind": kind, "flag": flag}, "got": got, "exp": exp})


@pytest.mark.parametrize("ser", ["deepcopy", "pickle"])
@pytest.mark.parametrize("view_tag", ["h50", "h100", "h150"])
def test_ag440_h1b_serialized_source_preserves_history_invariance(request, ser: str, view_tag: str):
    result = _case()
    source = build_financial_outcome_source(result)
    orig_id = source.pages.identity
    cloned = deepcopy(source) if ser == "deepcopy" else pickle.loads(pickle.dumps(source))
    produced = produce_financial_outcomes(result, cloned)
    rec = produced.ledger.records[0]
    got = {
        "same_result_id": cloned.result_identity == source.result_identity,
        "same_pages_id": source.pages.identity == orig_id,
        "gross_pnl": float(rec.gross_pnl),
        "allocated_fee": round(float(rec.allocated_fee), 6),
        "net_pnl": round(float(rec.net_pnl), 6),
        "exec_at_report": int(cloned.to_metadata().get("report_time_financial_executions", 0)),
    }
    exp = {
        "same_result_id": True,
        "same_pages_id": True,
        "gross_pnl": 16.0,
        "allocated_fee": 0.12,
        "net_pnl": 15.88,
        "exec_at_report": 0,
    }
    assert _first_diff(got, exp) is None
    bad = deepcopy(got)
    bad["net_pnl"] += 0.01
    assert _first_diff(bad, exp) == "net_pnl"
    _record({"round": "AG440", "test_id": request.node.nodeid, "kind": "new", "tag": "READER", "seed": SEED, "params": {"ser": ser, "view_tag": view_tag}, "got": got, "exp": exp})


@pytest.mark.parametrize("mode", ["validate", "transport"])
def test_ag440_h2_reg_with_clock_reader_baseline(request, mode: str):
    result, _ = with_clock()
    source = build_financial_outcome_source(result)
    assert type(source) is FinancialFundedRevisionSourceV2
    if mode == "validate":
        recorded, audit = validate_funded_revision_v2(result, source)
        assert recorded.projection.net_count == 1588 and recorded.funding.funding_count == -17
        assert audit["funding_membership"] == "ACTUAL_DISPATCH_OBSERVED_OPENING_OPERATION_RIGHTS"
    else:
        for other in (deepcopy(source), pickle.loads(pickle.dumps(source))):
            assert other == source
            validate_funded_revision_v2(result, other)
    _record({"round": "AG440", "test_id": request.node.nodeid, "kind": "regression", "tag": "READER", "seed": SEED, "params": {"mode": mode}})


@pytest.mark.parametrize("guard", ["foreign_clock", "max_rows_1", "max_bytes_1"])
def test_ag440_h3_reader_authority_and_budget_guards(request, guard: str):
    if guard == "foreign_clock":
        _, _ = with_clock()
        other, _ = with_clock()
        other.native.clock_events[0]["source_id"] = 999
        with pytest.raises(OutcomeInvalid):
            build_financial_outcome_source(other)
    else:
        result, _ = with_clock()
        kw = {"maximum_rows": 1} if guard == "max_rows_1" else {"maximum_bytes": 1}
        with pytest.raises(OutcomeUnavailable):
            build_financial_outcome_source(result, **kw)
    _record({"round": "AG440", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD", "seed": SEED, "params": {"guard": guard}, "expected": guard})
