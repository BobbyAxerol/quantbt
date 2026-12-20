"""AG230 independent audit: Disconnect (checkpoint/restore) BETWEEN funding
settlement (FUNDING_AT=11) and funding client receipt (FUNDING_RECEIPT_AT=16)
at CHECKPOINT_AT=13 via NativeFinancialStreamSessionV2! Compare canceling
resting exit BEFORE touch (t=12 -> effective t=14 < EXIT_AT=22), AFTER touch
(t=25 > EXIT_AT=22), and NO cancel. Verify exact clocks, reserve release,
funding paid strictly ONCE (never doubled across reconnect!), and terminal
order never resurrects!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [PARTIAL].
Note [PARTIAL]: NativeFinancialStreamSessionV2 exercises a resting exit order
canceled before/after touch around disconnect between funding settlement and
receipt; OrderExecutionCommand does not expose a separate triggered-unfilled
stop order style on this native stream route.
Seed: 20261230.
Route: NativeFinancialStreamSessionV2 (native_currency_v1, tests.test_mac_p09_native_reference.request).
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.test_mac_p09_native_reference import (
    CHECKPOINT_AT,
    EXIT_AT,
    FUNDING_AT,
    FUNDING_RECEIPT_AT,
    HORIZON,
    PAYMENT_ID,
    _limit,
    request as p09_request,
)

SEED = 20261230


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _drive_stream(session: NativeFinancialStreamSessionV2, sent: set[str], mode: str):
    views = []
    acct_clocks = []
    for _ in range(64):
        ctx = session.advance_orders()
        if ctx is None:
            break
        t = int(ctx.received_at)
        views.append(t)
        native = ctx
        for ids, clocks in zip(
            native.received_account_report_ids.reshape(-1, 2),
            native.received_account_report_times.reshape(-1, 3),
            strict=True,
        ):
            acct_clocks.append((t, int(ids[1]), int(clocks[0]), int(clocks[1]), int(clocks[2])))
        cmds = []
        if t >= 2 and "entry" not in sent:
            sent.add("entry")
            cmds.append(_limit(10, side=1, lots=3, price=100))
        if t >= 10 and "exit" not in sent:
            sent.add("exit")
            cmds.append(_limit(20, side=-1, lots=3, price=110))
        if mode == "cancel_before_touch" and t >= 12 and "cancel" not in sent:
            sent.add("cancel")
            cmds.append(OrderExecutionCommand(command_id=21, order_id=20, action="cancel"))
        if mode == "cancel_after_touch" and t >= 25 and "cancel" not in sent:
            sent.add("cancel")
            cmds.append(OrderExecutionCommand(command_id=21, order_id=20, action="cancel"))
        session.submit_orders(tuple(cmds))
    return views, acct_clocks


def _compare(
    got_funding: list[int],
    got_fills: list[tuple[int, int, int, int]],
    got_avail: int,
    got_res: int,
    exp_funding: list[int],
    exp_fills: list[tuple[int, int, int, int]],
    exp_avail: int,
    exp_res: int,
):
    assert got_funding == exp_funding, (got_funding, exp_funding)
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_avail == exp_avail, (got_avail, exp_avail)
    assert got_res == exp_res, (got_res, exp_res)


@pytest.mark.parametrize(
    "mode,exp_fills,exp_avail,exp_res,expect_exit_canceled",
    [
        # Entry: buy 3@100 (fee=2), funding=-3 -> 1000 - 2 - 3 = 995.
        ("cancel_before_touch", [(10, 3, 100, 7)], 995, 0, True),
        # Exit: sell 3@110 (+30 realized, fee=2) -> 995 + 30 - 2 = 1023.
        ("cancel_after_touch", [(10, 3, 100, 7), (20, -3, 110, EXIT_AT)], 1023, 0, False),
        ("no_cancel", [(10, 3, 100, 7), (20, -3, 110, EXIT_AT)], 1023, 0, False),
    ],
)
def test_ag230_h1_h2_h3_disconnect_between_funding_and_receipt_once_only(
    mode: str,
    exp_fills: list[tuple[int, int, int, int]],
    exp_avail: int,
    exp_res: int,
    expect_exit_canceled: bool,
):
    prefix = p09_request(CHECKPOINT_AT)
    full = p09_request(HORIZON)
    schema = "quantbt.test.ag230.v2"

    with NativeFinancialStreamSessionV2(prefix) as live:
        s_live: set[str] = set()
        v1, ac1 = _drive_stream(live, s_live, mode)
        # Funding receipt (t=16) MUST NOT leak before disconnect checkpoint (t=13)!
        assert all(pid != PAYMENT_ID for _, pid, _, _, _ in ac1), ac1
        pkt = live.checkpoint(caller_schema=schema, caller_state=b"ag230-v2")
        live.append(full, expected_generation=0)
        v2, ac2 = _drive_stream(live, s_live, mode)
        warm = live.result(finalize=True)

    restored, state = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema
    )
    with restored:
        assert state == b"ag230-v2"
        restored.append(full, expected_generation=0)
        s_cold = {"entry", "exit"} | ({"cancel"} if mode == "cancel_before_touch" else set())
        v3, ac3 = _drive_stream(restored, s_cold, mode)
        cold = restored.result(finalize=True)

    assert v2 == v3, (v2, v3)
    assert ac2 == ac3, (ac2, ac3)
    assert (FUNDING_RECEIPT_AT, PAYMENT_ID, FUNDING_AT, FUNDING_AT, FUNDING_RECEIPT_AT) in ac3, ac3
    assert balances(warm) == balances(cold)

    got_funding = [int(r["amount"]) for r in cold.financial_audit_page("carry.funding_payments", 0)["rows"]]
    got_f = [
        (int(r["order_id"]), int(r["side"]) * int(r["fill_delta_lots"]), int(r["fill_price_ticks"]), int(r["economic_at"]))
        for r in fills(cold)
    ]
    got_avail, got_res = map(int, balances(cold)[(0, 0)][:2])

    # Independent integer oracle check (funding posted strictly ONCE: [-3]).
    exp_funding = [-3]
    _compare(got_funding, got_f, got_avail, got_res, exp_funding, exp_fills, exp_avail, exp_res)

    reps_20 = [int(r["report_kind"]) for r in reports(cold) if int(r["order_id"]) == 20]
    if expect_exit_canceled:
        assert 7 in reps_20, reps_20
        assert not any(o == 20 for o, _, _, _ in got_f), got_f
    else:
        assert any(o == 20 for o, _, _, _ in got_f), got_f
        assert 7 not in reps_20, reps_20

    # Negative comparator: doubled funding [-3, -3] and +1 cash mutation must fail strictly.
    with pytest.raises(AssertionError):
        _compare([*got_funding, -3], got_f, got_avail, got_res, exp_funding, exp_fills, exp_avail, exp_res)
    with pytest.raises(AssertionError):
        _compare(got_funding, got_f, got_avail + 1, got_res, exp_funding, exp_fills, exp_avail, exp_res)

    _record({
        "round": "AG230",
        "tag": "ENGINE+PARTIAL",
        "mode": mode,
        "views_prefix": v1,
        "views_suffix": v3,
        "funding_payments": got_funding,
        "fills": got_f,
        "available": got_avail,
        "reserved": got_res,
        "reports_20": reps_20,
    })
