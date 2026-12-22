"""AG571b. partial amend fifo fee revision."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    OrderAction,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint as Q,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.close_ingress import CloseIngressOHLCV1
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.executed_outcomes import produce_completed_outcomes
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place

from tests.q12116.test_late_print_reserve_frontier import check, frontier
from tests.q12116.test_same_tick_reserve_competition import replay

SEED = 2026157102
SYMBOL = "BTC/USDT"
CLOCKS = (("V4", ChronologicalOHLCV1, 0), ("V5", CloseIngressOHLCV1, -1))
FEE_RATE = 1 / 512


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG571-B",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _make_frame() -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=7, freq="h", tz="UTC").as_unit("ns")
    ohlc = [
        (100.0, 100.0, 100.0, 100.0, 100.0),  # bar 0: opening observation
        (100.0, 100.0, 100.0, 100.0, 100.0),  # bar 1: warmup (follows open for V5)
        (100.0, 100.0, 100.0, 100.0, 100.0),  # bar 2: buy 2.0 @ 100
        (101.0, 101.0, 101.0, 101.0, 100.0),  # bar 3: limit sell partial 1.0 @ 101
        (100.0, 100.0, 100.0, 100.0, 100.0),  # bar 4: no fill, amend(s)
        (101.0, 101.0, 101.0, 101.0, 100.0),  # bar 5: limit sell fills amended qty @ 101
        (102.0, 102.0, 102.0, 102.0, 100.0),  # bar 6: market sell flattens @ 102
    ]
    return pd.DataFrame(ohlc, columns=["open", "high", "low", "close", "volume"], index=idx)


def _reject_codes(out) -> list[int]:
    df = out.metadata.get("chronology_lifecycle_v1")
    if df is None or len(df) == 0:
        return []
    return [int(x) for x in df.loc[df["event_name"] == "reject", "reject_code"].tolist()]


def _run_event_case(
    backend: str, clock_cls, shift: int, *,
    with_bad_first: bool, qty_bad: float, qty_valid: float | None,
    want_valid: float | None, reduce_only: bool,
):
    frame = _make_frame()
    opens = tuple(int(t.value - 3_600_000_000_000) for t in frame.index)
    cap = CandleFillCapacityV1(((10.0,), (10.0,), (10.0,), (1.0,), (10.0,), (10.0,), (10.0,)))
    ep = Q.event_driven_chronological(
        chronology=clock_cls(opens, "OHLC", fill_capacity=cap),
        backend=backend,
        input_mode="orders",
        profile="audit",
        initial_capital=10_000.0,
        leverage=4.0,
        qty_step=0.1,
        min_qty=1.0,
        maintenance_ratio=0.01,
        use_funding=False,
        fee_rate=FEE_RATE,
        slippage_bps=0.0,
    )
    t = frame.index
    cmds = [
        OrderCommand(
            timestamp=t[2 + shift], order_id="entry", symbol=SYMBOL,
            side=OrderSide.BUY, order_type=OrderType.MARKET, qty=2.0,
        ),
        OrderCommand(
            timestamp=t[3 + shift], order_id="exit1", symbol=SYMBOL,
            side=OrderSide.SELL, order_type=OrderType.LIMIT, qty=2.0, price=101.0,
            reduce_only=reduce_only,
        ),
    ]
    if with_bad_first:
        cmds.append(
            OrderCommand(
                timestamp=t[4 + shift], action=OrderAction.AMEND,
                target_order_id="exit1", order_id="bad_amend",
                qty=qty_bad, price=102.0,
            )
        )
    if qty_valid is not None:
        cmds.append(
            OrderCommand(
                timestamp=t[4 + shift], action=OrderAction.AMEND,
                target_order_id="exit1", order_id="good_amend",
                qty=qty_valid, price=101.0,
            )
        )
    if reduce_only and want_valid is not None:
        rem = round(1.0 - want_valid, 1)
        if rem > 0.0:
            cmds.append(
                OrderCommand(
                    timestamp=t[6 + shift], order_id="exit2", symbol=SYMBOL,
                    side=OrderSide.SELL, order_type=OrderType.MARKET, qty=rem,
                    reduce_only=True,
                )
            )
    return ep.simulate(data=frame, order_commands=cmds, symbols=[SYMBOL])


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock_name,clock_cls,shift", CLOCKS)
@pytest.mark.parametrize("with_bad_first", [False, True])
@pytest.mark.parametrize("qty_bad", [0.05, 0.09999999999999])
@pytest.mark.parametrize("qty_valid,want_valid", [(0.29999999999999, 0.2), (0.3, 0.3)])
def test_ag571b_h1a_event_partial_bad_then_waiver_amend(
    request, backend: str, clock_name: str, clock_cls, shift: int,
    with_bad_first: bool, qty_bad: float, qty_valid: float, want_valid: float,
):
    out = _run_event_case(
        backend, clock_cls, shift,
        with_bad_first=with_bad_first, qty_bad=qty_bad,
        qty_valid=qty_valid, want_valid=want_valid, reduce_only=True,
    )
    actual_fills = [[round(float(f.signed_qty), 6), float(f.price)] for f in out.fills]
    rem = round(1.0 - want_valid, 1)
    exit2_px = 101.0 if clock_name == "V5" else 102.0
    exp_fills = [[2.0, 100.0], [-1.0, 101.0], [-want_valid, 101.0], [-rem, exit2_px]]
    (rec,) = produce_completed_outcomes(out).ledger.records
    exp_gross = 1.0 * (101.0 - 100.0) + want_valid * (101.0 - 100.0) + rem * (exit2_px - 100.0)
    exp_fees = (2.0 * 100.0 + 1.0 * 101.0 + want_valid * 101.0 + rem * exit2_px) * FEE_RATE
    exp_net = exp_gross - exp_fees
    codes = _reject_codes(out)
    got = {
        "fills": actual_fills,
        "gross_pnl": round(float(rec.gross_pnl), 9),
        "net_pnl": round(float(rec.net_pnl), 9),
        "eq_delta": round(float(out.equity.iloc[-1] - 10_000.0), 9),
        "reject_codes": codes,
    }
    exp = {
        "fills": exp_fills,
        "gross_pnl": round(exp_gross, 9),
        "net_pnl": round(exp_net, 9),
        "eq_delta": round(exp_net, 9),
        "reject_codes": [4] if with_bad_first else [],
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["net_pnl"] += 1.0
    assert _first_diff(mut, exp) == "root.net_pnl"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {
            "backend": backend, "clock": clock_name,
            "with_bad_first": with_bad_first, "qty_bad": qty_bad, "qty_valid": qty_valid,
        },
        "clock": {"route": "event_driven_chronological", "version": clock_name},
        "currency": "USD",
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": round(sum(abs(r[0]) for r in actual_fills), 6),
        "branch_evidence": {"waiver": True, "qty_bad_literal": qty_bad, "mut_check": "root.net_pnl"},
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("with_bad_first", [False, True])
@pytest.mark.parametrize("qty_bad", [0.5, 0.9999999999999])
def test_ag571b_h1b_event_non_reduce_bad_then_valid(
    request, backend: str, with_bad_first: bool, qty_bad: float,
):
    out = _run_event_case(
        backend, ChronologicalOHLCV1, 0,
        with_bad_first=with_bad_first, qty_bad=qty_bad,
        qty_valid=1.2, want_valid=1.2, reduce_only=False,
    )
    actual_fills = [[round(float(f.signed_qty), 6), float(f.price)] for f in out.fills]
    exp_fills = [[2.0, 100.0], [-1.0, 101.0], [-1.2, 101.0]]
    codes = _reject_codes(out)
    got = {"fills": actual_fills, "reject_codes": codes}
    exp = {"fills": exp_fills, "reject_codes": [4] if with_bad_first else []}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["fills"][2][0] += 0.1
    assert _first_diff(mut, exp) == "root.fills[2][0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"backend": backend, "with_bad_first": with_bad_first, "qty_bad": qty_bad},
        "clock": {"route": "event_driven_chronological", "version": "V4"},
        "currency": "USD",
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": round(sum(abs(r[0]) for r in actual_fills), 6),
        "branch_evidence": {"non_reduce": True, "mut_check": "root.fills[2][0]"},
    })


def _native_partial_amend(with_bad_first: bool, *, bad_total: int = 5, send_valid: bool = True):
    raw = frontier("fok", 7, fee=1)
    b = raw.order_bundle
    cmds = list(b.scheduled_commands)
    if with_bad_first:
        cmds.append(
            place(20, 9, action="amend", order_id=12, revision_id=2,
                  demand_count=bad_total, demand_unit="lots", price_ticks=101)
        )
    if send_valid:
        cmds.append(
            place(21, 10, action="amend", order_id=12, revision_id=3 if with_bad_first else 2,
                  demand_count=7, demand_unit="lots", price_ticks=101)
        )
    return replace(raw, order_bundle=replace(b, scheduled_commands=tuple(cmds)))


@pytest.mark.parametrize("with_bad_first", [False, True])
@pytest.mark.parametrize("bad_total", [5, 4])
def test_ag571b_h2_native_partial_bad_then_valid_total_amend(
    request, with_bad_first: bool, bad_total: int,
):
    out = replay(_native_partial_amend(with_bad_first, bad_total=bad_total, send_valid=True), 10)
    expected = [(8, 12, 6), (12, 12, 1), (13, 14, 2)]
    check(out, expected, 1)
    o12 = next(r for r in orders(out) if r["order_id"] == 12)
    reps12 = [r for r in reports(out) if r["order_id"] == 12 and r["economic_at"] in (9, 10)]
    rej_reasons = [r["reason"] for r in reps12 if r["report_kind"] == 2]
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    got = {
        "fills": actual_fills,
        "fees": out.native.order_execution.report_fee_counts.tolist(),
        "nav": int(out.nav),
        "rev12": int(o12["revision_id"]),
        "n_rej": len(rej_reasons),
    }
    exp = {
        "fills": [[12, 101, 6], [12, 101, 1], [14, 101, 2]],
        "fees": [1, 1, 1],
        "nav": 20000 + 6 * 101 + 1 * 101 + 2 * 101 - 3 + 100 * 1,
        "rev12": 3 if with_bad_first else 2,
        "n_rej": 1 if with_bad_first else 0,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp} rej={rej_reasons}"
    mut = deepcopy(got)
    mut["rev12"] += 1
    assert _first_diff(mut, exp) == "root.rev12"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"with_bad_first": with_bad_first, "bad_total": bad_total},
        "clock": {"route": "NativeFinancialStreamSessionV2", "partial_at": 8, "bad_at": 9, "valid_at": 10},
        "currency": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"rej_reasons": rej_reasons, "mut_check": "root.rev12"},
    })


@pytest.mark.parametrize("route", ["event", "native", "native_zero_demand"])
def test_ag571b_h3_invalid_amend_alone_preserves_state_guard(request, route: str):
    if route == "event":
        out = _run_event_case(
            "python", ChronologicalOHLCV1, 0,
            with_bad_first=True, qty_bad=0.05, qty_valid=None, want_valid=None, reduce_only=True,
        )
        actual_fills = [[round(float(f.signed_qty), 6), float(f.price)] for f in out.fills]
        # Original working qty=1.0 @ 101.0 stays intact and fills completely on bar 5!
        assert actual_fills == [[2.0, 100.0], [-1.0, 101.0], [-1.0, 101.0]]
        assert _reject_codes(out) == [4]
        got = {"fills": actual_fills, "reject_codes": _reject_codes(out)}
        exp = {"fills": [[2.0, 100.0], [-1.0, 101.0], [-1.0, 101.0]], "reject_codes": [4]}
        cur = "USD"
    elif route == "native_zero_demand":
        with pytest.raises(ValueError, match="demand_count") as ei:
            place(20, 9, action="amend", order_id=12, revision_id=2,
                  demand_count=0, demand_unit="lots", price_ticks=101)
        actual_fills = []
        got = {"error_type": type(ei.value).__name__}
        exp = {"error_type": "ValueError"}
        cur = "native_ticks"
    else:
        out = replay(_native_partial_amend(True, bad_total=5, send_valid=False), 10)
        # Original total=8 stays intact -> fills 6 @ 8, 1 @ 12, 1 @ 13; peer #14 fills 2 @ 13.
        expected = [(8, 12, 6), (12, 12, 1), (13, 12, 1), (13, 14, 2)]
        check(out, expected, 1)
        o12 = next(r for r in orders(out) if r["order_id"] == 12)
        assert int(o12["revision_id"]) == 1
        actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
        got = {"fills": actual_fills, "rev12": int(o12["revision_id"])}
        exp = {"fills": [[12, 101, 6], [12, 101, 1], [12, 101, 1], [14, 101, 2]], "rev12": 1}
        cur = "native_ticks"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"route": route},
        "clock": {"guard": "invalid_amend_alone"},
        "currency": cur,
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": round(sum(abs(r[0]) if route == "event" else r[2] for r in actual_fills), 6),
        "branch_evidence": {"guard": True},
    })
