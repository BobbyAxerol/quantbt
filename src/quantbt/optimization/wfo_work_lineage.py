"""Caller-owned generation links and score-planner identities, without execution."""
from contextlib import contextmanager
import weakref

from .work_capture import current_capture
from .work_lineage import TaskSpec, batch_scope, owner, task_scope


def generation_cursor(engine):
    capture = current_capture()
    if capture is None or owner() is None:
        return None
    engine._work_generation_capture = weakref.ref(capture)
    engine._work_generation_ids = ()
    return len(capture._records)


def finish_generation(engine, cursor):
    if cursor is None:
        return
    capture = current_capture()
    capture._check()
    engine._work_generation_ids = tuple(row.id for row in capture._records[cursor:]
        if row.kind == "strategy_evaluation")


def generation_ids(engine):
    capture = current_capture()
    reference = getattr(engine, "_work_generation_capture", None)
    if capture is None or owner() is None or reference is None or reference() is not capture:
        return ()
    return engine._work_generation_ids


def reset_deployment(engine):
    if owner() is not None:
        engine._work_deployment_generation_ids = ()


def deployment_generation(engine):
    if owner() is not None:
        engine._work_deployment_generation_ids = tuple(dict.fromkeys(
            (*getattr(engine, "_work_deployment_generation_ids", ()), *generation_ids(engine))))


@contextmanager
def scalar_deployment_scope(engine, *, schedule, target_mode, account_policy):
    """Bind the existing scalar final account without changing its executor."""
    if owner() is None:
        yield None
        return
    labels = tuple(sorted(dict(schedule=schedule, target_mode=target_mode,
        fold_account_policy=account_policy).items()))
    with task_scope("deployment", labels=labels,
            generation_ids=getattr(engine, "_work_deployment_generation_ids", ())) as task:
        yield task


@contextmanager
def logical_batch(engine, entries, physical_positions, aliases, lookup):
    if owner() is None:
        yield None
        return
    scope = getattr(engine, "_wfo_execution_scope", None) or {}
    roles = scope.get("_work_roles", (None,) * len(entries))
    generations = scope.get("_work_generations", ((),) * len(entries))
    if len(roles) != len(entries) or len(generations) != len(entries):
        raise ValueError("explicit work roles/generations must match logical score tasks")
    retention = getattr(getattr(engine.scorer, "score_config", None), "report_level", None)
    specs = []
    for position, (_output, index, fold, _params, context) in enumerate(entries):
        labels = dict(candidate_id=scope.get("candidate_id"), context=context,
            cutoff_ns=int(index[-1].value), first_sample_ns=int(index[0].value),
            fold_id=int(fold.fold_id), requested_samples=len(index), requested_retention=retention,
            schedule=engine.config.optimization_schedule, stage=scope.get("stage"),
            study_id=scope.get("study_id"), trial_id=(scope.get("trial_id")
                if scope.get("_work_trial_id") is None else scope["_work_trial_id"]),
            rng_seed=scope.get("rng_seed"))
        specs.append(TaskSpec(roles[position], tuple(sorted(labels.items())), generations[position]))
    with batch_scope(tuple(specs), physical_positions, aliases, lookup) as batch:
        yield batch
