"""Cold authored paid_open custody and independent financial joins; no engine."""
from collections.abc import Mapping
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import re
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult, adapt_native_financial_result
from tools.q121_runtime import controller_controls_output as output
from tools.q121_runtime.controller_controls import build_request, request_sha256
from tools.q121_runtime.controller_controls_oracle import audit_money
from tools.q121_runtime.controller_output_reports import metadata_values
from tools.q121_runtime import controller_output_golden as golden
from tools.q121_runtime.limited165.combined_goldens import ORDER_SCHEMA, HISTORY_LAYOUT

ROOT = Path(__file__).resolve().parents[2]
AT = 3_600_002_000_000


def _rows(value, width):
    assert type(value) is np.ndarray and value.ndim == 1 and value.size % width == 0
    return value.reshape(-1, width)


def _order_fields():
    source = (ROOT / "rust/native_event/src/order_output/execution_api.rs").read_text()
    getters = set(re.findall(r'#\[getter\]\s*(?:///[^\n]*\n\s*)*fn\s+(\w+)', source))
    fields = (ROOT / "rust/native_event/src/order_output/execution.rs").read_text()
    return getters | set(re.findall(r'#\[pyo3\(get\)\]\s*pub\s+(\w+)', fields))


def _join(native):
    """Join controller, actual reports, fee journal and position journal by ID.

    Expected prices/fees/lots are independent literals, not values copied from
    the fixture's constants, controller report, or the money oracle's GOLDENS.
    """
    output.validate_controller_output(native.bar_controller)
    audit_money("paid_open", native)
    orders = native.order_execution
    assert set(vars(orders)) == _order_fields()
    for name, dtype, width, _ in ORDER_SCHEMA:
        value = getattr(orders, name)
        assert value.dtype == np.dtype(dtype)
        _rows(value, width)
        if name.endswith("_valid") and hasattr(orders, name[:-6]):
            assert value.shape == getattr(orders, name[:-6]).shape
    ids = _rows(orders.report_ids, 6)
    assert len(ids) == orders.report_count == 2
    assert len({int(row[0]) for row in ids}) == 2
    assert _rows(orders.report_ids_valid, 6).tolist() == [
        [True, True, True, True, True, False], [True] * 6]
    assert _rows(orders.report_keys, 2).tolist() == [[2, 0], [2, 0]]
    assert orders.report_keys_valid.all() and orders.report_quantities_valid.all()
    assert _rows(orders.report_codes, 2).tolist() == [[1, 0], [3, 1]]
    assert _rows(orders.report_codes_valid, 2).tolist() == [[True, False], [True, True]]
    assert _rows(orders.report_times, 3).tolist() == [[AT, AT, AT], [AT, AT, AT]]
    assert orders.report_fill_delta_lots.tolist() == [0, 1000]
    assert orders.report_fill_price_ticks.tolist() == [0, 10000]
    assert orders.report_fill_price_valid.tolist() == [False, True]
    assert _rows(orders.report_quantities, 5).tolist() == [
        [1000, 0, 1000, 0, 0], [1000, 1000, 0, 0, 1000]]
    assert orders.report_sides.tolist() == [1, 1] and orders.report_sides_valid.all()
    filled = ids[1]
    fee_id, = orders.report_fee_report_ids.tolist()
    assert fee_id == int(filled[0])
    assert orders.report_fee_currencies.tolist() == [2]
    fee, = orders.report_fee_counts.tolist()
    # 1,000 lots * .001 units * 100 USD * .0004; charge exactly once.
    expected_fee = Decimal(1000) * Decimal(".001") * Decimal(100) * Decimal(".0004")
    assert expected_fee == Decimal(".04") and fee == int(expected_fee * 100000000)
    committed, = [row for row in native.bar_controller["audit"] if row["status"] == "IOC_COMMITTED"]
    assert committed["order_id"] == int(filled[1]) == int(_rows(orders.order_ids, 6)[0, 0])
    assert committed["actual_fill_lots"] == 1000 and committed["committed_at"] == AT
    assert committed["source_event_id"] == 102 and committed["source_economic_at"] == 3600000000000
    assert (committed["raw_stop_numerator"], committed["raw_take_numerator"],
            committed["level_denominator"]) == (90000, 120000, 10)
    assert _rows(orders.order_quantities, 8).tolist() == [[1000, 1000, 1000, 0, 0, 0, 0, 1000]]
    assert _rows(orders.order_times, 4).tolist() == [[0, AT, AT, AT]]
    assert _rows(orders.order_codes, 6).tolist() == [[0, 1, 1, 4, 0, 0]]
    pkeys = _rows(native.position_posting_keys, 6)
    assert len(pkeys) == 1 and pkeys[0, 2:].tolist() == [AT, AT, 0, 1]
    assert _rows(native.position_posting_lots, 2).tolist() == [[0, 1000]]
    assert _rows(native.position_posting_basis, 2).tolist() == [[0.0, 100.0]]
    assert native.position_basis.tolist() == [100.0]
    postings, changes = _rows(native.posting_metadata, 7), _rows(native.posting_counts, 2)
    matching = [(row, change) for row, change in zip(postings, changes, strict=True)
                if int(row[0]) == int(pkeys[0, 0])]
    assert len(matching) == 1
    row, change = matching[0]
    assert row[1] == pkeys[0, 1] and row[2:].tolist() == [AT, AT, 0, 2, 0]
    assert change.tolist() == [100100000000, 100096000000]
    assert int(change[0] - change[1]) == fee
    assert int(native.last_committed_operation) == int(pkeys[0, 0])
    assert len({int(row[0]) for row in postings} | {int(pkeys[0, 0])}) == native.accepted_operations == 6
    assert native.capital_flows.size == 0 and native.reservation_resources.size == 0
    assert orders.account_report_count == 0 and orders.account_operation_ids.size == 0
    assert orders.business_responses is None and orders.report_frontiers is None
    history = FinancialObservationHistory.from_native(native.observation_history)
    b = history.buffers
    assert not history.complete
    assert b["clocks"][-1].tolist() == [AT] * 4
    assert b["position_lots"][-1] == 1000 and b["position_basis"][-1] == 100.0
    assert b["nav"][-1] == native.nav == 20019.96
    assert np.array_equal(b["account_nav"], b["nav"])
    assert not b["flow_counts"].any()
    assert b["identities"][1:4].tolist() == [[900000032, 121166, 1],
        [900000033, 121166, 2], [900000034, 121166, 3]]
    for index, nav in enumerate(b["nav"]):
        start, end = b["wallet_offsets"][index:index + 2]
        value = Decimal(0)
        for key, counts in zip(b["wallet_keys"][start:end], b["wallet_counts"][start:end], strict=True):
            assert int(key[0]) == 0 and int(key[1]) in (0, 2)
            net = sum(map(int, counts[:3])) + int(counts[5]) - int(counts[3]) - int(counts[4]) - int(counts[6])
            value += Decimal(net) / 100000000 * (Decimal("1.001") if key[1] == 0 else Decimal(1))
        assert value == Decimal(str(nav))
    assert history.buffers["position_value"].tolist() == [0.0, 0.0, 0.0]


def _tree(actual, expected):
    if isinstance(expected, np.ndarray):
        assert actual.dtype == expected.dtype and actual.shape == expected.shape
        assert actual.tobytes() == expected.tobytes() and not actual.flags.writeable
    elif isinstance(expected, Mapping):
        assert set(actual) == set(expected)
        for key in expected:
            _tree(actual[key], expected[key])
    elif type(expected) is NS:
        assert type(actual) is NS and set(vars(actual)) == set(vars(expected))
        for key in vars(expected):
            _tree(getattr(actual, key), getattr(expected, key))
    elif type(expected) in (tuple, list):
        assert len(actual) == len(expected)
        for left, right in zip(actual, expected, strict=True):
            _tree(left, right)
    else:
        assert type(actual) is type(expected) and actual == expected


def test_paid_open_full_shared_packet_and_canonical_summary(tmp_path):
    request = build_request("paid_open")
    digest = request_sha256(request)
    original = golden.result()
    root = tmp_path / "paid-open"
    manifest = output.write_packet(root, original, request_sha256=digest, provenance=golden.PROVENANCE)
    cold = output.read_packet(root, manifest_sha256=manifest["manifest_sha256"], request_sha256=digest)
    assert set(vars(cold.result.native)) == set(output.FINANCIAL_FIELDS)
    _tree(cold.result.native, original.native)
    _tree(cold.result.metadata, original.metadata)
    _tree(cold.result.observation_history.buffers, original.observation_history.buffers)
    _tree(cold.result.observation_history.header, original.observation_history.header)
    assert cold.manifest["provenance"]["kind"] == "synthetic_test"
    assert cold.result.exception is None and cold.result.capture_errors == []
    assert audit_money("paid_open", cold.result.native)["status"] == "PASS_LITERAL_COLD_MONEY"
    _join(cold.result.native)
    restored = NativeFinancialReplayResult(cold.result.native, cold.result.metadata,
        FinancialObservationHistory.from_native(cold.result.native.observation_history))
    assert restored.summary() == original.summary()
    assert original.summary()["orders"]["original_fill_count"] == 1
    assert original.summary()["financial_observations"]["complete"] is False
    assert output.json_report_bytes(original.summary()) == output.json_report_bytes(restored.summary())
    assert output.json_report_bytes(dict(metadata=dict(original.metadata), financial=original.summary()), public=True)
    base = adapt_native_financial_result(request, original.native)
    overridden = {"engine_id", "risk_execution_status"}
    for key in set(base.metadata) - overridden:
        assert original.metadata[key] == base.metadata[key]
    assert original.metadata["order_report_mode"] == request.financial.order_bundle.profile.report_mode
    assert original.metadata["carry_schema"] == 1 and original.metadata["risk_schema"] is None
    assert dict(original.metadata) == metadata_values(request)


def test_source_rosters_and_all_order_masks_are_present():
    value = golden.result()
    native, orders = value.native, value.native.order_execution
    assert set(vars(native)) == set(output.FINANCIAL_FIELDS)
    assert _order_fields() == set(vars(orders))
    assert set(native.bar_controller) == set(output.CONTROLLER_FIELDS)
    for row in native.bar_controller["audit"]:
        assert set(row) == set(output.AUDIT_FIELDS)
    assert set(vars(native.observation_history)) == {name for name, *_ in HISTORY_LAYOUT} | {
        "schema_version", "complete", "issues"}
    assert native.risk_summary is None and native.risk_unit_keys.size == native.risk_unit_values.size == 0
    assert value.metadata["report_frontier_schema"] is None


def _replace(native, path, index, value):
    owner = native
    names = path.split(".")
    for name in names[:-1]:
        owner = getattr(owner, name)
    array = getattr(owner, names[-1]).copy()
    array[index] = value
    setattr(owner, names[-1], array)


@pytest.mark.parametrize("path,index,value", [
    ("balance_counts", 7, 100100000000),
    ("posting_counts", 21, 100100000000),
    ("posting_metadata", 2, 9999999999999),
    ("position_lots", 0, 999),
    ("position_basis", 0, 99.0),
    ("position_posting_lots", 1, 999),
    ("position_posting_keys", 0, 7),
    ("position_posting_keys", 2, 3600000000000),
    ("order_execution.report_fill_delta_lots", 1, 999),
    ("order_execution.report_fill_price_ticks", 1, 9999),
    ("order_execution.report_fee_counts", 0, 0),
    ("order_execution.report_fee_report_ids", 0, 1),
    ("order_execution.report_times", 3, 3600000000000),
    ("order_execution.report_fill_price_valid", 1, False),
    ("order_execution.report_keys_valid", 2, False),
    ("order_execution.order_quantities", 7, 999),
    ("observation_history.nav", -1, 20020.0),
    ("observation_history.clocks", -1, 0),
    ("observation_history.wallet_counts", -7, 100100000000),
])
def test_independent_money_fill_fee_position_and_history_mutations_reject(path, index, value):
    native = golden.result().native
    _replace(native, path, index, value)
    with pytest.raises((AssertionError, ValueError)):
        _join(native)


@pytest.mark.parametrize("patch", [dict(actual_fill_lots=999), dict(committed_at=3600000000000),
    dict(actual_position_lots=999), dict(average_entry=99.0), dict(order_id=123),
    dict(source_economic_at=AT), dict(raw_take_numerator=1)])
def test_controller_financial_join_mutations_reject(patch):
    native = golden.result().native
    native.bar_controller["audit"][-1].update(patch)
    with pytest.raises((AssertionError, ValueError)):
        _join(native)


@pytest.mark.parametrize("field", output.FINANCIAL_FIELDS)
def test_each_missing_financial_getter_rejects(field):
    native = golden.result().native
    delattr(native, field)
    packet = NS(manifest=dict(binding=output.controller_binding("a" * 64),
        provenance=golden.PROVENANCE, complete_output=True),
        result=NS(native=native, metadata={}, exception=None, capture_errors=[]))
    with pytest.raises(ValueError, match="field roster"):
        output.validate_saved(packet, request_sha256="a" * 64)


@pytest.mark.parametrize("field", sorted(_order_fields()))
def test_each_missing_order_getter_rejects(field):
    native = golden.result().native
    delattr(native.order_execution, field)
    with pytest.raises(AssertionError):
        _join(native)


@pytest.mark.parametrize("field", [name for name, *_ in HISTORY_LAYOUT] + [
    "schema_version", "complete", "issues"])
def test_each_missing_history_getter_rejects(field):
    native = golden.result().native
    delattr(native.observation_history, field)
    with pytest.raises(ValueError, match="missing"):
        FinancialObservationHistory.from_native(native.observation_history)


@pytest.mark.parametrize("field", output.CONTROLLER_FIELDS)
def test_each_missing_controller_field_rejects(field):
    controller = deepcopy(golden.result().native.bar_controller)
    del controller[field]
    with pytest.raises(ValueError, match="field roster"):
        output.validate_controller_output(controller)


@pytest.mark.parametrize("field", output.AUDIT_FIELDS)
def test_each_missing_controller_audit_field_rejects(field):
    controller = deepcopy(golden.result().native.bar_controller)
    del controller["audit"][-1][field]
    with pytest.raises(ValueError, match="field roster"):
        output.validate_controller_output(controller)


def test_no_other_control_or_native_certificate_is_claimed():
    with pytest.raises(ValueError, match="only authored paid_open"):
        golden.result("unpaid_open")
    assert golden.PROVENANCE["kind"] == "synthetic_test"
    assert "NOT_OBSERVED_NATIVE" in golden.PROVENANCE["fidelity"]
    assert golden.result().native.observation_history.complete is False
    assert output.static_bounds()["actual_source_certified"] is False
