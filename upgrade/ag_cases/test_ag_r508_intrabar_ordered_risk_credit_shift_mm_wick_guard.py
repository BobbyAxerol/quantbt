"""AG508. Opening risk before later funding or wick changes."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt.core.execution_contract import ExecutionContract, IntrabarSameBarPolicy
from quantbt.core.intrabar_reference import IntrabarEventFlag, IntrabarIntentTape, IntrabarLevelMode, run_intrabar_reference
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.schema import AccountConfig
from quantbt.preparation.native_intrabar_requests import prepare_intrabar_request
from tests.q12116.test_intrabar_ordered_risk import boundary, request_fixture

SEED = 20261508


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


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("open_delta", [-60, -40])
@pytest.mark.parametrize("rate", [-0.2, 0.0])
def test_ag508_h1a_open_insolvency_vs_rescue_credit_shift(
    request, side: int, open_delta: int, rate: float
):
    # Long 19 @100, equity=1000, mm=0:
    # - open_delta=-60 -> price moves 60 against position (long: 40, short: 160), equity=1000 - 19*60 = -140 < 0 -> liquidated at open before rescue credit!
    # - open_delta=-40 -> price moves 40 against position (long: 60, short: 140), equity=1000 - 19*40 = 240 > 0 -> survives open, close funding applies!
    px = float(100 + side * open_delta)
    # Use exact opposite sign of credit rate for short so rate=-0.2 always represents rescue credit
    eff_rate = rate if side == 1 else -rate
    res = boundary(
        equity=1000.0,
        position=side * 19.0,
        last_reference=100.0,
        open_price=px,
        high=px,
        low=px,
        close=px,
        stop=float("nan"),
        maintenance_ratio=0.0,
        close_funding_rate=eff_rate,
    )
    insolvent = abs(open_delta) == 60
    if insolvent:
        assert res.reason == "liquidation"
        assert not res.funding_applied
        assert res.funding == 0.0
    else:
        assert res.reason is None
        assert res.funding_applied
        exp_funding = float(Fraction(19) * Fraction(int(px)) * Fraction(str(rate)))
        assert res.funding == pytest.approx(exp_funding)
    _record(
        {
            "round": "AG508",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "open_price": px, "close_funding_rate": eff_rate},
            "clock": {"open_valuation": 0, "close_funding": 1},
            "currency": "quote_float",
            "got": {
                "reason": res.reason,
                "reference": float(res.reference),
                "equity": float(res.equity),
                "funding_applied": bool(res.funding_applied),
                "funding": float(res.funding),
            },
            "exp": {"insolvent": insolvent, "funding_applied": not insolvent},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("mm_shift", [-1, 1])
def test_ag508_h1a_near_mm_exact_fraction_boundary(request, side: int, mm_shift: int):
    # Position=100, entry=100, equity=1000 -> at flat bar px=100, mm threshold is exact 1000/(100*100) = 1/10.
    mm = float(Fraction(1, 10) + Fraction(mm_shift, 10_000))
    res = boundary(
        equity=1000.0,
        position=side * 100.0,
        last_reference=100.0,
        open_price=100.0,
        high=100.0,
        low=100.0,
        close=100.0,
        stop=float("nan"),
        maintenance_ratio=mm,
    )
    exp_reason = "liquidation" if mm_shift > 0 else None
    assert res.reason == exp_reason
    _record(
        {
            "round": "AG508",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "mm_shift_bps": mm_shift, "mm": mm},
            "clock": {"valuation": 0},
            "currency": "quote_float",
            "got": {"reason": res.reason, "equity": float(res.equity)},
            "exp": {"reason": exp_reason},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("wick_after", [0, 20])
def test_ag508_h1b_post_liquidation_wick_invariance_and_mutation(
    request, side: int, wick_after: int
):
    # Liquidation occurs at Open (long open=40, short open=160); mutate opposite wick strictly AFTER open.
    px = 40.0 if side == 1 else 160.0
    high = px + wick_after if side == 1 else px
    low = px if side == 1 else px - wick_after
    res = boundary(
        equity=1000.0,
        position=side * 19.0,
        last_reference=100.0,
        open_price=px,
        high=high,
        low=low,
        close=px,
        stop=float("nan"),
        maintenance_ratio=0.0,
    )
    base = boundary(
        equity=1000.0,
        position=side * 19.0,
        last_reference=100.0,
        open_price=px,
        high=px,
        low=px,
        close=px,
        stop=float("nan"),
        maintenance_ratio=0.0,
    )
    got_state = [res.reason, float(res.reference), float(res.equity)]
    base_state = [base.reason, float(base.reference), float(base.equity)]
    assert got_state == base_state == ["liquidation", px, -140.0]
    mutated = deepcopy(got_state)
    mutated[1] += 1.0
    diff = _first_diff(mutated, base_state)
    assert diff
    _record(
        {
            "round": "AG508",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "open_price": px, "wick_after": wick_after, "high": high, "low": low},
            "clock": {"open_liq": 0, "post_wick": 1},
            "currency": "quote_float",
            "got": {"state": got_state, "mutation_diff": diff},
            "exp": {"state": base_state},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
def test_ag508_h2_regression_reference_liquidation(request, side: int):
    frame = pd.DataFrame(
        [[100.0] * 4, [100.0] * 4, [100.0, 115.0, 85.0, 100.0]],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC"),
    )
    inputs = dict(
        tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(
            entry_side=[side, 0, 0],
            entry_size=[190.0] * 3,
            stop_value=[90.0 if side > 0 else 110.0] * 3,
            level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        ),
        account=AccountConfig(initial_capital=1000.0, leverage=20.0, maintenance_ratio=0.05),
        contract=ExecutionContract.intrabar_bracket_chronological(
            close_on_last_bar=False,
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH if side > 0 else IntrabarSameBarPolicy.OHLC_PATH,
        ),
    )
    result = run_intrabar_reference(**inputs)
    assert float(result.equity.iloc[-1]) == 0.0
    assert result.liquidated is True
    assert result.fills[-1].reason.value == "liquidation"
    assert not int(result.event_flags.iloc[-1]) & int(IntrabarEventFlag.FUNDING)
    _record(
        {
            "round": "AG508",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"side": side, "qty": 190.0, "mm": 0.05},
            "clock": {"liq_bar": 2},
            "currency": "quote_float",
            "got": {"equity": float(result.equity.iloc[-1]), "reason": result.fills[-1].reason.value},
            "exp": {"equity": 0.0, "reason": "liquidation"},
        }
    )


@pytest.mark.parametrize("guard", ["missing_capability", "invalid_policy"])
def test_ag508_h3_guard_prepare_rejects_invalid_profiles(request, guard: str):
    if guard == "missing_capability":
        cache, market, kwargs, calls = request_fixture(capability=False, schema=1)
        with pytest.raises(RuntimeError, match="ordered_risk_v1 schema 1") as exc:
            prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=2, reuse_request=False)
        assert not calls and not cache._request_cache
        got = {"error": str(exc.value), "native_calls": len(calls)}
        exp = {"error_match": "ordered_risk_v1 schema 1", "native_calls": 0}
    else:
        cache, market, kwargs, calls = request_fixture(capability=True, schema=1)
        with pytest.raises(ValueError, match="risk_order_policy must be integer") as exc:
            prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=0)
        assert not calls
        got = {"error": str(exc.value), "native_calls": len(calls)}
        exp = {"error_match": "risk_order_policy must be integer", "native_calls": 0}
    _record(
        {
            "round": "AG508",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_float",
            "got": got,
            "exp": exp,
        }
    )
