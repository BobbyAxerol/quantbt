"""AG172 independent audit: Hedge account holding BOTH LONG and SHORT on the same instrument
near maintenance liquidation boundary!
  - Using tests/q12116/test_hedge_funding_liquidation.py (_maintenance_case, _ledger, _risk):
  - Tests reducing the LONG side vs SHORT side under maintenance mandate while keeping the
    OPPOSITE hedge side completely intact!
  - Compares cold restore via NativeFinancialStreamSessionV2 right after posting against direct
    replay bit-for-bit.
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261172.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.q12116.test_hedge_funding_liquidation import _ledger, _maintenance_case, _risk
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261172
CALLER_SCHEMA = "ag172.hedge.v1"
CALLER_BYTES = b"ag172-post-cut"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_hedge_positions(actual_pos: dict, exp_pos: dict, actual_nav: float, exp_nav: float) -> None:
    assert actual_pos == exp_pos, f"hedge positions mismatch: {actual_pos} != {exp_pos}"
    assert actual_nav == pytest.approx(exp_nav, abs=1e-9), f"NAV mismatch: {actual_nav} != {exp_nav}"


@pytest.mark.parametrize("side,trade_side,price,mark,exp_pos", (
    ("long",  -1, 65,  60, {"long": (8, 100.0, -7000), "short": (-6, 110.0, 0)}),
    ("short",  1, 55,  60, {"long": (10, 100.0, 0), "short": (-4, 110.0, 11_000)}),
    ("long",  -1, 65, 105, {"long": (10, 100.0, 0), "short": (-6, 110.0, 0)}),
), ids=("reduce-long-keep-short", "reduce-short-keep-long", "healthy-no-reduction"))
def test_ag172_hedge_side_isolated_maintenance_reduction_and_cold_restore(
    side: str, trade_side: int, price: int, mark: int, exp_pos: dict
):
    """Maintenance mandate reduces ONLY the targeted hedge side (2 lots) while leaving the
    opposite hedge side untouched; cold restore after posting matches direct replay bit-for-bit."""
    prefix = _maintenance_case(side, trade_side, price, mark, horizon=14)
    full = _maintenance_case(side, trade_side, price, mark, horizon=40)
    direct = run_hedge(full)

    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    cold, caller = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=CALLER_SCHEMA,
    )
    with cold:
        assert caller == CALLER_BYTES
        cold.append(full, expected_generation=0)
        _advance(cold)
        restored = cold.result(finalize=True)

    d_led = _ledger(direct)
    c_led = _ledger(restored)
    assert c_led == d_led
    d_risk = _risk(direct)
    c_risk = _risk(restored)
    assert c_risk == pytest.approx(d_risk, abs=1e-9)

    _assert_hedge_positions(c_led[1], exp_pos, c_risk[0], d_risk[0])

    # Real-output mutation check through SAME comparator
    mut_pos = dict(c_led[1])
    mut_pos["long"] = (0, 100.0, -7000)
    with pytest.raises(AssertionError, match="hedge positions mismatch"):
        _assert_hedge_positions(mut_pos, exp_pos, c_risk[0], d_risk[0])

    _record({
        "round": "AG172",
        "reduced_side": side,
        "ledger_cash": c_led[0],
        "positions": c_led[1],
        "risk": list(c_risk),
        "seed": SEED,
    })
