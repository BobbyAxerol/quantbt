"""Shared account first breach from piecewise linear equity and gross maintenance."""

from fractions import Fraction

import pandas as pd
import pytest

from quantbt import LiquidationCloseoutV1
from quantbt.core.accounting_contracts import build_native_accounting_audit
from tests.test_mac_p08_shared_account_authority import (
    FLAT,
    INDEX,
    _bars,
    _conditional_endpoint,
)


def first_breach(a, b, path):
    def surplus(x, y):
        return (200 + 4 * (x - y)) * 100 - 4 * (x + y)

    # A is long, B short. High and low are synchronized per declared path.
    x, y = a[0], b[0]
    if surplus(x, y) <= 0:
        return x, y
    for k in (1, 2, 3) if path == "OHLC" else (2, 1, 3):
        u, v = a[k], b[k]
        start, end = surplus(x, y), surplus(u, v)
        if end <= 0:
            r = Fraction(start, start - end)
            return x + (u - x) * r, y + (v - y) * r
        x, y = u, v
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("d", [23, 24, 25, 26])
@pytest.mark.parametrize("wick", [0, 2, 5])
def test_joint_first_maintenance_crossing(backend, reverse, path, d, wick):
    x, y = 100 - d, 100 + d
    a, b = (x, x, x - wick, x), (y, y + wick, y, y)
    order = ("B", "A") if reverse else ("A", "B")
    targets = pd.DataFrame({s: 4.0 if s == "A" else -4.0 for s in order}, index=INDEX)
    data = {s: _bars(FLAT, FLAT, a if s == "A" else b, FLAT) for s in order}
    expected = first_breach(a, b, path)
    result = _conditional_endpoint(
        backend, path=path, closeout=LiquidationCloseoutV1()
    ).simulate(data=data, positions=targets)
    assert result.metadata["native_event_backend_resolved"] == backend
    assert result.fees.sum() == 0
    audit = build_native_accounting_audit(result)
    assert audit.invariants["passed"]
    if expected is None:
        assert not result.liquidated and len(result.fills) == 2
        assert result.equity.tolist() == [200, 200, 200 - 8 * d, 200]
        return
    assert result.liquidated and result.liquidation_bar == 2
    assert len(result.fills) == 4
    assert (result.positions.iloc[2:] == 0).all().all()
    px = dict(zip(("A", "B"), expected, strict=True))
    forced = result.fills[2:]
    assert {f.symbol: f.signed_qty for f in forced} == {"A": -4, "B": 4}
    for f in forced:
        assert f.timestamp == INDEX[2]
        assert f.metadata["system_execution"] == "liquidation_closeout_v1"
        assert (f.metadata["phase"] == "OPEN") == (d >= 24)
        assert f.price == pytest.approx(float(px[f.symbol]), abs=1e-11)
    equity = float(200 + 4 * (px["A"] - px["B"]))
    mm = float(sum(expected) / 25)
    proof = result.metadata["chronological_liquidation_v1"]
    for k, v in (
        ("pre_liquidation_equity", equity),
        ("maintenance_margin", mm),
        ("equity_after_fills", equity),
        ("insolvency_writeoff", max(-equity, 0)),
    ):
        assert proof[k] == pytest.approx(v, abs=1e-11)
    assert audit.ledger["insolvency_writeoff"].sum() == pytest.approx(
        max(-equity, 0), abs=1e-11
    )
    assert result.equity.tolist() == pytest.approx(
        [200, 200, max(0, equity), max(0, equity)], abs=1e-11
    )
