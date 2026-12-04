"""Bounded synthetic controls, not native-wheel or optimizer qualification.

52 financial cases: 12 boundary + 8 legacy + 12 reversal + 20 controls.
Each calls reference once and Numba once; Numba audit executes two passes.
Qualification requires Q121_ENTRY_MARGIN_PACKETS; ordinary pytest uses tmp_path.
"""
from __future__ import annotations

from dataclasses import fields, is_dataclass, replace
from enum import Enum
import hashlib
import json
import math
import os
from pathlib import Path
import uuid

import numpy as np
import pandas as pd
import pytest
from numba import config as numba_config

from quantbt.core import intrabar_kernel as kernels
from quantbt.core.execution_contract import EntryMarginPolicy, ExecutionContract
from quantbt.core.intrabar_reference import IntrabarEventFlag, IntrabarIntentTape, run_intrabar_reference
from quantbt.core.intrabar_session import IntrabarSessionTape, SessionExecutionPolicy
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.schema import AccountConfig

LEGACY = EntryMarginPolicy.LEGACY_PRE_FEE_V1
POST_FEE = EntryMarginPolicy.POST_ENTRY_FEE_V1
PATHS = ("equity", "position", "average_entry", "active_stop", "active_take_profit", "fees", "funding")


def _wire(value):
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {field.name: _wire(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, pd.Series):
        return _wire({"name": value.name, "dtype": str(value.dtype), **value.to_frame().to_dict("split")})
    if isinstance(value, pd.DataFrame):
        return _wire({**value.to_dict("split"), "dtypes": [str(dtype) for dtype in value.dtypes]})
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, np.ndarray):
        return _wire({"dtype": str(value.dtype), "shape": list(value.shape), "values": value.tolist()})
    if isinstance(value, np.generic):
        return _wire(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": str(value)}
    if isinstance(value, dict):
        return {key: _wire(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_wire(item) for item in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    raise TypeError(f"unsupported packet type: {type(value).__name__}")


def _save(path, packet):
    with path.open("x", encoding="ascii") as stream:
        json.dump(_wire(packet), stream, ensure_ascii=True, allow_nan=False, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def _run_pair(tmp_path, request, *, sides, sizes, session_on, prices=(100.0, 100.0),
              policy=POST_FEE, account=None, **controls):
    configured = os.environ.get("Q121_ENTRY_MARGIN_PACKETS")
    require_compiled = os.environ.get("Q121_REQUIRE_COMPILED") == "1"
    if require_compiled and not configured:
        pytest.fail("Q121_ENTRY_MARGIN_PACKETS is required for financial qualification")
    root = Path(configured) if configured else tmp_path
    root.mkdir(parents=True, exist_ok=True)
    node = request.node.nodeid
    identity = hashlib.sha256(node.encode()).hexdigest()[:16] + "-" + uuid.uuid4().hex
    frame = pd.DataFrame({**{key: prices for key in ("open", "high", "low", "close")}, "volume": 1.0},
                         index=pd.date_range("2024-01-01", periods=len(prices), freq="1h", tz="UTC"))
    contract = ExecutionContract.intrabar_bracket(
        close_on_last_bar=False, **({} if policy is None else {"entry_margin_policy": policy}))
    inputs = dict(tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
                  intent=IntrabarIntentTape.from_arrays(entry_side=sides, entry_size=sizes),
                  account=account or AccountConfig(initial_capital=1000.0), contract=contract,
                  fee_rate=0.0004, slippage_rate=0.0, contract_size=1.0, qty_step=0.0)
    inputs.update(controls)
    if session_on:
        inputs.update(session_policy=SessionExecutionPolicy(),
                      session_tape=IntrabarSessionTape.from_index(frame.index))
    engine = kernels.run_intrabar_session_kernel if session_on else kernels.run_intrabar_kernel
    dispatcher_name = "_engine_intrabar_session_bracket_v1" if session_on else "_engine_intrabar_bracket_v1"
    results = []
    witness = None
    for backend, run in (("reference", run_intrabar_reference), ("numba", engine)):
        call_inputs = {**inputs, **({"report_level": "audit"} if backend == "numba" else {})}
        packet = {"nodeid": node, "backend": backend, "interface": run.__name__,
                  "inputs": {**call_inputs, "contract": contract.to_metadata()}}
        _save(root / f"{identity}-{backend}.intent.json", packet)
        # Actual interface calls counted here; one Numba call is TWO audit passes.
        result = run(**call_inputs)
        if backend == "numba":
            dispatcher = getattr(kernels, dispatcher_name, None)
            witness = {"dispatcher": dispatcher_name, "required": require_compiled,
                       "disable_jit": bool(numba_config.DISABLE_JIT),
                       "nopython_signatures": [str(sig) for sig in getattr(dispatcher, "nopython_signatures", ())],
                       "objectmode": [bool(item.objectmode) for item in getattr(dispatcher, "overloads", {}).values()]}
        _save(root / f"{identity}-{backend}.result.json", {
            **packet, "result": result, "compilation": witness,
            "actual_interface_calls": 1, "internal_numba_audit_passes": 2 if backend == "numba" else 0})
        results.append(result)
    # Both complete, fsynced result packets precede ALL financial assertions.
    reference, numba = results
    if require_compiled:
        assert witness["disable_jit"] is False
        assert witness["nopython_signatures"]
        assert not any(witness["objectmode"])
    assert numba.metadata["two_pass_audit"] is True
    for name in PATHS:
        np.testing.assert_allclose(getattr(reference, name), getattr(numba, name), rtol=0, atol=1e-10)
    np.testing.assert_array_equal(reference.event_flags, numba.event_flags)
    assert reference.rejected_count == numba.rejected_count
    assert reference.ambiguity_count == numba.ambiguity_count
    assert reference.liquidated == numba.liquidated
    assert reference.liquidation_bar == numba.liquidation_bar
    assert len(reference.fills) == numba.fill_count == len(numba.fills) == len(numba.fills_report)
    for left, right in zip(reference.fills, numba.fills, strict=True):
        assert (left.bar_index, left.sequence, left.timestamp, left.side, left.reason) == (
            right.bar_index, right.sequence, right.timestamp, right.side, right.reason)
        np.testing.assert_allclose([left.qty, left.price, left.fee], [right.qty, right.price, right.fee], rtol=0, atol=1e-10)
    for result in results:
        assert result.metadata["execution_contract"] == contract.to_metadata()
    return results


def _assert_entry(result, *, side, qty, admitted, fee_rate=0.0004, price=100.0, multiplier=1.0):
    fee = qty * price * multiplier * fee_rate if admitted else 0.0
    pnl = side * qty * (100.0 - price) * multiplier if admitted else 0.0
    np.testing.assert_allclose(result.equity, [1000.0, 1000.0 - fee + pnl], rtol=0, atol=1e-10)
    np.testing.assert_allclose(result.fees, [0.0, fee], rtol=0, atol=1e-12)
    np.testing.assert_array_equal(result.position, [0.0, side * qty if admitted else 0.0])
    np.testing.assert_array_equal(result.event_flags, [0, int(IntrabarEventFlag.ENTRY_FILLED if admitted else IntrabarEventFlag.REJECTED)])
    assert result.rejected_count == int(not admitted)
    assert not result.liquidated
    assert len(result.fills) == int(admitted)
    if admitted:
        fill = result.fills[0]
        assert (fill.bar_index, fill.side, fill.qty, fill.reason.value) == (1, side, qty, "entry")
        assert fill.price == pytest.approx(price, abs=1e-12)
        assert fill.fee == pytest.approx(fee, abs=1e-12)


@pytest.mark.parametrize("policy", [None, LEGACY, POST_FEE])
def test_entry_margin_metadata_roundtrip(policy):
    baseline = dict(engine_id="intrabar_bracket_v1", signal_phase="bar_close", entry_fill_phase="next_open",
                    market_fill_policy="next_open", stop_gap_policy="open_worse_than_trigger",
                    take_profit_gap_policy="limit_price_conservative", same_bar_policy="conservative",
                    trailing_update_phase="next_bar", funding_phase="position_at_event",
                    liquidation_priority="liquidation_first_at_gap", close_on_last_bar=True,
                    ambiguity_policy="flag_and_conservative", strict_data=True)
    contract = ExecutionContract.intrabar_bracket(**({} if policy is None else {"entry_margin_policy": policy}))
    expected = {**baseline, **({"entry_margin_policy": "post_entry_fee_v1"} if policy is POST_FEE else {})}
    metadata = json.loads(json.dumps(contract.to_metadata(), allow_nan=False))
    assert metadata == expected
    assert contract.entry_margin_policy is (POST_FEE if policy is POST_FEE else LEGACY)
    assert ExecutionContract.from_metadata(metadata) == contract
    assert ExecutionContract.from_metadata(contract) is contract
    explicit = {**metadata, "entry_margin_policy": (policy or LEGACY).value}
    assert ExecutionContract.from_metadata(explicit).to_metadata() == expected
    assert ExecutionContract.intrabar_bracket(entry_margin_policy=(policy or LEGACY).value) == contract


def test_entry_margin_unknown_rejected():
    with pytest.raises(ValueError):
        ExecutionContract.intrabar_bracket(entry_margin_policy="unknown_entry_margin_v99")
    with pytest.raises(ValueError):
        ExecutionContract.from_metadata({**ExecutionContract.intrabar_bracket().to_metadata(),
                                         "entry_margin_policy": "unknown_entry_margin_v99"})


@pytest.mark.parametrize("engine_id", ["close_target_v2", "next_open_v1", "fill_replay_v1", "fill_replay_v2",
                                      "event_lifecycle_v2_next_bar_close", "event_lifecycle_v3_next_open",
                                      "intrabar_session_bracket_v1", "unknown_engine_v99"])
def test_entry_margin_unrelated_engine_rejected(engine_id):
    corrected = ExecutionContract.intrabar_bracket(entry_margin_policy=POST_FEE)
    with pytest.raises(ValueError):
        replace(corrected, engine_id=engine_id)
    with pytest.raises(ValueError):
        ExecutionContract.from_metadata({**corrected.to_metadata(), "engine_id": engine_id})


@pytest.mark.parametrize("side", [1, -1], ids=["long", "short"])
@pytest.mark.parametrize("session_on", [False, True], ids=["regular", "session"])
@pytest.mark.parametrize("qty,fee_rate,admitted", [(10.0, 0.0004, False), (9.0, 0.0004, True), (10.0, 0.0, True)],
                         ids=["reject-ten", "admit-nine", "fee-zero-equality"])
def test_post_fee_entry_boundary(tmp_path, request, side, session_on, qty, fee_rate, admitted):
    for result in _run_pair(tmp_path, request, sides=[side, 0], sizes=[qty, 0], session_on=session_on, fee_rate=fee_rate):
        _assert_entry(result, side=side, qty=qty, fee_rate=fee_rate, admitted=admitted)
        assert result.metadata["execution_contract"]["entry_margin_policy"] == "post_entry_fee_v1"


@pytest.mark.parametrize("side", [1, -1], ids=["long", "short"])
@pytest.mark.parametrize("session_on", [False, True], ids=["regular", "session"])
@pytest.mark.parametrize("policy", [None, LEGACY], ids=["default", "named-legacy"])
def test_default_and_named_legacy_reproduce_pre_fee_admission(tmp_path, request, side, session_on, policy):
    for result in _run_pair(tmp_path, request, sides=[side, 0], sizes=[10.0, 0], session_on=session_on, policy=policy):
        _assert_entry(result, side=side, qty=10.0, admitted=True)
        assert "entry_margin_policy" not in result.metadata["execution_contract"]
        assert "entry_margin_policy" not in result.metadata


@pytest.mark.parametrize("side", [1, -1], ids=["long", "short"])
@pytest.mark.parametrize("session_on", [False, True], ids=["regular", "session"])
@pytest.mark.parametrize("first,replacement,leverage,gap,admitted", [
    (9.0, 9.99, 1.0, 0.0, False), (19.0, 9.0, 2.0, 20.0, True), (19.0, 19.0, 2.0, 20.0, False)],
    ids=["exit-fee-boundary", "under-im-reducing-exit", "post-gap-reject"])
def test_reversal_uses_post_exit_equity_and_fees(tmp_path, request, side, session_on, first, replacement, leverage, gap, admitted):
    opening = 100.0 - side * gap
    first_fee, exit_fee = first * 100.0 * 0.0004, first * opening * 0.0004
    post_exit = 1000.0 - first_fee - first * gap - exit_fee
    entry_fee = replacement * opening * 0.0004 if admitted else 0.0
    results = _run_pair(tmp_path, request, sides=[side, -side, 0], sizes=[first, replacement, 0],
                        prices=(100.0, 100.0, opening), session_on=session_on,
                        account=AccountConfig(initial_capital=1000.0, leverage=leverage))
    for result in results:
        np.testing.assert_allclose(result.equity, [1000.0, 1000.0 - first_fee, post_exit - entry_fee], rtol=0, atol=1e-10)
        np.testing.assert_allclose(result.fees, [0.0, first_fee, exit_fee + entry_fee], rtol=0, atol=1e-12)
        np.testing.assert_array_equal(result.position, [0.0, side * first, -side * replacement if admitted else 0.0])
        assert [fill.reason.value for fill in result.fills] == ["entry", "reversal_exit"] + (["reversal_entry"] if admitted else [])
        assert (result.fills[1].bar_index, result.fills[1].side, result.fills[1].qty) == (2, -side, first)
        assert result.fills[1].price == opening
        assert result.fills[1].fee == pytest.approx(exit_fee, abs=1e-12)
        assert result.rejected_count == int(not admitted)
        assert not result.liquidated


@pytest.mark.parametrize("side", [1, -1], ids=["long", "short"])
@pytest.mark.parametrize("session_on", [False, True], ids=["regular", "session"])
@pytest.mark.parametrize("control", ["multiplier", "lot", "buffer", "leverage", "slippage"])
def test_post_fee_quantity_and_cost_controls(tmp_path, request, side, session_on, control):
    qty, multiplier, step, buffer, leverage, slip = {
        "multiplier": (5.0, 2.0, 0.0, 0.0, 1.0, 0.0),
        "lot": (10.9, 1.0, 3.0, 0.0, 1.0, 0.0),
        "buffer": (9.9, 1.0, 0.0, 0.01, 1.0, 0.0),
        "leverage": (10.0, 1.0, 0.0, 0.0, 2.0, 0.0),
        "slippage": (10.0, 1.0, 0.0, 0.0, 1.0, 0.001),
    }[control]
    admitted = control in {"lot", "leverage"} or (control == "slippage" and side == -1)
    for result in _run_pair(tmp_path, request, sides=[side, 0], sizes=[qty, 0], session_on=session_on,
                            contract_size=multiplier, qty_step=step, slippage_rate=slip,
                            account=AccountConfig(initial_capital=1000.0, leverage=leverage, margin_buffer=buffer)):
        _assert_entry(result, side=side, qty=9.0 if control == "lot" else qty, admitted=admitted,
                      price=100.0 * (1.0 + side * slip), multiplier=multiplier)
