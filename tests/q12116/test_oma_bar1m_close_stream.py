"""Warm and cold C1.1 continuation retains the public BAR1M plan and clock."""

from dataclasses import replace
from decimal import Decimal
import base64
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from quantbt.backends import bar1m_stream_adapter as stream_module
from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.q12116.test_oma_bar1m_public_close import Actor, C2, C3, endpoint, market_inputs, spot_request


CALLER = "quantbt.test.bar1m_close_actor.v1"
FIRST = C2+20
MIDDLE = C3+19
END = C3+100


def streaming_request():
    return FinancialExecutionRequestV1(financial=replace(spot_request().financial, carry_bundle=CarryBundle(())))


def actor_bytes(actor):
    rows = [(at, None if price is None else str(price), base) for at, price, base in actor.trace]
    return json.dumps({"trace": rows, "submitted": actor.submitted}).encode()


def resume_actor(payload):
    saved = json.loads(payload)
    actor = Actor()
    actor.trace = [(at, None if price is None else Decimal(price), base) for at, price, base in saved["trace"]]
    actor.submitted = saved["submitted"]
    return actor


def facts(outcome):
    return {
        "nav": outcome.nav,
        "balances": balances(outcome),
        "reports": reports(outcome),
        "commands": commands(outcome),
        "operations": outcome.financial_audit_page("account.operations", 0)["rows"],
        "cash_postings": outcome.financial_audit_page("account.cash_postings", 0)["rows"],
        "plan": outcome.metadata["execution_plan"],
        "projection": outcome.metadata["bar1m_close_v1"],
        "parent_information": outcome.metadata["information_snapshot_fingerprint"],
    }


def assert_prefix(result, actor, *, cutoff, filled):
    assert [row[:2] for row in actor.trace if row[1] is not None] == [(C2, Decimal("110"))]
    assert all(base in (None, 0) for _, _, base in actor.trace)
    command, = commands(result)
    assert (command["order_id"], command["requested_at"]) == (30, C2)
    accepted, = [row for row in reports(result) if row["report_kind"] == 1]
    assert (accepted["economic_at"], accepted["available_at"], accepted["received_at"]) == (C2+1, C2+1, C2+2)
    assert balances(result)[(0, 0)][:3] == (19_697, 0 if filled else 303, 0)
    assert result.nav == (19_997 if filled else 20_000)
    if cutoff == MIDDLE:
        assert actor.trace[-1][0] == C3+19
    published = [(row["economic_at"], row["available_at"], row["received_at"],
                  row["fill_price_ticks"], row["fill_delta_lots"])
                 for row in reports(result) if row["report_kind"] == 3]
    assert published == ([(C3, C3, C3+20, 101, 3)] if filled else [])


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
@pytest.mark.parametrize("volume,participation,lots", (("3", 1_000_000, 3), ("3", 100_000, 0), ("0", 1_000_000, 0)))
def test_public_close_stream_warm_and_cold_keep_cutoff_and_ledger(feedback_policy, volume, participation, lots):
    request = streaming_request()
    market = market_inputs(volume=volume, participation=participation)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback_policy)
    whole_actor = Actor()
    whole = endpoint().simulate(financial_request=request, market_inputs=market, strategy=whole_actor,
                                feedback_policy=feedback_policy)
    actor = Actor()
    checkpoints = []
    with Bar1MCloseStreamV1(prepared, horizon=FIRST) as warm:
        for generation, cutoff in enumerate((FIRST, MIDDLE)):
            if generation:
                warm.append(cutoff, expected_generation=generation-1)
            warm.drain(actor)
            assert_prefix(warm.result(), actor, cutoff=cutoff, filled=cutoff == MIDDLE and lots > 0)
            caller = actor_bytes(actor)
            checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
            assert checkpoint.root_horizon == FIRST and checkpoint.parent_delivered
            assert (checkpoint.progress.generation, checkpoint.progress.horizon, checkpoint.progress.finalized) == (
                generation, cutoff, False)
            checkpoints.append((checkpoint, caller, warm.state()))
        warm.append(END, expected_generation=1)
        warm.drain(actor)
        warm_outcome = facts(warm.result(finalize=True))
        assert warm.state()["finalized"]

    assert facts(whole) == warm_outcome
    assert whole_actor.trace == actor.trace
    for checkpoint, caller, expected_state in checkpoints:
        manifest = json.loads(json.dumps(checkpoint.manifest()))
        reloaded = Bar1MCloseCheckpointV1.from_manifest(manifest, checkpoint.packet)
        assert reloaded.fingerprint == checkpoint.fingerprint
        cold, restored_caller = Bar1MCloseStreamV1.restore(prepared, reloaded,
            expected_sha256=checkpoint.fingerprint, caller_schema=CALLER)
        with cold:
            assert restored_caller == caller and cold.state() == expected_state
            inherited = int(checkpoint.progress.horizon == MIDDLE and lots > 0)
            assert cold.continuation_work()["inherited_nonzero_fills"] == inherited
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
            recovered = resume_actor(restored_caller)
            cold.append(END, expected_generation=checkpoint.progress.generation)
            cold.drain(recovered)
            assert facts(cold.result(finalize=True)) == warm_outcome
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == int(lots > 0)-inherited
            assert cold.state()["finalized"]
            assert recovered.trace == whole_actor.trace


def detached_reader():
    from _quantbt_native import _quantbt_native as native
    import quantbt

    payload = json.load(sys.stdin)
    assert str(Path(quantbt.__file__).resolve()) == payload["core"]
    assert str(Path(native.__file__).resolve()) == payload["native"]
    prepared = prepare_bar1m_close(streaming_request(), market_inputs(), feedback_policy=payload["feedback"])
    checkpoint = Bar1MCloseCheckpointV1.from_manifest(payload["manifest"], base64.b64decode(payload["packet"], validate=True))
    cold, caller = Bar1MCloseStreamV1.restore(prepared, checkpoint,
        expected_sha256=payload["seal"], caller_schema=CALLER)
    with cold:
        assert cold.continuation_work()["inherited_nonzero_fills"] == 1
        actor = resume_actor(caller)
        cold.append(END, expected_generation=1)
        cold.drain(actor)
        result = cold.result(finalize=True)
        assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        fills = [part for part in reports(result) if part["report_kind"] == 3]
        assert len(fills) == 1 and fills[0]["received_at"] == C3+20
        assert balances(result)[(0, 0)][0] == 19_697
        assert result.nav == 19_997 and actor.trace[-1][2] == 3
    print(json.dumps(dict(pid=os.getpid(), plan=prepared.plan.plan_fingerprint)))


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_manifest_and_native_packet_restore_in_a_separate_process(feedback_policy):
    from _quantbt_native import _quantbt_native as native
    import quantbt

    prepared = prepare_bar1m_close(streaming_request(), market_inputs(), feedback_policy=feedback_policy)
    with Bar1MCloseStreamV1(prepared, horizon=FIRST) as warm:
        actor = Actor()
        warm.drain(actor)
        warm.append(MIDDLE, expected_generation=0)
        warm.drain(actor)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(actor))
    record = dict(manifest=checkpoint.manifest(), seal=checkpoint.fingerprint, feedback=feedback_policy,
        packet=base64.b64encode(checkpoint.packet).decode("ascii"), core=str(Path(quantbt.__file__).resolve()),
        native=str(Path(native.__file__).resolve()))
    admitted_paths = [str(Path(record[field]).parents[1]) for field in ("core", "native")]
    child_path = list(dict.fromkeys([*admitted_paths, *sys.path]))
    entry = f"import sys; sys.path[:] = {child_path!r}; from {__name__} import detached_reader; detached_reader()"
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
        text=True, capture_output=True, timeout=45, check=False)
    assert worker.returncode == 0, worker.stderr
    confirmation = json.loads(worker.stdout)
    assert confirmation["pid"] != os.getpid()
    assert confirmation["plan"] == prepared.plan.plan_fingerprint


def test_stream_requires_explicit_empty_carry_before_open(monkeypatch):
    prepared = prepare_bar1m_close(spot_request(), market_inputs(), feedback_policy=FEEDBACK_POLICIES[0])

    def unexpected(*args, **kwargs):
        pytest.fail("invalid prepared request reached native")

    monkeypatch.setattr(stream_module, "NativeFinancialStreamSessionV2", unexpected)
    with pytest.raises(ValueError, match="explicit empty CarryBundle"):
        Bar1MCloseStreamV1(prepared, horizon=FIRST)


def test_stream_restore_authenticates_projected_request_and_packet_before_native(monkeypatch):
    request = streaming_request()
    prepared = prepare_bar1m_close(request, market_inputs(), feedback_policy=FEEDBACK_POLICIES[0])
    with Bar1MCloseStreamV1(prepared, horizon=FIRST) as warm:
        actor = Actor()
        warm.drain(actor)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(actor))
    revised = prepare_bar1m_close(request, market_inputs(participation=100_000), feedback_policy=FEEDBACK_POLICIES[0])
    forged = replace(prepared, request=revised.request)
    changed_packet = replace(checkpoint, packet=checkpoint.packet[:-1]+bytes((checkpoint.packet[-1] ^ 1,)))
    changed_binding = replace(checkpoint, current_binding="0"*64)

    def unexpected(*args, **kwargs):
        pytest.fail("invalid checkpoint reached native")

    monkeypatch.setattr(stream_module.NativeFinancialStreamSessionV2, "restore", unexpected)
    for plan, packet, seal, codec, error in (
        (forged, checkpoint, checkpoint.fingerprint, CALLER, "plan identity"),
        (revised, checkpoint, checkpoint.fingerprint, CALLER, "seal, plan or caller codec"),
        (prepared, checkpoint, "0"*64, CALLER, "seal, plan or caller codec"),
        (prepared, checkpoint, checkpoint.fingerprint, "another-codec", "seal, plan or caller codec"),
        (prepared, changed_packet, checkpoint.fingerprint, CALLER, "native packet SHA"),
        (prepared, changed_binding, changed_binding.fingerprint, CALLER, "projected request"),
    ):
        with pytest.raises(ValueError, match=error):
            Bar1MCloseStreamV1.restore(plan, packet, expected_sha256=seal, caller_schema=codec)


def test_stream_restore_checks_native_progress_against_seal():
    prepared = prepare_bar1m_close(streaming_request(), market_inputs(), feedback_policy=FEEDBACK_POLICIES[0])
    with Bar1MCloseStreamV1(prepared, horizon=FIRST) as warm:
        warm.drain(Actor())
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=b"caller-owned")
    false_progress = replace(checkpoint, progress=replace(checkpoint.progress, generation=1))
    with pytest.raises(ValueError, match="restored native progress or caller bytes"):
        Bar1MCloseStreamV1.restore(prepared, false_progress,
            expected_sha256=false_progress.fingerprint, caller_schema=CALLER)
