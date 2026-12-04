"""Hand-built cold projection/plan controls; no actual packets or Figures."""
from copy import deepcopy
from dataclasses import replace
import json
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.viz.domain_types import DomainPanel, DomainSeries, DomainView
from quantbt.viz.domain_views import build_domain_view
from tools.q121_runtime import preset166_inputs as subject
from tools.q121_runtime.visual166_inputs import view_digest


@pytest.fixture(autouse=True)
def no_new_plotting_modules():
    before = {name for name in sys.modules if name == "matplotlib" or name.startswith("matplotlib.")}
    yield
    assert before == {name for name in sys.modules if name == "matplotlib" or name.startswith("matplotlib.")}


def account():
    index = pd.date_range("2025-01-01", periods=3, freq="h")
    return SimpleNamespace(
        equity=pd.Series([19999., 20002., 20001.], index=index), initial_capital=20000.,
        positions=pd.DataFrame({"Position_DEFAULT": [0., 1., .5]}, index=index), symbols=("DEFAULT",),
        fees=pd.Series([1., 0., 0.], index=index), funding=pd.Series([0., 0., 0.], index=index),
        margin=pd.DataFrame({"initial_margin": [0., 100., 50.], "maintenance_margin": [0., 5., 2.5]}, index=index),
        diagnostics=pd.DataFrame({"rejected_orders": [0., 1., 0.]}, index=index), fills=(),
        metadata=dict(engine="close_target_v2", engine_id="close_target_v2",
                      execution_contract={"engine_id": "close_target_v2"}, target_intent_kind="pct_equity_transition",
                      run_config={"reporting_currency": "USD"}))


def replay_view(preset="replay"):
    series = DomainSeries("nav", "Observed NAV", np.array([1, 2, 3]), np.array([1., np.nan, 2.]),
                          "native numeraire", valid=np.array([True, False, True]))
    return DomainView("financial", preset, "auto", (
        DomainPanel("native_history:nav", "Native account NAV", "native numeraire", (series,),
                    facts=(("Source", "hand-built only"),)),), metadata=(("financial_contract", "native_currency_v1"),))


def sources():
    result = account()
    values = {}
    for role in subject.ROLES:
        values[role] = dict(result=object() if role == "replay" else result,
            view=replay_view() if role == "replay" else build_domain_view(result, preset=role), preset=role,
            pins={"hand-built.json": "a"*64}, manifest_sha256="a"*64, source_hashes={"source.py": "b"*64},
            entrypoint_kind="NATIVE_COLD_PUBLIC_METHOD" if role == "replay" else "PUBLIC_CANONICAL_FUNCTION",
            entrypoint=subject.NATIVE_ENTRY if role == "replay" else subject.CANONICAL_ENTRY,
            scope="HAND_BUILT_TEST_NOT_ACTUAL_EVIDENCE")
    return values


@pytest.mark.parametrize("role,count", (("target", 7), ("event", 8), ("reactive", 9)))
def test_exact_projection_census_unavailable_units_and_unchanged_original(role, count):
    result = account()
    before = subject._account_state(result)
    view = build_domain_view(result, preset=role)
    assert subject.validate_account_view(view, result, role)["panels"] == count
    assert subject._account_state(result) == before
    assert view.domain == "account" and dict(view.metadata)["engine_id"] == "close_target_v2"
    assert not hasattr(result, "quick_plot")
    panels = {panel.key: panel for panel in view.panels}
    assert panels["equity"].unit == "account currency (unspecified)"
    for key in ("desired", "fills", "policy"):
        if key in panels:
            assert panels[key].status == "UNAVAILABLE" and panels[key].reason and not panels[key].series


@pytest.mark.parametrize("tamper", ("engine", "contract", "symbol", "financial", "wfo", "fake_method"))
def test_wrong_account_provenance_is_refused(tamper):
    result = account()
    if tamper == "engine": result.metadata["engine_id"] = "event"
    elif tamper == "contract": result.metadata["execution_contract"]["engine_id"] = "other"
    elif tamper == "symbol": result.symbols = ("SYNTHETIC",)
    elif tamper == "financial": result.metadata["financial_contract"] = "native_currency_v1"
    elif tamper == "wfo": result.metadata["walk_forward"] = {}
    else: result.quick_plot = lambda: None
    with pytest.raises(ValueError): subject._require_account(result)


@pytest.mark.parametrize("tamper", ("preset", "scope", "panel", "currency", "absence", "positions"))
def test_projection_tampering_is_refused(tamper):
    result = account()
    view = build_domain_view(result, preset="reactive")
    if tamper == "preset": view = replace(view, preset="event")
    elif tamper == "scope": view = replace(view, scope="full")
    elif tamper == "panel": view = replace(view, panels=view.panels[:-1])
    else:
        panels = list(view.panels)
        key = "equity" if tamper == "currency" else "desired" if tamper == "absence" else "exposure:DEFAULT"
        index = next(i for i, panel in enumerate(panels) if panel.key == key)
        panel = panels[index]
        if tamper == "currency":
            panels[index] = replace(panel, unit="USD", series=tuple(replace(s, unit="USD") for s in panel.series))
        elif tamper == "absence":
            panels[index] = replace(panel, status="AVAILABLE", facts=(("fake", "zero"),))
        else:
            panels[index] = replace(panel, series=(replace(panel.series[0], y=np.array([0., 0., 0.])),))
        view = replace(view, panels=tuple(panels))
    with pytest.raises(ValueError): subject.validate_account_view(view, result, "reactive")


def test_replay_alias_normalizes_only_preset_header():
    portfolio = replay_view("portfolio")
    replay = replace(portfolio, preset="replay")
    assert view_digest(replay) != view_digest(portfolio)
    subject.validate_replay_alias(replay, portfolio)
    for changed in (replace(replay, metadata=(("changed", "identity"),)),
                    replace(replay, panels=(replace(replay.panels[0], facts=(("changed", "fact"),)),))):
        with pytest.raises(ValueError): subject.validate_replay_alias(changed, portfolio)
    series = replay.panels[0].series[0]
    changed = replace(replay, panels=(replace(replay.panels[0], series=(replace(series,
        valid=np.array([True, False, False])),)),))
    with pytest.raises(ValueError): subject.validate_replay_alias(changed, portfolio)


def test_real_paginator_plan_is_complete_stable_and_primitive():
    inputs = sources()
    before = {role: view_digest(value["view"]) for role, value in inputs.items()}
    result = subject.plan(inputs)
    assert result == subject.plan(dict(reversed(tuple(inputs.items()))))
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert len(result["jobs"]) == result["logical_requests"] == 16
    assert result["figure_instances"] == sum(row["pages"] for row in result["jobs"]) <= 128
    ids = [row["id"] for row in result["jobs"]]
    assert [key for batch in result["batches"] for key in batch] == ids
    jobs = {row["id"]: row for row in result["jobs"]}
    for batch in result["batches"]:
        assert sum(jobs[key]["pages"] for key in batch) <= 32
    for row in result["jobs"]:
        source = inputs[row["role"]]
        assert row["entrypoint"] == source["entrypoint"]
        assert row["entrypoint_kind"] == source["entrypoint_kind"]
        assert row["source_manifest_sha256"] == source["manifest_sha256"]
        assert row["source_hashes"] == source["source_hashes"]
        assert row["view_digest"] == before[row["role"]]
    assert before == {role: view_digest(value["view"]) for role, value in inputs.items()}


@pytest.mark.parametrize("count", (0, 9, 33))
def test_page_and_total_caps_refuse_without_truncation(monkeypatch, count):
    from quantbt.viz import domain_layout
    monkeypatch.setattr(domain_layout, "plan_pages", lambda *_: (SimpleNamespace(tiles=()),)*count)
    with pytest.raises(ValueError): subject.plan(sources())


@pytest.mark.parametrize("missing", subject.ROLES)
def test_incomplete_roster_refused(missing):
    inputs = sources()
    del inputs[missing]
    with pytest.raises(ValueError): subject.plan(inputs)


@pytest.mark.parametrize("role", subject.ROLES)
@pytest.mark.parametrize("field", ("entrypoint_kind", "entrypoint"))
def test_plan_refuses_wrong_entrypoint_or_fake_restored_method(role, field):
    inputs = sources()
    inputs[role][field] = "fake_restored_result.quick_plot"
    with pytest.raises(ValueError): subject.plan(inputs)


def test_seal_pins_never_call_quantbt_or_native_loader(monkeypatch, tmp_path):
    from tools.q121_runtime import domains166_inputs as native
    from tools.q121_runtime import apf166_visual_inputs as fields
    root = tmp_path.resolve()
    pin = SimpleNamespace(path=str(root/"account.json"), sha256="a"*64)
    field = SimpleNamespace(pins=(pin,), view_data=account(), role="account", result_type=fields.ACCOUNT_TYPE)
    monkeypatch.setattr(fields, "read_field_input", lambda *args, **kwargs: field)
    monkeypatch.setattr(subject, "_source_hashes", lambda _: {"source.py": "c"*64})
    monkeypatch.setattr(native, "input_pins", lambda _: {"packet.blob": "b"*64})
    monkeypatch.setattr(native, "load", lambda *_: pytest.fail("seal called full native loader"))
    import builtins
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name == "quantbt" or name.startswith("quantbt."):
            raise AssertionError("seal imported quantbt")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    assert subject.input_pins(root) == {"account.json": "a"*64, "packet.blob": "b"*64, "source.py": "c"*64}


def test_load_uses_original_field_adapter_and_shared_wrapper_only(monkeypatch, tmp_path):
    from tools.q121_runtime import domains166_inputs as native
    from tools.q121_runtime import apf166_visual_inputs as fields
    from quantbt.viz import domain_views
    root, result = tmp_path.resolve(), account()
    field = SimpleNamespace(view_data=result, role="account", result_type=fields.ACCOUNT_TYPE,
                            pins=(SimpleNamespace(path=str(root/"account.json"), sha256="a"*64),))
    shared = object()
    reads = []
    def read(path, *, manifest_sha256):
        reads.append((path, manifest_sha256))
        return field
    monkeypatch.setattr(fields, "read_field_input", read)
    monkeypatch.setattr(subject, "_source_hashes", lambda _: {"source.py": "c"*64})
    monkeypatch.setattr(native, "load", lambda _: ({"shared": dict(result=shared, manifest_sha256="b"*64,
        scope="HAND_BUILT_SHARED_WRAPPER")}, {"packet.blob": "b"*64}))
    checks = []
    monkeypatch.setattr(native, "validate_view", lambda view, value: checks.append((view.preset, value)))
    original = domain_views.build_domain_view
    def build(value, *, preset, scope):
        return replay_view(preset) if value is shared else original(value, preset=preset, scope=scope)
    monkeypatch.setattr(domain_views, "build_domain_view", build)
    before = deepcopy(result.metadata), result.positions.copy(deep=True)
    values, pins = subject.load(root)
    relative, sha = fields.ACTUAL_SOURCES["account"]
    assert reads == [(root/relative, sha)]
    assert set(values) == set(subject.ROLES) and len(pins) == 3
    assert all(values[role]["result"] is result for role in subject.ROLES[:3])
    for role in subject.ROLES:
        source = values[role]
        assert {"result", "preset", "manifest_sha256", "scope", "entrypoint_kind"} <= set(source)
        assert source["entrypoint_kind"] == ("NATIVE_COLD_PUBLIC_METHOD" if role == "replay"
                                              else "PUBLIC_CANONICAL_FUNCTION")
        assert source["entrypoint"] == (subject.NATIVE_ENTRY if role == "replay" else subject.CANONICAL_ENTRY)
    assert values["replay"]["result"] is shared and checks == [("portfolio", shared), ("replay", shared)]
    assert result.metadata == before[0]
    pd.testing.assert_frame_equal(result.positions, before[1], check_exact=True)
