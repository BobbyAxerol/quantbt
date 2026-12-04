"""Small authored metadata/source gates, not an optimizer or financial study."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.q121_runtime.joint166_full_inputs import isolated_packages
isolated_packages(Path(__file__).resolve().parents[2])

from tools.q121_runtime.carry167_study_archive import StudyArchive, Limits, iter_records
from tools.q121_runtime.carry167_study_provenance import StudySink
from tools.q121_runtime.wfo163_study_archive import restore_chunk
from .carry167_whole_metadata_fixture import capture_view, work_shape, SCOPE


@pytest.mark.parametrize("proposals,observers,selected,external", [(0, 0, 1, 0), (2, 1, 1, 4), (4, 2, 3, 2)])
def test_typed_shape_keeps_aliases_disjoint_units_and_exact_census(proposals, observers, selected, external):
    shape = work_shape(proposals=proposals, observers=observers, selected=selected, external=external)
    meta = shape.work.metadata()
    assert len(shape.lineage.logical_tasks) == 2 * proposals + observers + selected + 1 + external
    assert len(shape.source.records) == 2 * (proposals + observers + selected) + 1 + external
    assert meta["coverage_complete"] and meta["counters_available"]
    assert meta["generation_dispatches"] == proposals + observers + selected
    assert meta["native_invocations"] == proposals + observers + selected + 1 + external
    assert meta["counters"]["fills"]["value"] == 3 * meta["native_invocations"]
    assert meta["counters"]["commands"]["value"] == 7 * meta["native_invocations"]
    assert not meta["full_study_qualified"]
    assert meta["work_units"][0]["counters"][0]["source"] != "AUTHENTICATED_NATIVE"


@pytest.mark.parametrize("closed,unavailable", [(False, False), (True, True), (False, True)])
def test_open_or_missing_evidence_remains_unavailable_not_zero(closed, unavailable):
    shape = work_shape(proposals=2, observers=1, selected=1, external=0,
        capture_closed=closed, unavailable=unavailable)
    meta = shape.work.metadata()
    assert not meta["coverage_complete"] and not meta["counters_available"]
    assert meta["reasons"]
    assert all(c["status"] == "UNAVAILABLE" and c["value"] is None for c in meta["counters"].values())
    if unavailable:
        assert all(r["native_work"] is None and not r["capture_complete"] for r in meta["financial_records"])
        assert len(meta["counters"]["fills"]["missing_invocations"]) == shape.population["accounts"]


@pytest.mark.parametrize("overrides", [dict(proposals=True), dict(proposals=3585), dict(observers=505),
    dict(selected=0), dict(selected=29), dict(external=5), dict(capture_closed=1), dict(unavailable=None)])
def test_fixture_rejects_foreign_or_unbounded_population(overrides):
    with pytest.raises(ValueError, match="bounded authored"):
        work_shape(**overrides)


@pytest.mark.parametrize("unavailable", [False, True])
def test_original_sink_archive_exhaustively_retains_small_whole_work(tmp_path, unavailable):
    shape = work_shape(proposals=2, observers=1, selected=1, external=4, unavailable=unavailable)
    limits = Limits(max_bytes=4 * 1024**2, max_object_bytes=2 * 1024**2, max_records=1024)
    writer = StudyArchive(tmp_path / "store", binding=dict(scope=SCOPE), limits=limits)
    sink = StudySink(writer, page_rows=2)
    ledger = sink.export_work(capture_view(shape), require_complete=not unavailable)
    manifest = writer.finalize(expected_chunks=dict(sink.chunks))
    rows, records = {}, 0
    for item in iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=limits):
        records += 1
        if item["kind"] == "table_chunk":
            chunk = restore_chunk(item["decoded"])
            rows.setdefault(chunk.table_name, []).extend(chunk.to_records())
    assert records == manifest["record_count"] and manifest["account_intents"] == 0
    assert rows["actual_work_work_units"] == ledger["work_units"]
    assert rows["actual_lineage_logical_tasks"] == shape.lineage.metadata()["logical_tasks"]
    summary = {r["key"]:r["payload"] for r in rows["actual_work_summaries"]}
    assert summary["lineage"]["financial_windows"] == shape.lineage.metadata()["financial_windows"]
    assert summary["work"]["counters"] == ledger["counters"]
    assert summary["work"]["coverage_complete"] is not unavailable


def test_require_complete_does_not_turn_unavailable_prefix_into_success(tmp_path):
    shape = work_shape(proposals=0, observers=0, selected=1, external=0, unavailable=True)
    writer = StudyArchive(tmp_path / "store", binding=dict(scope=SCOPE))
    sink = StudySink(writer)
    with pytest.raises(ValueError, match="incomplete or unavailable"):
        sink.export_work(capture_view(shape))
    assert writer.poisoned and sink.work_ledger is not None
    assert not (writer.root / "COMMIT").exists()


def test_nested_metadata_column_not_raw_codec_node_count(tmp_path):
    """The real chunk codec sees bytes, not the original nested cell tree."""
    from tools.q121_runtime import carry167_score_supplement as codec
    value = [dict(index=i, optional=None) for i in range(45000)]
    with pytest.raises(ValueError, match="node budget"):
        codec.encode(value)
    from quantbt.core.research_audit import ColumnarResearchTableV1
    from tools.q121_runtime.wfo163_study_archive import chunk_payload
    chunk = ColumnarResearchTableV1.from_records(table_name="whole_nested", chunk_id="authored-node-wrap",
        records=[dict(key="value", payload=value)])
    raw = codec.encode(chunk_payload(chunk))
    restored = restore_chunk(codec.decode(raw))
    assert restored.to_records() == [dict(key="value", payload=value)]
    assert restored.logical_digest == chunk.logical_digest


def test_expected_sparse_rows_normalize_only_missing_cells_to_null():
    from quantbt.core.research_audit import _logical_digest
    from .carry167_whole_metadata_cold import Expected
    expected = Expected()
    expected.chunk("sparse", [dict(kind="generation", task_ids=[1]), dict(kind="window")])
    literal = [dict(kind="generation", task_ids=[1]), dict(kind="window", task_ids=None)]
    assert expected.tables == {"sparse":[dict(rows=2,
        logical_digest=_logical_digest(dict(table_name="sparse", records=literal)))]}


@pytest.mark.parametrize("change", ["value", "row", "field"])
def test_sparse_expected_digest_does_not_accept_lost_or_changed_data(change):
    from .carry167_whole_metadata_cold import Expected
    rows = [dict(kind="generation", task_ids=[1]), dict(kind="window")]
    expected = Expected()
    expected.chunk("sparse", rows)
    if change == "value": rows[0]["task_ids"] = [2]
    elif change == "row": rows.pop()
    else: rows[0]["foreign"] = None
    changed = Expected()
    changed.chunk("sparse", rows)
    assert changed.tables != expected.tables


def test_live_authored_stages_publish_original_tap_tables_without_fit():
    from dataclasses import dataclass
    import pandas as pd
    from .carry167_whole_metadata_fixture import live_meta
    from .carry167_whole_metadata_cold import expected_live
    @dataclass
    class Snapshot: snapshot_id: str
    @dataclass
    class Task: task_id: str
    @dataclass
    class Proposal:
        decision_id: str
        model_id: str
    @dataclass
    class Model: model_id: str
    @dataclass
    class Panel: panel_id: str
    @dataclass
    class Revision:
        revision_id: str
        task: Task
        panel: Panel
    task, model, snapshot = Task("task"), Model("model"), Snapshot("snapshot")
    record = dict(fold_id=0, task_id="task", training_snapshot_id="snapshot",
        selected_params=dict(period=7), proposal=Proposal("decision", "model"))
    meta = dict(records=(record,), tasks=(task,), snapshots=(snapshot,), models={"model":model},
        observed_revisions=(Revision("revision", task, Panel("panel")),), elapsed_seconds=dict(fit=0.0))
    result = SimpleNamespace(metadata=dict(walk_forward=dict(meta_selection=meta),
        walk_forward_result=SimpleNamespace(folds=(SimpleNamespace(fold_id=0,
            test_index=pd.date_range("2022-01-01", periods=2, freq="h", tz="UTC")),))))
    class Writer:
        closed, poisoned = False, False
        def __init__(self): self.chunks = []
        def append_chunk(self, chunk): self.chunks.append(chunk)
    writer = Writer()
    sink = StudySink(writer)
    live_meta(sink, result)
    assert sink.meta_complete and sink.snapshots == {0:"snapshot"}
    expected = expected_live(result)
    observed = {}
    for chunk in writer.chunks:
        observed.setdefault(chunk.table_name, []).append(dict(rows=chunk.row_count, logical_digest=chunk.logical_digest))
    assert observed == expected.tables
    assert set(observed) == {"meta_snapshots", "meta_models", "meta_decisions", "meta_origins", "meta_runtime_metadata"}


def test_profile_denial_matches_registered_predicate():
    from .carry167_whole_metadata_runner import FORBIDDEN_CALLS, profile_guard
    literal = {"backtest", "simulate", "optimize_params", "execute_window", "execute_financial_window",
        "run_financial_replay", "run_native_financial_orders", "run_native_financial_replay",
        "full_report", "render_domain_view"}
    assert FORBIDDEN_CALLS == literal
    for function in (*sorted(literal), "fit", "_canonical_value", "__init__"):
        for module in ("quantbt.endpoint", "quantbt.optimization.meta_selection.model",
                "quantbt.optimization.other", "quantbtx.endpoint", "tests.fixture"):
            for event in ("call", "return", "c_call", "c_return"):
                expected = (event == "call" and module.startswith("quantbt.") and
                    (function in literal or function == "fit" and ".meta_selection.model" in module))
                frame = SimpleNamespace(f_code=SimpleNamespace(co_name=function), f_globals={"__name__":module})
                denied = []
                if expected:
                    with pytest.raises(ValueError, match="cannot execute finance/search/fit"):
                        profile_guard(frame, event, denied)
                    assert denied == [module + "." + function]
                else:
                    assert profile_guard(frame, event, denied) is None
                    assert denied == []


def test_profile_fast_path_skips_unrelated_frame_fields():
    from .carry167_whole_metadata_runner import profile_guard
    class NonCall:
        @property
        def f_code(self): raise AssertionError("non-call code was read")
        @property
        def f_globals(self): raise AssertionError("non-call globals were read")
    class Unrelated:
        f_code = SimpleNamespace(co_name="_canonical_value")
        @property
        def f_globals(self): raise AssertionError("unrelated globals were read")
    assert profile_guard(NonCall(), "return", []) is None
    assert profile_guard(Unrelated(), "call", []) is None
