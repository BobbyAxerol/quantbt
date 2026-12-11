"""Bounded public V4 admission controls. Authoring is not an execution receipt.

125 planned successful public calls, including eight OCO first-crossing controls. The historical admission had
25 prelaunch rejection fixtures; current source has 23 after moving Rust static
and callback admission to pure positive/missing-capability routing witnesses.
No private-owner execution, native extension, optimizer, compilation, or replay.
The parent must finish source writers and seal inputs before collecting/running.
Every attempted call is retained before assertions, including expected errors.
"""
from __future__ import annotations

import copy
import copyreg
from dataclasses import FrozenInstanceError, fields
import fcntl
import gzip
import hashlib
import importlib.abc
import io
import json
import os
from pathlib import Path
import pickle
import sys
import tempfile
import traceback
import uuid
from types import MappingProxyType

import numpy as np
import pandas as pd
import pytest


V4 = "event_lifecycle_v4_chronological"
PATHS = ("OHLC", "OLHC")
SIDES = ("long", "short")
ATTEMPT_LIMIT = 192
PACKET_LIMIT = 1024 * 1024
TOTAL_LIMIT = 64 * PACKET_LIMIT
PLANNED_PUBLIC_CALLS = 125


def _restore_proxy(items):
    return MappingProxyType(dict(items))


def _dump_packet(value):
    stream = io.BytesIO()
    writer = pickle.Pickler(stream, protocol=5)
    writer.dispatch_table = {**copyreg.dispatch_table,
                            MappingProxyType: lambda mapping: (_restore_proxy, (tuple(mapping.items()),))}
    writer.dump(value)
    return stream.getvalue()


def _json_exclusive(path, value):
    with path.open("x", encoding="ascii") as stream:
        json.dump(value, stream, sort_keys=True, ensure_ascii=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


class _NoNativeImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[-1] in {"_quantbt_native", "quantbt_native", "_native"}:
            raise AssertionError(f"public Python controls must not import {fullname}")
        return None


@pytest.fixture(scope="module")
def api():
    if os.environ.get("NUMBA_DISABLE_JIT") != "1":
        pytest.fail("parent must supply NUMBA_DISABLE_JIT=1 before quantbt imports")
    if "_quantbt_native" in sys.modules:
        pytest.fail("public Python controls require a process without a loaded native extension")
    guard = _NoNativeImports()
    sys.meta_path.insert(0, guard)
    try:
        from quantbt import ChronologicalOHLCV1, QuantBTEndpoint
        from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig
        from quantbt.core.orders import OrderActivationPolicy, OrderCommand
        from quantbt.core.schema import AccountConfig, ExecutionConfig, OrderSide, OrderType, TimeInForce
        from quantbt.endpoint import EndpointConfig

        yield locals()
    finally:
        sys.meta_path.remove(guard)


@pytest.fixture(scope="module")
def retained(request):
    value = os.environ.get("Q121_CHRONOLOGY_PUBLIC_CAPTURE_DIR")
    if not value or not Path(value).expanduser().is_absolute():
        pytest.fail("Q121_CHRONOLOGY_PUBLIC_CAPTURE_DIR must be an absolute retained path")
    root = Path(value).expanduser().resolve()
    temporary = (Path("/tmp"), Path("/var/tmp"), Path("/dev/shm"),
                 Path(tempfile.gettempdir()).resolve())
    if any(root == base or base in root.parents for base in temporary):
        pytest.fail("public captures must be outside TMP; there is no temporary fallback")
    if os.environ.get("NUMBA_DISABLE_JIT") != "1":
        pytest.fail("parent must supply NUMBA_DISABLE_JIT=1 before imports")
    root.mkdir(parents=True, exist_ok=True)
    directory = root / f"public-{os.getpid()}-{uuid.uuid4().hex}"
    directory.mkdir()
    identity = {"pid": os.getpid(), "invocation": directory.name,
                "pytest_args": list(request.config.invocation_params.args),
                "planned_successful_public_calls": PLANNED_PUBLIC_CALLS,
                "global_attempt_limit": ATTEMPT_LIMIT}
    _json_exclusive(directory / "invocation.json", identity)
    state = {"root": root, "directory": directory, "identity": identity,
             "attempts": 0, "captured": 0, "prelaunch": 0,
             "initial_failures": request.session.testsfailed}
    yield state
    _json_exclusive(directory / "census.json", {
        **identity, **{key: state[key] for key in ("attempts", "captured", "prelaunch")},
    })


@pytest.fixture
def capture(request, retained):
    def call(label, inputs, operation, *, prelaunch=False):
        state = retained
        root = state["root"]
        if request.session.testsfailed > state["initial_failures"]:
            pytest.fail("earlier failure retained; register a successor before more executions")
        # One lock covers all invocations/workers sharing this retained root.
        with (root / ".public-attempt.lock").open("a+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            previous = list(root.rglob("attempted.json"))
            if len(previous) >= ATTEMPT_LIMIT:
                pytest.fail("root-wide 192-attempt public budget exhausted")
            used = sum(path.stat().st_size for path in root.rglob("*.pkl.gz"))
            if used > TOTAL_LIMIT:
                pytest.fail("retained overflow already exceeds 64 MiB; no further execution")
            case = state["directory"] / f"{len(previous) + 1:03d}-{uuid.uuid4().hex}"
            case.mkdir()
            identity = {**state["identity"], "pytest_nodeid": request.node.nodeid,
                        "label": label, "case_id": case.name, "prelaunch": prelaunch,
                        "global_sequence": len(previous) + 1}
            input_hash = hashlib.sha256(_dump_packet(inputs)).hexdigest()
            _json_exclusive(case / "attempted.json", {
                **identity, "input_sha256": input_hash,
                "financial_assertions_started": False,
            })
            state["attempts"] += 1
            state["prelaunch"] += int(prelaunch)
        result = error = None
        error_traceback = None
        try:
            result = operation()
        except BaseException as exc:
            error = exc
            error_traceback = traceback.format_exc()
            owner = getattr(error, "quantbt_partial_owner", None)
            if owner is not None:
                error.quantbt_partial_owner = {key: value for key, value in vars(owner).items()
                                               if key != "size_helper"}
                error.quantbt_partial_owner_excluded_nonfinancial_closure = "size_helper"
        packet = {"identity": identity, "inputs": inputs, "input_sha256": input_hash,
                  "result": result, "error": error, "traceback": error_traceback,
                  "financial_assertions_started": False}
        record = {**identity, "input_sha256": input_hash,
                  "status": "error" if error is not None else "returned"}
        try:
            payload = gzip.compress(_dump_packet(packet), mtime=0)
            archive = case / "result.pkl.gz"
            with (root / ".public-attempt.lock").open("a+b") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                used = sum(path.stat().st_size for path in root.rglob("*.pkl.gz"))
                overflow = len(payload) > PACKET_LIMIT or used + len(payload) > TOTAL_LIMIT
                # Complete overflow is evidence, not something to truncate/drop.
                with archive.open("xb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
            persisted = archive.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()
            if hashlib.sha256(persisted).hexdigest() != digest:
                raise RuntimeError("public capture readback digest mismatch")
            cold = pickle.loads(gzip.decompress(persisted))
            if cold["input_sha256"] != input_hash or set(cold) != set(packet):
                raise RuntimeError("public capture packet census mismatch")
            record.update(archive=archive.name, sha256=digest, compressed_bytes=len(payload),
                          capture_status="complete", lossless_complete=True,
                          capture_exceeds_cap=overflow)
            state["captured"] += 1
        except BaseException as exc:
            record.update(capture_status="failed", capture_error=repr(exc))
            _json_exclusive(case / "complete.json", record)
            raise
        _json_exclusive(case / "complete.json", record)
        if overflow:
            pytest.fail("complete overflow retained: 1 MiB packet / 64 MiB root cap exceeded")
        return cold["result"], cold["error"]

    return call


class _ScheduledStrategy:
    def __init__(self, commands, idx):
        self.schedule = {}
        self.seen = []
        for command in commands:
            bar = int(idx.get_loc(command.timestamp))
            self.schedule.setdefault(bar - 1, []).append(command)

    def initialize(self, context):
        return []

    def on_bar_close(self, context):
        self.seen.append(context.bar_index)
        return list(self.schedule.get(context.bar_index, ()))

    def finalize(self, context):
        return []


def _frame(bars):
    idx = pd.date_range("2024-01-01", periods=len(bars), freq="4h", tz="UTC").as_unit("ns")
    frame = pd.DataFrame(bars, columns=["open", "high", "low", "close"], index=idx, dtype=float)
    frame["volume"] = 1000.0
    return frame


def _profile(api, frame, path="OHLC"):
    return api["ChronologicalOHLCV1"](
        opening_ns=tuple(int(value) - 3 * 3600 * 10**9 for value in frame.index.asi8),
        path=path, risk_source="last", funding_settlement="close")


def _order(api, frame, bar, order_id, side, *, qty=1.0, kind="MARKET", **options):
    return api["OrderCommand"](
        timestamp=frame.index[bar], symbol="A", order_id=order_id, qty=qty,
        side=api["OrderSide"].BUY if side == "long" else api["OrderSide"].SELL,
        order_type=api["OrderType"][kind], **options)


def _opposite(side):
    return "short" if side == "long" else "long"


@pytest.fixture
def public(api, capture):
    def run(frame, commands, *, path="OHLC", route="static", level="audit",
            backend="python", fee=0.0, capital=1000.0, leverage=2.0,
            maintenance=.005, funding=None, min_notional=0.0, **overrides):
        profile = _profile(api, frame, path)
        options = dict(
            account=api["AccountConfig"](initial_capital=capital, leverage=leverage,
                                          maintenance_ratio=maintenance),
            execution=api["ExecutionConfig"](slippage_bps=0.0),
            fee_rate=fee, use_funding=funding is not None, report_level=level,
            native_backend=backend, execution_contract=profile,
            reactive_kernel_mode="single_pass", audit_mode="native_trace")
        options.update(overrides)
        market = {name: {"A": frame[name]} for name in ("open", "high", "low", "close")}
        kwargs = dict(datetime_index=frame.index, closes=market["close"],
                      highs=market["high"], lows=market["low"], opens=market["open"],
                      symbols=["A"], qty_step=1.0, min_qty=1.0,
                      min_notional=min_notional,
                      funding_rate=0.0 if funding is None else {"A": pd.Series(funding, index=frame.index)})

        def operation():
            engine = api["NativeEventBackend"](api["NativeEventConfig"](**options))
            if route == "static":
                return engine.run_order_commands(commands=commands, **kwargs)
            strategy = _ScheduledStrategy(commands, frame.index)
            return engine.run_strategy(strategy=strategy, **kwargs)

        result, error = capture(f"{route}-{path}-{level}", {
            "frame": frame, "commands": tuple(commands), "config": options,
            "route": route, "market_kwargs": kwargs}, operation)
        if error is not None:
            raise error
        return result

    return run


def _fills(result):
    return [(fill.order_id, float(fill.qty), float(fill.price)) for fill in result.fills]


def _accounting_equal(left, right):
    for name in ("equity", "returns", "fees", "funding"):
        pd.testing.assert_series_equal(getattr(left, name), getattr(right, name))
    for name in ("positions", "margin"):
        pd.testing.assert_frame_equal(getattr(left, name), getattr(right, name))
    assert (left.liquidated, left.liquidation_bar) == (right.liquidated, right.liquidation_bar)


def _journal(result):
    frame = result.metadata["chronology_lifecycle_v1"]
    assert isinstance(frame, pd.DataFrame)
    assert {"phase", "segment", "segment_fraction", "event_name", "order_id"} <= set(frame)
    assert set(frame["phase"].dropna()) <= {"OPEN", "PATH", "CLOSE"}
    fractions = frame["segment_fraction"].dropna().to_numpy(dtype=float)
    assert np.isfinite(fractions).all()
    assert ((fractions >= 0) & (fractions <= 1)).all()
    return frame


def _metadata(result, frame, path):
    assert result.metadata["execution_contract_id"] == V4
    profile = result.metadata["chronological_profile_v1"]
    assert profile["path"] == path
    assert profile["risk_source"] == "last"
    assert profile["funding_settlement"] == "close"
    expected = tuple(int(value) - 3 * 3600 * 10**9 for value in frame.index.asi8)
    assert tuple(profile["opening_ns"]) == expected
    fingerprints = [value for key, value in profile.items() if "fingerprint" in key]
    assert fingerprints, "V4 must disclose its versioned source-bundle fingerprint"
    assert all(isinstance(value, str) and len(value) == 64 and
               all(char in "0123456789abcdef" for char in value) for value in fingerprints)
    assert result.metadata["native_event_backend_resolved"] == "python"


def _matched(public, frame, commands, **kwargs):
    # Both original returned objects are cold-readable before comparing money.
    static = public(frame, commands, route="static", **kwargs)
    reactive = public(frame, commands, route="reactive", **kwargs)
    _accounting_equal(static, reactive)
    assert _fills(static) == _fills(reactive)
    pd.testing.assert_frame_equal(_journal(static).reset_index(drop=True),
                                  _journal(reactive).reset_index(drop=True))
    assert reactive.metadata["reactive_kernel_mode"] == "single_pass"
    assert reactive.metadata["reactive_static_replay_count"] == 0
    return static, reactive


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("geometry", ("no_gap", "solvent_gap", "under_mm", "insolvent", "calm"))
def test_opening_geometries_static_and_reactive(public, api, path, side, geometry):
    opening = {"long": dict(no_gap=100, solvent_gap=80, under_mm=47.6, insolvent=40, calm=100),
               "short": dict(no_gap=100, solvent_gap=120, under_mm=151.9, insolvent=160, calm=100)}[side][geometry]
    high = 160 if side == "short" and geometry != "calm" else 100
    low = 40 if side == "long" and geometry != "calm" else 100
    frame = _frame([(100, 100, 100, 100), (100, 100, 100, 100), (opening, high, low, 100)])
    commands = [_order(api, frame, 1, "entry", side, qty=19),
                _order(api, frame, 2, "exit", _opposite(side), qty=19, reduce_only=True)]
    results = _matched(public, frame, commands, path=path, fee=.0004)
    for result in results:
        _metadata(result, frame, path)
        assert result.equity.iloc[:2].tolist() == pytest.approx([1000, 999.24])
        assert result.positions.iloc[-1].to_numpy() == pytest.approx([0])
        if geometry in {"under_mm", "insolvent"}:
            assert result.liquidated and result.liquidation_bar == 2
            assert result.equity.iloc[-1] == 0
            assert result.fees.sum() == pytest.approx(.76)
            assert _fills(result) == [("entry", 19, 100)]
            terminal = result.metadata["chronological_command_outcomes_v1"].query("order_id == 'exit'")
            assert terminal["lifecycle_order_status"].tolist() == ["NOT_PROCESSED_ACCOUNT_LIQUIDATED"]
            liquidations = _journal(result).query("event_name == 'account_liquidate'")
            assert len(liquidations) == 1 and liquidations.iloc[0]["phase"] == "OPEN"
        else:
            expected = {"long": 618.632, "short": 618.328}[side] if geometry == "solvent_gap" else 998.48
            fees = {"long": 1.368, "short": 1.672}[side] if geometry == "solvent_gap" else 1.52
            assert not result.liquidated
            assert result.equity.iloc[-1] == pytest.approx(expected, abs=1e-9)
            assert result.fees.sum() == pytest.approx(fees)
            assert _fills(result) == [("entry", 19, 100), ("exit", 19, opening)]
            assert result.fills[-1].metadata["phase"] == "OPEN"
        first = result.fills[0]
        assert first.metadata["path"] == path and first.metadata["phase"] == "OPEN"
        assert first.metadata["timestamp_semantics"] == "bar_close_label_with_modeled_phase"
        assert first.timestamp == frame.index[1]
        assert first.metadata["opening_timestamp_ns"] == int(frame.index.asi8[1]) - 3 * 3600 * 10**9
        assert first.metadata["close_timestamp_ns"] == int(frame.index.asi8[1])


@pytest.mark.parametrize("path,winner,price", [("OHLC", "tp", 105), ("OLHC", "sl", 95)])
@pytest.mark.parametrize("stop_first", [True, False])
def test_oco_winner_uses_first_crossing(public, api, path, winner, price, stop_first):
    frame = _frame([(100, 100, 100, 100), (100, 100, 100, 100),
                    (100, 110, 90, 100)])
    exits = [
        _order(api, frame, 1, "sl", "short", kind="STOP_MARKET", trigger_price=95,
               parent_order_id="entry", activation_policy=api["OrderActivationPolicy"].ON_PARENT_FULL_FILL,
               reduce_only=True, oco_group_id="protection"),
        _order(api, frame, 1, "tp", "short", kind="LIMIT", price=105,
               parent_order_id="entry", activation_policy=api["OrderActivationPolicy"].ON_PARENT_FULL_FILL,
               reduce_only=True, oco_group_id="protection"),
    ]
    if not stop_first:
        exits.reverse()
    commands = [_order(api, frame, 1, "entry", "long"), *exits]
    for result in _matched(public, frame, commands, path=path, fee=.0004):
        assert _fills(result) == [("entry", 1, 100), (winner, 1, price)]
        assert result.positions.iloc[-1].to_numpy() == pytest.approx([0])
        expected_fees = .0004 * (100 + price)
        assert result.fees.sum() == pytest.approx(expected_fees)
        assert result.equity.iloc[-1] == pytest.approx(1000 + price - 100 - expected_fees)
        assert result.fills[-1].metadata["phase"] == "PATH"
        loser = "sl" if winner == "tp" else "tp"
        canceled = _journal(result).query("event_name == 'cancel' and order_id == @loser")
        assert canceled["phase"].tolist() == ["PATH"]


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("side", SIDES)
def test_child_activation_uses_only_remaining_path(public, api, path, side):
    frame = _frame([(100, 100, 100, 100), (100, 120, 80, 100)])
    parent, child = (90, 110) if side == "long" else (110, 90)
    commands = [_order(api, frame, 1, "parent", side, kind="LIMIT", price=parent),
                _order(api, frame, 1, "child", _opposite(side), kind="LIMIT", price=child,
                       reduce_only=True, parent_order_id="parent",
                       activation_policy=api["OrderActivationPolicy"].ON_PARENT_FULL_FILL)]
    results = _matched(public, frame, commands, path=path)
    eligible = (side, path) in {("long", "OLHC"), ("short", "OHLC")}
    expected = [("parent", 1, parent)] + ([("child", 1, child)] if eligible else [])
    for result in results:
        assert _fills(result) == expected
        assert result.equity.iloc[-1] == pytest.approx(1020 if eligible else 1010)
        fill = result.fills[0]
        assert fill.metadata["phase"] == "PATH"
        assert fill.metadata["segment"] == (0 if eligible else 1)
        assert fill.metadata["segment_fraction"] == pytest.approx(.5 if eligible else .75)
        activated = _journal(result).query("event_name == 'activate' and order_id == 'child'")
        assert len(activated) == 1
        assert activated.iloc[0]["segment"] == fill.metadata["segment"]
        assert activated.iloc[0]["segment_fraction"] == fill.metadata["segment_fraction"]


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("returning", (False, True))
def test_stop_limit_trigger_journal_without_premature_fill(public, api, side, returning):
    path = "OLHC" if side == "long" else "OHLC"
    trigger, limit = (110, 90) if side == "long" else (90, 110)
    bars = [(100, 100, 100, 100), (100, 120, 80, 115 if side == "long" else 85)]
    if returning:
        bars.append((115, 116, 85, 100) if side == "long" else (85, 115, 84, 100))
    frame = _frame(bars)
    commands = [_order(api, frame, 1, "stop-limit", side, kind="STOP_LIMIT",
                       trigger_price=trigger, price=limit)]
    for result in _matched(public, frame, commands, path=path):
        journal = _journal(result)
        events = journal.query("event_name == 'trigger' and order_id == 'stop-limit'")
        assert len(events) == 1 and events.iloc[0]["phase"] == "PATH"
        assert _fills(result) == ([("stop-limit", 1, limit)] if returning else [])
        assert result.equity.iloc[-1] == pytest.approx(1010 if returning else 1000)
        if returning:
            assert result.fills[0].timestamp == frame.index[2]
            assert journal.index.get_loc(events.index[0]) < journal.index.get_loc(
                journal.query("event_name == 'fill'").index[0])


@pytest.mark.parametrize("boundary", ("open_exit", "close_exit", "close_expiry"))
def test_funding_and_expiry_before_close_fill(public, api, boundary):
    frame = _frame([(100, 100, 100, 100), (100, 100, 100, 100), (100, 110, 80, 105)])
    options = {} if boundary == "open_exit" else dict(kind="STOP_LIMIT", trigger_price=90, price=105)
    if boundary == "close_expiry":
        options.update(tif=api["TimeInForce"].GTD, expires_at=frame.index[2])
    commands = [_order(api, frame, 1, "entry", "long"),
                _order(api, frame, 2, "exit", "short", reduce_only=True, **options)]
    for result in _matched(public, frame, commands, funding=[0, 0, .01]):
        assert not result.liquidated
        assert result.funding.sum() == pytest.approx(0 if boundary == "open_exit" else 1.05)
        assert result.equity.iloc[-1] == pytest.approx(1000 if boundary == "open_exit" else 1003.95)
        expected = [("entry", 1, 100)]
        if boundary != "close_expiry":
            expected.append(("exit", 1, 100 if boundary == "open_exit" else 105))
        assert _fills(result) == expected
        if boundary == "close_expiry":
            expired = _journal(result).query("event_name == 'expire' and order_id == 'exit'")
            assert len(expired) == 1 and expired.iloc[0]["phase"] == "CLOSE"
        else:
            assert result.fills[-1].metadata["phase"] == ("OPEN" if boundary == "open_exit" else "CLOSE")


@pytest.mark.parametrize("side", SIDES)
def test_future_close_cannot_change_opening_admission_or_minimum(public, api, side):
    results = []
    for close in (40, 160):
        frame = _frame([(100, 100, 100, 100), (100, 160, 40, close)])
        commands = [_order(api, frame, 1, "entry", side, qty=19),
                    _order(api, frame, 1, "exit", _opposite(side), qty=19, reduce_only=True,
                           parent_order_id="entry",
                           activation_policy=api["OrderActivationPolicy"].ON_PARENT_FIRST_FILL)]
        # Actual opening notional 1900 passes 1800 even when future close is 40.
        results.extend([public(frame, commands, route=route, fee=.0004, min_notional=1800)
                        for route in ("static", "reactive")])
    for result in results:
        assert not result.liquidated
        assert _fills(result) == [("entry", 19, 100), ("exit", 19, 100)]
        assert result.equity.iloc[-1] == pytest.approx(998.48)
        assert [fill.metadata["phase"] for fill in result.fills] == ["OPEN", "OPEN"]
        _accounting_equal(result, results[0])


@pytest.mark.parametrize("phase", ("OPEN", "PATH"))
@pytest.mark.parametrize("side", SIDES)
def test_minimum_notional_rejects_at_actual_eligible_price(public, api, phase, side):
    # The close is 120: legacy close-based preflight would admit qty=1 at 110.
    frame = _frame([(100, 100, 100, 100), (100, 130, 80, 120)])
    options = {} if phase == "OPEN" else dict(kind="LIMIT", price=90 if side == "long" else 105)
    commands = [_order(api, frame, 1, "too-small", side, **options)]
    for result in _matched(public, frame, commands, min_notional=110):
        assert not result.fills and not result.liquidated
        assert result.equity.iloc[-1] == 1000
        assert result.fees.sum() == 0
        rejected = _journal(result).query("event_name == 'reject' and order_id == 'too-small'")
        assert len(rejected) == 1 and rejected.iloc[0]["phase"] == phase
        # The actual lifecycle event must carry a rejection reason, not clipping.
        report = result.metadata["order_events"]
        assert "reject_code" in report or "reject_code" in rejected


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize(("capital", "admitted"), ((99, False), (100, False), (101, True)))
def test_same_point_admission_checks_post_fee_maintenance(public, api, side, capital, admitted):
    frame = _frame([(100, 100, 100, 100)] * 2)
    commands = [_order(api, frame, 1, "entry", side),
                _order(api, frame, 1, "add", side),
                _order(api, frame, 1, "exit", _opposite(side), reduce_only=True)]
    # One lot costs 50 in fees and requires 50 maintenance. The second
    # increasing order would breach maintenance on the post-fill ledger.
    expected_fills = [("entry", 1, 100), ("exit", 1, 100)] if admitted else []
    expected_fees = 100 if admitted else 0
    for result in _matched(public, frame, commands, capital=capital, leverage=10, fee=.5, maintenance=.5):
        assert _fills(result) == expected_fills
        assert result.fees.sum() == expected_fees
        assert result.diagnostics["turnover"].sum() == (200 if admitted else 0)
        assert not result.liquidated and result.equity.iloc[-1] == capital - expected_fees
        assert result.positions.iloc[-1].to_numpy() == pytest.approx([0])


def test_reduce_only_residual_is_exempt_from_fill_minimum(public, api):
    frame = _frame([(100, 100, 100, 100)] * 3)
    commands = [_order(api, frame, 1, "entry", "long", qty=2),
                _order(api, frame, 2, "residual", "short", reduce_only=True)]
    for result in _matched(public, frame, commands, min_notional=150):
        assert _fills(result) == [("entry", 2, 100), ("residual", 1, 100)]
        assert result.equity.iloc[-1] == 1000
        assert result.positions.iloc[-1].to_numpy() == pytest.approx([1])


def test_close_funding_liquidates_before_due_exit(public, api):
    frame = _frame([(100, 100, 100, 100), (100, 100, 100, 100), (100, 110, 80, 105)])
    commands = [_order(api, frame, 1, "entry", "long", qty=19),
                _order(api, frame, 2, "exit", "short", qty=19, reduce_only=True,
                       kind="STOP_LIMIT", trigger_price=90, price=105)]
    for result in _matched(public, frame, commands, fee=.0004, funding=[0, 0, .6]):
        assert result.funding.sum() == pytest.approx(1197)
        assert result.fees.sum() == pytest.approx(.76)
        assert result.liquidated and result.equity.iloc[-1] == 0
        assert _fills(result) == [("entry", 19, 100)]
        disposition = _journal(result).query("order_id == 'exit'")
        assert disposition.iloc[-1]["phase"] == "CLOSE"


@pytest.mark.parametrize("priority", ("before", "tie"))
def test_true_risk_crossing_tie_precedes_stop(public, api, priority):
    frame = _frame([(100, 100, 100, 100), (100, 100, 100, 100), (100, 100, 60, 100)])
    trigger = 81 if priority == "before" else 80
    commands = [_order(api, frame, 1, "entry", "long"),
                _order(api, frame, 2, "stop", "short", kind="STOP_MARKET",
                       trigger_price=trigger, reduce_only=True)]
    for result in _matched(public, frame, commands, path="OLHC", capital=60,
                           leverage=10, maintenance=.5):
        if priority == "before":
            assert not result.liquidated
            assert result.equity.iloc[-1] == 41
            assert _fills(result) == [("entry", 1, 100), ("stop", 1, 81)]
        else:
            assert result.liquidated and result.equity.iloc[-1] == 0
            assert _fills(result) == [("entry", 1, 100)]
            terminal = _journal(result).query("order_id == 'stop'").iloc[-1]
            assert terminal["phase"] == "PATH"
            assert terminal["segment_fraction"] == pytest.approx(.5)


def test_report_levels_preserve_accounting_and_auto_python_route(public, api):
    frame = _frame([(100, 100, 100, 100), (100, 110, 90, 105), (105, 110, 100, 105)])
    commands = [_order(api, frame, 1, "entry", "long"),
                _order(api, frame, 2, "exit", "short", reduce_only=True)]
    results = [public(frame, commands, level=level, backend="auto", fee=.0004)
               for level in ("score", "minimal", "standard", "audit")]
    for result in results:
        _accounting_equal(result, results[-1])
        _metadata(result, frame, "OHLC")
        assert result.metadata["native_event_backend_requested"] == "auto"
        assert result.equity.iloc[-1] == pytest.approx(1004.918)
    assert len(_journal(results[-1])) > 0


@pytest.mark.parametrize("route", ("static", "reactive"))
@pytest.mark.parametrize("path", PATHS)
def test_endpoint_config_facade_reaches_same_profile(api, capture, route, path):
    frame = _frame([(100, 100, 100, 100)] * 3)
    profile = _profile(api, frame, path)
    commands = [_order(api, frame, 1, "entry", "long", qty=19),
                _order(api, frame, 2, "exit", "short", qty=19, reduce_only=True)]
    options = dict(mode="orders" if route == "static" else "native_event_strategy",
                   backend="native_event", event_engine_version="v2", native_backend="python",
                   account=api["AccountConfig"](initial_capital=1000, leverage=2),
                   execution=api["ExecutionConfig"](slippage_bps=0), slippage=0.0,
                   fee_rate=.0004, use_funding=False, report_level="audit",
                   qty_step=1.0, min_qty=1.0, execution_contract=profile,
                   reactive_kernel_mode="single_pass", audit_mode="native_trace")

    def operation():
        endpoint = api["QuantBTEndpoint"](api["EndpointConfig"](**options))
        payload = {"order_commands": commands} if route == "static" else {
            "strategy": _ScheduledStrategy(commands, frame.index)}
        return endpoint.simulate(data=frame, symbols=["A"], **payload)

    result, error = capture(f"facade-{route}-{path}", {"frame": frame, "commands": commands,
                                                       "config": options}, operation)
    if error is not None:
        raise error
    assert not result.liquidated
    assert result.equity.iloc[-1] == pytest.approx(998.48)
    assert result.fees.sum() == pytest.approx(1.52)
    assert _fills(result) == [("entry", 19, 100), ("exit", 19, 100)]
    _metadata(result, frame, path)
    _journal(result)


def test_profile_shared_frozen_and_pickle_safe_without_account(api):
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    from quantbt.backends.native_event_chronological import ChronologicalOHLCV1 as OwnerAlias

    assert api["ChronologicalOHLCV1"] is ChronologicalOHLCV1 is OwnerAlias
    profile = ChronologicalOHLCV1(opening_ns=(1, 3), path="OHLC")
    for restored in (copy.copy(profile), copy.deepcopy(profile), pickle.loads(pickle.dumps(profile, protocol=5))):
        assert type(restored) is ChronologicalOHLCV1 and restored == profile
        assert restored.opening_ns == (1, 3)
    with pytest.raises((FrozenInstanceError, AttributeError)):
        profile.path = "OLHC"
    with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
        profile.opening_ns += (5,)
    assert "execution_contract" in {field.name for field in fields(api["EndpointConfig"])}
    assert api["NativeEventConfig"](account=api["AccountConfig"](initial_capital=1000),
                                    execution_contract=profile).execution_contract is not None


def test_factory_profile_mapping_keeps_legacy_and_declares_v4(api):
    from quantbt.endpoint import _resolve_event_driven_kwargs
    legacy = _resolve_event_driven_kwargs(input_mode="strategy", profile="audit", backend="python", kwargs={})
    assert legacy["reactive_kernel_mode"] == "replay_certified"
    profile = api["ChronologicalOHLCV1"](path="OLHC", opening_ns=(1, 3))
    current = _resolve_event_driven_kwargs(input_mode="strategy", profile="audit", backend="python",
                                         kwargs={"execution_contract": profile})
    assert current["reactive_kernel_mode"] == "single_pass" and current["audit_mode"] == "native_trace"
    assert current["metadata"]["event_driven_facade"]["replay_certified"] is False


@pytest.mark.parametrize("input_mode", ["orders", "strategy"])
@pytest.mark.parametrize("profile_name", ["research", "optimize", "audit"])
def test_preferred_factory_chronological_profiles(api, capture, input_mode, profile_name):
    frame = _frame([(100, 100, 100, 100)] * 3)
    profile = _profile(api, frame, "OLHC")
    commands = [_order(api, frame, 1, "entry", "long", qty=19),
                _order(api, frame, 2, "exit", "short", qty=19, reduce_only=True)]
    options = dict(input_mode=input_mode, profile=profile_name, backend="python", execution_contract=profile,
        initial_capital=1000, leverage=2, fee_rate=.0004, slippage_bps=0, use_funding=False)
    def operation():
        endpoint = api["QuantBTEndpoint"].event_driven(**options)
        payload = {"order_commands": commands} if input_mode=="orders" else {"strategy": _ScheduledStrategy(commands,frame.index)}
        return endpoint.simulate(data=frame,symbols=["A"],**payload)
    result,error = capture("preferred-factory-"+input_mode+"-"+profile_name,
        dict(frame=frame,commands=commands,config=options),operation)
    if error is not None:
        raise error
    assert not result.liquidated and result.equity.iloc[-1] == pytest.approx(998.48)
    assert result.fees.sum() == pytest.approx(1.52) and result.positions.iloc[-1].tolist() == [0]
    assert result.metadata["execution_policy_fingerprint"] == profile.fingerprint
    assert result.metadata["event_driven_facade"]["replay_certified"] is False
    assert result.metadata["native_event_backend_resolved"] == "python"
    if profile_name=="audit":
        assert _fills(result)==[("entry",19,100),("exit",19,100)]
        assert result.metadata["accounting_invariants_v1"]["passed"]
        _journal(result)


@pytest.mark.parametrize("options,error", [
    ({"opening_ns": ()}, ValueError), ({"opening_ns": [1, 3]}, ValueError),
    ({"opening_ns": (True,)}, TypeError), ({"opening_ns": (1.5,)}, TypeError),
    ({"path": "unknown"}, ValueError), ({"risk_source": "mark"}, ValueError),
    ({"funding_settlement": "open"}, ValueError),
])
def test_profile_preconditions_are_pure(api, options, error):
    with pytest.raises(error):
        api["ChronologicalOHLCV1"](**{"opening_ns": (1, 3), "path": "OHLC", **options})


def test_profile_requires_explicit_clocks_and_path(api):
    with pytest.raises(TypeError):
        api["ChronologicalOHLCV1"](path="OHLC")
    with pytest.raises(TypeError):
        api["ChronologicalOHLCV1"](opening_ns=(1, 3))


def test_rounded_callback_outcomes_keep_source_identity(public, api):
    frame = _frame([(100, 100, 100, 100)] * 3)
    commands = [_order(api, frame, 1, "entry", "long", qty=1.9),
                _order(api, frame, 2, "exit", "short", qty=1.9, reduce_only=True)]
    left, right = _matched(public, frame, commands)
    for result in (left, right):
        rows = result.metadata["chronological_command_outcomes_v1"]
        assert rows["lifecycle_order_status"].tolist() == ["FILLED", "FILLED"]
        assert rows["fill_qty"].tolist() == [1, 1]
        assert result.positions.iloc[-1].tolist() == [0]


def test_dropped_callback_quantity_has_explicit_disposition(public, api):
    frame = _frame([(100, 100, 100, 100)] * 2)
    result = public(frame, [_order(api, frame, 1, "too-small", "long", qty=.4)], route="reactive")
    assert result.equity.iloc[-1] == 1000 and not result.fills
    assert result.metadata["chronological_command_outcomes_v1"]["lifecycle_order_status"].tolist() == ["DROPPED_QUANTITY_PREFLIGHT"]


def test_repeated_anonymous_source_object_retains_occurrence_dispositions(public, api):
    frame = _frame([(100, 100, 100, 100)] * 2)
    command = _order(api, frame, 1, None, "long")
    result = public(frame, [command, command], capital=100, leverage=1)
    rows = result.metadata["chronological_command_outcomes_v1"]
    assert rows["lifecycle_order_status"].tolist() == ["FILLED", "REJECTED"]
    assert rows["fill_qty"].tolist() == [1, 0]
    assert result.equity.iloc[-1] == 100 and result.positions.iloc[-1].tolist() == [1]


def test_liquidation_has_account_provenance_without_pending_orders(public, api):
    frame = _frame([(100, 100, 100, 100), (100, 100, 100, 100), (100, 100, 40, 100)])
    result = public(frame, [_order(api, frame, 1, "entry", "long", qty=19)], fee=.0004)
    assert result.liquidated
    events = _journal(result).query("event_name == 'account_liquidate'")
    assert len(events) == 1 and events.iloc[0]["phase"] == "PATH"
    assert events.iloc[0]["pre_liquidation_equity"] == pytest.approx(events.iloc[0]["maintenance_margin"])
    assert result.metadata["chronological_liquidation_v1"]["phase"] == "PATH"


def test_prepared_clock_requires_all_interior_timestamps(api):
    from quantbt.core.preprocessor import build_market_arrays
    frame = _frame([(100, 100, 100, 100)] * 3)
    mapping = {"A": frame["close"]}
    market = build_market_arrays(["A"], frame.index, mapping, mapping, mapping, mapping)
    changed = pd.DatetimeIndex([frame.index[0], frame.index[1] + pd.Timedelta(minutes=1), frame.index[2]])
    with pytest.raises(ValueError, match="full exact reporting calendar"):
        _profile(api, frame).validate_market(changed, market, frame[["open"]].to_numpy())


def test_prepared_callbacks_require_exact_opens(api, capture, forbid_owner):
    from quantbt.core.preprocessor import build_market_arrays
    frame = _frame([(100, 100, 100, 100)] * 3)
    maps = {"A": frame["close"]}
    market = build_market_arrays(["A"], frame.index, maps, maps, maps, maps)
    profile = _profile(api, frame)
    command = _order(api, frame, 1, "entry", "long")
    def operation():
        engine = api["NativeEventBackend"](api["NativeEventConfig"](
            account=api["AccountConfig"](initial_capital=1000), execution_contract=profile,
            native_backend="python", reactive_kernel_mode="single_pass", audit_mode="native_trace"))
        return engine.run_strategy(datetime_index=frame.index, closes=maps, market_arrays=market,
            opens={}, symbols=["A"], strategy=_ScheduledStrategy([command], frame.index))
    result, error = capture("prelaunch-prepared-missing-open", {"profile": profile, "market": market},
                            operation, prelaunch=True)
    assert result is None and isinstance(error, ValueError)


@pytest.fixture
def forbid_owner(api, monkeypatch):
    import quantbt.backends.native_event as module

    def forbidden(*args, **kwargs):
        raise AssertionError("prelaunch rejection instantiated the actual account owner")

    monkeypatch.setattr(module._NativeEventReactiveSession, "__init__", forbidden)
    return forbidden


@pytest.mark.parametrize("defect", (
    "missing_open", "missing_high", "missing_low", "missing_close_row", "nan_open",
    "infinite_high", "zero_low", "bad_envelope", "misaligned_open", "clock_length",
    "clock_overlap", "naive_clock", "off_boundary_expiry", "bare_v4",
))
def test_invalid_sources_reject_before_owner(api, capture, forbid_owner, defect):
    frame = _frame([(100, 100, 100, 100)] * 3)
    profile = _profile(api, frame)
    maps = {name: {"A": frame[name].copy()} for name in ("open", "high", "low", "close")}
    idx = frame.index
    options = {}
    if defect.startswith("missing_") and defect != "missing_close_row":
        maps[defect.removeprefix("missing_")] = None
    elif defect == "missing_close_row":
        maps["close"]["A"] = maps["close"]["A"].iloc[[0, 2]]
    elif defect in {"nan_open", "infinite_high", "zero_low", "bad_envelope"}:
        column, value = {"nan_open": ("open", np.nan), "infinite_high": ("high", np.inf),
                         "zero_low": ("low", 0.0), "bad_envelope": ("high", 99.0)}[defect]
        maps[column]["A"].iloc[1] = value
    elif defect == "misaligned_open":
        maps["open"]["A"].index = idx + pd.Timedelta(minutes=1)
    elif defect == "clock_length":
        profile = api["ChronologicalOHLCV1"](opening_ns=profile.opening_ns[:-1], path="OHLC")
    elif defect == "clock_overlap":
        profile = api["ChronologicalOHLCV1"](
            opening_ns=(profile.opening_ns[0], int(idx.asi8[0]) - 1, profile.opening_ns[2]), path="OHLC")
    elif defect == "naive_clock":
        idx = idx.tz_localize(None)
        for mapping in maps.values():
            mapping["A"].index = idx
    elif defect == "off_boundary_expiry":
        options.update(tif=api["TimeInForce"].GTD, expires_at=frame.index[2] - pd.Timedelta(minutes=1))
    elif defect == "bare_v4":
        profile = V4
    command = _order(api, frame, 1, "invalid-source", "long", **options)

    def operation():
        config = api["NativeEventConfig"](
            account=api["AccountConfig"](initial_capital=1000), native_backend="python",
            execution_contract=profile, audit_mode="native_trace", reactive_kernel_mode="single_pass")
        return api["NativeEventBackend"](config).run_order_commands(
            datetime_index=idx, commands=[command], closes=maps["close"],
            highs=maps["high"], lows=maps["low"], opens=maps["open"], symbols=["A"])

    result, error = capture(f"prelaunch-{defect}", {"idx": idx, "maps": maps,
                                                  "profile": profile, "command": command},
                            operation, prelaunch=True)
    assert result is None and isinstance(error, (ValueError, TypeError, NotImplementedError))


@pytest.mark.parametrize("unsupported", (
    "numeric_every_bar_v1", "numeric_sparse_wake_v1",
    "numeric_block_intent_v1",
    "replay_certified", "audit_replay", "precompiled", "prepared_without_openings",
    "mismatched_override",
))
def test_unsupported_consumers_reject_before_owner(api, capture, forbid_owner, unsupported):
    frame = _frame([(100, 100, 100, 100)] * 3)
    profile = _profile(api, frame)
    command = _order(api, frame, 1, "unsupported", "long")
    options = dict(account=api["AccountConfig"](initial_capital=1000),
                   execution_contract=profile, native_backend="python",
                   reactive_kernel_mode="single_pass", audit_mode="native_trace")
    reactive = unsupported in {"numeric_every_bar_v1", "numeric_sparse_wake_v1",
                              "numeric_block_intent_v1", "replay_certified", "audit_replay"}
    if unsupported.startswith("numeric_"):
        options["reactive_runtime"] = unsupported
    elif unsupported == "replay_certified":
        options["reactive_kernel_mode"] = "replay_certified"
    elif unsupported == "audit_replay":
        options["audit_mode"] = "verify_against_oracle"
    maps = {name: {"A": frame[name]} for name in ("open", "high", "low", "close")}

    def operation():
        kwargs = dict(datetime_index=frame.index, closes=maps["close"], highs=maps["high"],
                      lows=maps["low"], opens=maps["open"], symbols=["A"])
        if unsupported in {"precompiled", "prepared_without_openings"}:
            from quantbt.core.preprocessor import build_market_arrays

            market = build_market_arrays(["A"], frame.index, maps["close"], maps["high"], maps["low"],
                                         {"A": pd.Series(0.0, index=frame.index)})
            kwargs["market_arrays"] = market
            if unsupported == "prepared_without_openings":
                kwargs.pop("opens")
            else:
                from quantbt.core.order_compiler import compile_order_commands

                # Valid V4 compiled tapes can execute. A tape from a shorter
                # market must still fail before it creates an account.
                kwargs["compiled_commands"] = compile_order_commands(
                    frame.index[:-1], [command], {"A": 0})
        if unsupported == "mismatched_override":
            kwargs["execution_contract"] = "event_lifecycle_v2_next_bar_close"
        engine = api["NativeEventBackend"](api["NativeEventConfig"](**options))
        if unsupported == "precompiled":
            return engine.run_compiled_tape_score(datetime_index=frame.index,
                compiled_commands=kwargs["compiled_commands"], market_arrays=kwargs["market_arrays"],
                opens=maps["open"])
        if reactive:
            return engine.run_strategy(strategy=_ScheduledStrategy([command], frame.index), **kwargs)
        return engine.run_order_commands(commands=[command], **kwargs)

    result, error = capture(f"prelaunch-{unsupported}", {"frame": frame, "command": command,
                                                        "options": options}, operation, prelaunch=True)
    assert result is None and isinstance(error, (ValueError, TypeError, NotImplementedError, RuntimeError))
    assert not isinstance(error, AssertionError), "native import/account guard was reached before admission"
    if unsupported == "precompiled":
        assert str(error) == "compiled commands do not match prepared market arrays"
    elif unsupported == "mismatched_override":
        assert str(error) == "chronological profile cannot execute with a legacy clock override"
