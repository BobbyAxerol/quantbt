"""Independent worker, prefix and sampler-clock guards for retained Mode 5."""

from dataclasses import replace
from hashlib import sha256
from threading import Barrier, current_thread, enumerate as threads
from types import SimpleNamespace

import pytest

from quantbt.core.runtime_governance import RuntimeCancellationV1
from quantbt.diagnostics import AccessPolicy, AccessWitness
from quantbt.diagnostics import regime_mode5_reduction as runtime
from quantbt.diagnostics.apf import EvidenceError, ResourceLimit
from quantbt.diagnostics.contracts import DiagnosticBudget
from quantbt.diagnostics.regime_catalog import bind_regime_evidence_source
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.space import stable_params_key


@pytest.fixture
def registered(monkeypatch):
    paths = {"0": {"query": "path-0"}, "1": {"query": "path-1"}}
    study = Record.of(dict(accounts=paths))
    scope = dict(start_ns=10, end_ns=30, ready_ns=40)
    cohort = AccessWitness("cohort", "synthetic", **scope)
    archive = bind_regime_evidence_source(study.identity, role="synthetic", **scope)
    source = dict(study=study.identity, view="synthetic-fixture")
    bound = dict(witness=dict(role="synthetic", start_ns=10, ready_ns=40), stop_ns=30,
                 source=source, execution=dict(route="read-only-fixture"))
    rows = [dict(trial_id=i, state="COMPLETE" if i < 2 else "PRUNED",
                 objective=[float(i)] if i < 2 else None) for i in range(3)]
    events = [event for row in rows for event in (("ask", row["trial_id"]),
              ("tell", row["trial_id"], row["state"], row["objective"]))]
    trace = sha256(stable_params_key({"events": events}).encode()).hexdigest()
    execution = dict(trial_ledger=rows, compute_bill={"attempts": 3}, runtime_binding_identity="fixture",
        optimizer_schedule="sequential_exact", sampler=dict(rows=rows, recipe="fixture", seed=14,
            ask_tell_digest=trace, resume="owned_in_process_study_only", requested_trials=3))
    monkeypatch.setattr(runtime, "_prepare_study", lambda *_: ({"accounts": paths}, execution, bound, scope))
    monkeypatch.setattr(runtime, "_mode5_inputs", lambda owner, identity, environment, prefix, witness,
                        retained, budget: (tuple(tuple(row) for row in retained), budget))
    access = AccessPolicy("fixture", ("synthetic",), (cohort.manifest_id, archive.manifest_id), 45, "diagnostic")
    owner = SimpleNamespace(access=access, budget=DiagnosticBudget())
    options = dict(archive_witness=archive, cohort_witness=cohort)
    plan = runtime.register_mode5_reduction(owner, study, **options)
    return owner, study, execution, options | {"plan": plan}


def test_ordered_workers_checkpoint_and_mid_batch_cancel(registered, monkeypatch):
    owner, study, _, options = registered
    def run(**kwargs):
        return runtime.reduce_frozen_mode5(owner, study, **(options | kwargs))
    def observe(_owner, _raw, _bound, trial):
        i = trial["trial_id"]
        if i == 2:
            return trial, None, "NO_ORIGINAL_OBSERVATION"
        return trial, ([20], [float(i)]), None

    monkeypatch.setattr(runtime, "_reduce_original_trial", observe)
    serial = run()
    assert serial.status == "COMPLETE"
    token = RuntimeCancellationV1()
    barrier = Barrier(2, timeout=5)
    participants = set()

    def cancel_once(_owner, _raw, _bound, trial):
        participants.add(current_thread().name)
        barrier.wait()
        if trial["trial_id"] == 0:
            token.cancel("completed first pair")
        return observe(_owner, _raw, _bound, trial)

    monkeypatch.setattr(runtime, "_reduce_original_trial", cancel_once)
    prefix = run(workers=2, cancellation=token)
    assert len(participants) == 2 and prefix.status == "CANCELED"
    assert [row["trial_id"] for row in prefix.checkpoint.data["rows"]] == [0, 1]
    assert not any(thread.name.startswith("quantbt-ri-frozen") for thread in threads())
    monkeypatch.setattr(runtime, "_reduce_original_trial", observe)
    resumed = run(checkpoint=Record(prefix.checkpoint.payload), expected_checkpoint_id=prefix.checkpoint.identity)
    assert resumed == serial


def test_unauthorized_and_wrong_trace_stop_before_reducing(registered, monkeypatch):
    owner, study, execution, options = registered
    monkeypatch.setattr(runtime, "_reduce_original_trial", lambda *_: pytest.fail("unauthorized work"))
    with pytest.raises(ResourceLimit, match="workers"):
        runtime.reduce_frozen_mode5(owner, study, **(options | {"workers": 4}))
    wrong = Record.of(options["plan"].data | {"provider_id": "another-provider"})
    with pytest.raises(EvidenceError, match="frozen tuple"):
        runtime.reduce_frozen_mode5(owner, study, **(options | {"plan": wrong}))
    old_access = owner.access
    owner.access = replace(old_access, cutoff_ns=39)
    with pytest.raises(PermissionError, match="future or immature"):
        runtime.reduce_frozen_mode5(owner, study, **options)
    owner.access = old_access
    execution["sampler"]["ask_tell_digest"] = "0" * 64
    with pytest.raises(EvidenceError, match="sequential ask/tell"):
        runtime.reduce_frozen_mode5(owner, study, **options)
