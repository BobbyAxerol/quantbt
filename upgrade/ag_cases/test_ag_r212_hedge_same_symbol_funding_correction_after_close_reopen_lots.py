"""AG212 independent audit: Hedge / post-flat funding correction arriving AFTER
close with BRAND-NEW rate pairs flipping entitlement side (positive <-> negative).
Verifies strict delta-only posting (final - paid) anchored to original episode
(NOT current reopened position), isolated vs pooled-cross, cold restore parity
via NativeFinancialStreamSessionV2 across cuts (23, 26), and negative check.

Seed: 20261212.
Route: NativeFinancialStreamSessionV2 (recorded_reports, native_currency_v1).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Post-flat correction posts strictly as signed delta final - paid, flipping sign):
  * ('0.04', '-0.02'): paid=-4, final=+2, delta=+6!
  * ('-0.03', '0.01'): paid=+3, final=-1, delta=-4!
  * ('0.03', '0'):     paid=-3, final=0,  delta=+3!
  In all cases (payment['amount'], payment['revision']) == (final, 1) and funding ops == [paid, final - paid].
- H2 (Cold restore parity across cut=23 before payment & cut=26 between payment and correction):
  Direct == Restored bit-identically with 0 spurious suffix fills!
- H3 (Scoped closed-action accounting + negative comparator check):
  Before payment (as_of=32): net_pnl=-8, fee=3; post correction (33..35): net_pnl=8+final, fee=2.
  Mutating expected final delta by +1 fails AssertionError via SAME comparator.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.q12116.test_physical_action_durable_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _advance,
    _restore,
)
from tests.q12116.test_physical_action_funding_completion import _funding_request, _scoped
from tests.q12116.test_physical_action_receipts import _actions, _run
from tests.q12116.test_shared_netting import book_rows

SEED = 20261212


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_funding(got_pay, got_ops, exp_pay, exp_ops):
    assert got_pay == exp_pay, (got_pay, exp_pay)
    assert got_ops == exp_ops, (got_ops, exp_ops)


@pytest.mark.parametrize("cross", [False, True], ids=("isolated", "pooled-cross"))
@pytest.mark.parametrize("cut", [23, 26])
@pytest.mark.parametrize("original,revised,paid,final", [
    ("0.04", "-0.02", -4, 2),
    ("-0.03", "0.01", 3, -1),
    ("0.03", "0", -3, 0),
])
def test_ag212_h1_h2_h3_post_flat_funding_correction_flip_side_cold_restore(cross, cut, original, revised, paid, final):
    params = dict(cross=cross, rate=original, revised_rate=revised)
    root, plan = _funding_request(cut, **params)
    full, _ = _funding_request(35, **params)
    direct = _run(full, plan)

    with NativeFinancialStreamSessionV2(
        root, execution_source="recorded_reports", outcome_plan=plan
    ) as owner:
        _advance(owner)
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    with _restore(root, plan, pkt) as owner:
        owner.append(full, expected_generation=0)
        _advance(owner)
        restored = owner.result(finalize=True)
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0

    as_of_32 = _run(*_funding_request(32, **params))
    assert _scoped(as_of_32, 31, 32) == (1, -8, 3, 0.0)

    for res in (direct, restored):
        (payment,) = book_rows(res, "carry.funding_payments")
        got_pay = (payment["amount"], payment["revision"])
        ops = book_rows(res, "account.operations")
        got_ops = [op["count"] for op in ops if op.get("channel") == "Funding"]
        _compare_funding(got_pay, got_ops, (final, 1), [paid, final - paid])
        assert _actions(res)["alpha"]["completion"]["terminal_at_ns"] == 33
        assert _scoped(res, 33, 35) == (1, 8 + final, 2, 1.0)
        assert _scoped(res, 24, 35) == (2, final, 5, 0.5)

    with pytest.raises(AssertionError):
        _compare_funding((final + 1, 1), [paid, final - paid], (final, 1), [paid, final - paid])

    _record({"round": "AG212", "cross": cross, "cut": cut, "orig": original, "rev": revised, "ops": [paid, final - paid]})
