"""Authored coordination witnesses only; never a native/public study qualification."""

import ast
import builtins
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
from time import time
from types import ModuleType, SimpleNamespace as NS

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tools/q121_runtime/carry167_coordinator.py"
BINDINGS = ROOT / "tools/q121_runtime/carry167_coordinator_bindings.py"
WORK_CAPTURE = ROOT / "src/quantbt/optimization/work_capture.py"
EXPECTED_OPS = frozenset({"scope", "writer", "sink", "capture", "record", "meta", "history",
    "deployment", "execute", "parity", "oracle", "attempts", "report", "save", "readback",
    "summary", "param_ranges"})
TABLES = ("trials", "evaluations", "analysis", "objective_components", "selection",
    "deployment", "replay", "performance", "financial", "authored_late_table")


class OriginalFailure(RuntimeError):
    pass


class CustodyFailure(RuntimeError):
    pass


@dataclass(frozen=True)
class AuthoredLimits:
    max_bytes: int = 32 * 1024**2
    max_object_bytes: int = 64 * 1024**2
    max_records: int = 32768
    max_accounts: int = 8192


class SourceHarness:
    """Only work_capture is a real non-stdlib dependency; relative owners are authored."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.imports, self.loaded = [], []
        self.seal = None
        self.verified = []
        self.admitted, self.admission_error = [], None
        self.work_capture = self.load("_carry167_authored_work_capture", WORK_CAPTURE)
        self.module = self.load("_carry167_authored_coordinator", SOURCE)

    def load(self, name, path):
        module = ModuleType(name)
        module.__file__, module.__package__ = str(path), "_carry167_authored"
        module.__dict__["__builtins__"] = {**vars(builtins), "__import__": self.import_module}
        self.monkeypatch.setitem(sys.modules, name, module)
        self.loaded.append(path)
        exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
        return module

    def import_module(self, name, globals=None, locals=None, fromlist=(), level=0):
        self.imports.append((name, tuple(fromlist or ()), level))
        if level:
            if level == 1 and name == "carry167_study_archive" and tuple(fromlist) == ("Limits",):
                return NS(Limits=AuthoredLimits)
            if level == 1 and name == "carry167_full_lane" and tuple(fromlist) == ("verify",):
                return NS(verify=self.verify)
            if level == 1 and name == "carry167_full_run" and tuple(fromlist) == ("worker_admission",):
                return NS(worker_admission=self.admit)
            raise AssertionError("forbidden actual/default relative import: " + name)
        if name == "quantbt.optimization.work_capture":
            assert set(fromlist) <= {"_exception_type", "_safe_note"}
            return self.work_capture
        if name.split(".")[0] not in sys.stdlib_module_names:
            raise AssertionError("forbidden backend/optimizer/default import: " + name)
        return builtins.__import__(name, globals, locals, fromlist, level)

    def verify(self, context):
        self.verified.append(context)
        assert self.seal is not None
        return self.seal

    def admit(self, context, name, sealed):
        assert name == "study-carry-mode4" and sealed is self.seal
        self.admitted.append((context, name, sealed))
        if self.admission_error is not None:
            raise self.admission_error


class AuthoredArtifact:
    def __init__(self):
        self.table_names = TABLES
        self.visited = []
        self.tables = {}
        for name in TABLES:
            if name == "trials":
                rows = [tuple(dict(fold_id=fold, attempt=attempt,
                    disposition=("DUPLICATE" if attempt < 16 else
                        "PRUNED_UNDEFINED_IS" if attempt < 24 else "AUTHORED_EVALUATED"))
                    for attempt in range(128)) for fold in range(28)]
            else:
                rows = [(dict(authored=True, table=name, value=None),),
                    (dict(authored=True, table=name, value=-2.5),), ()]
            self.tables[name] = tuple(NS(table_name=name, chunk_id=f"{name}:{index}", rows=part)
                for index, part in enumerate(rows))
        self.run_manifest = dict(authored=True, seed=731, sampler="legacyTPE")
        self.search_space_manifest = dict(base_labels=16, include_union_winners=True)
        self.instrument_manifest = dict(symbol="ETHUSDT", interval="1h")

    def chunks(self, name):
        for chunk in self.tables[name]:
            self.visited.append(chunk.chunk_id)
            yield chunk


class AuthoredResult:
    def __init__(self, harness, return_id, metadata=None):
        self.harness, self.return_id = harness, return_id
        self.metadata = {} if metadata is None else metadata
        self.metrics = dict(authored=True, return_id=return_id, net_return=-0.125,
            raw_sharpe=None, metric_status="UNDEFINED", metric_reason="AUTHORED_SHORT_SAMPLE")
        self.account = dict(authored=True, return_id=return_id, nav=875.0,
            original_fills=3, bankruptcy_at_ns=None)

    def full_report(self):
        self.harness.call("full_report", self.return_id, id(self))
        return self.metrics


class FakeWriter:
    """In-memory records and create-only metadata, all confined to pytest tmp_path."""

    def __init__(self, harness, root, *, binding, limits):
        self.harness, self.root, self.binding, self.limits = harness, root, binding, limits
        self.cold = root.name == "failure-work"
        self.records, self.finalizations = [], []
        self.closed = self.poisoned = False
        root.relative_to(harness.tmp_path)
        root.mkdir()
        self.archived = None

    def append(self, table, key, payload):
        assert not self.closed and not self.poisoned
        self.records.append((table, key, payload))
        self.harness.note("archive_record", self.cold, table, key, id(payload))

    def finalize(self, *, expected_chunks):
        self.harness.call("finalize:cold" if self.cold else "finalize", expected_chunks)
        assert not self.closed and not self.poisoned
        self.finalizations.append(expected_chunks)
        sink = self.harness.sinks[1 if self.cold else 0]
        assert expected_chunks == sink.chunks
        path = self.root / "manifest.json"
        metadata = dict(status="AUTHORED_METADATA_ONLY", record_count=len(self.records),
            chunks=expected_chunks, original_return_ids=list(self.harness.return_ids))
        self.harness.write_json(path, metadata)
        self.archived = dict(metadata, manifest_path=str(path),
            manifest_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)
        self.closed = True
        return self.archived


class FakeSink:
    def __init__(self, harness, writer):
        self.harness, self.writer, self.cold = harness, writer, writer.cold
        self.chunks, self.values, self.exports, self.work_calls, self.census_calls = {}, {}, [], [], []
        self.poisoned = False

    def append(self, table, key, payload):
        assert not self.poisoned
        self.writer.append(table, key, payload)

    def value(self, table, key, payload):
        self.harness.call("value", table, key, id(payload))
        self.values[table, key] = payload
        self.append(table, key, payload)

    def export_public(self, result):
        h = self.harness
        artifact = result.metadata["walk_forward"]["research_audit"]
        meta = result.metadata["walk_forward"]["meta_selection"]
        self.exports.append((result, artifact, meta))
        h.note("export_public", id(result), id(artifact), id(meta))
        self.append("original_account_relation", result.return_id,
            dict(original_return_id=result.return_id, python_return_id=id(result)))
        self.append("public_late_metadata", "original", result.metadata)
        for name in artifact.table_names:
            for chunk in artifact.chunks(name):
                self.append(name, chunk.chunk_id, chunk)
                self.chunks[chunk.chunk_id] = dict(table=name, rows=len(chunk.rows))
        for name in ("run_manifest", "search_space_manifest", "instrument_manifest"):
            self.append("source_manifests", name, getattr(artifact, name))
        h.note("export_public:complete", id(result))
        try:
            h.trip("export_public")
        except BaseException:
            self.poisoned = self.writer.poisoned = True
            raise
        return h.export_return

    def export_work(self, capture, *, require_complete=True):
        h = self.harness
        h.call("export_work:cold" if self.cold else "export_work", id(capture), require_complete)
        assert capture is h.capture_return
        assert all(scope.closed for scope in (h.capture_return, h.recorder_return, h.meta_return))
        self.work_calls.append((capture, require_complete))
        for table, parts in h.work_chunks.items():
            for index, rows in enumerate(parts):
                key = f"{table}:{index}"
                self.append(table, key, rows)
                self.chunks[key] = dict(table=table, rows=len(rows))
        return h.ledger_return if require_complete else h.available_work_return

    def final_census(self, *, recorder, expected_fold_ids, attempts_per_fold, work_ledger):
        h = self.harness
        h.call("final_census", id(recorder), expected_fold_ids, attempts_per_fold, id(work_ledger))
        assert recorder is h.recorder_return and recorder.closed
        assert expected_fold_ids == tuple(range(28)) and attempts_per_fold == 128
        assert work_ledger is h.ledger_return and self.work_calls == [(h.capture_return, True)]
        assert self.exports[0][0] is h.original
        assert len(h.return_ids) == 5 and len(set(h.return_ids)) == 5
        self.census_calls.append((recorder, expected_fold_ids, attempts_per_fold, work_ledger))
        return h.census_return


class AuthoredOps:
    def __init__(self, source_harness, tmp_path, folds):
        self.source_harness, self.subject, self.tmp_path = source_harness, source_harness.module, tmp_path
        self.output = tmp_path / "authored-study"
        self.log, self.errors, self.writers, self.sinks, self.return_ids, self.created = [], {}, [], [], [], []
        self.counts, self.active, self.payloads, self.readback_seen = Counter(), [], [], []
        self.capture_return = NS(closed=False)
        self.recorder_return = NS(closed=False)
        self.meta_return = NS(closed=False)
        self.export_return = object()
        self.history_return = NS(authored=True, clock=None, symbol="ETHUSDT", interval="1h")
        self.run_binding = dict(run_id="authored-carry-source-only", python_producer_revision="a" * 64)
        self.native_binding = dict(authored=True, native_loaded=False)
        self.limits = AuthoredLimits()
        self.param_ranges = {"funding_lookback": (3, 60, 3), "entry_bps": (0.0, 2.0, 0.1)}
        self.artifact = AuthoredArtifact()
        records = tuple(dict(fold_id=fold, selected_params=dict(funding_lookback=3, entry_bps=0.1),
            native_selected_params=dict(funding_lookback=6, entry_bps=0.2)) for fold in range(28))
        metadata = dict(walk_forward=dict(research_audit=self.artifact,
            meta_selection=dict(records=records, base_labels=16, include_union_winners=True,
                late_origin_metadata=dict(undefined=None, negative_economics=-0.125))),
            late_public_metadata=dict(authored=True, empty=[], undefined=None))
        self.original = AuthoredResult(self, "authored-original-public-return", metadata)
        self.replay_returns = {(label, retention): AuthoredResult(self, f"authored-{label}-{retention}")
            for label in ("applied", "same-pool-native") for retention in ("score", "audit")}
        self.attempts_return = dict(authored=True, proposal_slots=3584, folds=28,
            attempts_per_fold=128, duplicate_proposals=448, pruned_undefined_is=224)
        self.ledger_return = dict(status="AUTHORED_CLOSED_WORK_NOT_NATIVE_EVIDENCE", native_invocations=73,
            counters=dict(financial_account_starts=73, proposal_slots=3584, undefined_observations=28))
        self.available_work_return = dict(self.ledger_return, status="AUTHORED_AVAILABLE_PREFIX_NOT_COMPLETE")
        self.census_return = dict(authored=True, fold_ids=list(range(28)), original_return_id=self.original.return_id,
            proposal_slots=3584, maximum_windows_ceiling=4121, financial_account_starts=73,
            continuous_applied_accounts=1, independent_is_accounts="SEPARATE", selected_replays=4)
        self.support_return = dict(status="AUTHORED_R_Q_CONSISTENCY_SUPPORT", R=None, Q=-0.25,
            consistency=dict(undefined=28), support=[dict(value=None, reason="AUTHORED_UNDEFINED")],
            negative_economics=-0.125)
        self.readback_return = dict(status="AUTHORED_COMPLETE_RECORD_STREAM_NOT_ACTUAL", records=0)
        self.parity_returns, self.oracle_returns = [], []
        self.work_chunks = {
            "actual_source_records": ((dict(authored=True, source="original"),), ()),
            "actual_financial_records": ((dict(authored=True, accounts=73),), (dict(undefined=None),)),
            "actual_lineage_records": ((dict(authored=True, original_return_id=self.original.return_id),), ()),
            "actual_work_work_units": ((dict(authored=True, proposals=3584),), (dict(native_invocations=73),)),
        }
        wf = NS(optimization_mode="mode_4_is_only_robust", optimization_schedule="per_fold_causal",
            optuna_trials=128, random_seed=731, optuna_early_stopping=None, sampler_config=None,
            sampler_warm_start=(), is_subperiods=1, top_is_fraction=0.10, flat_selector="medoid",
            flat_eps=0.15, flat_min_samples=3, window_mode="rolling", train_window="730D",
            split_frequency="monthly", target_mode="event_driven", calendar_contract="exact_v2",
            fold_account_policy="carry_position", candidate_selection_metric="is_only_robust",
            meta_selection=NS(mode="active", learner="ridge_origin_sum_v1", lambda_reg=10.0,
                min_matured_origins=12, q_hat_floor=-0.10, label_observer=True, full_ranking=True),
            metadata=dict(deterministic_is_shard_reuse="no_rng_v1",
                financial_undefined_is_policy="prune_undefined_v1", financial_undefined_oos_policy="preserve_undefined_v1",
                research_retention="full_trial_ledger", financial_retention="score"))
        frame = pd.DataFrame(index=pd.date_range(folds[0].train_index[0], folds[-1].test_index[-1], freq="h"))
        frame.attrs["authored_gaps"] = ("authored-source-gap-not-filled",)
        facts = NS(authored=True, symbol="ETHUSDT", interval="1h", source_identity="c" * 64,
            gaps=frame.attrs["authored_gaps"])
        endpoint = NS(config=NS(walkforward_config=wf), backtest=self.backtest)
        self.inputs = self.subject.StudyInputs(frame, facts, endpoint,
            tuple(NS(**vars(fold)) for fold in folds), "a" * 64, "b" * 64, "c" * 64)
        self.ops = NS(scope=self.subject.AUTHORED, writer=self.writer, sink=self.sink, capture=self.capture,
            record=self.record, meta=self.meta, history=self.history, deployment=self.deployment,
            execute=self.execute, parity=self.parity, oracle=self.oracle, attempts=self.attempts,
            report=self.report, save=self.save, readback=self.readback, summary=self.summary,
            param_ranges=self.param_ranges)

    def note(self, name, *args):
        self.counts[name] += 1
        self.log.append((name, *args))

    def trip(self, name):
        if name in self.errors:
            raise self.errors[name]

    def call(self, name, *args):
        self.note(name, *args)
        self.trip(name)

    def write_json(self, path, value):
        path.relative_to(self.tmp_path)
        assert path.parent.is_dir() and not path.is_symlink()
        with path.open("x", encoding="ascii") as stream:
            json.dump(value, stream, sort_keys=True, ensure_ascii=True, allow_nan=False)
        self.created.append(path)

    def save(self, path, value):
        self.call("save:" + path.name, id(value))
        self.write_json(path, value)

    def writer(self, root, *, binding, limits):
        self.call("writer:cold" if root.name == "failure-work" else "writer", str(root), id(binding), id(limits))
        writer = FakeWriter(self, root, binding=binding, limits=limits)
        self.writers.append(writer)
        return writer

    def sink(self, writer):
        self.call("sink:cold" if writer.cold else "sink", id(writer))
        sink = FakeSink(self, writer)
        self.sinks.append(sink)
        return sink

    @contextmanager
    def scope(self, name, value):
        self.call("enter:" + name)
        self.active.append(name)
        try:
            yield value
        finally:
            assert self.active.pop() == name
            value.closed = True
            self.note("exit:" + name)

    def capture(self, binding, native):
        assert binding is self.run_binding and native is self.native_binding
        return self.scope("capture", self.capture_return)

    def record(self, sink, binding):
        assert sink is self.sinks[0] and binding is self.run_binding
        return self.scope("record", self.recorder_return)

    def meta(self, sink, folds):
        assert sink is self.sinks[0] and folds == tuple(range(28))
        return self.scope("meta", self.meta_return)

    def history(self, inputs, output, sink):
        self.call("history", id(inputs), output, id(sink))
        assert inputs is self.inputs and output == self.output and type(output) is type(self.tmp_path)
        assert sink is self.sinks[0] and self.active == ["capture", "record", "meta"]
        return self.history_return

    def backtest(self, *, data, param_ranges, meta_history):
        self.note("backtest", id(data), id(param_ranges), id(meta_history))
        assert data is self.inputs.frame and param_ranges is self.param_ranges
        assert meta_history is self.history_return and self.active == ["capture", "record", "meta"]
        for table in ("native_outputs", "trial_prefix", "meta_prefix"):
            self.sinks[0].append(table, "original-prefix", dict(authored=True, return_id=self.original.return_id))
        self.trip("backtest")
        self.return_ids.append(id(self.original))
        self.note("backtest:return", id(self.original))
        return self.original

    def attempts(self, artifact, mode, folds):
        self.call("attempts", id(artifact), mode, id(folds))
        assert artifact is self.artifact and mode == "mode4"
        assert tuple(fold.fold_id for fold in folds) == tuple(range(28))
        rows = [row for chunk in artifact.tables["trials"] for row in chunk.rows]
        assert Counter(row["fold_id"] for row in rows) == {fold: 128 for fold in range(28)}
        return self.attempts_return

    def deployment(self, inputs, params):
        self.call("deployment", id(inputs), params)
        assert inputs is self.inputs and set(params) == set(range(28))
        payload = NS(inputs=inputs, params=params, ordinal=len(self.payloads))
        self.payloads.append(payload)
        return payload

    def execute(self, inputs, payload, retention, label):
        self.note("execute", id(inputs), id(payload), retention, label)
        assert inputs is self.inputs and payload is self.payloads[-1]
        assert self.active == ["capture", "record", "meta"]
        result = self.replay_returns[label, retention]
        self.sinks[0].append("native_outputs", result.return_id,
            dict(authored=True, return_id=result.return_id, python_return_id=id(result)))
        self.trip("execute")
        self.return_ids.append(id(result))
        self.note("execute:return", id(result))
        return result

    def parity(self, left, right):
        self.call("parity", id(left), id(right))
        receipt = dict(authored=True, left_return_id=left.return_id, right_return_id=right.return_id)
        self.parity_returns.append(receipt)
        return receipt

    def oracle(self, result, payload, facts):
        self.call("oracle", id(result), id(payload), id(facts))
        assert facts is self.inputs.facts and any(payload is item for item in self.payloads)
        receipt = dict(authored=True, return_id=result.return_id, accounting="AUTHORED_NOT_ACTUAL_FILLS")
        self.oracle_returns.append(receipt)
        return receipt

    def report(self, result, output):
        self.call("report", id(result), output)
        assert result is self.original and output == self.output and not self.active
        return self.support_return

    def summary(self, result):
        self.call("summary", id(result))
        return result.account

    def readback(self, writer, archived):
        self.call("readback", id(writer), id(archived))
        assert writer is self.writers[0] and writer.closed and archived is writer.archived
        assert (self.output / "archive.json").is_file()
        for record in writer.records:
            self.readback_seen.append(id(record))
        self.readback_return["records"] = len(self.readback_seen)
        return self.readback_return

    def coordinate(self, **kwargs):
        return self.subject.coordinate(self.inputs, self.output, ops=self.ops,
            run_binding=self.run_binding, native_binding=self.native_binding, limits=self.limits, **kwargs)

    def positions(self, name):
        return [index for index, event in enumerate(self.log) if event[0] == name]


@pytest.fixture(scope="module")
def authored_folds():
    boundaries = pd.date_range("2022-01-01", "2024-05-01", freq="MS", tz="UTC")
    return tuple(NS(fold_id=index, train_index=pd.date_range(end=left, periods=730 * 24, freq="h"),
        test_index=pd.date_range(left + pd.Timedelta(hours=1), right, freq="h"))
        for index, (left, right) in enumerate(zip(boundaries, boundaries[1:])))


@pytest.fixture
def h(monkeypatch, tmp_path, authored_folds):
    return AuthoredOps(SourceHarness(monkeypatch), tmp_path, authored_folds)


def test_authored_inputs_freeze_calendar_search_ridge_and_import_boundary(h):
    assert h.subject.validate(h.inputs) == h.inputs.folds
    assert h.subject.AUTHORED == "AUTHORED_INJECTED_NO_NATIVE"
    assert set(vars(h.ops)) == h.subject.OPS == EXPECTED_OPS
    assert h.subject.CONTRACT == dict(recipe="q121-public-carry-committed-risk-v3",
        mode="mode_4_is_only_robust", schedule="per_fold_causal", folds=28, attempts_per_fold=128,
        proposals=3584, maximum_windows=4121, seed=731, train_window="730D", selected_replays=4)
    wf = h.inputs.endpoint.config.walkforward_config
    assert (wf.sampler_config, wf.sampler_warm_start, wf.optuna_early_stopping) == (None, (), None)
    assert h.history_return.clock is None
    assert h.artifact.run_manifest["sampler"] == "legacyTPE"
    assert h.artifact.search_space_manifest == dict(base_labels=16, include_union_winners=True)
    assert all(len(fold.train_index) == 17520 for fold in h.inputs.folds)
    assert [fold.test_index[0].month for fold in h.inputs.folds[:13]] == list(range(1, 13)) + [1]
    assert h.inputs.facts.gaps is h.inputs.frame.attrs["authored_gaps"]
    assert h.source_harness.loaded == [WORK_CAPTURE, SOURCE]
    assert [name for name, _, _ in h.source_harness.imports if name.startswith("quantbt")] == [
        "quantbt.optimization.work_capture"]
    for name in ("quantbt.backends.financial_wfo_runtime", "quantbt.walkforward", "optuna",
            "quantbt.optimization", "examples.q121_public_carry"):
        with pytest.raises(AssertionError, match="forbidden"):
            h.source_harness.import_module(name)
    assert not h.counts and not h.output.exists()


def test_incomplete_or_augmented_operation_namespaces_fail_before_finance(h):
    original = dict(vars(h.ops))
    missing = {name: value for name, value in original.items() if name != "oracle"}
    extra = dict(original, clock=lambda: pytest.fail("an authored clock must not be invoked"))
    for namespace in (missing, extra):
        h.ops = NS(**namespace)
        with pytest.raises(ValueError, match="complete original or authored source bindings"):
            h.coordinate()
    assert not h.counts and not h.output.exists()


def test_injected_actual_scope_cannot_spoof_runtime_admission(h):
    h.ops.scope = h.subject.ACTUAL
    before = list(h.source_harness.imports)
    for token in (None, object()):
        with pytest.raises(ValueError, match="actual source scope requires the admitted runtime entry"):
            h.coordinate(_runtime_token=token)
    assert h.source_harness.imports == before
    assert not h.counts and not h.output.exists() and not h.writers


def test_one_original_backtest_and_four_replays_archive_before_all_checkers(h):
    summary = h.coordinate()
    assert h.counts["history"] == h.counts["backtest"] == h.counts["attempts"] == 1
    assert h.counts["deployment"] == 2 and h.counts["execute"] == 4
    assert h.counts["parity"] == 3 and h.counts["oracle"] == 2
    records = h.original.metadata["walk_forward"]["meta_selection"]["records"]
    for index, field in enumerate(("selected_params", "native_selected_params")):
        assert all(h.payloads[index].params[row["fold_id"]] is row[field] for row in records)
    executes = [event for event in h.log if event[0] == "execute"]
    assert [(event[3], event[4]) for event in executes] == [
        ("score", "applied"), ("audit", "applied"),
        ("score", "same-pool-native"), ("audit", "same-pool-native")]
    assert executes[0][2] == executes[1][2] != executes[2][2] == executes[3][2]
    assert h.return_ids == [id(h.original)] + [id(h.replay_returns[label, retention])
        for label in ("applied", "same-pool-native") for retention in ("score", "audit")]
    assert h.positions("backtest:return")[0] < h.positions("export_public:complete")[0] < h.positions("attempts")[0]
    assert all(h.positions("export_public:complete")[0] < position
        for stage in ("attempts", "parity", "oracle") for position in h.positions(stage))
    saved = {event[3]: index for index, event in enumerate(h.log)
        if event[:3] == ("archive_record", False, "native_outputs")}
    for label in ("applied", "same-pool-native"):
        score, audit = (h.replay_returns[label, retention] for retention in ("score", "audit"))
        check = next(index for index, event in enumerate(h.log)
            if event == ("parity", id(score), id(audit)))
        assert saved[score.return_id] < check and saved[audit.return_id] < check
    applied, native = summary["applied"], summary["same_pool_native"]
    assert applied["parity"] is h.parity_returns[0] and applied["oracle"] is h.oracle_returns[0]
    assert applied["original_final_parity"] is h.parity_returns[1]
    assert native["parity"] is h.parity_returns[2] and native["oracle"] is h.oracle_returns[1]
    assert native["original_final_parity"] is None
    assert applied["account"] is h.replay_returns["applied", "score"].account
    assert native["account"] is h.replay_returns["same-pool-native", "score"].account
    assert not any("optimize" in event[0] or "fit" in event[0] for event in h.log)


def test_complete_source_work_census_readback_and_final_original_references(h):
    summary = h.coordinate()
    sink, writer = h.sinks[0], h.writers[0]
    expected = [chunk.chunk_id for name in TABLES for chunk in h.artifact.tables[name]]
    assert h.artifact.visited == expected
    assert sink.exports[0][0] is h.original and sink.exports[0][1] is h.artifact
    assert sink.exports[0][2] is h.original.metadata["walk_forward"]["meta_selection"]
    assert set(sink.chunks) == set(expected) | {
        f"{table}:{index}" for table, parts in h.work_chunks.items() for index in range(len(parts))}
    assert any(row["rows"] == 0 for row in sink.chunks.values())
    assert [event[0] for event in h.log if event[0].startswith("exit:")] == [
        "exit:meta", "exit:record", "exit:capture"]
    ordered = ["exit:capture", "export_work", "final_census", "report", "finalize",
        "save:archive.json", "readback", "save:result.unqualified.json"]
    assert [h.positions(stage)[0] for stage in ordered] == sorted(h.positions(stage)[0] for stage in ordered)
    assert len(sink.census_calls) == 1 and h.counts["export_work"] == h.counts["finalize"] == 1
    assert writer.binding is h.run_binding and writer.limits is h.limits
    assert writer.finalizations == [sink.chunks]
    assert h.readback_seen == [id(record) for record in writer.records]
    assert summary["archive_readback"] is h.readback_return
    assert summary["archive"] is writer.archived and h.readback_return["records"] == len(writer.records)
    assert summary["attempts"] is h.attempts_return and summary["support"] is h.support_return
    assert summary["source_census"] is h.census_return and summary["original_account"] is h.original.account
    assert summary["actual_counters"] is h.ledger_return["counters"]
    assert summary["actual_native_invocations"] == 73
    assert summary["actual_native_invocations"] not in (summary["proposals"], summary["maximum_windows"])
    assert summary["status"] == "PASS_AUTHORED_COORDINATOR_NOT_ACTUAL_STUDY"
    assert summary["execution_scope"] == "AUTHORED_INJECTED_NO_NATIVE"
    assert summary["whole_phase_qualified"] is summary["public_speedup_qualified"] is False
    assert summary["publication"] == "NOT_AUTHORIZED" and summary["checkpoint_recovery"] == "NOT_PROVIDED"
    assert summary["market_identity"] == h.inputs.market_identity
    assert summary["custody_identity"] == h.inputs.custody_identity
    assert summary["source_identity"] == h.inputs.source_identity
    assert sink.values["study_reports", "original_final_metrics"] is h.original.metrics
    assert sink.values["study_reports", "support"] is h.support_return
    assert sink.values["study_reports", "preseal_summary"] is summary
    assert h.support_return["R"] is None and h.support_return["negative_economics"] < 0
    persisted = json.loads((h.output / "result.json").read_bytes())
    assert persisted == summary
    assert (h.output / "result.json").stat().st_size <= 256 * 1024
    candidate = h.output / "result.unqualified.json"
    assert candidate.read_bytes() == (h.output / "result.json").read_bytes()
    assert candidate.stat().st_ino == (h.output / "result.json").stat().st_ino
    assert all(path.is_relative_to(h.tmp_path) and path.suffix == ".json" for path in h.created)
    assert not (h.output / "failure.json").exists() and len(h.writers) == 1


@pytest.mark.parametrize("change", ["attempts", "ridge"])
def test_method_mismatches_fail_before_writer_or_original_finance(h, change):
    wf = h.inputs.endpoint.config.walkforward_config
    if change == "attempts":
        wf.optuna_trials = 127
    else:
        wf.meta_selection.lambda_reg = 9.0
    with pytest.raises(ValueError, match="frozen method|RidgeV1"):
        h.coordinate()
    assert not h.counts and not h.output.exists()


@pytest.mark.parametrize("change", ["short_train", "oos_gap"])
def test_calendar_mismatches_fail_before_writer_or_original_finance(h, change):
    fold = h.inputs.folds[1]
    if change == "short_train":
        fold.train_index = fold.train_index[:-1]
    else:
        fold.test_index = fold.test_index[1:]
    with pytest.raises(ValueError, match="28monthly/730D|continuous original OOS"):
        h.coordinate()
    assert not h.counts and not h.output.exists()


@pytest.mark.parametrize("name,value", [("research_retention", "selected_only"),
    ("financial_undefined_oos_policy", "raise")])
def test_metadata_mismatches_fail_before_writer_or_original_finance(h, name, value):
    h.inputs.endpoint.config.walkforward_config.metadata[name] = value
    with pytest.raises(ValueError, match="retention/reuse/undefined policies"):
        h.coordinate()
    assert not h.counts and not h.output.exists()


def test_missing_mandatory_final_table_retains_failure_and_never_replays(h):
    h.artifact.table_names = tuple(name for name in TABLES if name != "financial")
    with pytest.raises(ValueError, match="mandatory final research tables missing"):
        h.coordinate()
    assert h.counts["backtest"] == 1 and h.counts["execute"] == h.counts["attempts"] == 0
    assert h.counts["export_work:cold"] == 1 and h.counts["finalize"] == 0
    assert h.sinks[0].exports[0][0] is h.original
    assert h.positions("export_public:complete")[0] < h.positions("export_work:cold")[0]
    assert h.writers[0].records
    assert not (h.output / "result.json").exists()
    assert json.loads((h.output / "failure.json").read_bytes())["status"] == "FAIL_RETAINED_NO_RETRY"


def test_summary_overflow_retains_exact_unqualified_bytes_without_success_name(h):
    h.support_return["overflow_fixture"] = "retained-not-truncated" * 15000
    with pytest.raises(ValueError, match="summary overflow retained without success publication"):
        h.coordinate()
    candidate = h.output / "result.unqualified.json"
    assert candidate.stat().st_size > 256 * 1024
    assert json.loads(candidate.read_bytes())["support"]["overflow_fixture"] == h.support_return["overflow_fixture"]
    assert not (h.output / "result.json").exists()
    assert json.loads((h.output / "failure.json").read_bytes())["status"] == "FAIL_RETAINED_NO_RETRY"
    assert h.counts["backtest"] == 1 and h.counts["execute"] == 4


def test_source_seal_includes_executable_public_recipe_dependencies():
    tree = ast.parse((ROOT / "tools/q121_runtime/carry167_coordinator_lane.py").read_bytes())
    seal = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "seal")
    command = next(node for node in ast.walk(seal) if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute) and node.func.attr == "check_output")
    literals = {node.value for node in ast.walk(command.args[0]) if isinstance(node, ast.Constant)
        and isinstance(node.value, str)}
    assert {"src", "rust", "tools", "examples"} <= literals


@pytest.mark.parametrize("stage", ["backtest", "attempts", "parity", "oracle", "report", "readback"])
def test_original_checker_report_and_readback_errors_never_retry(h, stage):
    error = h.errors[stage] = OriginalFailure("authored original " + stage)
    with pytest.raises(OriginalFailure) as caught:
        h.coordinate()
    assert caught.value is error and h.counts[stage] == 1 and h.counts["backtest"] == 1
    expected_replays = 0 if stage in ("backtest", "attempts") else 2 if stage in ("parity", "oracle") else 4
    assert h.counts["execute"] == expected_replays
    assert not h.active and all(scope.closed for scope in (h.capture_return, h.recorder_return, h.meta_return))
    assert h.counts["writer:cold"] == h.counts["export_work:cold"] == h.counts["finalize:cold"] == 1
    assert h.sinks[1].work_calls == [(h.capture_return, False)]
    assert h.writers[1].root == h.output / "failure-work" and h.writers[1].closed
    receipt = json.loads((h.output / "failure.json").read_bytes())
    assert receipt["status"] == "FAIL_RETAINED_NO_RETRY"
    assert receipt["exception_type"].endswith(".OriginalFailure")
    assert receipt["completed_attempt_ledger"] == "NOT_IMPLIED"
    assert receipt["checkpoint_recovery"] == "NOT_PROVIDED"
    assert receipt["cold_work_archive"] == h.writers[1].archived
    assert not (h.output / "result.json").exists()
    assert h.counts["readback"] == (1 if stage == "readback" else 0)
    assert h.counts["finalize"] == (1 if stage == "readback" else 0)


def test_poisoned_main_sink_gets_separate_closed_failure_work_custody(h):
    error = h.errors["export_public"] = OriginalFailure("authored poisoned main sink")
    with pytest.raises(OriginalFailure) as caught:
        h.coordinate()
    assert caught.value is error and h.sinks[0].poisoned and h.writers[0].poisoned
    assert h.counts["backtest"] == 1 and h.counts["execute"] == h.counts["attempts"] == 0
    assert not h.sinks[0].work_calls and not h.writers[0].closed
    cold = h.writers[1]
    assert cold is not h.writers[0] and not cold.poisoned and cold.closed
    assert cold.binding["run"] is h.run_binding and cold.binding["failure"].endswith(".OriginalFailure")
    assert cold.limits == AuthoredLimits(max_bytes=64 * 1024**2, max_records=16384, max_accounts=1)
    assert h.sinks[1].work_calls == [(h.capture_return, False)]
    assert {table for table, _, _ in cold.records} == set(h.work_chunks)
    assert {table for table, _, _ in h.writers[0].records} >= {"native_outputs", "trial_prefix", "meta_prefix"}
    assert h.artifact.visited == [chunk.chunk_id for name in TABLES for chunk in h.artifact.tables[name]]
    receipt = json.loads((h.output / "failure.json").read_bytes())
    assert receipt["work_status"] == "AUTHORED_AVAILABLE_PREFIX_NOT_COMPLETE"
    assert receipt["cold_work_archive"] == cold.archived
    assert not (h.output / "result.json").exists() and h.counts["finalize"] == 0


def test_original_error_wins_when_both_cold_custody_and_failure_receipt_fail(h):
    original = h.errors["export_public"] = OriginalFailure("authored original must win")
    h.errors["export_work:cold"] = CustodyFailure("authored cold work failure")
    h.errors["save:failure.json"] = CustodyFailure("authored failure receipt failure")
    with pytest.raises(OriginalFailure) as caught:
        h.coordinate()
    assert caught.value is original and h.sinks[0].poisoned and h.writers[0].poisoned
    notes = getattr(original, "__notes__", ())
    assert any("Carry failure-work custody:" in note and "CustodyFailure" in note for note in notes)
    assert any("Carry failure receipt:" in note and "CustodyFailure" in note for note in notes)
    assert h.counts["backtest"] == h.counts["writer:cold"] == h.counts["export_work:cold"] == 1
    assert h.counts["save:failure.json"] == 1 and h.counts["execute"] == h.counts["finalize:cold"] == 0
    assert not (h.output / "result.json").exists() and not h.active


@pytest.mark.parametrize("admission", ["source_only", "expired", "reused"])
def test_default_run_rejects_unadmitted_entries_before_actual_binding_import(h, admission):
    lane, root = h.tmp_path / "runtime-lane", h.tmp_path / "runtime-root"
    entry = lane / "commands/study-carry-mode4/entry.json"
    entry.parent.mkdir(parents=True)
    root.mkdir()
    context = NS(lane=lane, root=root, command=lambda name: ["authored-python", "-m", "source-lane", name],
        native_binding=lambda: pytest.fail("runtime denial must precede native binding"))
    h.write_json(entry, dict(command=context.command("study-carry-mode4"), financial_attempt_slots_debited=4121))
    h.source_harness.seal = dict(current_carry_contract=dict(h.subject.CONTRACT),
        runtime_admission=("SOURCE_ONLY_NOT_RUNTIME" if admission == "source_only" else
            "ADMITTED_CURRENT_CARRY_AFTER_ALL_GATES"), deadline=0 if admission == "expired" else time() + 3600)
    if admission == "reused":
        h.write_json(entry.with_name("receipt.json"), dict(status="AUTHORED_ALREADY_USED"))
    with pytest.raises(ValueError, match="fresh separately admitted current Carry runtime entry required"):
        h.subject.run(context)
    assert h.source_harness.verified == [context]
    assert not (root / ".maturin/q121-runtime-owner.lock").exists()
    assert not any(name == "carry167_coordinator_bindings" for name, _, _ in h.source_harness.imports)
    assert h.source_harness.loaded == [WORK_CAPTURE, SOURCE]
    assert not h.counts and not h.output.exists() and not (lane / "study").exists()


def admitted_context(h):
    lane, root = h.tmp_path / "runtime-lane", h.tmp_path / "runtime-root"
    root.mkdir()
    (root / ".maturin").mkdir()
    (lane / "commands/study-carry-mode4").mkdir(parents=True)
    context = NS(lane=lane, root=root, command=lambda name: ["authored-python", "-m", "source-lane", name])
    command = context.command("study-carry-mode4")
    h.write_json(lane / "commands/study-carry-mode4/entry.json",
        dict(command=command, financial_attempt_slots_debited=4121))
    h.write_json(root / ".maturin/q121-runtime-owner.lock",
        dict(pid=h.subject.os.getppid(), phase="Q121-16.7-current-carry", command=command))
    h.source_harness.seal = dict(current_carry_contract=dict(h.subject.CONTRACT),
        runtime_admission="ADMITTED_CURRENT_CARRY_AFTER_ALL_GATES", deadline=time() + 3600)
    return context


def test_current_carry_verifier_and_worker_gate_precede_actual_bindings(h):
    context = admitted_context(h)
    assert h.subject.require_runtime(context) is h.source_harness.seal
    assert h.source_harness.verified == [context]
    assert h.source_harness.admitted == [(context, "study-carry-mode4", h.source_harness.seal)]
    imports = [name for name, _, _ in h.source_harness.imports]
    assert imports.index("carry167_full_lane") < imports.index("carry167_full_run")
    assert "final166_visual_lane" not in imports and "carry167_coordinator_bindings" not in imports
    assert not h.counts and not h.output.exists()


@pytest.mark.parametrize("reason", ["missing predecessor", "capacity exhausted", "timeout exhausted"])
def test_existing_worker_gate_rejection_stops_before_bindings(h, reason):
    context = admitted_context(h)
    error = ValueError(reason)
    h.source_harness.admission_error = error
    with pytest.raises(ValueError) as caught:
        h.subject.run(context)
    assert caught.value is error and len(h.source_harness.admitted) == 1
    assert not any(name == "carry167_coordinator_bindings" for name, _, _ in h.source_harness.imports)
    assert not h.counts and not h.output.exists() and not (context.lane / "study").exists()


def test_public_meta_snapshots_have_one_complete_row_per_chunk_not_work_page_size():
    source = ROOT / "tools/q121_runtime/carry167_study_provenance.py"
    tree = ast.parse(source.read_bytes())
    owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "StudySink")
    method = next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == "rows")
    # Isolate the actual paging body; no provenance imports or writer lifecycle.
    method.decorator_list = []
    chunks = []

    def from_records(*, table_name, chunk_id, records):
        return NS(table_name=table_name, chunk_id=chunk_id, rows=tuple(records))

    def append(chunk):
        assert chunk.chunk_id not in sink.chunks
        sink.chunks[chunk.chunk_id] = dict(table=chunk.table_name, rows=len(chunk.rows))
        chunks.append(chunk)

    def no_import(*args, **kwargs):
        pytest.fail("paging witness must not import any runtime dependency")

    sink = NS(page_rows=128, chunks={}, check=lambda: None, project=lambda row: row, append_chunk=append)
    namespace = {"ColumnarResearchTableV1": NS(from_records=from_records),
        "__builtins__": {**vars(builtins), "__import__": no_import}}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), namespace)
    snapshots = [dict(ordinal=index, payload=dict(past_revisions=[
        dict(origin=origin, undefined=None, value=-1.0) for origin in range(index + 1)])) for index in range(3)]
    namespace["rows"](sink, "public_meta_snapshots", iter(snapshots))
    assert [len(chunk.rows) for chunk in chunks] == [1, 1, 1]
    assert [chunk.rows[0] for chunk in chunks] == snapshots
    assert all(chunks[index].rows[0] is row for index, row in enumerate(snapshots))
    work = [dict(unit=index, authored=True) for index in range(129)]
    namespace["rows"](sink, "actual_work_work_units", iter(work))
    pages = chunks[3:]
    assert [len(chunk.rows) for chunk in pages] == [128, 1]
    assert [row for chunk in pages for row in chunk.rows] == work
    assert all(chunk.table_name == "actual_work_work_units" for chunk in pages)
    assert len(sink.chunks) == 5 and sink.page_rows == 128


def test_actual_bindings_keep_original_owners_no_custom_clock_and_complete_reader():
    tree, coordinator = ast.parse(BINDINGS.read_bytes()), ast.parse(SOURCE.read_bytes())
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}

    def calls(node, name):
        return [item for item in ast.walk(node) if isinstance(item, ast.Call)
            and isinstance(item.func, ast.Name) and item.func.id == name]

    actual = functions["actual_ops"]
    namespace, = calls(actual, "SimpleNamespace")
    assert {keyword.arg for keyword in namespace.keywords} == EXPECTED_OPS
    history = next(node for node in actual.body if isinstance(node, ast.FunctionDef) and node.name == "history")
    context, = calls(history, "MetaHistoryContext")
    assert not context.keywords and len(context.args) == 5
    archived, = calls(history, "ArchivedHistory")
    assert [arg.id for arg in archived.args] == ["sink", "output"]
    assert ast.literal_eval(context.args[2]) == "ETHUSDT" and ast.literal_eval(context.args[3]) == "1h"
    assert not any(keyword.arg == "clock" for node in ast.walk(tree) if isinstance(node, ast.Call)
        for keyword in node.keywords)
    capture, = calls(actual, "capture_actual_work")
    assert {keyword.arg: ast.literal_eval(keyword.value) for keyword in capture.keywords
        if keyword.arg in {"lineage", "maximum_records"}} == dict(lineage=True, maximum_records=100000)
    inputs = functions["actual_inputs"]
    assert len(calls(inputs, "verify_prepared_inputs")) == len(calls(inputs, "load_inputs")) == 1
    endpoint, = calls(inputs, "make_endpoint")
    assert [ast.literal_eval(arg) for arg in endpoint.args[:2]] == ["carry", "mode4"]
    assert {keyword.arg: ast.literal_eval(keyword.value) for keyword in endpoint.keywords} == dict(preserve_undefined_oos=True)
    assert len(calls(functions["_execute"], "execute_window")) == 1
    forbidden = {"WalkForwardEngine", "optimize", "optimize_params", "fit", "minimize", "create_study", "backtest"}
    assert not any(isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
        and (node.func.id if isinstance(node.func, ast.Name) else node.func.attr) in forbidden for node in ast.walk(tree))
    reader = functions["_readback"]
    loop, = [node for node in reader.body if isinstance(node, ast.For)]
    assert isinstance(loop.iter, ast.Call) and loop.iter.func.id == "iter_records"
    assert not any(isinstance(node, (ast.Return, ast.Break)) for node in ast.walk(loop))
    assert any(isinstance(node, ast.If) and any(isinstance(item, ast.Raise) for item in ast.walk(node))
        for node in reader.body[reader.body.index(loop) + 1:])
    run = next(node for node in coordinator.body if isinstance(node, ast.FunctionDef) and node.name == "run")
    assert run.body[0].value.func.id == "require_runtime"
    binding_import = next(index for index, node in enumerate(run.body)
        if isinstance(node, ast.ImportFrom) and node.module == "carry167_coordinator_bindings")
    assert binding_import > 0
    invocation, = calls(run, "coordinate")
    token, = [keyword.value for keyword in invocation.keywords if keyword.arg == "_runtime_token"]
    assert isinstance(token, ast.Name) and token.id == "_RUNTIME_TOKEN"
