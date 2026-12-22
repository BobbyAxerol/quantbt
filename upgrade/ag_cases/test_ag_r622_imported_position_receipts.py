"""AG622 independent audit: Imported position receipts preserving client lots,
correction order, exit receipt delivery gating, and tampered receipt guards!

Source fixture: `test_imported_position_receipts.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `cross in (False, True)` x `cut in (6, 7)` on
    `raw_openings_keep_client_lots_and_correction_order_across_restore`
    verifying pending receipt count/content, balances, metrics, `terminal_at_ns`,
    and `{30, 31}` disjoint from successor operations!
  - H1b [new, ENGINE] (2 cases): `cross in (False, True)` on
    `raw_exit_receipt_carries_pnl_and_completes_only_on_delivery` verifying
    open vs closed transitions strictly on delivery at t=10!
  - H2 [regression, ENGINE] (1 case): continuous reference view check at t=7/8.
  - H3 [new, GUARD] (1 case):
    `imported_raw_receipt_rejects_altered_position_posting` asserting `ValueError`.

Seed: 20261622.
Route: NativeFinancialStreamSessionV2 (imported action prefix).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from tests.q12116.test_imported_cumulative_order_handoff import continuous, physical
from tests.q12116.test_imported_position_receipts import raw_exit
from tests.q12116.test_imported_product_claim_settlement import config
from tests.q12116.test_imported_terminal_order_receipts import _client_views
from tests.q12116.test_imported_working_order_handoff import working_successor
from tests.q12116.test_physical_action_durable_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _advance,
)
from tests.q12116.test_physical_action_imported_receipts import _first_owner
from tests.q12116.test_physical_action_receipts import _actions, _metrics
from tests.q12116.test_physical_imported_root_restore import _restore
from tests.q12116.test_physical_late_product_restatement import _balances, _rows

SEED = 20261622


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
            "round": "AG622",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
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


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("cut", [6, 7])
def test_ag622_h1a_raw_openings_restore(request, cross: bool, cut: int):
    whole, plan = physical(35, cross=cross)
    expected_views, expected = continuous(whole, plan, after=6)
    source, _ = physical(cut, cross=cross)
    previous = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(previous, plan)
    receipts = options["imported_action_prefix"].cash_receipts()
    root = working_successor(previous, source, cut)
    mid_source, _ = physical(8, cross=cross)
    middle = working_successor(previous, mid_source, cut)
    tail = working_successor(previous, whole, cut)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        owner.append(middle, expected_generation=0)
        assert _client_views(owner, after=cut) == {at: row for at, row in expected_views.items() if cut < at <= 8}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1)
        assert _client_views(owner, after=8) == {at: row for at, row in expected_views.items() if at > 8}
        out = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    ops = [int(row["operation_id"]) for row in _rows(out, "account.operations")]
    got = {
        "receipt_count": len(receipts),
        "term_ns": [int(row["completion"]["terminal_at_ns"]) for row in _actions(out).values()],
        "disjoint_30_31": {30, 31}.isdisjoint(ops),
        "balances_match": _balances(out) == _balances(expected),
        "metrics_match": _metrics(out) == _metrics(expected),
    }
    exp = {
        "receipt_count": 2 - (cut - 6),
        "term_ns": [32, 31],
        "disjoint_30_31": True,
        "balances_match": True,
        "metrics_match": True,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["receipt_count"] += 1
    assert _first_diff(mut, exp) == "root.receipt_count"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "cut": cut},
        "clock": {"cut": cut},
        "got": got,
        "exp": exp,
        "fills": ops,
        "raw_row_count": len(ops),
        "raw_total_lots": len(ops),
        "branch_evidence": {"mut_check": "root.receipt_count"},
    })


@pytest.mark.parametrize("cross", [False, True])
def test_ag622_h1b_raw_exit_receipt_delivery(request, cross: bool):
    whole, plan = raw_exit(35, cross)
    with NativeFinancialStreamSessionV2(whole, execution_source="recorded_reports", outcome_plan=plan) as owner:
        expected_views = _client_views(owner)
        expected = owner.result(finalize=True).with_action_fx_basis((whole,))
    source, _ = raw_exit(7, cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    mid_source, _ = raw_exit(8, cross)
    middle = working_successor(prior, mid_source, 7)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        assert _client_views(owner, after=7) == {8: expected_views[8]}
        detached = owner.result(finalize=True).with_action_fx_basis((middle,))
    options = config(detached, plan)
    (receipt,) = options["imported_action_prefix"].cash_receipts()
    root = working_successor(detached, mid_source, 8)
    tail = working_successor(detached, whole, 8)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner, after=8) == {at: row for at, row in expected_views.items() if at > 8}
        out = owner.result(finalize=True).with_action_fx_basis((root, tail))
    metrics = _metrics(out)
    got = {
        "prior_closed": int(_metrics(prior)["closed_count"]),
        "detached_closed": int(_metrics(detached)["closed_count"]),
        "receipt_event": int(receipt.source_event),
        "receipt_at": int(receipt.received_at),
        "final_metrics": [int(metrics["closed_count"]), int(metrics["net_pnl"]), int(metrics["allocated_fee"]), float(metrics["win_rate"])],
        "term_ns": [int(row["completion"]["terminal_at_ns"]) for row in _actions(out).values()],
        "balances_match": _balances(out) == _balances(expected),
    }
    exp = {
        "prior_closed": 0,
        "detached_closed": 0,
        "receipt_event": 32,
        "receipt_at": 10,
        "final_metrics": [2, 1, 5, 0.5],
        "term_ns": [10, 31],
        "balances_match": True,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["receipt_at"] += 1
    assert _first_diff(mut, exp) == "root.receipt_at"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross},
        "clock": {"delivery_at": 10},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.receipt_at"},
    })


def test_ag622_h2_regression_continuous_views(request):
    whole, plan = physical(35, cross=False)
    views, _ = continuous(whole, plan, after=6)
    got = {"v7": list(views[7][0]), "v8": list(views[8][0])}
    exp = {"v7": [4, 0], "v8": [4, 1]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": False},
        "clock": {"regression": "continuous_views"},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


def test_ag622_h3_altered_position_posting_guard(request):
    source, plan = physical(6, cross=False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    prefix = prior.action_prefix_for_import()
    ((identity, receipts),) = prefix.receipts.rows
    alpha, beta = receipts.cash_payments
    changed = replace(alpha, position=(0, (0, 0.0, 0), (5, 100.0, 0)))
    forged = ImportedActionReceiptsV1(rows=((identity, replace(receipts, cash_payments=(changed, beta))),))
    with pytest.raises(ValueError, match="pending position receipt differs from its sealed native fill") as err:
        replace(prefix, receipts=forged)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"altered_lots": 5},
        "clock": {"guard": "altered_position_posting"},
        "got": {"error": type(err.value).__name__},
        "exp": {"error": "ValueError"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "ValueError"},
    })
