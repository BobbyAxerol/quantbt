"""AG285 independent audit: Two sequential detached handoffs/restores while
cumulative confirmations are delayed, interleaving pending cancel & pending amend.
Compare continuous run vs 2-restore handoff across reserves, delta fills, fees,
balances, metrics, and exactly-once callbacks; swap `order_id` on a copy of the
ACTUAL REAL delivered `reports(result)` rows (keeping balances invariant!); verify
exact duplicate replay, conflicting same-ID different-qty guard, and behind-retained-
sequence guard preserving `quantbt_financial_partial`.

Hypotheses:
  - H1 [ENGINE] (regression, 4 cases): cross in (False, True), cut in (9, 10).
    Cumulative handoff keeps reserves, delta fills, balances, and metrics identical
    to continuous run across detached restore.
  - H2a [ENGINE] (new, 1 case): Two sequential detached owners deliver delayed
    cumulative confirmation (real pending tuple with seq=20) exactly once; swap
    `order_id` between REAL delivered rows (report_id=6/order=10 & report_id=7/order=40)
    keeping `_balances(result)` invariant -> `_first_diff` pinpoints ('report', 0, 'order_id').
  - H2b [ENGINE] (regression, 1 case): Separate 2-cut pending-cancel & pending-amend handoffs.
  - H3a [GUARD] (new, 1 case): Replay behind retained cumulative sequence (15)
    raises ValueError('recorded fill precedes a committed cumulative confirmation')
    on `_advance(owner)` while preserving `quantbt_financial_partial`.
  - H3b [ENGINE+GUARD] (new, 1 case): Exact duplicate replay is idempotent
    ({(0,0):(88,0,0,0),(1,0):(105,0,0,0)}); same-ID conflicting qty raises
    ValueError('conflicting event/operation ID in combined inputs').

Seed: 20261285.
Route: recorded_reports cumulative & working order handoff (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_imported_cumulative_order_handoff import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _advance,
    _balances,
    _client_views,
    _first_owner,
    _metrics,
    _order_state,
    _restore,
    _rows,
    assert_physical,
    config,
    continuous,
    physical,
    working_successor,
)
from tests.q12116.test_imported_working_order_handoff import _amended, _delayed_cancel

SEED = 20261285


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff_real_reports(got: dict, exp: dict):
    for i, (gr, er) in enumerate(zip(got["reports"], exp["reports"], strict=True)):
        for fld in ("report_id", "order_id", "economic_at", "received_at", "fill_delta_lots", "filled_count", "working_count"):
            if gr[fld] != er[fld]:
                return ("report", i, fld)
    if got["balances"] != exp["balances"]:
        return "balances"
    return None


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "cross"))
@pytest.mark.parametrize("cut", (9, 10), ids=("before-corr", "after-corr"))
def test_ag285_h1_cumulative_order_handoff_restore_parity(request, cross: bool, cut: int):
    whole, plan = physical(35, cross=cross)
    expected_views, expected = continuous(whole, plan, after=cut)
    source, _ = physical(cut, cross=cross)
    previous = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(previous, plan)
    root = working_successor(previous, source, cut)
    at_partial, _ = physical(12, cross=cross)
    middle = working_successor(previous, at_partial, cut)
    terminal = working_successor(previous, whole, cut)

    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        owner.append(middle, expected_generation=0)
        assert _client_views(owner, after=cut) == {at: row for at, row in expected_views.items() if at <= 12}
        assert _order_state(owner.result(), 10) == (3, 0, "Terminal", "None")
        cp = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, cp, options) as owner:
        owner.append(terminal, expected_generation=1)
        assert _client_views(owner, after=12) == {at: row for at, row in expected_views.items() if at > 12}
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))

    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert_physical(result, terminal=[32, 31], metrics=(2, -3, 6, 0.5))
    assert not _rows(result, "account.terminal_reservations")
    assert result.native.order_execution.correction_count == int(cut == 9)
    _record({
        "test_id": request.node.nodeid,
        "round": "AG285",
        "kind": "regression",
        "tag": "ENGINE",
        "cross": cross,
        "cut": cut,
        "correction_count": int(result.native.order_execution.correction_count),
    })


def test_ag285_h2a_two_detached_owners_cumulative_delivery_and_real_row_swap(request):
    whole, plan = physical(35, cross=True)
    expected_views, expected = continuous(whole, plan, after=10)
    first_req, _ = physical(9, cross=True)
    first = _first_owner(first_req, plan).with_action_fx_basis((first_req,))
    second_req = working_successor(first, physical(10, cross=True)[0], 9)
    with NativeFinancialStreamSessionV2(second_req, **config(first, plan)) as owner:
        _advance(owner)
        second = owner.result(finalize=True).with_action_fx_basis((second_req,))
    prefix = second.action_prefix_for_import()
    pending = list(prefix.terminal_order_receipts().pending)
    assert any(int(row[5]) == 20 and int(row[3]) == 10 for row in pending), pending

    final = working_successor(second, whole, 10)
    with NativeFinancialStreamSessionV2(final, **config(second, plan)) as owner:
        got_views = _client_views(owner, after=10)
        assert got_views == expected_views
        result = owner.result(finalize=True).with_action_fx_basis((final,))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)

    # Extract ACTUAL real delivered audit/report rows from result & expected
    real_rows = [
        {
            "report_id": int(r["report_id"]),
            "order_id": int(r["order_id"]),
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "fill_delta_lots": int(r["fill_delta_lots"]),
            "filled_count": int(r["filled_count"]),
            "working_count": int(r["working_count"]),
        }
        for r in reports(result)
    ]
    exp_rows = [
        {
            "report_id": int(r["report_id"]),
            "order_id": int(r["order_id"]),
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "fill_delta_lots": int(r["fill_delta_lots"]),
            "filled_count": int(r["filled_count"]),
            "working_count": int(r["working_count"]),
        }
        for r in reports(expected)
    ]
    # `result` is the 3rd detached owner (handoff after t=10), so its own report suffix matches report_id >= 6
    exp_rows = [r for r in exp_rows if r["report_id"] >= 6]
    assert len(real_rows) == 4 and [r["report_id"] for r in real_rows] == [6, 7, 8, 9]
    bal_map = {str(k): v for k, v in _balances(result).items()}
    exp_bal_map = {str(k): v for k, v in _balances(expected).items()}
    got_snap = {"reports": real_rows, "balances": bal_map}
    exp_snap = {"reports": exp_rows, "balances": exp_bal_map}
    assert _first_diff_real_reports(got_snap, exp_snap) is None

    # Swap order_id between two REAL distinct delivered report rows (order 10 vs order 40)
    idx_10 = next(i for i, r in enumerate(real_rows) if r["order_id"] == 10)
    idx_40 = next(i for i, r in enumerate(real_rows) if r["order_id"] == 40)
    mut = deepcopy(got_snap)
    mut["reports"][idx_10]["order_id"], mut["reports"][idx_40]["order_id"] = (
        mut["reports"][idx_40]["order_id"],
        mut["reports"][idx_10]["order_id"],
    )
    assert mut["balances"] == exp_snap["balances"]
    pin = _first_diff_real_reports(mut, exp_snap)
    assert pin == ("report", min(idx_10, idx_40), "order_id")

    _record({
        "test_id": request.node.nodeid,
        "round": "AG285",
        "kind": "new",
        "tag": "ENGINE",
        "real_report_ids": [r["report_id"] for r in real_rows],
        "real_order_ids": [r["order_id"] for r in real_rows],
        "pending_receipts": [list(int(x) for x in row) for row in pending],
        "mut_pinpoint": list(pin),
    })


def test_ag285_h2b_two_cut_cancel_and_pending_amend_handoffs(request):
    source, plan = _delayed_cancel(10, True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    whole, _ = _delayed_cancel(35, True)
    with NativeFinancialStreamSessionV2(whole, execution_source="recorded_reports", outcome_plan=plan) as owner:
        expected = _client_views(owner, after=10)
    first = working_successor(prior, _delayed_cancel(11, True)[0], 10)
    with NativeFinancialStreamSessionV2(first, **config(prior, plan)) as owner:
        assert _client_views(owner) == {at: view for at, view in expected.items() if at <= 11}
        middle = owner.result(finalize=True).with_action_fx_basis((first,))
    tail = working_successor(middle, whole, 11)
    with NativeFinancialStreamSessionV2(tail, **config(middle, plan)) as owner:
        assert _client_views(owner) == {at: view for at, view in expected.items() if at > 11}
        res_cancel = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert _order_state(res_cancel, 10) == (1, 0, "Terminal", "None")
    assert not _rows(res_cancel, "account.terminal_reservations")

    a_whole, a_plan = _amended(35, cross=True)
    a_src, _ = _amended(9, cross=True)
    a_prior = _first_owner(a_src, a_plan).with_action_fx_basis((a_src,))
    a_curr = working_successor(a_prior, a_whole, 9)
    with NativeFinancialStreamSessionV2(a_curr, **config(a_prior, a_plan)) as owner:
        _client_views(owner, after=9)
        res_amend = owner.result(finalize=True).with_action_fx_basis((a_curr,))
    assert _order_state(res_amend, 10) == (2, 0, "Terminal", "None")
    _record({
        "test_id": request.node.nodeid,
        "round": "AG285",
        "kind": "regression",
        "tag": "ENGINE",
        "cancel_ok": True,
        "amend_ok": True,
    })


def test_ag285_h3a_cumulative_behind_retained_sequence_guard(request):
    original, plan = physical(10, cross=False)
    previous = _first_owner(original, plan).with_action_fx_basis((original,))
    root = working_successor(previous, original, 10)
    tail = working_successor(previous, physical(12, cross=False)[0], 10)
    bundle = tail.financial.order_bundle
    (fill,) = (row for row in bundle.recorded_reports if row.order_id == 10)
    bad_reports = tuple(replace(row, cumulative_sequence=15) if row is fill else row for row in bundle.recorded_reports)
    bad = replace(tail, financial=replace(tail.financial, order_bundle=replace(bundle, recorded_reports=bad_reports)))
    with NativeFinancialStreamSessionV2(root, **config(previous, plan)) as owner:
        _advance(owner)
        before = owner.result().native
        owner.append(bad, expected_generation=0)
        with pytest.raises(ValueError, match="recorded fill precedes a committed cumulative confirmation") as err:
            _advance(owner)
        partial = err.value.quantbt_financial_partial
    assert partial.balance_counts.tolist() == before.balance_counts.tolist()
    assert partial.position_lots.tolist() == before.position_lots.tolist()
    assert partial.posting_counts.tolist() == before.posting_counts.tolist()
    _record({
        "test_id": request.node.nodeid,
        "round": "AG285",
        "kind": "new",
        "tag": "GUARD",
        "guard": "cumulative_behind_retained_seq",
    })


def test_ag285_h3b_exact_duplicate_replay_and_conflicting_qty_guard(request):
    original, plan = physical(10, cross=False)
    previous = _first_owner(original, plan).with_action_fx_basis((original,))
    root = working_successor(previous, original, 10)
    tail = working_successor(previous, physical(12, cross=False)[0], 10)
    bundle = tail.financial.order_bundle
    (fill,) = (row for row in bundle.recorded_reports if row.order_id == 10)

    # 1. Exact duplicate replay succeeds idempotently
    dup_exact = replace(tail, financial=replace(tail.financial, order_bundle=replace(bundle, recorded_reports=(*bundle.recorded_reports, fill))))
    with NativeFinancialStreamSessionV2(root, **config(previous, plan)) as owner:
        _advance(owner)
        owner.append(dup_exact, expected_generation=0)
        _advance(owner)
        bal = _balances(owner.result())
    assert bal == {(0, 0): (88, 0, 0, 0), (1, 0): (105, 0, 0, 0)}

    # 2. Same-ID conflicting quantity raises ValueError
    conflict = replace(fill, quantity_lots=fill.quantity_lots + 1)
    dup_diff = replace(tail, financial=replace(tail.financial, order_bundle=replace(bundle, recorded_reports=(*bundle.recorded_reports, conflict))))
    with NativeFinancialStreamSessionV2(root, **config(previous, plan)) as owner:
        _advance(owner)
        with pytest.raises(ValueError, match="conflicting event/operation ID in combined inputs"):
            owner.append(dup_diff, expected_generation=0)
            _advance(owner)

    _record({
        "test_id": request.node.nodeid,
        "round": "AG285",
        "kind": "new",
        "tag": "ENGINE+GUARD",
        "exact_dup_balances": {str(k): list(v) for k, v in bal.items()},
        "conflict_guard": "conflicting event/operation ID in combined inputs",
    })
