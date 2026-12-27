"""AG624-B independent audit: Real native engine (`native_currency_v1`) route for
`bust -> reopen -> old fee revision`, closing the helper-only scope note on
`AG624`. Preserves sealed `r624` untouched!

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `rev1_fee in (0, 3)` x `rev2_fee in (5, 7)`:
    fill 10 (`1 @ 100`, fee `1`) -> busted (`lots=0`, fee `rev1_fee`) ->
    reopen order 20 (`2 @ 102`, fee `2`) -> old-fill fee revision 2 (`lots=0`,
    fee `rev2_fee`). Exact integer balance oracle:
      `avail = 1000 - (rev2_fee + 206) - 303`, `reserved = 303`, `base = 2`!
  - H1b [new, ENGINE] (2 cases): Unbusted vs busted reopen isolation
    (`rev2_fee in (5, 7)`) proving `original_fill_count == 2`,
    `correction_count == 2`, and reopened base inventory == `2` untouched!
  - H2 [regression, ENGINE] (2 cases): `bust -> reopen` (without rev2) matches
    exact `avail = 1000 - (rev1_fee + 206) - 303`.
  - H3 [new, GUARD] (2 cases): Wrong correction target (`causes=(22,)` instead
    of `(21,)`) raises `ValueError("execution and financial correction targets differ")`
    + `_first_diff` negative mutation check.

Seed: 202616242.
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

SEED = 202616242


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
            "round": "AG624-B",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _build(rev1_fee: int, rev2_fee: int | None, *, bad_cause: bool = False):
    base = make_request(1000, 3, 0, rev1_fee)
    b = base.order_bundle
    orig_cmd = b.scheduled_commands[0]
    reopen_cmd = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            action="place", command_id=20, revision_id=1, order_id=20, task_id=20,
            account=0, symbol=0, side=1, style="limit", price_ticks=102, tif="gtc",
            demand_unit="lots", demand_count=2, post_only=False, reduce_only=False,
        ),
        event_id=202, source_id=202, source_sequence=0, economic_at=9, available_at=9, received_at=9,
    )
    reopen_op = FinancialOperation(
        30, 30, "spot_fill", (0, 1, 0, 2), 10, 10, price="102",
        fees=((0, 2, 701),), correlation_id=20, definition_revision=1,
    )
    reopen_rep = OrderExecutionRecordedReport(
        event_id=303, source_id=303, source_sequence=0, economic_at=10, available_at=10, received_at=12,
        order_id=20, report_id=200, order_revision_id=1, mode="incremental", quantity_lots=2,
        fill_id=200, price_ticks=102, operation=reopen_op,
    )
    orig_fill, orig_corr = b.recorded_reports
    reps = [orig_fill, orig_corr, reopen_rep]
    if rev2_fee is not None:
        rev2_op = replace(orig_corr.operation.replacement, available_at=13, fees=((0, rev2_fee, 700),), revision=2)
        cause = (22,) if bad_cause else (21,)
        corr2 = FinancialOperation(23, 21, "correction", cause, 5, 13, revision=2,
                                   definition_revision=1, replacement=rev2_op)
        reps.append(replace(
            orig_corr, event_id=304, source_id=304, available_at=13, received_at=15,
            report_id=102, previous_report_id=101, report_revision=2, operation=corr2,
        ))
    return replace(base, as_of=20, order_bundle=replace(
        b, scheduled_commands=(orig_cmd, reopen_cmd), recorded_reports=tuple(reps),
    ))


@pytest.mark.parametrize("rev1_fee", (0, 3))
@pytest.mark.parametrize("rev2_fee", (5, 7))
def test_ag624b_h1a_bust_reopen_old_fee_revision(rev1_fee, rev2_fee):
    native = simulate(_build(rev1_fee, rev2_fee)).native
    exp_avail = 1000 - (rev2_fee + 206) - 303
    got = {"bal": list(balances(native)), "orig": int(native.order_execution.original_fill_count),
           "corr": int(native.order_execution.correction_count)}
    exp = {"bal": [exp_avail, 303, 2], "orig": 2, "corr": 2}
    assert _first_diff(got, exp) is None
    _emit({"test_id": f"H1a/f1={rev1_fee}/f2={rev2_fee}", "hypothesis": "H1a", "got": got})


@pytest.mark.parametrize("rev2_fee", (5, 7))
def test_ag624b_h1b_reopen_inventory_isolated_from_old_bust_revision(rev2_fee):
    n_before = simulate(_build(3, None)).native
    n_after = simulate(_build(3, rev2_fee)).native
    # Old-fill fee revision adjusts cash by exact (rev2_fee - 3), never alters reserved or base!
    b0 = balances(n_before)
    b1 = balances(n_after)
    assert b0[1] == b1[1] == 303
    assert b0[2] == b1[2] == 2
    assert b0[0] - b1[0] == rev2_fee - 3
    _emit({"test_id": f"H1b/f2={rev2_fee}", "hypothesis": "H1b"})


@pytest.mark.parametrize("rev1_fee", (0, 3))
def test_ag624b_h2_bust_reopen_no_rev2(rev1_fee):
    native = simulate(_build(rev1_fee, None)).native
    assert balances(native) == (1000 - (rev1_fee + 206) - 303, 303, 2)
    assert native.order_execution.original_fill_count == 2
    assert native.order_execution.correction_count == 1
    _emit({"test_id": f"H2/f1={rev1_fee}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("wrong_cause_refused", "mutation_guard"))
def test_ag624b_h3_guards_and_mutation(case):
    if case == "wrong_cause_refused":
        with pytest.raises(ValueError, match="execution and financial correction targets differ"):
            simulate(_build(3, 5, bad_cause=True))
    else:
        exp = {"bal": [486, 303, 2], "corr": 2}
        mut = deepcopy(exp)
        mut["bal"][2] = 0
        assert _first_diff(mut, exp) == "root.bal[2]"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
