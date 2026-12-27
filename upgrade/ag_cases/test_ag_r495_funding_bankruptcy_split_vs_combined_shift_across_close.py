"""AG495. Funding phase versus a voluntary exit, liquidation and signed deficit."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    FillReplayTapeV2,
    FundingReplayTapeV2,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.event_chronology_contract import chronological_market_frames
from quantbt.core.fill_replay_receipts import CAPABILITY as RECEIPT_CAP
from quantbt.core.funding_clock import FundingEventRates
from quantbt.verification.canonical_trace_v2 import CanonicalEventKindV2
from tests.q12116.test_funding_bankruptcy_disclosure import bars, replay

SEED = 20261495


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _run_fill_replay(
    *,
    capital: float,
    mm: float,
    phase: str,
    fill_rows: list[dict],
    funding_rows: list[dict],
    data: pd.DataFrame | None = None,
):
    ep = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=capital,
        leverage=200.0,
        maintenance_ratio=mm,
        funding_phase=phase,
        liquidation_fee_rate=0.0,
        report_level="audit",
    )
    fills = FillReplayTapeV2.from_frame(pd.DataFrame(fill_rows), symbols=("A",), contract_sizes=(1.0,))
    funding = FundingReplayTapeV2.from_frame(pd.DataFrame(funding_rows), symbols=("A",))
    return ep.backtest(data=bars() if data is None else data, symbols=["A"], fill_replay=fills, funding_replay=funding)


def _funding_trace_count(res) -> int:
    return sum(
        1 for r in res.metadata["canonical_trace_v2"].rows
        if r.event_kind is CanonicalEventKindV2.FUNDING_APPLIED
    )


@pytest.mark.parametrize("mode", ["combined", "split_same_bar"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("capital", [5.9, 6.0, 6.1])
@pytest.mark.parametrize("phase", ["before_fills_at_close", "after_fills_at_close"])
def test_ag495_h1a_split_vs_combined_same_bar_around_zero(
    request, mode: str, side: int, capital: float, phase: str
):
    fill_rows = [dict(bar_index=1, signed_qty=side * 10.0, price=100.0, fee=0.0, symbol="A")]
    if mode == "combined":
        f_rows = [dict(bar_index=3, sequence=0, event_id=1, rate=side * 0.006, symbol="A")]
        exp_count = 1
    else:
        f_rows = [
            dict(bar_index=3, sequence=0, event_id=1, rate=side * 0.002, symbol="A"),
            dict(bar_index=3, sequence=1, event_id=2, rate=side * 0.004, symbol="A"),
        ]
        exp_count = 2
    res = _run_fill_replay(capital=capital, mm=0.005, phase=phase, fill_rows=fill_rows, funding_rows=f_rows)
    exp_signed = float(Decimal(str(capital)) - Decimal("6"))
    exp_deficit = float(max(Decimal("0"), Decimal("6") - Decimal(str(capital))))
    got_signed = float(res.equity.iloc[-1])
    got_deficit = float(res.metadata["bankruptcy_deficit"])
    got_acc_cnt = int(res.metadata["accepted_funding_count"])
    got_trace_cnt = _funding_trace_count(res)
    assert got_signed == pytest.approx(exp_signed, rel=0, abs=1e-12)
    assert got_deficit == pytest.approx(exp_deficit, rel=0, abs=1e-12)
    assert bool(res.liquidated) is True
    assert int(res.liquidation_bar) == 3
    assert got_acc_cnt == exp_count
    assert got_trace_cnt == exp_count
    assert res.metadata["bankruptcy_ledger_v1"]["equity_treatment"] == "signed_terminal_balance"
    assert res.diagnostics.bankruptcy_deficit.tolist() == pytest.approx([0, 0, 0, exp_deficit, 0, 0], abs=1e-12)
    _record(
        {
            "round": "AG495",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"mode": mode, "side": side, "capital": capital, "phase": phase},
            "clock": {"fill_bar": 1, "funding_bar": 3, "liq_bar": 3},
            "currency": "quote_decimal",
            "got": {
                "signed_cash": got_signed,
                "deficit": got_deficit,
                "liq_bar": int(res.liquidation_bar),
                "accepted_funding_count": got_acc_cnt,
                "funding_trace_count": got_trace_cnt,
            },
            "exp": {"signed_cash": exp_signed, "deficit": exp_deficit, "liq_bar": 3, "funding_count": exp_count},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("bar_2nd", [2, 3, 4])
def test_ag495_h1b_shift_second_debit_across_liquidation_bar(request, side: int, bar_2nd: int):
    fill_rows = [dict(bar_index=1, signed_qty=side * 10.0, price=100.0, fee=0.0, symbol="A")]
    rows = [
        (3, 1, 0.0055),
        (bar_2nd, 2, 0.0005),
    ]
    rows.sort(key=lambda r: (r[0], r[1]))
    f_rows = [
        dict(bar_index=b, sequence=i, event_id=eid, rate=side * rt, symbol="A")
        for i, (b, eid, rt) in enumerate(rows)
    ]
    res = _run_fill_replay(capital=5.1, mm=0.005, phase="after_fills_at_close", fill_rows=fill_rows, funding_rows=f_rows)
    if bar_2nd == 2:
        exp_liq_bar, exp_signed, exp_def, exp_funding = 2, 4.6, 0.0, [0, 0, 0.5, 0, 0, 0]
    elif bar_2nd == 3:
        exp_liq_bar, exp_signed, exp_def, exp_funding = 3, -0.9, 0.9, [0, 0, 0, 6.0, 0, 0]
    else:
        exp_liq_bar, exp_signed, exp_def, exp_funding = 3, -0.4, 0.4, [0, 0, 0, 5.5, 0, 0]

    assert int(res.liquidation_bar) == exp_liq_bar
    assert float(res.equity.iloc[-1]) == pytest.approx(exp_signed, rel=0, abs=1e-12)
    assert float(res.metadata["bankruptcy_deficit"]) == pytest.approx(exp_def, rel=0, abs=1e-12)
    assert res.funding.tolist() == pytest.approx(exp_funding, abs=1e-12)

    # Future bar-5 price mutation invariance (flat after bar <= 3)
    df_alt = bars()
    df_alt.iloc[5, :4] = 150.0
    res_alt = _run_fill_replay(
        capital=5.1, mm=0.005, phase="after_fills_at_close", fill_rows=fill_rows, funding_rows=f_rows, data=df_alt
    )
    assert float(res_alt.equity.iloc[-1]) == pytest.approx(exp_signed, rel=0, abs=1e-12)
    got_f = [float(x) for x in res.funding.tolist()]
    mutated = deepcopy(got_f)
    mutated[exp_liq_bar] += 0.1
    diff = _first_diff(mutated, got_f)
    assert diff
    _record(
        {
            "round": "AG495",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"close_kind": "liquidation", "side": side, "bar_2nd": bar_2nd},
            "clock": {"fill_bar": 1, "debit1_bar": 3, "debit2_bar": bar_2nd, "liq_bar": int(res.liquidation_bar)},
            "currency": "quote_decimal",
            "got": {"signed_cash": float(res.equity.iloc[-1]), "deficit": float(res.metadata["bankruptcy_deficit"]), "funding": got_f, "mutation_diff": diff},
            "exp": {"signed_cash": exp_signed, "deficit": exp_def, "funding": exp_funding},
        }
    )


@pytest.mark.parametrize("phase", ["before_fills_at_close", "after_fills_at_close"])
@pytest.mark.parametrize("bar_2nd", [2, 3, 4])
def test_ag495_h1b_shift_second_debit_across_voluntary_close(request, phase: str, bar_2nd: int):
    fill_rows = [
        dict(bar_index=1, signed_qty=10.0, price=100.0, fee=0.0, symbol="A"),
        dict(bar_index=3, signed_qty=-10.0, price=100.0, fee=0.0, symbol="A"),
    ]
    f_rows = [dict(bar_index=bar_2nd, sequence=0, event_id=2, rate=0.0005, symbol="A")]
    res = _run_fill_replay(capital=10.0, mm=0.005, phase=phase, fill_rows=fill_rows, funding_rows=f_rows)
    charged = bar_2nd == 2 or (bar_2nd == 3 and phase == "before_fills_at_close")
    exp_signed = 9.5 if charged else 10.0
    exp_total_fund = 0.5 if charged else 0.0
    assert bool(res.liquidated) is False
    assert float(res.funding.sum()) == pytest.approx(exp_total_fund, abs=1e-12)
    assert float(res.equity.iloc[-1]) == pytest.approx(exp_signed, abs=1e-12)
    _record(
        {
            "round": "AG495",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"close_kind": "voluntary", "phase": phase, "bar_2nd": bar_2nd},
            "clock": {"open_bar": 1, "close_bar": 3, "debit_bar": bar_2nd},
            "currency": "quote_decimal",
            "got": {"signed_cash": float(res.equity.iloc[-1]), "total_funding": float(res.funding.sum())},
            "exp": {"signed_cash": exp_signed, "total_funding": exp_total_fund},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
def test_ag495_h2_regression_chronological_point_and_fee_replay(request, backend: str, version: int):
    frame = bars()
    idx = frame.index
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    profile = cls(opening_ns=tuple((idx - pd.Timedelta(minutes=1)).asi8.tolist()), path="OHLC")
    rates = FundingEventRates(pd.Series([0.006], index=idx[3:4]))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=profile, input_mode="orders", profile="audit", backend=backend,
        initial_capital=5.1, leverage=200.0, fee_rate=0.0, slippage_bps=0.0,
        use_funding=True, funding_rate=rates, qty_step=1.0,
    )
    entry = OrderCommand(timestamp=idx[3], order_id="e", symbol="A", side=OrderSide.BUY, order_type=OrderType.MARKET, qty=10.0)
    res = ep.simulate(data=frame, symbols=["A"], order_commands=[entry])
    if version == 5:
        assert not res.liquidated and float(res.funding.sum()) == 0.0
    else:
        assert res.liquidated and int(res.liquidation_bar) == 3
        assert float(res.diagnostics.bankruptcy_deficit.sum()) == pytest.approx(0.9)
    # Disabled MM control on fill_replay
    ctrl = replay(0.0, rate=0.006)
    assert not ctrl.liquidated and float(ctrl.metadata["bankruptcy_deficit"]) == 0.0
    assert float(ctrl.metadata["ending_deficit"]) == pytest.approx(0.9)
    _record(
        {
            "round": "AG495",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"backend": backend, "version": version},
            "clock": {"version": version, "funding_bar": 3},
            "currency": "quote_decimal",
            "got": {"liquidated": bool(res.liquidated), "funding_sum": float(res.funding.sum()), "disabled_mm_ending_deficit": float(ctrl.metadata["ending_deficit"])},
            "exp": {"liquidated": version == 4, "funding_sum": 6.0 if version == 4 else 0.0},
        }
    )


@pytest.mark.parametrize("guard", ["dup_funding_event_id", "out_of_order_funding", "post_only_meta", "mark_px_col"])
def test_ag495_h3_guard_funding_and_contract_boundaries(request, guard: str):
    if guard == "dup_funding_event_id":
        fill_rows = [dict(bar_index=1, signed_qty=10.0, price=100.0, fee=0.0, symbol="A")]
        f_rows = [
            dict(bar_index=3, sequence=0, event_id=7, rate=0.002, symbol="A"),
            dict(bar_index=3, sequence=1, event_id=7, rate=0.004, symbol="A"),
        ]
        res = _run_fill_replay(capital=10.0, mm=0.005, phase="after_fills_at_close", fill_rows=fill_rows, funding_rows=f_rows)
        assert int(res.metadata["accepted_funding_count"]) == 1
        assert int(res.metadata["rejected_funding_count"]) == 1
        assert float(res.funding.sum()) == pytest.approx(2.0)
        rej = [r for r in res.metadata[RECEIPT_CAP].rows if not r.accepted]
        assert len(rej) == 1 and int(rej[0].reason_code) == 12
        got = {"accepted": 1, "rejected": 1, "reason_code": int(rej[0].reason_code)}
        exp = {"accepted": 1, "rejected": 1, "reason_code": 12}
    elif guard == "out_of_order_funding":
        fill_rows = [dict(bar_index=1, signed_qty=10.0, price=100.0, fee=0.0, symbol="A")]
        f_rows = [
            dict(bar_index=3, sequence=0, event_id=1, rate=0.002, symbol="A"),
            dict(bar_index=2, sequence=1, event_id=2, rate=0.004, symbol="A"),
        ]
        with pytest.raises((ValueError, TypeError)) as exc:
            _run_fill_replay(capital=10.0, mm=0.005, phase="after_fills_at_close", fill_rows=fill_rows, funding_rows=f_rows)
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"error_type": "ValueError/TypeError"}
    elif guard == "post_only_meta":
        with pytest.raises(NotImplementedError, match="post_only") as exc:
            OrderCommand(
                timestamp=bars().index[1], symbol="A", order_type=OrderType.LIMIT,
                side=OrderSide.BUY, price=100.0, qty=1.0, metadata={"post_only": True},
            )
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"match": "post_only"}
    else:
        with pytest.raises(NotImplementedError, match="mark_px") as exc:
            chronological_market_frames({"A": bars().assign(mark_px=1.0)})
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"match": "mark_px"}
    _record(
        {
            "round": "AG495",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_decimal",
            "got": got,
            "exp": exp,
        }
    )
