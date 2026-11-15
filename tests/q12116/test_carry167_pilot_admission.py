"""Source-only pilot grants and identities; no native or strategy execution."""
from types import SimpleNamespace

import pytest

from tools.q121_runtime import carry167_pilot_inputs as inputs
from tools.q121_runtime import carry167_pilot_lane as lane


def test_roster_is_exact_eight_original_account_slots_and_no_optimizer():
    assert inputs.CASES == ("low-score", "mid-score", "high-score", "low-audit", "mid-audit", "high-audit",
        "late-audit", "continuous-audit")
    assert sum(lane.GRANTS.values()) == 8
    assert tuple(lane.GRANTS) == tuple("control-" + name for name in inputs.CASES)
    assert all(inputs.specification(name)["optimizer_proposals"] == 0 for name in inputs.CASES)
    assert lane.ORDER == ("pure", "architecture", "stage", "surface", "prepare", *lane.GRANTS, "reconcile")


@pytest.mark.parametrize("kind,lookback,threshold", [("low", 3, 0.), ("mid", 30, 1.), ("high", 60, 2.)])
def test_early_score_audit_pairs_keep_original_params_and_full_fold(kind, lookback, threshold):
    score, audit = (inputs.specification(kind + "-" + r) for r in ("score", "audit"))
    assert score["params"] == audit["params"] == {"funding_lookback": lookback, "entry_bps": threshold}
    assert score["fold"] == audit["fold"] == 0
    assert score["scope"] == audit["scope"] == "is"
    assert score["financial_invocations"] == audit["financial_invocations"] == 1
    assert (score["retention"], audit["retention"]) == ("score", "audit")


def test_late_and_continuous_are_not_short_or_implicit_new_recipes():
    late, continuous = (inputs.specification(name) for name in ("late-audit", "continuous-audit"))
    assert late["fold"] == 27 and continuous["fold"] is None
    assert (late["scope"], continuous["scope"]) == ("is", "continuous")
    assert late["params"] == continuous["params"] == {"funding_lookback": 30, "entry_bps": 1.}


@pytest.mark.parametrize("name", [None, 1, True, "low", "low-score ", "other-audit", "../low-score"])
def test_unregistered_case_never_reaches_finance(name):
    with pytest.raises(ValueError, match="registered"):
        inputs.specification(name)


def test_case_metadata_is_detached():
    first = inputs.specification("low-score")
    first["params"]["entry_bps"] = 999
    assert inputs.specification("low-score")["params"]["entry_bps"] == 0.


def test_context_reuses_exact_existing_wheel_and_preserves_default_paths():
    context = lane.Context()
    assert context.lane.name == "carry-current-fixed-01"
    assert context.native_receipt.parent.name == "native-build"
    assert context.native_receipt.parents[2].name == "native-work-public-01"
    assert context.wheels.name == "wheels" and context.wheels.parent.name == "native-work-public-01"
    assert context.native_pins.name == "rust-pins.json"
    assert len(context.roots) == 4 and all(p.is_relative_to(context.lane / "scratch") for p in context.roots)


@pytest.mark.parametrize("name", ["pure", "architecture", "stage", "surface", "prepare", *lane.GRANTS, "reconcile"])
def test_each_gate_is_registered_thread_bounded_and_uses_expected_origin(name):
    context = lane.Context()
    command = context.command(name)
    assert command[:2] == [context.python, "-B"]
    assert context.rss_limit(name) == (512 if name in {"pure", "architecture"} else 2048) * 1024**2
    env = context.environment(name, {"PATH": "/usr/bin", "PYTHONPATH": "bad"})
    assert env["OMP_NUM_THREADS"] == env["OPENBLAS_NUM_THREADS"] == env["NUMBA_NUM_THREADS"] == "1"
    assert env["PYTHONPATH"] == (str(context.root) if name in {"pure", "architecture", "stage"}
        else ":".join(map(str, (context.roots[2], context.root / "src", context.root))))


@pytest.mark.parametrize("name", ["native-build", "remaining", "control-retry", "optimizer", "publish"])
def test_no_implicit_build_retry_optimizer_or_publication_command(name):
    with pytest.raises(ValueError, match="registered"):
        lane.Context().command(name)


def test_control_budget_reserves_whole_case_and_exit(monkeypatch, tmp_path):
    context = SimpleNamespace(lane=tmp_path)
    monkeypatch.setattr(lane.time, "time", lambda: 100.)
    assert lane.allowance(context, "control-low-score", {"deadline": 1000.}, 0.) == 120
    with pytest.raises(ValueError, match="whole Carry"):
        lane.allowance(context, "control-low-score", {"deadline": 249.}, 0.)
    assert lane.allowance(context, "stage", {"deadline": 1000.}, 0.) == 180


def test_seal_cannot_start_without_finished_writers(monkeypatch, tmp_path):
    context = SimpleNamespace(lane=tmp_path / "not-created")
    with pytest.raises(ValueError, match="writers"):
        lane.seal(context)
    assert not context.lane.exists()


def test_complete_source_command_budget_is_not_reset_after_a_failure(monkeypatch, tmp_path):
    from tools.q121_runtime import qualify as q
    folder = tmp_path / "commands" / "prepare"
    folder.mkdir(parents=True)
    q.save(folder / "entry.json", {})
    q.save(folder / "receipt.json", {"status": "FAIL_RETAINED", "wall_seconds": 12., "source_unchanged": True})
    context = SimpleNamespace(lane=tmp_path)
    with pytest.raises(ValueError, match="failure retained"):
        lane.spent(context)
    assert lane.spent(context, permit_failure=True) == 12.


def test_prepare_guard_blocks_account_before_body_and_restores_outer_guard():
    import sys
    from tools.q121_runtime.carry167_pilot_worker import _zero_account
    previous = sys.getprofile()
    def from_financial_request():
        pytest.fail("preparation dispatched account")
    with pytest.raises(ValueError, match="boundary violated"):
        _zero_account(from_financial_request)
    assert sys.getprofile() is previous
    assert _zero_account(lambda: 7) == 7
    assert sys.getprofile() is previous


@pytest.mark.parametrize("mutation", [None, "prepared", "roundtrip", "log"])
def test_prepared_inputs_bind_to_completed_command_log_before_finance(monkeypatch, tmp_path, mutation):
    import json
    from tools.q121_runtime import qualify as q
    folder = tmp_path / "commands/prepare"
    folder.mkdir(parents=True)
    q.save(tmp_path / "prepared.json", {"input_blob": "original"})
    q.save(tmp_path / "input-roundtrip.json", {"status": "PASS"})
    proof = {"prepared_sha256": q.digest(tmp_path / "prepared.json"),
             "roundtrip_sha256": q.digest(tmp_path / "input-roundtrip.json")}
    log = folder / "command.log"
    log.write_text("Q121_CARRY_INPUT_PROOF " + json.dumps(proof) + "\n")
    q.save(folder / "receipt.json", {"status": "PASS", "source_unchanged": True, "log_sha256": q.digest(log)})
    monkeypatch.setattr(lane, "verify_source", lambda context: {"source": "qualified"})
    if mutation:
        path = log if mutation == "log" else tmp_path / ("input-roundtrip.json" if mutation == "roundtrip" else "prepared.json")
        path.write_text("{}\n")
        with pytest.raises(ValueError): lane.verify(SimpleNamespace(lane=tmp_path))
    else:
        assert lane.verify(SimpleNamespace(lane=tmp_path)) == {"source": "qualified"}


def test_intent_preserves_economic_scope_and_separate_qualification_scope():
    from tools.q121_runtime.carry167_pilot_worker import intent_metadata
    spec = inputs.specification("low-score")
    result = intent_metadata(spec, "a" * 64, {"origin": "fixed"})
    assert result["scope"] == "is"
    assert result["qualification_scope"] == "FIXED_CURRENT_SOURCE_CONTROL_NOT_OPTIMIZER_OR_SUPERIORITY_TEST"
    assert result["params"] == spec["params"] and result["source_seal"] == "a" * 64


@pytest.mark.parametrize("attached,already_saved", [(False, False), (True, False), (True, True)])
def test_callback_failure_partial_is_retained_without_account_replay(tmp_path, attached, already_saved):
    from tools.q121_runtime.carry167_pilot_worker import retain_failure_native
    error, native, calls = RuntimeError("original callback error"), object(), []
    if attached: error.quantbt_financial_partial = native
    def publish(path, result, *, exception):
        calls.append((path, result, exception))
    status = retain_failure_native(error, tmp_path, publish, already_saved)
    if attached and not already_saved:
        assert len(calls) == 1 and calls[0][0] == tmp_path / "failed-account"
        assert calls[0][1].native is native and calls[0][2] is error
        assert status["status"] == "ATTACHED_ORIGINAL_PARTIAL_RETAINED_NOT_CERTIFIED"
    else:
        assert calls == []
        assert status["status"] == ("ORIGINAL_NATIVE_PACKET_ALREADY_RETAINED" if already_saved
            else "UNAVAILABLE_NO_ATTACHED_PARTIAL_NOT_INVENTED")
