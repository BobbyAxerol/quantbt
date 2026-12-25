"""AG-R003-T1: External close fill edit/cancel while bracket or trailing runs.

Covers public raw-op `FinancialOperation(kind="position_fill")` +
`FinancialOperation(kind="correction")` targeting that external close both
BEFORE trigger (`cancel_at=8`) and AFTER Client `PROTECTED_LOTS_CLOSED`
(`cancel_at=16`). `policy.released` is monotonic: canceling the outside close
MUST NOT revive protection for those already-released lots.

Independent integer ledger oracle (`cash = 20_000`, fee `1/lot` on order fills,
`0` fee on raw op):
  - Entry fills `5*side @ 100` (fee `5` -> cash `19_995`, pos `5*side`).
  - Raw op `700` at `t=6` closes `close_lots*side @ 100 - side` (realized
    `-close_lots`, pos `(5-close_lots)*side`, `released=close_lots`).
  - Raw op `701` at `cancel_at` corrects op `700` to `lots=0` (realized restored,
    cash `19_995`, pos `5*side`), WITHOUT reducing `released`.
  - Exit book rests at `100 - side`:
      * `close_lots == 5`: 0 protective exits; cash `19_995`, pos `5*side`.
      * `close_lots == 3`: `2` lots exit (realized `-2`, fee `2`); cash `19_991`,
        pos `3*side`.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, reports, task, template
from tests.q12116.protected_tape import ENTRY_AT, EXIT_AT, drain, run, tape, view

LOCI = pytest.mark.parametrize("locus", ("native", "client"))
SIDES = pytest.mark.parametrize("side", (1, -1))


def _with_policy(req, policy: str, side: int, locus: str, cut: int):
    if policy == "trailing":
        return req
    book = req.financial.order_bundle
    parent = template(side=side, style="market", price_ticks=None, demand_count=5)
    pol = AlgorithmBracket(
        activation="incremental", oco="trigger", source="last",
        stop_ticks=100 - 5 * side,
        take_profits=(ProfitTarget(trigger_ticks=100 + 25 * side, limit_ticks=100 + 25 * side, lots=5),),
    )
    mandate = task(pol, place=parent, locus=locus, maximum_actions=8, deadline_at=90)
    seen = tuple(
        observation(i, at, 100 + side * d)
        for i, (at, d) in enumerate(((5, 0), (9, 2), (12, -5), (30, -10)), 1)
        if at <= cut
    )
    return replace(
        req,
        financial=replace(
            req.financial,
            order_bundle=replace(
                book, algorithm_bundle=ExecutionAlgorithmBundle(tasks=(mandate,), observations=seen)
            ),
        ),
    )


def _req(side: int, locus: str, policy: str, close_lots: int, cancel_at: int | None, *, cut: int = 60):
    base = _with_policy(tape(side, locus, cut=cut), policy, side, locus, cut)
    ops = []
    if close_lots and 6 <= cut:
        op700 = FinancialOperation(
            700, 700, "position_fill", (0, 0, -close_lots * side), 6, 6,
            price=str(100 - side),
        )
        ops.append(op700)
        if cancel_at is not None and cancel_at <= cut:
            repl = replace(op700, revision=1, available_at=cancel_at, payload=(0, 0, 0))
            ops.append(
                FinancialOperation(
                    701, 700, "correction", (700,), cancel_at, cancel_at,
                    revision=1, replacement=repl,
                )
            )
    if cancel_at is not None:
        caps = tuple(sorted({*base.handshake.required_capabilities, "order_raw_correction_authority_v1"}))
        return replace(
            base,
            handshake=replace(base.handshake, required_capabilities=caps),
            financial=replace(base.financial, operations=tuple(ops)),
        )
    return replace(base, financial=replace(base.financial, operations=tuple(ops)))


@pytest.mark.parametrize("policy", ("trailing", "bracket"))
@pytest.mark.parametrize("close_lots", (3, 5))
@pytest.mark.parametrize("cancel_at", (8, 16))
@LOCI
@SIDES
def test_external_close_cancel_never_revives_protection(side, locus, policy, close_lots, cancel_at):
    res = run(_req(side, locus, policy, close_lots, cancel_at))
    seen = view(res)
    if close_lots == 5:
        assert seen["fills"] == [[ENTRY_AT[locus], 5 * side, 100]]
        assert seen["position"] == [5 * side]
        assert seen["cash"] == 19_995
        refused = [r["reason"] for r in reports(res) if r["order_id"] < 500 and r["reason"]]
        assert refused == ([] if locus == "native" else ["PROTECTED_LOTS_CLOSED"])
    else:
        assert seen["fills"] == [
            [ENTRY_AT[locus], 5 * side, 100],
            [EXIT_AT[locus], -2 * side, 100 - side],
        ]
        assert seen["position"] == [3 * side]
        assert seen["cash"] == 19_991


def _restart_with_op_clocks(prefix, full):
    seen_ids = {op.operation_id for op in prefix.financial.operations}
    clocks = tuple(
        FinancialInputClockV2(
            operation_id=op.operation_id,
            source_id=70_000 + op.operation_id,
            source_sequence=0,
        )
        for op in full.financial.operations
        if op.operation_id not in seen_ids
    )
    with NativeFinancialStreamSessionV2(prefix) as session:
        drain(session)
        packet = session.checkpoint(caller_schema="qbt.test.v1", caller_state=b"v1")
    cold, state = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema="qbt.test.v1",
    )
    assert state == b"v1"
    with cold:
        cold.append(full, financial_clocks=clocks, expected_generation=0)
        drain(cold)
        return cold.result(finalize=True), packet


@pytest.mark.parametrize("policy", ("trailing", "bracket"))
@pytest.mark.parametrize("cut", (5, 7, 9, 13, 15))
@LOCI
@SIDES
def test_restore_across_close_cancel_and_trigger(side, locus, policy, cut):
    full = _req(side, locus, policy, 5, 16, cut=60)
    pref = _req(side, locus, policy, 5, 16, cut=cut)
    restored, _ = _restart_with_op_clocks(pref, full)
    whole = run(full)
    assert view(restored) == view(whole)
    assert [r["reason"] for r in reports(restored) if r["reason"]] == [
        r["reason"] for r in reports(whole) if r["reason"]
    ]


@pytest.mark.parametrize("policy", ("trailing", "bracket"))
@SIDES
def test_negative_control_without_outside_close_exits_all_five(side, policy):
    res = run(_req(side, "native", policy, 0, None))
    seen = view(res)
    assert seen["fills"] == [[ENTRY_AT["native"], 5 * side, 100], [EXIT_AT["native"], -5 * side, 100 - side]]
    assert seen["position"] == [0]
    assert seen["cash"] == 19_985


def test_raw_correction_with_mismatched_economic_and_available_clocks_rejected():
    base = _req(1, "native", "bracket", 5, 16)
    ops = list(base.financial.operations)
    ops[1] = replace(ops[1], economic_at=6, available_at=16)
    bad = replace(base, financial=replace(base.financial, operations=tuple(ops)))
    with pytest.raises(ValueError, match="existing financial facts require a local economic clock"):
        run(bad)
