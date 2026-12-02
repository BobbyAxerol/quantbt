"""C1.2 close-only cash spot over a contiguous multi-minute execution interval."""

import base64
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor, streaming_request
from tests.q12116.test_oma_bar1m_public_close import ASSETS, Actor, C2, C3, endpoint, market_inputs


C4 = C3 + MINUTE
END = C4 + 100
EXPECTED_FILLS = [(30, C3, C3, C3+20, 101, 3), (30, C4, C4, C4+20, 101, 1), (31, C4, C4, C4+20, 101, 3)]


def inputs(*, final_price="101", missing=False, wrong_receipt=False, delayed_first=False):
    first = row("execution", START+C2, START+C3, START+C4, price="101", volume="3")
    last = row("execution", START+C3, START+C4, START+C4+1, index=1, price=final_price, volume="4")
    if wrong_receipt:
        last["received_ns"] = START+C4+21
    rows = [first] if missing else [first, last]
    if delayed_first:
        first.update(known_ns=START+C3+5, available_ns=START+C3+5, effective_from_ns=START+C3+5)
        rows.insert(0, row("coverage", START+C2-MINUTE, START+C2, START+C3+5, volume="0"))
    return replace(market_inputs(), execution_minutes=bundle("execution", (rows,), assets=ASSETS),
                   execution_interval=DataIntervalV1(START+C2, START+C4))


def financial_request(*, horizon=END):
    seed = streaming_request()
    component = seed.financial
    return replace(seed, financial=replace(component, as_of=horizon,
        order_bundle=replace(component.order_bundle, decision_times=(C2-1, C3+19, C4+19)),
        fx=tuple(replace(price, maximum_age_ns=END) for price in component.fx)))


class CompetingActor(Actor):
    def on_order_event(self, context):
        signal = context.parent_bar_close("ETH")
        self.trace.append((context.received_at, None if signal is None else signal.selected.value,
                           context.known_balance_count(0, 1)))
        if signal is not None and not self.submitted:
            context.submit(place(30, 0, price=101, lots=4).command)
            context.submit(place(31, 0, price=101, lots=4).command)
            self.submitted = True


def resume_competing_actor(caller):
    previous = resume_actor(caller)
    actor = CompetingActor()
    actor.trace, actor.submitted = previous.trace, previous.submitted
    return actor


def fill_facts(result):
    return [(fill["order_id"], fill["economic_at"], fill["available_at"], fill["received_at"],
             fill["fill_price_ticks"], fill["fill_delta_lots"])
            for fill in reports(result) if fill["report_kind"] == 3]


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_competing_gtc_share_each_close_and_carry_residual_through_restore(feedback_policy):
    request, market = financial_request(), inputs()
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback_policy)
    event_ids = [(event.event_id, event.previous_sequence, event.economic_at)
                 for event in prepared.request.financial.order_bundle.liquidity_bundle.events]
    assert event_ids == [(1, None, C2), (2, 1, C3), (3, 2, C4)]
    whole_actor = CompetingActor()
    whole = endpoint().simulate(financial_request=request, market_inputs=market, strategy=whole_actor,
                                feedback_policy=feedback_policy)
    assert [line[:2] for line in whole_actor.trace if line[1] is not None] == [(C2, Decimal("110"))]
    assert next(base for at, _, base in whole_actor.trace if at == C3+19) in (None, 0)
    assert next(base for at, _, base in whole_actor.trace if at == C4+19) == 3
    assert whole_actor.trace[-1][2] == 7
    assert [(command["order_id"], command["requested_at"]) for command in commands(whole)] == [(30, C2), (31, C2)]
    assert [(report["order_id"], report["economic_at"], report["received_at"]) for report in reports(whole)
            if report["report_kind"] == 1] == [(30, C2+1, C2+2), (31, C2+1, C2+2)]
    assert fill_facts(whole) == EXPECTED_FILLS
    counts = balances(whole)
    assert counts[(0, 0)] == (19_192, 101, 0, 0, 0, 0, 0)
    assert counts[(0, 1)] == (7, 0, 0, 0, 0, 0, 0)
    assert whole.nav == 19_993
    projection = whole.metadata["bar1m_close_v1"]
    assert (projection["execution_start_utc_ns"], projection["execution_close_utc_ns"],
            projection["execution_minute_count"], projection["clock_model"]) == (
                START+C2, START+C4, 2, "TRADE_CLOSE_ONLY")

    actor = CompetingActor()
    with Bar1MCloseStreamV1(prepared, horizon=C2+20) as warm:
        warm.drain(actor)
        assert fill_facts(warm.result()) == []
        warm.append(C3+19, expected_generation=0)
        warm.drain(actor)
        prefix = warm.result()
        assert fill_facts(prefix) == EXPECTED_FILLS[:1]
        assert balances(prefix)[(0, 0)] == (19_192, 505, 0, 0, 0, 0, 0)
        assert actor.trace[-1][2] in (None, 0)
        caller = actor_bytes(actor)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        state = warm.state()
        warm.append(END, expected_generation=1)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(whole)
    assert actor.trace == whole_actor.trace

    detached = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, restored = Bar1MCloseStreamV1.restore(prepared, detached,
        expected_sha256=checkpoint.fingerprint, caller_schema=CALLER)
    with cold:
        assert restored == caller and cold.state() == state
        assert cold.continuation_work()["inherited_nonzero_fills"] == 1
        actor = resume_competing_actor(restored)
        cold.append(END, expected_generation=1)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(whole)
        assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 2
        assert actor.trace == whole_actor.trace


def detached_multi_close_reader():
    from _quantbt_native import _quantbt_native as native
    import quantbt

    payload = json.load(sys.stdin)
    assert str(Path(quantbt.__file__).resolve()) == payload["core"]
    assert str(Path(native.__file__).resolve()) == payload["native"]
    prepared = prepare_bar1m_close(financial_request(), inputs(), feedback_policy=payload["feedback"])
    assert prepared.plan.plan_fingerprint == payload["plan"]
    assert prepared.plan.projection_fingerprint == payload["projection"]
    checkpoint = Bar1MCloseCheckpointV1.from_manifest(
        payload["manifest"], base64.b64decode(payload["packet"], validate=True))
    cold, caller = Bar1MCloseStreamV1.restore(prepared, checkpoint, expected_sha256=payload["seal"], caller_schema=CALLER)
    with cold:
        assert cold.state() == payload["state"]
        assert (checkpoint.progress.generation, checkpoint.progress.horizon) == (1, C3+19)
        assert caller == base64.b64decode(payload["caller"], validate=True)
        work = cold.continuation_work()
        assert work["restored"] and work["inherited_nonzero_fills"] == 1
        assert work["physical_suffix"].original_nonzero_fills == 0
        assert fill_facts(cold.result()) == EXPECTED_FILLS[:1]

        actor = resume_competing_actor(caller)
        prefix = len(actor.trace)
        assert actor.submitted and actor.trace[-1] == (C3+19, None, 0)
        cold.append(END, expected_generation=1)
        cold.drain(actor)
        result = cold.result(finalize=True)
        assert fill_facts(result) == EXPECTED_FILLS
        assert [(row["order_id"], row["requested_at"]) for row in commands(result)] == [(30, C2), (31, C2)]
        assert balances(result) == {(0, 0): (19_192, 101, 0, 0, 0, 0, 0), (0, 1): (7, 0, 0, 0, 0, 0, 0)}
        assert result.nav == 19_993
        assert result.metadata["execution_plan"] == prepared.plan.to_dict()
        assert result.metadata["bar1m_close_v1"] == dict(prepared.provenance)
        assert result.metadata["information_snapshot_fingerprint"] == prepared.information.fingerprint
        assert result.metadata["financial_stream_generation"] == 2 and cold.state()["finalized"]
        assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 2
        suffix = actor.trace[prefix:]
        assert suffix[0] == (C3+20, None, 3)
        assert next(base for at, _, base in suffix if at == C4+19) == 3
        assert suffix[-1] == (C4+20, None, 7)
        assert all(at >= C3+20 and price is None for at, price, _ in suffix)
    print(json.dumps({"pid": os.getpid(), "plan": prepared.plan.plan_fingerprint, "seal": checkpoint.fingerprint}))


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_multi_close_checkpoint_restores_before_publication_in_a_separate_process(feedback_policy):
    from _quantbt_native import _quantbt_native as native
    import quantbt

    prepared = prepare_bar1m_close(financial_request(), inputs(), feedback_policy=feedback_policy)
    actor = CompetingActor()
    with Bar1MCloseStreamV1(prepared, horizon=C2+20) as warm:
        warm.drain(actor)
        warm.append(C3+19, expected_generation=0)
        warm.drain(actor)
        caller = actor_bytes(actor)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        state = warm.state()
    record = {
        "manifest": checkpoint.manifest(), "seal": checkpoint.fingerprint, "state": state,
        "caller": base64.b64encode(caller).decode("ascii"),
        "packet": base64.b64encode(checkpoint.packet).decode("ascii"),
        "feedback": feedback_policy, "plan": prepared.plan.plan_fingerprint,
        "projection": prepared.plan.projection_fingerprint,
        "core": str(Path(quantbt.__file__).resolve()), "native": str(Path(native.__file__).resolve()),
    }
    admitted_paths = [str(Path(record[field]).parents[1]) for field in ("core", "native")]
    child_path = list(dict.fromkeys([*admitted_paths, *sys.path]))
    entry = f"import sys; sys.path[:] = {child_path!r}; from {__name__} import detached_multi_close_reader; detached_multi_close_reader()"
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
        text=True, capture_output=True, timeout=45, check=False)
    assert worker.returncode == 0, worker.stderr
    confirmation = json.loads(worker.stdout)
    assert confirmation["pid"] != os.getpid()
    assert (confirmation["plan"], confirmation["seal"]) == (prepared.plan.plan_fingerprint, checkpoint.fingerprint)


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_future_minute_changes_outcome_after_publication_only(feedback_policy):
    results = []
    for final_price in ("101", "102"):
        actor = CompetingActor()
        result = endpoint().simulate(financial_request=financial_request(), market_inputs=inputs(final_price=final_price),
                                    strategy=actor, feedback_policy=feedback_policy)
        results.append((actor, result))
    (original, first), (revised, second) = results
    assert [line for line in original.trace if line[0] < C4+20] == [line for line in revised.trace if line[0] < C4+20]
    assert first.metadata["information_snapshot_fingerprint"] == second.metadata["information_snapshot_fingerprint"]
    assert first.metadata["execution_plan"]["plan_fingerprint"] != second.metadata["execution_plan"]["plan_fingerprint"]
    assert fill_facts(second) == fill_facts(first)[:1]
    assert (first.nav, second.nav) == (19_993, 19_997)


@pytest.mark.parametrize("case,code", (
    ("wrong_start", "BAR1M_EXECUTION_INTERVAL"),
    ("fractional", "UNSUPPORTED_MINUTE_GRID"),
    ("missing", "MINUTE_COVERAGE_GAP"),
    ("wrong_receipt", "BAR1M_RECEIPT_MISMATCH"),
    ("delayed_first", "UNSUPPORTED_BAR_CLOSE_AVAILABILITY"),
    ("short_horizon", "BAR1M_REQUEST_HORIZON"),
))
def test_multi_close_refuses_malformed_range_or_receipt_before_native(case, code, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("invalid multi-minute source reached native")

    monkeypatch.setattr("quantbt.backends.financial_order_adapter.native_financial_module", unexpected)
    with pytest.raises(ContractError, match=code):
        market = inputs(**{case: True} if case in ("missing", "wrong_receipt", "delayed_first") else {})
        if case == "wrong_start":
            market = replace(market, execution_interval=DataIntervalV1(START+C3, START+C4))
        if case == "fractional":
            market = replace(market, execution_interval=DataIntervalV1(START+C2, START+C4-1))
        horizon = C4+19 if case == "short_horizon" else END
        endpoint().simulate(financial_request=financial_request(horizon=horizon), market_inputs=market,
                            strategy=CompetingActor(), feedback_policy=FEEDBACK_POLICIES[0])


def test_default_keeps_single_close_and_legacy_projection_shape():
    request = streaming_request()
    prepared = prepare_bar1m_close(request, market_inputs(), feedback_policy=FEEDBACK_POLICIES[0])
    explicit = replace(market_inputs(), execution_interval=DataIntervalV1(START+C2, START+C3))
    extended = prepare_bar1m_close(request, explicit, feedback_policy=FEEDBACK_POLICIES[0])
    assert extended.request == prepared.request
    assert extended.plan.request_fingerprint == prepared.plan.request_fingerprint
    assert {key: value for key, value in extended.provenance if key in dict(prepared.provenance)} == dict(prepared.provenance)
    assert set(dict(extended.provenance)) - set(dict(prepared.provenance)) == {
        "execution_start_utc_ns", "execution_minute_count", "clock_model"}
