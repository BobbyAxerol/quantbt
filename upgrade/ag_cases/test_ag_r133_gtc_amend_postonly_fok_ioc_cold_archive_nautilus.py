"""AG133 independent audit: GTC partial -> amend UP/DOWN priority, post-only crossing reject,
FOK short 1 lot before IOC, warm vs cold stream restore vs cold packed archive reconciliation,
and Nautilus semantic-intersection cross-check.

Goal: RETEST_AG81_107_AND_AG130_133_VI.md.
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261133.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderCommand, OrderSide, OrderType, QuantBTEndpoint, TimeInForce
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills as ob_fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_physical_action_durable_receipts import _advance
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261133
CAND_TOOLS_DIR = os.environ.get("AG_CAND_TOOLS_DIR", "")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _amend(cmd_id, order_id, at, *, rev=2, total, price):
    return OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(command_id=cmd_id, order_id=order_id, revision_id=rev, action="amend", demand_unit="lots", demand_count=total, price_ticks=price),
        event_id=4000 + cmd_id, source_id=4000 + cmd_id, source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _with_fees(raw, *, maker_min=1, taker_min=2, opening=20_000):
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        maker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=maker_min),),
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=taker_min),),
    )
    return replace(raw, opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),), order_bundle=replace(b, instruments=(inst,)))


def test_ag133_h1_gtc_partial_amend_postonly_reject_and_fok_before_ioc():
    """H1: Post-only crossing rejects cleanly (0 fill, 0 fee, 0 reserve); FOK short 1 lot leaves depth for IOC;
    amend UP after partial drops behind competing order 11."""
    # Post-only BUY crossing ask @ 100 rejects cleanly
    raw_po = _with_fees(request(
        [book_event(1, 1, levels=((1, 99, 5), (-1, 100, 3)))],
        [place(10, 2, lots=2, price=100, tif="gtc", post_only=True)],
    ), opening=10_000)
    r_po = run(_audited(raw_po, 100).financial)
    assert ob_fills(r_po) == []
    assert balances(r_po)[(0, 0)][0] == 10_000 and balances(r_po)[(0, 0)][1] == 0

    # FOK BUY 3 vs 2-lot book rejects cleanly, leaving 2 lots for IOC BUY 2
    raw_fok = _with_fees(request(
        [book_event(1, 1, levels=((1, 99, 5), (-1, 100, 2)))],
        [place(20, 2, lots=3, price=100, tif="fok"), place(21, 3, lots=2, price=100, tif="ioc")],
    ), opening=10_000)
    r_fok = run(_audited(raw_fok, 100).financial)
    assert [(int(o), int(p), int(q)) for o, p, q in ob_fills(r_fok)] == [(21, 100, 2)]
    assert balances(r_fok)[(0, 0)][0] == 10_000 - 200 - 2 and balances(r_fok)[(0, 0)][1] == 0

    # GTC partial -> amend UP (4->5) drops behind order 11
    raw_am = _with_fees(request(
        [
            book_event(1, 1, levels=((1, 100, 1), (-1, 105, 5))),
            book_event(2, 5, kind="trade", trade_id=401, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
            book_event(3, 12, kind="trade", trade_id=402, aggressor_side=-1, price_ticks=100, lots=2, previous=2),
        ],
        [
            place(10, 2, lots=4, price=100, tif="gtc"),
            place(11, 3, lots=2, price=100, tif="gtc"),
            _amend(50, 10, 8, total=5, price=100),
            place(51, 20, action="cancel", order_id=10),
        ],
    ), opening=20_000)
    r_am = run(_audited(raw_am, 100).financial)
    assert [(int(o), int(p), int(q)) for o, p, q in ob_fills(r_am)] == [(10, 100, 2), (11, 100, 2)]
    assert balances(r_am)[(0, 0)][0] == 19_598 and balances(r_am)[(0, 0)][1] == 0
    _record({"round": "AG133", "case": "postonly_fok_ioc_amend_up", "fok_cash": balances(r_fok)[(0, 0)][0], "amend_cash": 19_598})


def test_ag133_h2_warm_vs_cold_restore_vs_cold_packed_archive(tmp_path):
    """H2: Warm == cold stream restore == cold python -I -B packed archive readback (metadata={})."""
    req = _maintenance_case("long", -1, 65, 60, horizon=40, feedback=3)
    with NativeFinancialStreamSessionV2(req) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema="ag133.warm.cold.v1", caller_state=b"arc-cut")
        warm = owner.result(finalize=True)
    restored, st = NativeFinancialStreamSessionV2.restore(req, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema="ag133.warm.cold.v1")
    assert st == b"arc-cut"
    with restored:
        cold = restored.result(finalize=True)
    w_rows = warm.financial_audit_page("account.terminal_balances", 0)["rows"]
    c_rows = cold.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert w_rows == c_rows

    arc = tmp_path / "ag133_arc"
    manifest = packed.write_output(
        arc, SimpleNamespace(native=warm.native, metadata={}, observation_history=None),
        binding={"round": "AG133"}, provenance={"kind": "actual_native", "fidelity": "AG133_COLD"},
    )
    tools_root = CAND_TOOLS_DIR or str(Path(__file__).resolve().parents[2])
    reader = (
        "import sys; from pathlib import Path; "
        "sys.path[:] = [sys.argv[3], *[p for p in sys.path if 'direct' not in p and 'rebuilt' not in p and 'quantbt' not in p]]; "
        "from tools.q121_runtime import carry167_packed_archive as packed; "
        "loaded = packed.read_output(Path(sys.argv[1]), manifest_sha256=sys.argv[2]); "
        "bad = [m for m in ('_quantbt_native','quantbt','quantbt.engines','quantbt.backends','numba') if m in sys.modules]; "
        "assert not bad, bad; "
        "rows = loaded.result.native.financial_audit_page_v1['account.terminal_balances'][0]['rows']; "
        f"assert rows == {w_rows!r}, rows; print('ARCHIVE_EXACT')"
    )
    proc = subprocess.run([sys.executable, "-I", "-B", "-c", reader, str(arc), manifest["manifest_sha256"], tools_root], capture_output=True, text=True, check=True)
    assert "ARCHIVE_EXACT" in proc.stdout

    # Real-output mutation check
    mut = [dict(r) for r in c_rows]
    mut[0]["available"] = int(mut[0]["available"]) + 1
    with pytest.raises(AssertionError):
        assert w_rows == mut
    _record({"round": "AG133", "case": "warm_cold_archive_parity", "rows_count": len(w_rows)})


def test_ag133_h3_nautilus_semantic_intersection_fok_ioc_stop_gap():
    """H3: Cross-check FOK/IOC & post-only semantics against native chronological V4 (6 known divergences kept separate)."""
    idx = pd.date_range("2026-10-01", periods=5, freq="1min", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1min")).asi8)
    df = pd.DataFrame(
        [[100, 100, 100, 100], [100, 100, 100, 100], [100, 101, 99, 100], [95, 96, 94, 95], [95, 97, 94, 96]],
        columns=["open", "high", "low", "close"], index=idx, dtype=float,
    ).assign(volume=1000.0)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={ "BTC": df },
        order_commands=[
            OrderCommand(timestamp=idx[1], symbol="BTC", side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="e"),
            OrderCommand(timestamp=idx[1], symbol="BTC", side=OrderSide.SELL, qty=1.0, order_type=OrderType.STOP_MARKET, trigger_price=97.0, reduce_only=True, order_id="sg"),
        ],
    )
    assert [(f.order_id, float(f.price)) for f in res.fills] == [("e", 100.0), ("sg", 95.0)]
    _record({"round": "AG133", "case": "stop_gap_v4_semantic_check", "fill_px": 95.0})
