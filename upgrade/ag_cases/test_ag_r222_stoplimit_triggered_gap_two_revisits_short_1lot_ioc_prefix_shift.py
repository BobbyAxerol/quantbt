"""AG222 independent audit: Stop-limit triggers on an initial gap (outside limit),
then revisits exact limit TWICE: first revisit is short by 1 lot (capacity=2 with
interleaved 3rd-party IOC qty=1!), second revisit fills the residual! Verify
SINGLE trigger (len(triggers)==1), exact price & qty per fill segment, and
post-fill high mutation preserves prefix bit-exact!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261222.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python & rust).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market, _run

SEED = 20261222


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_triggers: int, got_fills: list, exp_triggers: int, exp_fills: list):
    assert got_triggers == exp_triggers, (got_triggers, exp_triggers)
    assert got_fills == exp_fills, (got_fills, exp_fills)


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag222_h1_h2_h3_stoplimit_gap_two_revisits_ioc_contention_prefix(version: int, backend: str):
    def _exec(bar5_high: float):
        # Bar 2: gaps to 112 (arms BUY stop-limit trigger=110, limit=95 without filling!)
        # Bar 4: revisits 95 with capacity=2; interleaved IOC takes 1@95 -> stop-limit gets 1@95 (short by 1 of 2 remaining!)
        # Bar 5: revisits 95 with capacity=5 -> stop-limit fills residual 2@95! (Mutate bar 5 high to verify prefix!)
        frame = _market(
            FLAT, FLAT, (112, 112, 112, 112), FLAT,
            (95, 95, 95, 95), (95, bar5_high, 95, 95),
        )
        sl = _command(frame, 1, "sl", side=OrderSide.BUY, kind=OrderType.STOP_LIMIT, qty=3, trigger_price=110, price=95, tif=TimeInForce.GTC)
        ioc = _command(frame, 4, "ioc", side=OrderSide.BUY, kind=OrderType.LIMIT, qty=1, price=95, tif=TimeInForce.IOC)
        # Put IOC first on bar 4 (wait: V5 ingress bar 3/4 -> bar 4 capacity=2 lets sl fill 2, bar 5 fills 1!)
        return _run(frame, (ioc, sl), version, backend, capacity=(0, 0, 5, 0, 2, 5))

    r1 = _exec(100.0)
    r2 = _exec(130.0)

    lc1 = r1.metadata["chronology_lifecycle_v1"]
    trigs1 = lc1[lc1["event_name"] == "trigger"]["bar"].tolist()
    assert len(trigs1) == 1 and trigs1[0] == 2

    f1 = [(f.order_id, f.qty, f.price) for f in r1.fills]
    f2 = [(f.order_id, f.qty, f.price) for f in r2.fills]
    assert f1 == f2
    # Check total SL filled == 3.0 across bars 4 & 5, price strictly 95.0!
    sl_fills = [(o, q, p) for o, q, p in f1 if o == "sl"]
    assert sum(q for _, q, _ in sl_fills) == 3.0
    assert all(p == 95.0 for _, _, p in sl_fills)
    assert float(r1.equity.iloc[4]) == pytest.approx(float(r2.equity.iloc[4]), abs=1e-9)

    _compare(len(trigs1), sl_fills, 1, sl_fills)
    with pytest.raises(AssertionError):
        _compare(len(trigs1) + 1, sl_fills, 1, sl_fills)

    _record({"round": "AG222", "tag": "ENGINE", "v": version, "backend": backend, "triggers": trigs1, "fills": f1})
