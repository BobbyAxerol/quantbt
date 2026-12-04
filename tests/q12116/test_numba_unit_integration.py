"""Actual source collector joins literal delegates, never an account or JIT."""
import pytest

from quantbt.optimization.work_capture import work_span
from quantbt.optimization.work_lineage import task_scope
from tests.q12116.test_numba_unit_capture import literal_backend, ready, scope


@pytest.mark.parametrize("failure", [None, "preparation", "adaptation"])
def test_closed_collector_source_plan_and_ledger_share_the_original_task(failure):
    returned, calls = object(), []
    error = LookupError("literal source integration failure")

    def delegate(**kwargs):
        calls.append(kwargs)
        ready(kwargs["work"])
        return returned

    with scope() as owner:
        with work_span("strategy_evaluation", "cold.literal_generation") as generation:
            generation_id = generation.id
        with pytest.raises(LookupError) if failure else _success():
            with task_scope("candidate_is", generation_ids=(generation_id,)):
                result = literal_backend(delegate,
                    preparation_error=error if failure == "preparation" else None,
                    adapter_error=error if failure == "adaptation" else None)
                assert result is returned
    plan = owner.source_plan_snapshot()
    snapshot = owner.numba_unit_snapshot()
    ledger = owner.numba_unit_ledger_snapshot().metadata()
    assert ledger["coverage_complete"] and ledger["capture_complete"]
    assert ledger["generation_dispatches"] == ledger["expected_physical_tasks"] == 1
    assert ledger["expected_unit_ids"] == ["cold-numba/generation/1", "cold-numba/task/1"]
    assert snapshot.records[0].task_ids == (plan.logical_tasks[0].id,)
    assert plan.logical_tasks[0].financial_span_id is None and not plan.logical_tasks[0].account_entered
    assert ledger["counters"]["strategy_evaluations"]["value"] == 1
    assert ledger["counters"]["native_boundary_calls"]["status"] == "NOT_APPLICABLE"
    assert ledger["counters"]["callbacks"]["status"] == "NOT_APPLICABLE"
    for name in ("commands", "fills", "scored_bars"):
        assert ledger["counters"][name]["status"] == "MEASURED"
        assert ledger["counters"][name]["value"] == (0 if failure == "preparation" else 2)
    assert len(calls) == (0 if failure == "preparation" else 1)
    assert not ledger["full_study_qualified"]
    if failure == "adaptation":
        assert error.quantbt_numba_unit_original_return is returned
        assert ledger["work_units"][1]["dispatch_outcome"] == "COMPLETE"
    if failure:
        assert plan.logical_tasks[0].outcome == "FAILED"


def _success():
    from contextlib import nullcontext
    return nullcontext()
