"""Bounded receipt/endpoint/supervisor fakes; no finance, children or network."""
from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import json
import signal
from types import SimpleNamespace

import pytest

from tools.q121_runtime import wfo163_carry_queue as queue
from tools.q121_runtime import wfo163_oos_admit as admission
from tools.q121_runtime import wfo163_resources as resources
from tools.q121_runtime import wfo163_study as study


LIMITS = {"carry-mode4": 43200, "carry-mode5": 14400,
          "ta-mode4": 3600, "ta-mode5": 1800}
PRIOR_PATHS = {
    "first": "public-study-queue-v1/terminal-receipt.json",
    "second": "public-study-queue-v2/terminal-receipt.json",
    "failure": "public-study-carry-mode4-v2/failure.json",
    "cleanup": "cleanup-public-studies-02.json",
}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def lane(root):
    return root/".maturin/q121-16-3/attempt-001"


def write_prior(root, records):
    for key, name in PRIOR_PATHS.items():
        write_json(lane(root)/name, records[key])


def replace_value(value, keys, replacement):
    for key in keys[:-1]:
        value = value[key]
    value[keys[-1]] = replacement


@pytest.fixture(autouse=True)
def forbid_real_work(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Carry successor tests must not execute real work")

    for owner, name in (
        (queue.subprocess, "Popen"), (queue.subprocess, "run"), (queue.os, "killpg"),
        (study, "prepare"), (study, "execute_window"), (study, "QuantBTEndpoint"),
        (study.carry, "make_provider"), (study.carry, "make_endpoint"),
        (study.ta, "make_endpoint"),
    ):
        monkeypatch.setattr(owner, name, forbidden)


@pytest.fixture
def reviewed_prior(tmp_path):
    records = dict(
        first=dict(cleanup_exit_code=0, elapsed_seconds=6.5),
        second=dict(status="STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY",
            cleanup_exit_code=0, elapsed_seconds=4408.5, prior_elapsed_seconds=6.5,
            completed=[dict(study="ta-mode4", status="PASS", child_exit_code=0, wall_seconds=300.),
                dict(study="ta-mode5", status="PASS", child_exit_code=0, wall_seconds=200.),
                dict(study="carry-mode4", status="FAIL_RETAINED", child_exit_code=1,
                    wall_seconds=3873.25)]),
        failure=dict(error_type="FinancialWfoMeasurementError",
            message="FINANCIAL_WFO_MEASUREMENT_ZERO_VARIANCE: ZERO_DAILY_RETURN_VARIANCE",
            archive=dict(row_count=9)),
        cleanup=dict(status="PASS", protected_mismatches=[], busy_owners=[], host_pid1="systemd"),
    )
    write_prior(tmp_path, records)
    return records


def test_exact_prior_failure_preserves_ta_and_charges_both_queues(tmp_path, reviewed_prior):
    before = {name: (lane(tmp_path)/name).read_bytes() for name in PRIOR_PATHS.values()}
    assert admission.prior_carry_run(tmp_path) == dict(
        prior_elapsed_seconds=4415.,
        prior_study_wall_seconds={"carry-mode4": 3873.25, "carry-mode5": 0.},
        reused_studies=reviewed_prior["second"]["completed"][:2],
        recovery="FRESH_CARRY_NOT_CHECKPOINT_RESTORE")
    assert before == {name: (lane(tmp_path)/name).read_bytes() for name in before}


@pytest.mark.parametrize("keys,value", [
    (("second", "status"), "STUDIES_COMPLETE_PENDING_PHASE_REVIEW"),
    (("second", "cleanup_exit_code"), 1),
    (("first", "cleanup_exit_code"), 1),
    (("second", "completed", 0, "study"), "carry-mode4"),
    (("second", "completed", 0, "status"), "FAIL_RETAINED"),
    (("second", "completed", 0, "child_exit_code"), 1),
    (("second", "completed", 1, "study"), "ta-mode4"),
    (("second", "completed", 1, "status"), "FAIL_RETAINED"),
    (("second", "completed", 1, "child_exit_code"), 1),
    (("second", "completed", 2, "study"), "carry-mode5"),
    (("second", "completed", 2, "status"), "PASS"),
    (("second", "completed", 2, "child_exit_code"), 0),
    (("failure", "error_type"), "ValueError"),
    (("failure", "message"), "FINANCIAL_WFO_MEASUREMENT_INSUFFICIENT"),
    (("failure", "archive", "row_count"), 8),
    (("cleanup", "status"), "FAIL_RETAINED"),
    (("cleanup", "protected_mismatches"), ["changed-source"]),
    (("cleanup", "busy_owners"), [123]),
    (("cleanup", "host_pid1"), "python"),
])
def test_prior_failure_and_host_cleanup_mutations_fail_closed(tmp_path, reviewed_prior, keys, value):
    replace_value(reviewed_prior, keys, value)
    write_prior(tmp_path, reviewed_prior)
    with pytest.raises(ValueError):
        admission.prior_carry_run(tmp_path)


@pytest.mark.parametrize("change", ["missing", "extra", "reordered"])
def test_prior_completion_prefix_must_be_exact(tmp_path, reviewed_prior, change):
    rows = reviewed_prior["second"]["completed"]
    if change == "missing":
        rows.pop()
    elif change == "extra":
        rows.append(dict(study="carry-mode5", status="PASS", child_exit_code=0))
    else:
        rows[0], rows[1] = rows[1], rows[0]
    write_prior(tmp_path, reviewed_prior)
    with pytest.raises(ValueError):
        admission.prior_carry_run(tmp_path)


@pytest.mark.parametrize("keys", [
    ("second", "elapsed_seconds"), ("second", "prior_elapsed_seconds"),
    ("second", "completed", 2, "wall_seconds"),
])
@pytest.mark.parametrize("value", [None, True, "4", -1., float("nan"), float("inf"), -float("inf")])
def test_prior_costs_reject_non_numeric_non_finite_and_negative(tmp_path, reviewed_prior, keys, value):
    replace_value(reviewed_prior, keys, value)
    write_prior(tmp_path, reviewed_prior)
    with pytest.raises(ValueError):
        admission.prior_carry_run(tmp_path)


@pytest.mark.parametrize("keys,value", [
    (("second", "completed", 2, "wall_seconds"), 0.),
    (("second", "elapsed_seconds"), 3873.),
    (("first", "elapsed_seconds"), 7.),
])
def test_prior_costs_require_positive_carry_and_consistent_queue_totals(
        tmp_path, reviewed_prior, keys, value):
    replace_value(reviewed_prior, keys, value)
    write_prior(tmp_path, reviewed_prior)
    with pytest.raises(ValueError, match="accounting"):
        admission.prior_carry_run(tmp_path)


@pytest.fixture
def admitted_policy(tmp_path, reviewed_prior):
    amendment = tmp_path/"docs/upgrades/q121-16-3/study_resource_amendment.json"
    write_json(amendment, dict(status="OWNER_APPROVED_CONDITIONAL_ON_ADMISSION",
        study_wall_seconds=LIMITS, queue_wall_seconds=64800, retained_bytes=128*1024**2,
        financial_workers=1, numeric_threads=1))
    witness = tmp_path/"qualified-source.txt"
    witness.write_text("synthetic qualified source", encoding="utf-8")
    value = dict(status="ADMITTED_LOCAL_Q121163_ONLY",
        owner_amendment_sha256=hashlib.sha256(amendment.read_bytes()).hexdigest(),
        input_sha256={witness.name: hashlib.sha256(witness.read_bytes()).hexdigest()},
        source_pins="synthetic-source-pins.json", successor_policy="fresh_carry_undefined_oos_v1",
        prior_elapsed_seconds=4415.,
        prior_study_wall_seconds={"carry-mode4": 3873.25, "carry-mode5": 0.})
    for revision in (2, 3):
        write_json(lane(tmp_path)/f"final-study-admission-v{revision}.json", value)
    return SimpleNamespace(value=value, amendment=amendment, witness=witness)


@pytest.mark.parametrize("key,maximum", [("carry-mode4", 39326), ("carry-mode5", 14400)])
def test_v3_subtracts_only_the_same_carry_class_cost(tmp_path, admitted_policy, key, maximum):
    result = resources.study_policy(tmp_path, "q121-16-3", key, admission_revision=3)
    assert result["maximum_seconds"] == maximum
    assert result["study_class"] == key
    assert result["admission_sha256"] == hashlib.sha256(
        (lane(tmp_path)/"final-study-admission-v3.json").read_bytes()).hexdigest()
    assert result["amendment_sha256"] == admitted_policy.value["owner_amendment_sha256"]


@pytest.mark.parametrize("key,maximum", LIMITS.items())
def test_default_v2_keeps_original_full_class_budget(tmp_path, admitted_policy, key, maximum):
    assert resources.study_policy(tmp_path, "q121-16-3", key)["maximum_seconds"] == maximum


@pytest.mark.parametrize("revision,key", [(3, "ta-mode4"), (3, "ta-mode5"), (1, "carry-mode4"),
                                        (4, "carry-mode4")])
def test_other_revisions_and_v3_ta_are_not_admitted(tmp_path, admitted_policy, revision, key):
    with pytest.raises(ValueError, match="revision/class"):
        resources.study_policy(tmp_path, "q121-16-3", key, admission_revision=revision)


@pytest.mark.parametrize("keys,value", [
    (("successor_policy",), "checkpoint_restore"),
    (("prior_elapsed_seconds",), 4408.5),
    (("prior_study_wall_seconds", "carry-mode4"), 0.),
    (("prior_study_wall_seconds", "carry-mode5"), 1.),
])
def test_v3_admission_cannot_erase_or_move_prior_work(tmp_path, admitted_policy, keys, value):
    replace_value(admitted_policy.value, keys, value)
    write_json(lane(tmp_path)/"final-study-admission-v3.json", admitted_policy.value)
    with pytest.raises(ValueError, match="prior-work"):
        resources.study_policy(tmp_path, "q121-16-3", "carry-mode4", admission_revision=3)


def test_v3_exhausted_carry_class_cannot_launch(tmp_path, admitted_policy, reviewed_prior):
    reviewed_prior["second"]["elapsed_seconds"] = 44000.
    reviewed_prior["second"]["completed"][-1]["wall_seconds"] = 43200.
    write_prior(tmp_path, reviewed_prior)
    admitted_policy.value.update(prior_elapsed_seconds=44006.5,
        prior_study_wall_seconds={"carry-mode4": 43200., "carry-mode5": 0.})
    write_json(lane(tmp_path)/"final-study-admission-v3.json", admitted_policy.value)
    with pytest.raises(ValueError, match="budget exhausted"):
        resources.study_policy(tmp_path, "q121-16-3", "carry-mode4", admission_revision=3)


@pytest.mark.parametrize("change", ["missing", "source", "owner", "status"])
def test_v3_requires_current_bound_admission(tmp_path, admitted_policy, change):
    path = lane(tmp_path)/"final-study-admission-v3.json"
    if change == "missing":
        path.unlink()
    elif change == "source":
        admitted_policy.witness.write_text("unqualified change", encoding="utf-8")
    elif change == "owner":
        admitted_policy.amendment.write_text(admitted_policy.amendment.read_text()+"\n", encoding="utf-8")
    else:
        admitted_policy.value["status"] = "PENDING"
        write_json(path, admitted_policy.value)
    with pytest.raises((ValueError, FileNotFoundError)):
        resources.study_policy(tmp_path, "q121-16-3", "carry-mode4", admission_revision=3)


@pytest.mark.parametrize("revision", [2, 3])
@pytest.mark.parametrize("key", LIMITS)
@pytest.mark.parametrize("flag_count", [0, 1, 2])
def test_undefined_oos_flag_is_exactly_once_only_for_v3_carry_mode4(revision, key, flag_count):
    recipe, mode = key.split("-")
    command = ["python", "-m", "tools.q121_runtime.wfo163_study", "--recipe", recipe,
        "--mode", mode, "--output", "/not-executed"]+["--preserve-undefined-oos"]*flag_count
    expected = int(revision == 3 and key == "carry-mode4")
    if flag_count == expected:
        resources.validate_study_command(command, key, admission_revision=revision)
    else:
        with pytest.raises(ValueError, match="undefined OOS"):
            resources.validate_study_command(command, key, admission_revision=revision)


@dataclass(frozen=True)
class FakeWalkforward:
    metadata: dict = field(default_factory=lambda: {"existing": "retained"})
    optuna_trials: int = 1
    random_seed: int = 1
    optuna_early_stopping: object = "old"
    sampler_config: object = "old"
    sampler_warm_start: tuple = ("old",)
    optimization_mode: str = "old"
    optimization_schedule: str = "old"
    candidate_selection_metric: str = "old"


@dataclass(frozen=True)
class FakeConfig:
    walkforward_config: FakeWalkforward


@pytest.mark.parametrize("recipe,mode,preserve", [
    ("carry", "mode4", True), ("carry", "mode4", False), ("carry", "mode5", False),
    ("ta", "mode4", False), ("ta", "mode5", False),
])
def test_endpoint_opt_in_is_explicit_without_loading_market_facts(monkeypatch, recipe, mode, preserve):
    facts, provider, calls = object(), object(), []
    original = FakeConfig(FakeWalkforward())

    def make_provider(value):
        assert value is facts
        calls.append("provider")
        return provider

    def carry_endpoint(value, **kwargs):
        assert value is provider
        calls.append(("carry", kwargs))
        return SimpleNamespace(config=original)

    def ta_endpoint(active, **kwargs):
        calls.append(("ta", dict(meta_mode=active, **kwargs)))
        return SimpleNamespace(config=original)

    monkeypatch.setattr(study.carry, "make_provider", make_provider)
    monkeypatch.setattr(study.carry, "make_endpoint", carry_endpoint)
    monkeypatch.setattr(study.ta, "make_endpoint", ta_endpoint)
    monkeypatch.setattr(study, "QuantBTEndpoint", lambda config: SimpleNamespace(config=config))
    kwargs = {"preserve_undefined_oos": True} if preserve else {}
    endpoint = study.make_endpoint(recipe, mode, facts, **kwargs)
    wf = endpoint.config.walkforward_config
    trials, active = (128, "active") if mode == "mode4" else (256, "off")
    assert calls == (["provider"] if recipe == "carry" else [])+[
        (recipe, dict(meta_mode=active, trials=trials))]
    expected = dict(existing="retained", research_retention="full_trial_ledger", financial_retention="score")
    if preserve:
        expected["financial_undefined_oos_policy"] = "preserve_undefined_v1"
    assert wf.metadata == expected
    assert original.walkforward_config.metadata == {"existing": "retained"}
    assert wf.optuna_trials == trials and wf.random_seed == 731
    assert wf.optuna_early_stopping is None and wf.sampler_config is None and wf.sampler_warm_start == ()
    assert wf.optimization_mode == ("mode_4_is_only_robust" if mode == "mode4" else "mode_5_full_robust")
    assert wf.optimization_schedule == ("per_fold_causal" if mode == "mode4" else "global")
    assert wf.candidate_selection_metric == ("is_only_robust" if mode == "mode4" else "full_robust")


@pytest.mark.parametrize("recipe,mode,preserve", [
    ("ta", "mode4", True), ("ta", "mode5", True), ("carry", "mode5", True),
    ("carry", "mode4", 1), ("carry", "mode4", "true"), ("carry", "mode4", None),
])
def test_endpoint_rejects_other_opt_ins_before_constructing_provider(recipe, mode, preserve):
    with pytest.raises(ValueError, match="only to Carry Mode4"):
        study.make_endpoint(recipe, mode, object(), preserve_undefined_oos=preserve)


@pytest.fixture
def fake_queue(tmp_path, monkeypatch):
    env = SimpleNamespace(root=tmp_path, lane=lane(tmp_path),
        queue=lane(tmp_path)/"public-study-queue-v3", elapsed=0., duration=3.,
        limits={"carry-mode4": 100, "carry-mode5": 200}, policy_calls=[], commands=[],
        children=[], waits=[], cleanup_calls=[], signals=[], cleanup_exit=0,
        outcomes={}, missing=set(), malformed=set(), timeout_key=None, ignore_term=False,
        policy_error=None, spawn_error=None,
        prior=dict(prior_elapsed_seconds=4415.,
            prior_study_wall_seconds={"carry-mode4": 3873., "carry-mode5": 0.},
            reused_studies=[], recovery="FRESH_CARRY_NOT_CHECKPOINT_RESTORE"))
    env.queue.mkdir(parents=True)
    monkeypatch.setattr(queue, "ROOT", tmp_path)
    monkeypatch.setattr(queue, "LANE", env.lane)
    monkeypatch.setattr(queue, "QUEUE", env.queue)
    monkeypatch.setattr(queue, "monotonic", lambda: 1000.+env.elapsed)

    def prior(root):
        assert root == tmp_path
        return deepcopy(env.prior)

    def policy(root, phase, key, *, admission_revision):
        assert root == tmp_path and phase == "q121-16-3" and admission_revision == 3
        env.policy_calls.append(key)
        if env.policy_error:
            raise env.policy_error
        return dict(maximum_seconds=env.limits[key])

    class Child:
        def __init__(self, command, **kwargs):
            if env.spawn_error:
                raise env.spawn_error
            assert kwargs["cwd"] == tmp_path and kwargs["start_new_session"] is True
            assert kwargs["stdin"] == queue.subprocess.DEVNULL
            env.commands.append(command)
            env.children.append(self)
            self.pid, self.returncode, self.sent_signal = 900000+len(env.children), None, None
            self.key = command[command.index("--study-class")+1]
            self.code, receipt_status = env.outcomes.get(self.key, (0, "PASS"))
            name = command[command.index("--name")+1]
            path = env.lane/name/"receipt.json"
            if self.key in env.malformed:
                path.parent.mkdir()
                path.write_text("not JSON", encoding="utf-8")
            elif self.key not in env.missing:
                write_json(path, dict(status=receipt_status, wall_seconds=env.duration))

        def wait(self, timeout=None):
            env.waits.append((self.key, timeout))
            if env.timeout_key == self.key and self.sent_signal is None:
                env.elapsed += timeout
                raise queue.subprocess.TimeoutExpired(self.key, timeout)
            if self.sent_signal == signal.SIGTERM and env.ignore_term:
                raise queue.subprocess.TimeoutExpired(self.key, timeout)
            self.returncode = -self.sent_signal if self.sent_signal is not None else self.code
            env.elapsed += env.duration
            return self.returncode

        def poll(self):
            return self.returncode

    def killpg(pid, number):
        child = next(c for c in env.children if c.pid == pid)
        env.signals.append(number)
        child.sent_signal = number

    def cleanup(command, **kwargs):
        assert all(c.poll() is not None for c in env.children)
        assert kwargs["cwd"] == tmp_path
        env.cleanup_calls.append(command)
        return SimpleNamespace(returncode=env.cleanup_exit)

    monkeypatch.setattr(queue, "prior_carry_run", prior)
    monkeypatch.setattr(queue, "study_policy", policy)
    monkeypatch.setattr(queue.subprocess, "Popen", Child)
    monkeypatch.setattr(queue.subprocess, "run", cleanup)
    monkeypatch.setattr(queue.os, "killpg", killpg)
    return env


def terminal(env):
    value = json.loads((env.queue/"terminal-receipt.json").read_text())
    assert json.loads((env.queue/"status.json").read_text()) == value
    assert env.cleanup_calls == [[queue.PYTHON, "-B", "-m", "tools.q121_runtime.cleanup161",
        "--phase", "q121-16-3", "--label", "public-studies-03", "--execute"]]
    assert value["cleanup_exit_code"] == env.cleanup_exit
    assert value["later_phase"] == "NOT_STARTED" and value["publication"] == "NOT_AUTHORIZED"
    assert value["phase_exit"] == "NOT_AUTOMATICALLY_GRANTED_REVIEW_ACTUAL_SUPPORT_AND_RESULTS"
    assert value["prior_elapsed_seconds"] == env.prior["prior_elapsed_seconds"]
    assert value["elapsed_seconds"] == env.elapsed
    assert value["total_queue_elapsed_seconds"] == env.prior["prior_elapsed_seconds"]+env.elapsed
    return value


def test_fake_queue_runs_only_two_carry_studies_and_keeps_remaining_class_limits(fake_queue):
    env = fake_queue
    assert queue.ORDER == ("carry-mode4", "carry-mode5")
    assert queue.run() == 0
    assert env.policy_calls == ["carry-mode4", "carry-mode5"]
    assert len(env.commands) == 2
    for command, key in zip(env.commands, ("carry-mode4", "carry-mode5")):
        assert command[command.index("--study-class")+1] == key
        assert command[command.index("--study-admission-revision")+1] == "3"
        assert command[command.index("--candidate-revision")+1] == "5"
        assert command[command.index("--timeout")+1] == str(env.limits[key])
        assert command[command.index("--name")+1] == f"public-study-{key}-03"
        child_command = command[command.index("--")+1:]
        resources.validate_study_command(child_command, key, admission_revision=3)
        assert child_command[child_command.index("--output")+1] == str(env.lane/f"public-study-{key}-v3")
    assert env.waits == [("carry-mode4", 160), ("carry-mode5", 260)]
    value = terminal(env)
    assert value["status"] == "STUDIES_COMPLETE_PENDING_PHASE_REVIEW"
    assert [r["study"] for r in value["completed"]] == ["carry-mode4", "carry-mode5"]
    assert value["recovery"] == "FRESH_CARRY_NOT_CHECKPOINT_RESTORE"
    assert value["prior_study_wall_seconds"] == env.prior["prior_study_wall_seconds"]
    before = {p.name: p.read_bytes() for p in env.queue.iterdir()}
    with pytest.raises(FileExistsError):
        queue.run()
    assert before == {p.name: p.read_bytes() for p in env.queue.iterdir()}
    assert len(env.commands) == 2 and len(env.cleanup_calls) == 1


@pytest.mark.parametrize("code,receipt_status", [(1, "FAIL_RETAINED"), (1, "PASS"), (0, "FAIL_RETAINED")])
def test_fake_queue_stops_on_first_failed_exit_or_receipt(fake_queue, code, receipt_status):
    fake_queue.outcomes["carry-mode4"] = (code, receipt_status)
    assert queue.run() == 1
    value = terminal(fake_queue)
    assert value["status"] == "STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY"
    assert len(fake_queue.commands) == 1
    assert value["completed"][0]["child_exit_code"] == code
    assert value["completed"][0]["status"] == receipt_status
    assert not (fake_queue.lane/"public-study-carry-mode5-03").exists()


@pytest.mark.parametrize("problem", ["missing", "malformed", "policy", "spawn"])
def test_fake_queue_cleanup_runs_once_on_missing_receipt_and_exceptions(fake_queue, problem):
    if problem == "missing":
        fake_queue.missing.add("carry-mode4")
    elif problem == "malformed":
        fake_queue.malformed.add("carry-mode4")
    elif problem == "policy":
        fake_queue.policy_error = ValueError("fake admission rejection")
    else:
        fake_queue.spawn_error = OSError("fake spawn rejection")
    assert queue.run() == 1
    value = terminal(fake_queue)
    assert len(fake_queue.commands) <= 1
    if problem == "missing":
        assert value["status"] == "STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY"
        assert value["completed"][0]["status"] == "FAIL_MISSING_CHILD_RECEIPT"
    else:
        assert value["status"] == "STOPPED_EXCEPTION_RETAINED"
        assert value["error_type"] == {"malformed": "JSONDecodeError", "policy": "ValueError",
            "spawn": "OSError"}[problem]


@pytest.mark.parametrize("ignore_term", [False, True])
def test_fake_timeout_uses_remaining_queue_budget_and_reaps_before_cleanup(fake_queue, ignore_term):
    fake_queue.prior["prior_elapsed_seconds"] = 64800-120
    fake_queue.timeout_key, fake_queue.ignore_term = "carry-mode4", ignore_term
    assert queue.run() == 1
    value = terminal(fake_queue)
    assert fake_queue.waits == [("carry-mode4", 120), ("carry-mode4", 10)]+(
        [("carry-mode4", None)] if ignore_term else [])
    assert fake_queue.signals == [signal.SIGTERM]+([signal.SIGKILL] if ignore_term else [])
    assert len(fake_queue.commands) == 1
    assert value["completed"][0]["child_exit_code"] == -(signal.SIGKILL if ignore_term else signal.SIGTERM)
    assert value["status"] == "STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY"


@pytest.mark.parametrize("after_first", [False, True])
def test_fake_queue_does_not_start_a_class_that_exceeds_remaining_queue_time(fake_queue, after_first):
    fake_queue.prior["prior_elapsed_seconds"] = 64800-(250 if after_first else 99)
    fake_queue.duration = 100.
    assert queue.run() == 1
    value = terminal(fake_queue)
    assert value["status"] == "STOPPED_QUEUE_BUDGET_RETAINED"
    assert len(fake_queue.commands) == int(after_first)
    assert value["current"] == ("carry-mode5" if after_first else "carry-mode4")


def test_cleanup_failure_prevents_success_exit(fake_queue):
    fake_queue.cleanup_exit = 1
    assert queue.run() == 1
    assert terminal(fake_queue)["status"] == "STUDIES_COMPLETE_PENDING_PHASE_REVIEW"


def test_fake_launch_admits_both_carry_classes_and_refuses_existing_queue(fake_queue, monkeypatch):
    env, launches = fake_queue, []
    env.queue.rmdir()

    def launch(command, **kwargs):
        launches.append(command)
        assert kwargs["cwd"] == env.root and kwargs["start_new_session"] is True
        for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMBA_NUM_THREADS"):
            assert kwargs["env"][key] == "1"
        assert kwargs["env"]["PYTHONDONTWRITEBYTECODE"] == "1"
        return SimpleNamespace(pid=900001)

    monkeypatch.setattr(queue.subprocess, "Popen", launch)
    queue.launch()
    value = json.loads((env.queue/"launch.json").read_text())
    assert launches == [[queue.PYTHON, "-B", "-m", "tools.q121_runtime.wfo163_carry_queue", "--run"]]
    assert env.policy_calls == ["carry-mode4", "carry-mode5"]
    assert value["status"] == "LAUNCHED_ADMITTED_CARRY_QUEUE_NOT_COMPLETED"
    assert value["scope"] == "Q121-16.3_ONLY" and not env.cleanup_calls
    before = {p.name: p.read_bytes() for p in env.queue.iterdir()}
    with pytest.raises(FileExistsError):
        queue.launch()
    assert len(launches) == 1
    assert before == {p.name: p.read_bytes() for p in env.queue.iterdir()}


@pytest.mark.parametrize("problem", ["prior", "policy"])
def test_launch_rejection_creates_no_queue_or_process(fake_queue, monkeypatch, problem):
    fake_queue.queue.rmdir()
    if problem == "policy":
        fake_queue.policy_error = ValueError("not admitted")
    else:
        def reject(root):
            raise ValueError("not the reviewed failure")
        monkeypatch.setattr(queue, "prior_carry_run", reject)
    with pytest.raises(ValueError):
        queue.launch()
    assert not fake_queue.queue.exists()
    assert not fake_queue.commands and not fake_queue.cleanup_calls


@pytest.mark.parametrize("change", [None, "status", "source", "pins", "log"])
def test_qualification_receipt_requires_passing_source_and_exact_custody(tmp_path, change):
    path, pins, log = tmp_path/"receipt.json", tmp_path/"source-pins.json", tmp_path/"command.log"
    write_json(pins, {"synthetic-source.py": "qualified"})
    log.write_text("fake passing log", encoding="utf-8")
    value = dict(status="PASS", source_unchanged=True,
        source_pins_sha256=hashlib.sha256(pins.read_bytes()).hexdigest(),
        log_sha256=hashlib.sha256(log.read_bytes()).hexdigest())
    if change == "status":
        value["status"] = "FAIL_RETAINED"
    elif change == "source":
        value["source_unchanged"] = False
    elif change == "pins":
        write_json(pins, {"synthetic-source.py": "changed"})
    elif change == "log":
        log.write_text("different log", encoding="utf-8")
    write_json(path, value)
    remembered = []

    def remember(item, *, decode=True):
        remembered.append(item)
        return json.loads(item.read_text()) if decode else None

    if change is None:
        assert admission.checked_receipt(path, remember) == {"synthetic-source.py": "qualified"}
        assert remembered == [path, pins, log]
    else:
        with pytest.raises(ValueError):
            admission.checked_receipt(path, remember)


@pytest.mark.parametrize("change", ["extra", "missing"])
def test_admission_rejects_non_exact_six_file_operational_delta(tmp_path, monkeypatch, change):
    expected = {"tools/q121_runtime/qualify.py", "tools/q121_runtime/wfo163_resources.py",
        "tools/q121_runtime/wfo163_study.py", "tools/q121_runtime/wfo163_oos_admit.py",
        "tools/q121_runtime/wfo163_carry_queue.py", "tests/tools/test_wfo163_carry_successor.py"}
    assert admission.OPERATIONAL_DELTA == expected
    historical = {name: "old" for name in expected}
    current = {name: "new" for name in expected}
    if change == "extra":
        historical["src/quantbt/account.py"], current["src/quantbt/account.py"] = "old", "new"
    else:
        current["tools/q121_runtime/wfo163_study.py"] = "old"
    monkeypatch.setattr(admission, "ROOT", tmp_path)
    monkeypatch.setattr(admission, "LANE", lane(tmp_path))
    monkeypatch.setattr(admission.qualify, "LANE", lane(tmp_path))
    monkeypatch.setattr(admission.qualify, "pins", lambda: current)
    monkeypatch.setattr(admission, "checked_receipt", lambda *args: historical)
    with pytest.raises(ValueError, match="unreviewed production/test delta"):
        admission.admit()
