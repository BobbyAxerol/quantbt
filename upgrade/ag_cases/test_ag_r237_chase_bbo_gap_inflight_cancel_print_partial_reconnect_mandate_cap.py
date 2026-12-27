"""AG237 independent audit: Chase stops receiving BBO while cancel ACK is in
flight; partial trade print hits before or after cancel effective across a BBO
gap, then BBO returns with size smaller than remaining! Proves strictly across
checkpoint/restore (warm==cold) that filled_child + working_child <= mandate (5),
counts('actual') == counts('known'), and exact cash/base/fees(ccy,count)/turnover/NAV
match independent integer oracle!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261237.
Route: NativeFinancialStreamSessionV2 via tests.q12116.test_chase_reopen_priority.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_business import OrderBusinessResponse as Response
from quantbt.core.order_business import OrderBusinessResponsePlan as Plan
from tests.algorithms_q12110.test_q12110_public import balances, orders
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_algorithm_feedback_budget import actions, counts, replay
from tests.q12116.test_chase_reopen_priority import ledger, opening, peer, session, snap, trade
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261237


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _race_bbo_gap(s: int, ack: int, print_at: int):
    # Mandate total=5; chase places child 100.
    # Print 4 at t=10 leaves remaining=3 (after 1 ahead + 1 filled at t=3 & t=10).
    # BBO snap at t=11 returns, then trade print at print_at competes around cancel_eff = max(16, ack) + 2.
    events = (
        *opening(s),
        snap(3, 5, s, [(0, 1), (-1, 1)]),
        trade(4, 10, s, 0, 2, epoch=1),
        snap(5, 11, s, [(1, 1), (0, 1)]),
        trade(6, print_at, s, 0, 3, epoch=1),
        trade(7, 21, s, 0, 4, epoch=1),
    )
    raw = session(s, events, [peer(s, 9, 0)], deadline=16, latency=0, mode="incremental")

    def amend(i: int, at: int, received: int, ok: bool):
        return Response(
            event_id=600 + i,
            source_id=600,
            source_sequence=i,
            economic_at=at,
            effective_at=at + 1,
            available_at=at + 1,
            received_at=received,
            command_id=1000 + i,
            order_id=100,
            revision_id=2 + i,
            outcome="amend_accepted" if ok else "amend_rejected",
        )

    plan = Plan(responses=(amend(1, 7, 9, True), amend(2, 12, ack, False)))
    return replace(raw, order_bundle=replace(raw.order_bundle, business_response_plan=plan))


def _expected_tape(s: int, ack: int, print_at: int) -> list[tuple[int, int, int, int]]:
    effective = max(16, ack) + 2
    tape = [(3, 100, 100 - s, 1), (10, 100, 100, 1)]
    if print_at < effective:
        tape.append((print_at, 100, 100, 3))
    peer_at = print_at if print_at >= effective else 21
    tape.append((peer_at, 20, 100, 2))
    return tape


def _compare_cap(filled: int, working: int, exp_filled: int, exp_working: int, fees: list[tuple[int, int]], exp_fees: list[tuple[int, int]], turnover: int, exp_turnover: int):
    assert filled + working <= 5, (filled, working)
    assert (filled, working) == (exp_filled, exp_working)
    assert fees == exp_fees, (fees, exp_fees)
    assert turnover == exp_turnover, (turnover, exp_turnover)


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("ack", [14, 18])
@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("cut", [10, 16])
def test_ag237_h1_h2_h3_chase_bbo_gap_cancel_print_reconnect_mandate_cap(
    s: int, ack: int, delta: int, cut: int
):
    cancel = max(16, ack)
    print_at = cancel + 2 + delta
    raw = _race_bbo_gap(s, ack, print_at)

    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
    child_pre = next(r for r in orders(prefix) if r["order_id"] == 100)
    pre_filled = sum(n for oid, _, n in fills(prefix) if oid == 100)
    assert pre_filled + int(child_pre["working"]) <= 5

    tape = _expected_tape(s, ack, print_at)
    exp_child_fills = [(oid, px, n) for _, oid, px, n in tape if oid == 100]
    exp_filled = sum(n for _, _, n in exp_child_fills)
    exp_fees = [(0, 1)] * len(tape)
    exp_turnover = sum(px * n for _, _, px, n in tape)

    for out in replay(raw, cut):
        completed = [(oid, px, n) for _, oid, px, n in tape]
        ledger(out, s, completed, [])
        child = next(r for r in orders(out) if r["order_id"] == 100)
        got_filled = sum(n for oid, _, n in fills(out) if oid == 100)
        got_fees = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
        # Compute turnover from actual executed fills (fee_volume_counts tracks volume-based fee notional only).
        got_turnover = sum(int(px) * int(n) for _, px, n in fills(out))
        _compare_cap(got_filled, int(child["working"]), exp_filled, 0, got_fees, exp_fees, got_turnover, exp_turnover)
        assert counts(out, "actual") == counts(out, "known") == (exp_filled, 0, 0, 0, 5 - exp_filled)
        assert actions(out) == [(0, 9), (0, 2), (2, 7), (2, 12)] + ([(1, cancel)] if print_at >= cancel else [])

        with pytest.raises(AssertionError):
            _compare_cap(got_filled + 1, int(child["working"]), exp_filled, 0, got_fees, exp_fees, got_turnover, exp_turnover)
        with pytest.raises(AssertionError):
            _compare_cap(got_filled, int(child["working"]), exp_filled, 0, got_fees, exp_fees, got_turnover + 1, exp_turnover)

    _record({
        "round": "AG237",
        "tag": "ENGINE",
        "s": s,
        "ack": ack,
        "delta": delta,
        "cut": cut,
        "filled": exp_filled,
        "fees_count": len(exp_fees),
        "turnover": exp_turnover,
    })
