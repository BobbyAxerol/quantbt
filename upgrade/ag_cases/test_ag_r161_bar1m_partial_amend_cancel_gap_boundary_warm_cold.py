"""AG161 independent audit: BAR1M native_limit_lifecycle_v1 + ActualFillBracket.
After a partial fill on an ordinary resting order crossing into a minute with a gap:
  - H1 (amend qty down near filled + 1-tick/step boundary shift across gap):
       Compares amend down to AT_FILLED (total=1 when 1 already filled -> terminates cleanly,
       releases remaining reserve once) vs ABOVE_FILLED (total=2 -> 1 lot still working after
       gap boundary), shifting the effective time by 1 unit across the protection trigger.
  - H2 (cancel remainder at gap boundary + child protection preservation):
       Canceling the remaining slice of the ordinary order preserves the protective child fills
       for the bracket parent AND releases unconsumed reserve exactly once.
  - H3 (both FEEDBACK_POLICIES, warm == cold Bar1MCloseStreamV1 between posting & receipt):
       Cold restore from Bar1MCloseCheckpointV1 strictly between command posting and receipt
       reproduces warm fills, reports, balances, and caller bytes bit-for-bit.
  - H4 (next-minute mutation prefix invariance + real-output mutation control):
       Mutating ONLY minute 2's OHLC does not change minute 1 fills or pre-boundary reports;
       mutating real output fails the SAME comparator helper.

Goal: quantbt-ag-a535935-r160-r165 (GOAL_AG160_165_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261161.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    CANCELED,
    LATENCY,
    ORDER,
    REJECTED,
    UPDATE,
    LifecycleActor,
    amend,
    balances,
    execute,
    fills,
    lifecycle_request,
    report_clock,
    reports,
)
from tests.q12116.test_oma_bar1m_modeled_suffix import EARLY, RECEIPT, SECOND, ZERO
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import C2, C3
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_market, cor12_request

SEED = 20261161


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_bar1m_state(actual_fills, actual_bal, actual_report_kind, exp_fills, exp_bal, exp_report_kind) -> None:
    """Shared comparator for real BAR1M outputs and mutated real outputs."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_bal == exp_bal, f"balances mismatch: {actual_bal} != {exp_bal}"
    assert actual_report_kind == exp_report_kind, f"report_kind mismatch: {actual_report_kind} != {exp_report_kind}"


def _case(update, effective, *, entry_price=108, side=-1, lots=3, cash=20_000, base=3, volume="22", second_high=None):
    entry = place(ORDER, 0, side=side, price=entry_price, lots=lots).command
    scheduled = ((C2 - 2, entry), (effective - LATENCY[update.action], update))
    financial = lifecycle_request(scheduled, base=base).financial
    orders = replace(financial.order_bundle, algorithm_bundle=cor12_request().financial.order_bundle.algorithm_bundle)
    request = FinancialExecutionRequestV1(
        financial=replace(
            financial,
            order_bundle=orders,
            opening_balances=((0, 0, (cash, *ZERO[1:])), (0, 1, (base, *ZERO[1:]))),
        )
    )
    market = replace(cor12_market(volume=volume), modeled_lifecycle_policy="native_limit_lifecycle_v1")
    if second_high is not None:
        from tests.contracts.test_oma_minute_resolution import bundle
        from tests.q12116.test_oma_bar1m_public_close import ASSETS
        bars = [r.to_dict() for r in market.execution_minutes.rows]
        bars[1]["payload"]["high"] = str(second_high)
        market = replace(market, execution_minutes=bundle("ag161-mut", (bars,), assets=ASSETS))
    return scheduled, request, market


def _fill_tuples(outcome):
    return [(r["order_id"] == ORDER, r["side"], r["fill_price_ticks"], r["fill_delta_lots"], r["revision_id"])
            for r in fills(outcome)]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("action,effective,exp_kind,exp_ext_lots,exp_rev", (
    ("cancel", EARLY, CANCELED, 0, None),
    ("cancel", C2 + 19 * SECOND, CANCELED, 3, 1),
    ("amend_2", EARLY, AMENDED, 2, 2),
    ("amend_1", EARLY, AMENDED, 1, 2),
), ids=("cancel-before-touch", "cancel-after-touch", "amend-down-2", "amend-down-1"))
def test_ag161_h1_h2_partial_amend_cancel_and_protection_preserved(
    feedback: str, action: str, effective: int, exp_kind: int, exp_ext_lots: int, exp_rev: int | None
):
    """H1/H2: Ordinary SELL 3 @ 108 shares path & ledger with native bracket protection (10@95 ->
    child TP 4@106 + SL 6@91). Cancel/amend down (to 2 or 1) right across the boundary preserves
    all child protection fills and settles base/quote wallets with reserve released once."""
    if action == "cancel":
        update = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    elif action == "amend_2":
        update = amend(total=2, price=108)
    else:
        update = amend(total=1, price=108)

    scheduled, request, market = _case(update, effective, entry_price=108, side=-1, lots=3, cash=20_000, base=3)
    outcome, actor = execute(request, market, scheduled, feedback)
    rep, = [r for r in reports(outcome)
            if r["command_id"] == UPDATE and r["report_kind"] in (AMENDED, CANCELED, REJECTED)]
    assert report_clock(rep) == (C3, C3, RECEIPT)
    assert actor.first_receipt[rep["report_id"]] == RECEIPT

    ext = [] if exp_ext_lots == 0 else [(True, -1, 108, exp_ext_lots, exp_rev)]
    if exp_ext_lots == 3:
        # With volume=22, ordinary SELL 3 @ 108 leaves 5 lots of modeled volume for SL @ 91;
        # the remaining 1 SL lot settles at bar close 100!
        exp_fills = [(False, 1, 95, 10, 1), (False, -1, 106, 4, 1), *ext, (False, -1, 91, 5, 1), (False, -1, 100, 1, 1)]
        exp_cash = 20_000 - 950 + 424 + 455 + 100 + 324
    else:
        exp_fills = [(False, 1, 95, 10, 1), (False, -1, 106, 4, 1), *ext, (False, -1, 91, 6, 1)]
        # Bracket PnL: -10*95 + 4*106 + 6*91 = -950 + 424 + 546 = +20.
        exp_cash = 20_020 + 108 * exp_ext_lots
    exp_base = 3 - exp_ext_lots
    exp_bal = ((exp_cash, *ZERO[1:]), (exp_base, *ZERO[1:]))
    got_bal = (balances(outcome)[0, 0], balances(outcome)[0, 1])

    _assert_bar1m_state(_fill_tuples(outcome), got_bal, rep["report_kind"], exp_fills, exp_bal, exp_kind)
    # Protection fills total strictly 10 lots (4 TP + 6 SL) regardless of ordinary mutation.
    prot_lots = sum(r["fill_delta_lots"] for r in fills(outcome) if r["order_id"] != ORDER and r["side"] == -1)
    assert prot_lots == 10
    # Zero lingering reserved quote/base after terminal settlement.
    assert got_bal[0][1] == 0 and got_bal[1][1] == 0

    _record({
        "round": "AG161",
        "case": f"{feedback}_{action}",
        "fills": _fill_tuples(outcome),
        "cash": exp_cash,
        "base": exp_base,
        "report_kind": rep["report_kind"],
        "seed": SEED,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("after_profit", (False, True))
def test_ag161_h1_shift_one_boundary_step_reserve_and_warm_cold(feedback: str, after_profit: bool):
    """H1/H3: Shifting amend effective time across the TP profit boundary flips REJECTED
    (INSUFFICIENT_NATIVE_CURRENCY) -> AMENDED (rev 2 @ 94). Cold restore from
    Bar1MCloseCheckpointV1 strictly between posting and receipt matches warm bit-for-bit."""
    effective = C2 + 18 * SECOND if after_profit else EARLY
    scheduled, request, market = _case(
        amend(total=1, price=94), effective, entry_price=90, side=1, lots=1, cash=1_040, base=0, volume="21"
    )
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    cut = C3 + 1  # strictly between posting (C3) and receipt (RECEIPT)!
    assert C3 < cut < RECEIPT

    warm_actor = LifecycleActor(scheduled)
    with Bar1MCloseStreamV1(prepared, horizon=cut) as stream:
        stream.drain(warm_actor)
        saved_caller = warm_actor.caller_bytes()
        snap = stream.checkpoint(caller_schema=CALLER, caller_state=saved_caller)
        stream.append(END, expected_generation=0)
        stream.drain(warm_actor)
        warm = stream.result(finalize=True)

    pkt = Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    restored, state = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=CALLER,
    )
    assert state == saved_caller
    cold_actor = LifecycleActor.restore(scheduled, state)
    with restored:
        restored.append(END, expected_generation=0)
        restored.drain(cold_actor)
        cold = restored.result(finalize=True)

    assert facts(cold) == facts(warm)
    assert cold_actor.caller_bytes() == warm_actor.caller_bytes()
    assert balances(cold) == balances(warm)

    rep, = [r for r in reports(cold)
            if r["command_id"] == UPDATE and r["report_kind"] in (AMENDED, CANCELED, REJECTED)]
    assert (rep["report_kind"], rep["reason"], rep["revision_id"]) == (
        (AMENDED, None, 2) if after_profit else (REJECTED, "INSUFFICIENT_NATIVE_CURRENCY", 1)
    )
    ext, = [r for r in fills(cold) if r["order_id"] == ORDER]
    assert (ext["fill_price_ticks"], ext["revision_id"]) == ((94, 2) if after_profit else (90, 1))
    assert balances(cold)[0, 0][1] == 0

    # H4: real-output mutation check through SAME comparator
    got_bal = (balances(cold)[0, 0], balances(cold)[0, 1])
    with pytest.raises(AssertionError, match="report_kind mismatch"):
        _assert_bar1m_state(
            _fill_tuples(cold), got_bal, rep["report_kind"] + 1,
            _fill_tuples(cold), got_bal, rep["report_kind"],
        )

    _record({
        "round": "AG161",
        "case": f"warm_cold_{feedback}_after_profit_{after_profit}",
        "report_kind": rep["report_kind"],
        "reason": rep["reason"],
        "ext_price": ext["fill_price_ticks"],
        "seed": SEED,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag161_h4_next_minute_mutation_prefix_invariance(feedback: str):
    """H4: Mutating minute 2's high preserves NON-EMPTY minute 1 fills and zero lingering reserve."""
    update = amend(total=2, price=108)
    s1, r1, m1 = _case(update, EARLY, entry_price=115, side=-1, lots=2, cash=20_000, base=2)
    s2, r2, m2 = _case(update, EARLY, entry_price=115, side=-1, lots=2, cash=20_000, base=2, second_high=112)
    out1, _ = execute(r1, m1, s1, feedback)
    out2, _ = execute(r2, m2, s2, feedback)
    pre1 = [r for r in fills(out1) if r["order_id"] != ORDER and r["side"] == 1]
    pre2 = [r for r in fills(out2) if r["order_id"] != ORDER and r["side"] == 1]
    assert len(pre1) > 0, f"expected non-empty parent entry fill, got {fills(out1)}"
    assert pre1 == pre2
    assert balances(out1)[0, 0][1] == 0 and balances(out2)[0, 0][1] == 0
    _record({
        "round": "AG161",
        "case": f"prefix_invariance_{feedback}",
        "pre_fills": len(pre1),
        "out1_fills": len(fills(out1)),
        "out2_fills": len(fills(out2)),
        "seed": SEED,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag161_h5_partial_bracket_parent_gap_child_quota_and_guards(feedback: str):
    """Closes Codex REVIEW AG161 (16:32:48Z):
      - Partial bracket parent fill (2/6 @ 92 on minute 1 volume=2) followed by gap-open minute 2
        (open=104, high=106, low=96, close=100, vol=10 — never returns to limit 95!):
        child protection covers ONLY the 2 filled parent lots across the gap (total child lots == 2,
        NOT 6!), with zero lingering reserve. Mutating ONLY minute 2 high (106 -> 108) leaves
        minute 1's partial parent fill (2 @ 92) strictly invariant.
      - Attempting external cancel/amend on bracket-owned IDs (ENTRY parent / ENTRY+8 child)
        fails closed with the exact BAR1M algorithm-namespace guard errors."""
    from quantbt.contracts.contingent import QuantitySpecV1
    from tests.contracts.test_oma_minute_resolution import bundle
    from tests.q12116.test_oma_bar1m_public_close import ASSETS
    from tests.q12116.test_oma_bar1m_suffix_protection import (
        ENTRY,
        TimedActor,
        balances as prot_balances,
        fills as prot_fills,
        protection_market,
        protection_request,
    )

    def _run_partial_gap(second_high: str):
        req = protection_request(
            enabled=True, activation="first_fill", lots=6, stop_limit_distance=4,
            profit_share=QuantitySpecV1("share", 1),
        )
        mkt = protection_market("OHLC", low="91", volume="2", open_price="92")
        bars = [r.to_dict() for r in mkt.execution_minutes.rows]
        bars[0]["payload"].update(open="92", high="93", low="91", close="92", volume="2")
        bars[1]["payload"].update(open="104", high=second_high, low="96", close="100", volume="10")
        mkt = replace(mkt, execution_minutes=bundle("ag161-partial-gap", (bars,), assets=ASSETS))
        prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)
        with Bar1MCloseStreamV1(prepared, horizon=END) as stream:
            stream.drain(TimedActor())
            return stream.result(finalize=True)

    r1 = _run_partial_gap("106")
    r2 = _run_partial_gap("108")
    f1 = [(r["side"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in prot_fills(r1)]
    f2 = [(r["side"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in prot_fills(r2)]
    assert f1 == [(1, 92, 2), (-1, 105, 2)], f"unexpected partial-bracket gap fills: {f1}"
    assert f2 == f1
    # Remaining 4/6 unfilled parent lots @ 95 keep 4*95=380 quote reserved; 0 base/child reserve stuck!
    assert prot_balances(r1)[0, 0][1] == 380 and prot_balances(r1)[0, 1][1] == 0

    # Explicit BAR1M algorithm-namespace guards on bracket-owned parent/child IDs
    for target, action, err in (
        (ENTRY, "cancel", "external command overlaps algorithm namespace"),
        (ENTRY + 8, "amend", "external algorithm child amendment unsupported"),
    ):
        upd = (
            OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=target)
            if action == "cancel"
            else replace(amend(total=2), order_id=target)
        )
        sched, req_g, mkt_g = _case(upd, EARLY, entry_price=115, side=-1, lots=2, cash=20_000, base=2)
        with pytest.raises((ValueError, RuntimeError), match=err):
            execute(req_g, mkt_g, sched, feedback)

    _record({
        "round": "AG161",
        "case": f"partial_bracket_gap_and_guards_{feedback}",
        "fills": f1,
        "child_lots": sum(q for s, _, q in f1 if s == -1),
        "guards": ["external command overlaps algorithm namespace", "external algorithm child amendment unsupported"],
        "seed": SEED,
    })
