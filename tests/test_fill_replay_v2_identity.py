"""R3 FillReplay V2 integer bounds, symbols and actual audit lineage."""

from dataclasses import replace
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core import fill_replay_v2
from quantbt.core.fill_replay_receipts import CAPABILITY, SCHEMA
from quantbt.core.fill_replay_v2 import (
    FillReplayTapeV2, FillReplayV2Error, FundingReplayTapeV2, _canonical_state_hash,
)
from quantbt.verification.canonical_trace_v2 import CanonicalEventKindV2


I64_MAX = (1 << 63) - 1
U64_MAX = (1 << 64) - 1


def _fills() -> pd.DataFrame:
    return pd.DataFrame({
        "bar_index": [0, 1, 2],
        "sequence": pd.Series([(1 << 53) - 1, (1 << 53) + 1, I64_MAX], dtype=object),
        "event_id": pd.Series([1 << 53, (1 << 53) + 1, str(U64_MAX)], dtype=object),
        "symbol": ["X", "X", "Y"], "signed_qty": [1.0, 2.0, 1.0],
        "price": [100.0, 100.0, 200.0], "fee": [1.0, 2.0, 3.0],
    })


def _funding() -> pd.DataFrame:
    return pd.DataFrame({
        "bar_index": [0, 1, 1, 2],
        "sequence": pd.Series([1 << 53, (1 << 53) + 1, str(I64_MAX), I64_MAX], dtype=object),
        "event_id": pd.Series([0, 1 << 63, 1 << 63, U64_MAX], dtype=object),
        "symbol": ["X", "X", "X", "Y"], "rate": [0.01, 0.02, 0.50, 0.01],
    })


def _fill_tape(frame, symbols=("X", "Y")):
    return FillReplayTapeV2.from_frame(frame, symbols=symbols, contract_sizes=(1.0, 1.0))


def _funding_tape(frame, symbols=("X", "Y")):
    return FundingReplayTapeV2.from_frame(frame, symbols=symbols)


def _run(fills, funding=None, *, symbols=("X", "Y"), report_level="audit"):
    pytest.importorskip("_quantbt_native")
    index = pd.date_range("2025-01-01", periods=3, freq="h", tz="UTC")
    data = {
        symbol: pd.DataFrame(dict(open=price, high=price, low=price, close=price), index=index)
        for symbol, price in (("X", 100.0), ("Y", 200.0))
    }
    return QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=1000.0,
        leverage=10.0, report_level=report_level, use_funding=False,
    ).backtest(data=data, symbols=list(symbols), fill_replay=fills, funding_replay=funding)


@pytest.mark.parametrize("frame_factory,parser", ((_fills, _fill_tape), (_funding, _funding_tape)))
@pytest.mark.parametrize(("field", "value"), (
    ("event_id", U64_MAX + 1),
    ("event_id", -1),
    ("event_id", float(1 << 53)),
    ("event_id", True),
    ("event_id", np.bool_(False)),
    ("event_id", float("nan")),
    ("event_id", float("inf")),
    ("event_id", pd.NA),
    ("event_id", "01"),
    ("event_id", "1e2"),
    ("sequence", I64_MAX + 1),
    ("sequence", -(1 << 63)),
    ("sequence", 1.25),
    ("sequence", np.float32(1 << 24)),
    ("bar_index", I64_MAX + 1),
    ("bar_index", None),
))
def test_frame_identity_refuses_unsafe_or_out_of_range_values(frame_factory, parser, field, value):
    frame = frame_factory()
    frame[field] = frame[field].astype(object)
    frame.loc[0, field] = value
    with pytest.raises(FillReplayV2Error, match=field):
        parser(frame)


@pytest.mark.parametrize("frame_factory,parser", ((_fills, _fill_tape), (_funding, _funding_tape)))
@pytest.mark.parametrize("value", (0.9, 1.9, -0.2, True, np.bool_(False), 1.0, 2, "unknown"))
def test_frame_symbol_codes_require_an_exact_name_or_integer(frame_factory, parser, value):
    frame = frame_factory()
    frame.loc[0, "symbol"] = value
    with pytest.raises(FillReplayV2Error, match="symbol"):
        parser(frame)


def test_frame_bounds_allow_exact_signed_limit_and_uint64_without_float_cast():
    fill_tape = _fill_tape(_fills())
    funding_tape = _funding_tape(_funding())
    assert fill_tape.event_id.dtype == funding_tape.event_id.dtype == np.uint64
    assert fill_tape.sequence.dtype == funding_tape.sequence.dtype == np.int64
    assert fill_tape.event_id.tolist() == [1 << 53, (1 << 53) + 1, U64_MAX]
    assert fill_tape.sequence.tolist() == [(1 << 53) - 1, (1 << 53) + 1, I64_MAX]
    assert funding_tape.event_id.tolist() == [0, 1 << 63, 1 << 63, U64_MAX]
    assert funding_tape.sequence.tolist() == [1 << 53, (1 << 53) + 1, I64_MAX, I64_MAX]

    safe = _fills()
    safe.loc[0, "event_id"] = float((1 << 53) - 1)
    assert _fill_tape(safe).event_id[0] == (1 << 53) - 1
    with pytest.raises(FillReplayV2Error, match="unique normalized"):
        _fill_tape(_fills(), ("X", " X "))


@pytest.mark.parametrize("maker,parser", ((_fills, _fill_tape), (_funding, _funding_tape)))
def test_frame_tapes_refuse_ambiguous_columns(maker, parser):
    frame = maker()
    bad = pd.concat([frame, frame[["symbol"]]], axis=1)
    with pytest.raises(FillReplayV2Error, match="requires unique columns"):
        parser(bad)


def test_frame_tapes_keep_identity_and_posting_after_source_mutation():
    fills = _fills().assign(event_id=np.array([1 << 53, (1 << 53) + 1, U64_MAX], dtype=np.uint64))
    funding = _funding().assign(event_id=np.array([0, 1 << 63, 1 << 63, U64_MAX], dtype=np.uint64))
    with pd.option_context("mode.copy_on_write", False):
        fill_tape = _fill_tape(fills)
        funding_tape = _funding_tape(funding)
        fills.loc[0, "event_id"] = 7
        fills.loc[0, "price"] = 80.0
        fills.loc[0, "fee"] = 8.0
        funding.loc[0, "rate"] = 0.05
    result = _run(fill_tape, funding_tape)
    assert fill_tape.event_id.tolist() == [1 << 53, (1 << 53) + 1, U64_MAX]
    assert fill_tape.price.tolist() == [100.0, 100.0, 200.0]
    assert result.fees.tolist() == [1.0, 2.0, 3.0]
    assert result.funding.tolist() == [1.0, 6.0, 2.0]
    assert result.equity.tolist() == [998.0, 990.0, 985.0]


@pytest.mark.parametrize("typed", (False, True), ids=("frame", "typed"))
@pytest.mark.parametrize("symbols", (("X", "Y"), ("Y", "X")))
def test_installed_facade_binds_exact_ids_to_actual_acceptance_and_rejection(typed, symbols):
    fills, funding = _fills(), _funding()
    if typed:
        codes = {symbol: np.int64(index) for index, symbol in enumerate(symbols)}
        fills["symbol"] = fills["symbol"].map(codes)
        funding["symbol"] = funding["symbol"].map(codes)
        fills, funding = _fill_tape(fills, symbols), _funding_tape(funding, symbols)
    result = _run(fills, funding, symbols=symbols)
    assert result.equity.tolist() == [998.0, 990.0, 985.0]
    assert result.positions.iloc[-1].to_dict() == {"Position_X": 3.0, "Position_Y": 1.0}
    assert result.fees.tolist() == [1.0, 2.0, 3.0]
    assert result.funding.tolist() == [1.0, 6.0, 2.0]
    assert result.metadata["fills_report"]["event_id"].tolist() == [1 << 53, (1 << 53) + 1, U64_MAX]
    assert result.metadata["funding_report"]["event_id"].tolist() == [0, 1 << 63, 1 << 63, U64_MAX]
    assert result.metadata["fill_replay_event_receipt_status"] == "retained"

    receipts = result.metadata[CAPABILITY]
    assert receipts.account_fingerprint == result.metadata["account_fingerprint"]
    assert receipts.outcome_result_identity == result.metadata["executed_outcome_source_v1"].result_identity
    assert [(r.input_kind, r.event_id, r.source_sequence, r.symbol, r.accepted) for r in receipts.rows] == [
        ("fill", 1 << 53, (1 << 53) - 1, "X", True),
        ("funding", 0, 1 << 53, "X", True),
        ("fill", (1 << 53) + 1, (1 << 53) + 1, "X", True),
        ("funding", 1 << 63, (1 << 53) + 1, "X", True),
        ("funding", 1 << 63, I64_MAX, "X", False),
        ("fill", U64_MAX, I64_MAX, "Y", True),
        ("funding", U64_MAX, I64_MAX, "Y", True),
    ]
    trace = result.metadata["canonical_trace_v2"]
    assert trace.fingerprint() == result.metadata["trace_fingerprint"]
    rejected = next(r for r in receipts.rows if not r.accepted)
    rejection = next(row for row in trace.rows if row.sequence == rejected.trace_sequence)
    assert rejection.event_kind is CanonicalEventKindV2.COMMAND_REJECTED
    assert rejected.reason_code == rejection.reason_code == 12
    assert rejection.cash_before == rejection.cash_after
    assert rejection.position_before == rejection.position_after
    assert rejected.economic_at_ns == result.equity.index[1].value

    exported = json.loads(json.dumps(receipts.to_metadata()))
    assert exported["schema"] == SCHEMA and exported["identity"] == receipts.identity
    assert exported["rows"][-1]["event_id"] == str(U64_MAX)
    assert exported["rows"][-1]["source_sequence"] == str(I64_MAX)


@pytest.mark.parametrize("invalid", ("duplicate", "out-of-order", "negative-sequence", "untyped-symbol"))
def test_invalid_typed_tape_fails_before_replay_output(invalid):
    tape = _fill_tape(_fills())
    if invalid == "duplicate":
        ids = tape.event_id.copy()
        ids[1] = ids[0]
        tape = replace(tape, event_id=ids)
    elif invalid == "out-of-order":
        tape = replace(tape, bar_index=np.array([1, 0, 2], dtype=np.int64))
    elif invalid == "negative-sequence":
        tape = replace(tape, sequence=np.array([-(1 << 63), 1, 2], dtype=np.int64))
    else:
        tape = replace(tape, symbol=np.array([False, False, True], dtype=np.bool_))

    with pytest.raises((TypeError, ValueError)) as caught:
        _run(tape)
    assert not hasattr(caught.value, "quantbt_execution_complete")
    assert not hasattr(caught.value, "quantbt_native_fill_replay_output")


def test_input_receipt_identity_is_separate_from_diagnostic_trace_projection():
    assert _canonical_state_hash(1 << 63) == _canonical_state_hash(U64_MAX) == I64_MAX
    one = _run(_fills())
    changed = _fills()
    changed.loc[0, "event_id"] = (1 << 53) + 2
    other = _run(changed)
    pd.testing.assert_series_equal(one.equity, other.equity)
    assert one.metadata[CAPABILITY].identity != other.metadata[CAPABILITY].identity
    assert one.metadata[CAPABILITY].rows[0].event_id != other.metadata[CAPABILITY].rows[0].event_id
    compact = _run(_fills(), report_level="minimal")
    assert compact.metadata["fill_replay_event_receipt_status"] == "not_retained"
    assert CAPABILITY not in compact.metadata


def test_receipt_join_refuses_swapped_fill_and_funding_rejections(monkeypatch):
    pytest.importorskip("_quantbt_native")
    module = fill_replay_v2._load_native_module()
    fills = pd.DataFrame({
        "bar_index": [0, 1], "sequence": [0, 1], "event_id": [6, 7],
        "symbol": ["X", "X"], "signed_qty": [1.0, 10_000.0], "price": [100.0, 100.0],
    })
    funding = pd.DataFrame({
        "bar_index": [0, 1], "sequence": [0, 1], "event_id": [7, 7],
        "symbol": ["X", "X"], "rate": [0.0, 0.1],
    })

    def swapped_rejections(*args, **kwargs):
        payload = module.run_fill_replay_v2_native(*args, **kwargs)
        bindings = payload[CAPABILITY]
        assert bindings["input_kind"].tolist() == [1, 2, 1, 2]
        bindings["input_kind"] = np.array([1, 2, 2, 1], dtype=np.uint8)
        return payload

    monkeypatch.setattr(fill_replay_v2, "_load_native_module", lambda: SimpleNamespace(
        capabilities=module.capabilities, run_fill_replay_v2_native=swapped_rejections,
    ))
    with pytest.raises(RuntimeError, match="wrong rejected input kind") as caught:
        _run(fills, funding)
    assert caught.value.quantbt_execution_complete is True


@pytest.mark.parametrize("report_level", ("audit", "minimal"))
@pytest.mark.parametrize(("typed_fill", "typed_funding"), ((True, False), (False, True), (True, True)))
def test_bound_tapes_preserve_origins_when_market_axis_is_reordered(report_level, typed_fill, typed_funding):
    fills, funding = _fills(), _funding()
    expected = _run(fills, funding, symbols=("Y", "X"), report_level=report_level)
    actual = _run(_fill_tape(fills) if typed_fill else fills,
                  _funding_tape(funding) if typed_funding else funding,
                  symbols=("Y", "X"), report_level=report_level)
    pd.testing.assert_series_equal(actual.equity, expected.equity)
    pd.testing.assert_frame_equal(actual.positions, expected.positions)
    pd.testing.assert_series_equal(actual.fees, expected.fees)
    pd.testing.assert_series_equal(actual.funding, expected.funding)
    for report in ("fills_report", "funding_report"):
        pd.testing.assert_frame_equal(actual.metadata[report], expected.metadata[report])
    if report_level == "audit":
        assert actual.metadata[CAPABILITY].to_metadata() == expected.metadata[CAPABILITY].to_metadata()


@pytest.mark.parametrize("bind_funding", (False, True))
def test_bound_tape_rejects_a_different_symbol_universe_before_native(monkeypatch, bind_funding):
    def unexpected_native_load():
        pytest.fail("an incompatible symbol universe reached native")

    monkeypatch.setattr(fill_replay_v2, "_load_native_module", unexpected_native_load)
    if bind_funding:
        fills = _fills()
        funding = _funding_tape(_funding().iloc[:1], ("X", "OTHER"))
    else:
        fills = _fill_tape(_fills().iloc[:1], ("X", "OTHER"))
        funding = None
    with pytest.raises(FillReplayV2Error, match="symbol universe"):
        _run(fills, funding)


def test_array_constructed_tape_retains_explicit_positional_codes():
    expected = _run(_fills(), _funding())
    fills = replace(_fill_tape(_fills()), symbols=None)
    funding = replace(_funding_tape(_funding()), symbols=None)
    actual = _run(fills, funding)
    assert actual.metadata[CAPABILITY].to_metadata() == expected.metadata[CAPABILITY].to_metadata()


def test_old_native_cannot_run_funding_before_fills_without_mark_first(monkeypatch):
    def unexpected_native_run(*args, **kwargs):
        pytest.fail("old native attempted a mark-first replay")

    monkeypatch.setattr(fill_replay_v2, "_load_native_module", lambda: SimpleNamespace(
        capabilities=lambda: {CAPABILITY: True}, run_fill_replay_v2_native=unexpected_native_run,
    ))
    clock = pd.date_range("2025-01-01", periods=3, freq="h", tz="UTC")
    data = {"X": pd.DataFrame(dict(open=100., high=100., low=100., close=100.), index=clock)}
    endpoint = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", funding_phase="before_fills_at_close", initial_capital=1000.,
    )
    with pytest.raises(fill_replay_v2.FillReplayV2NativeUnavailable, match="mark-first maintenance"):
        endpoint.backtest(data=data, symbols=["X"], fill_replay=_fills().iloc[:1])
