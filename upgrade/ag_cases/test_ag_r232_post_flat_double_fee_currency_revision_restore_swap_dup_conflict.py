"""AG232 independent audit: Post-flat chain of TWO fee currency revisions
(operation_id=25 at available_at=19, operation_id=26 at available_at=24)
changing fee currency twice ((0,3)->(1,-2) and (1,4)->(0,3)). Cold restore
BETWEEN rev 1 and rev 2 (cuts=(6, 18, 21, 42) vs (42,)), swapped receipt order
(times in ((18, 26, 30), (18, 30, 26))), duplicate idempotent replay, and
conflicting payload guard (DuplicateConflict). Verifies EVERY wallet & read
cutoff per revision strictly via independent Decimal oracle (WT=YES imports only).

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261232.
Route: NativeFinancialStreamSessionV2(execution_source='recorded_reports')
       via tests.q12116.test_recorded_three_session_fx._foreign_tape.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_recorded_three_session_fx import _balances, _foreign_tape, _run
from tests.q12116.test_recorded_three_session_restatement import _rows

SEED = 20261232


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _fee(charge: tuple[int, int], wallet: int) -> int:
    return charge[1] if charge[0] == wallet else 0


def _double_fee_chain(
    first: tuple[int, int] = (0, 3),
    last: tuple[int, int] = (1, -2),
    times: tuple[int, int, int] = (18, 30, 26),
    *,
    retry: bool = False,
    cross: bool = True,
):
    whole, plan = _foreign_tape(charges=(last[1],) if last[0] == 1 else (), cross=cross)
    d = whole.financial
    b = d.order_bundle
    rows = list(b.recorded_reports)
    rows[2] = replace(rows[2], received_at=times[0])
    r = rows.pop()

    def _change(row, i: int, at: int, charge: tuple[int, int], received: int):
        ccy, count = charge
        op = row.operation
        new = replace(
            op.replacement,
            revision=i,
            available_at=at,
            fees=((ccy, count, 700),) if count else (),
        )
        chg = replace(op, operation_id=24 + i, revision=i, available_at=at, replacement=new)
        return replace(
            row,
            event_id=305 + i,
            source_id=305 + i,
            report_id=104 + i,
            previous_report_id=102 if i == 1 else 105,
            report_revision=i,
            available_at=at,
            received_at=received,
            operation=chg,
        )

    one = _change(r, 1, 19, first, times[1])
    two = _change(one, 2, 24, last, times[2])
    rows.extend((one, two))
    if retry:
        rows.extend(
            replace(row, event_id=880 + i, source_id=880 + i)
            for i, row in enumerate((one, two))
        )
    return replace(whole, financial=replace(d, order_bundle=replace(b, recorded_reports=tuple(rows)))), plan


def _compare_wallets(got_w0: Decimal, got_w1: Decimal, exp_w0: Decimal, exp_w1: Decimal):
    assert got_w0 == exp_w0, (got_w0, exp_w0)
    assert got_w1 == exp_w1, (got_w1, exp_w1)


@pytest.mark.parametrize("first,last", [((0, 3), (1, -2)), ((1, 4), (0, 3))])
@pytest.mark.parametrize("cuts", [(42,), (6, 18, 21, 42)])
def test_ag232_h1_double_fee_currency_revision_restore_between_revs(first, last, cuts):
    _, outs = _run(*_double_fee_chain(first, last, retry=len(cuts) > 1), cuts)
    postings = [x for out in outs for x in _rows(out, "account.cash_postings")]
    for oid, prev, new, at in [(25, (1, 2), first, 19), (26, first, last, 24)]:
        moved = [x for x in postings if x["operation_id"] == oid]
        assert moved and all(x["account"] == 0 and x["available_at"] == at and x["economic_at"] == 12 for x in moved)
        for w in (0, 1):
            delta = sum(x["after_count"] - x["before_count"] for x in moved if x["currency"] == w and x["bucket"] == "Available")
            assert delta == _fee(prev, w) - _fee(new, w), (oid, w, delta)

    if len(outs) > 1:
        for snap, chg in zip(outs[1:3], [(1, 2), first], strict=True):
            b = _balances(snap)
            _compare_wallets(b[0, 0][0], b[0, 1][0], Decimal(98 - _fee(chg, 0)), Decimal(100 - _fee(chg, 1)))

    final = _balances(outs[-1])
    exp_cash = Decimal(98 - _fee(last, 0) + 5 * (100 - _fee(last, 1)))
    _compare_wallets(final[0, 0][0], final[0, 1][0], exp_cash, Decimal(0))
    assert final[1, 0][0] == Decimal(605)
    assert final[1, 1][0] == Decimal(0)

    with pytest.raises(AssertionError):
        _compare_wallets(final[0, 0][0] + Decimal(1), final[0, 1][0], exp_cash, Decimal(0))

    _record({"round": "AG232", "tag": "ENGINE", "first": first, "last": last, "cuts": list(cuts), "cash": int(exp_cash)})


@pytest.mark.parametrize("times", [(18, 26, 30), (18, 30, 26)])
def test_ag232_h2_swapped_receipt_order_and_duplicate_idempotency(times):
    first, last = (0, 3), (1, -2)
    seen, outs = _run(*_double_fee_chain(first, last, times=times, retry=True, cross=False), (6, 21, 42))
    final = _balances(outs[-1])
    exp_cash = Decimal(98 - _fee(last, 0) + 5 * (100 - _fee(last, 1)))
    _compare_wallets(final[0, 0][0], final[0, 1][0], exp_cash, Decimal(0))
    seen_ts = {t for t, _ in seen}
    assert set(times) <= seen_ts, (times, seen_ts)
    _record({"round": "AG232", "tag": "ENGINE", "case": "swap_receipt", "times": list(times), "seen_ts": sorted(seen_ts)})


def test_ag232_h3_conflicting_duplicate_revision_guard():
    whole, plan = _double_fee_chain(first=(0, 3), last=(1, -2))
    d = whole.financial
    b = d.order_bundle
    *prefix, last_rep = b.recorded_reports
    conflict_op = replace(last_rep.operation, replacement=replace(last_rep.operation.replacement, fees=((0, -2, 700),)))
    conflict_rep = replace(last_rep, event_id=888, source_id=888, operation=conflict_op)
    bad = replace(whole, financial=replace(d, order_bundle=replace(b, recorded_reports=(*prefix, last_rep, conflict_rep))))
    with pytest.raises(ValueError, match="DuplicateConflict"):
        _run(bad, plan, (6, 21, 42))
    _record({"round": "AG232", "tag": "GUARD", "case": "DuplicateConflict"})
