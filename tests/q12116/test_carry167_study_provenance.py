"""Authored provenance witnesses only; no runtime, model fit, or account execution."""

import builtins
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from threading import Thread
from types import SimpleNamespace as NS

import pandas as pd
import numpy as np
import pytest

from tests.q12116.carry_imports import carry_imports, carry_import_scope as carry_import_scope

ROOT = Path(__file__).resolve().parents[2]
REQUEST = "b" * 64
with carry_imports():
    from quantbt.core.research_audit import ColumnarResearchTableV1
    from tools.q121_runtime import carry167_public_projection as public_projection
    from tools.q121_runtime import carry167_study_provenance as provenance


class OriginalFailure(RuntimeError):
    pass


class CustodyFailure(RuntimeError):
    pass


def project(value):
    """Synthetic serializer deliberately unrelated to production MetaModel fields."""
    if isinstance(value, pd.DataFrame):
        return dict(authored_frame=True, columns=tuple(value.columns),
                    index=tuple(value.index), records=project(value.to_dict("records")))
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: project(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, NS):
        return project(vars(value))
    if isinstance(value, Mapping):
        return {key: project(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        items = [project(item) for item in value]
        return tuple(items) if isinstance(value, tuple) else items
    return deepcopy(value)


@dataclass
class AuthoredModel:
    model_id: str
    fit_completed_at: object
    coefficients: tuple
    undefined: object = None


@dataclass
class AuthoredDecision:
    decision_id: str
    model_id: str
    decision_sealed_at: object
    ready_at: object
    full_ranking: tuple


class WriterSpy:
    def __init__(self, log=None):
        self.log = [] if log is None else log
        self.chunks = []
        self.poisoned = False
        self.closed = False
        self.root, self.limits, self.accounts = ROOT, object(), {}
        self.forwarded = []
        self.answer = object()
        self.fail_table = None
        self.error = CustodyFailure("authored custody failure")

    def append_chunk(self, chunk):
        assert isinstance(chunk, ColumnarResearchTableV1)
        self.log.append(("publish", chunk.table_name))
        if chunk.table_name == self.fail_table:
            raise self.error
        self.chunks.append(chunk)

    def rows(self, table):
        return [row for chunk in self.chunks if chunk.table_name == table
                for row in chunk.to_records()]

    def tables(self):
        return {chunk.table_name for chunk in self.chunks}

    def forward(self, name, *args, **kwargs):
        self.forwarded.append((name, args, kwargs))
        return self.answer

    def admit_capacity(self, *args, **kwargs):
        return self.forward("admit_capacity", *args, **kwargs)

    def register_request(self, *args, **kwargs):
        return self.forward("register_request", *args, **kwargs)

    def begin_account(self, *args, **kwargs):
        return self.forward("begin_account", *args, **kwargs)

    def publish_native(self, *args, **kwargs):
        return self.forward("publish_native", *args, **kwargs)

    def finish_account(self, *args, **kwargs):
        return self.forward("finish_account", *args, **kwargs)

    def finalize(self, *args, **kwargs):
        return self.forward("finalize", *args, **kwargs)


class FakeRuntime:
    """Each method authors state once and returns its own identity sentinel."""
    def __init__(self, state):
        self.state = state
        self.records, self.snapshots, self.tasks, self.observed_revisions = [], [], [], []
        self.models = {}
        self.snapshot = self.panel = None
        self.config = NS(label_observer=True, mode="active")
        self.elapsed = dict(snapshot=0.0, fit_select=0.0, observer=0.0)

    def call(self, stage, *args):
        self.state.log.append(("delegate", stage, *args))
        self.state.calls[stage] += 1
        failure = self.state.errors.get(stage)
        if failure is not None:
            raise failure

    def begin_fold(self, fold):
        self.call("begin", fold)
        self.snapshot = NS(snapshot_id=f"snapshot-{fold.fold_id}", origin_count=fold.fold_id,
                           revisions=(), information_as_of=fold.train_index[-1],
                           optional=None, empty=())
        self.snapshots.append(self.snapshot)
        return self.state.answers["begin"]

    def select(self, fold, native):
        self.call("select", fold, native)
        fit_at = fold.train_index[-1] + pd.Timedelta(seconds=2)
        seal_at = fit_at + pd.Timedelta(seconds=1)
        model = AuthoredModel(f"model-{fold.fold_id}", fit_at, (1.25, -0.0))
        decision = AuthoredDecision(f"decision-{fold.fold_id}", model.model_id,
                                    seal_at, seal_at, (("candidate-b", None), ("candidate-a", 0.0)))
        if not getattr(self.state, "omit_models", False) and not getattr(self.state, "no_model", False):
            self.models[model.model_id] = model
        if getattr(self.state, "no_model", False):
            decision.model_id = None
        self.tasks.append(NS(task_id=f"task-{fold.fold_id}", origin_id=f"origin-{fold.fold_id}",
                             decision_sealed_at=seal_at, first_action_at=fold.test_index[0],
                             params={"period": 7, "optional": None}))
        self.panel = NS(panel_id=f"panel-{fold.fold_id}", members=("candidate-b", "candidate-a"),
                        extra_union_members=(), sealed_at=seal_at)
        self.records.append(dict(fold_id=fold.fold_id, task_id=self.tasks[-1].task_id,
            training_snapshot_id=self.snapshot.snapshot_id,
            training_revision_ids=(), model_id=model.model_id, proposal=decision,
            native_selected_evaluation_id="candidate-a", selected_evaluation_id="candidate-b",
            meta_proposed_evaluation_id="candidate-b", undefined=None,
            params={"period": 7, "optional": None}, selected_params={"period": 7, "optional": None}))
        if getattr(self.state, "after_select", None) is not None:
            self.state.after_select(self)
        return self.state.answers["select"]

    def observe(self, data, fold):
        self.call("observe", data, fold)
        available = fold.test_index[-1] + pd.Timedelta(seconds=5)
        revision = NS(revision_id=f"revision-{fold.fold_id}", task=self.tasks[-1],
                      panel=self.panel, outcomes=(), published_at=available)
        self.observed_revisions.append(revision)
        self.records[-1].update(observer_revision_id=revision.revision_id,
                               observer_label_available_at=available, observer_evaluations=0)
        if getattr(self.state, "after_observe", None) is not None:
            self.state.after_observe(self)
        return self.state.answers["observe"]

    def finalize(self, result):
        self.call("finalize", result)
        result.metadata["meta_selection"] = dict(records=tuple(self.records),
            snapshots=tuple(self.snapshots), tasks=tuple(self.tasks), models=dict(self.models),
            observed_revisions=tuple(self.observed_revisions), elapsed_seconds=dict(self.elapsed),
            optional=None, empty=())
        if self.state.finalize_mutation is not None:
            self.state.finalize_mutation(result.metadata["meta_selection"])
        return self.state.answers["finalize"]


def harness():
    state = NS(log=[], calls=dict(begin=0, select=0, observe=0, finalize=0), errors={}, ticks=0,
               answers={stage: object() for stage in ("begin", "select", "observe", "finalize")},
               finalize_mutation=None, native=object(), data=object())
    state.writer = WriterSpy(state.log)
    state.sink = provenance.StudySink(state.writer, project=project, page_rows=2)
    state.runtime = FakeRuntime(state)
    state.fold = NS(fold_id=0,
        train_index=pd.date_range("2026-01-01", periods=2, freq="h", tz="UTC"),
        test_index=pd.date_range("2026-01-02", periods=2, freq="h", tz="UTC"))
    state.result = NS(metadata={})

    def clock():
        state.ticks += 1
        return state.ticks / 1000

    state.context = lambda **kwargs: provenance.capture_meta(state.sink, **{
        **dict(expected_fold_ids=(0,), runtime_type=FakeRuntime, project=project, clock=clock), **kwargs})
    return state


@pytest.fixture
def h():
    return harness()


def complete_fold(h):
    return (h.runtime.begin_fold(h.fold), h.runtime.select(h.fold, h.native),
            h.runtime.observe(h.data, h.fold), h.runtime.finalize(h.result))


def test_sink_forwards_exact_chunk_and_tracks_complete_manifest():
    writer = WriterSpy()
    sink = provenance.StudySink(writer, project=project)
    chunk = ColumnarResearchTableV1.from_records(table_name="authored", chunk_id="source-0",
        records=[dict(optional=None, status="UNDEFINED", params={"p": 7})])
    sink.append(chunk)
    assert writer.chunks == [chunk] and writer.chunks[0] is chunk
    assert sink.chunks == {"source-0": dict(table="authored", rows=1)}
    assert writer.rows("authored") == [dict(optional=None, status="UNDEFINED", params={"p": 7})]


def test_sink_duplicate_chunk_id_rejected_before_writer():
    writer = WriterSpy()
    sink = provenance.StudySink(writer, project=project)
    first = ColumnarResearchTableV1.from_records(table_name="first", chunk_id="same", records=[])
    duplicate = ColumnarResearchTableV1.from_records(table_name="different", chunk_id="same", records=[dict(n=1)])
    sink.append(first)
    with pytest.raises(ValueError, match="unique"):
        sink.append(duplicate)
    assert writer.chunks == [first]
    assert sink.chunks == {"same": dict(table="first", rows=0)}
    terminal_writer = WriterSpy()
    terminal_sink = provenance.StudySink(terminal_writer, project=project)
    row = dict(study=dict(study_id=0), trial=0, state="COMPLETE")
    terminal_sink.rows("proposal_terminal", [row])
    prefix = tuple(terminal_writer.chunks)
    with pytest.raises(ValueError, match="duplicate terminal"):
        terminal_sink.rows("proposal_terminal", [row])
    assert tuple(terminal_writer.chunks) == prefix and terminal_sink.poisoned


def test_sink_paginates_in_order_and_retains_an_empty_table():
    writer = WriterSpy()
    sink = provenance.StudySink(writer, project=project, page_rows=2)
    records = [dict(ordinal=i, optional=None) for i in range(5)]
    sink.rows("pages", records)
    sink.rows("empty", [])
    assert writer.rows("pages") == records
    assert [(chunk.table_name, chunk.row_count) for chunk in writer.chunks] == [
        ("pages", 2), ("pages", 2), ("pages", 1), ("empty", 0)]
    assert len(sink.chunks) == 4
    assert sink.chunks == {chunk.chunk_id: dict(table=chunk.table_name, rows=chunk.row_count)
                           for chunk in writer.chunks}


def test_sink_value_retains_projected_payload_and_key():
    writer = WriterSpy()
    seen = []
    payload = AuthoredModel("not-a-production-model", pd.Timestamp("2026-01-01", tz="UTC"), (1.0,))

    def serializer(value):
        seen.append(value)
        return project(value)

    sink = provenance.StudySink(writer, project=serializer)
    sink.value("values", "model-key", payload)
    assert any(value is payload for value in seen)
    row, = writer.rows("values")
    assert row["key"] == "model-key"
    assert row["payload"] == project(payload)


def test_sink_failed_append_does_not_claim_unwritten_chunk():
    writer = WriterSpy()
    writer.fail_table = "failed"
    sink = provenance.StudySink(writer, project=project)
    chunk = ColumnarResearchTableV1.from_records(table_name="failed", chunk_id="not-durable", records=[])
    with pytest.raises(CustodyFailure) as caught:
        sink.append(chunk)
    assert caught.value is writer.error
    assert not writer.chunks and "not-durable" not in sink.chunks
    assert sink.poisoned
    for operation in ("rows", "value"):
        other = WriterSpy()
        failure = CustodyFailure("projection failed")

        def broken_projection(value):
            raise failure

        poisoned = provenance.StudySink(other, project=broken_projection)
        with pytest.raises(CustodyFailure) as caught:
            if operation == "rows":
                poisoned.rows("projection", [dict(n=1)])
            else:
                poisoned.value("projection", "key", dict(n=1))
        assert caught.value is failure and poisoned.poisoned
        assert not other.chunks and not poisoned.chunks
        with pytest.raises(ValueError, match="closed or failed"):
            poisoned.rows("retry", [])


def test_sink_writer_facade_preserves_delegate_arguments_and_return_identity():
    writer = WriterSpy()
    sink = provenance.StudySink(writer, project=project)
    sentinel = object()
    for name in ("register_request", "begin_account", "publish_native", "admit_capacity", "finalize"):
        assert getattr(sink, name)(sentinel, authored=sentinel) is writer.answer
    result = NS(native=object())
    sink.windows[1], sink.dispatches[1] = dict(continuous=True), dict(account=0)
    assert sink.finish_account(0, result) is writer.answer
    assert [name for name, _, _ in writer.forwarded] == ["register_request", "begin_account",
        "publish_native", "admit_capacity", "finalize", "finish_account"]
    assert all(args == (sentinel,) and kwargs == dict(authored=sentinel)
               for _, args, kwargs in writer.forwarded[:-1])
    assert writer.forwarded[-1][1] == (0, result) and writer.forwarded[-1][2] == {}
    assert sink.native_returns[0] is result.native
    assert sink.root is writer.root and sink.limits is writer.limits
    assert sink.accounts is writer.accounts and sink.closed is False
    sink.poisoned = True
    assert writer.poisoned is True


@dataclass
class AuthoredFold:
    fold_id: int
    train_index: pd.DatetimeIndex
    test_index: pd.DatetimeIndex
    params: dict
    future_field: tuple = field(init=False, default=("new-field", None))


@dataclass
class FakeWfoResult:
    metadata: dict
    folds: tuple
    params: dict
    trial_table: pd.DataFrame
    backtest_result: object = None
    future_field: tuple = field(init=False, default=("late-declared", None))


class FakeArtifact:
    def __init__(self):
        self.tables = {
            "trials": tuple(ColumnarResearchTableV1.from_records(table_name="trials",
                chunk_id=f"artifact-trials-{i}", records=[dict(study_id=0, trial_id=i,
                    status="COMPLETE" if i == 0 else "PRUNED", objective=1.25 if i == 0 else None)])
                for i in range(2)),
            "future_artifact_table": (ColumnarResearchTableV1.from_records(
                table_name="future_artifact_table", chunk_id="artifact-future",
                records=[dict(optional=None, empty=(), provenance="source")]),),
            "source_empty": (ColumnarResearchTableV1.from_records(table_name="source_empty",
                chunk_id="artifact-empty", records=[]),),
            "declared_empty": (),
        }
        self.table_names = tuple(self.tables)
        self.run_manifest = dict(run_id="authored-run", seed=731, optional=None)
        self.search_space_manifest = dict(period=(7, 14), search="unchanged")
        self.instrument_manifest = dict(symbol="AUTHORED", empty=())
        self.reads = []

    def chunks(self, table):
        self.reads.append(table)
        return self.tables[table]


def public_result(h):
    artifact = FakeArtifact()
    late = pd.DataFrame(dict(fold_id=[0], nullable=[None], final_reason=["late-finalized"]),
                        index=pd.Index(["original-index"], name="row"))
    final_meta = deepcopy(h.result.metadata.get("meta_selection", {}))
    final_meta["late_close_telemetry"] = dict(domain_closed=True, optional=None)
    metadata = dict(research_audit=artifact, meta_selection=final_meta,
                    late_frame=late, optional=None, empty=(),
                    research_audit_summary=dict(retain="not-the-excluded-key"),
                    future_field=dict(retain="new-metadata"))
    fold = AuthoredFold(0, h.fold.train_index, h.fold.test_index, {"period": 7})
    original = FakeWfoResult({key: value for key, value in metadata.items()
        if key not in {"research_audit", "meta_selection"}}, (fold,), dict(period=7), late)
    result = NS(native=object(), metadata=dict(walk_forward=metadata, walk_forward_result=original,
        original_account_reference=dict(account=0, invocation=41),
        future_result_field=dict(optional=None, status="UNDEFINED")))
    original.backtest_result = result
    h.writer.accounts[0] = dict(request=dict(request_identity=REQUEST), native_binding_sha256="c" * 64)
    h.sink.native_returns[0] = result.native
    return NS(result=result, original=original, metadata=metadata, artifact=artifact, late=late)


def keyed(writer, table):
    return {row["key"]: row["payload"] for row in writer.rows(table)}


def test_public_export_keeps_all_source_chunks_manifests_and_late_metadata(h):
    public = public_result(h)
    h.sink.export_public(public.result)
    source = [chunk for chunks in public.artifact.tables.values() for chunk in chunks]
    assert all(actual is expected for actual, expected in zip(h.writer.chunks, source))
    assert public.artifact.reads == list(public.artifact.table_names)
    assert h.writer.rows("research_table_roster") == [dict(table=table,
        rows=sum(chunk.row_count for chunk in chunks), chunks=tuple(chunk.chunk_id for chunk in chunks))
        for table, chunks in public.artifact.tables.items()]
    assert keyed(h.writer, "research_manifests") == {name: getattr(public.artifact, name)
        for name in ("run_manifest", "search_space_manifest", "instrument_manifest")}
    retained = keyed(h.writer, "public_wfo_metadata")
    assert set(retained) == set(public.metadata) - {"research_audit", "meta_selection"}
    assert retained["late_frame"] == project(public.late)
    assert retained["optional"] is None and retained["empty"] == ()
    assert retained["future_field"] == dict(retain="new-metadata")
    result_fields = keyed(h.writer, "public_result_metadata")
    assert set(result_fields) == set(public.result.metadata) - {"walk_forward", "walk_forward_result"}
    assert result_fields["original_account_reference"] == dict(account=0, invocation=41)
    assert h.sink.public is True
    assert h.sink.public_account == 0 and not h.sink.native_returns
    with pytest.raises(ValueError, match="already exported"):
        h.sink.export_public(public.result)


def test_public_cycle_references_preserve_every_wfo_field_and_fold_index(h):
    public = public_result(h)
    h.sink.export_public(public.result)
    retained = keyed(h.writer, "public_wfo_fields")
    assert set(retained) == {item.name for item in fields(public.original)}
    assert retained["future_field"] == ("late-declared", None)
    assert retained["params"] == dict(period=7)
    fold, = retained["folds"]
    assert fold["fields"]["future_field"] == ("new-field", None)
    assert fold["fields"]["params"] == dict(period=7)
    index = fold["fields"]["train_index"]
    assert index["kind"] == "pandas.DatetimeIndex" and index["timezone"] == "UTC"
    assert index["frequency"] == h.fold.train_index.freqstr
    assert index["nanoseconds"].tolist() == h.fold.train_index.as_unit("ns").asi8.tolist()
    assert retained["metadata"]["keys"] == tuple(public.original.metadata)
    assert retained["backtest_result"]["native_custody"] == "EXISTING_WINDOW_ACCOUNT_REFERENCE"
    assert retained["backtest_result"]["account"] == 0
    assert retained["backtest_result"]["request"] == dict(request_identity=REQUEST)
    assert retained["backtest_result"]["native_binding_sha256"] == "c" * 64
    references = keyed(h.writer, "public_result_references")["walk_forward_result"]
    assert set(references["fields"]) == set(retained)
    assert references["research_tables"] == public.artifact.table_names
    assert references["wfo_metadata"] == tuple(public.metadata)
    assert public.original.backtest_result is public.result

    frame = pd.DataFrame(dict(units=pd.array([1, pd.NA], dtype="Int64"),
        label=pd.array(["retained", pd.NA], dtype=pd.StringDtype(storage="python"))),
        index=pd.Index([10, 20], name="row"))
    frame.columns.name = "measure"
    frame.attrs = dict(source=("authored", None))
    frame.flags.allows_duplicate_labels = False
    payload = dict(params_by_fold={0: dict(period=7), "0": dict(period=14)}, late=frame)
    projected = public_projection.public_value(payload)
    assert projected["params_by_fold"] == dict(kind="typed_mapping",
        items=((0, dict(period=7)), ("0", dict(period=14))))
    retained_frame = projected["late"]
    assert retained_frame["kind"] == "pandas.DataFrame"
    assert retained_frame["index"]["name"] == "row"
    assert retained_frame["index"]["dtype"]["text"] == str(frame.index.dtype)
    assert retained_frame["columns"]["name"] == "measure"
    assert retained_frame["columns"]["values"] == ("units", "label")
    assert retained_frame["data"][0]["dtype"]["text"] == "Int64"
    assert retained_frame["data"][1]["dtype"]["storage"] == "python"
    assert retained_frame["data"][0]["values"][1] == dict(kind="pandas_null", value="NA")
    assert retained_frame["data"][1]["values"][1] == dict(kind="pandas_null", value="NA")
    assert retained_frame["attrs"] == dict(source=("authored", None))
    assert retained_frame["allows_duplicate_labels"] is False
    default_writer = WriterSpy()
    default_sink = provenance.StudySink(default_writer)
    default_sink.value("typed_public", "final", payload)
    assert keyed(default_writer, "typed_public")["final"] == projected


class FakeSnapshot:
    def __init__(self, metadata):
        self.payload = metadata

    def metadata(self):
        return deepcopy(self.payload)


class FakeWorkCapture:
    def __init__(self):
        self._open = False
        rows = [dict(id=i, outcome="COMPLETE", optional=None) for i in range(3)]
        self.source = FakeSnapshot(dict(run_id="authored-run", records=rows))
        self.financial = FakeSnapshot(dict(identity_status="VERIFIED_CLOSED", records=rows))
        self.lineage = FakeSnapshot(dict(capture_closed=True, coverage_complete=True,
            logical_tasks=rows, source_spans=rows, physical_accounts=rows))
        self.work = FakeSnapshot(dict(capture_closed=True, coverage_complete=True,
            counters_available=True, native_invocations=1,
            counters=dict(fills=dict(status="MEASURED", value=0)), work_units=rows,
            logical_tasks=[dict(id=1, role="deployment", outcome="COMPLETE", bridge_invocations=[41])],
            source_spans=rows, physical_accounts=[dict(invocation=41, source_span_id=91,
                request_contract=REQUEST, outcome="COMPLETE", capture_complete=True)], financial_records=rows))

    def snapshot(self):
        return self.source

    def financial_snapshot(self):
        return self.financial

    def lineage_snapshot(self):
        return self.lineage

    def financial_work_ledger_snapshot(self):
        return self.work


def test_work_export_paginates_disjoint_collections_and_separate_summaries(h):
    capture = FakeWorkCapture()
    ledger = h.sink.export_work(capture)
    collections = {"records", "work_units", "logical_tasks", "source_spans", "physical_accounts", "financial_records"}
    summaries = keyed(h.writer, "actual_work_summaries")
    for owner, snapshot in (("source", capture.source), ("financial", capture.financial),
                            ("lineage", capture.lineage), ("work", capture.work)):
        for key, value in snapshot.payload.items():
            if key in collections:
                assert h.writer.rows("actual_" + owner + "_" + key) == value
        assert summaries[owner] == {key: value for key, value in snapshot.payload.items()
                                    if key not in collections}
    assert ledger == capture.work.metadata() and h.sink.work_ledger is ledger
    assert ledger["counters"]["fills"]["value"] == 0
    assert max(chunk.row_count for chunk in h.writer.chunks) <= 2


@pytest.mark.parametrize("fault", ["open", "missing", "incomplete", "unavailable"])
def test_work_export_rejects_open_missing_incomplete_or_unavailable(h, fault):
    capture = FakeWorkCapture()
    if fault == "open":
        capture._open = True
    elif fault == "missing":
        capture.financial = None
    elif fault == "incomplete":
        capture.work.payload["coverage_complete"] = False
    else:
        capture.work.payload["counters_available"] = False
    with pytest.raises(ValueError, match="closed|incomplete|unavailable"):
        h.sink.export_work(capture)
    assert h.sink.poisoned
    if fault == "open":
        assert not h.writer.chunks and h.sink.work_ledger is None
        return
    assert h.writer.rows("actual_source_records") == capture.source.metadata()["records"]
    assert h.writer.rows("actual_work_work_units") == capture.work.metadata()["work_units"]
    assert h.sink.work_ledger == capture.work.metadata()
    summaries = keyed(h.writer, "actual_work_summaries")
    if fault == "missing":
        assert summaries["financial"]["status"] == "UNAVAILABLE_NO_SNAPSHOT"
    else:
        assert summaries["work"]["coverage_complete" if fault == "incomplete" else "counters_available"] is False
    fallback = harness()
    ledger = fallback.sink.export_work(capture, require_complete=False)
    assert ledger == capture.work.metadata() and not fallback.sink.poisoned
    assert fallback.writer.rows("actual_source_records") == capture.source.metadata()["records"]


def test_meta_keyword_calls_delegate_once_then_publish_original_fields(h):
    with h.context() as tap:
        assert h.runtime.begin_fold(fold=h.fold) is h.answers["begin"]
        assert h.runtime.select(native=h.native, fold=h.fold) is h.answers["select"]
        assert h.runtime.observe(fold=h.fold, data=h.data) is h.answers["observe"]
        assert h.runtime.finalize(result=h.result) is h.answers["finalize"]
        assert tap.stages == {0: "origin"}
    assert h.calls == dict(begin=1, select=1, observe=1, finalize=1)
    assert h.log[:4] == [("delegate", "begin", h.fold), ("publish", "meta_snapshots"),
        ("delegate", "select", h.fold, h.native), ("publish", "meta_models")]
    assert h.log[4:8] == [("publish", "meta_decisions"),
        ("delegate", "observe", h.data, h.fold), ("publish", "meta_origins"),
        ("delegate", "finalize", h.result)]
    snapshot = keyed(h.writer, "meta_snapshots")["0"]
    assert snapshot["snapshot_id"] == "snapshot-0"
    assert snapshot["snapshot"]["information_as_of"] == h.fold.train_index[-1]
    assert snapshot["snapshot"]["optional"] is None and snapshot["snapshot"]["empty"] == ()
    model = keyed(h.writer, "meta_models")["model-0"]
    assert model == project(h.runtime.models["model-0"])
    decision = keyed(h.writer, "meta_decisions")["0"]
    assert decision["provenance"] == "AUTHORED_INJECTED"
    assert decision["decision_bundle"] == project(h.runtime.records[0]["proposal"])
    assert decision["decision_bundle"]["full_ranking"] == (("candidate-b", None), ("candidate-a", 0.0))
    assert decision["decision_bundle"]["decision_sealed_at"] == h.fold.train_index[-1] + pd.Timedelta(seconds=3)
    assert decision["task"] == project(h.runtime.tasks[0])
    assert decision["panel"] == project(h.runtime.panel)
    assert decision["record"]["selected_params"] == {"period": 7, "optional": None}
    assert "observer_revision_id" not in decision["record"]
    origin = keyed(h.writer, "meta_origins")["0"]
    assert origin["revision"] == project(h.runtime.observed_revisions[0])
    assert origin["completed_record"]["observer_revision_id"] == "revision-0"
    assert origin["completed_record"]["observer_label_available_at"] == h.fold.test_index[-1] + pd.Timedelta(seconds=5)
    assert keyed(h.writer, "meta_runtime_metadata")["optional"] is None
    assert keyed(h.writer, "meta_runtime_metadata")["empty"] == ()
    assert h.sink.meta_complete and tap.open is False


def test_injected_runtime_never_imports_real_runtime_or_serializers(h, monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert not name.startswith(("optuna", "_quantbt_native")), name
        assert not name.startswith("quantbt.optimization.") or name == "quantbt.optimization.work_capture", name
        assert name not in {"quantbt.walkforward", "quantbt.backends.financial_wfo_runtime",
                            "tools.q121_runtime.wfo163_study_reporting"}, name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    with pytest.raises(ValueError, match="original|projection|serializer"):
        with provenance.capture_meta(h.sink, expected_fold_ids=(0,)):
            pytest.fail("custom projection admitted as an actual runtime binding")
    with h.context(clock=None):
        complete_fold(h)
    assert keyed(h.writer, "meta_decisions")["0"]["provenance"] == "AUTHORED_INJECTED"


def test_unknown_duplicate_missing_and_out_of_order_folds_never_delegate(h):
    later = NS(fold_id=1, train_index=h.fold.train_index + pd.Timedelta(days=1),
               test_index=h.fold.test_index + pd.Timedelta(days=1))
    with pytest.raises(ValueError, match="unique"):
        with h.context(expected_fold_ids=(0, 0)):
            pytest.fail("duplicate fold roster admitted")
    with h.context(expected_fold_ids=(0, 1)):
        with pytest.raises(ValueError, match="unknown"):
            h.runtime.begin_fold(NS(fold_id=99))
        with pytest.raises(ValueError, match="chronological"):
            h.runtime.begin_fold(later)
        with pytest.raises(ValueError, match="stage"):
            h.runtime.select(h.fold, h.native)
        h.runtime.begin_fold(h.fold)
        with pytest.raises(ValueError, match="stage"):
            h.runtime.begin_fold(h.fold)
        with pytest.raises(ValueError, match="owner"):
            FakeRuntime(h).begin_fold(h.fold)
        with pytest.raises(ValueError, match="origins"):
            h.runtime.finalize(h.result)
        h.runtime.select(h.fold, h.native)
        with pytest.raises(ValueError, match="chronological"):
            h.runtime.begin_fold(later)
        h.runtime.observe(h.data, h.fold)
        with pytest.raises(ValueError, match="origins"):
            h.runtime.finalize(h.result)
        h.runtime.begin_fold(later)
        h.runtime.select(later, h.native)
        h.runtime.observe(h.data, later)
        h.runtime.finalize(h.result)
    assert h.calls == dict(begin=2, select=2, observe=2, finalize=1)


def test_delegate_failure_keeps_completed_prefix_error_identity_and_restores_hooks(h):
    hooks = {name: getattr(FakeRuntime, name) for name in ("begin_fold", "select", "observe", "finalize")}
    failure = h.errors["select"] = OriginalFailure("original selection error")
    with pytest.raises(OriginalFailure) as caught:
        with h.context() as tap:
            h.runtime.begin_fold(h.fold)
            prefix = tuple(h.writer.chunks)
            h.runtime.select(h.fold, h.native)
    assert caught.value is failure
    assert tuple(h.writer.chunks[:len(prefix)]) == prefix
    assert h.writer.rows("meta_snapshots") and not h.writer.rows("meta_decisions")
    failed = keyed(h.writer, "meta_failure")["select"]
    assert failed["completed_stages"] == {"0": "snapshot"}
    assert failed["original_error_preserved"] is True and failed["fold_id"] == 0
    assert h.calls == dict(begin=1, select=1, observe=0, finalize=0)
    assert h.sink.poisoned and not tap.open
    assert all(getattr(FakeRuntime, name) is original for name, original in hooks.items())


def test_failure_custody_error_cannot_replace_original_delegate_exception(h):
    failure = h.errors["observe"] = OriginalFailure("original observer error")
    h.writer.fail_table = "meta_failure"
    with pytest.raises(OriginalFailure) as caught:
        with h.context():
            h.runtime.begin_fold(h.fold)
            h.runtime.select(h.fold, h.native)
            prefix = tuple(h.writer.chunks)
            h.runtime.observe(h.data, h.fold)
    assert caught.value is failure and h.sink.poisoned
    assert tuple(h.writer.chunks) == prefix
    assert any("custody" in note and "CustodyFailure" in note for note in failure.__notes__)
    assert h.calls == dict(begin=1, select=1, observe=1, finalize=0)


def test_restore_only_owned_hooks_and_preserve_body_exception(h):
    hooks = {name: getattr(FakeRuntime, name) for name in ("begin_fold", "select", "observe", "finalize")}

    def foreign_select(self, fold, native):
        return native

    for failure in (None, OriginalFailure("body failure")):
        try:
            with pytest.raises(RuntimeError) as caught:
                with h.context():
                    FakeRuntime.select = foreign_select
                    if failure is not None:
                        raise failure
            if failure is None:
                assert "externally replaced" in str(caught.value)
            else:
                assert caught.value is failure
                assert any("externally replaced" in note for note in failure.__notes__)
            assert FakeRuntime.select is foreign_select
            assert all(getattr(FakeRuntime, name) is original for name, original in hooks.items() if name != "select")
        finally:
            FakeRuntime.select = hooks["select"]


def test_foreign_thread_and_nested_capture_leave_owner_usable(h):
    failures = []
    with h.context():
        owned = FakeRuntime.begin_fold
        with pytest.raises(ValueError, match="nested/concurrent"):
            with h.context():
                pytest.fail("nested capture admitted")
        assert FakeRuntime.begin_fold is owned

        def foreign():
            for action in (lambda: h.runtime.begin_fold(h.fold), lambda: h.sink.rows("foreign", [])):
                try:
                    action()
                except BaseException as error:
                    failures.append(error)

        thread = Thread(target=foreign)
        thread.start()
        thread.join(timeout=5)
        assert not thread.is_alive()
        assert len(failures) == 2 and all("owner" in str(error) for error in failures)
        assert h.calls["begin"] == 0 and not h.sink.poisoned and not h.writer.chunks
        complete_fold(h)
    assert h.sink.meta_complete


def test_final_meta_census_rejects_missing_or_changed_original_collections():
    def change(meta, collection):
        if collection == "records":
            record = deepcopy(meta[collection][0])
            record["proposal"].decision_id = "foreign-decision"
            meta[collection] = (record,)
        elif collection == "models":
            meta[collection] = {}
        else:
            item = deepcopy(meta[collection][0])
            attribute = {"tasks": "task_id", "snapshots": "snapshot_id",
                         "observed_revisions": "revision_id"}[collection]
            setattr(item, attribute, "foreign-original-id")
            meta[collection] = (item,)

    for collection in ("records", "models", "tasks", "snapshots", "observed_revisions"):
        state = harness()
        state.finalize_mutation = lambda meta: change(meta, collection)
        with pytest.raises(ValueError, match="final meta source census"):
            with state.context():
                complete_fold(state)
        assert not state.sink.meta_complete and state.sink.poisoned
        assert state.writer.rows("meta_origins")
        assert state.calls["finalize"] == 1


def test_missing_model_or_task_binding_rejects_but_empty_models_remain_explicit():
    empty = harness()
    empty.no_model = True
    with empty.context():
        complete_fold(empty)
    assert empty.sink.meta_complete and not empty.sink.models
    assert [(chunk.table_name, chunk.row_count) for chunk in empty.writer.chunks
            if chunk.table_name == "meta_models"] == [("meta_models", 0)]

    def wrong_task(runtime):
        runtime.records[-1]["task_id"] = "foreign-task"

    def wrong_origin(runtime):
        runtime.observed_revisions[-1].task = NS(task_id="foreign-task")

    for fault in ("model", "task", "origin"):
        state = harness()
        state.omit_models = fault == "model"
        state.after_select = wrong_task if fault == "task" else None
        state.after_observe = wrong_origin if fault == "origin" else None
        with pytest.raises(ValueError, match="missing original model|task identity"):
            with state.context():
                complete_fold(state)
        assert state.calls["select"] == 1 and state.calls["finalize"] == 0
        assert state.sink.poisoned and state.writer.rows("meta_snapshots")


def census_harness(fault=None):
    state = harness()
    with state.context():
        complete_fold(state)
    public = public_result(state)
    if fault == "artifact_attempt":
        public.artifact.tables["trials"] = public.artifact.tables["trials"][:1]
    state.sink.export_public(public.result)
    attempts = [dict(study=dict(study_id=0), trial=i, state="COMPLETE" if i == 0 else "PRUNED")
                for i in range(2)]
    state.sink.rows("proposal_terminal", attempts[:1] if fault == "terminal_attempt" else attempts)
    policies = [deepcopy(state.sink.policies[0])]
    if fault == "policy_params":
        policies[0]["params"]["period"] = 999
    state.sink.rows("window_intent", [dict(window=1, description=dict(continuous=True, policies=policies))])
    state.sink.rows("native_dispatch", [dict(window=1, account=0, invocation=41,
        source_span_id=91, request_contract=REQUEST)])
    state.sink.rows("window_complete", [dict(window=1, account=0)])
    capture = FakeWorkCapture()
    if fault == "physical_binding":
        capture.work.payload["physical_accounts"][0]["source_span_id"] = 92
    elif fault == "deployment_count":
        capture.work.payload["logical_tasks"][0]["role"] = "independent_diagnostic"
    elif fault == "deployment_binding":
        capture.work.payload["logical_tasks"][0]["bridge_invocations"] = [42]
    ledger = state.sink.export_work(capture)
    if fault == "origin":
        state.sink.origins.pop(0)
    state.census = lambda: state.sink.final_census(recorder=NS(windows=1, proposal_count=2),
        expected_fold_ids=(0,), attempts_per_fold=2, work_ledger=ledger)
    return state


def test_final_census_reconciles_attempts_artifact_meta_work_and_one_deployment():
    state = census_harness()
    result = state.census()
    assert result["status"] == "COMPLETE_SOURCE_CENSUS_NOT_FINANCIAL_QUALIFICATION"
    assert {key: result[key] for key in ("folds", "attempts", "models", "windows", "continuous_deployments")} == dict(
        folds=1, attempts=2, models=1, windows=1, continuous_deployments=1)
    assert result["public_speedup_qualified"] is False and result["checkpoint_recovery"] == "NOT_PROVIDED"
    assert keyed(state.writer, "study_completion_census")["final"] == result
    assert keyed(state.writer, "public_meta_metadata")["late_close_telemetry"] == dict(domain_closed=True, optional=None)
    assert keyed(state.writer, "public_meta_models")["model-0"] == project(state.runtime.models["model-0"])
    for collection in ("records", "tasks", "snapshots", "observed_revisions"):
        assert [row["payload"] for row in state.writer.rows("public_meta_" + collection)] == project(
            list(getattr(state.runtime, collection)))


@pytest.mark.parametrize("fault", ["terminal_attempt", "artifact_attempt", "origin", "physical_binding",
                                  "deployment_count", "deployment_binding", "policy_params"])
def test_final_census_refuses_incomplete_or_misbound_completion(fault):
    state = census_harness(fault)
    with pytest.raises(ValueError, match="roster|coverage|binding|deployment"):
        state.census()
    assert not state.writer.rows("study_completion_census")


def test_default_projection_preserves_typed_mapping_keys_and_pandas_schema():
    from tools.q121_runtime.carry167_public_projection import public_value
    mapping = public_value({0: {"period": 7}, "0": {"period": 14}})
    assert mapping == dict(kind="typed_mapping", items=((0, dict(period=7)), ("0", dict(period=14))))
    index = pd.date_range("2026-01-01", periods=2, freq="D", tz="UTC", name="day")
    frame = pd.DataFrame(dict(nullable=pd.array([1, pd.NA], dtype="Int64"),
        returns=np.array([-0.0, np.nan])), index=index)
    frame.columns.name = "metric"
    frame.attrs["source"] = {0: "kept-int-key"}
    payload = public_value(frame)
    chunk = ColumnarResearchTableV1.from_records(table_name="projection", chunk_id="typed-pandas",
        records=[dict(payload=payload)])
    restored = chunk.to_records()[0]["payload"]
    assert restored["index"]["name"] == "day"
    assert restored["index"]["nanoseconds"].tolist() == index.as_unit("ns").asi8.tolist()
    assert restored["columns"]["name"] == "metric"
    assert restored["data"][0]["dtype"]["text"] == "Int64"
    assert restored["data"][0]["values"][1] == dict(kind="pandas_null", value="NA")
    assert restored["data"][1]["values"][0]["data"] == np.float64(-0.0).tobytes()
    assert restored["attrs"]["source"]["items"] == ((0, "kept-int-key"),)


def test_actual_meta_entry_refuses_injected_serializer_without_import(h, monkeypatch):
    original = builtins.__import__
    def deny(name, *args, **kwargs):
        if name == "quantbt.optimization.meta_selection.runtime":
            pytest.fail("custom serialization must be rejected before actual runtime import")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", deny)
    with pytest.raises(ValueError, match="original serializers/clock"):
        with provenance.capture_meta(h.sink, expected_fold_ids=(0,)):
            pytest.fail("actual body is not admitted")


def test_partial_closed_work_is_retained_without_a_success_claim(h):
    capture = FakeWorkCapture()
    capture.financial = None
    capture.work.payload.update(coverage_complete=False, counters_available=False)
    ledger = h.sink.export_work(capture, require_complete=False)
    assert ledger["coverage_complete"] is False and ledger["counters_available"] is False
    assert h.writer.rows("actual_source_records")
    assert keyed(h.writer, "actual_work_summaries")["financial"] == dict(status="UNAVAILABLE_NO_SNAPSHOT")
    assert not h.writer.rows("study_completion_census")


@pytest.mark.parametrize("fault", ["native_identity", "public_fold", "request_contract", "extra_account"])
def test_public_and_physical_census_never_accepts_unmatched_identity(fault):
    if fault == "native_identity":
        state = harness()
        public = public_result(state)
        public.result.native = object()
        with pytest.raises(ValueError, match="native owner"):
            state.sink.export_public(public.result)
        assert not state.sink.public
        return
    state = census_harness()
    if fault == "public_fold": state.sink.public_folds = (99,)
    elif fault == "request_contract": state.sink.dispatches[1]["request_contract"] = "wrong-request"
    else: state.writer.accounts[1] = deepcopy(state.writer.accounts[0])
    with pytest.raises(ValueError, match="exports|census|binding"):
        state.census()
    assert not state.writer.rows("study_completion_census")
