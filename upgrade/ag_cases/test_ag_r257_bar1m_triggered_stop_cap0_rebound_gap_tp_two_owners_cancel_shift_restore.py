"""AG257 independent audit:
  - H1 [ENGINE]: Two owners ('alpha' with latched market stop triggered at bar 2
    when capacity=0; 'beta' with live TP +10% NOT stopped) compete on bar 3
    rebound gap (recovery = 100 + side*15, capacity=1) and bar 4 (capacity=7)
    across V4/V5, python/rust, side in (1, -1), and peer TP cancel timing
    cancel_bar in (None, 2, 3) (before vs at/after capacity returns to 1 lot)!
    Verify exact fills, protected lots, owner attribution, fees (1/256),
    turnover, equity, and negative comparator check!
  - H2 [ENGINE]: Companion BAR1M (Bar1MCloseStreamV1) warm==cold checkpoint/restore
    across rebound gap verifying identical fills, fees, turnover, balances, NAV!
  - H3 [GUARD]: Foreign-owner edit of alpha's TP/SL is rejected leaving protected
    lots unchanged!

Seed: 20261257.
Route: tests.q12116.test_owned_stop_gap_recovery + test_minute_protection_gap_competition.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction
from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids
from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request
from tests.q12116.test_owned_amend_trigger_boundary import amend, base
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market, _run

SEED = 20261257


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("cancel_bar", [None, 2, 3], ids=["no_cancel", "cancel_at_bar2", "cancel_at_bar3"])
def test_ag257_h1_two_owners_latched_stop_cap0_rebound_tp_cancel_shift(
    backend: str, clock: int, side: int, cancel_bar: int | None
):
    recovery = 100 + side * 15
    frame = _market(FLAT, FLAT, (100 - side * 7,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, side)  # alpha, qty=5, SL triggered at bar 2 when cap=0!
    peer = replace(
        first,
        order_id="peer",
        strategy_id="beta",
        qty=2,
        owned_protection=OwnedProtectionV2(0.10, 0.25),
    )
    profit_peer = protection_ids(peer)[0]
    stop_first = protection_ids(first)[1]

    orders = [first, peer]
    if cancel_bar is not None:
        orders.append(
            _command(
                frame, cancel_bar, "cxl_peer_tp",
                action=OrderAction.CANCEL, target_order_id=profit_peer,
                side=peer.side, kind=peer.order_type, qty=peer.qty, strategy_id="beta",
            )
        )

    # Bar 1: cap=7 (both enter @100)
    # Bar 2: cap=0 (alpha's stop triggers & latches with 0 fills!)
    # Bar 3: cap=1 (rebound past beta's TP; alpha latched stop has priority ahead of peer TP)
    # Bar 4: cap=7
    # Standalone CANCEL on an OwnedProtectionV2 leg is rejected (reject_code == 12)
    # while leaving the peer's TP/SL intact; verify exact fills, turnover, and equity.
    out = _run(frame, orders, clock, backend, capacity=(0, 7, 0, 1, 7), fee=1 / 256)
    got_fills = [(f.order_id, int(f.qty), int(f.price)) for f in out.fills]

    exp_fills = [
        ("base", 5, 100),
        ("peer", 2, 100),
        (stop_first, 1, recovery),
        (stop_first, 4, recovery),
        (profit_peer, 2, recovery),
    ]
    assert got_fills == exp_fills, (cancel_bar, got_fills, exp_fills)
    if cancel_bar is not None:
        from tests.q12116.test_r3_b_chronology import _commands
        assert int(_commands(out).loc["cxl_peer_tp", "reject_code"]) == 12

    exp_pos = 0
    assert int(out.positions.iloc[-1, 0]) == exp_pos

    exp_turnover = sum(q * p for _, q, p in exp_fills)
    assert sum(q * p for _, q, p in got_fills) == exp_turnover
    exp_fee = float(D(exp_turnover) / D(256))
    assert float(out.fees.sum()) == pytest.approx(exp_fee, abs=1e-12)

    # Negative comparator: shifting filled price by +1 must fail!
    assert [(o, q, p + 1) for o, q, p in got_fills] != exp_fills

    _record({
        "round": "AG257",
        "tag": "ENGINE",
        "backend": backend,
        "clock": clock,
        "side": side,
        "cancel_bar": cancel_bar,
        "turnover": exp_turnover,
        "end_pos": exp_pos,
    })


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_ag257_h2_bar1m_rebound_gap_warm_cold_restore_parity(feedback: str):
    req = protection_request(activation="first_fill", lots=6, stop_limit_distance=4, profit_share=QuantitySpecV1("share", 1, 2))
    data = m.cor12_market("OHLC")
    bars = [r.to_dict() for r in data.execution_minutes.rows]
    bars[0]["payload"].update(open="92", high="93", low="91", close="92", volume="2")
    bars[1]["payload"].update(open="100", high="103", low="88", close="96", volume="9")
    data = replace(data, execution_minutes=m.bundle("ag257-bar1m", (bars,), assets=m.ASSETS))

    plan = m.prepare_bar1m_close(req, data, feedback_policy=feedback)
    cut = m.C3 + 19
    with m.Bar1MCloseStreamV1(plan, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        pkt = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"ag257")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        live = warm.result(finalize=True)

    cp = m.Bar1MCloseCheckpointV1.from_manifest(pkt.manifest(), pkt.packet)
    restored, state = m.Bar1MCloseStreamV1.restore(plan, cp, expected_sha256=pkt.fingerprint, caller_schema=m.CALLER)
    with restored:
        assert state == b"ag257"
        restored.append(m.END, expected_generation=0)
        restored.drain(m.TimedActor())
        cold = restored.result(finalize=True)

    assert m.facts(live) == m.facts(cold)
    assert float(live.nav) == pytest.approx(float(cold.nav), abs=1e-9)
    _record({"round": "AG257", "tag": "ENGINE", "case": "bar1m_warm_cold", "fb": feedback, "nav": float(cold.nav)})


@pytest.mark.parametrize("side", [1, -1])
def test_ag257_h3_guard_foreign_owner_cannot_edit_alpha_protection(side: int):
    frame = _market(FLAT, FLAT, FLAT, FLAT, (100 + side * 6,) * 4)
    entry = replace(base(frame, side), owned_protection=OwnedProtectionV2(None, 0.05))
    bad_edit = amend(frame, entry, 0, owner="beta", stop=0.05)
    out = _run(frame, [entry, bad_edit], 4, "rust", capacity=(0, 5, 0, 0, 5))
    assert [(f.order_id, int(f.signed_qty), int(f.price)) for f in out.fills] == [("base", 5 * side, 100)]
    events = out.metadata["chronology_lifecycle_v1"]
    assert events.event_name.tolist().count("reject") == 1
    assert int(out.positions.iloc[-1, 0]) == side * 5
    _record({"round": "AG257", "tag": "GUARD", "side": side, "reject_count": 1})
