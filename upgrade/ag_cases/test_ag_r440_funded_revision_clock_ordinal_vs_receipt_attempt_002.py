"""AG440. Funding owner selection and transport under independently shifted receipt clocks."""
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
@pytest.mark.parametrize("delta", [-1, 0, 1], ids=["before_avail", "at_avail", "after_avail"])
def test_ag440_h1b_serialized_source_preserves_history_invariance(request, ser: str, delta: int):
    from dataclasses import replace as dc_replace
    from types import MappingProxyType
    from quantbt.core.financial_actual_clock import (
        FinancialActualClockV2,
        FinancialClockBindingV2,
        METADATA_KEY,
        _encode,
    )
    result, _ = with_clock()
    events = result.native.clock_events
    corr_ev = events[-1]
    corr_avail = int(corr_ev["available_at"])
    new_recv = corr_avail + delta
    corr_ev["received_at"] = new_recv
    # Rebuild the bound FinancialActualClockV2 snapshot so validate_native compares against the
    # declared received_at shift (not stale metadata).
    h = result.native.clock_header
    roots = result.native.clock_roots
    if delta < 0:
        with pytest.raises(OutcomeInvalid, match="knowledge boundary"):
            FinancialActualClockV2(
                header_json=_encode(h),
                event_rows=tuple(map(_encode, events)),
                root_rows=tuple(map(_encode, roots)),
            )
        _record({
            "round": "AG440", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
            "seed": SEED, "params": {"ser": ser, "delta": delta, "received_at": new_recv, "available_at": corr_avail},
            "expected": "OutcomeInvalid_knowledge_boundary",
        })
        return

    new_clock = FinancialActualClockV2(
        header_json=_encode(h),
        event_rows=tuple(map(_encode, events)),
        root_rows=tuple(map(_encode, roots)),
    )
    binding = result.metadata["financial_execution_binding_v1"]
    result = dc_replace(
        result,
        metadata=MappingProxyType({**result.metadata, METADATA_KEY: FinancialClockBindingV2(executed=binding, clock=new_clock)}),
    )

    source = build_financial_outcome_source(result)
    cloned = deepcopy(source) if ser == "deepcopy" else pickle.loads(pickle.dumps(source))
    recorded, audit = validate_funded_revision_v2(result, cloned)
    got = {
        "same_result_id": cloned.result_identity == source.result_identity,
        "same_pages_id": cloned.pages.identity == source.pages.identity,
        "net_count": int(recorded.projection.net_count),
        "funding_count": int(recorded.funding.funding_count),
        "membership": audit["funding_membership"],
        "received_at": new_recv,
        "exec_at_report": int(cloned.to_metadata().get("report_time_financial_executions", 0)),
    }
    exp = {
        "same_result_id": True,
        "same_pages_id": True,
        "net_count": 1588,
        "funding_count": -17,
        "membership": "ACTUAL_DISPATCH_OBSERVED_OPENING_OPERATION_RIGHTS",
        "received_at": new_recv,
        "exec_at_report": 0,
    }
    assert _first_diff(got, exp) is None
    bad = deepcopy(got)
    bad["net_count"] += 1
    assert _first_diff(bad, exp) == "net_count"
    _record({
        "round": "AG440", "test_id": request.node.nodeid, "kind": "new", "tag": "READER",
        "seed": SEED, "params": {"ser": ser, "delta": delta, "received_at": new_recv, "available_at": corr_avail},
        "got": got, "exp": exp,
    })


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
