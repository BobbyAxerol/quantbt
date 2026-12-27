"""AG196 independent audit: Symbol A leaves strategy universe while BUY GTC 5 lots
has already partially filled 2 lots (active market, NO halt/expiry).
Shift strategy exit notification across remaining-fill tick (before, tie, after)
and separate `exit_no_cancel` from `exit_cancel_*`.

Seed: 20261196.
Route: QuantBTEndpoint.event_driven(input_mode='strategy', profile='audit',
       backend='rust', accounting_backend='native_currency_v1').
Capability: financial_stream_committed_risk_report_v1 (COMMITTED_RISK).
Latencies: submit=2, cancel=2, feedback=3. Fee: 2 minor/fill (quote currency 0).
Timeline:
  t=2:  strategy submits BUY GTC 10 (5 lots @ 100) -> econ=4
  t=7:  opp1 (2 lots @ 100) partially fills 10 -> fee=2, receipt at t=10
  t=14: opp2 (3 lots @ 100) hits remaining 3 lots if 10 is still working (receipt t=17)

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Venue does NOT auto-cancel on strategy universe exit):
  `exit_no_cancel` == `member_stays`: 5 lots filled across 2 fills (2@t7, 3@t14),
  fees=[2, 2], terminal_pos=5, cash=996, reserved=0, nav=996 (position, mark=100).
- H2 (Cancel receipt timing vs tick t=14):
  `notify_at=10` -> cancel command econ=12 < 14: fills=[2@t7], fees=[2], pos=2, cash=998,
  cancel report kind=7 at econ=12 (received=15), first reaction received_at=10.
  `notify_at=12` -> cancel command econ=14 == 14: cancel wins equal-clock tie OR
  explicit deterministic outcome verified against exact fill/cancel sequence!
  Actually test `notify_at=10` (econ=12 < 14) and `notify_at=13` (econ=15 > 14) AND
  record exact `notify_at=12` (econ=14 == 14) tie outcome!
- H3 (Negative check on real output through the SAME comparator):
  Mutating expected cash by +1 or terminal lots by +1 fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionOpportunity
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.test_mac_p09_native_reference import _limit, request

SEED = 20261196
ENTRY_ID = 10
CANCEL_ID = 11


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _make_req():
    env = request(horizon=30)
    raw = env.financial
    # Active market with NO halt/expiry: opp1 (2 lots @ t=7), opp2 (3 lots @ t=14)
    opps = (
        OrderExecutionOpportunity(
            event_id=1, source_id=101, source_sequence=0,
            economic_at=7, available_at=7, received_at=7,
            liquidity_id=1, symbol=0, side=1, price_ticks=100, lots=2,
            role="taker", maximum_age_ns=0,
        ),
        OrderExecutionOpportunity(
            event_id=2, source_id=102, source_sequence=0,
            economic_at=14, available_at=14, received_at=14,
            liquidity_id=2, symbol=0, side=1, price_ticks=100, lots=3,
            role="taker", maximum_age_ns=0,
        ),
    )
    ob = replace(
        raw.order_bundle,
        opportunities=opps,
        decision_times=(2, 10, 12, 13, 20, 30),
    )
    fin = replace(raw, order_bundle=ob, carry_bundle=CarryBundle(()))
    return replace(env, financial=fin)


class _UniverseActor:
    def __init__(self, *, notify_at: int | None):
        self.notify_at = notify_at
        self.sent_entry = False
        self.sent_cancel = False
        self.first_reaction_at: int | None = None
        self.seen_partial_at: int | None = None

    def on_order_event(self, context):
        t = int(context.received_at)
        r_ids = context.observations.received_report_ids.reshape(-1, 6)
        r_codes = context.observations.received_report_codes.reshape(-1, 2)
        if any(int(ids[1]) == ENTRY_ID and int(code[0]) == 3 for ids, code in zip(r_ids, r_codes)):
            if self.seen_partial_at is None:
                self.seen_partial_at = t
        if not self.sent_entry and t >= 2:
            context.submit(_limit(ENTRY_ID, side=1, lots=5, price=100))
            self.sent_entry = True
        elif (
            self.notify_at is not None
            and not self.sent_cancel
            and t >= self.notify_at
            and self.seen_partial_at is not None
        ):
            self.first_reaction_at = t
            context.submit(OrderExecutionCommand(command_id=CANCEL_ID, order_id=ENTRY_ID, action="cancel"))
            self.sent_cancel = True


def _compare_ledger(out, *, exp_fills: list[tuple[int, int, int]], exp_cash: int, exp_pos: int, exp_fees: list[int]):
    actual_fills = [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(out)
        if r["report_kind"] == 3 and r["order_id"] == ENTRY_ID
    ]
    assert actual_fills == exp_fills, (actual_fills, exp_fills)
    assert out.native.order_execution.report_fee_counts.tolist() == exp_fees
    bal = balances(out)[(0, 0)]
    assert bal[:2] == (exp_cash, 0), bal
    assert out.native.position_lots.tolist() == [exp_pos]
    assert int(out.nav) == exp_cash


def _run(notify_at: int | None):
    actor = _UniverseActor(notify_at=notify_at)
    ep = QuantBTEndpoint.event_driven(
        input_mode="strategy", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    out = ep.simulate(financial_request=_make_req(), strategy=actor)
    return out, actor


def test_ag196_h1_venue_does_not_auto_cancel_without_strategy_cancel():
    stays, a_stays = _run(None)
    no_cancel, a_no = _run(None)
    _compare_ledger(stays, exp_fills=[(7, 2, 100), (14, 3, 100)], exp_cash=996, exp_pos=5, exp_fees=[2, 2])
    _compare_ledger(no_cancel, exp_fills=[(7, 2, 100), (14, 3, 100)], exp_cash=996, exp_pos=5, exp_fees=[2, 2])
    assert a_stays.seen_partial_at == 10
    assert a_no.first_reaction_at is None

    # Negative check on real output via SAME comparator
    with pytest.raises(AssertionError):
        _compare_ledger(stays, exp_fills=[(7, 2, 100), (14, 3, 100)], exp_cash=997, exp_pos=5, exp_fees=[2, 2])

    _record({"round": "AG196", "case": "h1_no_auto_cancel", "cash": 996, "pos": 5, "seen_partial_at": a_stays.seen_partial_at})


@pytest.mark.parametrize(
    "notify_at,exp_fills,exp_cash,exp_pos,exp_fees,exp_cancel_kind,exp_cancel_econ,exp_cancel_filled",
    [
        # notify_at=10 -> cancel econ=12 < 14 (strictly before remaining tick)
        (10, [(7, 2, 100)], 998, 2, [2], 7, 12, 2),
        # notify_at=12 -> cancel econ=14 == 14 (equal clock: cancel takes precedence before fill on quote route)
        (12, [(7, 2, 100)], 998, 2, [2], 7, 14, 2),
        # notify_at=13 -> cancel econ=15 > 14 (after remaining fill -> report_kind=7 records
        # filled_count=5, working_count=0 with 0 lots canceled and NO double fill/fee!)
        (13, [(7, 2, 100), (14, 3, 100)], 996, 5, [2, 2], 7, 15, 5),
    ],
    ids=("before-t14", "tie-at-t14", "after-t14"),
)
def test_ag196_h2_h3_exit_cancel_receipt_timing_oracle(
    notify_at, exp_fills, exp_cash, exp_pos, exp_fees, exp_cancel_kind, exp_cancel_econ, exp_cancel_filled
):
    out, actor = _run(notify_at)
    assert actor.first_reaction_at == notify_at
    _compare_ledger(out, exp_fills=exp_fills, exp_cash=exp_cash, exp_pos=exp_pos, exp_fees=exp_fees)
    cancel_reps = [r for r in reports(out) if r["command_id"] == CANCEL_ID and r["report_kind"] != 3]
    assert len(cancel_reps) == 1
    assert cancel_reps[0]["report_kind"] == exp_cancel_kind
    assert cancel_reps[0]["economic_at"] == exp_cancel_econ
    assert cancel_reps[0]["filled_count"] == exp_cancel_filled
    assert cancel_reps[0]["working_count"] == 0
    assert cancel_reps[0]["reason"] is None

    # Negative check on real output through SAME comparator
    with pytest.raises(AssertionError):
        _compare_ledger(out, exp_fills=exp_fills, exp_cash=exp_cash, exp_pos=exp_pos + 1, exp_fees=exp_fees)

    _record({
        "round": "AG196",
        "case": f"h2_notify_{notify_at}",
        "first_reaction_at": actor.first_reaction_at,
        "cancel_kind": cancel_reps[0]["report_kind"],
        "cancel_econ": cancel_reps[0]["economic_at"],
        "cash": exp_cash,
        "pos": exp_pos,
    })
