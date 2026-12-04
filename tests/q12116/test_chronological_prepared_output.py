"""Retained native facts only: no account, kernel or optimizer execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import pickle
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.backends.native_chronology_prepared_columns import (
    METRIC_COUNTS, METRIC_FLOATS, OUTPUT_SCHEMA, REQUEST_SCHEMA,
)
from quantbt.backends.native_chronology_prepared_output import (
    consume_chronological_output, decode_chronological_request_output_v2,
)
from quantbt.preparation.native_execution import NativePreparedMarket, NativePreparedRequest, NativePreparedTemplate

ID = 2**60 + 7
REQUEST, TEMPLATE, POLICY = "1" * 64, "2" * 64, "3" * 64


def packet(profile="score"):
    payload = dict(schema=OUTPUT_SCHEMA, request_schema=REQUEST_SCHEMA, request_version=2,
        protocol_version=1, output_version=1, request_fingerprint=REQUEST, template_fingerprint=TEMPLATE,
        policy_fingerprint=POLICY, output_profile=profile, audit_complete=None,
        retain_paths=profile != "score", retain_detail=profile == "audit", detail_row_limit=None,
        detail_retention=None, terminal_state_v1=None, chronology=None,
        final_equity=999.96, total_fee=0.04, total_turnover=100.0, total_funding=0.0,
        max_initial_margin=50.0, max_maintenance_margin=0.5, fill_count=1, event_count=2,
        rejected_count=0, canceled_count=0, final_positions=np.array([1.0]),
        liquidated=False, liquidation_bar=-1, liquidation_reason=0)
    payload.update({"native_metric_" + key: 0.0 for key in METRIC_FLOATS})
    payload.update({"native_metric_" + key: payload.get(key, 1) for key in METRIC_COUNTS})
    payload.update(native_metric_contract_version=2, native_metric_return_frequency="daily",
        native_metric_annualization_factor=365.0, native_metric_variance_ddof=1,
        native_metric_zero_variance_policy="return_zero", native_metric_short_run_policy="return_zero",
        native_metric_trade_count_definition="committed_fills", native_metric_zero_base_return_policy="native_skip_zero_base_v1",
        native_metric_liquidated=False, native_metric_final_equity=999.96,
        native_metric_total_fee=0.04, native_metric_turnover=100.0)
    if profile != "score":
        payload.update(equity=np.array([1000.0, 999.96]), positions=np.array([0.0, 1.0]),
            fees=np.array([0.0, 0.04]), turnover=np.array([0.0, 100.0]), funding=np.zeros(2),
            initial_margin=np.array([0.0, 50.0]), maintenance_margin=np.array([0.0, 0.5]))
    if profile == "audit":
        payload.update(audit_complete=True, detail_row_limit=250_000,
            detail_retention=dict(row_limit=250_000, retained_rows=3, dropped_rows=0, truncated=False))
        payload.update({"fill_" + name: np.array(value, dtype=np.int64) for name, value in
            dict(bar=[1], order_id=[ID], symbol=[0], side=[1], order_type=[0], reason=[0], ambiguity=[0]).items()})
        payload.update(fill_qty=np.array([1.0]), fill_price=np.array([100.0]), fill_fee=np.array([0.04]))
        payload.update({"event_" + name: np.array(value, dtype=np.int64) for name, value in
            dict(bar=[1, 1], kind=[0, 4], status=[0, 1], order_id=[ID, ID], target_id=[-1, -1],
                 symbol=[0, 0], reject_code=[0, 0]).items()})
        accept = (0, 0, 0, -1, 0.0, 0, 0, ID, 0, 1, 0, 1.0, 0.0, 0.0, 0, 0, -1, -1, -1, 0, 0, 0, 0.0, 0)
        filled = (1, 0, 0, -1, 0.0, 4, 1, ID, 0, 1, 0, 1.0, 0.0, 0.0, 0, 0, -1, -1, -1, 0, 0, 0, 1.0, 0)
        payload["chronology"] = dict(row_limit=250_000, retained_rows=7, dropped_rows=0, truncated=False,
            bars=((0, (), (), ()), (1,
                ((0, 0, -1, 0.0, 10, 20, 0, 1, 0, 0), (0, 0, -1, 0.0, 10, 20, 1, 2, 0, 1)),
                ((0, 0, 0, ID, -1, True, 0, 0, 0, 1),), (accept, filled))))
    return payload


def decode(payload, **changes):
    options = dict(opening_ns=np.array([0, 10], dtype=np.int64), closing_ns=np.array([10, 20], dtype=np.int64),
        n_symbols=1, request_fingerprint=REQUEST, template_fingerprint=TEMPLATE, policy_fingerprint=POLICY)
    options.update(changes)
    return decode_chronological_request_output_v2(payload, **options)


@pytest.mark.parametrize("profile", ["score", "compact", "audit"])
def test_snapshot_profiles_keep_native_summary_metrics_and_omissions(profile):
    raw = packet(profile); result = decode(raw)
    assert result.schema == OUTPUT_SCHEMA
    assert result.summary.final_equity == 999.96
    assert result.summary.fill_count == 1
    assert result.native_metrics["native_metric_trade_count_definition"] == "committed_fills"
    if profile != "audit":
        assert result.as_dict()["chronology"] is None
    else:
        assert result.as_dict()["audit_complete"]
    assert result.value("final_positions").dtype == np.float64
    with pytest.raises(KeyError): result.value("unavailable-per-bar-counter")


@pytest.mark.parametrize("profile", ["score", "compact", "audit"])
def test_storage_copy_pickle_and_private_export_headers_remain_immutable(profile):
    raw = packet(profile); result = decode(raw)
    raw["final_positions"][0] = 999.0
    for value in (result, deepcopy(result), pickle.loads(pickle.dumps(result))):
        assert value.summary.final_positions.tolist() == [1.0]
        exported = value.as_dict(); exported["final_positions"].dtype = np.int64
        assert value.summary.final_positions.dtype == np.float64
        with pytest.raises(ValueError): value.value("final_positions").setflags(write=True)
        with pytest.raises(FrozenInstanceError): value.n_symbols = 2
    array = dict(result.values)["final_positions"]; array.dtype = np.int64
    with pytest.raises(ValueError, match="header changed"): result.as_dict()
    with pytest.raises(ValueError, match="header changed"): pickle.dumps(result)


@pytest.mark.parametrize("key,value", [
    ("schema", "old"), ("request_schema", "old"), ("request_version", True), ("output_version", 2),
    ("protocol_version", 0), ("request_fingerprint", "4" * 64), ("template_fingerprint", "4" * 64),
    ("policy_fingerprint", "4" * 64), ("output_profile", "unknown"), ("retain_paths", True),
    ("detail_row_limit", 0), ("audit_complete", True), ("final_equity", float("nan")),
    ("total_fee", -1.0), ("fill_count", True), ("native_metric_fill_count", 2),
    ("native_metric_sample_count", False), ("native_metric_trade_count_definition", "closed_trades"),
    ("native_metric_contract_version", 1), ("native_metric_final_equity", 1000.0),
    ("native_metric_variance_ddof", 2), ("liquidated", True),
])
def test_exact_metadata_counter_account_and_policy_guards(key, value):
    raw = packet(); raw[key] = value
    with pytest.raises(ValueError): decode(raw)


@pytest.mark.parametrize("key", ["schema", "final_equity", "final_positions", "native_metric_sharpe", "chronology"])
def test_missing_fields_are_not_filled_with_defaults(key):
    raw = packet(); del raw[key]
    with pytest.raises(ValueError): decode(raw)


def test_unknown_fields_and_dtype_coercions_are_rejected():
    raw = packet(); raw["future_field"] = 1
    with pytest.raises(ValueError): decode(raw)
    raw = packet(); raw["final_positions"] = np.array([1], dtype=np.int64)
    with pytest.raises(ValueError): decode(raw)
    raw = packet("compact"); raw["positions"] = raw["positions"].reshape(2, 1)
    with pytest.raises(ValueError): decode(raw)
    raw = packet("audit"); raw["fill_order_id"] = raw["fill_order_id"].astype(float)
    with pytest.raises(ValueError): decode(raw)


@pytest.mark.parametrize("opening,closing", [
    (np.array([0.0, 10.0]), np.array([10, 20])),
    (np.array([0, 10]), np.array([10.0, 20.0])),
    (np.array([np.iinfo(np.int64).min, 10]), np.array([10, 20])),
    (np.array([0, 9]), np.array([10, 20])),
    (np.array([10, 20]), np.array([10, 20])),
])
def test_calendar_units_nat_and_overlap(opening, closing):
    with pytest.raises(ValueError): decode(packet(), opening_ns=opening, closing_ns=closing)


def test_native_undefined_metrics_and_actual_sample_support_are_not_reinterpreted():
    raw = packet(); raw["native_metric_cagr"] = float("nan")
    raw["native_metric_sample_count"] = 0
    result = decode(raw)
    assert np.isnan(result.native_metrics["native_metric_cagr"])
    assert result.native_metrics["native_metric_sample_count"] == 0
    assert result.native_metrics["native_metric_short_run_policy"] == "return_zero"


def prepared_request(workload="chronological_command_tape_v2"):
    market = NativePreparedMarket(SimpleNamespace(), "market", ("A",), 1, 0, 0)
    core = SimpleNamespace(fingerprint=TEMPLATE, policy_fingerprint=POLICY)
    template = NativePreparedTemplate(core, market, TEMPLATE, 1)
    return NativePreparedRequest(SimpleNamespace(fingerprint=REQUEST), template, REQUEST, workload, 1, "market")


class NativeOutput:
    schema = OUTPUT_SCHEMA
    fingerprint = REQUEST

    def __init__(self, raw): self.raw, self.exports = raw, 0
    def as_dict(self): self.exports += 1; return self.raw


def consume(output, request):
    return consume_chronological_output(output, request, opening_ns=np.array([0, 10]),
        closing_ns=np.array([10, 20]), n_symbols=1)


def test_request_consumer_retains_original_output_on_validation_failure_without_retry():
    output = NativeOutput(packet()); request = prepared_request()
    assert consume(output, request).summary.final_equity == 999.96
    assert output.exports == 1
    output = NativeOutput({**packet(), "schema": "bad"})
    with pytest.raises(ValueError) as caught: consume(output, request)
    assert caught.value.quantbt_committed_native_output is output
    assert caught.value.quantbt_prepared_request is request
    assert output.exports == 1


def test_wrong_request_rejects_before_cold_export():
    output = NativeOutput(packet())
    with pytest.raises(TypeError): consume(output, prepared_request("command_tape_v5"))
    assert output.exports == 0
    output.fingerprint = "5" * 64
    with pytest.raises(ValueError): consume(output, prepared_request())
    assert output.exports == 0
