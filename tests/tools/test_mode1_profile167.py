"""Cold source/input/custody gates for fixed Mode1 diagnostic accounts."""
import ast
from dataclasses import dataclass
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tools.q121_runtime import mode1_profile167 as model
from tools.q121_runtime import mode1_profile167_lane as lane
from tools.q121_runtime import public15_cases
from tools.q121_runtime.mode1_profile167_guard import FixedBoundaryGuard


def fake_case(*, wrong=False, policy="off", meta=None):
    data = list(range(4096))
    wf = SimpleNamespace(optimization_mode="mode_1_decay", optimization_schedule="global", meta_selection=meta,
        metadata=dict(native_prepared_wfo=policy, use_scalar_trial_scoring=True))
    endpoint, ranges = SimpleNamespace(config=SimpleNamespace(walkforward_config=wf)), {}
    if wrong:
        return SimpleNamespace(call=lambda: data, contract={})
    return SimpleNamespace(call=lambda: (data, endpoint, ranges), contract=dict(original=True))


def test_fixture_reads_original_closure_without_executing(monkeypatch):
    case = fake_case()
    monkeypatch.setattr(public15_cases, "make_case", lambda name: case if name == "wfo_mode1" else None)
    endpoint, data, contract = model.fixture()
    assert len(data) == 4096 and contract == dict(original=True)
    assert endpoint is inspect.getclosurevars(case.call).nonlocals["endpoint"]


@pytest.mark.parametrize("kw", [dict(wrong=True), dict(policy="auto"), dict(meta=object())])
def test_fixture_rejects_wrong_closure_or_route(monkeypatch, kw):
    monkeypatch.setattr(public15_cases, "make_case", lambda name: fake_case(**kw))
    with pytest.raises(ValueError, match="exact Mode1 closure|original global scalar Mode1"):
        model.fixture()


@pytest.mark.parametrize("value", [np.array([1., np.nan, np.inf, -np.inf]),
    pd.Series([1., 2.], index=pd.date_range("2020", periods=2, tz="UTC")),
    pd.DataFrame(dict(a=[1, 2], b=[3., 4.])), np.array([[True, False]])])
def test_wire_retains_numeric_values_and_shape(value):
    out = model.wire(value)
    assert json.loads(json.dumps(out, allow_nan=False)) == out
    if isinstance(value, np.ndarray):
        assert out["shape"] == list(value.shape) and out["dtype"] == value.dtype.str
    else:
        assert out["data"]["shape"] == list(value.shape)


def test_wire_dataclass_and_unknown_type():
    @dataclass
    class Sample:
        data: object
    assert model.wire(Sample(np.int64(7))) == dict(data=7)
    with pytest.raises(TypeError, match="unsupported diagnostic value"):
        model.wire(object())


def test_registered_roles_arms_budget_and_ownership():
    c = lane.Context()
    assert model.PARAMS == dict(amplitude=.4, period=20) and model.ROLES == ("is", "forward", "final")
    assert lane.ORDER == ("pure", "architecture", "stage", "surface-B0", "surface-CURRENT", "profile-B0", "profile-CURRENT", "reconcile")
    assert c.rss_limit("pure") == 512 * 1024**2 and c.rss_limit("profile-B0") == 2 * 1024**3
    assert len(c.roots) == 4 and all(p.is_relative_to(c.lane / "scratch") for p in c.roots)
    with pytest.raises(ValueError, match="registered fixed Mode1"):
        c.command("optimizer")


def test_source_does_not_dispatch_optimizer_or_original_closure():
    tree = ast.parse(inspect.getsource(model))
    calls = [n.func for n in ast.walk(tree) if isinstance(n, ast.Call)]
    assert not any(isinstance(n, ast.Attribute) and n.attr in {"optimize", "create_study", "call", "run"} for n in calls)
    source = inspect.getsource(model.profile_requests)
    assert "observed_result" in source
    assert "_quantbt_prepared_window=prepared.window_for(idx)" in source
    assert "scorer.release_prepared_state()" in source
    assert "prepared.close_witnesses()" in source
    assert 'boundary.counts.get(role) != 1' in source


def test_loaded_origin_finder_is_required_before_fixture():
    body = inspect.getsource(model.profile)
    assert body.index("isolate(context, arm)") < body.index("profile_requests(")
    body = inspect.getsource(model.profile_requests)
    assert body.index("fixture()") < body.index("profile_once(caught_operation)")
    source = inspect.getsource(model.isolate)
    assert "PinnedPackageFinder(selected)" in source and "fresh process required" in source


def test_full_output_and_profile_saved_before_assertion():
    source = inspect.getsource(model.profile_requests)
    assert source.index('role + "-intent.json"') < source.index("profile_once(caught_operation)")
    assert source.index("save_result(out, role, holder)") < source.index('raise ValueError("actual Rust scalar scorer required")')
    assert source.index('role + "-profile.json"') < source.index('raise ValueError("actual Rust scalar scorer required")')


def test_spent_retains_failure_and_never_retries(tmp_path, monkeypatch):
    monkeypatch.setattr(lane, "PRIOR", tmp_path / "old")
    folder = tmp_path / "commands/pure"
    folder.mkdir(parents=True)
    (folder / "entry.json").write_text("{}")
    c = SimpleNamespace(lane=tmp_path)
    with pytest.raises(ValueError, match="nonterminal"):
        lane.spent(c)
    (folder / "receipt.json").write_text(json.dumps(dict(status="FAIL_RETAINED", wall_seconds=1.25)))
    assert lane.spent(c, permit_failure=True) == 1.25
    with pytest.raises(ValueError, match="failure retained"):
        lane.spent(c)


@pytest.mark.parametrize("different", [True, False])
def test_reconcile_preserves_mismatch_before_raising(tmp_path, different):
    # This cold negative uses complete synthetic scalar shapes, not an account.
    for arm in ("B0", "CURRENT"):
        folder = tmp_path / "commands" / ("profile-" + arm)
        folder.mkdir(parents=True)
        for role in model.ROLES:
            if role == "final":
                result = {k: 1 for k in ("equity", "returns", "positions", "fees", "funding", "margin", "initial_capital", "liquidated", "liquidation_bar")}
            else:
                result = dict(final_equity=1, final_positions=[], metrics={}, liquidated=False, liquidation_bar=-1)
            if different and arm == "CURRENT" and role == "is": result["final_equity"] = 2
            model.save_result(folder, role, dict(result=result, metrics={}))
    (tmp_path / "commands/reconcile").mkdir()
    if different:
        with pytest.raises(ValueError, match="economic divergence"):
            model.reconcile(SimpleNamespace(lane=tmp_path))
    else:
        assert model.reconcile(SimpleNamespace(lane=tmp_path)) == 0
    receipt = json.loads((tmp_path / "commands/reconcile/result.json").read_bytes())
    assert receipt["status"] == ("FAIL_RETAINED" if different else "PASS")
    assert receipt["pairs"][0]["exact_economic_parity"] is not different


def test_loaded_members_rejects_unpinned_package(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "quantbt.fake", SimpleNamespace(__file__=str(Path(__file__).resolve())))
    with pytest.raises(ValueError, match="selected-arm member drift"):
        model.loaded_members(dict(files={}))


def test_complete_packet_roundtrip_uses_array_codec(tmp_path):
    value = dict(equity=pd.Series([100., 101.], index=pd.date_range("2020", periods=2, tz="UTC")),
        metrics=dict(profit_factor=float("inf")), quantities=np.array([1, 2], dtype=np.int64))
    model.save_result(tmp_path, "is", value)
    assert model.read_result(tmp_path / "is-result.json") == model.wire(value)
    assert (tmp_path / "is-result.json").stat().st_size < 256 * 1024
    with pytest.raises(FileExistsError): model.save_result(tmp_path, "is", value)


class FakeCache:
    def __init__(self, execute): self.execute = execute
    def direct_target_request(self): return SimpleNamespace(core=SimpleNamespace(execute_typed=self.execute))


def _fake_target(cache):
    request = cache.direct_target_request()
    return request.core.execute_typed()


def test_boundary_guard_coexists_with_profiler_and_debits_before_dispatch(tmp_path):
    seen = []
    def execute():
        assert (tmp_path / "is-boundary-attempt.json").is_file()
        seen.append(1)
    guard = FixedBoundaryGuard(_fake_target, tmp_path, cache_class=FakeCache)
    with guard:
        with guard.account("is"):
            model.profile_once(lambda: _fake_target(FakeCache(execute)))
    assert guard.counts == {"is": 1} and seen == [1]
    assert json.loads((tmp_path / "boundary.json").read_bytes())["denials"] == []


@pytest.mark.parametrize("repeat", [False, True])
def test_boundary_guard_denies_extra_or_setup_dispatch(tmp_path, repeat):
    seen = []
    cache = FakeCache(lambda: seen.append(1))
    guard = FixedBoundaryGuard(_fake_target, tmp_path, cache_class=FakeCache)
    with pytest.raises(RuntimeError, match="boundary denial retained"):
        with guard:
            if repeat:
                with guard.account("is"):
                    _fake_target(cache)
                    for _ in range(2):
                        with pytest.raises(RuntimeError, match="account dispatch denied"):
                            _fake_target(cache)
            else:
                for _ in range(3):
                    with pytest.raises(RuntimeError, match="account dispatch denied"):
                        _fake_target(cache)
    assert seen == ([1] if repeat else [])


def test_boundary_guard_denies_optimizer_before_work(tmp_path):
    owner = SimpleNamespace(optimize=lambda: pytest.fail("must not execute"))
    with pytest.raises(RuntimeError, match="boundary denial retained"):
        with FixedBoundaryGuard(_fake_target, tmp_path, cache_class=FakeCache, optimizer_owners=((owner, "optimize"),)):
            for _ in range(3):
                with pytest.raises(RuntimeError, match="optimizer dispatch denied"):
                    owner.optimize()


def test_direct_worker_requires_live_admission(tmp_path):
    with pytest.raises(ValueError, match="live Mode1 worker admission"):
        lane.worker_admission(SimpleNamespace(lane=tmp_path), "profile-B0")


def test_sealed_manifest_not_fresh_inventory_is_authority():
    source = inspect.getsource(lane.stage)
    assert 'verify(context)["pins"]' in source
    assert 'files(ROOT / "src/quantbt")' in source
    assert 'files={**sealed_source, **current_files}' in source


@pytest.mark.parametrize("kind", ["extra", "missing", "changed"])
def test_package_inventory_rejects_unsealed_code(kind):
    pins = {"src/quantbt/a.py": "a", "src/quantbt_engine.egg-info/PKG-INFO": "ignored"}
    actual = {str(lane.ROOT / "src/quantbt/a.py"): "a"}
    assert lane.package_source(pins, actual) == actual
    if kind == "extra": actual[str(lane.ROOT / "src/quantbt/new.py")] = "new"
    elif kind == "missing": actual.clear()
    else: actual[str(lane.ROOT / "src/quantbt/a.py")] = "changed"
    with pytest.raises(ValueError, match="inventory additions/deletions"):
        lane.package_source(pins, actual)
