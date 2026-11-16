"""No-finance role/window/binding controls for the new dense witness only."""
from types import SimpleNamespace

import pytest

from . import carry167_dense_roles as roles


@pytest.mark.parametrize("name,retention", [("dense-score", "score"), ("dense-audit", "audit")])
def test_exact_resource_witness_and_730_day_clock(name, retention):
    value = roles.specification(name)
    assert value == dict(case=name, params=dict(funding_lookback=3, entry_bps=0.5), retention=retention,
        fold=16, window="IS", financial_invocations=1, optimizer_proposals=0)
    value["params"]["entry_bps"] = 2.0
    assert roles.PARAMS == dict(funding_lookback=3, entry_bps=0.5)
    assert roles.CLOSING - roles.OPENING == 730 * 86_400_000_000_000
    roles.check_projection(name, dict(opening_at_ns=roles.OPENING, closing_at_ns=roles.CLOSING,
        daily_endpoints=730, retention=retention))


@pytest.mark.parametrize("change", ["opening", "closing", "days", "retention", "bool", "name"])
def test_wrong_windows_or_unregistered_cases_reject_before_finance(change):
    value = dict(opening_at_ns=roles.OPENING, closing_at_ns=roles.CLOSING,
        daily_endpoints=730, retention="score")
    name = "dense-score"
    if change == "opening": value["opening_at_ns"] -= 1
    elif change == "closing": value["closing_at_ns"] += 1
    elif change == "days": value["daily_endpoints"] = 729
    elif change == "retention": value["retention"] = "audit"
    elif change == "bool": value["daily_endpoints"] = True
    else: name = "early-score"
    with pytest.raises(ValueError): roles.check_projection(name, value)


@pytest.mark.parametrize("fail", [False, True])
def test_research_role_binding_restores_original_without_replacing_executor(fail):
    sentinel = object()
    module = SimpleNamespace(roles=roles.original, execute=sentinel)
    try:
        with roles.bound_executor(module) as bound:
            assert bound is module and bound.execute is sentinel
            assert bound.roles.specification("dense-score")["fold"] == 16
            assert bound.roles.validate_score is roles.original.validate_score
            assert bound.roles.parity_payload is roles.original.parity_payload
            if fail: raise LookupError("authored failure")
    except LookupError:
        assert fail
    assert module.roles is roles.original and module.execute is sentinel


def test_nested_or_foreign_dependency_binding_is_rejected():
    module = SimpleNamespace(roles=object())
    with pytest.raises(ValueError):
        with roles.bound_executor(module): pytest.fail("foreign dependency accepted")


def test_resource_guard_does_not_subtract_separate_scratch_scan(monkeypatch, tmp_path):
    from . import carry167_dense_runner as runner
    context = SimpleNamespace(lane=tmp_path / "lane")
    def allocation(roots, **_):
        if roots == (context.lane / "scratch",): return 8192
        if roots == (context.lane,): return 16384
        return 32768
    monkeypatch.setattr(runner.source_lane, "retained_allocation", allocation)
    monkeypatch.setattr(runner.os, "statvfs", lambda _:SimpleNamespace(
        f_bavail=20*1024**3, f_frsize=1, f_favail=100000))
    state = runner.resources(context)
    assert state["scratch_bytes"] == 8192 and state["retained_bytes"] == 16384


def test_global_resource_snapshot_avoids_unrelated_lane_rescan(monkeypatch, tmp_path):
    from . import carry167_dense_runner as runner
    context = SimpleNamespace(lane=tmp_path / "lane")
    context.lane.mkdir()
    (context.lane / "seal.json").write_bytes(b"{}")
    def allocation(roots, **kwargs):
        assert not kwargs, "sealed other-tree snapshot must not be rescanned per poll"
        if roots == (context.lane / "scratch",): return 8192
        assert roots == (context.lane,)
        return 16384
    monkeypatch.setattr(runner.source_lane, "retained_allocation", allocation)
    monkeypatch.setattr(runner, "read", lambda _:dict(global_other_retained_bytes=32768, prior_lane_retained_bytes=1024))
    monkeypatch.setattr(runner.os, "statvfs", lambda _:SimpleNamespace(
        f_bavail=20*1024**3, f_frsize=1, f_favail=100000))
    state = runner.resources(context)
    assert state["global_retained_bytes"] == 49152 and state["combined_retained_bytes"] == 17408


@pytest.mark.parametrize("change,expected", [
    ("valid", "PASS"), ("timeout", "FAIL_RETAINED"), ("negative", "FAIL_RETAINED"),
    ("nan", "FAIL_RETAINED"), ("boolean", "FAIL_RETAINED"),
    ("source", "FAIL_RETAINED"), ("inner", "FAIL_RETAINED"), ("deadline", "FAIL_RETAINED"),
])
def test_complete_command_verdict_never_promotes_inner_failure_or_excess_time(change, expected):
    from . import carry167_dense_runner as runner
    inner, elapsed, now = dict(status="PASS", source_unchanged=True), 119.0, runner.DEADLINE-1
    if change == "timeout": elapsed = 120.0
    elif change == "negative": elapsed = -1.0
    elif change == "nan": elapsed = float("nan")
    elif change == "boolean": elapsed = True
    elif change == "source": inner["source_unchanged"] = False
    elif change == "inner": inner["status"] = "FAIL_RETAINED"
    elif change == "deadline": now = runner.DEADLINE
    assert runner.complete_verdict(inner, elapsed, 120, now=now)[0] == expected
