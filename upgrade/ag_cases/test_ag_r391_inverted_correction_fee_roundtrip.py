"""AG391. Round-trip quantity with out-of-order corrections and cancel variants."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_inverted_correction_receipts import (
    chain,
    check_physical,
    check_snapshot,
    expected,
    holds,
    run,
    stream,
)
from tests.q12116.test_recorded_working_quantity_native import balances, simulate

SEED = 20261391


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


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [False, True])
@pytest.mark.parametrize("q1,q2", [(3, 1), (0, 1)])
@pytest.mark.parametrize("times", [(20, 14, 18), (18, 14, 20)])
def test_ag391_h1_roundtrip_lots_with_missing_mid_receipt(
    request, mode: str, cancel: bool, q1: int, q2: int, times: tuple[int, int, int]
):
    batch, baseline = run(chain(q1, q2, times, mode, cancel=cancel))
    cold, continued = stream(q1, q2, times, mode, cancel, (9, 11, 13, 15, 19, 21, 27))
    assert cold == batch
    for snap in batch:
        if snap[0] >= 14:
            check_snapshot(snap, q1, q2, times, cancel)
    check_physical(baseline, q1, q2, cancel)
    check_physical(continued, q1, q2, cancel)

    held = holds(cancel, q1, q2)[2]
    exp_res = 202 + 101 * held
    exp_bal = [700 - 97 * q2 - exp_res, exp_res, 1 + q2]
    exp_fees = [d for d in (1, 1, q1 - 1, q2 - q1) if d]
    exp_view15 = list(expected(q1, q2, cancel, times, 15))

    got = {
        "final_bal": list(balances(continued.native)),
        "nav_exact": format(Decimal(str(continued.nav)).normalize(), "f"),
        "view_at_15": list(next(b for t, b, _ in batch if t == 15)),
        "report_fees": list(continued.native.order_execution.report_fee_counts),
        "cold_eq_batch": cold == batch,
    }
    exp = {
        "final_bal": exp_bal,
        "nav_exact": format(Decimal(800 + 3 * q2).normalize(), "f"),
        "view_at_15": exp_view15,
        "report_fees": exp_fees,
        "cold_eq_batch": True,
    }
    assert _first_diff(got, exp) is None

    # Also test admission of a second command (order_id=13) at t=15 needing exact fee diff
    # while mid-chain receipt is missing (cancel=True, times=(20,14,18) -> view_at_15 known cash).
    if cancel and times == (20, 14, 18):
        raw_adm = chain(q1, q2, times, mode, cancel=True)
        adm_lots = 2 if q2 == 1 else 1
        cmd = replace(raw_adm.order_bundle.scheduled_commands[0].command, order_id=13, command_id=13, demand_count=adm_lots)
        _, adm_out = run(raw_adm, cmd)
        (resp,) = [r for r in reports(adm_out) if r["order_id"] == 13]
        assert resp["report_kind"] == 1
        got["adm_13_accepted"] = True
        exp["adm_13_accepted"] = True

    bad = deepcopy(got)
    bad["final_bal"][0] += 1
    assert _first_diff(bad, exp) == "final_bal"

    _record(
        {
            "round": "AG391",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "cancel": cancel, "q1": q1, "q2": q2, "times": list(times)},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("lots,accepted", [(3, False), (2, True)])
def test_ag391_h2_reg_admission_physical_cash_baseline(request, mode: str, lots: int, accepted: bool):
    raw = chain(0, 3, (20, 14, 18), mode, cancel=True)
    cmd = replace(raw.order_bundle.scheduled_commands[0].command, order_id=13, command_id=13, demand_count=lots)
    views, out = run(raw, cmd)
    assert next(b for t, b, _ in views if t == 15)[0] == 498
    (resp,) = [r for r in reports(out) if r["order_id"] == 13]
    assert resp["report_kind"] == (1 if accepted else 2)
    _record(
        {
            "round": "AG391",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "lots": lots, "accepted": accepted},
        }
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag391_h3_conflicting_fee_retry_preserves_state(request, mode: str):
    raw = chain(3, 2, (20, 18, 14), mode)
    b = raw.order_bundle
    initial, peer, first, last = b.recorded_reports
    bad_last = replace(
        last, event_id=360, source_id=360,
        operation=replace(last.operation, replacement=replace(last.operation.replacement, fees=((0, 9, 700),))),
    )
    with pytest.raises(ValueError) as err:
        simulate(replace(raw, order_bundle=replace(b, recorded_reports=(initial, peer, first, last, bad_last), decision_times=())))
    partial = err.value.quantbt_financial_partial
    assert partial.order_execution.correction_count == 2
    assert balances(partial) == (102, 404, 3)
    _record(
        {
            "round": "AG391",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"mode": mode},
            "expected": "fee_retry_rejected_no_double_post",
        }
    )
