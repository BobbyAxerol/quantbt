"""Parent-seal-gated synthetic custody and unmocked whole-packet assertions.

Nothing in this file runs an engine or constructs a matcher/simulator/account.
The positive target uses the source-correct order-report custody channel.
Later-stage corruption proofs require a positive control first;
an earlier rejection is never counted as a downstream proof.
"""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.limited165.combined_goldens import (
    d04_result, write_d04_packet,
)
from tools.q121_runtime.limited165.combined_oracle import audit_combined
from tools.q121_runtime.limited165.combined_requests import build, identity
from tools.q121_runtime.limited165.packets import ColdPacket, SCHEMA, read_packet, write_packet


def _seal(path, result, request, **binding_changes):
    binding = dict(case_id="D04", request_sha256=identity(request))
    binding.update(binding_changes)
    receipt = write_packet(path, result, binding=binding, provenance=dict(kind="synthetic_test"))
    return read_packet(path, manifest_sha256=receipt["manifest_sha256"])


def _replace_cell(obj, name, index, value):
    array = getattr(obj, name).copy()
    array.reshape(-1)[index] = value
    setattr(obj, name, np.frombuffer(array.tobytes(), dtype=array.dtype).reshape(array.shape))


def _history_cell(result, name, index, value):
    array = result.observation_history.buffers[name].copy()
    array.reshape(-1)[index] = value
    sealed = np.frombuffer(array.tobytes(), dtype=array.dtype).reshape(array.shape)
    result.observation_history.buffers[name] = sealed
    setattr(result.native.observation_history, name, sealed.reshape(-1))


def _lossless(before, after):
    if type(before) is np.ndarray:
        assert type(after) is np.ndarray
        assert before.dtype == after.dtype and before.shape == after.shape
        assert before.tobytes() == after.tobytes()
        assert not before.flags.writeable and not after.flags.writeable
        assert after.dtype.isnative
        with pytest.raises(ValueError):
            after.setflags(write=True)
    elif type(before) is NS:
        assert type(after) is NS and vars(before).keys() == vars(after).keys()
        for name in vars(before):
            _lossless(getattr(before, name), getattr(after, name))
    elif type(before) is dict:
        assert type(after) is dict and before.keys() == after.keys()
        for name in before:
            _lossless(before[name], after[name])
    elif type(before) in (tuple, list):
        assert type(after) in (tuple, list) and len(before) == len(after)
        for left, right in zip(before, after, strict=True):
            _lossless(left, right)
    else:
        assert type(before) is type(after) and before == after


def _positive(request, packet):
    verdict = audit_combined("D04", request, packet)
    assert verdict["status"] == "PASS", verdict.get("reason", json.dumps(verdict, sort_keys=True))
    return verdict


def test_d04_real_ledger_accepts_equal_zero_tail_representations():
    from tools.q121_runtime.limited165.combined_oracle import _orders, _ledger
    request, native = build("D04").financial, d04_result().native
    _, arrays, _, orders, _, fills = _orders(request, native)
    terminal, position, _, _ = _ledger(request, native, arrays, orders, fills)
    assert terminal == {(0, 0): (980000, 0, 0, 0, 0, 0, 0),
                        (0, 1): (10000, 0, 0, 0, 0, 0, 0)}
    assert position == 0


@pytest.mark.parametrize("bucket", [2, 3, 4, 5, 6])
def test_d04_real_ledger_still_rejects_nonzero_tail(bucket):
    from dataclasses import replace
    from tools.q121_runtime.limited165.combined_oracle import _orders, _ledger
    request, native = build("D04").financial, d04_result().native
    opening = list(request.opening_balances[0][2])
    opening[bucket] = 1
    request = replace(request, opening_balances=((0, 0, tuple(opening)),))
    _replace_cell(native, "balance_counts", bucket, 1)
    _, arrays, _, orders, _, fills = _orders(request, native)
    with pytest.raises(ValueError, match="^combined oracle: terminal native cash/principal/fees equation$"):
        _ledger(request, native, arrays, orders, fills)


def test_d04_full_getter_rosters_and_dtypes_are_source_shaped():
    root = Path(__file__).resolve().parents[2]
    roster = json.loads((root / "tools/q121_runtime/limited165/actual_roster.json").read_text())
    result = d04_result()
    native = result.native
    for class_name, output in (
        ("FinancialReplayOutputCore", native),
        ("OrderExecutionOutputCore", native.order_execution),
        ("AlgorithmExecutionCore", native.order_execution.algorithms),
        ("PackageExecutionCore", native.order_execution.packages),
        ("FinancialObservationOutputCore", native.observation_history),
    ):
        spec = roster["classes"][class_name]
        assert set(vars(output)) == set(spec["getters"]) | set(spec["methods"])
        for name, info in spec["getters"].items():
            if info["dtype"] is not None:
                array = getattr(output, name)
                assert type(array) is np.ndarray and array.ndim == 1
                assert array.dtype == np.dtype(info["dtype"]) and not array.flags.writeable
        if hasattr(output, "array_schema"):
            declared = {entry[0] for entry in output.array_schema}
            numeric = {name for name, info in spec["getters"].items() if info["dtype"] is not None}
            assert declared == numeric
            for name, dtype, width, columns in output.array_schema:
                assert len(columns) == width and width > 0
                assert getattr(output, name).dtype == np.dtype(dtype)
                assert getattr(output, name).size % width == 0


def test_d04_lossless_shared_packet_roundtrip(tmp_path):
    request = build("D04")
    source = d04_result()
    packet = _seal(tmp_path / "d04", source, request)
    assert type(packet) is ColdPacket
    assert packet.manifest["schema"] == SCHEMA and packet.manifest["complete_output"] is True
    assert packet.manifest["binding"] == dict(case_id="D04", request_sha256=identity(request))
    assert packet.manifest["provenance"]["kind"] == "synthetic_test"
    assert packet.result.exception is None and packet.result.capture_errors == []
    _lossless(source, packet.result)
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        read_packet(tmp_path / "d04", manifest_sha256="0" * 64)


def test_d04_literal_journal_retains_reserve_release_and_partial_cancel():
    result = d04_result()
    n, o = result.native, result.native.order_execution
    postings = n.posting_metadata.reshape(-1, 7)
    counts = n.posting_counts.reshape(-1, 2)
    assert postings.shape == (16, 7) and n.posting_count == n.audit_posting_rows == 16
    assert postings[::2, 0].tolist() == list(range(1 << 61, (1 << 61) + 8))
    assert counts[10:12].tolist() == [[988000, 980000], [6000, 10000]]
    assert counts[14:].tolist() == [[976000, 980000], [4000, 0]]
    assert o.account_report_count == o.delivered_account_report_count == 0
    assert o.account_report_ids.size == o.account_operation_ids.size == 0
    assert o.account_operation_ptr.tolist() == [0]
    assert o.packages.package_risk_valid.tolist() == [False] * 8
    assert o.packages.leg_values.tolist() == [6000, 4000, 4000, 0, 0, 2000, 1, 0]
    h = result.observation_history.buffers
    quote_at_five = [h["wallet_counts"][h["wallet_offsets"][i]].tolist()[:2]
                     for i, clock in enumerate(h["clocks"]) if clock[0] == 5]
    assert quote_at_five == [[988000, 0], [976000, 12000], [976000, 12000],
                             [976000, 4000], [976000, 4000]]


def test_d04_positive_whole_packet_unmocked(tmp_path):
    request, packet = write_d04_packet(tmp_path / "d04")
    verdict = _positive(request, packet)
    assert verdict["proof"] == "SYNTHETIC_TEST_ONLY"
    assert verdict["manifest_sha256"] == packet.manifest_sha256
    assert verdict["request_sha256"] == identity(request)
    assert verdict["fills_checked"] == 2 and verdict["algorithm_task77_fill_lots"] == 6000
    assert verdict["opportunity_consumption"] == {51: 10000}
    assert verdict["terminal_balances"] == {
        "0": [980000, 0, 0, 0, 0, 0, 0], "1": [10000, 0, 0, 0, 0, 0, 0],
    }
    assert verdict["nav"] == "100" and verdict["position_lots"] == verdict["matched_units"] == 0
    assert verdict["observations_checked"] == 19 and verdict["risk"] == "NOT_REQUESTED"
    assert verdict["residual"] is None and verdict["output_admission"] == "HOLD_OUTPUT_BOUND"
    assert verdict["native_execution_authorized"] is False


@pytest.mark.parametrize("owner,name,index,value,reason", [
    ("orders", "command_keys", 3, 1, "place command ownership/units/revision"),
    ("orders", "report_ids", 15, 10000, "report order/command/task/revision join"),
    ("orders", "report_codes_valid", 3, False, "fill masks/account/symbol/side/role"),
    ("orders", "report_fill_delta_lots", 1, 6001, "report quantity conservation"),
    ("orders", "report_fill_price_valid", 1, False, "fill masks/account/symbol/side/role"),
    ("algorithm", "child_values", 2, 5999, "algorithm child actual quantity"),
    ("algorithm", "trace_ids", 11, 3, "algorithm future/foreign received report"),
    ("native", "posting_counts", 0, 999999, "posting before/after continuity"),
    ("native", "posting_counts", 9, 988001, "per-fill principal/position operation missing, duplicated or ambiguous"),
    ("native", "balance_counts", 0, 980001, "terminal financial wallet disagrees with journal"),
])
def test_d04_corruption_before_custody_rejected_at_specific_join(tmp_path, owner, name, index, value, reason):
    result, request = d04_result(), build("D04")
    outputs = dict(native=result.native, orders=result.native.order_execution,
                   algorithm=result.native.order_execution.algorithms)
    _replace_cell(outputs[owner], name, index, value)
    packet = _seal(tmp_path / "corrupt", result, request)
    verdict = audit_combined("D04", request, packet)
    assert verdict["status"] == "FAIL_CLOSED" and verdict["reason"] == "combined oracle: " + reason
    assert verdict["native_execution_authorized"] is False


@pytest.mark.parametrize("mutation,reason", [
    ("dtype", "immutable flat exact-dtype buffer required: command_ids"),
    ("writable", "immutable flat exact-dtype buffer required: command_ids"),
    ("pointer", "account report/operation pointer schema"),
    ("fee", "nonzero/unregistered fee"),
    ("binding", "packet request/case binding differs"),
])
def test_d04_schema_and_binding_corruption(tmp_path, mutation, reason):
    result, request = d04_result(), build("D04")
    o = result.native.order_execution
    if mutation == "dtype":
        o.command_ids = o.command_ids.astype("int64")
    elif mutation == "pointer":
        o.account_operation_ptr = np.array([0, 0], dtype="uint64")
    elif mutation == "fee":
        o.report_fee_report_ids = np.array([2], dtype="uint64")
        o.report_fee_currencies = np.array([0], dtype="uint32")
        o.report_fee_counts = np.array([1], dtype="int64")
    packet = _seal(tmp_path / "corrupt", result, request,
                   **(dict(request_sha256="0" * 64) if mutation == "binding" else {}))
    if mutation == "writable":
        packet.result.native.order_execution.command_ids = o.command_ids.copy()
    verdict = audit_combined("D04", request, packet)
    assert verdict["status"] == "FAIL_CLOSED" and verdict["reason"] == "combined oracle: " + reason


@pytest.mark.parametrize("mutation,reason", [
    ("nav", "terminal NAV differs from independent arithmetic"),
    ("package_wallet", "package manufactured a second account wallet"),
    ("package_fill", "package actual leg fills/attempts"),
    ("early_opportunity", "actual fill has unknown/ambiguous opportunity provenance"),
    ("history_reserve", "hypothetical/early native reserve release or ghost reserve"),
    ("history_source", "external source clocks/revision"),
    ("history_nav", "history NAV differs from independent arithmetic"),
    ("risk", "unrequested terminal risk report/units"),
])
def test_d04_later_corruption_requires_positive_whole_packet_control(tmp_path, mutation, reason):
    request, baseline = write_d04_packet(tmp_path / "positive-control")
    _positive(request, baseline)
    result = d04_result()
    if mutation == "nav":
        result.native.nav = 101.0
    elif mutation == "package_wallet":
        _replace_cell(result.native.order_execution.packages, "balance_counts", 0, 980001)
    elif mutation == "package_fill":
        _replace_cell(result.native.order_execution.packages, "leg_values", 2, 3999)
    elif mutation == "early_opportunity":
        for index in (3, 4, 5):
            _replace_cell(result.native.order_execution, "report_times", index, 2)
        _replace_cell(result.native.order_execution.algorithms, "trace_values", 12, 2)
        for row in range(2, 6):
            for column in (2, 3):
                _replace_cell(result.native, "posting_metadata", row * 7 + column, 2)
    elif mutation == "history_reserve":
        h = result.observation_history.buffers
        grid = next(i for i, (clock, kind) in enumerate(zip(h["clocks"], h["kinds"], strict=True))
                    if clock[0] == 6 and kind == 4)
        quote = int(h["wallet_offsets"][grid]) * 7
        _history_cell(result, "wallet_counts", quote, 980000)
        _history_cell(result, "wallet_counts", quote + 1, 0)
    elif mutation == "history_source":
        _history_cell(result, "identities", 4 * 3 + 1, 512)
    elif mutation == "history_nav":
        _history_cell(result, "nav", 0, 99.0)
    elif mutation == "risk":
        result.native.risk_summary = dict(status="SolventAndLiquid")
    verdict = audit_combined("D04", request, _seal(tmp_path / "corrupt", result, request))
    prefix = "pilot oracle: " if mutation in {"nav", "history_nav"} else "combined oracle: "
    assert verdict["status"] == "FAIL_CLOSED" and verdict["reason"] == prefix + reason
    assert verdict["native_execution_authorized"] is False
