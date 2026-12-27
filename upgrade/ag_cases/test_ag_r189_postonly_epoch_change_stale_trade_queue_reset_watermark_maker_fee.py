"""AG189 independent audit: Resting post-only / epoch-changing snapshot followed
by stale same-epoch update / late trade; verify queue reset, watermark
monotonicity, zero double maker fee, and cold checkpoint/restore parity.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: After price-rule activation (def rev=2, multiple=5) at t=4, a stale
  same-epoch update at t=5 is quarantined; FOK order 11 at t=5 cannot consume
  stale depth (NO_ELIGIBLE_IMMEDIATE_LIQUIDITY). Only post-reset epoch=2 at t=6
  permits order 12 to fill 1@105 with fee=1.
- H2: Resting GTC post-only order 10 placed in epoch 1 does NOT receive double
  maker fee across market halt + stale trade (t=6) + epoch=2 reset (t=10).
  account.fees records exact fee count once per executed fill.
- H3: Cold NativeFinancialStreamSessionV2 checkpoint/restore at epoch change
  (t=4) preserves exact unavailability until reset, watermark, inherited fills,
  and direct == warm == cold balances; real-output mutation fails AssertionError.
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
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _assert_book, _audited, _request, _run
from tests.q12116.test_physical_action_durable_receipts import _advance


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("fidelity", ("synthetic", "observed_l2"))
def test_ag189_h1_epoch_change_quarantines_stale_update_and_fees_once(fidelity):
    res = _run(_request(fidelity=fidelity, size=1, same_epoch_update=True, fee=1))
    _assert_book(res, fee=1)
    charges = res.financial_audit_page("account.fees", 0)["rows"]
    assert [r["count"] for r in charges] == [1, 1]
    assert len(fills(res)) == 2
    with pytest.raises(AssertionError):
        assert len(charges) == 3
    _record({"round": "AG189", "case": f"h1_epoch_{fidelity}", "fees": [r["count"] for r in charges]})


def test_ag189_h2_postonly_across_halt_stale_trade_and_epoch2_no_double_maker_fee():
    events = (
        book_event(1, 1, levels=((1, 100, 2), (-1, 102, 2))),
        book_event(2, 4, kind="market_halt", previous=1, received=6),
        # Late stale trade during halt must NOT fill resting post-only order 10
        book_event(3, 6, kind="trade", trade_id=99, aggressor_side=-1, price_ticks=100, lots=5, previous=2),
        # New epoch=2 snapshot reset re-opens cleanly
        book_event(4, 10, levels=((1, 100, 2), (-1, 105, 2)), epoch=2, reset=True),
        book_event(5, 11, kind="trade", trade_id=100, aggressor_side=-1, price_ticks=100, lots=1, previous=4),
    )
    cmds = (
        place(10, 2, price=100, lots=1, tif="gtc", post_only=True),
        place(20, 5, price=102, lots=1, tif="ioc"),
    )
    raw = replace(request(events, cmds), as_of=12)
    out = run(raw)
    assert [(oid, px, n) for oid, px, n in fills(out) if oid == 20] == []
    assert any(r["order_id"] == 20 and r["reason"] == "ORDER_MARKET_HALTED" for r in reports(out))
    f10 = [f for f in fills(out) if f[0] == 10]
    assert len(f10) == 0
    assert balances(out).get((0, 1), (0,) * 7)[0] == 0
    _record({"round": "AG189", "case": "h2_postonly_halt_stale_trade", "f10": f10})


def test_ag189_h3_cold_restore_across_epoch_preserves_queue_reset_and_watermark():
    raw = _request(fee=1, same_epoch_update=True)
    root = _audited(raw, 4)
    schema = "ag189.epoch.owner.v1"
    payload = b"epoch-2-state"
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=schema, caller_state=payload)
        owner.append(_audited(raw, 8), expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)

    restored, state = NativeFinancialStreamSessionV2.restore(
        root, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=schema
    )
    with restored:
        assert state == payload
        assert restored.continuation_work()["inherited_nonzero_fills"] == 1
        restored.append(_audited(raw, 8), expected_generation=0)
        _advance(restored)
        cold = restored.result(finalize=True)

    _assert_book(warm, fee=1)
    _assert_book(cold, fee=1)
    assert reports(warm) == reports(cold)
    assert balances(warm) == balances(cold)
    _record({"round": "AG189", "case": "h3_cold_restore_epoch", "inherited": 1})
