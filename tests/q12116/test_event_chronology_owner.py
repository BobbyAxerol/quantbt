"""Internal existing-owner controls, not public/native qualification.

Bounded roster: 65 owner instances (20 opening, 4 child suffix, 4 stop-limit,
8 conditional TIF, 6 risk crossing, 6 funding/expiry, 1 funding liquidation,
4 future-close, 2 joint-symbol, 6 same-point admission, 2 legacy, 2 admission edges).
Pure controls create no accounts. Never replay an account to repair evidence.
"""
from __future__ import annotations

from dataclasses import FrozenInstanceError
import gzip
import hashlib
import json
import os
from pathlib import Path
import pickle
import sys
import tempfile
import uuid

import numpy as np
import pandas as pd
import pytest


ACCOUNT_LIMIT = 96
PLANNED_ACCOUNTS = 65
ACCOUNT_BYTES = 1024 * 1024
TOTAL_BYTES = 32 * ACCOUNT_BYTES
PATHS = ("OHLC", "OLHC")
SIDES = ("long", "short")


def _json_exclusive(path, value):
    with path.open("x", encoding="ascii") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


@pytest.fixture(scope="module")
def capture_invocation(request):
    value = os.environ.get("Q121_CHRONOLOGY_CAPTURE_DIR")
    if not value:
        pytest.fail("Q121_CHRONOLOGY_CAPTURE_DIR is required; no temporary capture fallback")
    root = Path(value).expanduser()
    if not root.is_absolute():
        pytest.fail("Q121_CHRONOLOGY_CAPTURE_DIR must be absolute")
    root = root.resolve()
    temporary_roots = (Path("/tmp"), Path("/var/tmp"), Path("/dev/shm"),
                       Path(tempfile.gettempdir()).resolve())
    if any(root == base or base in root.parents for base in temporary_roots):
        pytest.fail("chronology captures must be retained outside temporary storage")
    if os.environ.get("NUMBA_DISABLE_JIT") != "1":
        pytest.fail("owner controls require parent-supplied NUMBA_DISABLE_JIT=1")
    root.mkdir(parents=True, exist_ok=True)
    invocation = f"owner-{os.getpid()}-{uuid.uuid4().hex}"
    directory = root / invocation
    directory.mkdir()
    identity = {
        "invocation_id": invocation,
        "pid": os.getpid(),
        "pytest_args": list(request.config.invocation_params.args),
        "pytest_directory": str(request.config.invocation_params.dir),
        "python_argv": list(sys.argv),
        "worker": os.environ.get("PYTEST_XDIST_WORKER", "master"),
        "planned_account_count": PLANNED_ACCOUNTS,
    }
    _json_exclusive(directory / "invocation.json", identity)
    state = {"root": root, "directory": directory, "identity": identity,
             "attempted": 0, "completed": 0, "captured": 0}
    yield state
    _json_exclusive(directory / "census.json", {
        **identity, "attempted": state["attempted"],
        "completed": state["completed"], "captured": state["captured"],
    })


@pytest.fixture(scope="module")
def api(capture_invocation):
    # Parent installs the native import guard; none of these call an extension.
    from quantbt.backends.native_event import _NativeEventReactiveSession
    from quantbt.backends.native_event_chronological import ChronologicalOHLCV1, point_fill
    from quantbt.core.constraints import build_quantity_constraints
    from quantbt.core.event import LIQ_AFTER_FUNDING, LIQ_INTRABAR
    from quantbt.core.event import ORDER_STATUS_PENDING, ORDER_STATUS_REJECTED
    from quantbt.core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
    from quantbt.core.orders import OrderActivationPolicy, OrderCommand
    from quantbt.core.preprocessor import build_market_arrays
    from quantbt.core.schema import OrderSide, OrderType, TimeInForce

    return locals()


@pytest.fixture
def run_owner(request, api, capture_invocation):
    def run(bars, commands, *, path="OHLC", symbols=("A",), capital=1000.0,
            leverage=2.0, fee=0.0, maintenance=.005, slippage=0.0,
            funding=None, legacy=False, qty_step=1.0,
            start="2024-01-01 00:00:00", label="owner"):
        tape = np.asarray(bars, dtype=float)
        if tape.ndim == 2:
            tape = tape[:, np.newaxis, :]
        idx = pd.date_range(start, periods=len(tape), freq="4h", tz="UTC").as_unit("ns")
        opening_ns = tuple(int(t) - 3 * 3600 * 10**9 for t in idx.asi8)
        symbols = list(symbols)
        rates = np.zeros(tape.shape[:2]) if funding is None else np.asarray(funding, dtype=float)
        if rates.ndim == 1:
            rates = rates[:, np.newaxis]

        def columns(values):
            return {symbol: pd.Series(values[:, j], index=idx)
                    for j, symbol in enumerate(symbols)}

        market = api["build_market_arrays"](
            symbols, idx, columns(tape[:, :, 3]), columns(tape[:, :, 1]),
            columns(tape[:, :, 2]), columns(rates),
        )
        profile = None if legacy else api["ChronologicalOHLCV1"](
            path=path, opening_ns=opening_ns,
            risk_source="last", funding_settlement="close",
        )
        kwargs = dict(
            idx=idx, symbols=symbols, market_arrays=market,
            opens_arr=np.ascontiguousarray(tape[:, :, 0]),
            volumes_arr=np.full(tape.shape[:2], 1000.0),
            constraints=api["build_quantity_constraints"](
                symbols, qty_step=qty_step, min_qty=qty_step),
            contract_sizes=np.ones(len(symbols)),
            leverages=np.full(len(symbols), leverage),
            fee_rates=np.full(len(symbols), fee), initial_capital=capital,
            maintenance_ratio=maintenance, slippage=slippage,
            use_funding=funding is not None,
            event_contract=api["EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE"] if legacy else profile,
        )
        if not legacy:
            kwargs["chronology"] = profile
        schedule = commands(idx, opening_ns)
        state = capture_invocation
        if len(list(state["root"].rglob("attempted.json"))) >= ACCOUNT_LIMIT:
            pytest.fail("chronology owner account budget exhausted")
        state["attempted"] += 1
        sequence = state["attempted"]
        case = state["directory"] / f"{sequence:03d}-{uuid.uuid4().hex}"
        case.mkdir()
        identity = {**state["identity"], "pytest_nodeid": request.node.nodeid,
                    "account_sequence": sequence, "case_id": case.name, "label": label}
        input_hash = hashlib.sha256(pickle.dumps((kwargs, schedule), protocol=5)).hexdigest()
        _json_exclusive(case / "attempted.json", {
            **identity, "status": "attempted", "input_sha256": input_hash,
        })
        owner = api["_NativeEventReactiveSession"].__new__(api["_NativeEventReactiveSession"])
        error = None
        try:
            owner.__init__(**kwargs)
            for bar, batch in schedule.items():
                owner.schedule(bar, batch)
            owner.process_bar(len(idx) - 1)
            state["completed"] += 1
        except BaseException as exc:
            error = exc
        finally:
            # Keep every available financial/cache/provenance attribute. Only
            # the owner's local sizing closure is intentionally unpicklable.
            attributes = {key: value for key, value in vars(owner).items()
                          if key != "size_helper"}
            record = {**identity, "status": "execution_failed" if error else "completed",
                      "input_sha256": input_hash,
                      "execution_error": None if error is None else repr(error),
                      "excluded_attributes": ["size_helper"],
                      "financial_assertions_started": False}
            try:
                payload = gzip.compress(pickle.dumps({
                    "identity": identity, "constructor_inputs": kwargs,
                    "scheduled_commands": schedule, "session": attributes,
                }, protocol=5), mtime=0)
                retained = sum(p.stat().st_size for p in state["root"].rglob("*.pkl.gz"))
                overflow = len(payload) > ACCOUNT_BYTES or retained + len(payload) > TOTAL_BYTES
                archive = case / "session.pkl.gz"
                with archive.open("xb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                digest = hashlib.sha256(payload).hexdigest()
                if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
                    raise RuntimeError("persisted capture SHA256 mismatch")
                # Verify the entire archive is readable before any economics.
                restored = pickle.loads(gzip.decompress(archive.read_bytes()))
                if set(restored["session"]) != set(vars(owner)) - {"size_helper"}:
                    raise RuntimeError("owner attribute census changed during capture")
                record.update(archive=archive.name, sha256=digest,
                              compressed_bytes=len(payload),
                              attributes=sorted(attributes), capture_status="complete",
                              lossless_complete=True, capture_exceeds_cap=overflow)
                state["captured"] += 1
                if overflow:
                    raise RuntimeError("complete overflow retained; 1 MiB/account or 32 MiB total cap exceeded")
            except BaseException as capture_error:
                record.update(capture_status="failed", capture_error=repr(capture_error))
                _json_exclusive(case / "complete.json", record)
                raise
            _json_exclusive(case / "complete.json", record)
        if error is not None:
            raise error
        return owner

    return run


def _order(api, idx, bar, order_id, side, *, kind="MARKET", qty=1.0, **kwargs):
    return api["OrderCommand"](
        timestamp=idx[bar], symbol="A", order_id=order_id,
        side=api["OrderSide"].BUY if side == "long" else api["OrderSide"].SELL,
        order_type=api["OrderType"][kind], qty=qty, **kwargs,
    )


def _opposite(side):
    return "short" if side == "long" else "long"


def _fills(owner):
    return [(fill.order_id, fill.qty, fill.price) for fill in owner.fills]


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("geometry", ("no_gap", "solvent_gap", "under_mm", "insolvent", "calm"))
def test_original_five_opening_geometries(run_owner, api, path, side, geometry):
    opening = {
        "long": {"no_gap": 100, "solvent_gap": 80, "under_mm": 47.6, "insolvent": 40, "calm": 100},
        "short": {"no_gap": 100, "solvent_gap": 120, "under_mm": 151.9, "insolvent": 160, "calm": 100},
    }[side][geometry]
    high = 160 if side == "short" and geometry != "calm" else 100
    low = 40 if side == "long" and geometry != "calm" else 100
    bars = [(100, 100, 100, 100), (100, 100, 100, 100), (opening, high, low, 100)]

    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "entry", side, qty=19)],
                2: [_order(api, idx, 2, "exit", _opposite(side), qty=19, reduce_only=True)]}

    owner = run_owner(bars, commands, path=path, fee=.0004)
    assert owner.equity_path[:2] == pytest.approx([1000, 999.24])
    assert owner.current_pos.tolist() == [0]
    if geometry in ("under_mm", "insolvent"):
        assert owner.liquidated and owner.liquidation_bar == 2
        assert owner.equity == 0
        assert _fills(owner) == [("entry", 19, 100)]
        assert owner.total_fee == pytest.approx(.76)
        assert owner._chronology_trace["phase"] == "OPEN"
        assert owner._chronology_prices.tolist() == [opening]
    else:
        expected = 998.48 if geometry != "solvent_gap" else {"long": 618.632, "short": 618.328}[side]
        expected_fee = 1.52 if geometry != "solvent_gap" else {"long": 1.368, "short": 1.672}[side]
        assert not owner.liquidated
        assert owner.equity == pytest.approx(expected, abs=1e-9)
        assert owner.total_fee == pytest.approx(expected_fee)
        assert _fills(owner) == [("entry", 19, 100), ("exit", 19, opening)]
        assert owner.fills[-1].metadata["phase"] == "OPEN"
    assert owner.fills[0].metadata["path"] == path
    assert owner.fills[0].metadata["timestamp_semantics"] == "bar_close_label_with_modeled_phase"
    assert owner.fills[0].timestamp == owner.idx[1]
    assert owner.fills[0].metadata["opening_timestamp_ns"] == owner.chronology.opening_ns[1]
    assert owner.fills[0].metadata["close_timestamp_ns"] == int(owner.idx.asi8[1])


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("side", SIDES)
def test_children_use_only_actual_activation_and_remaining_suffix(run_owner, api, path, side):
    parent_price, child_price = (90, 110) if side == "long" else (110, 90)

    def commands(idx, openings):
        return {1: [
            _order(api, idx, 1, "parent", side, kind="LIMIT", price=parent_price),
            _order(api, idx, 1, "child", _opposite(side), kind="LIMIT", price=child_price,
                   reduce_only=True, parent_order_id="parent",
                   activation_policy=api["OrderActivationPolicy"].ON_PARENT_FULL_FILL),
        ]}

    owner = run_owner([(100, 100, 100, 100), (100, 120, 80, 100)], commands, path=path)
    eligible = (side, path) in (("long", "OLHC"), ("short", "OHLC"))
    expected = [("parent", 1, parent_price)] + ([("child", 1, child_price)] if eligible else [])
    assert _fills(owner) == expected
    assert owner.equity == pytest.approx(1020 if eligible else 1010)
    assert owner.current_pos.tolist() == ([0] if eligible else [1 if side == "long" else -1])
    parent = owner.fills[0]
    assert parent.metadata["phase"] == "PATH"
    assert parent.metadata["segment"] == (0 if eligible else 1)
    assert parent.metadata["segment_fraction"] == pytest.approx(.5 if eligible else .75)
    activation = [event for event in owner.events if event.event_name == "activate"]
    assert len(activation) == 1 and activation[0].order_id == "child"
    assert activation[0].metadata["segment"] == parent.metadata["segment"]
    assert activation[0].metadata["segment_fraction"] == parent.metadata["segment_fraction"]
    assert owner.parent_outcomes.lookup("parent").full_fill_reached
    if eligible:
        assert owner.fills[1].metadata["segment"] == 1
        assert owner.fills[1].metadata["segment_fraction"] == pytest.approx(.75)
    else:
        child = next(state for state in owner.pending if state.command.order_id == "child")
        assert child.active and child.status == api["ORDER_STATUS_PENDING"]


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("returning", (False, True))
def test_stop_limit_trigger_is_not_fill_and_can_wait_for_next_bar(run_owner, api, side, returning):
    path = "OLHC" if side == "long" else "OHLC"
    trigger, limit = (110, 90) if side == "long" else (90, 110)
    bars = [(100, 100, 100, 100),
            (100, 120, 80, 115) if side == "long" else (100, 120, 80, 85)]
    if returning:
        bars.append((115, 116, 85, 100) if side == "long" else (85, 115, 84, 100))

    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "stop-limit", side, kind="STOP_LIMIT",
                           trigger_price=trigger, price=limit)]}

    owner = run_owner(bars, commands, path=path)
    triggers = [event for event in owner.events if event.event_name == "trigger"]
    assert len(triggers) == 1 and triggers[0].bar == 1
    assert owner.orders[0].trigger_armed
    assert owner.equity == pytest.approx(1010 if returning else 1000)
    assert _fills(owner) == ([("stop-limit", 1, limit)] if returning else [])
    if returning:
        assert owner.fills[0].timestamp == owner.idx[2]
    else:
        assert owner.orders[0].active and owner.orders[0].status == api["ORDER_STATUS_PENDING"]


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("tif", ("IOC", "FOK"))
@pytest.mark.parametrize("kind", ("STOP_MARKET", "STOP_LIMIT"))
def test_conditional_tif_waits_until_trigger_then_uses_immediate_opportunity(run_owner, api, side, tif, kind):
    path = "OHLC" if side == "long" else "OLHC"
    trigger, limit = (110, 90) if side == "long" else (90, 110)

    def commands(idx, openings):
        options = {"price": limit} if kind == "STOP_LIMIT" else {}
        return {1: [_order(api, idx, 1, "conditional", side, kind=kind,
                           trigger_price=trigger, tif=api["TimeInForce"][tif], **options)]}

    owner = run_owner([(100, 100, 100, 100), (100, 105, 95, 100),
                       (100, 120, 80, 100)], commands, path=path, slippage=.01)
    assert not [event for event in owner.events if event.bar == 1 and event.event_name in ("trigger", "cancel", "fill")]
    triggers = [event for event in owner.events if event.event_name == "trigger"]
    assert len(triggers) == 1 and triggers[0].bar == 2
    if kind == "STOP_LIMIT":
        assert not owner.fills
        assert owner.equity == 1000
        assert [event.bar for event in owner.events if event.event_name == "cancel"] == [2]
    else:
        assert len(owner.fills) == 1
        assert owner.fills[0].price == pytest.approx(111.1 if side == "long" else 89.1)
        assert owner.equity == pytest.approx(988.9 if side == "long" else 989.1)
        assert owner.fills[0].metadata["phase"] == "PATH"


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("priority", ("before", "tie", "after"))
def test_risk_crossing_precedes_order_at_true_tie(run_owner, api, side, priority):
    trigger = {"long": {"before": 81, "tie": 80, "after": 79},
               "short": {"before": 119, "tie": 120, "after": 121}}[side][priority]

    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "entry", side)],
                2: [_order(api, idx, 2, "stop", _opposite(side), kind="STOP_MARKET",
                           trigger_price=trigger, reduce_only=True)]}

    owner = run_owner([(100, 100, 100, 100), (100, 100, 100, 100),
                       (100, 100, 60, 100) if side == "long" else (100, 140, 100, 100)],
                      commands, path="OLHC" if side == "long" else "OHLC",
                      capital=60 if side == "long" else 80, leverage=10, maintenance=.5)
    if priority == "before":
        assert not owner.liquidated
        assert owner.equity == pytest.approx(41 if side == "long" else 61)
        assert _fills(owner) == [("entry", 1, 100), ("stop", 1, trigger)]
    else:
        assert owner.liquidated and owner.equity == 0
        assert owner.liquidation_reason == api["LIQ_INTRABAR"]
        assert _fills(owner) == [("entry", 1, 100)]
        assert owner._chronology_prices.tolist() == pytest.approx([80 if side == "long" else 120])
        assert owner._chronology_trace["phase"] == "PATH"
        assert owner._chronology_trace["segment_fraction"] == pytest.approx(.5)


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("boundary", ("open_exit", "close_exit", "close_expiry"))
def test_close_funding_entitlement_and_expiry_precede_close_fills(run_owner, api, side, boundary):
    path = "OHLC" if side == "long" else "OLHC"
    trigger, limit = (90, 105) if side == "long" else (110, 95)

    def commands(idx, openings):
        options = {} if boundary == "open_exit" else dict(
            kind="STOP_LIMIT", trigger_price=trigger, price=limit)
        if boundary == "close_expiry":
            options.update(tif=api["TimeInForce"].GTD, expires_at=idx[2])
        return {1: [_order(api, idx, 1, "entry", side)],
                2: [_order(api, idx, 2, "exit", _opposite(side), reduce_only=True, **options)]}

    owner = run_owner([(100, 100, 100, 100), (100, 100, 100, 100),
                       (100, 110, 80, 105) if side == "long" else (100, 120, 90, 95)],
                      commands, path=path, funding=[0, 0, .01])
    assert owner.market_arrays.is_funding_bar.tolist() == [False, False, True]
    assert not owner.liquidated
    expected_funding = 0 if boundary == "open_exit" else (1.05 if side == "long" else -.95)
    expected_equity = 1000 if boundary == "open_exit" else (1003.95 if side == "long" else 1005.95)
    assert owner.total_funding == pytest.approx(expected_funding)
    assert owner.funding_path.tolist() == pytest.approx([0, 0, expected_funding])
    assert owner.equity == pytest.approx(expected_equity)
    if boundary == "close_expiry":
        assert _fills(owner) == [("entry", 1, 100)]
        assert owner.current_pos.tolist() == [1 if side == "long" else -1]
        expiration = [event for event in owner.events if event.event_name == "expire"]
        assert len(expiration) == 1 and expiration[0].metadata["phase"] == "CLOSE"
    else:
        assert _fills(owner) == [("entry", 1, 100), ("exit", 1, 100 if boundary == "open_exit" else limit)]
        assert owner.current_pos.tolist() == [0]
        assert owner.fills[-1].metadata["phase"] == ("OPEN" if boundary == "open_exit" else "CLOSE")


def test_close_funding_rechecks_risk_before_due_exit(run_owner, api):
    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "entry", "long", qty=19)],
                2: [_order(api, idx, 2, "exit", "short", qty=19, kind="STOP_LIMIT",
                           trigger_price=90, price=105, reduce_only=True)]}

    owner = run_owner([(100, 100, 100, 100), (100, 100, 100, 100),
                       (100, 110, 80, 105)], commands, fee=.0004, funding=[0, 0, .6])
    assert owner.total_funding == pytest.approx(1197)
    assert owner.total_fee == pytest.approx(.76)
    assert owner.liquidated and owner.equity == 0
    assert owner.liquidation_reason == api["LIQ_AFTER_FUNDING"]
    assert _fills(owner) == [("entry", 19, 100)]
    assert owner._chronology_trace["phase"] == "CLOSE"


@pytest.mark.parametrize("side", SIDES)
def test_opening_admission_does_not_use_future_close(run_owner, api, side):
    def commands(idx, openings):
        return {1: [
            _order(api, idx, 1, "entry", side, qty=19),
            _order(api, idx, 1, "exit", _opposite(side), qty=19, reduce_only=True,
                   parent_order_id="entry",
                   activation_policy=api["OrderActivationPolicy"].ON_PARENT_FIRST_FILL),
        ]}

    # Capture both actual owners before comparing any financial output.
    owners = [run_owner([(100, 100, 100, 100), (100, 160, 40, close)],
                        commands, fee=.0004, label=f"future-close-{close}")
              for close in (40, 160)]
    for owner in owners:
        assert not owner.liquidated
        assert owner.equity == pytest.approx(998.48)
        assert _fills(owner) == [("entry", 19, 100), ("exit", 19, 100)]
        assert owner.current_pos.tolist() == [0]
        assert [fill.metadata["phase"] for fill in owner.fills] == ["OPEN", "OPEN"]
    assert owners[0].equity_path.tolist() == owners[1].equity_path.tolist()


@pytest.mark.parametrize("path", PATHS)
def test_joint_symbol_path_does_not_combine_incompatible_worst_extremes(run_owner, api, path):
    def commands(idx, openings):
        return {1: [
            _order(api, idx, 1, "long-A", "long", qty=10),
            api["OrderCommand"](timestamp=idx[1], symbol="B", order_id="short-B",
                                side=api["OrderSide"].SELL, order_type=api["OrderType"].MARKET, qty=10),
        ]}

    owner = run_owner([[(100, 100, 100, 100)] * 2,
                       [(100, 160, 40, 100)] * 2], commands,
                      symbols=("A", "B"), path=path, leverage=10)
    assert not owner.liquidated
    assert owner.equity == 1000
    assert owner.current_pos.tolist() == [10, -10]
    assert owner.fill_count == 2
    assert owner.initial_margin_path.tolist() == [0, 200]
    assert owner.maintenance_margin_path.tolist() == [0, 10]


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize(("capital", "admitted"), ((99, False), (100, False), (101, True)))
def test_same_point_admission_checks_post_fee_maintenance(run_owner, api, side, capital, admitted):
    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "entry", side),
                    _order(api, idx, 1, "add", side),
                    _order(api, idx, 1, "exit", _opposite(side), reduce_only=True)]}

    owner = run_owner([(100, 100, 100, 100)] * 2, commands,
                      capital=capital, leverage=10, fee=.5, maintenance=.5)
    expected_fills = [("entry", 1, 100), ("exit", 1, 100)] if admitted else []
    expected_fees = 100 if admitted else 0
    assert _fills(owner) == expected_fills
    assert owner.total_fee == expected_fees
    assert owner.total_turnover == (200 if admitted else 0)
    assert not owner.liquidated and owner.equity == capital - expected_fees
    assert owner.current_pos.tolist() == [0]


@pytest.mark.parametrize("side", SIDES)
def test_omitted_profile_preserves_legacy_close_first_branch(run_owner, api, side):
    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "entry", side, qty=19)],
                2: [_order(api, idx, 2, "exit", _opposite(side), qty=19, reduce_only=True)]}

    owner = run_owner([(100, 100, 100, 100), (100, 100, 100, 100),
                       (100, 100, 40, 100) if side == "long" else (100, 160, 100, 100)],
                      commands, legacy=True, fee=.0004)
    assert owner.chronology is None and owner._chronology_prices is None
    assert owner.liquidated and owner.equity == 0
    assert _fills(owner) == [("entry", 19, 100)]
    assert owner.total_fee == pytest.approx(.76)


def test_increasing_fill_requires_post_slippage_equity_to_cover_current_point_im(run_owner, api):
    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "entry", "long", qty=.99)]}

    owner = run_owner([(100, 100, 100, 100)] * 2, commands,
                      capital=50, leverage=2, slippage=.01, qty_step=.01)
    assert not owner.fills
    assert owner.equity == 50 and owner.total_fee == 0
    assert owner.current_pos.tolist() == [0]
    assert owner.orders[0].status == api["ORDER_STATUS_REJECTED"]
    assert owner.rejected_count == 1 and not owner.liquidated


def test_exact_close_risk_crossing_precedes_rescuing_funding_credit(run_owner, api):
    def commands(idx, openings):
        return {1: [_order(api, idx, 1, "entry", "short", kind="STOP_MARKET", trigger_price=90)]}

    owner = run_owner([(100, 100, 100, 100), (100, 110, 90, 100)], commands,
                      start="2024-01-01 04:00:00", capital=12, leverage=10,
                      maintenance=.02, funding=[0, .01])
    assert owner.market_arrays.is_funding_bar.tolist() == [False, True]
    assert _fills(owner) == [("entry", 1, 90)]
    assert owner.liquidated and owner.equity == 0
    assert owner.liquidation_reason == api["LIQ_INTRABAR"]
    assert owner.total_funding == 0
    assert owner._chronology_prices.tolist() == [100]
    assert owner._chronology_trace["phase"] == "PATH"
    assert owner._chronology_trace["segment"] == 2
    assert owner._chronology_trace["segment_fraction"] == 1


def test_profile_rejects_unsupported_feed_and_is_frozen(api):
    profile = api["ChronologicalOHLCV1"](path="OHLC", opening_ns=(1, 3))
    with pytest.raises(FrozenInstanceError):
        profile.path = "OLHC"
    for options in ({"risk_source": "mark"}, {"funding_settlement": "open"}, {"path": "unknown"}):
        with pytest.raises(ValueError):
            api["ChronologicalOHLCV1"](**{"path": "OHLC", "opening_ns": (1, 3), **options})
    with pytest.raises(TypeError):
        api["ChronologicalOHLCV1"](path="OHLC", opening_ns=(True,))


@pytest.mark.parametrize("side,current,limit,expected", ((1, 100, 100.5, 100.5), (-1, 100, 99.5, 99.5)))
def test_point_limit_slippage_cannot_breach_limit(api, side, current, limit, expected):
    touched, price, _, _, _ = api["point_fill"](
        api["OrderType"].LIMIT, side, limit, 0, False, current, .01)
    assert touched and price == expected
