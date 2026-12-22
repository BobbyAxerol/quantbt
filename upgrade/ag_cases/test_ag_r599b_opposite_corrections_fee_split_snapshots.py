"""AG599b. opposite corrections fee split snapshots."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import orders, reports

from tests.q12116.test_inverted_correction_receipts import (
    chain,
    holds,
    read,
    run,
    stream,
)
from tests.q12116.test_recorded_working_quantity_native import balances, simulate

SEED = 2026159902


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
            "round": "AG599-B",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _chain_fee_split(f1: int, times, mode: str, *, cancel: bool = False, f2: int = 2, cut: int = 27):
    raw = chain(3, 2, times, mode, cancel=cancel, cut=cut, retry=False)
    b = raw.order_bundle
    rows = []
    hit1 = hit2 = 0
    for r in b.recorded_reports:
        if r.order_id == 10 and r.report_revision == 1:
            r = replace(r, operation=replace(r.operation, replacement=replace(r.operation.replacement, fees=((0, f1, 700),))))
            hit1 += 1
        elif r.order_id == 10 and r.report_revision == 2:
            r = replace(r, operation=replace(r.operation, replacement=replace(r.operation.replacement, fees=((0, f2, 700),))))
            hit2 += 1
        if r.available_at <= cut:
            rows.append(r)
    if cut >= 10:
        assert hit1 == 1, f"expected 1 rev=1 report for order_id=10 at cut={cut}, got {hit1}"
    if cut >= 12:
        assert hit2 == 1, f"expected 1 rev=2 report for order_id=10 at cut={cut}, got {hit2}"
    return replace(
        raw,
        as_of=cut,
        order_bundle=replace(b, recorded_reports=tuple(rows)),
    )


def _stream_fee_split(f1: int, times, mode: str, cancel: bool, steps):
    from hashlib import sha256
    from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

    owner = None
    views = []
    for gen, cut in enumerate(steps):
        req = FinancialExecutionRequestV1(
            financial=_chain_fee_split(f1, times, mode, cancel=cancel, cut=cut)
        )
        if owner is None:
            root = req
            owner = NativeFinancialStreamSessionV2(req, execution_source="recorded_reports")
        else:
            owner.append(req, expected_generation=gen - 1)
        with owner:
            while (view := owner.advance_orders()) is not None:
                views.append(read(view))
                owner.submit_orders(())
            if cut == steps[-1]:
                return views, owner.result(finalize=True)
            packet = owner.checkpoint(caller_schema="inverted-fee", caller_state=b"599B")
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root, packet, execution_source="recorded_reports",
            caller_schema="inverted-fee", expected_sha256=sha256(packet).hexdigest(),
        )
        assert caller == b"599B"


def _snap_at(views, clock: int):
    return next(v for v in views if v[0] == clock)


def _cases_h1a():
    out = []
    for mode in ("incremental", "cumulative"):
        for cancel in (False, True):
            for f1 in (1, 3, 5):
                out.append((mode, cancel, (20, 14, 18), f1))
        for f1 in (1, 5):
            out.append((mode, False, (18, 20, 14), f1))
    return out


@pytest.mark.parametrize("mode,cancel,times,f1", _cases_h1a())
def test_ag599b_h1a_opposite_corrections_fee_split_snapshots(
    request, mode: str, cancel: bool, times, f1: int
):
    batch, baseline = run(_chain_fee_split(f1, times, mode, cancel=cancel))
    cold, continued = _stream_fee_split(f1, times, mode, cancel, (9, 11, 13, 15, 19, 21, 27))
    assert cold == batch
    # Check physical finality is strictly invariant across f1 in (1, 3, 5) with fixed f2=2.
    held = holds(cancel, 3, 2)[2]
    reserved = 202 + 101 * held
    exp_final_bal = [700 - 97 * 2 - reserved, reserved, 3]
    assert list(balances(baseline.native)) == exp_final_bal
    assert list(balances(continued.native)) == exp_final_bal
    assert int(baseline.nav) == 806 and int(continued.nav) == 806
    assert reports(baseline) == reports(continued)

    # Check intermediate snapshot at clock=15 while other revisions are still missing.
    _, book15, rows15 = _snap_at(batch, 15)
    # At clock=15 for times=(20, 14, 18), ONLY rev=1 (f1 fee, +2 lots @ 97) is visible.
    # For times=(18, 20, 14), ONLY rev=2 (f2=2 fee, -1 lot @ 96) is visible.
    details15 = [r for r in rows15 if r.kind in ("Filled", "Corrected")]
    assert len(details15) == 1 and (details15[0].filled, details15[0].working) == (None, None)
    if times == (20, 14, 18):
        # orig not arrived (locked 303 if not cancel, 0 if cancel? Wait: base holds(cancel,3,2)=(h0,h1,h2)).
        h0, h1, _ = holds(cancel, 3, 2)
        exp_cash15 = 94 + 303 * int(cancel) - ((97 * 3 + f1) - (100 + 1)) - 101 * (h1 - h0)
        exp_res15 = 202 + 101 * (1 + h0) + 101 * (h1 - h0)
        exp_base15 = 1 + (3 - 1)
    else:
        h0, h1, h2 = holds(cancel, 3, 2)
        exp_cash15 = 94 + 303 * int(cancel) - ((96 * 2 + 2) - (97 * 3 + f1)) - 101 * (h2 - h1)
        exp_res15 = 202 + 101 * (1 + h0) + 101 * (h2 - h1)
        exp_base15 = 1 + (2 - 3)
    got = {"book15": list(book15), "final_bal": list(balances(baseline.native)), "nav": int(baseline.nav)}
    exp = {"book15": [exp_cash15, exp_res15, exp_base15], "final_bal": exp_final_bal, "nav": 806}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["book15"][0] += 1
    assert _first_diff(mut, exp) == "root.book15[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"mode": mode, "cancel": cancel, "times": list(times), "f1": f1, "f2": 2},
        "clock": {"snap": 15, "times": list(times)},
        "got": got,
        "exp": exp,
        "branch_evidence": {"masked_at_15": True, "mut_check": "root.book15[0]"},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag599b_h1b_fee_split_differs_mid_stream_matches_final(request, mode: str):
    v1, o1 = run(_chain_fee_split(1, (20, 14, 18), mode, cancel=False))
    v5, o5 = run(_chain_fee_split(5, (20, 14, 18), mode, cancel=False))
    c1 = _snap_at(v1, 15)[1][0]
    c5 = _snap_at(v5, 15)[1][0]
    assert c1 - c5 == 4
    assert balances(o1.native) == balances(o5.native)
    assert int(o1.nav) == int(o5.nav) == 806
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"mode": mode, "f1_pair": [1, 5]},
        "clock": {"snap": 15},
        "got": {"cash15_diff": int(c1 - c5), "nav_eq": True},
        "exp": {"cash15_diff": 4, "nav_eq": True},
        "branch_evidence": {"mid_differs_final_invariant": True},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag599b_h2_regression_baseline_f1_3_f2_2(request, mode: str):
    _, out = run(chain(3, 2, (20, 14, 18), mode, cancel=False))
    assert list(balances(out.native)) == [102, 404, 3] and int(out.nav) == 806
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"mode": mode, "inherited_from": "test_inverted_correction_receipts.py"},
        "clock": {"regression": "f1_3_f2_2"},
        "got": {"bal": list(balances(out.native)), "nav": int(out.nav)},
        "exp": {"bal": [102, 404, 3], "nav": 806},
        "branch_evidence": {"inherited": True},
    })


@pytest.mark.parametrize("mutation", ["fork", "fee-retry"])
def test_ag599b_h3_broken_revision_chain_guard(request, mutation: str):
    raw = chain(3, 2, (20, 18, 14), "incremental")
    b = raw.order_bundle
    initial, peer, first, last = b.recorded_reports
    rows = [initial, peer, first]
    if mutation == "fork":
        last = replace(last, previous_report_id=initial.report_id)
    else:
        rows.append(last)
        last = replace(
            last, event_id=360, source_id=360,
            operation=replace(
                last.operation,
                replacement=replace(last.operation.replacement, fees=((0, 9, 700),)),
            ),
        )
    with pytest.raises(ValueError):
        simulate(replace(raw, order_bundle=replace(b, recorded_reports=(*rows, last), decision_times=())))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"mutation": mutation},
        "clock": {"guard": mutation},
        "got": {"error_type": "ValueError"},
        "exp": {"error_type": "ValueError"},
        "branch_evidence": {"guard": True},
    })
