"""Exact outer-report/source joins from immutable source doubles."""
from dataclasses import replace
import importlib

import pytest

from .test_metric_source_capture import source, invoke, REVISION, REQUEST
from .test_metric_work_boundaries import cold_factory, cold, literal_result


def sources(source):
    with source.capture.capture_actual_work(run_id="outer-join", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as owner:
        invoke(source, owner._reactive_work, lambda: None)
        invoke(source, owner._reactive_work, lambda: None)
        literal_result(source).full_report()
    module = importlib.import_module(source.work.__name__.split(".")[0] + ".optimization.reactive_report_join")
    return module, owner.source_plan_snapshot(), owner.reactive_snapshot(), owner.metric_snapshot()


def bound(metric, *, ids=(1,), span=1, binding=None):
    return replace(metric, records=(replace(metric.records[0], binding=binding,
        context=(("source_span_id", span), ("task_ids", ids))),))


def test_exact_original_and_unbound_populations_remain_distinct(source):
    module, plan, native, metric = sources(source)
    assert module.join_outer_reports(plan, native, metric)["report_dispatches_without_financial_task"] == [1]
    value = module.join_outer_reports(plan, native, bound(metric))
    assert value["attribution_complete"] and value["records"][0]["physical_invocations"] == [1]
    assert value["records"][0]["request_fingerprints"] == [REQUEST]
    assert value["whole_study_qualified"] is False


@pytest.mark.parametrize("ids,span,binding,reason", [((1,), 2, None, "different strategy generation"),
    ((1,), 1, "b" * 64, "different physical invocation"), ((1, 1), 1, None, "source context"),
    ((True,), 1, None, "task ID: exact integer"), ((99,), 1, None, "source context"),
    ((1,), 99, None, "source context"), ((), None, REQUEST, "unbound outer report")])
def test_foreign_sources_cannot_be_attributed_by_matching_task_id_alone(source, ids, span, binding, reason):
    module, plan, native, metric = sources(source)
    with pytest.raises(ValueError, match=reason):
        module.join_outer_reports(plan, native, bound(metric, ids=ids, span=span, binding=binding))


@pytest.mark.parametrize("field,value", [("capture_closed", False),
    ("capture_error_type", "builtins.LookupError")])
def test_unfinished_metric_custody_blocks_attribution_completion(source, field, value):
    module, plan, native, metric = sources(source)
    value = module.join_outer_reports(plan, native, replace(bound(metric), **{field: value}))
    assert not value["attribution_complete"]


def test_pending_report_and_missing_native_owner_do_not_become_complete(source):
    module, plan, native, metric = sources(source)
    current = bound(metric)
    pending = replace(current, records=(replace(current.records[0], outcome="PARTIAL"),))
    assert not module.join_outer_reports(plan, native, pending)["attribution_complete"]
    value = module.join_outer_reports(plan, replace(native, records=()), current)
    assert not value["attribution_complete"]
    assert value["records"][0]["attribution"] == "UNRESOLVED_PHYSICAL_CUSTODY"


def test_child_cannot_change_financial_task_even_when_both_exist(source):
    module, plan, native, metric = sources(source)
    parent = bound(metric).records[0]
    child = replace(parent, id=2, parent_id=1,
        context=(("source_span_id", 2), ("task_ids", (2,))))
    with pytest.raises(ValueError, match="different source/task/request"):
        module.join_outer_reports(plan, native, replace(metric, records=(parent, child)))


def test_shared_report_population_is_not_multiplied_into_candidate_reports(source):
    module, plan, native, metric = sources(source)
    value = module.join_outer_reports(plan, native, bound(metric, ids=(1, 2), span=None))
    assert len(value["records"]) == 1
    assert value["records"][0]["physical_invocations"] == [1, 2]
    assert value["records"][0]["attribution"] == "BOUND_SHARED_TASK_POPULATION"


def test_detached_join_does_not_mutate_originals(source):
    module, plan, native, metric = sources(source)
    current = bound(metric)
    value = module.join_outer_reports(plan, native, current)
    value["records"][0]["physical_invocations"].clear()
    assert module.join_outer_reports(plan, native, current)["records"][0]["physical_invocations"] == [1]


def test_task_id_alone_cannot_authorize_a_different_generation(source):
    module, plan, native, metric = sources(source)
    tasks = (replace(plan.logical_tasks[0], generation_ids=(2,)), plan.logical_tasks[1])
    with pytest.raises(ValueError, match="does not own.*generation"):
        module.join_outer_reports(replace(plan, logical_tasks=tasks), native, bound(metric))


@pytest.mark.parametrize("kind", ["CACHE_HIT", "ALIAS"])
def test_forged_reuse_cannot_claim_another_account(source, kind):
    module, plan, native, metric = sources(source)
    original, second = plan.logical_tasks
    second = replace(second, disposition=kind, outcome="REUSED", source_task_id=original.id,
        execution_key="foreign", execution_attempt_id=None)
    with pytest.raises(ValueError, match="execution identity differs"):
        module.join_outer_reports(replace(plan, logical_tasks=(original, second)),
            replace(native, records=(native.records[0],)), bound(metric, ids=(2,), span=1))


def test_single_candidate_cannot_claim_another_batch_slot_request(source):
    module, plan, native, metric = sources(source)
    binding = source.binding.ReactiveWorkBindingV1((REQUEST, "b" * 64), "c" * 64)
    row = replace(native.records[0], task_ids=(1, 2), binding=binding, route="batch", native_work=None)
    native = replace(native, records=(row,))
    with pytest.raises(ValueError, match="different physical invocation"):
        module.join_outer_reports(plan, native, bound(metric, binding="b" * 64))
