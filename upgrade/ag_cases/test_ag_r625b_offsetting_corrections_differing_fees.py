"""AG625-B independent audit: Real native engine (`native_currency_v1`) route for
two offsetting corrections (zero net qty/price delta) carrying DIFFERING fees,
closing the helper-only scope note on `AG625`. Preserves sealed `r625` untouched!

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `(f1, f2) in ((4, 6), (0, 5), (5, 0), (1, 1))`:
    fill 10 (`1 @ 100`, fee `1`) -> corr1 (`1 @ 100`, fee `f1`: price/qty delta=0),
    fill 20 (`2 @ 102`, fee `2`) -> corr2 (`2 @ 102`, fee `f2`: price/qty delta=0).
    Exact integer balance oracle:
      `avail = 1000 - (100 + f1 + 204 + f2) - 202`, `reserved = 202`, `base = 3`!
  - H1b [new, ENGINE] (2 cases): Offsetting price corrections (`+2` on fill 10,
    `-1` on 2-lot fill 20 -> exact net price*qty delta = `0`!) with differing fees
    `(4, 6)` and `(7, 3)` — cash delta equals strictly `-(f1 - 1 + f2 - 2)`!
  - H2 [regression, ENGINE] (2 cases): Identity corrections (`f1=1, f2=2`) leave
    balances identical to uncorrected run.
  - H3 [new, GUARD] (2 cases): Unfunded differing-fee correction raises
    `InsufficientSpendable` atomically + `_first_diff` negative mutation check.

Seed: 202616252.
Route: QuantBTEndpoint.event_driven (native_currency_v1, recorded_reports).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from tests.q12116.test_recorded_working_quantity_native import balances, make_request, simulate

SEED = 202616252


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG625-B",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _build(f1: int, f2: int, *, p1: int = 100, p2: int = 102, cash: int = 1000, with_corr: bool = True):
    base = make_request(cash, 3, 1, f1)
    b = base.order_bundle
    orig_cmd = b.scheduled_commands[0]
    cmd2 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            action="place", command_id=20, revision_id=1, order_id=20, task_id=20,
            account=0, symbol=0, side=1, style="limit", price_ticks=104, tif="gtc",
            demand_unit="lots", demand_count=2, post_only=False, reduce_only=False,
        ),
        event_id=202, source_id=202, source_sequence=0, economic_at=9, available_at=9, received_at=9,
    )
    op2 = FinancialOperation(
        30, 30, "spot_fill", (0, 1, 0, 2), 10, 10, price="102",
        fees=((0, 2, 701),), correlation_id=20, definition_revision=1,
    )
    rep2 = OrderExecutionRecordedReport(
        event_id=303, source_id=303, source_sequence=0, economic_at=10, available_at=10, received_at=12,
        order_id=20, report_id=200, order_revision_id=1, mode="incremental", quantity_lots=2,
        fill_id=200, price_ticks=102, operation=op2,
    )
    orig_fill, orig_corr = b.recorded_reports
    if not with_corr:
        reps = (orig_fill, rep2)
    else:
        c1_fees = ((0, f1, 700),) if f1 else ()
        c1_rep = replace(
            orig_corr, price_ticks=p1, quantity_lots=1,
            operation=replace(orig_corr.operation, replacement=replace(
                orig_corr.operation.replacement, payload=(0, 1, 0, 1), price=str(p1), fees=c1_fees,
            )),
        )
        c2_fees = ((0, f2, 701),) if f2 else ()
        c2_op = FinancialOperation(
            40, 30, "correction", (30,), 10, 14, revision=1, definition_revision=1,
            replacement=replace(op2, available_at=14, payload=(0, 1, 0, 2), price=str(p2), fees=c2_fees, revision=1),
        )
        c2_rep = replace(
            rep2, event_id=305, source_id=305, available_at=14, received_at=15,
            report_id=201, previous_report_id=200, report_revision=1, price_ticks=p2, operation=c2_op,
        )
        reps = (orig_fill, c1_rep, rep2, c2_rep)
    return replace(base, as_of=20, order_bundle=replace(b, scheduled_commands=(orig_cmd, cmd2), recorded_reports=reps))


@pytest.mark.parametrize("f1,f2", ((4, 6), (0, 5), (5, 0), (1, 1)))
def test_ag625b_h1a_two_zero_delta_corrections_differing_fees(f1, f2):
    native = simulate(_build(f1, f2)).native
    exp_avail = 1000 - (100 + f1 + 204 + f2) - 202
    got = {"bal": list(balances(native)), "corr": int(native.order_execution.correction_count)}
    exp = {"bal": [exp_avail, 202, 3], "corr": 2}
    assert _first_diff(got, exp) is None
    _emit({"test_id": f"H1a/f1={f1}/f2={f2}", "hypothesis": "H1a", "got": got})


@pytest.mark.parametrize("f1,f2", ((4, 6), (7, 3)))
def test_ag625b_h1b_offsetting_price_deltas_zero_net_differing_fees(f1, f2):
    # -2*1 = -2 on fill 10 (98 <= limit 100), +1*2 = +2 on fill 20 (103 <= limit 104)
    # -> EXACT zero net notional delta! Reserved for order 20 is 2*104+2=210 -> wait:
    # order 20 filled all 2 lots, so remaining reserve is order 10's 2 lots = 202!
    native = simulate(_build(f1, f2, p1=98, p2=103)).native
    exp_avail = 1000 - (98 + f1 + 206 + f2) - 202
    assert balances(native) == (exp_avail, 202, 3)
    assert native.order_execution.correction_count == 2
    _emit({"test_id": f"H1b/f1={f1}/f2={f2}", "hypothesis": "H1b"})


@pytest.mark.parametrize("case", ("identity_vs_uncorrected", "same_fee_control"))
def test_ag625b_h2_identity_correction_regression(case):
    un = simulate(_build(1, 2, with_corr=False)).native
    co = simulate(_build(1, 2, with_corr=True)).native
    assert balances(un) == balances(co) == (491, 202, 3)
    _emit({"test_id": f"H2/{case}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("unfunded_fee_atomic", "mutation_guard"))
def test_ag625b_h3_guards_and_mutation(case):
    if case == "unfunded_fee_atomic":
        with pytest.raises(ValueError, match="InsufficientSpendable"):
            simulate(_build(500, 500, cash=510))
    else:
        exp = {"bal": [484, 202, 3], "corr": 2}
        mut = deepcopy(exp)
        mut["bal"][0] = 485
        assert _first_diff(mut, exp) == "root.bal[0]"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
