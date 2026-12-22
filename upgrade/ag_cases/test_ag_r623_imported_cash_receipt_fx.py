"""AG623 independent audit: Imported cash receipt FX preserving original FX
basis, known cash views across opposing transfer clocks, and scoped equity!

Source fixture: `test_imported_cash_receipt_fx.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (2 cases): `cross in (False, True)` verifying final
    operations, terminal times, `reporting_net_count`, `CURRENT_EXTERNAL_CAPITAL`
    fixing `(702, 30, 790)`, and scoped `scope_opening_available_count == 908`.
  - H1b [new, ENGINE] (2 cases): `cross in (False, True)` verifying intermediate
    client cash views at t=21, empty root views, and suffix views at
    t=(28, 36, 40, 41).
  - H2 [regression, ENGINE] (1 case): `cross=False` verifying full vs scoped
    `[2, 580, 18, 1.0]`.
  - H3 [new, GUARD] (1 case): `cross=True` verifying `init` receipt `(701, 21, (0, 1))`
    and `settle` receipt `(702, 28, (0, 1))` remain strictly ordered and distinct.

Seed: 20261623.
Route: NativeFinancialStreamSessionV2 (imported cash transfer FX).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_imported_action_transfer_fx_fees import _foreign_requests
from tests.q12116.test_imported_cash_receipt_fx import _opening, _views
from tests.q12116.test_imported_product_claim_settlement import config
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA
from tests.q12116.test_physical_action_imported_receipts import _first_owner, _values
from tests.q12116.test_physical_action_receipts import _actions
from tests.q12116.test_physical_imported_root_restore import _restore
from tests.q12116.test_physical_late_product_restatement import _rows

SEED = 20261623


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
            "round": "AG623",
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


def _run_fx(cross: bool):
    first, middle, root, final, plan = _foreign_requests(cross)
    first = replace(first, financial=replace(first.financial, as_of=20))
    previous = _first_owner(first, plan).with_action_fx_basis((first,))
    (init,) = previous.action_prefix_for_import().cash_receipts()
    middle = _opening(middle, 20, as_of=27)
    with NativeFinancialStreamSessionV2(middle, **config(previous, plan)) as owner:
        mid_views = _views(owner)
        interim = owner.result(finalize=True).with_action_fx_basis((middle,))
    (settle,) = interim.action_prefix_for_import().cash_receipts()
    root = _opening(root, 27, as_of=27, operations=())
    final = _opening(final, 27)
    options = config(interim, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        root_views = _views(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (703, 801, 802))
        owner.append(final, financial_clocks=clocks, expected_generation=0)
        tail_views = _views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, final))
    return init, settle, mid_views, root_views, tail_views, result


@pytest.mark.parametrize("cross", [False, True])
def test_ag623_h1a_foreign_transfer_original_fx(request, cross: bool):
    _, _, _, _, _, out = _run_fx(cross)
    ops = [str(row["kind"]) for row in _rows(out, "account.operations")]
    acts = tuple(_actions(out).values())
    group = out.closed_outcomes()["closed_action"]
    (fixing,) = (row for row in group["source"]["fx_basis"]["fixings"] if row["kind"] == "CURRENT_EXTERNAL_CAPITAL")
    scoped = out.closed_outcomes(start_ns=29, end_ns=45)["closed_action"]
    got = {
        "ops": ops,
        "term_ns": [int(r["completion"]["terminal_at_ns"]) for r in acts],
        "net": [int(r["reporting_net_count"]) for r in acts],
        "fixing": [int(fixing["operation_id"]), int(fixing["reporting_count"]), int(fixing["quote_event_id"])],
        "scoped_avail": int(scoped["source"]["scope_opening_available_count"]),
    }
    exp = {
        "ops": ["ReturnTransfer", "SpotFill", "SpotFill"],
        "term_ns": [40, 41],
        "net": [269, 311],
        "fixing": [702, 30, 790],
        "scoped_avail": 908,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["scoped_avail"] += 1
    assert _first_diff(mut, exp) == "root.scoped_avail"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross},
        "clock": {"fixing_op": 702},
        "got": got,
        "exp": exp,
        "fills": got["net"],
        "raw_row_count": len(got["net"]),
        "raw_total_lots": sum(got["net"]),
        "branch_evidence": {"mut_check": "root.scoped_avail"},
    })


@pytest.mark.parametrize("cross", [False, True])
def test_ag623_h1b_client_cash_views_between_receipts(request, cross: bool):
    _, _, mid_views, root_views, tail_views, _ = _run_fx(cross)
    got = {
        "mid": [list(v) for v in mid_views],
        "root": [list(v) for v in root_views],
        "tail": [list(v) for v in tail_views],
    }
    exp = {
        "mid": [[21, 108, 69, 92, 100, 30]],
        "root": [],
        "tail": [
            [28, 108, 67, 92, 110, 20],
            [36, 105, 87, 92, 110, 0],
            [40, 539, 0, 92, 110, 0],
            [41, 539, 0, 641, 0, 0],
        ],
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["mid"][0][1] += 1
    assert _first_diff(mut, exp) == "root.mid[0][1]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross},
        "clock": {"views": [21, 28, 36, 40, 41]},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.mid[0][1]"},
    })


def test_ag623_h2_regression_full_vs_scoped_values(request):
    _, _, _, _, _, out = _run_fx(False)
    full = list(_values(out.closed_outcomes()["closed_action"]))
    scoped = list(_values(out.closed_outcomes(start_ns=29, end_ns=45)["closed_action"]))
    got = {"full": full, "scoped": scoped}
    exp = {"full": [2.0, 580.0, 18.0, 1.0], "scoped": [2.0, 580.0, 18.0, 1.0]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": False},
        "clock": {"regression": "full_vs_scoped"},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


def test_ag623_h3_distinct_receipt_order_guard(request):
    init, settle, _, _, _, _ = _run_fx(True)
    got = {
        "init": [int(init.source_event), int(init.received_at), list(init.affected)],
        "settle": [int(settle.source_event), int(settle.received_at), list(settle.affected)],
    }
    exp = {"init": [701, 21, [0, 1]], "settle": [702, 28, [0, 1]]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cross": True},
        "clock": {"guard": "receipt_order"},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "distinct_receipt_clocks"},
    })
