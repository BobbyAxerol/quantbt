"""AG527. Compare FOK replacement, competing IOC and protective stop capacity on V4 and V5."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import OrderAction, OrderCommand, OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import _command, _commands, _endpoint, _market, _run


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
            "round": "AG527",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _scenario(sign: int, budget: int, bar4_px: int = 100):
    bar2_px = 100 - 5 * sign
    bar2_row = (100, 100, 95, 95) if sign == 1 else (100, 105, 100, 105)
    data = _market(
        (100, 100, 100, 100),
        (100, 100, 100, 100),
        bar2_row,
        (bar2_px, bar2_px, bar2_px, bar2_px),
        (bar4_px, bar4_px, bar4_px, bar4_px),
    )
    opening, closing = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common_a = dict(side=closing, qty=2.0, reduce_only=True, oco_group_id="prot", strategy_id="alpha")
    orders = [
        _command(data, 1, "entry_a", side=opening, qty=2.0, strategy_id="alpha"),
        _command(data, 1, "entry_b", side=opening, qty=2.0, strategy_id="beta"),
        _command(data, 1, "tp_a", kind=OrderType.LIMIT, price=100 + sign * 10, **common_a),
        _command(data, 1, "sl_a", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common_a),
        _command(
            data, 2, "rep_a", action=OrderAction.REPLACE, target_order_id="tp_a", tif=TimeInForce.FOK, **common_a
        ),
        _command(
            data, 2, "beta_ioc", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC, strategy_id="beta"
        ),
    ]
    return data, orders, bar2_px


def _measure(out, data):
    fills = [
        {
            "order_id": str(f.order_id),
            "qty": int(f.qty),
            "signed_qty": int(f.signed_qty),
            "price": int(f.price),
            "bar": int(data.index.get_loc(f.timestamp)),
            "phase": str(f.metadata["phase"]),
        }
        for f in out.fills
    ]
    exits = [r for r in fills if r["order_id"] not in ("entry_a", "entry_b")]
    audit = _commands(out)
    return {
        "raw_fill_count": int(len(fills)),
        "raw_total_lots": int(sum(r["qty"] for r in fills)),
        "fills": fills,
        "exits": exits,
        "terminal_pos": int(out.positions.iloc[-1, 0]),
        "total_fee": float(out.fees.sum()),
        "terminal_equity": float(out.equity.iloc[-1]),
        "rep_a_fill_qty": int(audit.loc["rep_a", "fill_qty"]),
        "rep_a_outcome": str(audit.loc["rep_a", "command_outcome"]),
        "sl_a_status": str(audit.loc["sl_a", "lifecycle_order_status"]),
        "beta_ioc_fill_qty": int(audit.loc["beta_ioc", "fill_qty"]),
        "working_any": bool(audit["working_qty"].any()),
    }


def _expected(version: int, sign: int, budget: int):
    bar2_px = 100 - 5 * sign
    entry_phase = "OPEN" if version == 4 else "CLOSE"
    fills = [
        {"order_id": "entry_a", "qty": 2, "signed_qty": 2 * sign, "price": 100, "bar": 1, "phase": entry_phase},
        {"order_id": "entry_b", "qty": 2, "signed_qty": 2 * sign, "price": 100, "bar": 1, "phase": entry_phase},
    ]
    if version == 4:
        if budget == 2:
            fills.append({"order_id": "rep_a", "qty": 2, "signed_qty": -2 * sign, "price": 100, "bar": 2, "phase": "OPEN"})
            rep_fill, beta_fill, term_pos, sl_status, rep_outcome = 2, 0, 2 * sign, "CANCELED", "ACCEPTED"
        elif budget == 1:
            fills.append({"order_id": "beta_ioc", "qty": 1, "signed_qty": -sign, "price": 100, "bar": 2, "phase": "OPEN"})
            fills.append({"order_id": "sl_a", "qty": 2, "signed_qty": -2 * sign, "price": bar2_px, "bar": 3, "phase": "OPEN"})
            rep_fill, beta_fill, term_pos, sl_status, rep_outcome = 0, 1, sign, "FILLED", "REJECTED"
        else:
            fills.append({"order_id": "sl_a", "qty": 2, "signed_qty": -2 * sign, "price": bar2_px, "bar": 3, "phase": "OPEN"})
            rep_fill, beta_fill, term_pos, sl_status, rep_outcome = 0, 0, 2 * sign, "FILLED", "REJECTED"
    else:
        # V5 (CloseIngressOHLCV1): bar-1 orders execute at bar-1 CLOSE; bar-2 orders arrive
        # at bar-2 CLOSE, so sl_a triggers during bar-2 PATH BEFORE rep_a and beta_ioc arrive.
        if budget == 2:
            fills.append({"order_id": "sl_a", "qty": 2, "signed_qty": -2 * sign, "price": bar2_px, "bar": 2, "phase": "PATH"})
            rep_fill, beta_fill, term_pos, sl_status, rep_outcome = 0, 0, 2 * sign, "FILLED", "REJECTED"
        elif budget == 1:
            fills.append({"order_id": "sl_a", "qty": 1, "signed_qty": -sign, "price": bar2_px, "bar": 2, "phase": "PATH"})
            fills.append({"order_id": "sl_a", "qty": 1, "signed_qty": -sign, "price": bar2_px, "bar": 3, "phase": "OPEN"})
            rep_fill, beta_fill, term_pos, sl_status, rep_outcome = 0, 0, 2 * sign, "FILLED", "REJECTED"
        else:
            fills.append({"order_id": "sl_a", "qty": 2, "signed_qty": -2 * sign, "price": bar2_px, "bar": 3, "phase": "OPEN"})
            rep_fill, beta_fill, term_pos, sl_status, rep_outcome = 0, 0, 2 * sign, "FILLED", "REJECTED"
    exits = [r for r in fills if r["order_id"] not in ("entry_a", "entry_b")]
    fee = sum(r["qty"] * r["price"] for r in fills) / 128.0
    # Mark-to-market at bar 4 close = 100 (entry price), so open position has 0 unrealized PnL!
    realized = sum((-r["signed_qty"]) * (r["price"] - 100) for r in exits)
    exp = {
        "raw_fill_count": len(fills),
        "raw_total_lots": sum(r["qty"] for r in fills),
        "fills": fills,
        "exits": exits,
        "terminal_pos": term_pos,
        "total_fee": fee,
        "terminal_equity": 1000.0 + realized - fee,
        "rep_a_fill_qty": rep_fill,
        "rep_a_outcome": rep_outcome,
        "sl_a_status": sl_status,
        "beta_ioc_fill_qty": beta_fill,
        "working_any": False,
    }
    return exp


def _cold_restore_check(data, orders, version: int, backend: str, capacity):
    if version != 4:
        return None
    ep = _endpoint(data, version, backend, capacity=capacity, fee=1 / 128)
    chronology = ep.config.execution_contract
    by_bar: dict[int, list[OrderCommand]] = {}
    for cmd in orders:
        b = int(data.index.get_loc(cmd.timestamp))
        by_bar.setdefault(b, []).append(cmd)

    def producer(window):
        for b, cmds in by_bar.items():
            if int(data.index[b].value) == window.effective_close_ns:
                return tuple(cmds)
        return ()

    src_sha = sha256(b"ag527-cold-tape-v1").hexdigest()
    schedule = tuple((data.index[b], data.index[b - 1]) for b in sorted(by_bar))
    tape = chronology.prepare_order_tape(
        data, symbols=("X",), schedule=schedule, lookback_bars=1, producer=producer, producer_sha256=src_sha
    )
    restored = type(tape).from_json(tape.payload, expected_sha256=tape.identity)
    cold = ep.simulate(data=data, symbols=("X",), order_commands=restored)
    return _measure(cold, data)


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("budget", [0, 1, 2])
def test_ag527_h1a_oco_replace_sibling_other_owner_ioc_cap012(
    request, version: int, backend: str, sign: int, budget: int
):
    data, orders, _ = _scenario(sign, budget)
    cap = (0, 4, budget, 4, 4)
    out = _run(data, orders, version, backend, capacity=cap, fee=1 / 128)
    got = _measure(out, data)
    exp = _expected(version, sign, budget)
    diff = _first_diff(got, exp)
    assert diff is None, f"mismatch {diff}\ngot={got}\nexp={exp}"

    # Cold restore parity for V4
    cold = _cold_restore_check(data, orders, version, backend, cap)
    if cold is not None:
        assert _first_diff(got, cold) is None, f"cold restore diff: {_first_diff(got, cold)}"

    # Strategy route parity
    strat_out = _run(data, orders, version, backend, route="strategy", capacity=cap, fee=1 / 128)
    strat_got = _measure(strat_out, data)
    assert _first_diff(got, strat_got) is None

    # Mutated deepcopy single-field exact-path check
    mut1 = deepcopy(got)
    mut1["fills"][0]["qty"] += 1
    assert _first_diff(mut1, exp) == "root.fills[0].qty"
    mut2 = deepcopy(got)
    mut2["raw_total_lots"] += 1
    assert _first_diff(mut2, exp) == "root.raw_total_lots"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"version": version, "backend": backend, "sign": sign, "budget": budget, "capacity": list(cap)},
        "got": got,
        "exp": exp,
        "clock": {"fill_bars": [r["bar"] for r in got["fills"]], "fill_phases": [r["phase"] for r in got["fills"]]},
        "currency_unit": "quote_float_f128",
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_fill_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {
            "fok_failed_atomically": budget < 2 and got["rep_a_fill_qty"] == 0 and got["sl_a_status"] == "FILLED",
            "fok_succeeded_canceled_sibling": budget == 2 and got["rep_a_fill_qty"] == 2 and got["sl_a_status"] == "CANCELED",
            "beta_ioc_won_last_lot": budget == 1 and got["beta_ioc_fill_qty"] == 1,
            "cold_restore_checked": cold is not None,
        },
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("sign", [-1, 1])
def test_ag527_h1b_future_bar4_invariance_and_mutation(request, version: int, sign: int):
    base_df, orders, _ = _scenario(sign, 1, bar4_px=100)
    mut_df, _, _ = _scenario(sign, 1, bar4_px=115)
    assert not base_df.equals(mut_df)
    assert base_df.iloc[:4].equals(mut_df.iloc[:4])
    assert float(base_df.iloc[4, 3]) != float(mut_df.iloc[4, 3])

    cap = (0, 4, 1, 4, 4)
    out_b = _run(base_df, orders, version, "rust", capacity=cap, fee=1 / 128)
    out_m = _run(mut_df, orders, version, "rust", capacity=cap, fee=1 / 128)
    got_b = _measure(out_b, base_df)
    got_m = _measure(out_m, mut_df)
    assert _first_diff(got_b["fills"], got_m["fills"]) is None
    assert out_b.equity.iloc[:4].equals(out_m.equity.iloc[:4])
    assert float(out_b.equity.iloc[4]) != float(out_m.equity.iloc[4])

    exp = _expected(version, sign, 1)
    assert _first_diff(got_b, exp) is None

    mut_copy = deepcopy(got_b)
    mut_copy["fills"][2]["qty"] += 1
    assert _first_diff(mut_copy, exp) == "root.fills[2].qty"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"version": version, "sign": sign, "budget": 1, "bar4_mut_px": 115},
        "got": got_b,
        "exp": exp,
        "clock": {"cutoff_bar": 3, "mutated_bar": 4},
        "currency_unit": "quote_float_f128",
        "fills": got_b["fills"],
        "exits": got_b["exits"],
        "raw_row_count": got_b["raw_fill_count"],
        "raw_total_lots": got_b["raw_total_lots"],
        "branch_evidence": {
            "future_inputs_differ": True,
            "prefix_fills_identical": True,
            "bar4_equity_diverged": True,
        },
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag527_h2_regression_3lot_budget1(request, version: int, backend: str):
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110.0, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95.0, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, 1, 3, 3), fee=1 / 128)
    got = [(str(f.order_id), int(f.qty), int(f.price)) for f in out.fills]
    exp = [("entry", 3, 100), ("other", 1, 100), ("tp", 2, 112)]
    assert _first_diff(got, exp) is None
    assert int(out.positions.iloc[-1, 0]) == 0
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"version": version, "backend": backend, "budget": 1},
        "got": {"fills": got},
        "exp": {"fills": exp},
        "clock": {"mode": "regression"},
        "currency_unit": "quote_float_f128",
        "fills": got,
        "exits": got[1:],
        "raw_row_count": len(got),
        "raw_total_lots": sum(q for _, q, _ in got),
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("guard_kind", ["tampered_tape_sha", "foreign_flat_reduce_only"])
def test_ag527_h3_guards(request, guard_kind: str):
    data, orders, _ = _scenario(1, 2)
    if guard_kind == "tampered_tape_sha":
        ep = _endpoint(data, 4, "rust", capacity=(0, 4, 2, 4, 4), fee=1 / 128)
        chronology = ep.config.execution_contract
        by_bar = {1: orders[:4], 2: orders[4:]}

        def producer(window):
            for b, cmds in by_bar.items():
                if int(data.index[b].value) == window.effective_close_ns:
                    return tuple(cmds)
            return ()

        src_sha = sha256(b"ag527-guard").hexdigest()
        tape = chronology.prepare_order_tape(
            data,
            symbols=("X",),
            schedule=((data.index[1], data.index[0]), (data.index[2], data.index[1])),
            lookback_bars=1,
            producer=producer,
            producer_sha256=src_sha,
        )
        tampered = tape.payload.replace("alpha", "gamma", 1)
        assert tampered != tape.payload
        with pytest.raises(ValueError) as exc:
            type(tape).from_json(tampered, expected_sha256=tape.identity)
        info = {"error_class": type(exc.value).__name__, "error_msg": str(exc.value)}
    else:
        # Beta holds 0 lots; reduce_only SELL by beta must NOT close alpha's 2 lots.
        # (Separated from AG506-F1: checks fills/position/command_outcome, not Python lifecycle reject_code.)
        cmds = [
            _command(data, 1, "entry_a", side=OrderSide.BUY, qty=2.0, strategy_id="alpha"),
            _command(
                data, 2, "beta_flat", side=OrderSide.SELL, qty=2.0, reduce_only=True, tif=TimeInForce.IOC, strategy_id="beta"
            ),
        ]
        out = _run(data, cmds, 4, "rust", capacity=(0, 4, 4, 4, 4), fee=1 / 128)
        audit = _commands(out)
        fills = [(str(f.order_id), int(f.qty), int(f.price)) for f in out.fills]
        assert fills == [("entry_a", 2, 100)]
        assert int(out.positions.iloc[-1, 0]) == 2
        assert int(audit.loc["beta_flat", "fill_qty"]) == 0
        assert float(audit.loc["beta_flat", "cancelled_qty"]) == 2.0
        assert str(audit.loc["beta_flat", "lifecycle_order_status"]) == "CANCELED"
        info = {
            "fills": fills,
            "beta_outcome": str(audit.loc["beta_flat", "command_outcome"]),
            "beta_status": str(audit.loc["beta_flat", "lifecycle_order_status"]),
            "beta_cancelled_qty": float(audit.loc["beta_flat", "cancelled_qty"]),
            "separated_ag506_f1": True,
        }

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "got": info,
        "exp": {"guard_passed": True},
        "clock": {"guard": guard_kind},
        "currency_unit": "n/a",
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard_kind": guard_kind, "separated_ag506_f1": True},
    })
