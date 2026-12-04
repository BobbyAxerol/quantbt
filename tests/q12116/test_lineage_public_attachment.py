"""Exact source-method attachment checks, not installed/public-endpoint proof."""
import ast
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import MappingProxyType

import pytest

from quantbt.optimization.reactive_result_report_work import transfer_financial_result
from quantbt.optimization.work_capture import capture_actual_work, current_capture, work_span


SOURCE = Path(__file__).resolve().parents[2] / "src/quantbt/backends/financial_wfo_runtime.py"
SOURCE_SCOPE = "SOURCE_FINANCIAL_LINEAGE_ONLY"
PUBLIC_SCOPE = "THROUGH_PUBLIC_DEPLOYMENT_NOT_EXTERNAL_REPLAYS"


@pytest.mark.parametrize("continuous",[False,True])
def test_exact_source_window_labels_use_economic_parts_not_presentation_index(continuous):
    from types import SimpleNamespace as NS
    tree=ast.parse(SOURCE.read_bytes())
    function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="execute_financial_window")
    block=next(n for n in function.body if isinstance(n,ast.If))
    period=lambda start,end:NS(opening_at_ns=start,closing_at_ns=end,first_action_at_ns=start+1)
    parts=(NS(period=period(20,30)),NS(period=period(30,40))) if continuous else ()
    window=NS(period=period(10,40),parts=parts,route="event_driven",source_signature="literal")
    namespace=dict(current_capture=lambda:object(),window=window,config=NS(report_level="score"))
    exec(compile(ast.Module(body=[block],type_ignores=[]),str(SOURCE),"exec"),namespace)
    labels=dict(namespace["labels"])
    assert labels["opening_at_ns"]==(20 if continuous else 10)
    assert labels["first_action_at_ns"]==(21 if continuous else 11)
    assert labels["closing_at_ns"]==40 and labels["continuous_deployment"] is continuous
    assert window.period.opening_at_ns==10


@pytest.fixture
def attach():
    # Execute only the attachment function with its original custody dependencies.
    tree = ast.parse(SOURCE.read_text(), filename=str(SOURCE))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name == "attach_financial_wfo_result"]
    assert len(functions) == 1
    namespace = {"replace": replace, "MappingProxyType": MappingProxyType,
                 "current_capture": current_capture, "transfer_financial_result": transfer_financial_result}
    method = ast.Module(body=functions, type_ignores=[])
    exec(compile(method, str(SOURCE), "exec"), namespace)
    return namespace["attach_financial_wfo_result"]


@dataclass(frozen=True)
class Result:
    metadata: object = field(default_factory=lambda: MappingProxyType({"original": "kept"}))
    native: object = field(default_factory=object)


@dataclass
class WfResult:
    metadata: dict = field(default_factory=lambda: {"study": "kept"})
    params: object = field(default_factory=object)
    fold_table: object = field(default_factory=object)
    trial_table: object = field(default_factory=object)
    candidate_table: object = field(default_factory=object)
    best_trial: object = field(default_factory=object)
    backtest_result: object = None


@dataclass
class Scorer:
    events: list = field(default_factory=list)
    cache: dict = field(default_factory=lambda: {"prepared": "kept"})
    releases: int = 0

    def prepared_cache_metadata(self):
        self.events.append("cache")
        return self.cache

    def release_prepared_state(self):
        self.events.append("release")
        self.releases += 1


@dataclass
class Audit:
    events: list
    finalized: list = field(default_factory=list)

    def finalize_financial(self, result):
        self.events.append("finalize")
        self.finalized.append(result)

    def metadata(self):
        self.events.append("audit_metadata")
        return {"audit": "finalized"}


def assert_attachment(original, wf_result, scorer, attached):
    assert attached is not original
    assert attached.native is original.native
    assert dict(original.metadata) == {"original": "kept"}
    assert attached.metadata["original"] == "kept"
    assert attached.metadata["walk_forward_result"] is wf_result
    assert wf_result.backtest_result is attached
    metadata = attached.metadata["walk_forward"]
    assert metadata["study"] == "kept"
    for name in ("params", "fold_table", "trial_table", "candidate_table", "best_trial"):
        assert metadata[name] is getattr(wf_result, name)
    assert metadata["report_scope"] == "oos"
    assert metadata["prepared_scoring_cache"] is scorer.cache
    assert scorer.releases == 1
    with pytest.raises(TypeError):
        attached.metadata["replacement"] = None
    with pytest.raises(TypeError):
        metadata["replacement"] = None
    return metadata


def test_real_open_snapshot_overrides_only_attached_scope(attach):
    original, wf_result, scorer = Result(), WfResult(), Scorer()
    with capture_actual_work(run_id="source-attachment", producer_revision="a" * 64,
                             lineage=True) as capture:
        assert current_capture() is capture
        with work_span("strategy_evaluation", "source.attachment") as generation:
            generation_id = generation.id
        snapshot = capture.lineage_snapshot()
        before = snapshot.metadata()
        assert before["scope"] == SOURCE_SCOPE
        assert before["generation_ids"] == [generation_id]
        attached = attach(original, wf_result, scorer)
        metadata = assert_attachment(original, wf_result, scorer, attached)
        lineage = metadata["actual_work_lineage"]
        assert lineage == {**before, "scope": PUBLIC_SCOPE}
        assert lineage["full_study_qualified"] is False
        assert lineage["capture_closed"] is False
        assert lineage["coverage_complete"] is False
        assert "capture_open" in lineage["reasons"]
        assert "financial_binding_missing" in lineage["reasons"]
        assert snapshot.metadata() == before
        assert capture.lineage_snapshot().metadata() == before
        assert "actual_work_lineage" not in wf_result.metadata
    assert current_capture() is None
    assert capture.lineage_snapshot().capture_closed is True
    assert snapshot.metadata() == before
    assert lineage == {**before, "scope": PUBLIC_SCOPE}
    assert scorer.events == ["cache", "release"]


def test_prior_keyword_merge_reproduces_duplicate_scope():
    with capture_actual_work(run_id="source-reproducer", producer_revision="b" * 64,
                             lineage=True) as capture:
        snapshot = capture.lineage_snapshot()
        before = snapshot.metadata()
        with pytest.raises(TypeError, match="scope"):
            dict(scope=PUBLIC_SCOPE, **snapshot.metadata())
        assert snapshot.metadata() == before
        assert before["scope"] == SOURCE_SCOPE


@pytest.mark.parametrize("source_capture", [False, True])
@pytest.mark.parametrize("existing_lineage", [False, True])
def test_legacy_without_lineage_keeps_audit_and_release(attach, source_capture, existing_lineage):
    original, wf_result, scorer = Result(), WfResult(), Scorer()
    audit = Audit(scorer.events)
    wf_result.metadata["research_audit"] = audit
    legacy = {"scope": "legacy", "marker": "kept"}
    if existing_lineage:
        wf_result.metadata["actual_work_lineage"] = legacy
    context = (capture_actual_work(run_id="source-no-lineage", producer_revision="c" * 64)
               if source_capture else nullcontext())
    with context as capture:
        assert current_capture() is capture
        if capture is not None:
            assert capture.lineage_snapshot() is None
        attached = attach(original, wf_result, scorer)
    metadata = assert_attachment(original, wf_result, scorer, attached)
    assert metadata["research_audit"] is audit
    assert metadata["research_audit_summary"] == {"audit": "finalized"}
    assert wf_result.metadata["research_audit_summary"] == {"audit": "finalized"}
    assert audit.finalized == [original]
    assert scorer.events == ["finalize", "audit_metadata", "cache", "release"]
    if existing_lineage:
        assert metadata["actual_work_lineage"] is legacy
    else:
        assert "actual_work_lineage" not in metadata
