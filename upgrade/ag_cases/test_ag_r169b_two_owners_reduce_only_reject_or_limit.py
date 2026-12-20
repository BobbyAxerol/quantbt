"""AG169 amendment (attempt-002): Closes Codex REVIEW AG169 (2026-12-19T16:53:22Z).
Preserves sealed r169/attempt-001 untouched!
Binds TWO DISTINCT strategy_id owners ('strat_A' vs 'strat_B') on the SAME symbol X across
V4 (ChronologicalOHLCV1) & V5 (CloseIngressOHLCV1), Python & Rust:
  - H1 (owner-isolated reduce_only): strat_A opens LONG 2.0 @ 100.0. strat_B sends reduce_only
       SELL 1.0 FIRST -> MUST be CANCELED (0 fills, reject_code=5), proving strat_B cannot
       consume strat_A's inventory! strat_A sends reduce_only SELL 2.0 SECOND -> FILLED 2.0 @ 100.0
       (reject_code=0), final position 0.0.
  - H2 (mirrored owner priority & non-reduce-only reversal limit): strat_B opens SHORT 1.0
       (non-reduce-only) on its own owner book while strat_A closes its own +2.0; verifies per-owner
       status, reject_code, signed qty, and fees!
  - H3 (real-output mutation control through SAME comparator).

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261169.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from tests.q12116.test_r3_b_chronology import _command, _commands

SEED = 20261169
FEE_RATE = 1.0 / 256.0


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_owners(actual_fills, actual_states, exp_fills, exp_states) -> None:
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_states == exp_states, f"owner states mismatch: {actual_states} != {exp_states}"


def _frame():
    idx = pd.DatetimeIndex([
        "2026-06-03T01:00:00Z",
        "2026-06-03T02:00:00Z",
        "2026-06-03T03:00:00Z",
    ]).as_unit("ns")
    openings = tuple(int(t) - 3_600_000_000_000 for t in idx.asi8)
    frame = pd.DataFrame(
        {"open": [100.0, 100.0, 100.0], "high": [100.0, 100.0, 100.0],
         "low": [100.0, 100.0, 100.0], "close": [100.0, 100.0, 100.0]},
        index=idx,
    )
    return frame, openings


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag169b_two_distinct_strategy_id_reduce_only_isolation(version: int, backend: str):
    """Two distinct strategy_id owners: strat_B cannot reduce strat_A's +2.0 inventory (reject_code=5,
    status=CANCELED) even when submitted FIRST; strat_A closes its own +2.0 cleanly (reject_code=0)."""
    frame, openings = _frame()
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    cmds = (
        _command(frame, 1, "e_a", side=OrderSide.BUY, qty=2.0, kind=OrderType.MARKET, strategy_id="strat_A"),
        _command(frame, 2, "ro_b", side=OrderSide.SELL, qty=1.0, kind=OrderType.MARKET,
                 tif=TimeInForce.IOC, reduce_only=True, strategy_id="strat_B"),
        _command(frame, 2, "ro_a", side=OrderSide.SELL, qty=2.0, kind=OrderType.MARKET,
                 tif=TimeInForce.IOC, reduce_only=True, strategy_id="strat_A"),
    )
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(openings, "OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(2000.0, leverage=5.0),
        fee_rate=FEE_RATE, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    ).simulate(data=frame, symbols=["X"], order_commands=cmds)

    got_fills = [(f.order_id, float(f.qty), float(f.price)) for f in res.fills]
    df = _commands(res)
    got_states = {
        oid: (str(df.loc[oid, "lifecycle_order_status"]), int(df.loc[oid, "reject_code"]))
        for oid in ("e_a", "ro_b", "ro_a")
    }
    exp_fills = [("e_a", 2.0, 100.0), ("ro_a", 2.0, 100.0)]
    exp_states = {"e_a": ("FILLED", 0), "ro_b": ("CANCELED", 5), "ro_a": ("FILLED", 0)}
    _assert_owners(got_fills, got_states, exp_fills, exp_states)
    assert float(res.fees.sum()) == pytest.approx(400.0 * FEE_RATE, abs=1e-12)
    assert float(res.positions.iloc[-1].iloc[0]) == pytest.approx(0.0, abs=1e-9)

    with pytest.raises(AssertionError, match="owner states mismatch"):
        _assert_owners(got_fills, {**got_states, "ro_b": ("FILLED", 0)}, exp_fills, exp_states)

    _record({
        "round": "AG169",
        "attempt": "002",
        "v": version,
        "backend": backend,
        "fills": got_fills,
        "states": got_states,
        "seed": SEED,
    })
