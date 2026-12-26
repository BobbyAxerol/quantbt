"""Prospective cold input/schema/page tests; main owns execution admission."""
import base64
from copy import deepcopy
import gzip
import json

import numpy as np
import pytest

from tools.q121_runtime import apf166_visual_inputs as cold
from tools.q121_runtime.campaign164_store import json_bytes, write_file


def _save(path, value):
    raw = json_bytes(value)
    write_file(path.parent, path.name, raw)
    return cold.digest(raw)


def _array(values, dtype="<f8"):
    array = np.asarray(values, dtype=dtype)
    raw = array.tobytes()
    return dict(dtype=array.dtype.str, dtype_description=[["", array.dtype.str]], shape=list(array.shape),
        order="C", bytes_base64=base64.b64encode(raw).decode("ascii"), sha256=cold.digest(raw))


def _index(values=("2025-01-01T00:00:00+00:00", "2025-01-02T00:00:00+00:00")):
    return dict(type="DatetimeIndex", names=[None], dtype="datetime64[ns, UTC]", data=dict(
        dtype="|O", dtype_description=[["", "|O"]], shape=[len(values)],
        items=[dict(type="Timestamp", iso8601=value) for value in values]))


def _account_packet(path, *, change_manifest=None, change_fields=None):
    index = _index()
    series = dict(type="Series", name="equity", index=index, dtype="float64", data=_array([100., 98.]))
    columns = dict(type="Index", names=[None], dtype="object", data=dict(dtype="|O", shape=[1], items=["A"]))
    frame = dict(type="DataFrame", index=index, columns=columns, dtypes=["float64"], data=[_array([1., 1.])])
    values = {key: [] for key in cold.ACCOUNT_FIELDS}
    values.update(equity=series, returns=deepcopy(series), closes=deepcopy(frame), positions=deepcopy(frame),
        fees=deepcopy(series), funding=deepcopy(series), diagnostics=deepcopy(frame), margin=deepcopy(frame),
        initial_capital=100., leverage=1., liquidated=False, liquidation_bar=-1, symbols=["A"],
        metadata={"data_signature": {"shape": [2, 1]}, "reporting_numeraire": "USD"})
    if change_fields:
        change_fields(values)
    manifest = dict(result_type=cold.ACCOUNT_TYPE, fields={}, errors={}, status="FULL_OUTPUT_RETAINED")
    for index, (key, value) in enumerate(sorted(values.items())):
        name = f"{index:03d}.json"
        sha = _save(path.parent / name, dict(field=key, value=value))
        manifest["fields"][key] = dict(path=name, sha256=sha)
    if change_manifest:
        change_manifest(manifest)
    return _save(path, manifest)


def _wfo_graph():
    counter = 0

    def node(kind, value):
        nonlocal counter
        result = {"$id": str(counter), "type": kind, "value": value}
        counter += 1
        return result

    def sequence(items):
        return node("builtins.list", dict(items=items))

    def mapping(value):
        return node("builtins.dict", dict(items=list(map(list, value.items()))))

    def index(values):
        return node("pandas.core.indexes.base.Index", dict(dtype="object", names=sequence([None]),
            data=node("numpy.ndarray", dict(dtype="|O", shape=[len(values)], items=values))))

    table = node("pandas.core.frame.DataFrame", dict(index=index([0, 1]), columns=index([
        "fold_id", "candidate_is_metric", "candidate_oos_metric", "candidate_decay", "selected_params"]),
        dtypes=["int64", "float64", "float64", "float64", "object"], extension_metadata=[None] * 5,
        attrs=mapping({}), data=[node("numpy.ndarray", _array([0, 1], "<i8")),
            node("numpy.ndarray", _array([1., 2.])), node("numpy.ndarray", _array([.4, -.3])),
            node("numpy.ndarray", _array([.6, 2.3])), node("numpy.ndarray", dict(dtype="|O", shape=[2],
                items=[mapping({"period": 13}), mapping({"period": 24})]))]))
    metadata = mapping({"walk_forward": mapping({"fold_selection_table": table,
        "causality_claim": "strict_fold_local_retraining"})})
    fields = dict.fromkeys(cold.WFO_FIELDS)
    fields["metadata"] = metadata
    return node("quantbt.core.types.BacktestResult", fields)


def _wfo_packet(path, *, graph=None, change_manifest=None, packed_transform=None, raw_override=None):
    raw = json.dumps(_wfo_graph() if graph is None else graph, separators=(",", ":"), allow_nan=False).encode()
    if raw_override is not None:
        raw = raw_override
    packed = gzip.compress(raw, mtime=0)
    if packed_transform:
        packed = packed_transform(packed)
    write_file(path.parent, "public.json.gz", packed)
    manifest = dict(path="public.json.gz", sha256=cold.digest(packed), raw_sha256=cold.digest(raw),
        raw_bytes=len(raw), packed_bytes=len(packed), readback_bytes_verified=True, status="FULL_OUTPUT_RETAINED")
    if change_manifest:
        change_manifest(manifest)
    return _save(path, manifest)


def _calendar_packet(path, values):
    fields = {}
    for index, (name, value) in enumerate(values.items()):
        member = path.parent / f"{index:03d}.json"
        sha = _save(member, dict(field=name, value=value))
        fields[name] = dict(path=member.name, sha256=sha)
    manifest = dict(result_type=cold.FINANCIAL_TYPE, fields=fields, errors={}, status="FULL_OUTPUT_RETAINED")
    return _save(path, manifest)


@pytest.fixture
def calendar_fields(tmp_path):
    order_fields = dict(schema_version=1, profile_revision=1, order_count=1, command_count=1,
        report_count=1, original_fill_count=1, correction_count=0, rejected_count=0, reports_available=False)
    orders = dict(native_type="_quantbt_native.OrderExecutionOutputCore", native_fields=order_fields,
        native_capture_errors={})
    native = dict(schema_version=1, nav=110., collateral_adjusted_value=110., status="COMPLETE",
        lifecycle_status="OPEN", carry_visited=1, carry_shortfalls=0, carry_rejected=0, carry_outstanding=[],
        balance_keys=_array([[0, 0]], "<i8"), balance_counts=_array([[100, 0, 0, 0, 0, 0, 0]], "<i8"),
        position_keys=_array([[0, 0]], "<i8"), position_lots=_array([1], "<i8"), valuation_issues=[],
        order_execution=orders, product_status=[], product_profile_metadata=_array([], "<i8"),
        product_profile_strike=_array([]), product_risk_valid=_array([True], "|b1"), product_risk_as_of=1,
        product_risk_event_id=7, product_risk_base_nav=110., product_pending_claims=_array([], "<i8"),
        product_risk_metadata=_array([[0, 1, 0]], "<i8"), product_risk_values=_array([[110., 0.]]),
        product_scenario_ids=_array([], "<i8"), product_scenario_values=_array([]),
        product_scenario_valid=_array([], "|b1"), product_basis_keys=_array([], "<i8"), product_trade_basis=_array([]))
    values = dict(metadata=dict(financial_contract="native_currency_v1", family="calendar_spread",
        family_schema=1, product_schema=1, order_schema=1, performance_status="UNAVAILABLE", instrument_units=[]),
        native=dict(native_type="_quantbt_native.FinancialReplayOutputCore", native_fields=native,
            native_capture_errors={}), observation_history=None)
    path = tmp_path / "baseline" / "manifest.json"
    source = cold.read_field_input(path, manifest_sha256=_calendar_packet(path, values))
    assert source.role == "financial" and source.view_data is not None and not source.unavailable_roles
    assert source.view_data.summary()["product_risk_values"] == [[110., 0.]]
    assert source.view_data.native.balance_counts.tolist() == [[100, 0, 0, 0, 0, 0, 0]]
    return values


def _panel(view, key):
    return next(panel for panel in view.panels if panel.key == key)


def test_actual_pinned_account_calendar_and_populated_wfo_inputs():
    account, financial, wfo = cold.read_actual_inputs()
    assert [len(item.pins) for item in (account, financial, wfo)] == [18, 4, 2]
    assert account.result_type == cold.ACCOUNT_TYPE
    assert financial.result_type == cold.FINANCIAL_TYPE
    assert len(account.view_data.equity) == 128
    assert financial.retained["fields"]["observation_history"] is None
    assert wfo.retained["manifest"]["raw_bytes"] == 178711
    table = wfo.view_data.metadata["walk_forward"]["fold_selection_table"]
    assert table.shape == (2, 19)
    assert list(table["fold_id"]) == [0, 1]
    assert list(table["selected_params"]) == [{"period": 13}, {"period": 24}]
    view = cold.build_input_view(wfo)
    for name in ("candidate_is_metric", "candidate_oos_metric", "candidate_decay"):
        series = _panel(view, name).series[0]
        np.testing.assert_array_equal(series.y, table[name].to_numpy())
        assert not series.y.flags.writeable
        with pytest.raises(ValueError):
            series.y.setflags(write=True)
    assert _panel(view, "rq").status == _panel(view, "scope_account").status == "UNAVAILABLE"
    account_view = cold.build_input_view(account)
    np.testing.assert_array_equal(_panel(account_view, "equity").series[0].y, account.view_data.equity)
    financial_view = cold.build_input_view(financial)
    assert _panel(financial_view, "twr").status == "UNAVAILABLE"
    assert not any(panel.key == "equity" for panel in financial_view.panels)
    assert _panel(financial_view, "financial").facts[0] == ("nav", str(financial.view_data.native.nav))
    for array in (financial.view_data.native.balance_counts, financial.view_data.native.position_lots):
        assert not array.flags.writeable
        with pytest.raises(ValueError):
            array.setflags(write=True)
    requests = tuple(cold.VisualRequest(item.role, item.role, item) for item in (account, financial, wfo))
    plan = cold.plan_visual_inputs(requests)
    assert plan.figure_count == sum(len(row.pages) for row in plan.rows)
    assert plan.export_count == 3 * plan.figure_count
    assert plan.figure_count > 24 and not plan.within_figure_limit
    assert plan.all_inputs_available
    assert all(len(row.pages) > 1 for row in plan.rows if row.request.role == "financial")
    assert len(cold.plan_visual_inputs((requests[0],), canvases=((1400, 900),), themes=("light",)).rows[0].pages) == 1
    historical_size = cold.plan_visual_inputs((requests[1],), canvases=((1400, 900),), themes=("light",))
    assert historical_size.figure_count == 10
    for row in plan.rows:
        if row.request.role != "financial":
            continue
        for panel in row.view.panels:
            if panel.series or not panel.facts:
                continue
            for ordinal, (key, value) in enumerate(panel.facts):
                fragments = [fact for page in row.pages for tile in page.tiles if tile.source_key == panel.key
                    for fact in tile.facts if fact.index == ordinal]
                assert "".join(fact.key_fragment for fact in fragments) == key
                assert "".join(fact.value_fragment for fact in fragments) == value


def test_verified_fixture_keeps_arrays_and_shape_metadata_without_coercion(tmp_path):
    path = tmp_path / "manifest.json"
    sha = _account_packet(path)
    source = cold.read_field_input(path, manifest_sha256=sha)
    assert source.view_data.metadata["data_signature"]["shape"] == (2, 1)
    array = source.view_data.equity.to_numpy(copy=False)
    assert not array.flags.writeable
    with pytest.raises(ValueError):
        array.setflags(write=True)
    with pytest.raises(TypeError):
        source.retained["fields"]["metadata"]["new"] = 1
    alias = cold.build_input_view(source, preset="portfolio")
    assert alias.domain == "account" and alias.preset == "portfolio"
    assert _panel(alias, "portfolio_pnl").status == "UNAVAILABLE"


@pytest.mark.parametrize("mutate", [
    lambda m: m.pop("result_type"),
    lambda m: m.update(result_type="untrusted.BacktestResultV2"),
    lambda m: m.update(status="FAIL_RETAINED"),
    lambda m: m.update(errors={"equity": "producer failed"}),
    lambda m: m["fields"].pop("equity"),
    lambda m: m["fields"]["equity"].update(sha256="0" * 64),
    lambda m: m["fields"]["equity"].update(path="../outside.json"),
    lambda m: m["fields"]["equity"].update(path="sub/member.json"),
    lambda m: m["fields"]["equity"].update(path="/tmp/outside.json"),
    lambda m: m["fields"]["equity"].update(path="missing.json"),
    lambda m: m["fields"].update(equity=dict(m["fields"]["fees"])),
], ids=["missing-type", "foreign-type", "failed-status", "capture-error", "missing-field", "member-hash",
        "traversal", "nested-member", "external-member", "missing-member", "duplicate-member"])
def test_field_manifest_negatives(tmp_path, mutate):
    path = tmp_path / "manifest.json"
    sha = _account_packet(path, change_manifest=mutate)
    with pytest.raises(ValueError):
        cold.read_field_input(path, manifest_sha256=sha)


@pytest.mark.parametrize("location", ("manifest", "member", "parent"))
def test_symlinks_never_followed(tmp_path, location):
    root = tmp_path / "real"
    root.mkdir()
    path = root / "manifest.json"
    sha = _account_packet(path)
    if location == "manifest":
        link = root / "linked.json"
        link.symlink_to(path)
        path = link
    elif location == "member":
        # Rename only the temporary synthetic member, never retained inputs.
        member = root / "000.json"
        target = root / "moved.json"
        member.rename(target)
        member.symlink_to(target)
    else:
        link = tmp_path / "linked"
        link.symlink_to(root, target_is_directory=True)
        path = link / "manifest.json"
    with pytest.raises(ValueError):
        cold.read_field_input(path, manifest_sha256=sha)


def test_manifest_pin_envelope_and_read_bounds(tmp_path, monkeypatch):
    path = tmp_path / "manifest.json"
    sha = _account_packet(path)
    with pytest.raises(ValueError, match="hash mismatch"):
        cold.read_field_input(path, manifest_sha256="0" * 64)
    monkeypatch.setattr(cold, "MAX_MEMBER", 32)
    with pytest.raises(ValueError, match="size budget"):
        cold.read_field_input(path, manifest_sha256=sha)
    monkeypatch.setattr(cold, "MAX_MEMBER", 256 * 1024)
    monkeypatch.setattr(cold, "MAX_TOTAL", 6000)
    with pytest.raises(ValueError):
        cold.read_field_input(path, manifest_sha256=sha)


def test_hashed_wrong_field_envelope_rejected(tmp_path):
    path = tmp_path / "manifest.json"
    replacement = tmp_path / "wrong.json"
    replacement_sha = _save(replacement, dict(field="not_equity", value=None))
    sha = _account_packet(path, change_manifest=lambda m: m["fields"].update(
        equity=dict(path=replacement.name, sha256=replacement_sha)))
    with pytest.raises(ValueError, match="envelope schema"):
        cold.read_field_input(path, manifest_sha256=sha)


@pytest.mark.parametrize("raw", (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}',
    b'{"x":' + b'[' * 70 + b'0' + b']' * 70 + b'}'))
def test_strict_json_rejects_duplicate_nonfinite_and_deep_values(raw):
    assert len(raw) < cold.MAX_MANIFEST
    with pytest.raises(ValueError):
        cold._json(raw)


@pytest.mark.parametrize("mutate", [
    lambda fields: fields["equity"].update(dtype="int64"),
    lambda fields: fields["equity"]["data"].update(sha256="0" * 64),
    lambda fields: fields["equity"]["data"].update(shape=[65537]),
    lambda fields: fields["equity"]["data"].update(dtype="|O"),
    lambda fields: fields["equity"]["data"].pop("dtype_description"),
    lambda fields: fields["equity"]["index"].update(dtype="datetime64[ms]"),
    lambda fields: fields["equity"].update(type="untrusted.Series"),
], ids=["declared-int-buffer-float", "array-hash", "array-bound", "object-bytes", "missing-array-schema",
        "clock-schema", "foreign-table-type"])
def test_field_data_schema_negatives(tmp_path, mutate):
    path = tmp_path / "manifest.json"
    sha = _account_packet(path, change_fields=mutate)
    with pytest.raises(ValueError):
        cold.read_field_input(path, manifest_sha256=sha)


def test_fractional_float_buffer_is_not_silently_cast_to_integer(tmp_path):
    path = tmp_path / "manifest.json"

    def mutate(fields):
        fields["equity"].update(dtype="int64", data=_array([100.5, 98.25]))
    sha = _account_packet(path, change_fields=mutate)
    with pytest.raises(ValueError, match="dtype disagrees"):
        cold.read_field_input(path, manifest_sha256=sha)


@pytest.mark.parametrize("mutate, reason", [
    (lambda values: values["metadata"].pop("product_schema"), "calendar family/product/order schema mismatch"),
    (lambda values: values["metadata"].update(order_schema=2), "calendar family/product/order schema mismatch"),
    (lambda values: values["metadata"].update(financial_contract="untrusted"), "financial schema mismatch"),
    (lambda values: values["native"].update(native_type="untrusted.NativeResult"), "native snapshot schema"),
    (lambda values: values["native"]["native_fields"].update(schema_version=2), "financial schema mismatch"),
    (lambda values: values["native"]["native_fields"].pop("balance_counts"), "missing financial snapshot fields"),
    (lambda values: values["native"]["native_fields"].pop("product_risk_valid"), "missing financial snapshot fields"),
    (lambda values: values["native"]["native_fields"].update(balance_counts=_array([], "<i8")),
        "financial snapshot array alignment"),
], ids=["missing-product-schema", "order-schema", "contract-schema", "foreign-native-type", "native-schema",
        "missing-balance-buffer", "missing-product-mask", "balance-alignment"])
def test_verified_synthetic_calendar_rejects_missing_or_mismatched_schema(tmp_path, calendar_fields, mutate, reason):
    path = tmp_path / "manifest.json"
    mutate(calendar_fields)
    sha = _calendar_packet(path, calendar_fields)
    with pytest.raises(ValueError, match=reason):
        cold.read_field_input(path, manifest_sha256=sha)


def test_unsupported_calendar_role_is_unavailable_without_dropping_original_fields(tmp_path, calendar_fields):
    path = tmp_path / "manifest.json"
    calendar_fields["metadata"]["risk_schema"] = 1
    sha = _calendar_packet(path, calendar_fields)
    source = cold.read_field_input(path, manifest_sha256=sha)
    assert source.view_data is None
    assert set(source.retained["fields"]) == {"metadata", "native", "observation_history"}
    assert "risk_schema" in source.unavailable_roles[0][1]
    plan = cold.plan_visual_inputs((cold.VisualRequest("financial", "financial", source),))
    assert plan.figure_count == 0 and not plan.all_inputs_available


@pytest.mark.parametrize("mutate", [
    lambda m: m.pop("raw_sha256"),
    lambda m: m.update(raw_bytes=cold.MAX_WFO_RAW + 1),
    lambda m: m.update(raw_bytes=m["raw_bytes"] - 1),
    lambda m: m.update(packed_bytes=m["packed_bytes"] + 1),
    lambda m: m.update(raw_sha256="0" * 64),
    lambda m: m.update(sha256="0" * 64),
    lambda m: m.update(readback_bytes_verified=False),
    lambda m: m.update(path="../public.json.gz"),
], ids=["missing-schema", "raw-bound", "raw-size", "packed-size", "raw-hash", "packed-hash",
        "failed-readback", "traversal"])
def test_wfo_manifest_negatives(tmp_path, mutate):
    path = tmp_path / "manifest.json"
    sha = _wfo_packet(path, change_manifest=mutate)
    with pytest.raises(ValueError):
        cold.read_wfo_input(path, manifest_sha256=sha)


@pytest.mark.parametrize("transform", (lambda b: b[:-4], lambda b: b + b"trailing",
    lambda b: b + gzip.compress(b"{}", mtime=0), lambda b: b"not gzip"))
def test_wfo_gzip_must_be_complete_single_bounded_member(tmp_path, transform):
    path = tmp_path / "manifest.json"
    sha = _wfo_packet(path, packed_transform=transform)
    with pytest.raises(ValueError):
        cold.read_wfo_input(path, manifest_sha256=sha)


def test_compressed_wfo_expansion_is_bounded_before_json_decode(tmp_path):
    path = tmp_path / "manifest.json"
    sha = _wfo_packet(path, raw_override=b"x" * (cold.MAX_WFO_RAW + 1),
        change_manifest=lambda m: m.update(raw_bytes=100))
    with pytest.raises(ValueError, match="gzip.*size mismatch"):
        cold.read_wfo_input(path, manifest_sha256=sha)


@pytest.mark.parametrize("mutation", ("root-type", "root-field", "dangling", "duplicate-id", "foreign-type"))
def test_hashed_wfo_graph_schema_negatives(tmp_path, mutation):
    graph = _wfo_graph()
    if mutation == "root-type":
        graph["type"] = "untrusted.Result"
    elif mutation == "root-field":
        graph["value"].pop("positions")
    elif mutation == "dangling":
        graph["value"]["equity"] = {"$ref": "99999"}
    elif mutation == "duplicate-id":
        graph["value"]["equity"] = dict(graph)
        graph["value"]["equity"]["value"] = {}
    else:
        graph["value"]["equity"] = {"$id": "99999", "type": "untrusted.Loader", "value": {}}
    path = tmp_path / "manifest.json"
    sha = _wfo_packet(path, graph=graph)
    with pytest.raises(ValueError):
        cold.read_wfo_input(path, manifest_sha256=sha)


def test_missing_wfo_selection_is_explicit_not_fake_populated(tmp_path):
    graph = _wfo_graph()
    metadata = graph["value"]["metadata"]["value"]["items"]
    metadata[0][1]["value"]["items"] = []
    path = tmp_path / "manifest.json"
    sha = _wfo_packet(path, graph=graph)
    source = cold.read_wfo_input(path, manifest_sha256=sha)
    assert "fold_selection_table" in dict(source.unavailable_roles)
    assert source.view_data is None
    with pytest.raises(ValueError, match="role unavailable"):
        cold.build_input_view(source)
    plan = cold.plan_visual_inputs((cold.VisualRequest("wfo", "wfo", source),))
    assert plan.figure_count == 0 and not plan.all_inputs_available
    assert all(row.status == "ROLE_UNAVAILABLE" and "fold_selection_table" in row.reason for row in plan.rows)


def test_missing_actual_roles_keep_roster_without_allocating_fake_figures(tmp_path):
    path = tmp_path / "manifest.json"
    source = cold.read_field_input(path, manifest_sha256=_account_packet(path))
    request = cold.VisualRequest("account", "account", source)
    missing = cold.VisualRequest("intrabar", "intrabar", None, "Retained counters only; actual arrays missing")
    plan = cold.plan_visual_inputs((request, missing), canvases=((1440, 1000),), themes=("light",), figure_limit=1)
    assert len(plan.rows) == 2 and plan.figure_count == 1
    assert plan.within_figure_limit and not plan.all_inputs_available
    assert plan.rows[1].status == "INPUT_MISSING" and plan.rows[1].pages == ()
    assert "arrays missing" in plan.rows[1].reason


@pytest.mark.parametrize("role", tuple(cold.ACTUAL_SOURCES))
def test_relocated_archive_only_rebinds_a_sealed_sibling(role, tmp_path):
    relative, digest = cold.ACTUAL_SOURCES[role]
    manifest = tmp_path / "new" / relative
    member = (tmp_path / "former" / relative).with_name("field.json")
    pin = cold.InputPin(str(manifest), 1, digest)
    assert cold._retained_member(pin, str(member)) == manifest.parent / member.name
    wrong_digest = cold.InputPin(str(manifest), 1, "0" * 64)
    wrong_packet = cold.InputPin(str(tmp_path / manifest.name), 1, digest)
    for changed, ref in (
        (wrong_digest, str(member)),
        (wrong_packet, str(member)),
        (pin, str(member.parent.parent / member.name)),
        (pin, str(member.parent / ".." / member.parent.name / member.name)),
        (pin, str(member.parent / "nested" / member.name)),
    ):
        with pytest.raises(ValueError):
            cold._retained_member(changed, ref)
