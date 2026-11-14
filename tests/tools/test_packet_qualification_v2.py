import pytest

from tools.q121_runtime.packet_public import qualification_v2 as p


def test_complete_source_domains_and_retained_forecast():
    from tools.q121_runtime.packet_public import successor_bounds as b, custody_proof as c
    from tools.q121_runtime.packet_public.source_traceback_plan import FUNCTIONS
    names = set(b.SOURCE_FILES) | set(c.SOURCES) | {name for name, _ in FUNCTIONS}
    pins = {name: p.q.digest(p.ROOT/name) for name in names}
    row = p.compose(pins)
    assert row["all_required_gates_pass"] and row["financial_calls"] == 0
    assert len(row["requests"]) == len(row["rows"]) == 15
    assert row["forecast"]["total_bytes"] == 88.5*1024**2
    assert row["forecast"]["total_bytes"] < row["forecast"]["allocation_bytes"]


def test_actual_pytest_subtest_report_type_is_marked_not_the_parent():
    from _pytest.subtests import SubtestReport
    from _pytest.reports import TestReport
    from tools.q121_runtime.packet_public.night_worker import is_subtest_report
    assert is_subtest_report(SubtestReport.__new__(SubtestReport))
    assert not is_subtest_report(TestReport.__new__(TestReport))


def test_cross_role_publisher_must_admit_destination_before_any_write(monkeypatch):
    monkeypatch.setattr(p, "stage_retained", lambda stage: p.ALLOCATIONS[stage][1]*1024**2)
    with pytest.raises(ValueError, match="destination role retained admission N07"):
        p.admit_publication("N07", dict(data="complete"))


def test_unqualified_source_cannot_produce_permission():
    with pytest.raises((ValueError, KeyError)):
        p.compose({})


def test_failed_or_missing_witness_is_not_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "HOME", tmp_path)
    target = tmp_path/"N06/round-01/commands/pure"
    p.save(target/"receipt.json", dict(status="FAIL_RETAINED", kind="source"))
    with pytest.raises(ValueError, match="executed source receipt"):
        p.evidence("N06/round-01/commands/pure", pins={}, tests=p.N06_TESTS)


def test_new_helpers_and_selected_node_invocations_cannot_authorize(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "HOME", tmp_path)
    lane = tmp_path/"N06/round-01"
    target = lane/"commands/pure"
    p.save(target/"receipt.json", dict(status="PASS", kind="source"))
    p.save(lane/"seal.json", dict(pins={}))
    with pytest.raises(ValueError, match="complete tested helper"):
        p.evidence("N06/round-01/commands/pure", pins={"tools/q121_runtime/new.py": "0"}, tests=p.N06_TESTS)
    p.save(target/"intent.json", dict(argv=["python", "-B", "-m", "worker", "pytest", "tests/file.py::one"]))
    with pytest.raises(ValueError, match="unfiltered whole-file"):
        p.evidence("N06/round-01/commands/pure", pins={}, tests=frozenset({"tests/file.py"}))
