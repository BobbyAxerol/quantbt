"""Source-only retained-native projections: no execution or rendering imports."""

from copy import deepcopy
from dataclasses import FrozenInstanceError
import pickle
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
from quantbt.viz.domain_financial_history import financial_history_panels
from quantbt.viz.domain_views import build_domain_view


PRESETS = ("arbitrage", "portfolio", "replay")
BUCKETS = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")
NATIVE_DTYPES = {
    "clocks": "int64", "identities": "uint64", "kinds": "uint8",
    "nav": "float64", "valid": "bool", "account_offsets": "int64",
    "account_ids": "uint32", "account_nav": "float64", "account_valid": "bool",
    "wallet_offsets": "int64", "wallet_keys": "uint32", "wallet_counts": "int64",
    "position_offsets": "int64", "position_keys": "uint32", "position_lots": "int64",
    "position_basis": "float64", "position_value": "float64", "position_valid": "bool",
    "price_offsets": "int64", "price_keys": "uint32", "price_clocks": "int64",
    "price_revisions": "uint64", "price_values": "float64", "flow_counts": "uint64",
}
OFFSETS = ("account_offsets", "wallet_offsets", "position_offsets", "price_offsets")
MATRICES = ("clocks", "identities", "wallet_keys", "wallet_counts", "position_keys",
            "price_keys", "price_clocks")


def _buffers():
    values = {
        "clocks": [[10, 10, 10, 10], [10, 10, 10, 10], [20, 20, 20, 20]],
        "identities": [[0, 0, 0], [(1 << 63) + 7, 9, (1 << 64) - 1], [0, 0, 0]],
        "kinds": [0, 1, 5], "nav": [100., np.nan, 95.], "valid": [True, False, True],
        "account_offsets": [0, 1, 2, 3], "account_ids": [0, 0, 0],
        "account_nav": [100., np.nan, 95.], "account_valid": [True, False, True],
        "wallet_offsets": [0, 1, 2, 3], "wallet_keys": [[0, 0], [0, 0], [0, 0]],
        "wallet_counts": [[100, 2, 3, 4, 5, 6, 7], [97, 12, 13, 14, 15, 16, 17],
                          [95, 22, 23, 24, 25, 26, 27]],
        "position_offsets": [0, 1, 2, 2], "position_keys": [[0, 0], [0, 0]],
        "position_lots": [1, -2], "position_basis": [8., 9.],
        "position_value": [8., np.nan], "position_valid": [True, False],
        "price_offsets": [0, 0, 0, 0], "price_keys": np.empty((0, 2)),
        "price_clocks": np.empty((0, 3)), "price_revisions": [], "price_values": [],
        "flow_counts": [0, 1, 1],
    }
    return {name: np.array(values[name], dtype=dtype) for name, dtype in NATIVE_DTYPES.items()}


def _history(*, complete=True, buffers=None, header=None):
    if header is None:
        header = {"schema_version": 1, "complete": complete,
                  "issues": ((), ("MissingMark(0)",), ())}
    return FinancialObservationHistory(buffers=_buffers() if buffers is None else buffers, header=header)


def _empty_history():
    buffers = _buffers()
    for name, array in buffers.items():
        buffers[name] = (np.zeros(1, dtype=array.dtype) if name in OFFSETS
                         else np.empty((0,) + array.shape[1:], dtype=array.dtype))
    return _history(buffers=buffers, header={"schema_version": 1, "complete": True, "issues": ()})


def _forbidden(*args, **kwargs):
    raise AssertionError("retained history projection must not call summary, full_report or an engine")


def _native_snapshot():
    return SimpleNamespace(
        nav=95., collateral_adjusted_value=90., status="VALUED",
        lifecycle_status="OUTSTANDING_OR_CENSORED", carry_visited=0,
        carry_shortfalls=0, carry_rejected=0, carry_outstanding=(),
        balance_keys=np.empty(0, dtype=np.uint32), balance_counts=np.empty(0, dtype=np.int64),
        position_keys=np.empty(0, dtype=np.uint32), position_lots=np.empty(0, dtype=np.int64),
        order_execution=None, output=None,
    )


def _metadata():
    return {"financial_contract": "native_currency_v1", "reporting_numeraire": "currency:0",
            "valuation_asof_ns": 20, "retention": "compact"}


def _result(history):
    return SimpleNamespace(native=_native_snapshot(), metadata=_metadata(), observation_history=history,
                           summary=_forbidden, full_report=_forbidden)


def _panels(result):
    panels = financial_history_panels(result)
    assert isinstance(panels, (tuple, list))
    assert len({panel.key for panel in panels}) == len(panels)
    return {panel.key: panel for panel in panels}


def _panel(view, key):
    return next(panel for panel in view.panels if panel.key == key)


def _wallet_series(panel):
    series = {item.key.rsplit(":", 1)[-1]: item for item in panel.series}
    assert set(series) == set(BUCKETS)
    assert len(panel.series) == 7
    return series


def _buffer_state(history):
    return {name: (id(array), array.dtype.str, array.shape, array.strides,
                   array.flags.writeable, array.tobytes()) for name, array in history.buffers.items()}


def _panel_state(panels):
    return tuple((panel.key, panel.title, panel.unit, panel.status, panel.reason, panel.facts,
                  tuple((item.key, item.label, item.unit, item.role, item.kind, item.clock,
                         item.labels, item.projected, item.entity,
                         tuple((array.dtype.str, array.shape, array.tobytes())
                               for array in (item.x, item.y, item.valid))) for item in panel.series))
                 for panel in panels)


def _assert_sealed(array):
    assert not array.flags.writeable
    with pytest.raises(ValueError):
        array.setflags(write=True)
    if array.size:
        with pytest.raises(ValueError):
            array.flat[0] = 0


def _pickle_roundtrip(value):
    return pickle.loads(pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL))


@pytest.mark.parametrize("complete", (True, False))
def test_validation_is_read_only_and_does_not_require_complete_capture(complete):
    history = _history(complete=complete)
    before, header = _buffer_state(history), dict(history.header)
    for _ in range(2):
        assert history.validate_native_schema() == 3
        assert _buffer_state(history) == before
        assert dict(history.header) == header
    for name, dtype in NATIVE_DTYPES.items():
        assert history.buffers[name].dtype == np.dtype(dtype)
        _assert_sealed(history.buffers[name])
    assert history.buffers["identities"][1].tolist() == [(1 << 63) + 7, 9, (1 << 64) - 1]


@pytest.mark.parametrize("name", tuple(NATIVE_DTYPES))
def test_validation_rejects_each_missing_native_buffer(name):
    buffers = _buffers()
    del buffers[name]
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


def test_validation_rejects_extra_native_buffers_instead_of_silently_ignoring_them():
    buffers = _buffers()
    buffers["invented_returns"] = np.zeros(3, dtype=np.float64)
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("name", tuple(NATIVE_DTYPES))
def test_validation_rejects_wrong_dtype_without_coercion(name):
    buffers = _buffers()
    buffers[name] = buffers[name].astype("float32")
    history = _history(buffers=buffers)
    before = _buffer_state(history)
    with pytest.raises((TypeError, ValueError)):
        history.validate_native_schema()
    assert _buffer_state(history) == before


@pytest.mark.parametrize("name", tuple(NATIVE_DTYPES))
def test_validation_rejects_wrong_native_buffer_length(name):
    buffers = _buffers()
    buffers[name] = np.append(buffers[name].reshape(-1), np.zeros(1, dtype=buffers[name].dtype))
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("name", MATRICES)
def test_validation_rejects_flattened_shaped_history_even_when_element_count_matches(name):
    buffers = _buffers()
    buffers[name] = buffers[name].reshape(-1)
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("name", OFFSETS)
@pytest.mark.parametrize("fault", ("start", "negative", "end", "order"))
def test_validation_rejects_bad_child_offsets(name, fault):
    buffers = _buffers()
    offsets = buffers[name]
    if fault == "start":
        offsets[0] = 1
    elif fault == "negative":
        offsets[1] = -1
    elif fault == "end":
        offsets[-1] += 1
    else:
        # Empty prices need real child rows to isolate a descending in-range offset.
        if name == "price_offsets":
            buffers["price_keys"] = np.array([[0, 0], [1, 0]], dtype=np.uint32)
            buffers["price_clocks"] = np.array([[10, 10, 0], [10, 10, 0]], dtype=np.int64)
            buffers["price_revisions"] = np.array([0, 1], dtype=np.uint64)
            buffers["price_values"] = np.array([1., 8.], dtype=np.float64)
            offsets[-1] = 2
        offsets[1], offsets[2] = offsets[-1], 0
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("row,column,value", (
    (1, 0, 9), (1, 1, 11), (1, 2, 11), (1, 3, 9), (0, 1, 9), (2, 1, 19),
))
def test_validation_rejects_retrograde_ineligible_or_unequal_boundary_clocks(row, column, value):
    buffers = _buffers()
    buffers["clocks"][row, column] = value
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


def test_validation_keeps_valid_event_latency_clocks_instead_of_requiring_client_receipt():
    buffers = _buffers()
    buffers["clocks"][1] = [10, 8, 9, 12]
    history = _history(buffers=buffers)
    before = _buffer_state(history)
    assert history.validate_native_schema() == 3
    assert _buffer_state(history) == before
    np.testing.assert_array_equal(history.buffers["clocks"][1], [10, 8, 9, 12])


@pytest.mark.parametrize("kind", (0, 4, 5))
def test_validation_requires_zero_identities_for_every_boundary_kind(kind):
    buffers = _buffers()
    buffers["kinds"][0] = kind
    buffers["identities"][0, 0] = 1
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


def test_validation_rejects_unknown_observation_kind():
    buffers = _buffers()
    buffers["kinds"][1] = 6
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("field,mask", (
    ("nav", "valid"), ("account_nav", "account_valid"), ("position_value", "position_valid"),
))
@pytest.mark.parametrize("fault", ("finite_invalid", "nan_valid", "inf_valid", "mask_mismatch"))
def test_validation_requires_nan_invalidity_and_finite_valid_values(field, mask, fault):
    buffers = _buffers()
    if fault == "finite_invalid":
        buffers[field][1] = 0.
    elif fault == "nan_valid":
        buffers[field][0] = np.nan
    elif fault == "inf_valid":
        buffers[field][0] = np.inf
    else:
        buffers[mask][1] = True
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("value", (np.nan, np.inf, -np.inf))
def test_validation_rejects_nonfinite_position_basis(value):
    buffers = _buffers()
    buffers["position_basis"][0] = value
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("fault", ("kind", "age", "nan", "inf"))
def test_validation_checks_retained_price_witness_codes_age_and_finiteness(fault):
    buffers = _buffers()
    buffers["price_offsets"] = np.array([0, 1, 1, 1], dtype=np.int64)
    buffers["price_keys"] = np.array([[0, 0]], dtype=np.uint32)
    buffers["price_clocks"] = np.array([[10, 10, 0]], dtype=np.int64)
    buffers["price_revisions"] = np.array([(1 << 63) + 1], dtype=np.uint64)
    buffers["price_values"] = np.array([1.], dtype=np.float64)
    if fault == "kind":
        buffers["price_keys"][0, 0] = 2
    elif fault == "age":
        buffers["price_clocks"][0, 2] = -1
    else:
        buffers["price_values"][0] = np.nan if fault == "nan" else np.inf
    with pytest.raises((TypeError, ValueError)):
        _history(buffers=buffers).validate_native_schema()


@pytest.mark.parametrize("field,value", (
    ("schema_version", True), ("schema_version", 2), ("complete", 1),
    ("issues", "missing"), ("issues", ((), ())),
    ("issues", ((), "MissingMark(0)", ())), ("issues", ((), (17,), ())),
))
def test_validation_rejects_malformed_native_header_and_issue_rows(field, value):
    header = {"schema_version": 1, "complete": True, "issues": ((), (), ())}
    header[field] = value
    with pytest.raises((TypeError, ValueError)):
        _history(header=header).validate_native_schema()


@pytest.mark.parametrize("field", ("schema_version", "complete", "issues"))
def test_validation_requires_each_native_header_field(field):
    header = {"schema_version": 1, "complete": True, "issues": ((), (), ())}
    del header[field]
    with pytest.raises((TypeError, ValueError)):
        _history(header=header).validate_native_schema()


def test_validation_accepts_empty_history_without_inventing_a_snapshot():
    history = _empty_history()
    before = _buffer_state(history)
    assert history.validate_native_schema() == 0
    assert _buffer_state(history) == before


def test_history_panels_preserve_nav_mask_duplicate_clocks_wallet_buckets_and_signed_lots():
    history = _history()
    before = _buffer_state(history)
    panels = _panels(_result(history))
    assert {"native_history:nav", "native_history:scope", "native_history:wallet:0:0",
            "native_history:position:0:0"} <= panels.keys()
    nav = panels["native_history:nav"]
    assert len(nav.series) == 1
    np.testing.assert_array_equal(nav.series[0].x, [10, 10, 20])
    np.testing.assert_array_equal(nav.series[0].y, [100., np.nan, 95.])
    np.testing.assert_array_equal(nav.series[0].valid, [True, False, True])
    assert nav.status == "PARTIAL" and nav.reason
    assert panels["native_history:scope"].facts
    assert any("MissingMark(0)" in value for _, value in panels["native_history:scope"].facts)
    wallet = _wallet_series(panels["native_history:wallet:0:0"])
    for index, bucket in enumerate(BUCKETS):
        series = wallet[bucket]
        np.testing.assert_array_equal(series.x, [10, 10, 20])
        np.testing.assert_array_equal(series.y, history.buffers["wallet_counts"][:, index])
        assert series.valid.all() and not series.projected
    position = panels["native_history:position:0:0"]
    assert len(position.series) == 1
    np.testing.assert_array_equal(position.series[0].x, [10, 10])
    np.testing.assert_array_equal(position.series[0].y, [1, -2])
    assert position.series[0].valid.all()
    assert _buffer_state(history) == before


@pytest.mark.parametrize("value", (0., -194.))
def test_valid_flat_zero_or_negative_nav_and_retained_zero_wallets_are_not_missing(value):
    buffers = _buffers()
    for field, mask in (("nav", "valid"), ("account_nav", "account_valid")):
        buffers[field][:] = value
        buffers[mask][:] = True
    buffers["wallet_counts"][:] = 0
    history = _history(buffers=buffers, header={"schema_version": 1, "complete": True,
                                               "issues": ((), (), ())})
    panels = _panels(_result(history))
    nav = panels["native_history:nav"]
    assert nav.status == "AVAILABLE"
    np.testing.assert_array_equal(nav.series[0].x, [10, 10, 20])
    np.testing.assert_array_equal(nav.series[0].y, [value, value, value])
    assert nav.series[0].valid.all()
    wallet = panels["native_history:wallet:0:0"]
    assert wallet.status == "AVAILABLE"
    for series in _wallet_series(wallet).values():
        np.testing.assert_array_equal(series.y, [0, 0, 0])
        assert series.valid.all()


def test_all_invalid_native_nav_is_unavailable_not_a_zero_path():
    buffers = _buffers()
    for field, mask in (("nav", "valid"), ("account_nav", "account_valid")):
        buffers[field][:] = np.nan
        buffers[mask][:] = False
    history = _history(buffers=buffers)
    assert history.validate_native_schema() == 3
    nav = _panels(_result(history))["native_history:nav"]
    assert nav.status == "UNAVAILABLE" and nav.reason and not nav.series


def test_sparse_wallet_rows_and_multicurrency_multiaccount_units_are_not_summed_or_zero_filled():
    buffers = _buffers()
    buffers["wallet_offsets"] = np.array([0, 2, 3, 4], dtype=np.int64)
    buffers["wallet_keys"] = np.array([[0, 0], [0, 1], [0, 1], [1, 0]], dtype=np.uint32)
    buffers["wallet_counts"] = np.array([[10] * 7, [20] * 7, [30] * 7, [40] * 7], dtype=np.int64)
    buffers["position_offsets"] = np.array([0, 1, 2, 3], dtype=np.int64)
    buffers["position_keys"] = np.array([[0, 0], [0, 1], [1, 0]], dtype=np.uint32)
    buffers["position_lots"] = np.array([1, -2, 3], dtype=np.int64)
    buffers["position_basis"] = np.array([8., 9., 10.], dtype=np.float64)
    buffers["position_value"] = np.array([8., np.nan, 30.], dtype=np.float64)
    buffers["position_valid"] = np.array([True, False, True], dtype=np.bool_)
    result = _result(_history(buffers=buffers))
    result.metadata.update(unit_mapping_status="QUALIFIED_EFFECTIVE_ASOF",
                           currency_units=((0, ".01", "nearest"), (1, ".001", "nearest")),
                           instrument_units=((0, 0, ".1", "1", "spot", "positive"),
                                             (1, 1, ".5", "1", "spot", "positive")))
    panels = _panels(result)
    wallets = {key: value for key, value in panels.items() if key.startswith("native_history:wallet:")}
    assert set(wallets) == {"native_history:wallet:0:0", "native_history:wallet:0:1",
                            "native_history:wallet:1:0"}
    for key, times, values in (("0:0", [10], [10]), ("0:1", [10, 10], [20, 30]),
                               ("1:0", [20], [40])):
        wallet = wallets["native_history:wallet:" + key]
        for series in _wallet_series(wallet).values():
            np.testing.assert_array_equal(series.x, times)
            np.testing.assert_array_equal(series.y, values)
        assert "raw" in wallet.unit.lower() and "count" in wallet.unit.lower()
    assert wallets["native_history:wallet:0:0"].unit != wallets["native_history:wallet:0:1"].unit
    positions = {key: value for key, value in panels.items() if key.startswith("native_history:position:")}
    assert set(positions) == {"native_history:position:0:0", "native_history:position:0:1",
                              "native_history:position:1:0"}
    for key, time, value in (("0:0", 10, 1), ("0:1", 10, -2), ("1:0", 20, 3)):
        position = positions["native_history:position:" + key]
        assert len(position.series) == 1
        np.testing.assert_array_equal(position.series[0].x, [time])
        np.testing.assert_array_equal(position.series[0].y, [value])
        assert "raw" in position.unit.lower() and "lot" in position.unit.lower()
    assert positions["native_history:position:0:0"].unit != positions["native_history:position:0:1"].unit


@pytest.mark.parametrize("field,key", (("wallet_counts", "native_history:wallet:0:0"),
                                       ("position_lots", "native_history:position:0:0")))
@pytest.mark.parametrize("value", (2**53 + 1, -(2**53 + 1)))
def test_unsafe_raw_integers_are_exact_facts_not_rounded_float_series(field, key, value):
    buffers = _buffers()
    buffers[field].flat[0] = value
    panel = _panels(_result(_history(buffers=buffers)))[key]
    assert not panel.series
    assert any(str(value) in fact for pair in panel.facts for fact in pair)
    assert str(float(value)) != str(value)


@pytest.mark.parametrize("field,key", (("wallet_counts", "native_history:wallet:0:0"),
                                       ("position_lots", "native_history:position:0:0")))
@pytest.mark.parametrize("value", (2**53, -(2**53)))
def test_exact_float_integer_boundary_is_still_a_retained_series(field, key, value):
    buffers = _buffers()
    buffers[field].flat[0] = value
    panel = _panels(_result(_history(buffers=buffers)))[key]
    assert panel.series
    assert panel.series[0].y[0] == value
    assert int(panel.series[0].y[0]) == value


def test_incomplete_capture_stays_partial_with_a_reason_even_when_every_value_is_valid():
    buffers = _buffers()
    for field, mask in (("nav", "valid"), ("account_nav", "account_valid"),
                        ("position_value", "position_valid")):
        buffers[field][1] = 90.
        buffers[mask][:] = True
    history = _history(complete=False, buffers=buffers,
                       header={"schema_version": 1, "complete": False, "issues": ((), (), ())})
    assert history.validate_native_schema() == 3
    panels = _panels(_result(history))
    for key in ("native_history:nav", "native_history:wallet:0:0",
                "native_history:position:0:0"):
        assert panels[key].status == "PARTIAL"
        assert panels[key].reason
    assert any("False" in value for _, value in panels["native_history:scope"].facts)
    np.testing.assert_array_equal(panels["native_history:nav"].series[0].valid, [True, True, True])


@pytest.mark.parametrize("missing", ("none", "attribute", "empty"))
def test_missing_or_empty_history_is_explicitly_unavailable(missing):
    result = _result(_empty_history() if missing == "empty" else None)
    if missing == "attribute":
        del result.observation_history
    panels = _panels(result)
    assert "native_history:nav" in panels
    assert panels["native_history:nav"].status == "UNAVAILABLE"
    assert panels["native_history:nav"].reason
    assert all(not panel.series for panel in panels.values())
    assert all(panel.reason for panel in panels.values() if panel.status == "UNAVAILABLE")


@pytest.mark.parametrize("preset", PRESETS)
def test_explicit_native_history_dispatch_never_calls_summary_or_invents_performance(preset):
    result = _result(_history())
    before = _buffer_state(result.observation_history)
    view = build_domain_view(result, preset=preset)
    assert view.preset == preset and view.domain == "financial"
    np.testing.assert_array_equal(_panel(view, "native_history:nav").series[0].y, [100., np.nan, 95.])
    keys = {panel.key for panel in view.panels}
    assert {"native_history:scope", "native_history:wallet:0:0", "native_history:position:0:0"} <= keys
    for panel in view.panels:
        if any(token in panel.key.lower() for token in ("return", "twr", "drawdown", "pnl")):
            assert panel.status == "UNAVAILABLE" and not panel.series
    assert _buffer_state(result.observation_history) == before


@pytest.mark.parametrize("preset", PRESETS)
@pytest.mark.parametrize("missing", ("none", "empty"))
def test_combined_dispatch_keeps_missing_history_unavailable_without_legacy_summary(preset, missing):
    result = _result(_empty_history() if missing == "empty" else None)
    view = build_domain_view(result, preset=preset)
    nav = _panel(view, "native_history:nav")
    assert nav.status == "UNAVAILABLE" and nav.reason and not nav.series


@pytest.mark.parametrize("preset", PRESETS)
def test_missing_package_output_remains_unavailable_in_combined_view(preset):
    view = build_domain_view(_result(_history()), preset=preset)
    completion = [panel for panel in view.panels if any(
        token in (panel.key + " " + panel.title).lower() for token in ("package", "completion"))]
    assert completion
    assert all(panel.status == "UNAVAILABLE" and panel.reason and not panel.series for panel in completion)


@pytest.mark.parametrize("preset", (None, "financial"))
def test_default_and_financial_presets_keep_exact_old_terminal_snapshot(preset):
    result = _result(None)
    result.summary = lambda: {
        "nav": 95., "collateral_adjusted_value": 90., "financial_status": "VALUED",
        "lifecycle_status": "OUTSTANDING_OR_CENSORED",
        "performance_status": "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
    }
    kwargs = {} if preset is None else {"preset": preset}
    old = build_domain_view(result, **kwargs)
    result.observation_history = _history(complete=False)
    current = build_domain_view(result, **kwargs)
    assert _panel_state(current.panels) == _panel_state(old.panels)
    assert (current.domain, current.preset, current.scope, current.metadata, current.warnings) == (
        old.domain, old.preset, old.scope, old.metadata, old.warnings)
    assert not any(panel.key.startswith("native_history:") for panel in current.panels)
    assert dict(_panel(current, "financial").facts)["nav"] == "95.0"
    assert not _panel(current, "financial").series
    assert _panel(current, "twr").status == "UNAVAILABLE"


@pytest.mark.parametrize("scope", ("test", "oos"))
@pytest.mark.parametrize("preset", PRESETS)
def test_native_history_does_not_claim_an_unretained_test_or_oos_scope(preset, scope):
    with pytest.raises(ValueError):
        build_domain_view(_result(_history()), preset=preset, scope=scope)


@pytest.mark.parametrize("transform", (deepcopy, _pickle_roundtrip), ids=("deepcopy", "pickle"))
def test_native_history_roundtrips_reseal_exact_schema_and_header(transform):
    original = _history(complete=False)
    restored = transform(original)
    assert restored.validate_native_schema() == 3
    assert dict(restored.header) == dict(original.header)
    for name, array in restored.buffers.items():
        assert array.dtype == original.buffers[name].dtype
        assert array.shape == original.buffers[name].shape
        assert array.tobytes() == original.buffers[name].tobytes()
        _assert_sealed(array)
    with pytest.raises(TypeError):
        restored.header["complete"] = True
    with pytest.raises(TypeError):
        restored.buffers["nav"] = np.zeros(3)
    with pytest.raises(FrozenInstanceError):
        restored.header = {}


@pytest.mark.parametrize("transform", (deepcopy, _pickle_roundtrip), ids=("deepcopy", "pickle"))
@pytest.mark.parametrize("preset", PRESETS)
def test_all_combined_history_views_are_immutable_through_copy_and_pickle(preset, transform):
    history = _history()
    before = _buffer_state(history)
    view = build_domain_view(_result(history), preset=preset)
    restored = transform(view)
    assert _panel_state(restored.panels) == _panel_state(view.panels)
    assert (restored.domain, restored.preset, restored.scope, restored.metadata, restored.warnings) == (
        view.domain, view.preset, view.scope, view.metadata, view.warnings)
    restored.validate_snapshot()
    for panel in restored.panels:
        with pytest.raises(FrozenInstanceError):
            panel.status = "AVAILABLE"
        for series in panel.series:
            for array in (series.x, series.y, series.valid):
                _assert_sealed(array)
            with pytest.raises(FrozenInstanceError):
                series.unit = "invented"
    with pytest.raises(FrozenInstanceError):
        restored.scope = "oos"
    assert _buffer_state(history) == before


@pytest.mark.parametrize("preset", PRESETS)
def test_public_native_financial_result_supports_the_same_cold_history_view(monkeypatch, preset):
    history = _history()
    result = NativeFinancialReplayResult(native=_native_snapshot(), metadata=_metadata(), observation_history=history)
    monkeypatch.setattr(NativeFinancialReplayResult, "summary", _forbidden)
    view = build_domain_view(result, preset=preset)
    assert result.observation_history is history
    np.testing.assert_array_equal(_panel(view, "native_history:nav").series[0].x, [10, 10, 20])
    np.testing.assert_array_equal(_panel(view, "native_history:nav").series[0].valid, [True, False, True])


@pytest.mark.parametrize("preset", (None, "financial") + PRESETS)
def test_public_quick_plot_forwards_to_shared_api_without_allocating_a_figure(monkeypatch, preset):
    from quantbt.viz import domain_api

    result = NativeFinancialReplayResult(native=_native_snapshot(), metadata=_metadata(),
                                         observation_history=_history())
    sentinel, calls = object(), []

    def plot_domain_result(value, **kwargs):
        calls.append((value, kwargs))
        return sentinel

    monkeypatch.setattr(domain_api, "plot_domain_result", plot_domain_result)
    monkeypatch.setattr(NativeFinancialReplayResult, "summary", _forbidden)
    assert result.quick_plot(theme="light", figsize=(11, 7), scope="full", view="domain",
                             preset=preset, export=None) is sentinel
    assert len(calls) == 1 and calls[0][0] is result
    assert calls[0][1] == {"view": "domain", "preset": preset, "export": None,
                           "theme": "light", "figsize": (11, 7), "scope": "full"}
