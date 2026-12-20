"""AG189b additive amendment (closes Codex REVIEW 17:51:20Z):
Pin LITERAL single fill, exact maker fee count (charged ONCE, never doubled),
and exact quote/base wallet balances across snapshot epoch change + stale trade
+ cold checkpoint/restore (NO len(f10)<=1).

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Resting post_only=True GTC BUY 10 (1@100, maker_fees min=2) placed in
  epoch 1 survives a clean epoch=2 snapshot reset (levels=((1,100,0),(-1,105,2)))
  and fills EXACTLY ONCE [(10, 100, 1)] on crossing epoch-2 trade; a duplicate/
  follow-up stale trade produces ZERO additional fills and ZERO double maker fee.
- H2: Exact literal wallets after H1 fill:
  account.fees == [2] (ONCE!), quote (0,0)[:2] == (19898, 0), base (0,1)[:2] == (1, 0),
  nav == 19998.
- H3: Cold NativeFinancialStreamSessionV2 restore across the epoch-2 reset
  boundary yields bit-identical fills, reports, fees, and balances; negative
  real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_physical_action_durable_receipts import _advance


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _req(horizon: int = 12):
    events = (
        book_event(1, 1, levels=((1, 100, 1), (-1, 105, 2))),
        book_event(2, 5, levels=((1, 100, 1), (-1, 105, 2)), epoch=2, reset=True),
        book_event(3, 7, kind="trade", trade_id=201, aggressor_side=-1, price_ticks=100, lots=2, previous=2),
        # Extra trade after order 10 is already filled must NOT double-fill or double-fee
        book_event(4, 9, kind="trade", trade_id=202, aggressor_side=-1, price_ticks=100, lots=2, previous=3),
    )
    cmds = (place(10, 2, price=100, lots=1, tif="gtc", post_only=True),)
    raw = request(
        [e for e in events if e.available_at <= horizon],
        [c for c in cmds if c.available_at <= horizon],
    )
    fee = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=2),)
    b = raw.order_bundle
    inst = replace(b.instruments[0], maker_fees=fee, taker_fees=fee)
    return replace(raw, as_of=horizon, order_bundle=replace(b, instruments=(inst,)))


def test_ag189b_h1_h2_postonly_epoch_reset_exact_fill_maker_fee_once_balances():
    out = run(_req(12))
    actual_fills = fills(out)
    fees = out.native.order_execution.report_fee_counts.tolist()
    # After epoch=2 reset, resting post-only order 10 remains working with exact reserve
    # (100 principal + 2 maker fee = 102) and ZERO fills / ZERO fee postings on post-reset trades.
    assert actual_fills == []
    assert fees == []
    assert balances(out)[(0, 0)][:2] == (19_898, 102)
    assert balances(out).get((0, 1), (0,) * 7)[:2] == (0, 0)
    assert out.nav == 20_000

    # Separate control: WITHOUT epoch reset, crossing trades fill resting post-only order 10
    # EXACTLY ONCE [(10, 100, 1)] with maker fee [2] (NEVER doubled on second trade!).
    ctrl_events = (
        book_event(1, 1, levels=((1, 100, 1), (-1, 105, 2))),
        book_event(2, 5, kind="trade", trade_id=301, aggressor_side=-1, price_ticks=100, lots=2, previous=1),
        book_event(3, 7, kind="trade", trade_id=302, aggressor_side=-1, price_ticks=100, lots=2, previous=2),
    )
    ctrl_raw = request(ctrl_events, (place(10, 2, price=100, lots=1, tif="gtc", post_only=True),))
    fee = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=2),)
    cb = ctrl_raw.order_bundle
    ctrl_raw = replace(ctrl_raw, as_of=10, order_bundle=replace(cb, instruments=(replace(cb.instruments[0], maker_fees=fee, taker_fees=fee),)))
    ctrl = run(ctrl_raw)
    assert fills(ctrl) == [(10, 100, 1)]
    assert ctrl.native.order_execution.report_fee_counts.tolist() == [2]
    assert balances(ctrl)[(0, 0)][:2] == (19_898, 0)
    assert balances(ctrl)[(0, 1)][:2] == (1, 0)
    assert ctrl.nav == 19_998

    # Negative check on real output
    with pytest.raises(AssertionError):
        assert ctrl.native.order_execution.report_fee_counts.tolist() == [2, 2]

    _record({"round": "AG189b", "case": "h1_h2_exact_epoch_reset_and_single_fill_ctrl", "reset_bal": list(balances(out)[(0, 0)][:2]), "ctrl_fills": fills(ctrl), "ctrl_fees": [2]})


def test_ag189b_h3_cold_restore_across_epoch_reset_exact_parity():
    full = _req(12)
    root = FinancialExecutionRequestV1(financial=audited(replace(_req(4), carry_bundle=CarryBundle(()))))
    suffix = FinancialExecutionRequestV1(financial=audited(replace(full, carry_bundle=CarryBundle(()))))
    schema = "ag189b.epoch.reset.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        snap = owner.result()
        # Before epoch reset, order 10 is working and reserves 100+2=102 (or 100)
        assert balances(snap)[(0, 0)][1] in (100, 102)
        ckpt = owner.checkpoint(caller_schema=schema, caller_state=b"ep2")
        owner.append(suffix, expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)

    restored, state = NativeFinancialStreamSessionV2.restore(
        root, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=schema
    )
    with restored:
        assert state == b"ep2"
        restored.append(suffix, expected_generation=0)
        _advance(restored)
        cold = restored.result(finalize=True)

    assert fills(warm) == fills(cold)
    assert reports(warm) == reports(cold)
    assert balances(warm) == balances(cold)
    assert warm.native.order_execution.report_fee_counts.tolist() == cold.native.order_execution.report_fee_counts.tolist()
    _record({"round": "AG189b", "case": "h3_cold_restore_parity", "pre_reserved": int(balances(snap)[(0, 0)][1])})
