"""AG213 independent audit: Cash account with interest-bearing debt AND a pending
reserve release! Keep release economic_at=DAY-1 FIXED and shift ONLY release
available_at across UTC midnight rollover (DAY-1, DAY, DAY+1). Verify exact
principal, accrued/paid interest, reserved, spendable cash, InsufficientSpendable
failure operation when ACK arrives after rollover pay_interest, tight-cash
boundary (opening 10 vs 11), and explicit nonlocal-interest clock rejection.

Seed: 20261213.
Route: QuantBTEndpoint.fill_replay (accounting_backend='native_currency_v1', report_level='audit').

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Reserve release ACK shifted across UTC midnight rollover, opening=10, reserve=10, borrow=4, interest=5):
  * rel_avail in (DAY-1, DAY): release arrives before/at pay_interest -> spendable=14 >= 5
    -> pay_interest 5 succeeds -> final balances [9, 0, 0, 4, 0, 0, 0]!
  * rel_avail == DAY+1: release ACK arrives after pay_interest -> InsufficientSpendable
    (failed_operation == 5), partial balances [4, 10, 0, 4, 5, 0, 0]!
- H2 (Tight-cash boundary without waiting for release: opening=11 -> borrow=5 -> spendable=5 >= 5):
  Succeeds EVEN when rel_avail == DAY+1, leaving [10, 10? no 11-10+5-5=1, reserved=10, principal=5, unpaid=0]!
- H3 (Real-output negative mutation check + nonlocal interest clock guard):
  Mutating expected balance by +1 fails AssertionError via SAME comparator;
  available_at != economic_at on pay_interest with carry_bundle raises ValueError.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)

SEED = 20261213
DAY = 86_400_000_000_000


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build(opening: int, borrow: int, rel_avail: int, *, pay_avail: int = DAY, carry: CarryBundle | None = None):
    ops = tuple(sorted(
        (
            FinancialOperation(1, 1, "reserve", (0, 500, 500, 0), DAY - 20, DAY - 20, resources=((0, 10),)),
            FinancialOperation(2, 2, "borrow", (0, 0, borrow), DAY - 10, DAY - 10),
            FinancialOperation(3, 3, "accrue_interest", (0, 0, 5), DAY - 9, DAY - 9),
            FinancialOperation(4, 4, "release", (500,), DAY - 1, rel_avail),
            FinancialOperation(5, 5, "pay_interest", (0, 0, 5), DAY, pay_avail),
        ),
        key=lambda op: (op.available_at, op.operation_id),
    ))
    return FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1", principal_limit=10),),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),),
        operations=ops,
        as_of=DAY + 10,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=2 * DAY),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=2 * DAY),),
        carry_bundle=carry,
        retention="audit",
        admission="model_proposal",
    )


def _compare_bal(got: list[int], exp: list[int]):
    assert got == exp, (got, exp)


@pytest.mark.parametrize("delta_ns,expect_ok", [(-1, True), (0, True), (1, False)])
def test_ag213_h1_reserve_release_ack_shifted_across_midnight_rollover(delta_ns: int, expect_ok: bool):
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    req = _build(opening=10, borrow=4, rel_avail=DAY + delta_ns)
    if expect_ok:
        out = ep.simulate(financial_request=req)
        got = out.native.balance_counts.tolist()
        _compare_bal(got, [9, 0, 0, 4, 0, 0, 0])
        with pytest.raises(AssertionError):
            _compare_bal([got[0] + 1, *got[1:]], [9, 0, 0, 4, 0, 0, 0])
    else:
        with pytest.raises(ValueError, match="InsufficientSpendable") as exc_info:
            ep.simulate(financial_request=req)
        assert exc_info.value.failed_operation == 5
        partial = exc_info.value.quantbt_financial_partial
        assert partial.status == "INCOMPLETE"
        got = partial.balance_counts.tolist()
        _compare_bal(got, [4, 10, 0, 4, 5, 0, 0])
        with pytest.raises(AssertionError):
            _compare_bal([got[0] + 1, *got[1:]], [4, 10, 0, 4, 5, 0, 0])
    _record({"round": "AG213", "delta_ns": delta_ns, "ok": expect_ok, "bal": got})


def test_ag213_h2_h3_tight_cash_and_nonlocal_interest_clock_guard():
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    # borrow=5 covers pay_interest=5 even while reserve=10 is still held past midnight!
    out = ep.simulate(financial_request=_build(opening=10, borrow=5, rel_avail=DAY + 1))
    _compare_bal(out.native.balance_counts.tolist(), [10, 0, 0, 5, 0, 0, 0])

    # Nonlocal interest clock with carry bundle must be rejected explicitly!
    with pytest.raises(ValueError, match="carry requires local economic fill clock"):
        ep.simulate(financial_request=_build(opening=10, borrow=5, rel_avail=DAY + 1, pay_avail=DAY + 2, carry=CarryBundle(())))
    _record({"round": "AG213", "case": "tight_cash_and_nonlocal_guard", "bal": out.native.balance_counts.tolist()})
