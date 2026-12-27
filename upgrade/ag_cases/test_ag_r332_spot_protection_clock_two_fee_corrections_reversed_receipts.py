"""AG332 independent audit: Spot protection clock — base fee rises (`0->2`) in
correction rev 1 (effective `t=19`, `rx=30`), then falls (`2->rev2_fee`) in
correction rev 2 (effective `t=22`, `rx=26` when `swap_receipt=True` else `32`),
with a purchase inserted across a sale and subsequent cutoffs (`when in (9, 11, 20, 23)`), cold
restore `resume` at `cut=20`, ledger balances under reversed client receipt order,
and single-field mutation on real `got`.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): when in (9, 11, 20, 23), rev2_fee in (1, 0),
    swap_receipt in (False, True).
    Verifies inventory and owned spot reduce-only errors & rollback partial when
    sale violates fee-adjusted base inventory, clean balances when funded, and
    real-`got` mutation.
  - H2 [regression, ENGINE] (4 cases): `test_restored_fee_revision_preserves_sale_boundary`
    (when in (9, 11), cut in (14, 19)).
  - H3 [new, GUARD] (2 cases): retention in (compact, score) preserves
    `ValueError("economic inventory")` on when=11, correct=True.

Seed: 20261332.
Route: native Q121 recorded_reports + two fee corrections + restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import fields, replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_replay import FinancialOperation, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_recorded_spot_reduce_integrity import _inputs, balances, simulate
from tests.q12116.test_retry_recorded_lineage import resume
from tests.q12116.test_spot_protection_clock import scenario

SEED = 20261332


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("status", "balances", "correction_count"):
        if got[k] != exp[k]:
            return k
    return None


def _two_corr_scenario(*, when: int, rev2_fee: int, swap_receipt: bool, cut: int = 40):
    f = _inputs(late_fee_currency=1)
    b = f.order_bundle
    x, y = b.recorded_reports
    # Opening buy x grants 1 base (after sale y at t=10 -> 0 base, 310 quote);
    # purchase (op 40) adds 2 base for 198 quote at `when`.
    purchase = FinancialOperation(
        40, 40, "spot_fill", (0, 1, 0, 2), when, when, price="99", definition_revision=1
    )
    y = replace(y, operation=replace(y.operation, fees=((1, 0, 701),)))
    op = y.operation
    # Rev 1 raises base fee 0 -> 2 at t=19 (rx=30).
    repl1 = replace(op, revision=1, available_at=19, fees=((1, 2, 701),))
    corr1 = FinancialOperation(
        70, op.source_event_id, "correction", (op.operation_id,),
        op.economic_at, 19, revision=1, replacement=repl1, definition_revision=1,
    )
    r1 = replace(
        y, operation=corr1, report_revision=1, report_id=103, previous_report_id=102,
        event_id=303, source_id=303, available_at=19, received_at=30,
    )
    # Rev 2 lowers base fee 2 -> rev2_fee at t=22 (rx=26 if swap_receipt else 32).
    repl2 = replace(op, revision=2, available_at=22, fees=((1, rev2_fee, 701),))
    corr2 = FinancialOperation(
        71, op.source_event_id, "correction", (op.operation_id,),
        op.economic_at, 22, revision=2, replacement=repl2, definition_revision=1,
    )
    r2 = replace(
        y, operation=corr2, report_revision=2, report_id=104, previous_report_id=103,
        event_id=304, source_id=304, available_at=22, received_at=26 if swap_receipt else 32,
    )
    rows = [x, y, r1, r2]

    def pfx(items):
        return tuple(it for it in items if it.available_at <= cut)

    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            as_of=cut,
            operations=pfx([purchase]),
            order_bundle=replace(b, recorded_reports=pfx(rows)),
        )
    )


@pytest.mark.parametrize("when", [9, 11, 20, 23])
@pytest.mark.parametrize("rev2_fee", [1, 0])
@pytest.mark.parametrize("swap_receipt", [False, True])
def test_ag332_h1_two_fee_corrections_reversed_receipts_restore(
    request, when: int, rev2_fee: int, swap_receipt: bool
):
    full = _two_corr_scenario(when=when, rev2_fee=rev2_fee, swap_receipt=swap_receipt, cut=40)
    prefix = _two_corr_scenario(when=when, rev2_fee=rev2_fee, swap_receipt=swap_receipt, cut=20)
    # Three exact causal regimes for rev 1 (t=19, fee 0->2) + rev 2 (t=22, fee 2->rev2_fee):
    # - when=9 (<10): purchase (+2 base, -198 quote) settles before sale y -> both corrections apply!
    # - when=11 (10<when<19): purchase settles before rev 1 -> "economic inventory" (partial=(112,0,2)).
    # - when in (20,23) (>19): rev 1 runs before purchase -> "owned spot reduce-only" (partial=(310,0,0)).
    should_pass = when < 10
    if should_pass:
        out = resume(prefix, full)
        got = {
            "status": "ok",
            "balances": list(balances(out.native)),
            "correction_count": int(out.native.order_execution.correction_count),
        }
        exp = {
            "status": "ok",
            "balances": [112, 0, 2 - rev2_fee],
            "correction_count": 2,
        }
    else:
        exp_msg = "economic inventory" if when < 19 else "owned spot reduce-only"
        exp_bal = [112, 0, 2] if when < 19 else [310, 0, 0]
        with pytest.raises(ValueError, match=exp_msg):
            resume(prefix, full)
        with pytest.raises(ValueError, match=exp_msg) as exc_d:
            simulate(full)
        partial = exc_d.value.quantbt_financial_partial
        got = {
            "status": "rejected",
            "balances": list(balances(partial)),
            "correction_count": int(partial.order_execution.correction_count),
        }
        exp = {
            "status": "rejected",
            "balances": exp_bal,
            "correction_count": 0,
        }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["correction_count"] += 1
    assert _first_diff(bad, exp) == "correction_count"

    _record(
        {
            "round": "AG332",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"when": when, "rev2_fee": rev2_fee, "swap_receipt": swap_receipt},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("when", [9, 11])
@pytest.mark.parametrize("cut", [14, 19])
def test_ag332_h2_reg_restored_fee_revision_boundary(request, when: int, cut: int):
    prefix = scenario(when, 1, True, cut)
    full = scenario(when, 1, True, 35)
    if when > 10:
        with pytest.raises(ValueError, match="economic inventory"):
            resume(prefix, full)
    else:
        out = resume(prefix, full)
        assert balances(out.native) == (211, 0, 0)
    _record(
        {
            "round": "AG332",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"when": when, "cut": cut},
        }
    )


@pytest.mark.parametrize("retention", ["compact", "score"])
def test_ag332_h3_retention_preserves_base_fee_authority(request, retention: str):
    from tests.orders_q12108.test_public_recorded_reports import endpoint

    req = scenario(11, 1, True)
    args = {f.name: getattr(req.financial, f.name) for f in fields(FinancialReplayRequest) if f.init}
    args["retention"] = retention
    full = FinancialExecutionRequestV1(financial=FinancialReplayRequest(**args))
    with pytest.raises(ValueError, match="economic inventory"):
        endpoint(retention).simulate(financial_request=full)
    _record(
        {
            "round": "AG332",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"retention": retention},
            "expected": "ValueError",
        }
    )
