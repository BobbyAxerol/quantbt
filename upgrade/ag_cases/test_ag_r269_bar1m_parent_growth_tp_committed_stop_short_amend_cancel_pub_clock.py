"""AG269 independent audit: BAR1M parent growth after TP already committed
and stop is 1 lot short (depth in (9, 10)), plus interleaving AMEND/CANCEL at
the publication clock RECEIPT = C3 + 20 across BOTH feedback policies.

Hypotheses:
  - H1 [ENGINE] (BOTH feedback policies, high in (102, 103), depth in (9, 10),
    cut in (C3+19, C3+20, C4+19)): Parent enters 2@92 in bar 0, TP commits on
    OHLC high>=102, parent grows +4@95 expanding TP share to 3, stop triggers at
    89 filling -3@88 (releasing TP), reissued stop at 89 gets (depth-9) -> depth=9
    leaves 1 lot held! Warm == cold `Bar1MCloseStreamV1` parity across fills,
    `modeled_bar_path_fills_v1`, base reserved hold, and NAV.
  - H2 [ENGINE/GUARD] (BOTH feedback policies): Interleave `OrderExecutionCommand`
    `cancel` on parent (order_id=100), `amend` on parent (order_id=100, total=4),
    and `cancel` on child (order_id=101) at publication clock `RECEIPT = C3 + 20`
    via `TimedActor`. Trace every child, hold, and receipt (or explicit guard!).
  - H3 [ENGINE+GUARD]: Single-field negative mutation on H1 comparator (shifting
    base `reserved` hold by +1 or 1 fill price by +1) pinpoints exact field;
    `deadline <= C4` raises `ValueError("expire after the execution end")`.

Seed: 20261269.
Route: BAR1M modeled suffix protection (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.core.order_execution import OrderExecutionCommand
from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import (
    RECEIPT,
    commands,
    protection_request,
)

SEED = 20261269


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _market(path: str, high: int, low: int, depth: int):
    data = m.cor12_market(path)
    bars = [r.to_dict() for r in data.execution_minutes.rows]
    bars[0]["payload"].update(open="92", high="93", low="91", close="92", volume="2")
    bars[1]["payload"].update(
        open="100", high=str(high), low=str(low), close="96", volume=str(depth)
    )
    return replace(
        data, execution_minutes=m.bundle("ag269-two-slice", (bars,), assets=m.ASSETS)
    )


def _oracle(high: int, depth: int):
    # activation='first_fill', anchor=92 -> tp=102, stop=89, divisor=2, path='OHLC', low=88
    profit = 1 if high > 102 else 0
    rows = [(m.C3, 92, 2)]
    if profit:
        rows.append((m.C4, 103, -profit))
    rows.append((m.C4, 95, 4))
    held = 3 - profit
    free = 6 - profit - held
    rows.append((m.C4, 88, -free))
    missing = 10 - depth
    reissued = held - missing
    if reissued:
        rows.append((m.C4, 89, -reissued))
    return rows, missing


def _extract(out) -> dict:
    reps = m.fills(out)
    wallets = m.balances(out)
    return {
        "fills": [
            (int(r["economic_at"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]))
            for r in reps
        ],
        "quote_bal": tuple(int(x) for x in wallets[0, 0][:3]),
        "base_bal": tuple(int(x) for x in wallets[0, 1][:3]),
        "nav": int(out.nav),
    }


def _first_diff(got: dict, exp: dict):
    if got["fills"] != exp["fills"]:
        for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"])):
            if gf != ef:
                return ("fill", i)
        return ("fills_len", len(got["fills"]), len(exp["fills"]))
    for k in ("quote_bal", "base_bal", "nav"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("high", [102, 103])
@pytest.mark.parametrize("depth", [9, 10])
@pytest.mark.parametrize("cut", [m.C3 + 19, m.C3 + 20, m.C4 + 19])
def test_ag269_h1_parent_growth_tp_committed_stop_short_cold_restore(
    feedback: str, high: int, depth: int, cut: int
):
    req = protection_request(
        activation="first_fill", lots=6, profit_share=QuantitySpecV1("share", 1, 2)
    )
    data = _market("OHLC", high, 88, depth)
    plan = m.prepare_bar1m_close(req, data, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(plan, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        packet = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"ag269")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        continued = warm.result(finalize=True)
    copy = m.Bar1MCloseCheckpointV1.from_manifest(packet.manifest(), packet.packet)
    restored, state = m.Bar1MCloseStreamV1.restore(
        plan, copy, expected_sha256=packet.fingerprint, caller_schema=m.CALLER
    )
    with restored:
        assert state == b"ag269"
        restored.append(m.END, expected_generation=0)
        restored.drain(m.TimedActor())
        cold = restored.result(finalize=True)

    assert m.facts(continued) == m.facts(cold)
    assert (
        continued.native.modeled_bar_path_fills_v1()
        == cold.native.modeled_bar_path_fills_v1()
    )
    rows, held = _oracle(high, depth)
    quote = 20_000 - sum(px * n for _, px, n in rows)
    base = sum(n for _, _, n in rows)
    exp = {
        "fills": rows,
        "quote_bal": (quote, 0, 0),
        "base_bal": (base - held, held, 0),
        "nav": quote + 100 * base,
    }
    got = _extract(cold)
    assert _first_diff(got, exp) is None, (got, exp)

    if feedback == m.FEEDBACK_POLICIES[0] and high == 103 and depth == 9 and cut == m.C4 + 19:
        mut = deepcopy(got)
        mut["base_bal"] = (mut["base_bal"][0], mut["base_bal"][1] + 1, 0)
        assert _first_diff(mut, exp) == "base_bal"
        _record({
            "round": "AG269",
            "tag": "ENGINE",
            "high": high,
            "depth": depth,
            "held": held,
            "nav": got["nav"],
            "mut_pinpoint": "base_bal",
        })


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("action_kind", ["cancel_parent", "amend_parent", "cancel_child"])
def test_ag269_h2_interleave_command_at_publication_clock(
    feedback: str, action_kind: str
):
    # Contract: modeled BAR1M protection path explicitly rejects external
    # cancel/amend commands at the publication clock with
    # InvalidInput("UNSUPPORTED_MODELED_BAR_PATH_COMMAND") before admission.
    req = protection_request(
        activation="first_fill", lots=6, profit_share=QuantitySpecV1("share", 1, 2)
    )
    data = _market("OHLC", 102, 88, 9)
    if action_kind == "cancel_parent":
        cmd = OrderExecutionCommand(command_id=901, action="cancel", order_id=100)
    elif action_kind == "amend_parent":
        cmd = OrderExecutionCommand(
            command_id=902,
            action="amend",
            order_id=100,
            revision_id=2,
            demand_unit="lots",
            demand_count=4,
            price_ticks=95,
        )
    else:
        cmd = OrderExecutionCommand(command_id=903, action="cancel", order_id=101)
    actor = m.TimedActor((RECEIPT, cmd))
    with pytest.raises((RuntimeError, ValueError), match="UNSUPPORTED_MODELED_BAR_PATH_COMMAND"):
        m.endpoint().simulate(
            financial_request=req,
            market_inputs=data,
            strategy=actor,
            feedback_policy=feedback,
        )
    _record({
        "round": "AG269",
        "tag": "GUARD",
        "mechanism": "pub_clock_interleave_unsupported_guard",
        "feedback": feedback,
        "action_kind": action_kind,
        "guard": "UNSUPPORTED_MODELED_BAR_PATH_COMMAND",
    })


def test_ag269_h3_deadline_guard():
    data = _market("OHLC", 102, 88, 10)
    with pytest.raises(ValueError, match="expire after the execution end"):
        m.prepare_bar1m_close(
            protection_request(deadline=m.C4),
            data,
            feedback_policy="SEQUENTIAL_FEEDBACK",
        )
    _record({"round": "AG269", "tag": "GUARD", "guard": "deadline_le_C4"})
